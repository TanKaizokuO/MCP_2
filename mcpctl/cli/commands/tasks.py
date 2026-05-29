import json
import time
import typer
from typing import Optional
from rich import print
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.panel import Panel
from cli.transport import send_request

app = typer.Typer(help="Manage and run long-running MCP tasks")

@app.command("run")
def run_task(
    tool: str = typer.Argument(..., help="Name of the tool to run as a task (e.g. 'build')"),
    args: Optional[str] = typer.Option(None, "--args", "-a", help="JSON arguments for the tool"),
    server: str = typer.Option("new", "--server", "-s", help="Server type to connect to (old|new)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print verbose raw request/response information")
):
    """
    Run a long-running tool as a task and monitor its progress.
    """
    # Parse arguments
    arguments = {}
    if args:
        try:
            arguments = json.loads(args)
        except json.JSONDecodeError as jde:
            print(f"[bold red]Failed to parse arguments JSON:[/bold red] {jde}")
            raise typer.Exit(1)
            
    if server == "old":
        # Legacy server: run tool synchronously (blocking call)
        print("[yellow]Legacy server does not support tasks/run. Executing synchronously as tools/call...[/yellow]")
        print("[cyan]Waiting for server response...[/cyan]")
        
        start_time = time.time()
        try:
            res = send_request("old", "tools/call", tool_name=tool, body=arguments, verbose=verbose)
            elapsed = time.time() - start_time
            print(f"\n[bold green]Completed in {elapsed:.2f}s[/bold green]")
            
            content = res.get("content", [])
            for item in content:
                if item.get("type") == "text":
                    print(item.get("text", ""))
        except PermissionError as pe:
            print(f"[bold red]Authentication Error:[/bold red] {pe}")
            raise typer.Exit(1)
        except Exception as e:
            print(f"[bold red]Error running tool synchronously:[/bold red] {e}")
            raise typer.Exit(1)
            
    elif server == "new":
        # New server: run tool in non-blocking background mode
        try:
            res = send_request("new", "tasks/run", tool_name=tool, body=arguments, verbose=verbose)
            task_id = res.get("taskId")
            status = res.get("status")
            
            if not task_id:
                print(f"[bold red]Failed to start task. Response:[/bold red] {res}")
                raise typer.Exit(1)
                
            print(f"[green]Task started on server.[/green] Task ID: [bold cyan]{task_id}[/bold cyan]")
            
            # Start polling loop with progress bar
            with Progress(
                SpinnerColumn(spinner_name="dots"),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(bar_width=40, finished_style="green"),
                TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
                TimeElapsedColumn(),
            ) as progress:
                
                pb_task = progress.add_task(f"[cyan]Running {tool}...", total=100)
                
                try:
                    while True:
                        time.sleep(0.5)
                        # Poll status
                        poll_res = send_request("new", "tasks/get", body={"taskId": task_id}, verbose=verbose)
                        
                        task_status = poll_res.get("status", "unknown")
                        pct = poll_res.get("progress", 0)
                        msg = poll_res.get("message", "")
                        
                        progress.update(
                            pb_task,
                            completed=pct,
                            description=f"[cyan]Status: {task_status.upper()} - {msg}"
                        )
                        
                        if task_status in ("completed", "finished"):
                            progress.stop()
                            print(f"\n[bold green]Task completed successfully![/bold green]")
                            print(Panel(
                                poll_res.get("result") or "No result message returned.",
                                title="[bold green]Task Output[/bold green]",
                                border_style="green"
                            ))
                            break
                        elif task_status == "cancelled":
                            progress.stop()
                            print(f"\n[bold yellow]Task cancelled.[/bold yellow]")
                            break
                        elif task_status == "failed":
                            progress.stop()
                            print(f"\n[bold red]Task failed.[/bold red]")
                            print(f"[red]Details: {msg}[/red]")
                            break
                            
                except KeyboardInterrupt:
                    progress.stop()
                    print("\n[yellow]KeyboardInterrupt detected. Requesting task cancellation...[/yellow]")
                    cancel_res = send_request("new", "tasks/cancel", body={"taskId": task_id}, verbose=verbose)
                    print(f"[bold red]Cancellation sent:[/bold red] Status: {cancel_res.get('status')}")
                    raise typer.Exit(0)
                    
        except PermissionError as pe:
            print(f"[bold red]Authentication Error:[/bold red] {pe}")
            raise typer.Exit(1)
        except Exception as e:
            print(f"[bold red]Error running task:[/bold red] {e}")
            raise typer.Exit(1)

@app.command("cancel")
def cancel_task(
    task_id: str = typer.Argument(..., help="The task ID to cancel"),
    server: str = typer.Option("new", "--server", "-s", help="Server type to connect to (old|new)"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print verbose raw request/response information")
):
    """
    Cancel an active task on the server.
    """
    if server == "old":
        print("[bold red]Legacy server does not support background tasks.[/bold red]")
        raise typer.Exit(1)
        
    try:
        res = send_request("new", "tasks/cancel", body={"taskId": task_id}, verbose=verbose)
        print(f"Cancellation request sent for task [bold cyan]{task_id}[/bold cyan].")
        print(f"Server Response Status: [bold red]{res.get('status')}[/bold red]")
    except Exception as e:
        print(f"[bold red]Failed to cancel task:[/bold red] {e}")
        raise typer.Exit(1)
