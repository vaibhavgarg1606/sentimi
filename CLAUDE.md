# SENTIMI: project guide for AI assistants and contributors

## Goal

SENTIMI 2.0 is a web-based supportive-conversation service for mental wellness. It is designed to detect the user's emotional state, check each message for crisis risk, and reply with responses grounded in openly licensed psychoeducation (CBT-style) material, with every major component measured by an evaluation harness. It is **not** a therapist and gives no diagnosis. Full spec: `docs/SRS.md`. Current scope: Step 0 (repo reset) and Step 1 (vertical slice: React -> FastAPI -> LLM, streamed over SSE, saved in the database, anonymous guest sessions). Emotion, safety, RAG and auth are NOT built yet.

## Stack

React + TypeScript + Vite (`frontend/`), FastAPI + Pydantic v2 (`backend/`), PostgreSQL, SQLAlchemy 2.0 (async), Alembic, Docker. Local development and tests use SQLite via `DATABASE_URL`; PostgreSQL and Docker are written but not yet verified (see `docs/decisions/0003-docker-postgres-deferred.md`).

## Commands

Backend (from `backend/`; PowerShell shown, on Unix use `source .venv/bin/activate`):

```
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy ..\.env.example .env        # then edit; LLM_PROVIDER=fake needs no key
alembic upgrade head
uvicorn app.main:create_app --factory --reload --port 8000
pytest
ruff check .
ruff format --check .
```

Frontend (from `frontend/`):

```
npm install
npm run dev        # http://localhost:5173, API base from VITE_API_URL
npm test           # vitest
npm run lint
npm run build
```

Everything via Docker (written, not yet verified): `docker compose up --build` from the repo root after `copy .env.example .env`.

## Rules

- Never put secrets or API keys in the frontend or in git.
- Every backend endpoint gets a pytest test.
- Every model/LLM call goes through an interface so it can be faked in tests.
- The README must describe only what is actually implemented; planned work goes under a Roadmap section.
- Do not add features outside the current step.
- After any change, run the tests and the linters and fix failures before stopping.
- Keep models and migrations dialect-neutral (must work on SQLite and PostgreSQL).
