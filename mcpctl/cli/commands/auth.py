import os
import json
import requests
import webbrowser
import typer
import threading
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.parse
from typing import Optional
from rich import print
from rich.panel import Panel
from cli.transport import TOKEN_PATH, send_request, get_auth_token

app = typer.Typer(help="Authenticate and check login status")

received_code = None
server_instance = None

class CallbackHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Suppress logging HTTP requests to clean up terminal output
        return

    def do_GET(self):
        global received_code
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/callback":
            query = urllib.parse.parse_qs(parsed.query)
            code = query.get("code", [None])[0]
            if code:
                received_code = code
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"""
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Login Complete</title>
                    <style>
                        body {
                            font-family: sans-serif;
                            background-color: #0b0f19;
                            color: #f8fafc;
                            display: flex;
                            justify-content: center;
                            align-items: center;
                            height: 100vh;
                            margin: 0;
                        }
                        .container {
                            text-align: center;
                            background-color: #151b2d;
                            border: 1px solid #1e293b;
                            padding: 32px;
                            border-radius: 8px;
                            box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1);
                        }
                        h1 { color: #10b981; }
                    </style>
                </head>
                <body>
                    <div class="container">
                        <h1>Login Successful!</h1>
                        <p>You have successfully authenticated mcpctl. You can close this browser tab now.</p>
                    </div>
                </body>
                </html>
                """)
                # Schedule server shutdown
                threading.Thread(target=lambda: server_instance.shutdown()).start()
                return
                
        self.send_response(404)
        self.end_headers()
        self.wfile.write(b"Not Found")

def run_callback_server():
    global server_instance
    server_address = ("127.0.0.1", 8027)
    server_instance = HTTPServer(server_address, CallbackHandler)
    server_instance.serve_forever()

@app.command("login")
def login(
    server_url: str = typer.Option("http://localhost:8026", "--auth-server", help="OAuth Auth Server URL")
):
    """
    Perform OAuth 2.0 flow to authenticate mcpctl and save access token.
    """
    global received_code
    received_code = None
    
    # Start the callback server on 8027
    print("[cyan]Starting local callback receiver on port 8027...[/cyan]")
    server_thread = threading.Thread(target=run_callback_server)
    server_thread.daemon = True
    server_thread.start()
    
    # Construct authorize URL
    redirect_uri = "http://localhost:8027/callback"
    auth_url = f"{server_url}/oauth/authorize?client_id=mcpctl&redirect_uri={redirect_uri}&response_type=code"
    
    print("\n" + "="*60)
    print("[bold green]OAuth Flow Initiated[/bold green]")
    print(f"Please open your browser and navigate to:\n[underline blue]{auth_url}[/underline blue]")
    print("="*60 + "\n")
    
    # Try to open browser automatically
    try:
        webbrowser.open(auth_url)
    except Exception:
        pass
        
    print("[yellow]Waiting for browser authorization... (Timeout in 60s)[/yellow]")
    
    # Poll for authorization code
    timeout = 60
    start_time = time.time()
    while received_code is None and (time.time() - start_time) < timeout:
        time.sleep(0.5)
        
    if received_code is None:
        print("[bold red]Error: Authentication timed out after 60 seconds.[/bold red]")
        if server_instance:
            server_instance.shutdown()
        raise typer.Exit(1)
        
    print("[green]Authorization code received. Exchanging code for Access Token...[/green]")
    
    # Exchange code for token
    token_url = f"{server_url}/oauth/token"
    try:
        resp = requests.post(token_url, json={"code": received_code, "client_id": "mcpctl"})
        if resp.status_code != 200:
            print(f"[bold red]Failed to exchange token:[/bold red] {resp.text}")
            raise typer.Exit(1)
            
        token_data = resp.json()
        
        # Save token
        os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
        with open(TOKEN_PATH, "w") as f:
            json.dump(token_data, f, indent=2)
            
        print(Panel(
            "[bold green]Authentication Successful![/bold green]\n\n"
            f"Token Saved: [dim]{TOKEN_PATH}[/dim]\n"
            f"Access Token: [cyan]{token_data.get('access_token')}[/cyan]",
            title="[bold green]Success[/bold green]",
            border_style="green"
        ))
    except Exception as e:
        print(f"[bold red]Failed to complete token exchange:[/bold red] {e}")
        raise typer.Exit(1)

@app.command("status")
def status(
    server: str = typer.Option("new", "--server", "-s", help="Server to verify token against (old|new)")
):
    """
    Check the status and validity of the stored authentication token.
    """
    token = get_auth_token()
    if not token:
        print("[bold red]Status: Unauthenticated[/bold red]")
        print("[yellow]No token found. Run 'mcpctl auth login' to authenticate.[/yellow]")
        raise typer.Exit(1)
        
    print(f"Token Path: [cyan]{TOKEN_PATH}[/cyan]")
    print(f"Stored Token: [dim]{token}[/dim]")
    
    # Check if token is accepted by the server by calling tools list
    print(f"[cyan]Verifying token validity against {server.upper()} server...[/cyan]")
    try:
        # Call tools/list which requires authentication
        send_request(server, "tools/list", verbose=False)
        print("[bold green]Status: Authenticated & Valid![/bold green]")
    except PermissionError:
        print("[bold red]Status: Invalid or Expired Token[/bold red]")
        print("[yellow]The server rejected the token. Run 'mcpctl auth login' to refresh.[/yellow]")
    except Exception as e:
        print("[bold yellow]Status: Unknown (Server Unreachable)[/bold yellow]")
        print(f"[dim]Error connecting to server: {e}[/dim]")
