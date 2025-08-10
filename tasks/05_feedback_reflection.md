## Epic: Feedback (Up/Down) and Reflection Flow

### Objective
Capture user feedback on assistant messages and adjust episodic salience and preferences accordingly. Optionally write corrective semantic notes on negative feedback.

### Outcomes
- Feedback persisted with label and optional note.
- Episodic salience adjusted based on feedback.
- Reflection path writes corrective notes for repeated negative patterns.
- UI has 👍/👎 buttons and an optional note box.

### Tasks
- [x] Endpoint `/feedback` to record `user_handle`, `msg_id`, `label`, `note`.
- [x] Adjust episodic salience for items linked to the message/turn.
- [ ] Optional: reflection step to generate a corrective semantic note.
- [x] UI: feedback controls per assistant message; thank-you toast.
- [x] Display salience changes or recent feedback somewhere in UI.

### Acceptance Criteria
- [x] Recording feedback updates stored data and is visible in logs/DB.
- [x] Downvotes reduce salience of associated episodes; upvotes may increase.
- [ ] Reflection creates actionable notes when patterns are detected.

### Dependencies
- Conversation loop; semantic storage.

