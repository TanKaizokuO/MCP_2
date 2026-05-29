import json
import os
from typing import Any, Dict

def run_lint(file_path: str) -> Dict[str, Any]:
    """
    Lints a local JSON config file and returns errors or success.
    """
    if not os.path.exists(file_path):
        return {
            "status": "error",
            "message": f"File not found: {file_path}",
            "errors": 1,
            "details": [{"line": 0, "message": "File does not exist"}]
        }
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if not content.strip():
            return {
                "status": "warning",
                "message": f"File {file_path} is empty",
                "errors": 0,
                "details": []
            }
            
        json.loads(content)
        return {
            "status": "success",
            "message": f"File {file_path} linted successfully. No errors found.",
            "errors": 0,
            "details": []
        }
    except json.JSONDecodeError as e:
        return {
            "status": "error",
            "message": f"JSON syntax error in {file_path}",
            "errors": 1,
            "details": [
                {
                    "line": e.lineno,
                    "column": e.colno,
                    "message": e.msg,
                    "snippet": content.splitlines()[e.lineno - 1] if 0 < e.lineno <= len(content.splitlines()) else ""
                }
            ]
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to read file: {str(e)}",
            "errors": 1,
            "details": []
        }
