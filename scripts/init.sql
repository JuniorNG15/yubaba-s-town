CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS agent_memory (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id TEXT NOT NULL,
    sim_time TEXT NOT NULL,
    real_time TIMESTAMP DEFAULT now(),
    acteur TEXT,
    contenu TEXT NOT NULL,
    embedding vector(768),
    importance REAL DEFAULT 0.5,
    source TEXT,
    zone TEXT
);

CREATE TABLE IF NOT EXISTS kb_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source TEXT NOT NULL,
    titre TEXT,
    contenu TEXT NOT NULL,
    embedding vector(768),
    metadata JSONB DEFAULT '{}',
    created_at_sim TEXT
);

CREATE TABLE IF NOT EXISTS agent_beliefs (
    agent_id TEXT PRIMARY KEY,
    croyance_contacts REAL DEFAULT 0.33,
    croyance_puits REAL DEFAULT 0.33,
    croyance_invente REAL DEFAULT 0.33,
    confiance_dispensaire REAL DEFAULT 0.5,
    updated_at_sim TEXT
);

CREATE TABLE IF NOT EXISTS event_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type TEXT NOT NULL,
    agent_id TEXT,
    sim_time TEXT NOT NULL,
    processed_time TIMESTAMP DEFAULT now(),
    payload JSONB NOT NULL,
    schema_version TEXT DEFAULT '1.0'
);

CREATE TABLE IF NOT EXISTS indicator_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    sim_time TEXT NOT NULL,
    a_contacts REAL,
    a_puits REAL,
    a_invente REAL,
    h_entropie REAL,
    e_emergence REAL,
    confiance_moyenne REAL,
    created_at TIMESTAMP DEFAULT now()
);