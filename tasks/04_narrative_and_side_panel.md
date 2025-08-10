## Epic: Self-Narrative Writer and UI Side Panel

### Objective
Maintain a brief self-narrative summarizing durable preferences, facts, recurring topics, and one open question. Display it in the UI.

### Outcomes
- Narrative note stored as `mem_semantic(type='narrative_note')` with recent content.
- UI side panel shows the current narrative; recalculated when absent or stale.

### Tasks
- [x] Implement narrative prompt over recent salient memory snippets.
- [x] Write newest narrative into `mem_semantic` with proper type/tagging.
- [x] Load narrative into chat context when present; otherwise recompute.
- [x] UI: right pane section to display narrative bullets.

### Acceptance Criteria
- [x] Narrative is concise (3–5 bullets), specific, and grounded in stored memories.
- [x] Narrative updates on material memory changes or when missing.
- [x] UI displays narrative clearly alongside chat.

### Dependencies
- Semantic extractor + preferences; retrieval.

