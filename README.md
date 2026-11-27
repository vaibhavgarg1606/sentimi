# SENTIMI

SENTIMI is a web chat app for everyday emotional support, built around an AI assistant. It is **not a therapist**, gives no diagnosis and no medical advice.

> **Status: in-progress rebuild.** The first version was a prototype. This repository is being rebuilt step by step from the spec in [docs/SRS.md](docs/SRS.md). Only what is listed under "What works today" exists; everything else is on the Roadmap.

## What works today

- A React + TypeScript (Vite) chat page. You type a message; the reply streams in token by token.
- A FastAPI backend that calls the LLM **on the server** (the API key is never sent to the browser) and streams the reply over Server-Sent Events.
- Anonymous guest sessions: no account needed. Both your message and the reply are stored in a database, and the conversation is restored when you reload the page (only the session id is kept in your browser's localStorage).
- A visible disclaimer on every page. Login, Sign up and Profile are placeholder "Coming soon" pages.
- Two LLM providers behind one interface: `gemini` (Google Gemini via the `google-genai` SDK) and `fake` (a canned reply, needs no API key, used for tests and offline demos).

### Verification status

| Area | Status |
| --- | --- |
| Backend tests (pytest), SQLite | Run and passing |
| Frontend tests (Vitest), lint, build | Run and passing |
| Chat flow in a browser with the `fake` provider on SQLite | Run by hand: streaming, reload restore, error + retry |
| `LLM_PROVIDER=gemini` against the real Gemini API | **Not yet verified** (needs an API key); the SDK call is only tested with a stub |
| PostgreSQL, `docker compose`, Dockerfiles, GitHub Actions workflow | **Written but not yet run** (planned for Step 1b, see [docs/decisions/0003-docker-postgres-deferred.md](docs/decisions/0003-docker-postgres-deferred.md)) |

## Run it locally (no Docker)

Requirements: Python 3.12+ and Node 20.19+ (or 22+).

```powershell
# 1. Backend (terminal 1)
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
copy ..\.env.example .env           # LLM_PROVIDER=fake works without an API key
alembic upgrade head
uvicorn app.main:create_app --factory --reload --port 8000

# 2. Frontend (terminal 2)
cd frontend
npm install
npm run dev                         # http://localhost:5173
```

To use real Gemini, edit `backend/.env`: set `LLM_PROVIDER=gemini`, `GEMINI_API_KEY` and `GEMINI_MODEL` (a model name from Google's current list), then restart the backend. The frontend reads only `VITE_API_URL` (default `http://localhost:8000`).

## Run it with Docker (not yet verified)

```
copy .env.example .env     # then set GEMINI_API_KEY and LLM_PROVIDER=gemini, or keep LLM_PROVIDER=fake
docker compose up --build
```

This is intended to start PostgreSQL, the backend (runs `alembic upgrade head`, then uvicorn on port 8000) and the frontend dev server (port 5173). It has not been run yet.

## Tests and linters

```
cd backend  && pytest && ruff check . && ruff format --check .
cd frontend && npm test && npm run lint && npm run build
```

## API

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/api/chat` | Body `{session_id?, message}` (1 to 2000 chars). Streams SSE events: `meta {session_id, message_id}`, `token {text}`, `done {message_id, latency_ms}`, or `error {code, message}`. |
| GET | `/api/sessions/{id}/messages` | Conversation history, oldest first. |
| GET | `/healthz` | Status and database check. |

Limitations of this step: a session id is the only thing identifying a guest session (there is no authentication); message text is stored as plain text in the database (column `content_encrypted` is reserved for encryption in a later step); there is no rate limiting.

## Repository layout

```
frontend/   React + TypeScript + Vite app
backend/    FastAPI app, Alembic migrations, tests
ml/         placeholder for the emotion model (dataset only, nothing implemented)
legacy/     original prototype scripts and old UI code; not used by the app
docs/       SRS.md and decision records (docs/decisions/)
```

## Roadmap

Planned, **not implemented** (see [docs/SRS.md](docs/SRS.md), section 10):

1. Step 1b: verify Docker, PostgreSQL and CI.
2. Authentication and user accounts.
3. Emotion classification model (training pipeline in `ml/`, evaluated against baselines).
4. Layered crisis-safety checks and a red-team test suite (open design question: [docs/decisions/0002-streaming-and-safety.md](docs/decisions/0002-streaming-and-safety.md)).
5. Retrieval-grounded responses from openly licensed psychoeducation material.
6. Evaluation harness, performance work (ONNX, caching, rate limiting), mood timeline.

## Disclaimer

SENTIMI is an AI-powered support tool and is not a substitute for licensed mental health professionals. If you are in crisis, contact local emergency services or a crisis line.
