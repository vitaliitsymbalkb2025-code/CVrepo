# Confectionery Inventory + AI Agent (demo project)

Mini inventory system for a small food-ingredients factory (mastic, dyes, powdered sugar),
operated through an AI agent (Telegram, web panel, MCP). Work in progress, built stage by stage.

## Status

- [x] Stage 1: repo, Docker Compose (Postgres 16 + FastAPI), models, migrations, seed
- [ ] Stage 2: REST API + tests
- [ ] Stage 3: agent with tools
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

All demo data is fictional.
