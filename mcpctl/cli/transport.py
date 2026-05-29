import os
import json
import requests
from typing import Dict, Any, Optional

TOKEN_PATH = os.path.expanduser("~/.mcpctl/token.json")
SESSION_PATH = os.path.expanduser("~/.mcpctl/session.json")

def get_auth_token() -> Optional[str]:
    if os.path.exists(TOKEN_PATH):
        try:
            with open(TOKEN_PATH, "r") as f:
                data = json.load(f)
                return data.get("access_token")
        except Exception:
            pass
    return None

def get_session_id() -> Optional[str]:
    if os.path.exists(SESSION_PATH):
        try:
            with open(SESSION_PATH, "r") as f:
                data = json.load(f)
                return data.get("session_id")
        except Exception:
            pass
    return None

def save_session_id(session_id: str):
    os.makedirs(os.path.dirname(SESSION_PATH), exist_ok=True)
    with open(SESSION_PATH, "w") as f:
        json.dump({"session_id": session_id}, f)

def delete_session_id():
    if os.path.exists(SESSION_PATH):
        try:
            os.remove(SESSION_PATH)
        except Exception:
            pass

def print_verbose_request(url: str, method: str, headers: Dict[str, str], body: Any):
    from rich import print
    from rich.panel import Panel
    from rich.syntax import Syntax
    
    headers_str = "\n".join([f"{k}: {v}" for k, v in headers.items()])
    body_str = json.dumps(body, indent=2) if body is not None else ""
    
    req_desc = f"[bold cyan]URL:[/bold cyan] {url}\n"
    req_desc += f"[bold cyan]HTTP Method:[/bold cyan] {method}\n"
    req_desc += f"[bold cyan]Headers:[/bold cyan]\n{headers_str}\n"
    if body_str:
        req_desc += f"[bold cyan]Body:[/bold cyan]\n{body_str}"
        
    print(Panel(req_desc, title="[bold green]RAW REQUEST[/bold green]", border_style="green"))

def print_verbose_response(status_code: int, headers: Dict[str, str], body_str: str):
    from rich import print
    from rich.panel import Panel
    
    headers_str = "\n".join([f"{k}: {v}" for k, v in headers.items()])
    
    resp_desc = f"[bold magenta]Status Code:[/bold magenta] {status_code}\n"
    resp_desc += f"[bold magenta]Headers:[/bold magenta]\n{headers_str}\n"
    if body_str:
        # Check if it is HTML or JSON
        if body_str.strip().startswith("<"):
            resp_desc += f"[bold magenta]Body (HTML Content):[/bold magenta]\n{body_str[:300]}... [truncated]"
        else:
            try:
                parsed = json.loads(body_str)
                resp_desc += f"[bold magenta]Body (JSON):[/bold magenta]\n{json.dumps(parsed, indent=2)}"
            except Exception:
                resp_desc += f"[bold magenta]Body:[/bold magenta]\n{body_str}"
                
    print(Panel(resp_desc, title="[bold magenta]RAW RESPONSE[/bold magenta]", border_style="magenta"))

def send_request(
    server_type: str,
    method: str,
    tool_name: Optional[str] = None,
    body: Optional[Dict[str, Any]] = None,
    verbose: bool = False
) -> Dict[str, Any]:
    """
    Sends an HTTP request conforming to the specified server type specification.
    - server_type: 'old' (2025-11-25) or 'new' (2026-07-28)
    - method: MCP method (e.g. 'tools/list', 'tools/call', 'tasks/run', 'tasks/get', 'tasks/cancel')
    - tool_name: Name of tool (required for tools/call and tasks/run)
    - body: Parameters to pass to the tool
    """
    token = get_auth_token()
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
        
    if server_type == "old":
        base_url = "http://127.0.0.1:8025"
        
        # Stateful flow: requires session ID
        session_id = get_session_id()
        if not session_id and method != "initialize":
            # Handshake first
            if verbose:
                print("[yellow]No session found. Running initialize handshake...[/yellow]")
            init_resp = send_request("old", "initialize", verbose=verbose)
            session_id = init_resp.get("sessionId")
            if not session_id:
                raise Exception("Failed to establish session with old server.")
            save_session_id(session_id)
            
        if session_id:
            headers["Mcp-Session-Id"] = session_id
            
        # Map MCP methods to REST endpoints on stateful server
        if method == "initialize":
            url = f"{base_url}/initialize"
            req_body = body or {}
        elif method == "tools/list":
            url = f"{base_url}/tools/list"
            req_body = {}
        elif method == "tools/call":
            url = f"{base_url}/tools/call"
            req_body = {"name": tool_name, "arguments": body or {}}
        elif method.startswith("tasks/"):
            # Old server doesn't support tasks, so we block by running it as tools/call
            if verbose:
                print(f"[yellow]Tasks extension not supported on legacy server. Falling back to synchronous tools/call...[/yellow]")
            url = f"{base_url}/tools/call"
            req_body = {"name": tool_name, "arguments": body or {}}
        else:
            raise ValueError(f"Method {method} not supported on legacy server")
            
        if verbose:
            print_verbose_request(url, "POST", headers, req_body)
            
        resp = requests.post(url, headers=headers, json=req_body)
        
        # Check for invalid session expiration
        if resp.status_code == 400 and "Session" in resp.text:
            if verbose:
                print("[yellow]Session expired or invalid. Re-initializing...[/yellow]")
            delete_session_id()
            return send_request(server_type, method, tool_name, body, verbose)
            
        if verbose:
            print_verbose_response(resp.status_code, dict(resp.headers), resp.text)
            
        if resp.status_code == 401:
            raise PermissionError(resp.headers.get("WWW-Authenticate", "Unauthorized"))
            
        if resp.status_code != 200:
            raise Exception(f"Request failed ({resp.status_code}): {resp.text}")
            
        return resp.json()
        
    elif server_type == "new":
        base_url = "http://127.0.0.1:8026"
        url = f"{base_url}/mcp"
        
        # Stateless flow: Single endpoint with Mcp-Method/Mcp-Name headers and _meta payload
        headers["Mcp-Method"] = method
        if tool_name:
            headers["Mcp-Name"] = tool_name
            
        # Inject stateless protocol version metadata
        req_body = {
            "_meta": {
                "protocolVersion": "2026-07-28",
                "client": {
                    "name": "mcpctl",
                    "version": "1.0.0"
                }
            }
        }
        
        # Inject method-specific arguments/body
        if method == "tools/call":
            req_body["arguments"] = body or {}
            # Check for elicitation state / responses
            if body and "inputResponses" in body:
                req_body["inputResponses"] = body["inputResponses"]
            if body and "requestState" in body:
                req_body["requestState"] = body["requestState"]
        elif method == "tasks/run":
            req_body["arguments"] = body or {}
        elif method in ("tasks/get", "tasks/cancel"):
            if body:
                req_body.update(body)
                
        if verbose:
            print_verbose_request(url, "POST", headers, req_body)
            
        resp = requests.post(url, headers=headers, json=req_body)
        
        if verbose:
            print_verbose_response(resp.status_code, dict(resp.headers), resp.text)
            
        if resp.status_code == 401:
            raise PermissionError(resp.headers.get("WWW-Authenticate", "Unauthorized"))
            
        if resp.status_code != 200:
            raise Exception(f"Request failed ({resp.status_code}): {resp.text}")
            
        return resp.json()
        
    else:
        raise ValueError(f"Unknown server type: {server_type}")
