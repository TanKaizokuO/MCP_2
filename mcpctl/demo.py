import os
import sys
import json
import time
import subprocess
from rich import print
from rich.panel import Panel
from rich.console import Console

console = Console()

def run_command(cmd_args, input_str=None):
    cmd = [".venv/bin/python", "mcpctl/cli/main.py"] + cmd_args
    print(f"[bold cyan]Executing:[/bold cyan] [yellow]mcpctl {' '.join(cmd_args)}[/yellow]")
    
    # Run subprocess
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    
    if input_str:
        stdout, stderr = p.communicate(input=input_str)
    else:
        stdout, stderr = p.communicate()
        
    if p.returncode != 0:
        print(f"[bold red]Command failed with exit code {p.returncode}:[/bold red]")
        if stderr:
            print(f"[red]{stderr}[/red]")
        if stdout:
            print(stdout)
        return False, stdout
    else:
        print(stdout)
        return True, stdout

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(base_dir, "mcp_config.json")
    
    print(Panel(
        "[bold green]Model Context Protocol 2.0 (2026-07-28) CLI & Server Demo[/bold green]\n\n"
        "This script demonstrates the 5 key requirements in the upcoming specification\n"
        "by interacting with the legacy stateful server (port 8025) and stateless server (port 8026).\n\n"
        "[bold yellow]IMPORTANT:[/bold yellow] Make sure BOTH servers are running before starting this demo:\n"
        "  - Terminal 1: make dev-old\n"
        "  - Terminal 2: make dev-new",
        title="[bold green]MCP 2026-07-28 Demo[/bold green]",
        border_style="green"
    ))
    
    # Step 0: Create test mcp_config.json with a credential pattern
    print("[cyan]Step 0: Creating test config file containing a mock Slack API Key...[/cyan]")
    test_config = {
        "server_port": 8026,
        "debug": True,
        "slack_api_token": "xoxb-123456789012-123456789012-123456789012-abcdefghijklmnopqrstuvwx12345678"
    }
    with open(config_path, "w") as f:
        json.dump(test_config, f, indent=4)
    print(f"Created file: [dim]{config_path}[/dim]\n")
    
    # Step 1: Pre-populate token for smooth automated flow
    print("[cyan]Step 1: Setting up mock OAuth Token in ~/.mcpctl/token.json...[/cyan]")
    token_dir = os.path.expanduser("~/.mcpctl")
    os.makedirs(token_dir, exist_ok=True)
    with open(os.path.join(token_dir, "token.json"), "w") as f:
        json.dump({
            "access_token": "mcp_token_secret_12345",
            "token_type": "Bearer",
            "expires_in": 3600
        }, f)
    print("Token initialized. Let's run auth status check.")
    run_command(["auth", "status", "--server", "new"])
    
    input("Press ENTER to proceed to Requirement 1: Stateless Protocol Core...")
    
    # Requirement 1: Stateless Core (Verbose comparison)
    print("\n" + "="*80)
    print("[bold green]DEMO 1: Stateless Protocol Core[/bold green]")
    print("Under the legacy spec, every call needs initialize session ID.")
    print("Under the new spec, every request is self-contained with _meta routing via Mcp-Method/Mcp-Name headers.")
    print("="*80 + "\n")
    
    print("[bold cyan]Comparing Verbose Tools List:[/bold cyan]")
    print("\n[yellow]--- Legacy Server Request (Stateful Headers + REST paths) ---[/yellow]")
    run_command(["tools", "list", "--server", "old", "--verbose"])
    
    print("\n[yellow]--- New Server Request (Stateless headers Mcp-Method + _meta) ---[/yellow]")
    run_command(["tools", "list", "--server", "new", "--verbose"])
    
    input("Press ENTER to proceed to Requirement 2: MCP Apps (Server-Rendered UI)...")
    
    # Requirement 2: MCP Apps
    print("\n" + "="*80)
    print("[bold green]DEMO 2: MCP Apps (Server-Rendered UI)[/bold green]")
    print("The report tool returns an HTML dashboard component. The CLI formats this inside rich layout.")
    print("Passing --no-ui shows the raw JSON returned from the tool.")
    print("="*80 + "\n")
    
    print("[bold cyan]Generating Report with Terminal UI formatting:[/bold cyan]")
    run_command(["report", "generate", "--server", "new"])
    
    print("[bold cyan]Generating Report with --no-ui (Raw JSON):[/bold cyan]")
    run_command(["report", "generate", "--server", "new", "--no-ui"])
    
    input("Press ENTER to proceed to Requirement 4: Tasks Extension (Non-blocking)...")
    
    # Requirement 4: Tasks Extension
    print("\n" + "="*80)
    print("[bold green]DEMO 4: Tasks Extension (Legacy blocking vs Stateless task polling)[/bold green]")
    print("Legacy server: calling 'build' blocks the terminal synchronously for ~5s.")
    print("Stateless server: calling 'build' returns task ID, CLI tracks it via progress bar.")
    print("="*80 + "\n")
    
    print("[bold cyan]Running build on Legacy Server (Blocking):[/bold cyan]")
    run_command(["tasks", "run", "build", "-a", '{"target": "core_module"}', "--server", "old"])
    
    print("[bold cyan]Running build on Stateless Server (Progress Bar):[/bold cyan]")
    run_command(["tasks", "run", "build", "-a", '{"target": "core_module"}', "--server", "new"])
    
    input("Press ENTER to proceed to Requirement 5: Multi Round-Trip Elicitation...")
    
    # Requirement 5: Multi Round-Trip Elicitation
    print("\n" + "="*80)
    print("[bold green]DEMO 5: Multi Round-Trip Elicitation[/bold green]")
    print("Secrets scan encounters credentials. It suspends execution, returns an inputRequiredResult.")
    print("The CLI prompts the user, captures input, and retries the call carrying inputResponses & requestState.")
    print("="*80 + "\n")
    
    print("[bold cyan]Scanning mcp_config.json for Secrets (Accepting prompt with 'yes'):[/bold cyan]")
    # We pass 'yes' via stdin mock
    run_command(["tools", "call", "secrets-scan", f'{{"file_path": "{config_path}"}}', "--server", "new"], input_str="yes\n")
    
    print("[bold cyan]Scanning mcp_config.json for Secrets (Aborting prompt with 'no'):[/bold cyan]")
    # We pass 'no' via stdin mock
    run_command(["tools", "call", "secrets-scan", f'{{"file_path": "{config_path}"}}', "--server", "new"], input_str="no\n")
    
    print(Panel(
        "[bold green]Demo Walkthrough Completed Successfully![/bold green]\n\n"
        "Feel free to test individual commands or run the browser OAuth flow manually using:\n"
        "  [yellow]mcpctl auth login[/yellow]",
        title="[bold green]Finished[/bold green]",
        border_style="green"
    ))

if __name__ == "__main__":
    main()
