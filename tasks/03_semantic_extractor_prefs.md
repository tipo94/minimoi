## Epic: Semantic Extractor and Preferences

### Objective
Extract durable facts and preferences from user messages and persist them. Apply preferences to control assistant style.

### Outcomes
- Semantic items saved to `mem_semantic` with `{type, key, value, confidence}`.
- Preferences mirrored into `preference` table per user.
- Assistant style (tone/conciseness/format) follows saved preferences.

### Tasks
- [x] Implement semantic extraction prompt and parsing to strict JSON.
- [x] Endpoint or internal call that runs extractor after each user message.
- [x] Persist semantic items including source message id and embeddings.
- [x] Mirror `type=preference` items into `preference` JSONB (merged per user).
- [x] Load preferences into chat context and enforce style in prompts.
- [x] Add UI affordance to view current preferences.

### Acceptance Criteria
- [x] Given input like “My wife is Nicole. Prefer concise replies.” facts and prefs are saved.
- [x] Subsequent replies are observably more concise when the preference is set.
- [x] Semantic memories appear in retrieval and in context display.

### Dependencies
- Conversation loop + retrieval.

