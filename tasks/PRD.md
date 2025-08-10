## Einstein Talk-Learning Agent — Product Requirements (PRD)

### Overview
Ein end-to-end, memory-augmented assistant with durable semantic memory, episodic memory, a brief self-narrative, user preferences, and feedback-driven reflection. Backed by Postgres + pgvector, exposed via FastAPI, and accessed via a lightweight Streamlit UI.

### Goals
- Deliver a working assistant that persists memories across sessions and uses them to ground responses.
- Provide a clear API and a simple UI to chat, inspect context, give feedback, and manage preferences.
- Make the system easy to run locally (Docker) and simple to deploy.

### Non‑Goals
- Enterprise auth/SSO, multi-tenant RBAC.
- Advanced retrieval augmentation beyond vector similarity + light heuristics.
- Complex orchestration or job scheduling beyond a simple consolidation endpoint/trigger.

### Users & Personas
- Primary: Maker/developer evaluating a memory-augmented assistant.
- Secondary: Product/UX exploring interaction patterns with memory and feedback.

### Success Metrics
- API starts and serves chat with context retrieval and persistence.
- UI enables chat, shows injected context, allows feedback, and displays narrative.
- Preferences alter assistant style (e.g., tone/conciseness) in visible ways.
- Semantic extraction produces stable facts/preferences persisted in DB.
- Consolidation reduces episodic tail while retaining salient information.

### High-Level Requirements (mapped to epics)
- Repo, API, DB, Embeddings/LLM clients
- Conversation loop + retrieval; store episodes; simple UI
- Semantic extractor; preferences table; apply prefs to style
- Self-narrative writer; side panel to show it
- Feedback (up/down) and reflection flow; adjust salience/preferences
- Consolidation job (summarize/prune episodic)
- Guardrails (schema validation for extractor), logs/metrics
- Seed a few memories; scripted demo; edge fixes
- Polish UI; recordable demo script; deploy

### Architecture Summary
- API: FastAPI with endpoints for chat, memories, prefs, feedback, consolidate.
- Data: Postgres with pgvector; SQLAlchemy models and vector search; embeddings via OpenAI.
- UI: Streamlit app for chat, context inspection, narrative pane, feedback controls.

### Assumptions & Constraints
- Uses OpenAI `gpt-4o-mini` for chat and `text-embedding-3-small` for embeddings.
- Docker-based local dev; environment via `.env`.
- Single-user demo by default (multi-user supported by handle).

### Milestones/Epics (no dates)
1) Repo/API/DB/LLM baseline
2) Conversation loop + retrieval + UI
3) Semantic extractor + preferences
4) Narrative + UI side panel
5) Feedback + reflection
6) Consolidation
7) Guardrails + logging/metrics
8) Seed memories + demo script + edge fixes
9) Polish UI + deploy + recordable demo

### Risks
- Rate limits or API errors from LLM provider.
- Embedding operator or extension misconfiguration in Postgres.
- Context blow-up without consolidation/guardrails.

### Open Questions
- Preferred deployment target (container registry, hosting provider)?
- Persistence strategy for logs/metrics (stdout vs. DB vs. external stack)?

