# 0003: Docker and PostgreSQL verification deferred to Step 1b

Status: accepted (temporary)

## Context

The development machine used for Step 0 and Step 1 has neither Docker nor a local
PostgreSQL installation.

## Decision

- Local development and the local test suite run against **SQLite** (`aiosqlite`),
  selected through `DATABASE_URL`.
- Models and the Alembic migration are written to be dialect-neutral (no
  Postgres-only types) so the same code targets PostgreSQL.
- `docker-compose.yml`, the Dockerfiles and the CI workflow (including a Postgres
  service container) are **written but have not been run**.

## To verify in Step 1b

- [ ] `docker compose up --build` brings up `db`, `backend` and `frontend` with only
      `.env` copied from `.env.example` and `GEMINI_API_KEY` set.
- [ ] `alembic upgrade head` succeeds on real PostgreSQL, and the schema matches the
      models.
- [ ] The CI workflow runs green, including the Postgres-backed pytest job.
- [ ] A chat round trip with the real Gemini provider streams tokens and saves both
      messages.
- [ ] Refreshing the browser restores the conversation (backed by PostgreSQL).
