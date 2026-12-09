from app.nlu.entities import EntityExtractor


def test_extracts_request_id():
    ex = EntityExtractor()
    found = ex.extract_all("can you check REQ-42 for me")
    assert found.get("request_id") == "REQ-42"


def test_extracts_email():
    ex = EntityExtractor()
    found = ex.extract_all("my email is jane.doe@example.com")
    assert found.get("email") == "jane.doe@example.com"


def test_extracts_order_id_and_number_together():
    ex = EntityExtractor()
    found = ex.extract_all("order ORD-12345 for quantity 3")
    assert found.get("order_id") == "ORD-12345"
    assert found.get("number") == "3"


def test_no_match_returns_empty():
    ex = EntityExtractor()
    found = ex.extract_all("hello there")
    assert found == {}


def test_custom_entity_registration():
    ex = EntityExtractor()
    ex.register("priority", r"\b(low|medium|high)\b")
    found = ex.extract_all("mark this as high priority")
    assert found.get("priority") == "high"


def test_extract_one_specific_entity():
    ex = EntityExtractor()
    value = ex.extract_one("request REQ-7 please", "request_id")
    assert value == "REQ-7"
