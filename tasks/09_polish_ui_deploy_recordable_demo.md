## Epic: Polish UI, Recordable Demo, Deploy

### Objective
Refine the UI/UX, provide a recordable demo workflow, and add a simple deployment path.

### Outcomes
- UI looks clean and communicates context (memories, prefs, narrative) clearly.
- Repeatable demo recording steps documented (screen capture or scripted replay).
- Containerized deployment instructions verified end-to-end.

### Tasks
- [ ] UI: typography, spacing, loading states, and error toasts.
- [ ] UI: toggle sections for memories, prefs, narrative; clipboard copy for context.
- [ ] Demo: add a script/guide for a consistent recording (seed → chat → feedback → consolidate).
- [ ] Deploy: container build, env config, and runbook for a target (Docker host or PaaS).
- [x] README updates and lightweight troubleshooting.

### Acceptance Criteria
- [ ] UI renders well at common desktop widths; no obvious UX blockers.
- [ ] Demo can be recorded in one take following the guide.
- [ ] Deployment guide results in a reachable API/UI with working DB.

### Dependencies
- All prior epics.

