# app/main.py
from fastapi import FastAPI, Depends, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, ValidationError
from typing import List, Optional, Literal, Dict, Any
import uuid, datetime as dt, time, json, logging, re
import os
from openai import OpenAI
from prompts import (
    SYSTEM_PROMPT as SYSTEM_PROMPT_FULL,
    SEMANTIC_EXTRACTOR_PROMPT,
    NARRATIVE_WRITER_PROMPT,
    CONSOLIDATION_SUMMARY_PROMPT,
)
from sqlalchemy.orm import Session
import db as db

# --- Replace with your actual DB + LLM clients ---
# from .db import pg
# from .llm import generate, embed

app = FastAPI(title="Talk-Learning Agent (Minimal Demo)")
client = OpenAI(api_key=os.getenv("LLM_API_KEY"))
# Use full system prompt from prompts module
SYSTEM_PROMPT = SYSTEM_PROMPT_FULL
# basic JSON-line logging
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(message)s")
# ---------- Schemas ----------

Role = Literal["user", "assistant", "system"]

class ChatIn(BaseModel):
    user_handle: str
    text: str
    trace_id: Optional[str] = None

class ChatOut(BaseModel):
    reply: str
    injected_memories: List[str]
    preferences: Dict[str, Any]
    narrative: List[str]  # 3–5 bullets
    assistant_msg_id: str

class FeedbackIn(BaseModel):
    user_handle: str
    msg_id: str
    label: Literal["up","down"]
    note: Optional[str] = None

class MemoryItem(BaseModel):
    id: str
    type: Literal["episodic","semantic"]
    text: Optional[str] = None
    key: Optional[str] = None
    value: Optional[Dict[str, Any]] = None
    confidence: Optional[float] = None

class PrefsUpdate(BaseModel):
    user_handle: str
    data: Dict[str, Any]  # merged into preference.data
    trace_id: Optional[str] = None

class ConsolidateIn(BaseModel):
    user_handle: str
    max_age_days: int = 7
    salience_threshold: float = 0.5
    limit: int = 50
    dry_run: bool = True
    write_narrative: bool = True
    trace_id: Optional[str] = None

def get_db():
    with db.session_scope() as session:
        yield session

def embed_text(text: str):
    """Get a 1536-dim embedding vector from OpenAI."""
    emb = client.embeddings.create(
        model="text-embedding-3-small",
        input=text
    )
    return emb.data[0].embedding

def dot_to_nested(dot_key: str, value: Any) -> Dict[str, Any]:
    parts = [p for p in (dot_key or "").split(".") if p]
    if not parts:
        return {}
    out: Dict[str, Any] = {parts[-1]: value}
    for name in reversed(parts[:-1]):
        out = {name: out}
    return out

class ExtractedItem(BaseModel):
    type: Literal["preference", "fact"]
    key: str
    value: Any
    confidence: float = Field(ge=0.0, le=1.0)


def _redact(s: str) -> str:
    if not s:
        return s
    # Basic API key redaction patterns
    s = re.sub(r"(sk-[A-Za-z0-9]{10,})", "***redacted***", s)
    s = re.sub(r"(Bearer\s+[A-Za-z0-9\-\._]+)", "Bearer ***redacted***", s, flags=re.IGNORECASE)
    return s


def extract_semantics(user_text: str) -> List[Dict[str, Any]]:
    """
    Call LLM with Semantic Extractor prompt (below) and parse JSON list of items:
    [{"type":"preference","key":"style.conciseness","value":"concise","confidence":0.9}, ...]
    """
    try:
        prompt = SEMANTIC_EXTRACTOR_PROMPT.replace("{{user_text}}", user_text)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You extract JSON only. Output valid JSON array."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )
        content = resp.choices[0].message.content.strip()
        # Strip common code-fence wrappers
        if content.startswith("```"):
            # remove first line fence
            parts = content.split("\n", 1)
            content = parts[1] if len(parts) == 2 else "[]"
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()
        # Also handle leading ```json
        if content.startswith("json\n"):
            content = content[5:]
        try:
            data = json.loads(content)
        except Exception:
            # Fallback: try to extract JSON array brackets
            start = content.find("[")
            end = content.rfind("]")
            if start != -1 and end != -1 and end > start:
                data = json.loads(content[start : end + 1])
            else:
                raise
        if isinstance(data, list):
            cleaned = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                try:
                    model = ExtractedItem(**{
                        "type": item.get("type"),
                        "key": item.get("key"),
                        "value": item.get("value"),
                        "confidence": float(item.get("confidence", 0.7)),
                    })
                    cleaned.append(model.model_dump())
                except ValidationError as ve:
                    logging.warning("extract_semantics validation error: %s", _redact(str(ve)))
            return cleaned
        return []
    except Exception:
        return []

def write_narrative(user_id, bullets: List[str]) -> None:
    # Deprecated local stub; kept for compatibility if referenced elsewhere
    return None

def build_context(prefs, memories, narrative_bullets) -> str:
    # Compact context assembly for LLM
    prefs_str = f"PREFERENCES: {prefs}"
    facts = [m['text'] for m in memories if m.get('type') == 'semantic' and m.get('key')]
    epis = [m['text'] for m in memories if m.get('type') == 'episodic']
    narrative_str = "NARRATIVE:\n- " + "\n- ".join(narrative_bullets) if narrative_bullets else "NARRATIVE: (none)"
    mem_str = "KNOWN_FACTS:\n" + "\n".join(f"- {f}" for f in facts[:6])
    epi_str = "RECENT_EPISODES:\n" + "\n".join(f"- {e}" for e in epis[:6])
    return "\n\n".join([prefs_str, mem_str, epi_str, narrative_str])


def generate_reply(system_prompt: str, context: str, user_text: str, prefs: dict) -> str:
    resp = client.chat.completions.create(
        model="gpt-4o-mini",  # cheaper, good for demos
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "system", "content": context},
            {"role": "user", "content": user_text}
        ],
        temperature=0.7
    )
    return resp.choices[0].message.content.strip()

def update_salience_from_feedback(session: Session, msg_id: uuid.UUID, label: str, note: Optional[str] = None):
    db.insert_feedback_and_adjust(session, msg_id, label, note)

def current_narrative(session: Session, user_id: uuid.UUID) -> List[str]:
    return db.current_narrative(session, user_id)

def recompute_narrative(user_id: uuid.UUID, memories: List[Dict[str,Any]]) -> List[str]:
    """
    Call LLM with Narrative Writer prompt, return 3–5 bullets.
    """
    joined = []
    for m in memories[:20]:
        # Prefer readable snippets
        if m.get("text"):
            joined.append(m["text"])
        elif m.get("key") and m.get("value"):
            val_text = m["value"].get("text") if isinstance(m.get("value"), dict) else str(m.get("value"))
            joined.append(f"{m['key']}: {val_text}")
    prompt = NARRATIVE_WRITER_PROMPT.replace("{{joined_memory_text}}", "\n".join(joined))
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Write 3-5 concise bullets. No preamble."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    text = resp.choices[0].message.content.strip()
    bullets = []
    for line in text.splitlines():
        t = line.strip()
        if not t:
            continue
        if t.startswith("- "):
            t = t[2:].strip()
        bullets.append(t)
        if len(bullets) >= 5:
            break
    return bullets or [
        "Stable preference unknown; default to clear and brief.",
        "No durable facts extracted yet.",
        "Open question: what level of technical detail do you prefer?",
    ]


def summarize_episodes(episodes: List[Dict[str, Any]]) -> List[str]:
    if not episodes:
        return []
    text_blocks = []
    for e in episodes:
        ts = e.get("ts")
        t = e.get("text", "").strip()
        text_blocks.append(f"- {t}")
    prompt = CONSOLIDATION_SUMMARY_PROMPT.replace("{{joined_episodes}}", "\n".join(text_blocks))
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Write concise bullets only. No intro."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
    )
    text = resp.choices[0].message.content.strip()
    bullets: List[str] = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("- "):
            s = s[2:].strip()
        bullets.append(s)
        if len(bullets) >= 6:
            break
    return bullets

# ---------- Routes ----------

@app.post("/chat", response_model=ChatOut)
def chat(inp: ChatIn, request: Request, session: Session = Depends(get_db)):
    user_id = db.get_or_create_user(session, inp.user_handle)
    trace_id = inp.trace_id or request.headers.get("x-trace-id") or str(uuid.uuid4())
    t0 = time.time()

    # Log user msg
    user_msg_id = db.write_message(session, user_id, "user", inp.text, trace_id=trace_id)

    # Retrieve prefs first (avoid tainting transaction if optional steps fail)
    prefs = db.retrieve_prefs(session, user_id)

    # Extract semantics (durable facts & prefs) first; treat any write as a material change
    material_change = False
    pref_change = False
    written_snippets: list[str] = []
    for item in extract_semantics(inp.text):
        t = item["type"]
        key = item.get("key")
        val_text = item.get("value")
        conf = item.get("confidence", 0.7)
        sem_vec = embed_text(f"{key}: {val_text}") if key and val_text is not None else None
        if t == "preference":
            db.write_semantic(session, user_id, "preference", key, {"text": val_text}, conf, src_msg_id=user_msg_id, vector=sem_vec)
            # mirror into preference cache (best-effort shallow/nested merge)
            new_data = dot_to_nested(key, val_text)
            db.save_prefs(session, user_id, new_data)
            material_change = True
            pref_change = True
            if key and val_text is not None:
                written_snippets.append(f"{key}: {val_text}")
        elif t == "fact":
            db.write_semantic(session, user_id, "fact", key, {"text": val_text}, conf, src_msg_id=user_msg_id, vector=sem_vec)
            material_change = True
            if key and val_text is not None:
                written_snippets.append(f"{key}: {val_text}")

    # If preferences changed, refresh prefs for this turn so reply reflects updates
    if pref_change:
        prefs = db.retrieve_prefs(session, user_id)

    # Embed user message and retrieve memories (after semantic writes so retrieval can include them)
    q_vec = embed_text(inp.text)
    memories = db.semantic_search(session, user_id, q_vec, k=8)

    # Narrative (use cached; recompute when missing or on material memory changes)
    narrative_bullets = current_narrative(session, user_id)
    if not narrative_bullets or material_change:
        # Ensure the recompute sees the new facts/prefs even if retrieval didn't return them yet
        if written_snippets:
            extra = [{"text": s} for s in written_snippets]
            memories = (extra + memories)[:20]
        narrative_bullets = recompute_narrative(user_id, memories)
        db.write_narrative(session, user_id, narrative_bullets)

    # Build context + generate
    ctx = build_context(prefs, memories, narrative_bullets)
    reply = generate_reply(SYSTEM_PROMPT, ctx, inp.text, prefs)

    # Log assistant msg
    asst_msg_id = db.write_message(session, user_id, "assistant", reply, trace_id=trace_id)

    # Save episodic (the turn) with embedding
    episodic_text = f"User said: {inp.text} | Assistant: {reply}"
    epi_vec = embed_text(episodic_text)
    db.write_episodic(
        session,
        user_id,
        text_=episodic_text,
        salience=0.6,
        tags=["chat"],
        src_msg_id=user_msg_id,
        vector=epi_vec,
    )

    dur_ms = int((time.time() - t0) * 1000)
    logging.info(json.dumps({
        "event": "chat_turn",
        "trace_id": trace_id,
        "user": inp.user_handle,
        "dur_ms": dur_ms,
        "written_semantic": written_snippets,
    }))
    return ChatOut(
        reply=reply,
        injected_memories=[m.get("text") or m.get("key", "") for m in memories][:6],
        preferences=prefs,
        narrative=narrative_bullets,
        assistant_msg_id=str(asst_msg_id),
    )

@app.post("/feedback")
def feedback(inp: FeedbackIn, session: Session = Depends(get_db)):
    update_salience_from_feedback(session, uuid.UUID(inp.msg_id), inp.label, inp.note)
    return {"ok": True}

@app.get("/memories", response_model=List[MemoryItem])
def list_memories(user_handle: str, kind: Optional[Literal["episodic","semantic"]] = None, session: Session = Depends(get_db)):
    user_id = db.get_or_create_user(session, user_handle)
    rows = db.list_memories(session, user_id, kind)
    return rows

@app.post("/prefs")
def update_prefs(inp: PrefsUpdate, session: Session = Depends(get_db)):
    user_id = db.get_or_create_user(session, inp.user_handle)
    merged = db.save_prefs(session, user_id, inp.data)
    # Recompute narrative on preference updates (material memory change)
    try:
        # Use a broad memory snapshot for narrative recomputation
        sem = db.list_memories(session, user_id, kind="semantic")
        epi = db.list_memories(session, user_id, kind="episodic")
        # Prioritize recent semantic first, then episodic
        memories = (sem[:12] if isinstance(sem, list) else []) + (epi[:8] if isinstance(epi, list) else [])
        bullets = recompute_narrative(user_id, memories)
        db.write_narrative(session, user_id, bullets)
    except Exception:
        # Best-effort; do not fail prefs update if narrative recompute fails
        pass
    return {"ok": True, "prefs": merged}

@app.post("/consolidate")
def consolidate(inp: ConsolidateIn, session: Session = Depends(get_db)):
    user_id = db.get_or_create_user(session, inp.user_handle)
    # Idempotency guard: if a consolidation rule exists with today's stamp, return early in dry-run
    today_key = dt.datetime.utcnow().strftime("%Y-%m-%d")
    guard = db.get_rule_value(session, user_id, key=f"consolidation.last_run")
    already_today = isinstance(guard, dict) and guard.get("date") == today_key
    if already_today and not inp.dry_run:
        return {"ok": True, "idempotent": True, "message": "Already consolidated today"}

    episodes = db.select_low_salience_episodes(
        session,
        user_id,
        max_age_days=inp.max_age_days,
        salience_threshold=inp.salience_threshold,
        limit=inp.limit,
    )
    bullets = summarize_episodes(episodes)
    result: Dict[str, Any] = {
        "selected_count": len(episodes),
        "bullets": bullets,
        "pruned": 0,
        "written_narrative_id": None,
        "written_summary_fact_id": None,
        "idempotent": already_today,
    }
    if inp.dry_run:
        return {"ok": True, **result}

    # Write semantic summary and prune episodes
    if bullets:
        sem_vec = embed_text(" ".join(bullets))
        nar_id = db.write_consolidated_semantic(
            session,
            user_id,
            bullets,
            src_msg_id=None,
            vector=sem_vec,
            source_episode_ids=[e["id"] for e in episodes],
        )
        result["written_narrative_id"] = str(nar_id)
        # Also write a compact fact so it participates in retrieval
        fact_key = f"summary.{today_key}"
        fact_id = db.write_summary_fact(
            session,
            user_id,
            key=fact_key,
            bullets=bullets,
            src_msg_id=None,
            vector=sem_vec,
            source_episode_ids=[e["id"] for e in episodes],
        )
        result["written_summary_fact_id"] = str(fact_id)
        # Optionally update narrative as well
        if inp.write_narrative:
            # Recompute narrative using a mix of recent semantic + remaining episodic
            sem = db.list_memories(session, user_id, kind="semantic")
            epi = db.list_memories(session, user_id, kind="episodic")
            memories = (sem[:12] if isinstance(sem, list) else []) + (epi[:8] if isinstance(epi, list) else [])
            bullets_narr = recompute_narrative(user_id, memories)
            db.write_narrative(session, user_id, bullets_narr)
    # Prune selected episodes after summarization
    pruned = db.prune_episodes_by_ids(session, [e["id"] for e in episodes])
    # Mark rule as executed today for idempotency tracking
    db.set_rule_value(session, user_id, key="consolidation.last_run", value={"date": today_key, "count": pruned})
    result["pruned"] = pruned
    try:
        print(f"[consolidate] user={inp.user_handle} selected={len(episodes)} pruned={pruned}")
    except Exception:
        pass
    return {"ok": True, **result}


# ---- Metrics ----
_COUNTERS: dict[str, int] = {"requests_total": 0, "chat_requests_total": 0}
_LAT_SUM: dict[str, float] = {"chat_latency_ms_sum": 0.0}


@app.middleware("http")
async def _metrics_and_logging(request: Request, call_next):
    _COUNTERS["requests_total"] = _COUNTERS.get("requests_total", 0) + 1
    start = time.time()
    trace_id = request.headers.get("x-trace-id")
    try:
        logging.info(json.dumps({
            "event": "api_request",
            "trace_id": trace_id,
            "method": request.method,
            "path": request.url.path,
        }))
    except Exception:
        pass
    try:
        response = await call_next(request)
        return response
    finally:
        dur_ms = (time.time() - start) * 1000
        path = request.url.path
        if path == "/chat":
            _COUNTERS["chat_requests_total"] = _COUNTERS.get("chat_requests_total", 0) + 1
            _LAT_SUM["chat_latency_ms_sum"] = _LAT_SUM.get("chat_latency_ms_sum", 0.0) + dur_ms
        try:
            logging.info(json.dumps({
                "event": "api_response",
                "trace_id": trace_id,
                "path": path,
                "dur_ms": int(dur_ms),
            }))
        except Exception:
            pass


@app.get("/metrics")
def metrics():
    lines = [
        f"einstein_requests_total {_COUNTERS.get('requests_total', 0)}",
        f"einstein_chat_requests_total {_COUNTERS.get('chat_requests_total', 0)}",
        f"einstein_chat_latency_ms_sum {_LAT_SUM.get('chat_latency_ms_sum', 0.0):.3f}",
    ]
    return PlainTextResponse("\n".join(lines) + "\n")
