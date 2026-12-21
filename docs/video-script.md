# Video script (target 2:30, limit 3:00)

Language of the voice-over: Ukrainian. Voice: the candidate's own (Vitalii Tsymbal). Pace: ~2.3 words/s, ~340 words.
Rule for the whole video: no passwords, tokens, API keys or real personal data in frame. All data is fictional.
Footer of the concept site must stay visible when the site is shown.

| # | Time | On screen | Voice-over (UA) |
|---|------|-----------|-----------------|
| 1 | 0:00-0:10 | Black. Kinetic type: "ШІ-агент, який веде склад". The line "Зроблено за 2 тижні" counts up. Cut to a Telegram chat: user asks "Що треба докупити?", the agent answers with a list. | Привіт, я Віталій, студент НУЛП, кібербезпека. Я хотів перевірити просту ідею: чи може ШІ-агент реально вести облік на малому виробництві. |
| 2 | 0:10-0:30 | Title card "Облік + агент + сайт + сервер". Four icons fly in (backend, agent, site, server). Vacancy keywords appear one by one: сервери, облік клієнтів і замовлень, сайт продажів, інтеграції. | Вакансія просить саме це: підтримку серверів, облік замовлень разом з агентами, сайт продажів з інтеграціями. Тож я зробив усе це як один працюючий проєкт з вигаданою кондитерською сировиною. |
| 3 | 0:30-0:55 | Animated architecture diagram (same as the README Mermaid): Telegram, Admin panel, Claude Desktop (MCP) and Site on the left; Agent / MCP server in the middle; FastAPI + PostgreSQL on the right. Lines light up in sequence, a lock icon on the API. | Усе стоїть навколо одного API на FastAPI і PostgreSQL. Агент, Telegram-бот, вебпанель і MCP-сервер для Claude Desktop ходять лише через це API. Жоден з них не має прямого доступу до бази й не виконує довільний SQL. |
| 4 | 0:55-1:25 | Screen recording of the admin chat: ask "Чи вистачить сировини на замовлення?", agent calls a tool (tool name highlighted), then asks to change data. Big "Так / Ні" buttons pulse. A line of the audit log is highlighted. | Агент має п'ятнадцять фіксованих інструментів: залишки, чи вистачить сировини, що докупити, план виробництва, звіт продажів. Все, що змінює дані, працює у два кроки: агент лише пропонує, а виконується після мого «Так». Кожна дія пишеться в журнал. Це і є межа між корисним агентом і небезпечним. |
| 5 | 1:25-1:45 | Split screen: Telegram bot (whitelist: a stranger gets no reply), admin panel, then Claude Desktop calling the MCP tools with the confirm step. | Той самий агент у Telegram, де відповідає лише білому списку ID, у вебпанелі та в Claude Desktop через MCP. Один набір інструментів, три входи. |
| 6 | 1:45-2:05 | Screen recording of the Aurora site: search, cart, test checkout, order status page with tracking; cut to the admin panel where the same order appears. Brief labels: "LiqPay sandbox", "Нова Пошта", "фід Prom.ua". | Сайт-концепт «Аврора» створює замовлення прямо в обліку. Оплата тестова, доставка Нової Пошти з ТТН і відстеженням, і YML-фід для Prom.ua. Ціни рахує сервер, а не браузер. |
| 7 | 2:05-2:30 | Terminal / diagram: "Oracle: Out of capacity" crossed out, then VirtualBox VM + Tailscale Funnel with the public https address; checklist ticks: ufw, fail2ban, SSH only by keys, daily pg_dump, Uptime Kuma, GitHub Actions. A git push becomes a green deploy. | Найцікавіше було не в коді. Хмара Oracle відповіла «немає місць», тож я підняв Ubuntu у віртуальній машині й відкрив її назовні через Tailscale Funnel. Тільки SSH-ключі, фаєрвол, fail2ban, щоденні бекапи, моніторинг, і кожен push автоматично деплоїться. |
| 8 | 2:30-2:45 | Three small "gotcha" cards (see below), then end card: GitHub link, public demo address, "Дякую!" | Ще дві пригоди: Gemini вимагав повертати thought_signature, а VirtualBox не стартував поверх Hyper-V. Код і документація на GitHub. Дякую, що подивились! |

## "Most interesting" cards for scene 8 (all really happened)

1. Gemini 3 returns a `thought_signature` with tool calls; it has to be echoed back in the next request or the call fails.
2. Two-step confirmation lives in code (propose, then confirm with a one-time token), not in the prompt.
3. Oracle Free Tier said "Out of capacity" -> local Ubuntu VM + Tailscale Funnel + self-hosted GitHub runner.
4. VirtualBox on top of Hyper-V: GRUB failed to boot the VM until the setup was adjusted.

## Shots to record (live, fictional data only)

- Site: https://cv-demo.tail5134a6.ts.net (home, search, product, cart, test checkout, order page).
- Admin: https://cv-demo.tail5134a6.ts.net:8443 (stock, orders, chat). Log in off-camera; the password is never typed in frame.
- Status page: https://cv-demo.tail5134a6.ts.net:10000 (Uptime Kuma, public status only).
- Telegram bot and Claude Desktop with the MCP server: screen capture by the candidate (bot token and IDs hidden).
- GitHub Actions run: repository -> Actions, a green deploy.

## Final voice-over

The exact timed lines used in the rendered video are in `video/vo.json` (this table is the storyline; the JSON is the source of truth).

## Delivery notes

- Total voice-over length must stay under 2:45 so the video fits the 2-3 minute limit even with a slow read.
- The video is built from code in `video/` (programmatic motion design), so timings above can be changed in one file.
