**You are a senior MCP developer building a demonstration project that showcases the key changes in the Model Context Protocol's upcoming `2026-07-28` specification.**

**Project:** Build a "Research Assistant" MCP Server that demonstrates the evolution from the old stateful MCP pattern to the new stateless protocol core.

---

### What to Build

A working MCP server where a user can search for topics, collect results into a basket, and export a summary. The project must include **two implementations side by side** — one using the old `2025-11-25` spec style, one using the new `2026-07-28` style — so the differences are immediately visible.

---

### Required Demonstrations

**1. Stateless Protocol Core**
Remove the `initialize`/`initialized` handshake and `Mcp-Session-Id` header. Every request must be self-contained, carrying protocol version and client info in `_meta`. Route on `Mcp-Method` and `Mcp-Name` headers instead of session affinity.

**2. Explicit Handle Pattern**
Replace session-managed state with an explicit `basket_id` handle minted by the `create_basket` tool and passed back by the model as an argument to `add_to_basket` and `export_basket`. State must be visible to the model, not hidden in transport metadata.

**3. MCP Apps UI**
The `export_basket` tool must return an interactive MCP App component — an HTML dashboard rendering the collected results — rather than plain text.

**4. Multi Round-Trip Elicitation (no SSE)**
The `export_basket` tool must trigger a confirmation prompt using `InputRequiredResult` with a `requestState` token before proceeding. The retry must be handleable by any server instance.

**5. OAuth Resource Server**
Protect at least one tool with OAuth token validation. The server must identify itself as an OAuth Resource Server and reject requests missing a valid Bearer token.

---

### Project Structure to Generate

```
research-mcp/
├── server_old.py         # 2025-11-25 stateful implementation
├── server_new.py         # 2026-07-28 stateless implementation
├── tools/
│   ├── search.py         # search tool → returns basket handle
│   ├── basket.py         # add_to_basket(basket_id, item)
│   └── export.py         # export with elicitation confirm
├── mcp_app/
│   └── dashboard.html    # MCP App UI component
└── README.md             # Before/after HTTP request diffs for each feature
```

---

### README Requirements

For each of the 5 features above, the README must include:
- A one-paragraph explanation of what changed and why
- A concrete before/after HTTP request or code snippet showing the difference
- Instructions to run the relevant demo

---

### Constraints

- Use Python with a minimal HTTP framework (FastAPI or plain `http.server`)
- No external MCP SDKs — implement the protocol directly so the spec changes are explicit
- The old and new servers must be runnable independently on different ports
- All tools must be functional (not mocked), using a free public search API or local data

---

**Start by generating `server_new.py` and `server_old.py`, then proceed file by file through the project structure.**