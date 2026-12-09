"""SQLite persistence layer for ConvoForge.

Deliberately plain sqlite3 rather than an ORM: the schema is small, the
queries are simple, and the point of this project is the NLU/dialog
engine, not a persistence framework.
"""
import sqlite3
import json
import os
from contextlib import contextmanager

DB_PATH = os.environ.get("CONVOFORGE_DB", os.path.join(os.path.dirname(__file__), "..", "convoforge.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS intents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS training_phrases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    intent_id INTEGER NOT NULL REFERENCES intents(id) ON DELETE CASCADE,
    text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS entities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    pattern TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS flows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    trigger_intent TEXT NOT NULL,
    definition TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    flow_name TEXT,
    step_index INTEGER NOT NULL DEFAULT 0,
    slots TEXT NOT NULL DEFAULT '{}',
    awaiting_slot TEXT,
    awaiting_entity TEXT,
    ended INTEGER NOT NULL DEFAULT 0
);
"""


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(reset: bool = False):
    if reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


@contextmanager
def session_scope():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def dumps(obj) -> str:
    return json.dumps(obj)


def loads(text: str):
    return json.loads(text) if text else None
