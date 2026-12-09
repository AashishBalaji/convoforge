# ConvoForge

A small conversational-AI platform: a builder for intents, entities, and
dialog flows, an NLU engine that classifies messages and extracts
information from them, a dialog-flow execution engine, and a React console
to configure and test it live.

This is **not** Kore.AI, and doesn't claim to be. It's an original build of
the same category of system (an intent/entity/dialog-flow chatbot builder
with a REST backend), built to demonstrate the underlying skills --
conversational-AI design, NLP/ML fundamentals, REST API integration, and a
ReactJS front end -- without access to a specific commercial platform.

## What it actually does

- **Intent classification**: a TF-IDF (word + character n-gram) +
  logistic-regression classifier, trained live from whatever training
  phrases are registered through the builder API. Retrains in milliseconds,
  which matters for a builder UI where adding one more example phrase
  should take effect immediately. Includes an explicit "none of the above"
  fallback class (see `app/nlu/classifier.py`) so unrelated input doesn't
  get forced into the closest registered intent.
- **Entity extraction**: pattern/regex-based (an email, an order ID, a
  request ID, a date, a bare number, or any custom pattern registered
  through the builder), which mirrors how a non-technical builder actually
  defines entities on platforms like this -- by pattern, not by training an
  NER model per field.
- **Dialog flow engine**: a small interpreter over a JSON step list
  (`message`, `slot_fill`, `condition`, `webhook`, `end`), with slot
  filling, branching on nested values (including a webhook call's
  success/failure), and template interpolation (`{{slot}}`,
  `{{slot.nested_key}}`).
- **Back-end system integration**: the `webhook` step type calls a real
  REST API and folds the (parsed) response back into the conversation's
  slots. The seeded demo bot wires this to
  [ReqFlow](https://github.com/AashishBalaji/reqflow)'s request-status
  endpoint -- point `REQFLOW_BASE_URL` at a running ReqFlow instance to see
  a live cross-project integration; without one, the webhook step fails
  closed with a graceful in-conversation message rather than crashing
  (see `tests/test_dialog_engine.py`).
- **React console**: a Builder tab (manage intents/training phrases,
  entities, and dialog flows through forms, not hand-written JSON) and a
  Chat tab (a live widget that talks to the same API a real integration
  would use).

## What it doesn't claim

- No visual drag-and-drop canvas for flows -- the flow builder is a
  structured step-by-step form, not a node graph.
- No persistent cloud deployment; this runs locally (`uvicorn` + `vite`).
- Intent classification is a lightweight linear model suited to the
  "dozens of example phrases per intent" regime these platforms actually
  operate in, not a transformer-based NLU engine.

## Architecture

```
backend/
  app/
    nlu/
      classifier.py   # intent classification (TF-IDF + logistic regression)
      entities.py     # pattern-based entity extraction
    dialog/
      engine.py        # flow interpreter: message/slot_fill/condition/webhook/end
    db.py               # sqlite schema + connection handling
    repository.py       # CRUD over intents/entities/flows/sessions
    service.py           # ties NLU + dialog engine + persistence into one turn
    main.py               # FastAPI app and routes
  seed_data.py            # seeds a demo bot (greeting/goodbye/check-status/create-request)
  tests/                  # 33 tests: classifier, entities, dialog engine, API
frontend/
  src/
    components/
      IntentsPanel.jsx
      EntitiesPanel.jsx
      FlowsPanel.jsx
      ChatWidget.jsx
    api.js
    App.jsx
```

## Running it locally

Backend:

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python seed_data.py       # seeds a demo bot
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev               # expects the API at http://localhost:8000 by default
```

## Tests

```bash
cd backend && source .venv/bin/activate && pytest -q   # 33 passed
cd frontend && npm run lint && npm run build             # clean lint, clean build
```

CI (`.github/workflows/ci.yml`) runs both on every push.

## Bugs found and fixed while building this

A few real ones worth naming, since they're the kind of thing that only
shows up once you actually run the thing against tests rather than reason
about it on paper:

- An entity regex collision: a generic `number` pattern was matching digits
  embedded inside a code like `ORD-12345` before it ever got to the actual
  standalone number in the same message.
- The dialog engine's `start()` method unconditionally reset
  `session.slots`, silently discarding slots the service layer had just
  pre-filled from entities found in the opening message (e.g. "check status
  of REQ-42" shouldn't force a re-ask for the request ID it already gave).
- The intent classifier, with no explicit "none of the above" class, was
  forced to assign gibberish input to whichever registered intent happened
  to be closest -- however unrelated -- rather than recognizing it as
  out-of-scope.
