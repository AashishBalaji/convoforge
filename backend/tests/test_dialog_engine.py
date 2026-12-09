import responses as responses_lib
import pytest
from requests.exceptions import ConnectionError as RequestsConnectionError

from app.dialog.engine import DialogEngine, SessionState, render_template


SIMPLE_FLOW = [
    {"type": "message", "text": "Hi! Let's check your request."},
    {"type": "slot_fill", "slot": "request_id", "entity": "request_id", "prompt": "What's the request ID? (e.g. REQ-42)"},
    {"type": "message", "text": "Looking up {{request_id}} for you..."},
    {"type": "end"},
]

WEBHOOK_FLOW = [
    {"type": "slot_fill", "slot": "request_id", "entity": "request_id", "prompt": "What's the request ID?"},
    {
        "type": "webhook",
        "method": "GET",
        "url": "https://reqflow.example.com/api/requests/{{request_id}}",
        "save_as": "lookup",
    },
    {"type": "message", "text": "Status for {{request_id}}: {{lookup.body.status}}"},
    {"type": "end"},
]

CONDITION_FLOW = [
    {"type": "slot_fill", "slot": "tier", "entity": "number", "prompt": "Enter 1 for gold, 2 for silver:"},  # index 0
    {"type": "condition", "slot": "tier", "branches": {"1": 2, "2": 4, "default": 3}},  # index 1
    {"type": "message", "text": "Gold tier selected."},  # index 2
    {"type": "end"},  # index 3
    {"type": "message", "text": "Silver tier selected."},  # index 4
]


def test_render_template_simple():
    assert render_template("Hello {{name}}", {"name": "Aashish"}) == "Hello Aashish"


def test_render_template_nested():
    assert render_template("Status: {{resp.status}}", {"resp": {"status": "approved"}}) == "Status: approved"


def test_render_template_missing_key_renders_empty():
    assert render_template("Value: {{missing}}", {}) == "Value: "


def test_simple_flow_pauses_on_slot_fill():
    engine = DialogEngine()
    session = SessionState(id="s1")
    responses_out = engine.start(session, SIMPLE_FLOW)
    assert responses_out == ["Hi! Let's check your request.", "What's the request ID? (e.g. REQ-42)"]
    assert session.awaiting_slot == "request_id"
    assert not session.ended


def test_simple_flow_resumes_after_slot_filled():
    engine = DialogEngine()
    session = SessionState(id="s1")
    engine.start(session, SIMPLE_FLOW)
    responses_out = engine.continue_turn(session, SIMPLE_FLOW, "it's REQ-42")
    assert responses_out == ["Looking up REQ-42 for you..."]
    assert session.ended
    assert session.slots["request_id"] == "REQ-42"


def test_slot_fill_reprompts_when_entity_not_found():
    engine = DialogEngine()
    session = SessionState(id="s1")
    engine.start(session, SIMPLE_FLOW)
    responses_out = engine.continue_turn(session, SIMPLE_FLOW, "I don't remember")
    assert "didn't catch that" in responses_out[0]
    assert session.awaiting_slot == "request_id"  # still waiting


@responses_lib.activate
def test_webhook_flow_calls_real_http_and_fills_template():
    responses_lib.add(
        responses_lib.GET,
        "https://reqflow.example.com/api/requests/REQ-42",
        json={"status": "approved"},
        status=200,
    )
    engine = DialogEngine()
    session = SessionState(id="s2")
    engine.start(session, WEBHOOK_FLOW)
    out = engine.continue_turn(session, WEBHOOK_FLOW, "REQ-42")
    assert out == ["Status for REQ-42: approved"]
    assert session.ended


@responses_lib.activate
def test_webhook_flow_handles_connection_error_gracefully():
    responses_lib.add(
        responses_lib.GET,
        "https://reqflow.example.com/api/requests/REQ-99",
        body=RequestsConnectionError("boom"),
    )
    engine = DialogEngine()
    session = SessionState(id="s3")
    engine.start(session, WEBHOOK_FLOW)
    out = engine.continue_turn(session, WEBHOOK_FLOW, "REQ-99")
    # Should not raise; the error is captured in the template output.
    assert "Status for REQ-99:" in out[0]


@responses_lib.activate
def test_condition_branches_on_nested_webhook_path():
    nested_flow = [
        {"type": "slot_fill", "slot": "request_id", "entity": "request_id", "prompt": "Request ID?"},  # 0
        {"type": "webhook", "method": "GET", "url": "https://reqflow.example.com/api/requests/{{request_id}}", "save_as": "lookup"},  # 1
        {"type": "condition", "slot": "lookup.ok", "branches": {"True": 3, "default": 5}},  # 2
        {"type": "message", "text": "Found it: {{lookup.body.status}}"},  # 3
        {"type": "end"},  # 4
        {"type": "message", "text": "Sorry, that lookup failed."},  # 5
        {"type": "end"},  # 6
    ]
    responses_lib.add(
        responses_lib.GET,
        "https://reqflow.example.com/api/requests/REQ-5",
        json={"status": "approved"},
        status=200,
    )
    engine = DialogEngine()
    session = SessionState(id="s6")
    engine.start(session, nested_flow)
    out = engine.continue_turn(session, nested_flow, "REQ-5")
    assert out == ["Found it: approved"]


def test_condition_branches_correctly():
    engine = DialogEngine()
    session = SessionState(id="s4")
    engine.start(session, CONDITION_FLOW)
    out = engine.continue_turn(session, CONDITION_FLOW, "1")
    assert out == ["Gold tier selected."]
    assert session.ended


def test_runaway_loop_is_guarded():
    bad_flow = [{"type": "condition", "slot": "x", "branches": {"default": 0}}]
    engine = DialogEngine()
    session = SessionState(id="s5")
    out = engine.start(session, bad_flow)
    assert session.ended
    assert "loop" in out[-1].lower()
