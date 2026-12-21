from fastapi.testclient import TestClient

from confectionery_agent.config import Settings
from confectionery_agent.web import create_app
from conftest import ScriptedLLM, call, msg
from confectionery_agent.core import Agent

AUTH = {"Authorization": "Bearer good"}
SID = "session-abcdefgh"


def make(backend, script):
    llm = ScriptedLLM(script)
    app = create_app(Settings(), lambda: Agent(llm, backend.client, Settings(), actor="agent:web"),
                     token_ok=lambda a: a == "Bearer good")
    return TestClient(app)


def test_requires_valid_token(backend):
    c = make(backend, [msg("hi")])
    body = {"session_id": SID, "text": "привіт"}
    assert c.post("/chat/message", json=body).status_code == 401
    assert c.post("/chat/message", json=body, headers={"Authorization": "Bearer bad"}).status_code == 401
    assert c.post("/chat/confirm", json={"session_id": SID, "token": "x", "approve": True}).status_code == 401
    assert c.post("/chat/message", json=body, headers=AUTH).json()["text"] == "hi"


def test_input_is_validated(backend):
    c = make(backend, [])
    assert c.post("/chat/message", json={"session_id": "bad id!", "text": "x"}, headers=AUTH).status_code == 422
    assert c.post("/chat/message", json={"session_id": SID, "text": ""}, headers=AUTH).status_code == 422
    assert c.post("/chat/message", json={"session_id": SID, "text": "x" * 2001}, headers=AUTH).status_code == 422


def test_write_needs_confirmation_and_token_is_one_time(backend):
    c = make(backend, [msg(calls=[call("update_order_status", {"order_id": 5, "status": "confirmed"})]), msg("Підтвердіть.")])
    r = c.post("/chat/message", json={"session_id": SID, "text": "підтверди замовлення 5"}, headers=AUTH).json()
    assert r["token"] and len(r["pending"]) == 1
    assert backend.writes() == []  # nothing executed before "Так"
    wrong = c.post("/chat/confirm", json={"session_id": SID, "token": "nope", "approve": True}, headers=AUTH).json()
    assert "неактуальна" in wrong["text"] and backend.writes() == []
    ok = c.post("/chat/confirm", json={"session_id": SID, "token": r["token"], "approve": True}, headers=AUTH).json()
    assert "confirmed" in ok["text"] and len(backend.writes()) == 1
    again = c.post("/chat/confirm", json={"session_id": SID, "token": r["token"], "approve": True}, headers=AUTH).json()
    assert "неактуальна" in again["text"] and len(backend.writes()) == 1  # replay does nothing


def test_decline_writes_nothing(backend):
    c = make(backend, [msg(calls=[call("update_order_status", {"order_id": 5, "status": "confirmed"})]), msg("ok")])
    r = c.post("/chat/message", json={"session_id": SID, "text": "x"}, headers=AUTH).json()
    out = c.post("/chat/confirm", json={"session_id": SID, "token": r["token"], "approve": False}, headers=AUTH).json()
    assert "Скасовано" in out["text"] and backend.writes() == []


def test_llm_error_becomes_clear_502(backend):
    from confectionery_agent.llm import LLMError

    class Boom:
        model = "fake"

        def chat(self, *_):
            raise LLMError("Ліміт запитів, спробуйте за хвилину.")

    app = create_app(Settings(), lambda: Agent(Boom(), backend.client, Settings()), token_ok=lambda a: True)
    r = TestClient(app).post("/chat/message", json={"session_id": SID, "text": "x"}, headers=AUTH)
    assert r.status_code == 502 and "Ліміт" in r.json()["detail"]
