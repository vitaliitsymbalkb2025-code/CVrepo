# Confectionery Inventory + AI Agent (demo project)

Mini inventory system for a small food-ingredients factory (mastic, dyes, powdered sugar),
operated through an AI agent (Telegram, web panel, MCP). Work in progress, built stage by stage.

## Status

- [x] Stage 1: repo, Docker Compose (Postgres 16 + FastAPI), models, migrations, seed
- [x] Stage 2: REST API + tests
- [x] Stage 3: agent with tools (CLI)
- [x] Stage 4: Telegram bot
- [x] Stage 5: admin panel
- [x] Stage 6: MCP server
- [x] Stage 7: sales site concept + integrations
- [x] Stage 8: VPS deploy (prepared: see [deploy/README.md](deploy/README.md); goes live once the server exists)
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

## Sales site concept (stage 7)

"Aurora" is an invented product line; the site is a concept demo (footer on every page, `noindex`, no real brand assets).
Open http://localhost:8081 after `docker compose up -d --build site`. The seed adds the Aurora products
(`docker compose exec api python -m app.seed`, safe to re-run).

**Flow:** site -> `POST /public/orders` (order + customer + delivery data + pending payment in the accounting DB, source `website`)
-> checkout -> signed payment callback -> order `confirmed` -> back office moves it on (panel / agent / bot) -> on `shipped`
a Nova Poshta waybill (TTN) is created automatically -> the customer sees status and tracking on `/order/<id>?t=<token>`.

| Integration | Demo mode (no keys, default) | Real mode |
|---|---|---|
| Payments | `PAYMENTS_MODE=mock`: built-in test checkout that produces a correctly signed callback | `PAYMENTS_MODE=liqpay` + `LIQPAY_PUBLIC_KEY/PRIVATE_KEY`; always `sandbox=1` (test cards only) |
| Nova Poshta | `SHIPPING_MODE=mock`: built-in city list, fake TTN, tracking follows the order status | `SHIPPING_MODE=nova_poshta` + `NP_API_KEY` and the sender refs (see `.env.example`) |
| Prom.ua feed | `GET /feed/prom.yml` (YML, built with an XML library so text is escaped) | same |

Security decisions (good interview material):
- **Separate public API** (`/public/*`) with its own strict schemas; no API key or admin token exists in the browser bundle.
- The site's nginx proxies **only** `/api/public/*`, the payment webhook and the feed; admin routes are not reachable through it (tested: `/api/orders` -> 404).
- Prices and totals are computed on the server from the database; the client sends only `sku` + `qty` (unknown fields are rejected).
- Orders are viewable only with an unguessable per-order token (same 404 for wrong id and wrong token).
- Payment callbacks: HMAC-style signature check (SHA-1 `private + data + private`, constant-time compare), amount/currency must match the stored payment, processing is idempotent.
- Rate limits: nginx `limit_req` + an in-memory per-IP limiter on order creation (5 per 10 min). Single-instance only; use Redis for several.
- CSP allows form posts only to our origin and `www.liqpay.ua`.
- Known limits: the real LiqPay and Nova Poshta paths are implemented from the public API docs but were not run against live accounts
  (the mock paths and the request shape are covered by tests); the Prom.ua feed has no pictures (the demo art is SVG).

**Site pages (stage 7b):** home with a colour fan (shade card) as the hero, catalog with live search, category / availability
filters and sorting (state kept in the URL, so filtered views are linkable), product pages with usage, storage and related
products, cart, checkout, order status page, delivery & payment, about, FAQ. Search is client-side over the small catalog
(title, shade, category, SKU; every typed word must match). Accessibility: skip link, visible focus, labelled controls,
`prefers-reduced-motion` respected. The seed now has 12 Aurora products across 4 categories.

