import os
import time
import json
import requests
from openai import OpenAI
import streamlit as st

API_BASE = os.getenv("API_BASE", "http://localhost:8000")
LLM_API_KEY = os.getenv("LLM_API_KEY")
TTS_MODEL = os.getenv("TTS_MODEL", "gpt-4o-mini-tts")  # or "tts-1"
TTS_VOICE = os.getenv("TTS_VOICE", "alloy")

_openai_client = None

def _get_openai_client() -> OpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = OpenAI(api_key=LLM_API_KEY)
    return _openai_client


def post_chat(user_handle: str, text: str) -> dict:
    url = f"{API_BASE}/chat"
    resp = requests.post(url, json={"user_handle": user_handle, "text": text}, timeout=60)
    resp.raise_for_status()
    return resp.json()


def get_memories(user_handle: str, kind: str | None = None) -> list[dict]:
    params = {"user_handle": user_handle}
    if kind:
        params["kind"] = kind
    url = f"{API_BASE}/memories"
    resp = requests.get(url, params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def post_feedback(user_handle: str, msg_id: str, label: str, note: str | None = None) -> dict:
    url = f"{API_BASE}/feedback"
    payload = {"user_handle": user_handle, "msg_id": msg_id, "label": label}
    if note:
        payload["note"] = note
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_metrics() -> str:
    url = f"{API_BASE}/metrics"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.text

def post_consolidate(user_handle: str, dry_run: bool = True) -> dict:
    url = f"{API_BASE}/consolidate"
    payload = {
        "user_handle": user_handle,
        "dry_run": dry_run,
        "max_age_days": 7,
        "salience_threshold": 0.5,
        "limit": 50,
        "write_narrative": True,
    }
    resp = requests.post(url, json=payload, timeout=120)
    resp.raise_for_status()
    return resp.json()

def main():
    st.set_page_config(page_title="Einstein Demo", layout="wide")

    with st.sidebar:
        st.markdown("## Settings")
        user_handle = st.text_input("User handle", value="roman")
        st.markdown("API: `%s`" % API_BASE)
        st.markdown("---")
        show_debug = st.checkbox("Show debug panes", value=True)
        st.markdown("---")
        st.markdown("## Metrics")
        if st.button("Refresh metrics", key="refresh_metrics_sidebar"):
            st.session_state["_metrics_refresh"] = time.time()
        try:
            metrics_text = get_metrics()
            rows = []
            for line in metrics_text.strip().splitlines():
                try:
                    name, value = line.split()
                    rows.append({"metric": name, "value": float(value)})
                except Exception:
                    pass
            if rows:
                st.dataframe(rows, use_container_width=True, hide_index=True)
            else:
                st.info("No metrics available yet.")
        except Exception as e:
            st.error(f"Failed to load metrics: {e}")

    if "messages" not in st.session_state:
        st.session_state.messages = []  # [{role, content, assistant_msg_id?}]
    if "audio_cache" not in st.session_state:
        st.session_state.audio_cache = {}  # msg_id -> bytes

    def synthesize_speech(text: str, cache_key: str) -> bytes | None:
        if not text:
            return None
        if cache_key in st.session_state.audio_cache:
            return st.session_state.audio_cache[cache_key]
        try:
            client = _get_openai_client()
            resp = client.audio.speech.create(
                model=TTS_MODEL,
                voice=TTS_VOICE,
                input=text,
            )
            audio_bytes = None
            # openai v1 may return a file-like object or raw bytes; try common attrs
            if hasattr(resp, "read"):
                audio_bytes = resp.read()
            elif hasattr(resp, "content"):
                audio_bytes = resp.content
            elif isinstance(resp, (bytes, bytearray)):
                audio_bytes = bytes(resp)
            if audio_bytes:
                st.session_state.audio_cache[cache_key] = audio_bytes
                return audio_bytes
        except Exception as e:
            st.error(f"TTS failed: {e}")
        return None

    st.title("Talk-Learning Agent")

    if prompt := st.chat_input("Type a message. Use 'remember...' to teach facts or preferences."):
        try:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.spinner("Thinking..."):
                data = post_chat(user_handle, prompt)
            st.session_state.messages.append({
                "role": "assistant",
                "content": data.get("reply", ""),
                "assistant_msg_id": data.get("assistant_msg_id"),
                "injected_memories": data.get("injected_memories", []),
                "preferences": data.get("preferences", {}),
                "narrative": data.get("narrative", []),
            })
        except Exception as e:
            st.error(f"Error: {e}")

    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.write(m["content"])
            if m["role"] == "assistant":
                # Always show Speak button for assistant messages
                ctrl_cols = st.columns([1, 10])
                with ctrl_cols[0]:
                    msg_id = m.get("assistant_msg_id") or f"noid_{hash(m.get('content',''))}"
                    if st.button("🔊 Speak", key=f"speak_{msg_id}"):
                        audio_bytes = synthesize_speech(m.get("content", ""), cache_key=msg_id)
                        if audio_bytes:
                            st.audio(audio_bytes, format="audio/mpeg")
            if m["role"] == "assistant" and show_debug:
                with st.expander("Context (injected)"):
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.markdown("**Top-k Memories**")
                        for x in (m.get("injected_memories") or [])[:6]:
                            st.write("- " + str(x))
                    with col2:
                        st.markdown("**Preferences**")
                        st.json(m.get("preferences") or {})
                    with col3:
                        st.markdown("**Self-narrative**")
                        for x in (m.get("narrative") or [])[:5]:
                            st.write("- " + str(x))
                fb_cols = st.columns([1,1,3])
                with fb_cols[0]:
                    if st.button("👍", key=f"up_{m.get('assistant_msg_id')}"):
                        try:
                            post_feedback(user_handle, m.get("assistant_msg_id", ""), "up")
                            st.toast("Thanks for the feedback!", icon="✅")
                        except Exception as e:
                            st.error(f"Feedback failed: {e}")
                with fb_cols[1]:
                    if st.button("👎", key=f"down_{m.get('assistant_msg_id')}"):
                        try:
                            post_feedback(user_handle, m.get("assistant_msg_id", ""), "down")
                            st.toast("Thanks for the feedback!", icon="✅")
                        except Exception as e:
                            st.error(f"Feedback failed: {e}")

    if show_debug:
        st.markdown("---")
        colA, colB = st.columns(2)
        with colA:
            st.subheader("Semantic memories")
            try:
                sem = get_memories(user_handle, kind="semantic")
                st.dataframe(sem, use_container_width=True, hide_index=True)
            except Exception:
                st.info("No semantic memories yet.")
        with colB:
            st.subheader("Episodic memories")
            try:
                epi = get_memories(user_handle, kind="episodic")
                st.dataframe(epi, use_container_width=True, hide_index=True)
            except Exception:
                st.info("No episodic memories yet.")

        st.markdown("---")
        st.subheader("Maintenance")
        c1, c2 = st.columns([1,1])
        with c1:
            if st.button("Consolidate (dry run)"):
                try:
                    res = post_consolidate(user_handle, dry_run=True)
                    st.json(res)
                except Exception as e:
                    st.error(f"Consolidation dry-run failed: {e}")
        with c2:
            if st.button("Consolidate now"):
                try:
                    res = post_consolidate(user_handle, dry_run=False)
                    st.success(f"Consolidated. Pruned: {res.get('pruned', 0)}")
                    st.json(res)
                except Exception as e:
                    st.error(f"Consolidation failed: {e}")


if __name__ == "__main__":
    main()

