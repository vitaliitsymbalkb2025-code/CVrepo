import asyncio
from types import SimpleNamespace

import pytest
from aiogram.types import CallbackQuery

from telegram_bot.app import Whitelist, keyboard, split_text
from telegram_bot.config import BotSettings
from telegram_bot.sessions import STALE, Sessions
from confectionery_agent.prompts import system_prompt


class FakeAgent:
    def __init__(self, actor):
        self.actor, self.pending, self.asked, self.resolved = actor, [], [], []

    def ask(self, text):
        self.asked.append(text)
        if "замов" in text:
            self.pending = [SimpleNamespace(summary="Створити замовлення: 2 x MST-1")]
        return SimpleNamespace(text="Готово до підтвердження." if self.pending else "Цукру 100 кг.", pending=list(self.pending))

    def resolve(self, approved, reason="user"):
        self.resolved.append(approved)
        self.pending = []
        return "✅ Виконано" if approved else "Скасовано"


@pytest.fixture
def sessions():
    created = []

    def factory(actor):
        created.append(FakeAgent(actor))
        return created[-1]

    s = Sessions(factory)
    s.created = created
    return s


def run(coro):
    return asyncio.run(coro)


# ---------- whitelist ----------
def make_msg(uid, chat_type="private"):
    return SimpleNamespace(from_user=SimpleNamespace(id=uid), chat=SimpleNamespace(id=uid, type=chat_type))


def call_whitelist(event, allowed=frozenset({1})):
    hit = []

    async def handler(e, d):
        hit.append(e)
        return "ok"

    return run(Whitelist(allowed)(handler, event, {})), hit


def test_allowed_user_passes():
    res, hit = call_whitelist(make_msg(1))
    assert res == "ok" and len(hit) == 1


def test_stranger_is_dropped_silently():
    res, hit = call_whitelist(make_msg(999))
    assert res is None and hit == []


def test_group_chat_is_ignored_even_for_allowed_user():
    res, hit = call_whitelist(make_msg(1, "group"))
    assert res is None and hit == []


def test_event_without_user_is_dropped():
    res, hit = call_whitelist(SimpleNamespace(from_user=None, chat=None))
    assert res is None and hit == []


def test_stranger_callback_is_dropped():
    cb = CallbackQuery.model_construct(
        id="1", from_user=SimpleNamespace(id=999), data="y:abc", message=SimpleNamespace(chat=SimpleNamespace(id=999, type="private")))
    res, hit = call_whitelist(cb)
    assert res is None and hit == []


# ---------- settings ----------
def test_allowed_ids_parsing():
    assert BotSettings(telegram_allowed_ids=" 1, 22 ,").allowed_ids == frozenset({1, 22})
    with pytest.raises(ValueError):
        BotSettings(telegram_allowed_ids="1,abc").allowed_ids


def test_refuses_to_start_with_empty_whitelist_or_token():
    with pytest.raises(SystemExit):
        BotSettings(telegram_bot_token="t", telegram_allowed_ids="").validate_for_start()
    with pytest.raises(SystemExit):
        BotSettings(telegram_bot_token="", telegram_allowed_ids="1").validate_for_start()
    BotSettings(telegram_bot_token="t", telegram_allowed_ids="1").validate_for_start()


# ---------- sessions / confirmation ----------
def test_read_question_has_no_token_and_actor_is_telegram_user(sessions):
    out = run(sessions.ask(10, 10, "що по цукру?"))
    assert out.token is None and out.text == "Цукру 100 кг."
    assert sessions.created[0].actor == "agent:telegram:10"


def test_write_needs_token_and_yes_executes(sessions):
    out = run(sessions.ask(10, 10, "створи замовлення"))
    assert out.token and "MST-1" in out.text
    assert run(sessions.decide(10, 10, out.token, True)) == "✅ Виконано"
    assert sessions.created[0].resolved == [True]


def test_no_cancels(sessions):
    out = run(sessions.ask(10, 10, "створи замовлення"))
    assert run(sessions.decide(10, 10, out.token, False)) == "Скасовано"
    assert sessions.created[0].resolved == [False]


def test_button_is_single_use(sessions):
    out = run(sessions.ask(10, 10, "створи замовлення"))
    run(sessions.decide(10, 10, out.token, True))
    assert run(sessions.decide(10, 10, out.token, True)) == STALE
    assert sessions.created[0].resolved == [True]  # executed exactly once


def test_old_button_is_dead_after_new_question(sessions):
    old = run(sessions.ask(10, 10, "створи замовлення"))
    run(sessions.ask(10, 10, "що по цукру?"))
    assert run(sessions.decide(10, 10, old.token, True)) == STALE


def test_wrong_token_and_unknown_chat_do_nothing(sessions):
    run(sessions.ask(10, 10, "створи замовлення"))
    assert run(sessions.decide(10, 10, "forged", True)) == STALE
    assert run(sessions.decide(404, 404, "x", True)) == STALE
    assert sessions.created[0].resolved == []


def test_chats_are_isolated(sessions):
    a = run(sessions.ask(1, 1, "створи замовлення"))
    run(sessions.ask(2, 2, "що по цукру?"))
    assert run(sessions.decide(2, 2, a.token, True)) == STALE  # token of chat 1 is useless in chat 2
    assert len(sessions.created) == 2


def test_reset_cancels_pending(sessions):
    run(sessions.ask(10, 10, "створи замовлення"))
    run(sessions.reset(10))
    assert sessions.created[0].resolved == [False]


# ---------- helpers ----------
def test_split_text_respects_limit():
    text = "\n".join(["x" * 90] * 100) + "\n" + "y" * 9000
    chunks = split_text(text, 4000)
    assert all(len(c) <= 4000 for c in chunks) and "".join(chunks).replace("\n", "").count("x") == 9000


def test_split_short_and_empty():
    assert split_text("hi") == ["hi"] and split_text("") == [""]


def test_callback_data_fits_telegram_limit():
    btn = keyboard("a" * 8).inline_keyboard[0][0]
    assert len(btn.callback_data.encode()) <= 64


# ---------- prompt regression: model must not ask for confirmation itself ----------
def test_prompt_forbids_model_confirmation_question():
    p = system_prompt()
    assert "do NOT ask" in p and "Підтверджуєте" in p
