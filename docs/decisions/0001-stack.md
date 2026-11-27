# 0001: Stack choices

Status: accepted

## Decisions

- **FastAPI** for the backend. It is async-first (needed for streaming SSE and for
  calling an external LLM without blocking), uses Pydantic for validation, and
  generates an OpenAPI schema for free.
- **PostgreSQL** as the primary database, accessed through **SQLAlchemy 2.0 (async)**
  with **Alembic** migrations. Models are kept dialect-neutral so the same code and
  migration also run on SQLite for local development and fast tests.
- **Gemini through the `google-genai` SDK**, called only from the server, behind an
  `LLMClient` interface so it can be faked in tests and swapped later.
- **ONNX Runtime (later step)** for the emotion classifier. It runs on CPU and avoids
  shipping PyTorch in the serving image. Not implemented yet.
- **No separate model service.** The classifier will run in-process inside the
  backend. One deployable is simpler to build, test and run on 2 vCPU than a
  network hop between services. Revisit only if measured load requires it.
- **React + TypeScript + Vite** for the frontend (replacing Create React App, which
  is no longer maintained).

## Consequences

- Fewer moving parts, one backend image.
- In-process inference means a heavy model could affect API latency; this will be
  measured in the performance step (SRS section 4.7).
