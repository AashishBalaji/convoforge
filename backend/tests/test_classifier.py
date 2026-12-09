from app.nlu.classifier import IntentClassifier, FALLBACK_INTENT

TRAINING_DATA = [
    ("hi", "greeting"),
    ("hello", "greeting"),
    ("hey there", "greeting"),
    ("good morning", "greeting"),
    ("what's the status of my request", "check_request_status"),
    ("where is my request", "check_request_status"),
    ("can you check request REQ-42", "check_request_status"),
    ("has my request been approved", "check_request_status"),
    ("I want to raise a new request", "create_request"),
    ("create a new spending request", "create_request"),
    ("I need to submit a request for 5000", "create_request"),
    ("bye", "goodbye"),
    ("goodbye", "goodbye"),
    ("see you later", "goodbye"),
]


def test_fit_and_predict_known_intent():
    clf = IntentClassifier()
    clf.fit(TRAINING_DATA)
    result = clf.predict("hello there")
    assert result.intent == "greeting"
    assert not result.is_fallback


def test_predict_check_status_intent():
    clf = IntentClassifier()
    clf.fit(TRAINING_DATA)
    result = clf.predict("what is the status of request REQ-99")
    assert result.intent == "check_request_status"


def test_predict_create_request_intent():
    clf = IntentClassifier()
    clf.fit(TRAINING_DATA)
    result = clf.predict("I'd like to submit a new request")
    assert result.intent == "create_request"


def test_unfitted_classifier_returns_fallback():
    clf = IntentClassifier()
    result = clf.predict("anything")
    assert result.intent == FALLBACK_INTENT
    assert result.is_fallback


def test_gibberish_falls_back_below_threshold():
    clf = IntentClassifier(confidence_threshold=0.9)
    clf.fit(TRAINING_DATA)
    result = clf.predict("xyz qux blorp")
    assert result.is_fallback


def test_single_intent_bot_still_trains():
    clf = IntentClassifier()
    clf.fit([("hi", "greeting"), ("hello", "greeting")])
    result = clf.predict("hello")
    assert result.intent == "greeting"
