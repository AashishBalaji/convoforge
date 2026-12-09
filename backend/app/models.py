from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TrainingPhraseIn(BaseModel):
    text: str


class IntentIn(BaseModel):
    name: str
    training_phrases: List[str] = Field(default_factory=list)


class IntentOut(BaseModel):
    name: str
    training_phrases: List[str]


class EntityIn(BaseModel):
    name: str
    pattern: str


class EntityOut(BaseModel):
    name: str
    pattern: str


class FlowIn(BaseModel):
    name: str
    trigger_intent: str
    definition: List[Dict[str, Any]]


class FlowOut(BaseModel):
    name: str
    trigger_intent: str
    definition: List[Dict[str, Any]]


class MessageIn(BaseModel):
    session_id: Optional[str] = None
    text: str


class MessageOut(BaseModel):
    session_id: str
    responses: List[str]
    matched_intent: Optional[str] = None
    confidence: Optional[float] = None
    ended: bool
    slots: Dict[str, Any]
