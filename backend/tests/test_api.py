import responses as responses_lib


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_and_list_intent(client):
    resp = client.post("/intents", json={"name": "greeting", "training_phrases": ["hi", "hello"]})
    assert resp.status_code == 201
    resp = client.get("/intents")
    assert resp.status_code == 200
    names = [i["name"] for i in resp.json()]
    assert "greeting" in names


def test_create_duplicate_intent_conflicts(client):
    client.post("/intents", json={"name": "greeting", "training_phrases": ["hi"]})
    resp = client.post("/intents", json={"name": "greeting", "training_phrases": ["hello"]})
    assert resp.status_code == 409


def test_get_missing_intent_404(client):
    resp = client.get("/intents/does_not_exist")
    assert resp.status_code == 404


def test_create_entity(client):
    resp = client.post("/entities", json={"name": "priority", "pattern": r"\b(low|medium|high)\b"})
    assert resp.status_code == 201
    resp = client.get("/entities")
    assert any(e["name"] == "priority" for e in resp.json())


def test_create_flow_and_fetch(client):
    client.post("/intents", json={"name": "greeting", "training_phrases": ["hi", "hello"]})
    flow_def = {
        "name": "greeting_flow",
        "trigger_intent": "greeting",
        "definition": [{"type": "message", "text": "hi there"}, {"type": "end"}],
    }
    resp = client.post("/flows", json=flow_def)
    assert resp.status_code == 201
    resp = client.get("/flows/greeting_flow")
    assert resp.status_code == 200
    assert resp.json()["trigger_intent"] == "greeting"


def test_conversation_greeting_end_to_end(client):
    client.post(
        "/intents",
        json={"name": "greeting", "training_phrases": ["hi", "hello", "hey there", "good morning"]},
    )
    client.post(
        "/flows",
        json={
            "name": "greeting_flow",
            "trigger_intent": "greeting",
            "definition": [{"type": "message", "text": "Hello! How can I help?"}, {"type": "end"}],
        },
    )
    resp = client.post("/conversation/message", json={"text": "hello there"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["matched_intent"] == "greeting"
    assert body["responses"] == ["Hello! How can I help?"]
    assert body["ended"] is True


def test_conversation_unknown_intent_falls_back(client):
    # Needs at least two real intents: with a single class, the classifier's
    # synthetic "fallback vs. empty string" padding doesn't separate real
    # gibberish well (see IntentClassifier.fit) -- this mirrors the seeded
    # demo bot, which always registers several intents together.
    client.post("/intents", json={"name": "greeting", "training_phrases": ["hi", "hello", "hey there", "good morning"]})
    client.post("/intents", json={"name": "goodbye", "training_phrases": ["bye", "goodbye", "see you later"]})
    resp = client.post("/conversation/message", json={"text": "qwertyuiop asdfgh zzxy"})
    body = resp.json()
    assert body["ended"] is True
    assert "not sure" in body["responses"][0].lower()


def test_conversation_multi_turn_slot_fill(client):
    client.post(
        "/intents",
        json={
            "name": "check_request_status",
            "training_phrases": [
                "what's the status of my request",
                "where is my request",
                "has it been approved",
            ],
        },
    )
    client.post("/entities", json={"name": "request_id", "pattern": r"\bREQ-\d+\b"})

    with responses_lib.RequestsMock() as rsps:
        rsps.add(
            responses_lib.GET,
            "http://localhost:8080/api/requests/REQ-42",
            json={"status": "approved"},
            status=200,
        )
        client.post(
            "/flows",
            json={
                "name": "check_flow",
                "trigger_intent": "check_request_status",
                "definition": [
                    {"type": "slot_fill", "slot": "request_id", "entity": "request_id", "prompt": "What's the request ID?"},
                    {
                        "type": "webhook",
                        "method": "GET",
                        "url": "http://localhost:8080/api/requests/{{request_id}}",
                        "save_as": "lookup",
                    },
                    {"type": "message", "text": "Request {{request_id}} status: {{lookup.body.status}}"},
                    {"type": "end"},
                ],
            },
        )

        first = client.post("/conversation/message", json={"text": "what's the status of my request"})
        session_id = first.json()["session_id"]
        assert first.json()["responses"] == ["What's the request ID?"]

        second = client.post("/conversation/message", json={"session_id": session_id, "text": "it's REQ-42"})
        body = second.json()
        assert body["responses"] == ["Request REQ-42 status: approved"]
        assert body["ended"] is True


def test_conversation_prefills_slot_from_opening_message(client):
    client.post(
        "/intents",
        json={
            "name": "check_request_status",
            "training_phrases": ["what's the status of my request", "check my request"],
        },
    )
    client.post("/entities", json={"name": "request_id", "pattern": r"\bREQ-\d+\b"})

    with responses_lib.RequestsMock() as rsps:
        rsps.add(
            responses_lib.GET,
            "http://localhost:8080/api/requests/REQ-7",
            json={"status": "pending"},
            status=200,
        )
        client.post(
            "/flows",
            json={
                "name": "check_flow",
                "trigger_intent": "check_request_status",
                "definition": [
                    {"type": "slot_fill", "slot": "request_id", "entity": "request_id", "prompt": "What's the request ID?"},
                    {
                        "type": "webhook",
                        "method": "GET",
                        "url": "http://localhost:8080/api/requests/{{request_id}}",
                        "save_as": "lookup",
                    },
                    {"type": "message", "text": "Request {{request_id}} status: {{lookup.body.status}}"},
                    {"type": "end"},
                ],
            },
        )

        resp = client.post("/conversation/message", json={"text": "can you check request REQ-7 for me"})
        body = resp.json()
        # Slot should be pre-filled from the opening message, skipping the re-ask.
        assert body["responses"] == ["Request REQ-7 status: pending"]
        assert body["ended"] is True
