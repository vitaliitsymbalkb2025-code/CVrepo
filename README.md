# Confectionery Inventory + AI Agent

A small inventory and order system for a (fictional) food-ingredients workshop: mastic, dyes, powdered sugar.
It is operated through an **AI agent** from Telegram, a web panel and Claude Desktop (MCP), and it has a concept
sales site wired into the same database. Built as a demo for a DevOps / Full Stack (AI agents) role; all data is invented.

**Live demo:** site https://cv-demo.tail5134a6.ts.net, admin panel `:8443` (login required), status page `:10000`.
Video walkthrough: script in [docs/video-script.md](docs/video-script.md); the motion-design video itself is built from code in [video/](video/) (Remotion).

> Language note: code, comments and this README are in English; the agent, bot, panel and site speak Ukrainian.

## Screenshots

| Sales site (concept) | Catalog |
|---|---|
| ![Aurora home](docs/img/site-home.jpg) | ![Aurora catalog](docs/img/site-catalog.jpg) |

| Admin dashboard | Agent proposes a change and waits for "Так" |
|---|---|
| ![Dashboard](docs/img/admin-dashboard.jpg) | ![Agent confirmation](docs/img/admin-agent-confirm.jpg) |

## Architecture

```mermaid
flowchart LR
  subgraph Clients
    TG[Telegram bot<br/>aiogram, whitelist]
    ADM[Admin panel<br/>React + Vite]
    CD[Claude Desktop<br/>MCP server]
    WEB[Sales site 'Aurora'<br/>React + Vite]
  end
  subgraph Agent
    AG[Agent core<br/>fixed tools + Так/Ні confirmation]
    LLM[(LLM via OpenAI-compatible API<br/>Gemini / Groq / Ollama)]
  end
  API[FastAPI + SQLAlchemy 2<br/>validation, auth, audit_log]
  DB[(PostgreSQL 16)]
  EXT[LiqPay sandbox · Nova Poshta · Prom.ua feed]
  TG --> AG
  ADM -->|/chat| AG
  CD --> AG
  AG <--> LLM
  AG -->|REST only| API
  ADM -->|/api| API
  WEB -->|/api/public| API
  API --> DB
  API <--> EXT
```

Everything goes through one API. The agent has no database access and cannot run arbitrary SQL: it can only call a
fixed set of validated tools (stock, order feasibility from recipes, purchase suggestions, production plan, sales
report, create/update orders and batches, and so on).

### Deployment

```mermaid
flowchart LR
  I((Internet)) -->|HTTPS| TS[Tailscale Funnel]
  TS --> N[nginx: site / admin]
  N --> A[api + chat + bot]
  A --> P[(Postgres)]
  GH[GitHub push to main] --> R[self-hosted runner on the VM]
  R -->|docker compose up| N
  K[Uptime Kuma] -.monitors.-> N
  C[cron: daily pg_dump] -.-> P
```

Ubuntu 24.04 VM (VirtualBox) with Docker Compose. The VM has no public IP and no open inbound ports: Tailscale Funnel
is an outbound tunnel that terminates HTTPS. Full runbook, including the Caddy + VPS variant: [deploy/README.md](deploy/README.md).

## Run it with one command

You need Docker Desktop (or Docker Engine + Compose v2).

```powershell
Copy-Item .env.example .env      # edit POSTGRES_PASSWORD, API_SECRET_KEY, API_ADMIN_TOKEN, ADMIN_PASSWORD, LLM_API_KEY
docker compose up -d --build
```

Then seed the demo data and open the apps:

```powershell
docker compose exec api python -m app.seed
# admin panel http://localhost:8080 (ADMIN_PASSWORD) · site http://localhost:8081 · API docs http://localhost:8000/docs
```

The site works without payment or delivery keys (`PAYMENTS_MODE=mock`, `SHIPPING_MODE=mock`). The agent needs a Gemini
key from https://aistudio.google.com/apikey in `.env` as `LLM_API_KEY`. The Telegram bot needs `TELEGRAM_BOT_TOKEN`
and `TELEGRAM_ALLOWED_IDS`; without them only that one container stops.

Tests: `docker compose exec api python -m pytest -q`, and `docker compose run --rm --no-deps --entrypoint python chat -m pytest -q`.

## Repository layout

| Folder | What it is |
|---|---|
| `backend/` | FastAPI, models, Alembic migrations, REST API, reports, tests |
| `agent/` | Agent core, tools, LLM client, CLI, HTTP endpoint for the panel |
| `bot/` | Telegram bot (aiogram 3) over the agent |
| `mcp/` | MCP server for Claude Desktop / Claude Code (propose, then confirm) |
| `admin/` | React admin panel with chat |
| `site/` | Sales site concept "Aurora" |
| `deploy/` | Server hardening, backup/restore, deploy scripts, Caddyfile, runner install |
| `.github/workflows/` | CI/CD |

## Security decisions

- **Secrets only in `.env`** (git-ignored; `.env.example` has no values). The browser never sees API tokens or the LLM key.
- **Agent safety:** fixed tools with schema validation, no free-form SQL; every data-changing call is only *proposed*
  and runs after an explicit "Так" with a one-time confirmation token enforced in code, not in the prompt;
  every call is written to `audit_log`.
- **Access control:** API key / signed session token (HMAC-SHA256, 8 h) for the admin API, rate-limited login that
  fails closed, Telegram whitelist (strangers are ignored and logged), private chats only.
- **Public surface is minimal:** the site's nginx proxies only `/api/public/*`, the payment webhook and the feed;
  prices are computed on the server; orders are visible only with an unguessable per-order token; payment callbacks
  are signature-checked, amount-checked and idempotent; strict CSP; `noindex` on the concept site.
- **Server:** SSH by keys only, no root login, `ufw`, `fail2ban`, automatic security updates, containers on an internal
  network with localhost-only ports, daily `pg_dump` with 14-day retention, Uptime Kuma monitoring.
- **Deploy pipeline:** a push to `main` runs tests and deploys through a self-hosted runner on the VM, so no SSH key
  or server address is stored in GitHub.
- **Privacy:** only fictional data, because a free LLM tier may use requests for training. Payments are test mode only.

## What I would do next

- Run the real LiqPay and Nova Poshta paths against live sandbox accounts (only the mock paths are tested end to end).
- Move the in-memory rate limiter to Redis for more than one API instance.
- Add roles in the admin panel (read-only vs editor) and per-user audit.
- Off-site encrypted backups and a restore drill in CI.
- Evaluate the agent: a fixed set of Ukrainian questions with expected tool calls, run on every model change.
- Product pictures in the Prom.ua feed, Telegram order notifications for the back office.

## Status

All 9 stages are done: repo and models, REST API + tests, agent, Telegram bot, admin panel, MCP server, sales site
with integrations, deploy, docs and video.

---

# Details per stage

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

