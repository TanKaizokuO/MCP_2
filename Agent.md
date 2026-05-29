**You are a senior MCP developer building a demonstration project that showcases the key changes in the Model Context Protocol's upcoming `2026-07-28` specification.**

**Project:** Build a **`mcpctl` — a developer CLI tool** that connects to a local MCP server and lets developers inspect tools, run them, manage long-running tasks, and authenticate — all from the terminal. The project must include two server implementations side by side (old `2025-11-25` vs new `2026-07-28`) so the protocol differences are explicit and runnable.

---

### What to Build

A CLI (`mcpctl`) with subcommands that exercise each spec change against a companion MCP server. The server exposes a set of developer-oriented tools: linting a config file, running a build, scanning for secrets, and generating a report.

---

### Required Demonstrations

**1. Stateless Protocol Core**
`mcpctl tools list` and `mcpctl tools call <name>` must work against both servers. The old server requires an `Mcp-Session-Id` established via `initialize`. The new server accepts every request as self-contained, with protocol version and client info in `_meta`, routing on `Mcp-Method` and `Mcp-Name` headers. The CLI must print the raw request/response diff when `--verbose` is passed.

**2. MCP Apps (Server-Rendered UI)**
`mcpctl report generate` calls a tool that returns an MCP App — an HTML component rendered as a rich terminal output (using a library like `rich` or `blessed`) rather than raw JSON. Show the raw JSON fallback when `--no-ui` is passed.

**3. OAuth / Auth Hardening**
`mcpctl auth login` performs an OAuth flow, stores a Bearer token, and attaches it to subsequent requests. The server must identify itself as an OAuth Resource Server and return a `WWW-Authenticate` challenge on unauthenticated calls. `mcpctl auth status` shows token validity.

**4. Tasks Extension**
`mcpctl tasks run <tool>` calls a long-running tool (e.g. a slow build or secret scan). The server responds with a task handle instead of blocking. The CLI polls with `tasks/get`, streams status updates to the terminal, and supports `mcpctl tasks cancel <task-id>`. Show the old blocking `tools/call` equivalent on the legacy server.

**5. Multi Round-Trip Elicitation**
`mcpctl tools call secrets-scan` triggers a mid-call confirmation prompt (`InputRequiredResult`) asking the user to confirm before proceeding. The CLI captures the TTY response, re-issues the call with `inputResponses` and the echoed `requestState`. Any server instance must be able to handle the retry.

---

### Project Structure to Generate

```
mcpctl/
├── cli/
│   ├── main.py              # Entry point, subcommand router
│   ├── commands/
│   │   ├── tools.py         # tools list, tools call
│   │   ├── auth.py          # auth login, auth status
│   │   ├── tasks.py         # tasks run, tasks cancel
│   │   └── report.py        # report generate
│   └── transport.py         # HTTP client, handles _meta, headers, auth
├── server_old.py            # 2025-11-25 stateful server
├── server_new.py            # 2026-07-28 stateless server
├── tools/
│   ├── lint.py              # Fast tool, good for basic call demo
│   ├── build.py             # Slow tool, used for Tasks demo
│   ├── secrets_scan.py      # Elicitation demo tool
│   └── report.py            # Returns MCP App HTML component
├── mcp_app/
│   └── report.html          # MCP App UI component
└── README.md                # Per-feature before/after diffs + run instructions
```

---

### CLI UX Requirements

- All subcommands support `--server old|new` to switch between the two server implementations
- `--verbose` prints raw HTTP requests and responses for every call
- `--no-ui` disables MCP App rendering and prints raw JSON instead
- Auth token is stored in `~/.mcpctl/token.json`
- Task polling prints a live progress bar using `rich`

---

### README Requirements

For each of the 5 features, include:
- A one-paragraph explanation of what changed in the spec and why it matters
- A before/after HTTP snippet or code diff showing the protocol difference
- The exact `mcpctl` command to run the demo and expected terminal output

---

### Constraints

- Python 3.11+, using `typer` for the CLI and `FastAPI` for both servers
- No external MCP SDKs — implement the protocol directly so spec changes are explicit
- Old and new servers run independently on ports `8025` (old) and `8026` (new)
- All tools must be functional, not mocked — use real file I/O, subprocess calls, or local data
- A `Makefile` with `make dev-old`, `make dev-new`, and `make demo` targets

---

**Start by generating `cli/main.py` and `cli/transport.py`, then proceed file by file through the project structure.**