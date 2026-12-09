"""Thin repository functions over the sqlite schema in db.py.

Kept as plain functions (not a class/ORM) deliberately: this is a
small schema with simple access patterns, and an ORM would add
indirection without buying anything here.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.db import session_scope, dumps, loads
from app.dialog.engine import SessionState


class NotFoundError(Exception):
    pass


class ConflictError(Exception):
    pass


# ---- Intents -----------------------------------------------------------

def create_intent(name: str, training_phrases: List[str]) -> None:
    with session_scope() as conn:
        existing = conn.execute("SELECT id FROM intents WHERE name = ?", (name,)).fetchone()
        if existing:
            raise ConflictError(f"intent '{name}' already exists")
        cur = conn.execute("INSERT INTO intents (name) VALUES (?)", (name,))
        intent_id = cur.lastrowid
        for phrase in training_phrases:
            conn.execute(
                "INSERT INTO training_phrases (intent_id, text) VALUES (?, ?)",
                (intent_id, phrase),
            )


def list_intents() -> List[Dict[str, Any]]:
    with session_scope() as conn:
        intents = conn.execute("SELECT id, name FROM intents ORDER BY name").fetchall()
        result = []
        for intent in intents:
            phrases = conn.execute(
                "SELECT text FROM training_phrases WHERE intent_id = ?", (intent["id"],)
            ).fetchall()
            result.append({"name": intent["name"], "training_phrases": [p["text"] for p in phrases]})
        return result


def get_intent(name: str) -> Dict[str, Any]:
    with session_scope() as conn:
        intent = conn.execute("SELECT id, name FROM intents WHERE name = ?", (name,)).fetchone()
        if not intent:
            raise NotFoundError(f"intent '{name}' not found")
        phrases = conn.execute(
            "SELECT text FROM training_phrases WHERE intent_id = ?", (intent["id"],)
        ).fetchall()
        return {"name": intent["name"], "training_phrases": [p["text"] for p in phrases]}


def delete_intent(name: str) -> None:
    with session_scope() as conn:
        cur = conn.execute("DELETE FROM intents WHERE name = ?", (name,))
        if cur.rowcount == 0:
            raise NotFoundError(f"intent '{name}' not found")


def all_training_examples() -> List[tuple]:
    with session_scope() as conn:
        rows = conn.execute(
            """
            SELECT i.name AS intent, tp.text AS text
            FROM training_phrases tp
            JOIN intents i ON i.id = tp.intent_id
            """
        ).fetchall()
        return [(r["text"], r["intent"]) for r in rows]


# ---- Entities ------------------------------------------------------------

def create_entity(name: str, pattern: str) -> None:
    with session_scope() as conn:
        existing = conn.execute("SELECT id FROM entities WHERE name = ?", (name,)).fetchone()
        if existing:
            raise ConflictError(f"entity '{name}' already exists")
        conn.execute("INSERT INTO entities (name, pattern) VALUES (?, ?)", (name, pattern))


def list_entities() -> List[Dict[str, Any]]:
    with session_scope() as conn:
        rows = conn.execute("SELECT name, pattern FROM entities ORDER BY name").fetchall()
        return [{"name": r["name"], "pattern": r["pattern"]} for r in rows]


# ---- Flows -----------------------------------------------------------------

def create_flow(name: str, trigger_intent: str, definition: List[Dict[str, Any]]) -> None:
    with session_scope() as conn:
        existing = conn.execute("SELECT id FROM flows WHERE name = ?", (name,)).fetchone()
        if existing:
            raise ConflictError(f"flow '{name}' already exists")
        conn.execute(
            "INSERT INTO flows (name, trigger_intent, definition) VALUES (?, ?, ?)",
            (name, trigger_intent, dumps(definition)),
        )


def list_flows() -> List[Dict[str, Any]]:
    with session_scope() as conn:
        rows = conn.execute("SELECT name, trigger_intent, definition FROM flows ORDER BY name").fetchall()
        return [
            {"name": r["name"], "trigger_intent": r["trigger_intent"], "definition": loads(r["definition"])}
            for r in rows
        ]


def get_flow_by_trigger_intent(intent_name: str) -> Optional[Dict[str, Any]]:
    with session_scope() as conn:
        row = conn.execute("SELECT name, trigger_intent, definition FROM flows WHERE trigger_intent = ?", (intent_name,)).fetchone()
        if not row:
            return None
        return {"name": row["name"], "trigger_intent": row["trigger_intent"], "definition": loads(row["definition"])}


def get_flow_by_name(name: str) -> Optional[Dict[str, Any]]:
    with session_scope() as conn:
        row = conn.execute("SELECT name, trigger_intent, definition FROM flows WHERE name = ?", (name,)).fetchone()
        if not row:
            return None
        return {"name": row["name"], "trigger_intent": row["trigger_intent"], "definition": loads(row["definition"])}


# ---- Sessions --------------------------------------------------------------

def load_session(session_id: str) -> Optional[SessionState]:
    with session_scope() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if not row:
            return None
        return SessionState(
            id=row["id"],
            flow_name=row["flow_name"],
            step_index=row["step_index"],
            slots=loads(row["slots"]) or {},
            awaiting_slot=row["awaiting_slot"],
            awaiting_entity=row["awaiting_entity"],
            ended=bool(row["ended"]),
        )


def save_session(state: SessionState) -> None:
    with session_scope() as conn:
        conn.execute(
            """
            INSERT INTO sessions (id, flow_name, step_index, slots, awaiting_slot, awaiting_entity, ended)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                flow_name=excluded.flow_name,
                step_index=excluded.step_index,
                slots=excluded.slots,
                awaiting_slot=excluded.awaiting_slot,
                awaiting_entity=excluded.awaiting_entity,
                ended=excluded.ended
            """,
            (
                state.id,
                state.flow_name,
                state.step_index,
                dumps(state.slots),
                state.awaiting_slot,
                state.awaiting_entity,
                int(state.ended),
            ),
        )
