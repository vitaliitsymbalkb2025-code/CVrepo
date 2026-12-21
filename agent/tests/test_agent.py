from conftest import call, msg


def test_read_tool_runs_and_is_audited(make_agent, backend):
    agent, _ = make_agent([msg(calls=[call("get_stock", {"query": "sugar"})]), msg("Цукру достатньо.")])
    reply = agent.ask("що з цукром?")
    assert reply.text == "Цукру достатньо." and not reply.pending
    assert any(a["action"] == "agent.read.get_stock" and a["actor"] == "agent:test" for a in backend.audits())


def test_write_tool_is_not_executed_without_confirmation(make_agent, backend):
    script = [
        msg(calls=[call("create_order", {"customer": "studio", "items": [{"sku": "mst-1", "qty": 2}]})]),
        msg("Підготував замовлення, підтвердіть."),
    ]
    agent, llm = make_agent(script)
    reply = agent.ask("створи замовлення")
    assert len(reply.pending) == 1 and "Cake Studio" in reply.pending[0].summary and "200.00" in reply.pending[0].summary
    assert backend.writes() == []  # NOTHING written yet
    # the model was told it is not executed
    tool_msg = [m for m in agent.messages if m["role"] == "tool"][0]
    assert "awaiting_user_confirmation" in tool_msg["content"] and '"executed": false' in tool_msg["content"]


def test_confirm_executes_and_audits(make_agent, backend):
    agent, _ = make_agent([msg(calls=[call("create_order", {"customer": "1", "items": [{"sku": "MST-1", "qty": 2}]})]), msg("ok")])
    agent.ask("x")
    text = agent.resolve(True)
    assert "#77" in text
    (_, path, body), = backend.writes()
    assert path == "/orders" and body["source"] == "agent" and body["customer_id"] == 1
    last = [a for a in backend.audits() if a["action"] == "agent.write.create_order"][0]
    assert last["confirmed"] is True


def test_decline_writes_nothing_but_is_journaled(make_agent, backend):
    agent, _ = make_agent([msg(calls=[call("update_order_status", {"order_id": 5, "status": "confirmed"})]), msg("ok")])
    agent.ask("x")
    agent.resolve(False)
    assert backend.writes() == []
    assert [a for a in backend.audits() if a["action"] == "agent.write.update_order_status"][0]["confirmed"] is False


def test_new_question_cancels_pending(make_agent, backend):
    agent, _ = make_agent([
        msg(calls=[call("update_order_status", {"order_id": 5, "status": "confirmed"})]), msg("жду"),
        msg("інша відповідь"),
    ])
    agent.ask("x")
    agent.ask("а що по складу?")
    assert agent.pending == [] and backend.writes() == []


def test_bad_arguments_go_back_to_model_not_to_backend(make_agent, backend):
    bad = [
        call("create_order", {"customer": "studio", "items": [{"sku": "MST-1", "qty": -5}]}),
        call("update_order_status", {"order_id": 5, "status": "teleported"}, id="c2"),
        call("drop_database", {}, id="c3"),
        call("get_stock", {"query": "x", "sql": "DROP TABLE"}, id="c4"),
    ]
    agent, _ = make_agent([msg(calls=bad), msg("не вийшло")])
    reply = agent.ask("x")
    tool_msgs = [m["content"] for m in agent.messages if m["role"] == "tool"]
    assert len(tool_msgs) == 4 and all('"error"' in t for t in tool_msgs)
    assert not reply.pending and backend.writes() == []


def test_ambiguous_and_unknown_customer(make_agent):
    agent, _ = make_agent([
        msg(calls=[call("create_order", {"customer": "cake", "items": [{"sku": "MST-1", "qty": 1}]}),
                   call("create_order", {"customer": "ghost", "items": [{"sku": "MST-1", "qty": 1}]}, id="c2")]),
        msg("уточніть"),
    ])
    agent.ask("x")
    errs = [m["content"] for m in agent.messages if m["role"] == "tool"]
    assert "Ambiguous" in errs[0] and "not found" in errs[1]
    assert agent.pending == []


def test_tool_loop_is_capped(make_agent):
    loop = [msg(calls=[call("get_stock", {})]) for _ in range(10)]
    agent, llm = make_agent(loop)
    reply = agent.ask("x")
    assert "Забагато" in reply.text and len(llm.seen) == agent.settings.max_tool_rounds


def test_every_schema_matches_its_model():
    from confectionery_agent.tools import TOOLS

    for t in TOOLS.values():
        assert set(t.schema["properties"]) == set(t.model.model_fields), t.name
        assert set(t.schema["required"]) <= set(t.schema["properties"])


def test_provider_extra_content_is_echoed_back(make_agent):
    tc = call("get_stock", {})
    tc.model_extra = {"extra_content": {"google": {"thought_signature": "sig"}}}
    agent, _ = make_agent([msg(calls=[tc]), msg("ok")])
    agent.ask("x")
    sent = [m for m in agent.messages if m.get("tool_calls")][0]["tool_calls"][0]
    assert sent["extra_content"]["google"]["thought_signature"] == "sig"
