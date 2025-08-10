import os
import uuid
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    Float,
    ARRAY,
    JSON,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
    create_engine,
    text,
    select,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session
from sqlalchemy.engine import Engine
from sqlalchemy import event
import json
from pgvector.psycopg2 import register_vector


Base = declarative_base()


def _db_url() -> str:
    return os.getenv(
        "DB_URL",
        "postgresql+psycopg2://postgres:postgres@localhost:5432/talkagent",
    )


engine: Engine = create_engine(_db_url(), pool_pre_ping=True, future=True)


@event.listens_for(engine, "connect")
def _register_pgvector(dbapi_conn, _):
    try:
        register_vector(dbapi_conn)
    except Exception:
        # Ignore if already registered or not available
        pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@contextmanager
def session_scope() -> Session:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


class AppUser(Base):
    __tablename__ = "app_user"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    handle = Column(String, unique=True, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class Message(Base):
    __tablename__ = "message"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(PG_UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"))
    ts = Column(DateTime, nullable=False, default=datetime.utcnow)
    role = Column(String, nullable=False)
    text = Column(Text, nullable=False)
    trace_id = Column(String)


class Embedding(Base):
    __tablename__ = "embedding"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    target_table = Column(String, nullable=False)
    target_id = Column(PG_UUID(as_uuid=True), nullable=False)
    kind = Column(String, nullable=False)
    # Use pgvector via raw SQL; we keep it as Text placeholder for ORM and use explicit SQL for inserts/queries
    # to avoid dialect-specific dependencies here.
    # The column exists in DB as VECTOR(1536)
    # We'll only interact with it using text() queries.
    # vec column intentionally omitted from ORM mapping.
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_embedding_target", "target_table", "target_id"),
    )


class MemEpisodic(Base):
    __tablename__ = "mem_episodic"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(PG_UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"))
    ts = Column(DateTime, nullable=False, default=datetime.utcnow)
    text = Column(Text, nullable=False)
    salience = Column(Float, nullable=False, default=0.5)
    tags = Column(ARRAY(String), default=list)
    source_msg_id = Column(PG_UUID(as_uuid=True), ForeignKey("message.id", ondelete="SET NULL"))


class MemSemantic(Base):
    __tablename__ = "mem_semantic"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(PG_UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"))
    ts = Column(DateTime, nullable=False, default=datetime.utcnow)
    type = Column(String, nullable=False)
    key = Column(String)
    value = Column(JSON, nullable=False, default=dict)
    confidence = Column(Float, nullable=False, default=0.7)
    source_msg_id = Column(PG_UUID(as_uuid=True), ForeignKey("message.id", ondelete="SET NULL"))


class Preference(Base):
    __tablename__ = "preference"
    user_id = Column(PG_UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True)
    data = Column(JSON, nullable=False, default=dict)


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(PG_UUID(as_uuid=True), ForeignKey("app_user.id", ondelete="CASCADE"))
    msg_id = Column(PG_UUID(as_uuid=True), ForeignKey("message.id", ondelete="CASCADE"))
    label = Column(String, nullable=False)
    note = Column(Text)
    ts = Column(DateTime, nullable=False, default=datetime.utcnow)


def get_or_create_user(session: Session, handle: str) -> uuid.UUID:
    user = session.execute(select(AppUser).where(AppUser.handle == handle)).scalar_one_or_none()
    if user:
        return user.id
    user = AppUser(handle=handle)
    session.add(user)
    session.flush()
    return user.id


def write_message(session: Session, user_id: uuid.UUID, role: str, text_: str, trace_id: Optional[str] = None) -> uuid.UUID:
    msg = Message(user_id=user_id, role=role, text=text_, trace_id=trace_id)
    session.add(msg)
    session.flush()
    return msg.id


def insert_embedding(session: Session, target_table: str, target_id: uuid.UUID, kind: str, vector: Sequence[float]) -> None:
    # Use raw SQL and cast string literal to vector
    vec_literal = _to_vector_literal(vector)
    session.execute(
        text(
            "INSERT INTO embedding (target_table, target_id, kind, vec) VALUES (:tt, :tid, :kind, CAST(:vec AS vector))"
        ),
        {"tt": target_table, "tid": str(target_id), "kind": kind, "vec": vec_literal},
    )


def write_episodic(
    session: Session,
    user_id: uuid.UUID,
    text_: str,
    salience: float,
    tags: List[str],
    src_msg_id: Optional[uuid.UUID],
    vector: Optional[Sequence[float]] = None,
) -> uuid.UUID:
    row = MemEpisodic(
        user_id=user_id,
        text=text_,
        salience=salience,
        tags=tags or [],
        source_msg_id=src_msg_id,
    )
    session.add(row)
    session.flush()
    if vector is not None:
        insert_embedding(session, "mem_episodic", row.id, "episodic", vector)
    return row.id


def write_semantic(
    session: Session,
    user_id: uuid.UUID,
    type_: str,
    key: Optional[str],
    value: Dict[str, Any],
    conf: float,
    src_msg_id: Optional[uuid.UUID],
    vector: Optional[Sequence[float]] = None,
) -> uuid.UUID:
    # Soft-archive any previous records for the same (user_id, type, key) to prefer latest
    if key is not None:
        session.execute(
            text(
                "UPDATE mem_semantic SET confidence = 0 WHERE user_id = :uid AND type = :type AND key = :key"
            ),
            {"uid": str(user_id), "type": type_, "key": key},
        )
    row = MemSemantic(
        user_id=user_id,
        type=type_,
        key=key,
        value=value,
        confidence=conf,
        source_msg_id=src_msg_id,
    )
    session.add(row)
    session.flush()
    if vector is not None:
        insert_embedding(session, "mem_semantic", row.id, "semantic", vector)
    return row.id


def retrieve_prefs(session: Session, user_id: uuid.UUID) -> Dict[str, Any]:
    row = session.get(Preference, user_id)
    data = row.data if row else {}
    # default baseline
    baseline = {"style": {"conciseness": "default", "tone": "neutral"}}
    # shallow merge
    merged = {**baseline, **(data or {})}
    return merged


def save_prefs(session: Session, user_id: uuid.UUID, new_data: Dict[str, Any]) -> Dict[str, Any]:
    row = session.get(Preference, user_id)
    if not row:
        row = Preference(user_id=user_id, data=new_data)
        session.add(row)
        session.flush()
        return row.data
    # merge at DB using jsonb || to preserve nested keys best-effort
    session.execute(
        text("UPDATE preference SET data = data || CAST(:new_data AS jsonb) WHERE user_id = :uid"),
        {"new_data": json.dumps(new_data), "uid": str(user_id)},
    )
    session.flush()
    # re-read
    row = session.get(Preference, user_id)
    return row.data


def current_narrative(session: Session, user_id: uuid.UUID) -> List[str]:
    row = (
        session.execute(
            text(
                "SELECT value FROM mem_semantic WHERE user_id = :uid AND type = 'narrative_note' ORDER BY ts DESC LIMIT 1"
            ),
            {"uid": str(user_id)},
        )
        .mappings()
        .first()
    )
    if not row:
        return []
    value = row["value"]
    if isinstance(value, dict) and isinstance(value.get("bullets"), list):
        return [str(x) for x in value["bullets"]][:5]
    return []


def write_narrative(session: Session, user_id: uuid.UUID, bullets: List[str]) -> None:
    session.execute(
        text(
            "INSERT INTO mem_semantic (user_id, type, key, value, confidence) VALUES (:uid, 'narrative_note', NULL, CAST(:val AS jsonb), 1.0)"
        ),
        {"uid": str(user_id), "val": json.dumps({"bullets": bullets})},
    )


def semantic_search(
    session: Session, user_id: uuid.UUID, query_vec: Sequence[float], k: int = 8
) -> List[Dict[str, Any]]:
    q_vec_literal = _to_vector_literal(query_vec)
    # Search episodic
    epi_sql = text(
        """
        SELECT e.target_id AS id, me.text AS text, 'episodic' AS type, NULL::text AS key,
               (e.vec <-> CAST(:q AS vector)) AS distance
        FROM embedding e
        JOIN mem_episodic me ON me.id = e.target_id
        WHERE e.target_table = 'mem_episodic' AND e.kind = 'episodic' AND me.user_id = :uid
        ORDER BY e.vec <-> CAST(:q AS vector)
        LIMIT :k
        """
    )
    sem_sql = text(
        """
        SELECT e.target_id AS id, CONCAT(ms.key, ': ', COALESCE(ms.value->>'text', '')) AS text,
               'semantic' AS type, ms.key AS key, (e.vec <-> CAST(:q AS vector)) AS distance
        FROM embedding e
        JOIN mem_semantic ms ON ms.id = e.target_id
        WHERE e.target_table = 'mem_semantic' AND e.kind = 'semantic' AND ms.user_id = :uid AND ms.type IN ('fact','preference') AND ms.confidence > 0
        ORDER BY e.vec <-> CAST(:q AS vector)
        LIMIT :k
        """
    )
    epi = session.execute(epi_sql, {"q": q_vec_literal, "uid": str(user_id), "k": k}).mappings().all()
    sem = session.execute(sem_sql, {"q": q_vec_literal, "uid": str(user_id), "k": k}).mappings().all()
    rows = sorted([*epi, *sem], key=lambda r: r["distance"])[:k]
    results: List[Dict[str, Any]] = []
    for r in rows:
        results.append({
            "id": str(r["id"]),
            "type": r["type"],
            "text": r["text"],
            "key": r.get("key"),
        })
    return results


def _to_vector_literal(vec: Sequence[float]) -> str:
    # pgvector expects textual input like: [0.1, 0.2, ...]
    # keep at reasonable precision
    return "[" + ", ".join(f"{float(x):.7g}" for x in vec) + "]"


def insert_feedback_and_adjust(session: Session, msg_id: uuid.UUID, label: str, note: Optional[str] = None) -> None:
    # find message and user
    msg = session.get(Message, msg_id)
    if not msg:
        return
    session.add(Feedback(user_id=msg.user_id, msg_id=msg_id, label=label, note=note))
    delta = 0.1 if label == "up" else -0.2
    session.execute(
        text(
            "UPDATE mem_episodic SET salience = GREATEST(0, LEAST(1, salience + :d)) WHERE source_msg_id = :mid"
        ),
        {"d": delta, "mid": str(msg_id)},
    )


def list_memories(
    session: Session, user_id: uuid.UUID, kind: Optional[str] = None
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    if kind in (None, "episodic"):
        rows = (
            session.execute(
                text(
                    "SELECT id, ts, text, salience, tags FROM mem_episodic WHERE user_id = :uid ORDER BY ts DESC LIMIT 200"
                ),
                {"uid": str(user_id)},
            )
            .mappings()
            .all()
        )
        for r in rows:
            results.append(
                {
                    "id": str(r["id"]),
                    "type": "episodic",
                    "text": r["text"],
                    "key": None,
                    "value": None,
                    "confidence": None,
                }
            )
    if kind in (None, "semantic"):
        rows = (
            session.execute(
                text(
                    "SELECT id, ts, type, key, value, confidence FROM mem_semantic WHERE user_id = :uid AND type IN ('fact','preference') AND confidence > 0 ORDER BY ts DESC LIMIT 200"
                ),
                {"uid": str(user_id)},
            )
            .mappings()
            .all()
        )
        for r in rows:
            if isinstance(r["value"], dict):
                text_val = r["value"].get("text")
                if text_val is None:
                    # Fallback to compact JSON for any non-standard semantic shape
                    text_val = json.dumps(r["value"], ensure_ascii=False)
            else:
                text_val = str(r["value"])
            results.append(
                {
                    "id": str(r["id"]),
                    "type": "semantic",
                    "text": text_val,
                    "key": r["key"],
                    "value": r["value"],
                    "confidence": r["confidence"],
                }
            )
    return results


# ---- Consolidation helpers ----
def select_low_salience_episodes(
    session: Session,
    user_id: uuid.UUID,
    max_age_days: int = 7,
    salience_threshold: float = 0.5,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Return low-salience, older episodic items for a user, oldest-first up to limit."""
    rows = (
        session.execute(
            text(
                """
                SELECT id, ts, text, salience
                FROM mem_episodic
                WHERE user_id = :uid
                  AND ts < now() - (:age * INTERVAL '1 day')
                  AND salience <= :thr
                ORDER BY ts ASC
                LIMIT :lim
                """
            ),
            {"uid": str(user_id), "age": max_age_days, "thr": salience_threshold, "lim": limit},
        )
        .mappings()
        .all()
    )
    return [{"id": str(r["id"]), "ts": r["ts"], "text": r["text"], "salience": float(r["salience"]) } for r in rows]


def prune_episodes_by_ids(session: Session, episode_ids: List[str]) -> int:
    if not episode_ids:
        return 0
    # Delete episodic rows
    session.query(MemEpisodic).filter(MemEpisodic.id.in_([uuid.UUID(x) for x in episode_ids])).delete(synchronize_session=False)
    # Delete associated embeddings
    session.query(Embedding).filter(
        (Embedding.target_table == 'mem_episodic') & (Embedding.target_id.in_([uuid.UUID(x) for x in episode_ids]))
    ).delete(synchronize_session=False)
    return len(episode_ids)


def write_consolidated_semantic(
    session: Session,
    user_id: uuid.UUID,
    bullets: List[str],
    src_msg_id: Optional[uuid.UUID],
    vector: Optional[Sequence[float]] = None,
    source_episode_ids: Optional[List[str]] = None,
) -> uuid.UUID:
    value = {"bullets": bullets, "source_episode_ids": source_episode_ids or []}
    # key can be a rolling label to avoid overwriting previous consolidations; use date bucket
    key = f"consolidation.{datetime.utcnow().strftime('%Y%m%d')}.{str(user_id)[:8]}"
    row_id = write_semantic(
        session,
        user_id=user_id,
        type_="narrative_note",
        key=None,  # keep narrative_note's key as NULL, consistent with current_narrative
        value=value,
        conf=1.0,
        src_msg_id=src_msg_id,
        vector=vector,
    )
    return row_id


def write_summary_fact(
    session: Session,
    user_id: uuid.UUID,
    key: str,
    bullets: List[str],
    src_msg_id: Optional[uuid.UUID],
    vector: Optional[Sequence[float]] = None,
    source_episode_ids: Optional[List[str]] = None,
) -> uuid.UUID:
    text_value = " ".join(bullets)
    value = {"text": text_value, "bullets": bullets, "source_episode_ids": source_episode_ids or []}
    row_id = write_semantic(
        session,
        user_id=user_id,
        type_="fact",
        key=key,
        value=value,
        conf=0.9,
        src_msg_id=src_msg_id,
        vector=vector,
    )
    return row_id


def get_rule_value(session: Session, user_id: uuid.UUID, key: str) -> Optional[Dict[str, Any]]:
    row = (
        session.execute(
            text(
                "SELECT value FROM mem_semantic WHERE user_id = :uid AND type = 'rule' AND key = :key ORDER BY ts DESC LIMIT 1"
            ),
            {"uid": str(user_id), "key": key},
        )
        .mappings()
        .first()
    )
    return row["value"] if row else None


def set_rule_value(session: Session, user_id: uuid.UUID, key: str, value: Dict[str, Any]) -> uuid.UUID:
    return write_semantic(
        session,
        user_id=user_id,
        type_="rule",
        key=key,
        value=value,
        conf=1.0,
        src_msg_id=None,
        vector=None,
    )

