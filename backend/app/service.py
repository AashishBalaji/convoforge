"""Orchestration layer: ties NLU classification, entity extraction, the
dialog engine, and sqlite persistence into one conversational turn.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from app import repository as repo
from app.dialog.engine import DialogEngine, SessionState
from app.nlu.classifier import IntentClassifier, FALLBACK_INTENT
from app.nlu.entities import EntityExtractor

FALLBACK_RESPONSE = "Sorry, I'm not sure how to help with that yet. Could you rephrase?"


class BotService:
    def __init__(self):
        self.classifier = IntentClassifier()
        self.entity_extractor = EntityExtractor()
        self.engine = DialogEngine(entity_extractor=self.entity_extractor)
        self.retrain()

    def retrain(self) -> None:
        examples = repo.all_training_examples()
        self.classifier.fit(examples)
        for entity in repo.list_entities():
            self.entity_extractor.register(entity["name"], entity["pattern"])

    def handle_message(self, session_id: Optional[str], text: str) -> Dict[str, Any]:
        session_id = session_id or str(uuid.uuid4())
        session = repo.load_session(session_id)

        if session and session.awaiting_slot and not session.ended:
            flow = repo.get_flow_by_name(session.flow_name)["definition"]
            responses = self.engine.continue_turn(session, flow, text)
            repo.save_session(session)
            return {
                "session_id": session_id,
                "responses": responses,
                "matched_intent": None,
                "confidence": None,
                "ended": session.ended,
                "slots": session.slots,
            }

        # Fresh turn (new session, or previous one already ended): classify intent.
        prediction = self.classifier.predict(text)
        if prediction.is_fallback or prediction.intent == FALLBACK_INTENT:
            return {
                "session_id": session_id,
                "responses": [FALLBACK_RESPONSE],
                "matched_intent": prediction.intent,
                "confidence": prediction.confidence,
                "ended": True,
                "slots": {},
            }

        flow_record = repo.get_flow_by_trigger_intent(prediction.intent)
        if not flow_record:
            return {
                "session_id": session_id,
                "responses": [f"I understood you want '{prediction.intent}', but no flow is configured for it yet."],
                "matched_intent": prediction.intent,
                "confidence": prediction.confidence,
                "ended": True,
                "slots": {},
            }

        session = SessionState(id=session_id, flow_name=flow_record["name"])
        # Pre-fill any slot whose entity can already be extracted from the
        # opening message, e.g. "check status of REQ-42" shouldn't force a
        # re-ask for the request ID it already gave.
        found_entities = self.entity_extractor.extract_all(text)
        for step in flow_record["definition"]:
            if step.get("type") == "slot_fill":
                entity_name = step.get("entity", step["slot"])
                if entity_name in found_entities:
                    session.slots[step["slot"]] = found_entities[entity_name]

        responses = self.engine.start(session, flow_record["definition"])
        repo.save_session(session)
        return {
            "session_id": session_id,
            "responses": responses,
            "matched_intent": prediction.intent,
            "confidence": prediction.confidence,
            "ended": session.ended,
            "slots": session.slots,
        }
