"""aiogram wiring: whitelist middleware, text handler, Так/Ні callbacks."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, TelegramObject

from confectionery_agent.backend import BackendError
from confectionery_agent.cli import build
from confectionery_agent.llm import LLMError
from confectionery_agent.tools import ToolError

from .config import BotSettings
from .sessions import Sessions

log = logging.getLogger("bot")
TG_LIMIT = 4000  # Telegram max is 4096 chars per message

HELP = (
    "Я операційний асистент виробництва. Питайте українською, наприклад:\n"
    "• що закінчується на складі?\n"
    "• чи вистачить сировини на 20 кг мастики?\n"
    "• що докупити цього тижня?\n"
    "• створи замовлення для <клієнт>: 5 шт <SKU>\n\n"
    "Дії, що змінюють дані, виконуються лише після вашого натискання «Так».\n"
    "/reset — почати розмову заново."
)


def split_text(text: str, limit: int = TG_LIMIT) -> list[str]:
    """Split on line breaks where possible so no chunk exceeds Telegram's limit."""
    chunks, cur = [], ""
    for line in text.split("\n"):
        while len(line) > limit:
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(line[:limit])
            line = line[limit:]
        if len(cur) + len(line) + 1 > limit:
            chunks.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur or not chunks:
        chunks.append(cur)
    return chunks


def keyboard(token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Так", callback_data=f"y:{token}"),
        InlineKeyboardButton(text="❌ Ні", callback_data=f"n:{token}"),
    ]])


class Whitelist(BaseMiddleware):
    """Drops every update from a user who is not on the list. Strangers get NO reply (do not reveal the bot);
    their ID is logged, so the owner can find his own ID in `docker compose logs bot`."""

    def __init__(self, allowed: frozenset[int]) -> None:
        self.allowed = allowed

    async def __call__(self, handler: Callable[[TelegramObject, dict], Awaitable[Any]], event: TelegramObject, data: dict) -> Any:
        user = getattr(event, "from_user", None)
        chat = event.message.chat if isinstance(event, CallbackQuery) and event.message else getattr(event, "chat", None)
        if user is None or user.id not in self.allowed:
            log.warning("Denied: telegram user id=%s", getattr(user, "id", None))
            return None
        if chat is not None and chat.type != "private":  # groups would let others read answers / click buttons
            log.warning("Ignored non-private chat id=%s", chat.id)
            return None
        return await handler(event, data)


def friendly_error(e: Exception) -> str:
    if isinstance(e, (LLMError, BackendError, ToolError)):
        return f"⚠️ {e}"
    log.exception("Unexpected error")
    return "⚠️ Внутрішня помилка. Деталі записано в журнал, спробуйте ще раз."


def build_dispatcher(settings: BotSettings, sessions: Sessions) -> Dispatcher:
    dp = Dispatcher()
    wl = Whitelist(settings.allowed_ids)
    dp.message.outer_middleware(wl)
    dp.callback_query.outer_middleware(wl)

    @dp.message(Command("start", "help"))
    async def start(m: Message) -> None:
        await m.answer(HELP)

    @dp.message(Command("reset"))
    async def reset(m: Message) -> None:
        await sessions.reset(m.chat.id)
        await m.answer("Розмову скинуто. Незавершені дії скасовано.")

    @dp.message(F.text)
    async def text(m: Message) -> None:
        assert m.from_user and m.text
        await m.bot.send_chat_action(m.chat.id, "typing")
        try:
            out = await sessions.ask(m.chat.id, m.from_user.id, m.text)
        except Exception as e:  # noqa: BLE001 - every failure must become a message, never a silent bot
            await m.answer(friendly_error(e))
            return
        parts = split_text(out.text)
        for i, part in enumerate(parts):
            last = i == len(parts) - 1
            await m.answer(part, reply_markup=keyboard(out.token) if (last and out.token) else None)

    @dp.callback_query(F.data.regexp(r"^[yn]:[\w-]{1,32}$"))
    async def decision(cb: CallbackQuery) -> None:
        assert cb.data and cb.message
        verb, token = cb.data.split(":", 1)
        await cb.answer()
        try:
            await cb.message.edit_reply_markup(reply_markup=None)  # buttons are single-use
        except Exception:  # noqa: BLE001 - message too old to edit is not an error for us
            pass
        try:
            result = await sessions.decide(cb.message.chat.id, cb.from_user.id, token, verb == "y")
        except Exception as e:  # noqa: BLE001
            result = friendly_error(e)
        for part in split_text(result):
            await cb.message.answer(part)

    return dp


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logs URLs; keep tokens out of logs
    settings = BotSettings()
    settings.validate_for_start()
    sessions = Sessions(lambda actor: build(settings, actor))
    dp = build_dispatcher(settings, sessions)
    bot = Bot(settings.telegram_bot_token)

    async def run() -> None:
        log.info("Bot started, %d allowed user(s), model=%s", len(settings.allowed_ids), settings.llm_model)
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])

    asyncio.run(run())
