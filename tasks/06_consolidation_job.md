## Epic: Consolidation Job (Summarize/Prune Episodes)

### Objective
Reduce context bloat by summarizing low-salience episodic memories into compact semantic notes and pruning long tails.

### Outcomes
- A consolidation routine (endpoint/CLI) summarizes and prunes safely.
- Resulting semantic summaries are retrievable and improve context efficiency.

### Tasks
- [x] Implement `/consolidate` to select low-salience episodes per user.
- [x] Summarize selected episodes into a semantic note with provenance.
- [x] Prune or mark old low-value episodes according to thresholds.
- [x] Idempotency guards and dry-run mode; logging of actions.
- [x] Optional: UI button to trigger consolidation for the current user.

### Acceptance Criteria
- [x] Running consolidation decreases episode count without losing key info.
- [x] Semantic summaries appear in retrieval and narrative input.
- [x] No data loss for high-salience or recent episodes.

### Dependencies
- Feedback-driven salience; semantic storage.

