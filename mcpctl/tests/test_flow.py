import os
import sys
import subprocess
import json
from rich import print

def run_cmd(args, input_str=None):
    cmd = [".venv/bin/python", "mcpctl/cli/main.py"] + args
    print(f"[cyan]Testing command: mcpctl {' '.join(args)}[/cyan]")
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if input_str:
        out, err = p.communicate(input=input_str)
    else:
        out, err = p.communicate()
        
    return p.returncode, out, err

def main():
    print("[yellow]Starting mcpctl Automated Test Suite...[/yellow]")
    
    # 1. Setup Auth Token
    token_dir = os.path.expanduser("~/.mcpctl")
    os.makedirs(token_dir, exist_ok=True)
    with open(os.path.join(token_dir, "token.json"), "w") as f:
        json.dump({
            "access_token": "mcp_token_secret_12345",
            "token_type": "Bearer",
            "expires_in": 3600
        }, f)
        
    # Create test config for secrets scan
    with open("mcp_config.json", "w") as f:
        json.dump({"api_key": "xoxb-123456789012-123456789012-123456789012-abcdefghijklmnopqrstuvwx12345678"}, f)

    # Test 1: Auth Status
    code, out, err = run_cmd(["auth", "status", "--server", "new"])
    assert code == 0, f"auth status failed: {err}"
    assert "Authenticated & Valid" in out, "Auth status verify failed"
    print("[green]✔ Test 1: Auth Status Passed[/green]")

    # Test 2: Tools List (Old)
    code, out, err = run_cmd(["tools", "list", "--server", "old"])
    assert code == 0, f"tools list (old) failed: {err}"
    assert "lint" in out and "build" in out, "Tools list (old) content mismatch"
    print("[green]✔ Test 2: Tools List (Old) Passed[/green]")

    # Test 3: Tools List (New)
    code, out, err = run_cmd(["tools", "list", "--server", "new"])
    assert code == 0, f"tools list (new) failed: {err}"
    assert "secrets-scan" in out and "report" in out, "Tools list (new) content mismatch"
    print("[green]✔ Test 3: Tools List (New) Passed[/green]")

    # Test 4: Report Generate (HTML app parsed)
    code, out, err = run_cmd(["report", "generate", "--server", "new"])
    assert code == 0, f"report generate failed: {err}"
    assert "Config File Linting" in out and "Outcome" in out, "Report layout mismatch"
    print("[green]✔ Test 4: Report Generate Passed[/green]")

    # Test 5: Tasks Run Build (New, non-blocking progress bar)
    code, out, err = run_cmd(["tasks", "run", "build", "-a", '{"target": "test_lib"}', "--server", "new"])
    assert code == 0, f"tasks run build (new) failed: {err}"
    assert "Task completed successfully" in out and "Successfully built target" in out, "Task execution failed"
    print("[green]✔ Test 5: Tasks Run Build (New Server) Passed[/green]")

    # Test 6: Tools Call Elicitation (secrets-scan)
    # We pipe 'yes' into it
    code, out, err = run_cmd(["tools", "call", "secrets-scan", '{"file_path": "mcp_config.json"}', "--server", "new"], input_str="yes\n")
    assert code == 0, f"secrets-scan call failed: {err}"
    assert "Scan completed" in out and "findings" in out, f"Elicitation check failed. Output: {out}"
    print("[green]✔ Test 6: Multi-Round-Trip Elicitation Passed[/green]")

    print("\n[bold green]ALL TESTS PASSED SUCCESSFULLY![/bold green]")
    sys.exit(0)

if __name__ == "__main__":
    main()
