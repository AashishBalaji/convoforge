from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import repository as repo
from app.db import init_db
from app.models import (
    EntityIn,
    EntityOut,
    FlowIn,
    FlowOut,
    IntentIn,
    IntentOut,
    MessageIn,
    MessageOut,
)
from app.repository import ConflictError, NotFoundError
from app.service import BotService

bot_service: BotService | None = None


@asynccontextmanager
async def lifespan(_: FastAPI):
    global bot_service
    init_db()
    bot_service = BotService()
    yield


app = FastAPI(title="ConvoForge", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_bot_service() -> BotService:
    global bot_service
    if bot_service is None:
        bot_service = BotService()
    return bot_service


def reset_app_state():
    """Test hook: forces the next get_bot_service() call to rebuild from
    whatever is currently in the (possibly freshly reset) database."""
    global bot_service
    bot_service = None


@app.get("/health")
def health():
    return {"status": "ok"}


# ---- Intents -----------------------------------------------------------

@app.post("/intents", response_model=IntentOut, status_code=201)
def create_intent(payload: IntentIn):
    try:
        repo.create_intent(payload.name, payload.training_phrases)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    get_bot_service().retrain()
    return IntentOut(name=payload.name, training_phrases=payload.training_phrases)


@app.get("/intents", response_model=list[IntentOut])
def list_intents():
    return repo.list_intents()


@app.get("/intents/{name}", response_model=IntentOut)
def get_intent(name: str):
    try:
        return repo.get_intent(name)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.delete("/intents/{name}", status_code=204)
def delete_intent(name: str):
    try:
        repo.delete_intent(name)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    get_bot_service().retrain()


# ---- Entities ------------------------------------------------------------

@app.post("/entities", response_model=EntityOut, status_code=201)
def create_entity(payload: EntityIn):
    try:
        repo.create_entity(payload.name, payload.pattern)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    get_bot_service().retrain()
    return payload


@app.get("/entities", response_model=list[EntityOut])
def list_entities():
    return repo.list_entities()


# ---- Flows -----------------------------------------------------------------

@app.post("/flows", response_model=FlowOut, status_code=201)
def create_flow(payload: FlowIn):
    try:
        repo.create_flow(payload.name, payload.trigger_intent, payload.definition)
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return payload


@app.get("/flows", response_model=list[FlowOut])
def list_flows():
    return repo.list_flows()


@app.get("/flows/{name}", response_model=FlowOut)
def get_flow(name: str):
    flow = repo.get_flow_by_name(name)
    if not flow:
        raise HTTPException(status_code=404, detail=f"flow '{name}' not found")
    return flow


# ---- Conversation ------------------------------------------------------

@app.post("/conversation/message", response_model=MessageOut)
def post_message(payload: MessageIn):
    result = get_bot_service().handle_message(payload.session_id, payload.text)
    return result
