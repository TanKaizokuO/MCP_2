# `mcpctl` — Model Context Protocol 2.0 (2026-07-28) CLI & Servers Demo

This project showcases the differences between the current **Model Context Protocol `2025-11-25`** specification and the upcoming **`2026-07-28`** specification.

It includes:
- **`mcpctl`**: A developer CLI tool to inspect tools, run tasks, generate reports, and authenticate.
- **`server_old.py`**: A stateful FastAPI-based server adhering to the `2025-11-25` specification (running on port `8025`).
- **`server_new.py`**: A stateless FastAPI-based server adhering to the `2026-07-28` specification (running on port `8026`).

---

## Technical Features & Spec Diffs

### 1. Stateless Protocol Core

**What Changed & Why It Matters:**
In the legacy `2025-11-25` specification, clients were required to establish stateful connections via an initial handshake (`/initialize`) to obtain a unique session ID. Subsequent requests required this session ID to maintain affinity, which limited server horizontal scalability and increased state management complexity. The new `2026-07-28` specification introduces a completely stateless core. There is no initialization handshake. Every request is fully self-contained, enclosing protocol metadata and client details in a `_meta` root field. Routing is performed dynamically using the `Mcp-Method` and `Mcp-Name` HTTP headers.

#### Protocol Snippets:

**Legacy (2025-11-25):**
1. Handshake request:
   ```http
   POST /initialize HTTP/1.1
   Content-Type: application/json

   {
     "clientInfo": { "name": "mcpctl", "version": "1.0.0" }
   }
   ```
2. Subsequent list tools request:
   ```http
   POST /tools/list HTTP/1.1
   Mcp-Session-Id: sess_9f2a8c3d10ab
   ```

**Upcoming Stateless (2026-07-28):**
1. Self-contained list tools request:
   ```http
   POST /mcp HTTP/1.1
   Mcp-Method: tools/list
   Authorization: Bearer mcp_token_secret_12345
   Content-Type: application/json

   {
     "_meta": {
       "protocolVersion": "2026-07-28",
       "client": { "name": "mcpctl", "version": "1.0.0" }
     }
   }
   ```

#### Run CLI Command:
Run the list tool subcommand with `--verbose` to inspect the raw headers:
```bash
.venv/bin/python mcpctl/cli/main.py tools list --server new --verbose
```
*Expected Terminal Output:*
Displays the `RAW REQUEST` panel showing the headers `Mcp-Method: tools/list` and the `_meta` field in the request body, followed by the tool schemas in a table.

---

### 2. MCP Apps (Server-Rendered UI)

**What Changed & Why It Matters:**
Traditionally, MCP tools returned only plain text or raw JSON structured data. This forced the client application or model to construct a visual representation. The upcoming specification introduces **MCP Apps**, which allows servers to render and return complete UI modules (as HTML components) inside the tool response. This enables the server to supply a rich, interactive user interface directly to the user.

#### Protocol Snippets:

**Legacy (2025-11-25):**
```json
{
  "content": [
    {
      "type": "text",
      "text": "Report: 0 lint errors, 0 secrets, build duration 5.6s."
    }
  ]
}
```

**Upcoming Stateless (2026-07-28):**
```json
{
  "content": [
    {
      "type": "text",
      "mimeType": "text/html",
      "text": "<!DOCTYPE html><html>...<div class=\"card\">...</div></html>"
    }
  ]
}
```

#### Run CLI Command:
Generate the report app or see the fallback JSON structure:
```bash
# Rendered HTML dashboard
.venv/bin/python mcpctl/cli/main.py report generate --server new

# Raw JSON fallback response
.venv/bin/python mcpctl/cli/main.py report generate --server new --no-ui
```
*Expected Terminal Output:*
Displays a formatted color terminal dashboard showing card statuses and checkmark metrics (parsed from the HTML template). `--no-ui` outputs the raw JSON payload.

---

### 3. OAuth / Auth Hardening

**What Changed & Why It Matters:**
Legacy MCP did not specify a standard authentication framework, leaving security to custom transport headers or local token files. The new specification hardens security by designating the MCP server as an OAuth 2.0 Resource Server. Unauthenticated requests are rejected with a standard `WWW-Authenticate` challenge header, and clients must authenticate using an OAuth Authorization Code Flow to secure a Bearer token.

#### Protocol Snippets:

**Unauthenticated Challenge:**
```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="mcp", error="invalid_token", error_description="Access token required"
```

**Authenticated Request:**
```http
POST /mcp HTTP/1.1
Authorization: Bearer mcp_token_secret_12345
Mcp-Method: tools/list
```

#### Run CLI Command:
Verify the OAuth workflow:
```bash
# Perform interactive login
.venv/bin/python mcpctl/cli/main.py auth login

# Check authentication status
.venv/bin/python mcpctl/cli/main.py auth status --server new
```
*Expected Terminal Output:*
`auth login` spins up a temporary receiver, opens a browser to the consent screen, and outputs the saved token. `auth status` outputs confirmation that the token was accepted by the server.

---

### 4. Tasks Extension (Non-Blocking Tasks)

**What Changed & Why It Matters:**
In the old protocol, calling a tool was a blocking operation. If a tool executed a long-running compile, docker build, or large test run, the HTTP connection had to remain open, risking timeouts. The new specification adds a **Tasks Extension**, allowing long-running operations to start immediately, return an accepted status with a `taskId`, and poll progress incrementally using `tasks/get`. It also allows clients to issue a `tasks/cancel` to abort active workloads.

#### Protocol Snippets:

**Task Start Response:**
```json
{
  "status": "accepted",
  "taskId": "task_build_f4a108b2"
}
```

**Task Poll Response (`tasks/get`):**
```json
{
  "status": "running",
  "progress": 45,
  "message": "Compiling source code files..."
}
```

#### Run CLI Command:
Run the long-running build task:
```bash
# Legacy (blocks synchronously for 5 seconds)
.venv/bin/python mcpctl/cli/main.py tasks run build --server old

# Stateless New (returns taskId and displays a live Rich progress bar)
.venv/bin/python mcpctl/cli/main.py tasks run build --server new
```
*Expected Terminal Output:*
The new server starts a background thread. The CLI prints a progress bar with percentages and compiler stage messages. Pressing `Ctrl+C` will issue a cancellation request to abort the thread on the server.

---

### 5. Multi Round-Trip Elicitation

**What Changed & Why It Matters:**
If a tool required user confirmation or supplementary input midway through execution, there was no standard way to pause and prompt the user. The new specification introduces a stateless elicitation protocol: the server returns an `InputRequiredResult` specifying a question and a base64-encoded `requestState` containing the execution context. The client captures the terminal response and re-issues the tool call, passing the response inside `inputResponses` and echoing the `requestState`. Any server instance can reconstruct the execution state and continue processing.

#### Protocol Snippets:

**Elicitation Response:**
```json
{
  "type": "inputRequired",
  "requestState": "eyJmaWxlX3BhdGgiOiAiL21jcF9jb25maWcuanNvbiIsICJmb3VuZF9zZWNyZXRzIjogW119",
  "prompt": "WARNING: Secrets scan detected potential secrets. Proceed? (yes/no)",
  "field": "confirm"
}
```

**Resumed Retry Request:**
```json
{
  "arguments": { "file_path": "mcp_config.json" },
  "inputResponses": { "confirm": "yes" },
  "requestState": "eyJmaWxlX3BhdGgiOiAiL21jcF9jb25maWcuanNvbiIsICJmb3VuZF9zZWNyZXRzIjogW119",
  "_meta": { "protocolVersion": "2026-07-28" }
}
```

#### Run CLI Command:
Call the secrets scanner on a file containing API keys:
```bash
.venv/bin/python mcpctl/cli/main.py tools call secrets-scan '{"file_path": "mcp_config.json"}' --server new
```
*Expected Terminal Output:*
The CLI prints a warning panel asking for confirmation. If you type `yes`, it finishes the scan and reports details. If you type `no`, it aborts.

---

## Getting Started & Installation

### 1. Prerequisites
- Python 3.11+
- Virtualenv package

### 2. Quick Setup
Run the following commands in the workspace root:

```bash
# Create virtual environment & install dependencies
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

*(Note: dependencies include: `fastapi`, `uvicorn`, `typer`, `rich`, `requests`, `beautifulsoup4`)*

### 3. Running the Servers
Open two terminal windows:

*Terminal 1 (Legacy Server):*
```bash
make dev-old
```

*Terminal 2 (New Server):*
```bash
make dev-new
```

### 4. Running the Walkthrough Demo
Once both servers are running, start the interactive demo:
```bash
make demo
```
This walkthrough script will run the appropriate `mcpctl` subcommands for all 5 requirements, print explanations, and display terminal diffs.
