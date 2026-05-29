import json
import sys
import typer
from typing import Optional
from rich import print
from rich.table import Table
from rich.panel import Panel
from cli.transport import send_request

app = typer.Typer(help="Inspect and call MCP tools")

@app.command("list")
def list_tools(
    server: str = typer.Option("new", "--server", "-s", help="Server type to connect to (old|new)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print verbose raw request/response information")
):
    """
    List all available tools on the target MCP server.
    """
    try:
        res = send_request(server, "tools/list", verbose=verbose)
        tools = res.get("tools", [])
        
        if not tools:
            print("[yellow]No tools returned by the server.[/yellow]")
            return
            
        table = Table(title=f"Available Tools ({server.upper()} Server)", border_style="cyan")
        table.add_column("Tool Name", style="bold green")
        table.add_column("Description", style="white")
        table.add_column("Input Schema", style="dim white")
        
        for t in tools:
            schema_str = json.dumps(t.get("inputSchema", {}), indent=2)
            table.add_row(t.get("name"), t.get("description"), schema_str)
            
        print(table)
    except PermissionError as pe:
        print(f"[bold red]Authentication Error:[/bold red] {pe}")
        print("[yellow]Please login first using: mcpctl auth login[/yellow]")
        raise typer.Exit(1)
    except Exception as e:
        print(f"[bold red]Error listing tools:[/bold red] {e}")
        raise typer.Exit(1)

@app.command("call")
def call_tool(
    name: str = typer.Argument(..., help="Name of the tool to execute"),
    args: Optional[str] = typer.Argument(None, help="Arguments passed to the tool as a JSON string (e.g. '{\"file_path\": \"foo.json\"}')"),
    server: str = typer.Option("new", "--server", "-s", help="Server type to connect to (old|new)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print verbose raw request/response information")
):
    """
    Execute an MCP tool by name with arguments.
    """
    # Parse arguments
    arguments = {}
    if args:
        try:
            arguments = json.loads(args)
        except json.JSONDecodeError as jde:
            print(f"[bold red]Failed to parse arguments JSON:[/bold red] {jde}")
            raise typer.Exit(1)
            
    try:
        # Loop for handling elicitation prompts
        current_args = arguments
        input_responses = None
        request_state = None
        
        while True:
            # Prepare payload for call
            payload = {}
            if current_args:
                payload.update(current_args)
                
            if input_responses is not None:
                payload["inputResponses"] = input_responses
            if request_state is not None:
                payload["requestState"] = request_state
                
            res = send_request(server, "tools/call", tool_name=name, body=payload, verbose=verbose)
            
            # Check for Multi-Round-Trip Elicitation
            if isinstance(res, dict) and res.get("type") == "inputRequired":
                print(Panel(
                    f"[bold yellow]PROMPT:[/bold yellow] {res.get('prompt')}",
                    title="[bold yellow]Input Required (Elicitation)[/bold yellow]",
                    border_style="yellow"
                ))
                
                # Capture terminal response
                user_input = input("Response: ")
                
                # Update loop state to re-submit
                field_name = res.get("field", "confirm")
                input_responses = {field_name: user_input}
                request_state = res.get("requestState")
                
                # Continue loop to send input responses back
                continue
                
            # Otherwise, it's a final response
            content = res.get("content", [])
            for item in content:
                if item.get("type") == "text":
                    mime = item.get("mimeType", "text/plain")
                    text = item.get("text", "")
                    if mime == "text/html":
                        print("[bold green]Returned server-rendered HTML UI:[/bold green]")
                        print(text)
                    else:
                        print(text)
                else:
                    print(item)
            break
            
    except PermissionError as pe:
        print(f"[bold red]Authentication Error:[/bold red] {pe}")
        print("[yellow]Please login first using: mcpctl auth login[/yellow]")
        raise typer.Exit(1)
    except Exception as e:
        print(f"[bold red]Error calling tool '{name}':[/bold red] {e}")
        raise typer.Exit(1)
