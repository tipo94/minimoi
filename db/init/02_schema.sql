-- Users
CREATE TABLE IF NOT EXISTS app_user (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  handle TEXT UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Messages
CREATE TABLE IF NOT EXISTS message (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  role TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
  text TEXT NOT NULL,
  trace_id TEXT
);

-- Embeddings (unified)
CREATE TABLE IF NOT EXISTS embedding (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  target_table TEXT NOT NULL CHECK (target_table IN ('message','mem_episodic','mem_semantic')),
  target_id UUID NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('episodic','semantic')),
  vec VECTOR(1536) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_embedding_vec ON embedding USING ivfflat (vec) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_embedding_target ON embedding (target_table, target_id);

-- Episodic memory
CREATE TABLE IF NOT EXISTS mem_episodic (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  text TEXT NOT NULL,
  salience REAL NOT NULL DEFAULT 0.5,
  tags TEXT[] DEFAULT '{}',
  source_msg_id UUID REFERENCES message(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_mem_episodic_user_ts ON mem_episodic (user_id, ts DESC);

-- Semantic memory
CREATE TABLE IF NOT EXISTS mem_semantic (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  ts TIMESTAMPTZ NOT NULL DEFAULT now(),
  type TEXT NOT NULL CHECK (type IN ('fact','preference','narrative_note','rule')),
  key TEXT,
  value JSONB NOT NULL,
  confidence REAL NOT NULL DEFAULT 0.7,
  source_msg_id UUID REFERENCES message(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_mem_semantic_user_type ON mem_semantic (user_id, type);

-- Preferences cache
CREATE TABLE IF NOT EXISTS preference (
  user_id UUID PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
  data JSONB NOT NULL DEFAULT '{}'
);

-- Feedback
CREATE TABLE IF NOT EXISTS feedback (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  msg_id UUID REFERENCES message(id) ON DELETE CASCADE,
  label TEXT NOT NULL CHECK (label IN ('up','down')),
  note TEXT,
  ts TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Token usage (optional)
CREATE TABLE IF NOT EXISTS token_usage (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  msg_id UUID REFERENCES message(id) ON DELETE SET NULL,
  tokens_input INT NOT NULL DEFAULT 0,
  tokens_output INT NOT NULL DEFAULT 0,
  cost_eur NUMERIC(10,4) NOT NULL DEFAULT 0,
  ts TIMESTAMPTZ NOT NULL DEFAULT now()
);
