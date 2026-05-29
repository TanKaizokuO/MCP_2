import json
import typer
from typing import Optional
from rich import print
from rich.table import Table
from rich.panel import Panel
from rich.columns import Columns
from cli.transport import send_request

app = typer.Typer(help="Generate and inspect developer environment reports")

@app.command("generate")
def generate_report(
    server: str = typer.Option("new", "--server", "-s", help="Server type to connect to (old|new)"),
    no_ui: bool = typer.Option(False, "--no-ui", help="Disable HTML component rendering and print raw JSON response"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Print verbose raw request/response information")
):
    """
    Generate the developer environment report. Displays server-rendered HTML UI or raw JSON.
    """
    try:
        res = send_request(server, "tools/call", tool_name="report", body={}, verbose=verbose)
        
        # If user requests raw output or if we are in no-ui mode
        if no_ui:
            print("[cyan]Raw JSON response (--no-ui enabled):[/cyan]")
            print(json.dumps(res, indent=2))
            return
            
        content = res.get("content", [])
        html_text = None
        for item in content:
            if item.get("type") == "text" and item.get("mimeType") == "text/html":
                html_text = item.get("text")
                break
                
        if not html_text:
            print("[yellow]No HTML component found in tool response. Falling back to JSON:[/yellow]")
            print(json.dumps(res, indent=2))
            return
            
        # Parse and render HTML in the terminal using rich!
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html_text, "html.parser")
            
            # Extract header and time
            title_el = soup.find(id="main-title")
            title = title_el.text.strip() if title_el else "Developer Environment Report"
            
            time_el = soup.find(id="report-time")
            report_time = time_el.text.strip() if time_el else ""
            
            print("\n" + "="*80)
            print(f"[bold green]MCP APP: {title.upper()}[/bold green]")
            if report_time:
                print(f"[dim]{report_time}[/dim]")
            print("="*80 + "\n")
            
            # Extract status cards
            cards = soup.find_all(class_="card")
            card_panels = []
            for card in cards:
                title_card = card.find(class_="card-title").text.strip()
                val_card = card.find(class_="card-value").text.strip()
                status_el = card.find(class_="card-status")
                status_text = status_el.text.strip() if status_el else "OK"
                
                # Determine color based on classes
                color = "green"
                if status_el and "status-warning" in status_el.get("class", []):
                    color = "yellow"
                elif status_el and "status-danger" in status_el.get("class", []):
                    color = "red"
                    
                panel_text = f"[bold]{title_card}[/bold]\n\n[bold {color}]{val_card}[/bold {color}]\n[dim]({status_text})[/dim]"
                card_panels.append(Panel(panel_text, border_style=color, expand=True))
                
            if card_panels:
                # Render side-by-side or grid of status cards
                print(Columns(card_panels, equal=True, expand=True))
                print()
                
            # Extract details list
            details_section = soup.find(class_="section")
            if details_section:
                sec_title = details_section.find(class_="section-title").text.strip()
                
                table = Table(title=sec_title, title_style="bold cyan", border_style="cyan", show_header=True)
                table.add_column("Verification Step", style="bold white")
                table.add_column("Status Message", style="dim white")
                table.add_column("Outcome", style="bold")
                
                list_items = details_section.find_all(class_="list-item")
                for item in list_items:
                    item_title = item.find(class_="item-title").text.strip()
                    item_desc = item.find(class_="item-desc").text.strip()
                    badge = item.find(class_="badge")
                    badge_text = badge.text.strip() if badge else "SUCCESS"
                    
                    # Determine color for badge
                    color = "green"
                    if badge and "status-warning" in badge.get("class", []):
                        color = "yellow"
                    elif badge and "status-danger" in badge.get("class", []):
                        color = "red"
                        
                    table.add_row(item_title, item_desc, f"[{color}]{badge_text}[/{color}]")
                    
                print(table)
                print()
                
        except Exception as pe:
            print(f"[yellow]Failed to render HTML component in rich terminal format: {pe}[/yellow]")
            print("[dim]Falling back to printing raw HTML markup...[/dim]")
            print(html_text)
            
    except PermissionError as pe:
        print(f"[bold red]Authentication Error:[/bold red] {pe}")
        print("[yellow]Please login first using: mcpctl auth login[/yellow]")
        raise typer.Exit(1)
    except Exception as e:
        print(f"[bold red]Error generating report:[/bold red] {e}")
        raise typer.Exit(1)
