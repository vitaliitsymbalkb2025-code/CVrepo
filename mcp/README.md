# MCP server (stage 6)

Gives Claude Desktop / Claude Code access to the stock system through the same validated tools as the agent
(`get_stock`, `check_order_feasibility`, `create_order`, ...). Transport: stdio (the client starts the process).

## Design (for the interview)
- **No new logic**: tool definitions, argument validation and the REST client are imported from `agent/`. MCP only exposes them.
- **No SQL, no database access**: only the backend REST API with the API key. Unknown arguments are rejected (`extra=forbid`).
- **Changes need confirmation, enforced in code**: a writing tool only *proposes* (returns a summary + one-time token).
  Nothing is written until `confirm_action(token)`. Tokens are single-use and expire in 5 minutes. On top of that,
  Claude Desktop asks the human to approve each tool call, so the user sees the summary and the confirm separately.
- **Audit**: every call goes to `audit_log` with actor `agent:mcp` (`mcp.read.*`, `mcp.propose.*`, `mcp.write.*` with `confirmed`
  true/false) plus the client name. If the audit log is unreachable the server refuses to act.
- **No secrets in client config**: the server reads `API_ADMIN_TOKEN` from the repo `.env` itself.

## Setup (once)
```powershell
cd C:\ProjectCV\mcp
uv venv
uv pip install -r pyproject.toml --extra dev
.venv\Scripts\python -m pytest -q          # unit tests
.venv\Scripts\python smoke.py              # live check against the running API (changes nothing)
```
Requires `docker compose up -d` (API on localhost:8000).

## Claude Desktop
Edit `%APPDATA%\Claude\claude_desktop_config.json` (Settings -> Developer -> Edit Config), then fully restart Claude Desktop:
```json
{
  "mcpServers": {
    "confectionery": {
      "command": "C:\\ProjectCV\\mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "confectionery_mcp"],
      "env": { "PYTHONPATH": "C:\\ProjectCV\\mcp" }
    }
  }
}
```

## Claude Code
```powershell
claude mcp add confectionery --env PYTHONPATH=C:\ProjectCV\mcp -- C:\ProjectCV\mcp\.venv\Scripts\python.exe -m confectionery_mcp
```

## Try it
"Що закінчується на складі?", "Чи вистачить сировини на замовлення №7?", "Створи замовлення для Cake Studio на 2 мастики" (it shows
the summary first; confirm to execute).
