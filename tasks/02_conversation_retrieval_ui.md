## Epic: Conversation Loop, Retrieval, Episodic Storage, Simple UI

### Objective
Implement the chat flow with retrieval and persistence of messages/episodes. Provide a minimal UI for chatting and viewing injected context.

### Outcomes
- Chat requests persist user and assistant messages.
- Retrieval returns top‑k episodic + semantic memories sorted by distance.
- UI supports chat and displays context (memories, preferences, narrative if present).

### Tasks
- [x] Define request/response models for `/chat`.
- [x] Ensure user creation/lookup by `user_handle`.
- [x] Persist messages (role, text, timestamps, trace id).
- [x] Embed/retrieve recent episodes + semantic items by pgvector similarity.
- [x] Assemble context into: Preferences, Known Facts, Recent Episodes, Narrative.
- [x] Generate assistant reply; persist assistant message.
- [x] Write episodic memory for the turn (+ embedding).
- [x] Streamlit UI: chat input, message list, and a right pane for injected context.
- [x] UI config for API base URL; basic error handling.

### Acceptance Criteria
- [x] `/chat` produces relevant replies and includes `injected_memories` in response.
- [x] Messages and episodic memories are written and retrievable.
- [x] UI shows messages and the context used for the response.

### Dependencies
- Baseline repo/API/DB/LLM.

