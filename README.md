# Confectionery Inventory + AI Agent (demo project)

Mini inventory system for a small food-ingredients factory (mastic, dyes, powdered sugar),
operated through an AI agent (Telegram, web panel, MCP). Work in progress, built stage by stage.

## Status

- [x] Stage 1: repo, Docker Compose (Postgres 16 + FastAPI), models, migrations, seed
- [x] Stage 2: REST API + tests
- [x] Stage 3: agent with tools (CLI)
- [x] Stage 4: Telegram bot
- [x] Stage 5: admin panel
- [ ] Stage 6: MCP server
- [ ] Stage 7: sales site concept + integrations
- [ ] Stage 8: VPS deploy
- [ ] Stage 9: docs + video

## Quick start

```powershell
Copy-Item .env.example .env      # then edit POSTGRES_PASSWORD
docker compose up -d --build
docker compose exec api python -m app.seed
curl http://localhost:8000/health
```

## Agent (stage 3)

The agent talks to the API only (no direct DB access) and can call 8 fixed tools; data-changing tools run
only after you answer "Так". Every call is written to `audit_log`.

```powershell
# one-time: put your Gemini key (https://aistudio.google.com/apikey) into .env as LLM_API_KEY=...
docker compose run --rm agent chat                                  # interactive
docker compose run --rm agent ask "Що треба докупити?"              # one question
docker compose run --rm agent tool get_stock '{"low_only": true}'   # a tool directly, no LLM
docker compose run --rm agent models                                # models available for your key
docker compose run --rm --entrypoint python agent -m pytest -q      # agent tests
```

Provider is switched in `.env` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`): Gemini, Groq, Ollama, ...

## Telegram bot (stage 4)

The same agent behind Telegram (aiogram 3, long polling: no open ports). Security: only user IDs from
`TELEGRAM_ALLOWED_IDS` get answers (strangers are silently ignored and logged), private chats only, the bot refuses
to start with an empty whitelist, and every data-changing action needs a one-time inline button **Так/Ні**.

```powershell
# 1) @BotFather -> /newbot -> put the token into .env as TELEGRAM_BOT_TOKEN=...
# 2) your ID: message the bot once, then:  docker compose logs bot   (line "Denied: telegram user id=...")
#    put it into .env as TELEGRAM_ALLOWED_IDS=123456789 and restart the bot
docker compose up -d --build bot
docker compose logs -f bot
docker compose run --rm --no-deps --entrypoint python bot -m pytest -q    # bot tests
```

## Admin panel (stage 5)

React + Vite + TypeScript, served by nginx at http://localhost:8080: stock, orders (status changes), production
batches, and a chat with the agent (Так/Ні buttons for every data change). You can edit prices, minimum stock and
stock levels, add new raw materials and products (with a recipe), create orders and batches and move statuses in the panel; the agent can do the same through confirmed
tools (`adjust_stock`, `update_item`, `create_batch`, `update_batch_status`, `create_raw_material`, `create_product` with a recipe, plus the earlier ones).

```powershell
# .env needs: ADMIN_PASSWORD (login) and API_SECRET_KEY (>= 16 chars, signs session tokens)
docker compose up -d --build            # db, api, chat, admin, bot
# open http://localhost:8080 and log in with ADMIN_PASSWORD
cd admin; npm install; npm run dev      # optional: dev server on :5173 with the same proxy
docker compose exec api python -m pytest -q                              # backend tests
docker compose run --rm --no-deps --entrypoint python chat -m pytest -q  # agent + chat tests
```

Security decisions:
- The browser never sees `API_ADMIN_TOKEN`, the LLM key or any other secret. It logs in with the password and gets a
  signed token (HMAC-SHA256, 8 h expiry, kept in `sessionStorage`); the API accepts it as `Authorization: Bearer`.
- Login is rate-limited (5 failures / 5 min) and every attempt is written to the audit log; empty password or a weak
  `API_SECRET_KEY` disables login (fail closed).
- nginx proxies `/api` and `/chat`, so the browser talks to one origin (no CORS) and a strict CSP applies.
- The `chat` service does not know the password or the signing key: it asks the API (`/auth/me`) whether a token is valid.
- Agent writes still need a one-time confirmation token and an explicit "Так" click; status changes in tables
  ask for confirmation too.

All demo data is fictional.
