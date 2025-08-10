## Epic: Repo, FastAPI, Postgres/pgvector, Embedding/LLM Clients

### Objective
Establish a runnable baseline: repo layout, FastAPI skeleton, Postgres with pgvector, embedding and chat model clients, and Docker-based dev workflow.

### Outcomes
- `docker compose up -d --build api ui` starts API, UI, and DB.
- API serves `/docs` and a basic health endpoint.
- DB has `pgvector` enabled and schema initialized.
- Embedding and chat model clients work with real keys via `.env`.

### Tasks
- [x] Confirm repo layout: `api/`, `ui/`, `db/init/`, Docker files, compose file.
- [x] Ensure `.env` variables: `LLM_API_KEY`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`.
- [x] Compose services: `db` (Postgres + pgvector), `api` (FastAPI), `ui` (Streamlit), `adminer`.
- [x] DB bootstrap SQL: enable `pgcrypto`, `pgvector`; create core tables and indexes.
- [x] SQLAlchemy session + models; vector column type and CAST for queries.
- [ ] Health endpoints: `/healthz`, `/readyz`.
- [x] Embedder client using `text-embedding-3-small` (1536 dims).
- [x] Chat client using `gpt-4o-mini` with system prompt support.
- [ ] Config loader: env variables, connection strings; fail clearly if missing.
- [x] README instructions for running locally and via Docker.

### Acceptance Criteria
- [x] `http://localhost:8000/docs` loads without errors.
- [x] `db/init/01_extensions.sql` and `02_schema.sql` applied on first boot.
- [ ] Test embedding request returns a 1536-d vector; chat responds to a ping.
- [ ] `docker compose logs api | cat` shows successful startup without stack traces.

### Dependencies
None (foundational).

