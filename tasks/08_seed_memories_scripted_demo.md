## Epic: Seed Memories, Scripted Demo, Edge Fixes

### Objective
Prepare a scripted demo by seeding a few memories and validating end-to-end flows. Address edge cases discovered during dry runs.

### Outcomes
- Seed script populates sample users, messages, semantic/episodic memories.
- A linear demo script exercises preferences, facts, retrieval, narrative, and feedback.
- Identified edge cases fixed or documented as known limitations.

### Tasks
- [ ] Create a seed script (API or CLI) to populate memories and prefs.
- [ ] Author a demo script with expected assistant responses and checks.
- [ ] Run demo; capture logs/metrics; iterate on failure points.
- [ ] Fix retrieval thresholds, prompt tweaks, and schema nits as needed.
- [ ] Document how to run the demo locally.

### Acceptance Criteria
- [ ] One-command seeding; demo completes with expected outcomes.
- [ ] Demo shows preferences affecting style and retrieval grounding replies.
- [ ] No unhandled exceptions; doc lists any remaining caveats.

### Dependencies
- All core features through narrative and feedback.

