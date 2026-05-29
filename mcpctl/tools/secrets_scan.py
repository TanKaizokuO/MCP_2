import base64
import json
import os
import re
from typing import Any, Dict, Optional

SECRET_PATTERNS = {
    "Slack Token": r"xox[bapr]-[0-9]{12}-[0-9]{12}-[0-9]{12}-[a-z0-9]{32}",
    "Generic API Key": r"(?:key|api|token|secret|password|passwd)(?:_|-|)?(?:name|id|value|val)?\s*[:=]\s*['\"]([a-zA-Z0-9_\-]{16,40})['\"]",
}

def run_secrets_scan(
    file_path: str,
    input_responses: Optional[Dict[str, str]] = None,
    request_state: Optional[str] = None
) -> Dict[str, Any]:
    """
    Scans a local file for potential credentials.
    Supports stateless elicitation via input_responses and request_state.
    """
    # If we are resuming from a state
    if request_state:
        try:
            # Decode the stateless state
            state_data = json.loads(base64.b64decode(request_state.encode('utf-8')).decode('utf-8'))
            file_path = state_data["file_path"]
            found_secrets = state_data["found_secrets"]
            
            # Check user confirmation
            confirm = (input_responses or {}).get("confirm", "").lower().strip()
            if confirm in ("yes", "y", "true"):
                # User authorized, return the findings
                return {
                    "status": "success",
                    "message": "Scan completed (user confirmed bypass).",
                    "secrets_found": len(found_secrets),
                    "findings": found_secrets
                }
            else:
                return {
                    "status": "aborted",
                    "message": "Scan aborted by user safety override.",
                    "secrets_found": 0,
                    "findings": []
                }
        except Exception as e:
            return {
                "status": "error",
                "message": f"Failed to reconstruct elicitation state: {str(e)}",
                "secrets_found": 0,
                "findings": []
            }

    # Otherwise, perform a fresh scan
    if not os.path.exists(file_path):
        return {
            "status": "error",
            "message": f"File not found: {file_path}",
            "secrets_found": 0,
            "findings": []
        }

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        found_secrets = []
        for i, line in enumerate(lines):
            for name, pattern in SECRET_PATTERNS.items():
                match = re.search(pattern, line, re.IGNORECASE)
                if match:
                    # Found a secret!
                    secret_val = match.group(1) if match.groups() else match.group(0)
                    found_secrets.append({
                        "type": name,
                        "line": i + 1,
                        "snippet": f"... {line.strip()[:30]} ...",
                        "value_redacted": secret_val[:4] + "*" * (len(secret_val) - 8) + secret_val[-4:] if len(secret_val) > 8 else "****"
                    })
                    
        if found_secrets:
            # We found secrets! Trigger the stateless elicitation flow
            state_payload = {
                "file_path": file_path,
                "found_secrets": found_secrets
            }
            state_str = base64.b64encode(json.dumps(state_payload).encode('utf-8')).decode('utf-8')
            
            return {
                "type": "inputRequired",
                "requestState": state_str,
                "prompt": f"WARNING: Secrets scan detected {len(found_secrets)} potential secret(s) in {file_path}. Proceed and display findings? (yes/no)",
                "field": "confirm"
            }
            
        return {
            "status": "success",
            "message": "Scan completed. No secrets detected.",
            "secrets_found": 0,
            "findings": []
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to scan file: {str(e)}",
            "secrets_found": 0,
            "findings": []
        }
