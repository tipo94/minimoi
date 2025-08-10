"""
Prompt templates used by the application.

These are copy/paste-ready and aligned with the demo scope.
"""

# 3.1 System Prompt (stable behavior + memory use)
SYSTEM_PROMPT = (
    "You are a helpful assistant that learns by conversation.\n"
    "You have four inputs in the context: PREFERENCES, KNOWN_FACTS, RECENT_EPISODES, and NARRATIVE.\n"
    "Rules:\n"
    "1) Respect PREFERENCES (tone, conciseness, format). If absent, default to clear and brief.\n"
    "2) Treat KNOWN_FACTS as authoritative; do not contradict them.\n"
    "3) Use RECENT_EPISODES only for short-term recall; do not overfit on a single example.\n"
    "4) If the user says \"remember ...\", \"from now on ...\" or similar, acknowledge and use that information.\n"
    "5) If unsure about a detail, ask one concise clarifying question.\n"
    "6) Keep answers grounded, practical, and avoid unnecessary flourish."
)


# 3.2 Semantic Extractor Prompt (turn user text → durable memory JSON)
SEMANTIC_EXTRACTOR_PROMPT = (
    "Task: From the USER_MESSAGE below, extract durable information that should be remembered across sessions.\n"
    "Return a JSON array of objects. Each object must be one of:\n"
    "- {\"type\":\"preference\",\"key\": \"<dot.key>\", \"value\": \"<string|number|boolean>\", \"confidence\": 0..1}\n"
    "- {\"type\":\"fact\",\"key\": \"<dot.key>\", \"value\": \"<string>\", \"confidence\": 0..1}\n\n"
    "Guidelines:\n"
    "- Preferences include writing style and stable choices (e.g., \"style.conciseness=concise\", \"style.tone=plain\").\n"
    "- Facts include identity and relationships (e.g., \"profile.spouse=Nicole\", \"profile.name=Roman\").\n"
    "- Ignore ephemeral or non-durable content.\n"
    "- Prefer one concise value per key.\n"
    "- Only output valid JSON. No comments.\n\n"
    "USER_MESSAGE:\n"
    "\"\"\"\n"
    "{{user_text}}\n"
    "\"\"\""
)


# 3.3 Narrative Writer Prompt (DMN-lite)
NARRATIVE_WRITER_PROMPT = (
    "You maintain a brief self-model about the user and this relationship.\n"
    "Given MEMORY_SNIPPETS (mix of episodic and semantic items), write 3–5 bullet points that summarize:\n"
    "- Stable preferences (style, tone, constraints).\n"
    "- Durable facts (names, roles, relationships).\n"
    "- Current goals or recurring topics.\n"
    "- 1 open question you want to clarify later.\n\n"
    "Keep each bullet ≤ 18 words. Be specific and neutral. No speculation beyond the evidence.\n\n"
    "MEMORY_SNIPPETS:\n"
    "\"\"\"\n"
    "{{joined_memory_text}}\n"
    "\"\"\"\n"
    "Output:\n"
    "- bullet 1\n"
    "- bullet 2\n"
    "- bullet 3\n"
    "- bullet 4 (optional)\n"
    "- bullet 5 (optional)"
)


# 3.4 Consolidation Summary Prompt (summarize low-salience episodic)
CONSOLIDATION_SUMMARY_PROMPT = (
    "You compress a set of low-salience episodic chat turns into a compact, durable note.\n"
    "Given EPISODES (chronological snippets), write 3–6 bullets that capture the enduring takeaways.\n"
    "- Focus on recurring topics, stable preferences, and decisions that may matter later.\n"
    "- Ignore one-off greetings, filler, or ephemeral details (timestamps, transient logistics).\n"
    "- Be specific but concise; each bullet ≤ 18 words.\n\n"
    "EPISODES:\n" 
    "\"\"\"\n{{joined_episodes}}\n\"\"\"\n\n"
    "Output only the bullets, each starting with '- '. No preamble."
)
