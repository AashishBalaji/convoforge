"""Seeds a demo bot: greeting / goodbye / create_request / check_request_status.

check_request_status is wired to call ReqFlow's real REST API
(github.com/AashishBalaji/reqflow) as the external "back-end system"
this bot integrates with -- point REQFLOW_BASE_URL at a running
instance to see it live; otherwise the webhook step simply reports
the connection error gracefully (see app/dialog/engine.py).
"""
import os

from app.db import init_db
from app import repository as repo

REQFLOW_BASE_URL = os.environ.get("REQFLOW_BASE_URL", "http://localhost:8080")


def seed():
    init_db(reset=True)

    repo.create_intent("greeting", ["hi", "hello", "hey", "hey there", "good morning", "good afternoon"])
    repo.create_intent("goodbye", ["bye", "goodbye", "see you", "see you later", "talk later"])
    repo.create_intent(
        "check_request_status",
        [
            "what's the status of my request",
            "where is my request",
            "can you check request REQ-42",
            "has my request been approved",
            "check status of REQ-15",
            "status update on my request please",
        ],
    )
    repo.create_intent(
        "create_request",
        [
            "I want to raise a new request",
            "create a new spending request",
            "I need to submit a request for 5000",
            "help me submit a new request",
            "I'd like to request approval for an expense",
        ],
    )

    repo.create_entity("priority", r"\b(low|medium|high)\b")

    repo.create_flow(
        "greeting_flow",
        "greeting",
        [
            {"type": "message", "text": "Hi! I'm the ConvoForge assistant. I can check a request's status or help you raise a new one."},
            {"type": "end"},
        ],
    )

    repo.create_flow(
        "goodbye_flow",
        "goodbye",
        [
            {"type": "message", "text": "Goodbye! Come back any time you need to check on a request."},
            {"type": "end"},
        ],
    )

    repo.create_flow(
        "check_request_status_flow",
        "check_request_status",
        [
            {
                "type": "slot_fill",
                "slot": "request_id",
                "entity": "request_id",
                "prompt": "Sure -- what's the request ID? (e.g. REQ-42)",
            },  # 0
            {
                "type": "webhook",
                "method": "GET",
                "url": f"{REQFLOW_BASE_URL}/api/requests/{{{{request_id}}}}",
                "save_as": "lookup",
            },  # 1
            {"type": "condition", "slot": "lookup.ok", "branches": {"True": 3, "default": 5}},  # 2
            {"type": "message", "text": "Request {{request_id}}: {{lookup.body.status}}"},  # 3
            {"type": "end"},  # 4
            {
                "type": "message",
                "text": "I couldn't reach the request system just now, so I can't look up {{request_id}} -- please try the ReqFlow portal directly.",
            },  # 5
            {"type": "end"},  # 6
        ],
    )

    repo.create_flow(
        "create_request_flow",
        "create_request",
        [
            {
                "type": "slot_fill",
                "slot": "amount",
                "entity": "number",
                "prompt": "How much is the request for?",
            },
            {
                "type": "message",
                "text": "Got it -- I'll note a new request for {{amount}}. Head to the ReqFlow portal to attach justification and submit it for approval.",
            },
            {"type": "end"},
        ],
    )

    print("Seeded ConvoForge demo bot: greeting, goodbye, check_request_status, create_request.")


if __name__ == "__main__":
    seed()
