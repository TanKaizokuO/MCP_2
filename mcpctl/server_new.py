import os
import sys
import uuid
import base64
import json
import threading
from typing import Dict, Any, Optional
from fastapi import FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse

# Add parent dir to path so we can import tools
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from tools.lint import run_lint
from tools.build import run_build
from tools.secrets_scan import run_secrets_scan
from tools.report import run_report

app = FastAPI(title="MCP Stateless Server (2026-07-28)")

# OAuth Server state
VALID_BEARER_TOKEN = "mcp_token_secret_12345"
MOCK_AUTH_CODES = set()

# Background Tasks Store
TASKS = {}
# Lock for thread-safety
tasks_lock = threading.Lock()

def check_auth(authorization: str = Header(None)):
    """
    Validates OAuth token. Returns 401 with WWW-Authenticate if missing/invalid.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": 'Bearer realm="mcp", error="invalid_token", error_description="Bearer token required"'}
        )
    token = authorization.split(" ")[1]
    if token != VALID_BEARER_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": 'Bearer realm="mcp", error="invalid_token", error_description="Invalid or expired token"'}
        )

# --- OAuth 2.0 Auth Server Endpoints ---

@app.get("/oauth/authorize", response_class=HTMLResponse)
async def oauth_authorize(client_id: str, redirect_uri: str, response_type: str = "code"):
    """
    Returns a simple login consent screen for authorization flow.
    """
    code = f"auth_{uuid.uuid4().hex[:12]}"
    MOCK_AUTH_CODES.add(code)
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>MCP Authorization</title>
        <style>
            body {{
                font-family: sans-serif;
                background-color: #0b0f19;
                color: #f8fafc;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                margin: 0;
            }}
            .card {{
                background-color: #151b2d;
                border: 1px solid #1e293b;
                border-radius: 8px;
                padding: 32px;
                max-width: 400px;
                text-align: center;
                box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
            }}
            h2 {{ color: #3b82f6; margin-top: 0; }}
            p {{ color: #94a3b8; font-size: 14px; line-height: 1.5; }}
            .btn {{
                background-color: #3b82f6;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                font-weight: 600;
                border-radius: 4px;
                cursor: pointer;
                text-decoration: none;
                display: inline-block;
                margin-top: 16px;
            }}
            .btn:hover {{ background-color: #2563eb; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>mcpctl Auth Request</h2>
            <p>The client application <strong>mcpctl</strong> wishes to connect and access MCP tools on this server.</p>
            <a href="{redirect_uri}?code={code}" class="btn">Authorize Application</a>
        </div>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

@app.post("/oauth/token")
async def oauth_token(request: Request):
    """
    Exchanges code for Bearer Token.
    """
    try:
        body = await request.json()
    except Exception:
        body = {}
        
    code = body.get("code")
    if not code or code not in MOCK_AUTH_CODES:
        raise HTTPException(status_code=400, detail="Invalid authorization code")
        
    MOCK_AUTH_CODES.remove(code)
    
    return {
        "access_token": VALID_BEARER_TOKEN,
        "token_type": "Bearer",
        "expires_in": 3600
    }

# --- Core MCP 2026-07-28 Stateless Entrypoint ---

@app.post("/mcp")
async def mcp_endpoint(
    request: Request,
    authorization: str = Header(None),
    mcp_method: str = Header(None, alias="Mcp-Method"),
    mcp_name: str = Header(None, alias="Mcp-Name")
):
    """
    Stateless router. Every request specifies method and target name in headers.
    """
    # 1. Check authentication
    check_auth(authorization)
    
    # 2. Verify custom stateless headers
    if not mcp_method:
        raise HTTPException(status_code=400, detail="Missing required Mcp-Method header")
        
    # 3. Read body
    try:
        body = await request.json()
    except Exception:
        body = {}
        
    # 4. Verify _meta field is present (stateless spec core requirement)
    if "_meta" not in body or "protocolVersion" not in body["_meta"]:
        raise HTTPException(
            status_code=400,
            detail="Stateless protocol requests must specify '_meta.protocolVersion' in payload"
        )
        
    client_info = body["_meta"].get("client", {})
    proto_ver = body["_meta"]["protocolVersion"]
    
    # 5. Route based on Mcp-Method
    if mcp_method == "tools/list":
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
                    "description": "Runs a simulated project build (NON-BLOCKING task-based)",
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
                    "description": "Scans a file for potential credentials/keys (supports Elicitation)",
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
        
    elif mcp_method == "tools/call":
        if not mcp_name:
            raise HTTPException(status_code=400, detail="Missing required Mcp-Name header for tools/call")
            
        arguments = body.get("arguments", {})
        
        if mcp_name == "lint":
            file_path = arguments.get("file_path")
            if not file_path:
                raise HTTPException(status_code=400, detail="Missing 'file_path' argument")
            result = run_lint(file_path)
            return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
            
        elif mcp_name == "secrets-scan":
            file_path = arguments.get("file_path")
            input_responses = body.get("inputResponses")
            request_state = body.get("requestState")
            
            if not file_path and not request_state:
                raise HTTPException(status_code=400, detail="Missing 'file_path' argument or 'requestState'")
                
            result = run_secrets_scan(
                file_path=file_path or "",
                input_responses=input_responses,
                request_state=request_state
            )
            
            # If elicitation result, we return it as is
            if result.get("type") == "inputRequired":
                return result
                
            return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
            
        elif mcp_name == "report":
            return run_report()
            
        else:
            raise HTTPException(status_code=404, detail=f"Tool {mcp_name} not found")
            
    elif mcp_method == "tasks/run":
        if not mcp_name:
            raise HTTPException(status_code=400, detail="Missing required Mcp-Name header for tasks/run")
            
        arguments = body.get("arguments", {})
        
        if mcp_name != "build":
            raise HTTPException(status_code=400, detail=f"Tool {mcp_name} does not support background task mode")
            
        target = arguments.get("target", "default")
        task_id = f"task_build_{uuid.uuid4().hex[:8]}"
        
        with tasks_lock:
            TASKS[task_id] = {
                "status": "accepted",
                "progress": 0,
                "message": "Task queued.",
                "cancel_requested": False,
                "result": None
            }
            
        # Start background worker thread
        thread = threading.Thread(target=build_worker_thread, args=(task_id, target))
        thread.daemon = True
        thread.start()
        
        return {
            "status": "accepted",
            "taskId": task_id
        }
        
    elif mcp_method == "tasks/get":
        task_id = body.get("taskId")
        if not task_id:
            raise HTTPException(status_code=400, detail="Missing required 'taskId' parameter in body")
            
        with tasks_lock:
            task = TASKS.get(task_id)
            
        if not task:
            raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
            
        return {
            "status": task["status"],
            "progress": task["progress"],
            "message": task["message"],
            "result": task["result"]
        }
        
    elif mcp_method == "tasks/cancel":
        task_id = body.get("taskId")
        if not task_id:
            raise HTTPException(status_code=400, detail="Missing required 'taskId' parameter in body")
            
        with tasks_lock:
            task = TASKS.get(task_id)
            if not task:
                raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
            
            if task["status"] in ("accepted", "running"):
                task["cancel_requested"] = True
                task["status"] = "cancelled"
                task["message"] = "Cancellation requested by client."
                
        return {
            "status": "cancelled",
            "taskId": task_id
        }
        
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported Mcp-Method {mcp_method}")

def build_worker_thread(task_id: str, target: str):
    """
    Background worker that runs the build tool, updating the task store thread-safely.
    """
    def progress_callback(percentage: int, status_msg: str):
        with tasks_lock:
            if TASKS[task_id]["cancel_requested"]:
                # Stop processing if cancellation requested
                return
            TASKS[task_id]["status"] = "running"
            TASKS[task_id]["progress"] = percentage
            TASKS[task_id]["message"] = status_msg

    try:
        # Run build with incremental callbacks
        # We step through steps in run_build. The callback checks cancel_requested.
        # But wait! Inside run_build, it sleeps. To respond immediately to cancels,
        # we can check cancel_requested in the callback.
        # If it is cancel_requested, the callback raises a KeyboardInterrupt or custom exception
        # so run_build aborts.
        
        def safe_progress_callback(pct: int, msg: str):
            with tasks_lock:
                if TASKS[task_id]["cancel_requested"]:
                    raise InterruptedError("Task cancelled")
                TASKS[task_id]["status"] = "running"
                TASKS[task_id]["progress"] = pct
                TASKS[task_id]["message"] = msg
                
        result = run_build(target, update_progress=safe_progress_callback)
        
        with tasks_lock:
            if not TASKS[task_id]["cancel_requested"]:
                TASKS[task_id]["status"] = "completed"
                TASKS[task_id]["progress"] = 100
                TASKS[task_id]["message"] = "Build completed successfully."
                TASKS[task_id]["result"] = result
                
    except InterruptedError:
        with tasks_lock:
            TASKS[task_id]["status"] = "cancelled"
            TASKS[task_id]["message"] = "Task cancelled by user."
    except Exception as e:
        with tasks_lock:
            TASKS[task_id]["status"] = "failed"
            TASKS[task_id]["message"] = f"Build failed: {str(e)}"

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server_new:app", host="127.0.0.1", port=8026, reload=True)
