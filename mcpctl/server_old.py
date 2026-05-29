import os
import sys
import uuid
from typing import Dict, Any, List
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

# Add parent dir to path so we can import tools
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from tools.lint import run_lint
from tools.build import run_build
from tools.secrets_scan import run_secrets_scan
from tools.report import run_report

app = FastAPI(title="MCP Stateful Server (2025-11-25)")

# In-memory sessions
ACTIVE_SESSIONS = set()
VALID_BEARER_TOKEN = "mcp_token_secret_12345"

def check_auth(authorization: str = Header(None)):
    """
    Checks for the OAuth Bearer token in headers.
    Returns 401 with WWW-Authenticate if invalid/missing.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": 'Bearer realm="mcp", error="invalid_token", error_description="Access token required"'}
        )
    token = authorization.split(" ")[1]
    if token != VALID_BEARER_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": 'Bearer realm="mcp", error="invalid_token", error_description="Invalid or expired token"'}
        )

def check_session(mcp_session_id: str = Header(None)):
    """
    Checks for the stateful Mcp-Session-Id.
    """
    if not mcp_session_id or mcp_session_id not in ACTIVE_SESSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or missing Mcp-Session-Id. Please initialize session first."
        )

@app.post("/initialize")
async def initialize(request: Request, response: Response):
    """
    2025-11-25 Handshake: client sends client info and gets a session ID.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
    
    session_id = f"sess_{uuid.uuid4().hex[:12]}"
    ACTIVE_SESSIONS.add(session_id)
    
    # Return session details
    return {
        "protocolVersion": "2025-11-25",
        "capabilities": {
            "tools": {}
        },
        "serverInfo": {
            "name": "mcp-server-old",
            "version": "1.0.0"
        },
        "sessionId": session_id
    }

@app.post("/tools/list")
async def list_tools(
    authorization: str = Header(None),
    mcp_session_id: str = Header(None)
):
    check_auth(authorization)
    check_session(mcp_session_id)
    
    return {
        "tools": [
            {
                "name": "lint",
                "description": "Lints a JSON config file for syntax/format errors",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Absolute path to JSON file"}
                    },
                    "required": ["file_path"]
                }
            },
            {
                "name": "build",
                "description": "Runs a simulated project build (BLOCKING on legacy server)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "target": {"type": "string", "description": "Target component/directory name"}
                    },
                    "required": ["target"]
                }
            },
            {
                "name": "secrets-scan",
                "description": "Scans a file for potential credentials/keys",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Absolute path to file to scan"}
                    },
                    "required": ["file_path"]
                }
            },
            {
                "name": "report",
                "description": "Generates a developer environment HTML report",
                "inputSchema": {
                    "type": "object",
                    "properties": {}
                }
            }
        ]
    }

@app.post("/tools/call")
async def call_tool(
    request: Request,
    authorization: str = Header(None),
    mcp_session_id: str = Header(None)
):
    check_auth(authorization)
    check_session(mcp_session_id)
    
    body = await request.json()
    name = body.get("name")
    arguments = body.get("arguments", {})
    
    if not name:
        raise HTTPException(status_code=400, detail="Missing tool name")
        
    if name == "lint":
        file_path = arguments.get("file_path")
        if not file_path:
            raise HTTPException(status_code=400, detail="Missing 'file_path' argument")
        result = run_lint(file_path)
        return {"content": [{"type": "text", "text": json_dumps_pretty(result)}]}
        
    elif name == "build":
        target = arguments.get("target", "default")
        # Legacy server runs synchronously (blocking)
        result_msg = run_build(target, update_progress=None)
        return {"content": [{"type": "text", "text": result_msg}]}
        
    elif name == "secrets-scan":
        file_path = arguments.get("file_path")
        if not file_path:
            raise HTTPException(status_code=400, detail="Missing 'file_path' argument")
        # Legacy server does NOT support interactive elicitation; runs synchronously
        import re
        result = run_secrets_scan(file_path)
        # If it returns elicitation request, we force run it by faking a positive confirmation
        if isinstance(result, dict) and result.get("type") == "inputRequired":
            # Force finish
            result = run_secrets_scan(
                file_path=file_path,
                input_responses={"confirm": "yes"},
                request_state=result.get("requestState")
            )
        return {"content": [{"type": "text", "text": json_dumps_pretty(result)}]}
        
    elif name == "report":
        # Returns HTML component
        return run_report()
        
    else:
        raise HTTPException(status_code=404, detail=f"Tool {name} not found")

def json_dumps_pretty(data: Any) -> str:
    import json
    return json.dumps(data, indent=2)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server_old:app", host="127.0.0.1", port=8025, reload=True)
