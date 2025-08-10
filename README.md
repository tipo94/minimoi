## Einstein Talk-Learning Agent (Current State)

### What it is

An end-to-end demo of a memory-augmented assistant that:
- Learns durable facts and preferences (semantic memory)
- Stores recent interactions (episodic memory)
- Writes and uses a short self-narrative
- Accepts feedback (👍/👎) and adjusts episodic salience
- Persists across restarts (Postgres + pgvector)

### High-level architecture

- api: FastAPI service (Python) providing chat and memory endpoints
- ui: Streamlit web client for chat, context inspection, and feedback
- db: Postgres (+ pgvector extension) with bootstrap SQL for tables and indexes

### Services and ports

- API: http://localhost:8000
- UI: http://localhost:8501
- Adminer (DB UI): http://localhost:8080 (System: PostgreSQL, Server: db, User: postgres, Pass: postgres, DB: talkagent)
- Metrics: http://localhost:8000/metrics (Prometheus text)

### Run it

Prereqs: Docker + Docker Compose

1) Environment
- Create `.env` in project root (or export equivalents):
```
LLM_API_KEY=your_openai_api_key
POSTGRES_DB=talkagent
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
```

2) Start services
```
docker compose up -d --build api ui
```

3) Open
- API docs: http://localhost:8000/docs
- UI app: http://localhost:8501

### Project layout

- api/
  - main.py: FastAPI app, conversation loop, endpoints
  - db.py: SQLAlchemy models, session helpers, vector search, persistence
  - prompts.py: Prompt templates (system, semantic extractor, narrative, consolidation summary)
- ui/
  - ui.py: Streamlit chat + context pane + feedback buttons; sidebar shows metrics and maintenance controls
- db/init/
  - 01_extensions.sql: enables pgcrypto and pgvector
  - 02_schema.sql: schema for users, messages, embeddings, memories, prefs, feedback
- docker-compose.yml: defines db, api, ui, adminer services
- Dockerfile: API image
- Dockerfile.ui: UI image

### Data model (tables)

- app_user(id UUID PK, handle TEXT UNIQUE, created_at)
- message(id UUID PK, user_id, ts, role['user'|'assistant'|'system'], text, trace_id)
- embedding(id UUID PK, target_table['message'|'mem_episodic'|'mem_semantic'], target_id UUID, kind['episodic'|'semantic'], vec VECTOR(1536))
- mem_episodic(id UUID PK, user_id, ts, text, salience REAL, tags TEXT[], source_msg_id)
- mem_semantic(id UUID PK, user_id, ts, type['fact'|'preference'|'narrative_note'|'rule'], key TEXT, value JSONB, confidence REAL, source_msg_id)
- preference(user_id UUID PK, data JSONB)
- feedback(id UUID PK, user_id, msg_id, label['up'|'down'], note, ts)
- token_usage(optional)

### Conversation loop (API)

For each /chat request:
1) Ensure user exists (by `user_handle`)
2) Write the user message
3) Retrieve preferences and top-k relevant memories (episodic + semantic) via pgvector search
4) Assemble LLM context: Preferences, Known Facts, Recent Episodes, Narrative
5) Generate reply with system prompt + context + user message
6) Write assistant message
7) Write episodic memory for the turn (+ embedding)
8) Extract semantic items (facts/preferences) from user message and persist (+ embeddings)
9) Maintain/update narrative when needed
10) Structured logs emitted with trace_id, and counters updated for metrics

### API endpoints

- POST /chat
  - Request: `{ "user_handle": "roman", "text": "Remember that my wife is Nicole..." }`
  - Response: `{ reply, injected_memories, preferences, narrative, assistant_msg_id }`

- GET /memories
  - Query: `?user_handle=roman&kind=semantic|episodic`
  - Response: list of minimal memory items

- POST /prefs
  - Request: `{ "user_handle": "roman", "data": { "style": { "conciseness": "concise" } } }`
  - Response: `{ ok, prefs }` (merged JSONB)

- POST /feedback
  - Request: `{ "user_handle": "roman", "msg_id": "<assistant_msg_id>", "label": "up|down", "note": "..." }`
  - Effect: adjusts episodic salience for the related turn

- POST /consolidate
  - Request: `{ "user_handle": "roman", "max_age_days": 7, "salience_threshold": 0.5, "limit": 50, "dry_run": true, "write_narrative": true }`
  - Effect (dry_run=false): summarizes low-salience, older episodic turns into concise bullets (semantic), writes a retrieval-friendly summary fact, prunes selected episodes, updates narrative, and records an idempotency marker for the day
  - Response: `{ ok, selected_count, bullets, pruned, written_narrative_id, written_summary_fact_id, idempotent }`

- GET /metrics
  - Prometheus-style counters/timers for basic visibility (`einstein_requests_total`, `einstein_chat_requests_total`, `einstein_chat_latency_ms_sum`)

### LLM choices

- Chat model: `gpt-4o-mini`
- Embeddings: `text-embedding-3-small` (1536-dim)

### Prompt templates (in `api/prompts.py`)

System prompt:
```
You are a helpful assistant that learns by conversation.
You have four inputs in the context: PREFERENCES, KNOWN_FACTS, RECENT_EPISODES, and NARRATIVE.
Rules:
1) Respect PREFERENCES (tone, conciseness, format). If absent, default to clear and brief.
2) Treat KNOWN_FACTS as authoritative; do not contradict them.
3) Use RECENT_EPISODES only for short-term recall; do not overfit on a single example.
4) If the user says "remember ...", "from now on ..." or similar, acknowledge and use that information.
5) If unsure about a detail, ask one concise clarifying question.
6) Keep answers grounded, practical, and avoid unnecessary flourish.
```

Semantic extractor:
```
Task: From the USER_MESSAGE below, extract durable information that should be remembered across sessions.
Return a JSON array of objects. Each object must be one of:
- {"type":"preference","key": "<dot.key>", "value": "<string|number|boolean>", "confidence": 0..1}
- {"type":"fact","key": "<dot.key>", "value": "<string>", "confidence": 0..1}

Guidelines:
- Preferences include writing style and stable choices (e.g., "style.conciseness=concise", "style.tone=plain").
- Facts include identity and relationships (e.g., "profile.spouse=Nicole", "profile.name=Roman").
- Ignore ephemeral or non-durable content.
- Prefer one concise value per key.
- Only output valid JSON. No comments.

USER_MESSAGE:
"""
{{user_text}}
"""
```

Narrative writer:
```
You maintain a brief self-model about the user and this relationship.
Given MEMORY_SNIPPETS (mix of episodic and semantic items), write 3–5 bullet points that summarize:
- Stable preferences (style, tone, constraints).
- Durable facts (names, roles, relationships).
- Current goals or recurring topics.
- 1 open question you want to clarify later.

Keep each bullet ≤ 18 words. Be specific and neutral. No speculation beyond the evidence.

MEMORY_SNIPPETS:
"""
{{joined_memory_text}}
"""
Output:
- bullet 1
- bullet 2
- bullet 3
- bullet 4 (optional)
- bullet 5 (optional)
```

Consolidation summary:
```
You compress a set of low-salience episodic chat turns into a compact, durable note.
Given EPISODES (chronological snippets), write 3–6 bullets that capture the enduring takeaways.
- Focus on recurring topics, stable preferences, and decisions that may matter later.
- Ignore one-off greetings, filler, or ephemeral details.
- Be specific but concise; each bullet ≤ 18 words.

EPISODES:
"""
{{joined_episodes}}
"""
Output only the bullets, each starting with '- '. No preamble.
```

### How memory works (concise)

- Embedding: All relevant strings are embedded with `text-embedding-3-small`
- Storage: `embedding.vec` is pgvector(1536); inserts/search use explicit CAST(:vec AS vector)
- Retrieval: top-k from both episodic and semantic joined and sorted by distance
- Semantics: extracted via LLM to `{type, key, value, confidence}` and saved to `mem_semantic` (and mirrored into `preference` when `type='preference'`)
- Narrative: freshest narrative_note is included in next turn’s context; recomputed when absent
- Feedback: updates episodic salience of messages tied to `msg_id`
- Consolidation: selects low-salience, older episodic items, summarizes into a `narrative_note` and a retrieval `fact`, prunes episodes, and marks a daily idempotency `rule`

### Developing locally (without Docker)

1) Python 3.11, then:
```
pip install -r requirements.txt
export LLM_API_KEY=your_key
export DB_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/talkagent
```
2) Start local Postgres with pgvector (or use `docker compose up db`)
3) Run API: `uvicorn api.main:app --reload`
4) Run UI: `API_BASE=http://localhost:8000 streamlit run ui/ui.py`

### Logging & metrics

- Logs: structured JSON lines with redaction; include `trace_id` across a turn
- Metrics: basic counters and latency sums exposed via `/metrics`

### Key extension points (to start the next feature quickly)

- Reflection on 👎: add critique + corrective semantic notes in `api/main.py` around feedback
- Guardrails expansion: richer schemas, retries/backoffs, and error taxonomies
- UI enhancements: show per-memory confidence, add filters, or a timeline
- Auth/multi-user UI: simple login to switch `user_handle`
- Cost/usage tracking: populate `token_usage` from LLM responses

### Troubleshooting

- 500 from API: check `LLM_API_KEY` and DB connectivity; see `docker compose logs api`
- Embedding operator error: ensure `pgvector` extension is installed (included by `db/init/01_extensions.sql`)
- UI cannot reach API: verify `API_BASE` env for `ui` (`http://api:8000`) and host port 8501

