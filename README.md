# Confectionery Inventory + AI Agent (demo project)

Mini inventory system for a small food-ingredients factory (mastic, dyes, powdered sugar),
operated through an AI agent (Telegram, web panel, MCP). Work in progress, built stage by stage.

## Status

- [x] Stage 1: repo, Docker Compose (Postgres 16 + FastAPI), models, migrations, seed
- [x] Stage 2: REST API + tests
- [x] Stage 3: agent with tools (CLI)
- [ ] Stage 4: Telegram bot
- [ ] Stage 5: admin panel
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

All demo data is fictional.
