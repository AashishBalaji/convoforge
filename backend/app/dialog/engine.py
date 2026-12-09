"""Dialog flow execution engine.

A flow is a plain list of step dicts (JSON-serializable, so it can be
authored through the builder API / React console rather than code).
Step types:

  message     {"type": "message", "text": "..."}
      Appends a rendered message to the response; keeps executing.

  slot_fill   {"type": "slot_fill", "slot": "request_id",
               "entity": "request_id", "prompt": "What's the request ID?"}
      If the slot isn't already filled, asks for it and PAUSES the
      flow (sets awaiting_slot) until the next user turn supplies a
      value the entity extractor can find.

  condition   {"type": "condition", "slot": "status",
               "branches": {"approved": 4, "pending": 2, "default": 6}}
      Branches on a slot's current value; does not pause.

  webhook     {"type": "webhook", "method": "GET", "url": "...",
               "save_as": "response"}
      Calls an external REST API (string-templated with slots) and
      stores the (parsed) result under save_as; does not pause.
      Network/HTTP failures are caught and stored as an error payload
      rather than crashing the conversation.

  end         {"type": "end"}
      Marks the session finished.

Slot values can be referenced in message/url templates with
{{slot_name}} or {{slot_name.nested_key}} for dict-valued slots (e.g.
a webhook's saved JSON response).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import requests

from app.nlu.entities import EntityExtractor

TEMPLATE_RE = re.compile(r"\{\{\s*([\w\.]+)\s*\}\}")
MAX_STEPS_PER_TURN = 50  # guards against a misconfigured flow looping forever


@dataclass
class SessionState:
    id: str
    flow_name: Optional[str] = None
    step_index: int = 0
    slots: Dict[str, Any] = field(default_factory=dict)
    awaiting_slot: Optional[str] = None
    awaiting_entity: Optional[str] = None
    ended: bool = False


def _resolve_path(data: Dict[str, Any], path: str) -> Any:
    parts = path.split(".")
    current: Any = data
    for part in parts:
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def render_template(text: str, slots: Dict[str, Any]) -> str:
    def _sub(match: re.Match) -> str:
        value = _resolve_path(slots, match.group(1))
        return "" if value is None else str(value)

    return TEMPLATE_RE.sub(_sub, text)


class DialogEngine:
    def __init__(self, entity_extractor: Optional[EntityExtractor] = None, http=requests):
        self._entities = entity_extractor or EntityExtractor()
        self._http = http

    def start(self, session: SessionState, flow: List[Dict[str, Any]]) -> List[str]:
        """Begins executing a flow from step 0.

        Deliberately does NOT clear session.slots: a caller may legitimately
        pre-fill slots (e.g. from entities already present in the message
        that triggered this flow) before calling start(), and those should
        still count as filled for the first slot_fill step. A genuinely
        fresh conversation already has an empty slots dict, since
        SessionState's default_factory gives it one.
        """
        session.step_index = 0
        session.awaiting_slot = None
        session.awaiting_entity = None
        session.ended = False
        return self._run(session, flow)

    def continue_turn(self, session: SessionState, flow: List[Dict[str, Any]], user_text: str) -> List[str]:
        if session.ended:
            return ["This conversation has ended. Say hi to start a new one."]

        if session.awaiting_slot:
            value = self._entities.extract_one(user_text, session.awaiting_entity) if session.awaiting_entity else user_text.strip()
            if not value:
                step = flow[session.step_index]
                return [f"Sorry, I didn't catch that. {step.get('prompt', '')}".strip()]
            session.slots[session.awaiting_slot] = value
            session.awaiting_slot = None
            session.awaiting_entity = None
            session.step_index += 1
            return self._run(session, flow)

        # Mid-flow free text with no slot pending: treat as noise and
        # nudge back to whatever the flow is currently doing.
        return self._run(session, flow)

    def _run(self, session: SessionState, flow: List[Dict[str, Any]]) -> List[str]:
        responses: List[str] = []
        guard = 0

        while session.step_index < len(flow):
            guard += 1
            if guard > MAX_STEPS_PER_TURN:
                responses.append("Something went wrong configuring this flow (possible loop). Ending conversation.")
                session.ended = True
                break

            step = flow[session.step_index]
            step_type = step.get("type")

            if step_type == "message":
                responses.append(render_template(step["text"], session.slots))
                session.step_index += 1

            elif step_type == "slot_fill":
                slot_name = step["slot"]
                if slot_name in session.slots:
                    session.step_index += 1
                    continue
                session.awaiting_slot = slot_name
                session.awaiting_entity = step.get("entity", slot_name)
                responses.append(render_template(step["prompt"], session.slots))
                return responses

            elif step_type == "condition":
                # Dotted path so a flow can branch on a nested value, e.g.
                # a webhook's "lookup.ok" rather than only a top-level slot.
                value = _resolve_path(session.slots, step["slot"])
                branches = step.get("branches", {})
                next_index = branches.get(str(value), branches.get("default"))
                if next_index is None:
                    responses.append("I couldn't figure out how to continue from here.")
                    session.ended = True
                    break
                session.step_index = int(next_index)

            elif step_type == "webhook":
                result = self._call_webhook(step, session.slots)
                session.slots[step.get("save_as", "response")] = result
                session.step_index += 1

            elif step_type == "end":
                session.ended = True
                break

            else:
                responses.append(f"Unknown step type '{step_type}' in flow; ending.")
                session.ended = True
                break

        else:
            session.ended = True

        return responses

    def _call_webhook(self, step: Dict[str, Any], slots: Dict[str, Any]) -> Dict[str, Any]:
        url = render_template(step["url"], slots)
        method = step.get("method", "GET").upper()
        timeout = step.get("timeout", 5)
        try:
            resp = self._http.request(method, url, timeout=timeout)
            try:
                body = resp.json()
            except ValueError:
                body = {"raw": resp.text}
            return {"status_code": resp.status_code, "body": body, "ok": resp.ok}
        except requests.RequestException as exc:
            return {"error": str(exc), "ok": False}
