import os
import sys
import typer

# Adjust path to enable importing from mcpctl sibling directories
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

from cli.commands import tools, auth, tasks, report

app = typer.Typer(
    name="mcpctl",
    help="mcpctl — CLI Developer tool for Model Context Protocol 2.0 demonstration"
)

app.add_typer(tools.app, name="tools")
app.add_typer(auth.app, name="auth")
app.add_typer(tasks.app, name="tasks")
app.add_typer(report.app, name="report")

if __name__ == "__main__":
    app()
