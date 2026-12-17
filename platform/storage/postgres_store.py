"""Stockage PostgreSQL + pgvector : mémoire épisodique, KB vectorielle, croyances, event_log.

Remplace SQLite. Toutes les tables sont créées à l'initialisation.

Chaque table d'état porte un ``run_id`` : deux exécutions ne se mélangent plus.
"""

from __future__ import annotations

import json
from typing import Any

try:  # dépendance optionnelle : les tests sans PostgreSQL peuvent importer ce module
    import psycopg2
    import psycopg2.extras
except ImportError:  # pragma: no cover - dépend de l'environnement
    psycopg2 = None

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

-- Mémoire épisodique individuelle (par agent, croissante)
CREATE TABLE IF NOT EXISTS agent_memory (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id TEXT NOT NULL DEFAULT 'legacy',
    agent_id TEXT NOT NULL,
    sim_time TEXT NOT NULL,
    real_time TIMESTAMP DEFAULT now(),
    acteur TEXT,
    contenu TEXT NOT NULL,
    embedding vector(768),
    importance REAL DEFAULT 0.5,
    source TEXT,
    zone TEXT,
    CONSTRAINT chk_importance CHECK (importance >= 0 AND importance <= 1)
);
CREATE INDEX IF NOT EXISTS idx_memory_sim_time ON agent_memory(sim_time);
CREATE INDEX IF NOT EXISTS idx_memory_embedding ON agent_memory USING hnsw (embedding vector_cosine_ops);

-- Base de connaissances partagée (RAG vectoriel, figée, indépendante du run)
CREATE TABLE IF NOT EXISTS kb_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source TEXT NOT NULL,
    titre TEXT,
    contenu TEXT NOT NULL,
    embedding vector(768),
    metadata JSONB DEFAULT '{}',
    created_at_sim TEXT
);
CREATE INDEX IF NOT EXISTS idx_kb_embedding ON kb_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_kb_source ON kb_chunks(source);

-- Croyances courantes par agent et par run (mémoire collective calculée à la volée)
CREATE TABLE IF NOT EXISTS agent_beliefs (
    run_id TEXT NOT NULL DEFAULT 'legacy',
    agent_id TEXT NOT NULL,
    croyance_contacts REAL DEFAULT 0.33,
    croyance_puits REAL DEFAULT 0.33,
    croyance_invente REAL DEFAULT 0.33,
    confiance_dispensaire REAL DEFAULT 0.5,
    updated_at_sim TEXT,
    PRIMARY KEY (run_id, agent_id),
    CONSTRAINT chk_confiance CHECK (confiance_dispensaire >= 0 AND confiance_dispensaire <= 1)
);

-- Journal des événements bruts (rejeu, traçabilité)
CREATE TABLE IF NOT EXISTS event_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id TEXT NOT NULL DEFAULT 'legacy',
    event_type TEXT NOT NULL,
    agent_id TEXT,
    sim_time TEXT NOT NULL,
    processed_time TIMESTAMP DEFAULT now(),
    payload JSONB NOT NULL,
    schema_version INTEGER DEFAULT 1,
    sequence INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_event_sim_time ON event_log(sim_time);
CREATE INDEX IF NOT EXISTS idx_event_type ON event_log(event_type);

-- Indicateurs calculés (A(t), H(t), E(t), confiance)
CREATE TABLE IF NOT EXISTS indicator_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id TEXT NOT NULL DEFAULT 'legacy',
    sim_time TEXT NOT NULL,
    a_contacts REAL,
    a_puits REAL,
    a_invente REAL,
    h_entropie REAL,
    e_emergence REAL,
    confiance_moyenne REAL,
    created_at TIMESTAMP DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_indicators_sim_time ON indicator_snapshots(sim_time);

-- Métriques de sobriété du run (CodeCarbon et compteurs LLM)
CREATE TABLE IF NOT EXISTS run_metrics (
    run_id TEXT PRIMARY KEY,
    nb_tours INTEGER,
    nb_agents INTEGER,
    mode TEXT,
    appels_s1 INTEGER DEFAULT 0,
    appels_s2 INTEGER DEFAULT 0,
    replis_s2 INTEGER DEFAULT 0,
    tokens_entree_total BIGINT DEFAULT 0,
    tokens_sortie_total BIGINT DEFAULT 0,
    energie_kwh_total DOUBLE PRECISION DEFAULT 0,
    carbone_kgco2_total DOUBLE PRECISION DEFAULT 0,
    duree_reelle_s DOUBLE PRECISION DEFAULT 0,
    codecarbon_disponible BOOLEAN DEFAULT FALSE,
    rapport JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMP DEFAULT now()
);

-- Migrations pour les bases créées avant l'ajout de run_id
ALTER TABLE agent_memory ADD COLUMN IF NOT EXISTS run_id TEXT NOT NULL DEFAULT 'legacy';
ALTER TABLE event_log ADD COLUMN IF NOT EXISTS run_id TEXT NOT NULL DEFAULT 'legacy';
ALTER TABLE event_log ADD COLUMN IF NOT EXISTS sequence INTEGER DEFAULT 0;
ALTER TABLE indicator_snapshots ADD COLUMN IF NOT EXISTS run_id TEXT NOT NULL DEFAULT 'legacy';
ALTER TABLE agent_beliefs ADD COLUMN IF NOT EXISTS run_id TEXT NOT NULL DEFAULT 'legacy';

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'event_log' AND column_name = 'schema_version'
          AND data_type = 'text'
    ) THEN
        ALTER TABLE event_log ALTER COLUMN schema_version DROP DEFAULT;
        ALTER TABLE event_log ALTER COLUMN schema_version TYPE INTEGER USING 1;
        ALTER TABLE event_log ALTER COLUMN schema_version SET DEFAULT 1;
    END IF;
END $$;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint c
        JOIN pg_class t ON c.conrelid = t.oid
        WHERE t.relname = 'agent_beliefs' AND c.contype = 'p'
          AND pg_get_constraintdef(c.oid) NOT LIKE '%run_id%'
    ) THEN
        ALTER TABLE agent_beliefs DROP CONSTRAINT agent_beliefs_pkey;
        ALTER TABLE agent_beliefs ADD PRIMARY KEY (run_id, agent_id);
    END IF;
END $$;

-- Index dépendants de run_id : créés après les migrations ci-dessus
CREATE INDEX IF NOT EXISTS idx_memory_run ON agent_memory(run_id);
CREATE INDEX IF NOT EXISTS idx_memory_agent ON agent_memory(run_id, agent_id);
CREATE INDEX IF NOT EXISTS idx_event_run ON event_log(run_id);
CREATE INDEX IF NOT EXISTS idx_event_agent ON event_log(run_id, agent_id);
CREATE INDEX IF NOT EXISTS idx_indicators_run ON indicator_snapshots(run_id);
CREATE INDEX IF NOT EXISTS idx_indicators_run_sim_time ON indicator_snapshots(run_id, sim_time);
"""


class PgStore:
    """Accès PostgreSQL + pgvector."""

    def __init__(self, dsn: str):
        if psycopg2 is None:
            raise RuntimeError(
                "psycopg2 est requis pour PgStore ; installez psycopg2-binary."
            )
        self.dsn = dsn
        self.conn = psycopg2.connect(dsn)
        self.conn.autocommit = True
        with self.conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)

    def close(self):
        self.conn.close()

    # --- Mémoire épisodique ---

    def save_memory(
        self,
        run_id: str,
        agent_id: str,
        sim_time: str,
        contenu: str,
        embedding: list[float] | None,
        importance: float = 0.5,
        source: str | None = None,
        zone: str | None = None,
        acteur: str | None = None,
    ) -> str:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_memory
                    (run_id, agent_id, sim_time, contenu, embedding, importance, source, zone, acteur)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (run_id, agent_id, sim_time, contenu,
                 embedding if embedding else None,
                 importance, source, zone, acteur),
            )
            row = cur.fetchone()
            return str(row[0])

    def retrieve_memory(
        self,
        run_id: str,
        agent_id: str,
        query_embedding: list[float],
        k: int = 5,
        min_importance: float = 0.0,
    ) -> list[dict]:
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, run_id, agent_id, sim_time, contenu, embedding, importance,
                       source, zone, acteur,
                       1 - (embedding <=> %s::vector) AS similarity
                FROM agent_memory
                WHERE run_id = %s AND agent_id = %s AND importance >= %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (query_embedding, run_id, agent_id, min_importance, query_embedding, k),
            )
            return [dict(r) for r in cur.fetchall()]

    # --- KB vectorielle (RAG) ---

    def save_kb_chunk(
        self,
        source: str,
        contenu: str,
        embedding: list[float],
        titre: str | None = None,
        metadata: dict | None = None,
        created_at_sim: str | None = None,
    ) -> str:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO kb_chunks (source, titre, contenu, embedding, metadata, created_at_sim)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (source, titre, contenu, embedding,
                 json.dumps(metadata or {}), created_at_sim),
            )
            row = cur.fetchone()
            return str(row[0])

    def retrieve_kb(
        self,
        query_embedding: list[float],
        k: int = 5,
        source_filter: str | None = None,
    ) -> list[dict]:
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if source_filter:
                cur.execute(
                    """
                    SELECT id, source, titre, contenu, metadata, created_at_sim,
                           1 - (embedding <=> %s::vector) AS similarity
                    FROM kb_chunks
                    WHERE source = %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (query_embedding, source_filter, query_embedding, k),
                )
            else:
                cur.execute(
                    """
                    SELECT id, source, titre, contenu, metadata, created_at_sim,
                           1 - (embedding <=> %s::vector) AS similarity
                    FROM kb_chunks
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """,
                    (query_embedding, query_embedding, k),
                )
            return [dict(r) for r in cur.fetchall()]

    # --- Croyances (mémoire collective) ---

    def upsert_beliefs(
        self,
        run_id: str,
        agent_id: str,
        croyance_contacts: float,
        croyance_puits: float,
        croyance_invente: float,
        confiance_dispensaire: float,
        updated_at_sim: str,
    ):
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO agent_beliefs
                    (run_id, agent_id, croyance_contacts, croyance_puits, croyance_invente,
                     confiance_dispensaire, updated_at_sim)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (run_id, agent_id) DO UPDATE SET
                    croyance_contacts = EXCLUDED.croyance_contacts,
                    croyance_puits = EXCLUDED.croyance_puits,
                    croyance_invente = EXCLUDED.croyance_invente,
                    confiance_dispensaire = EXCLUDED.confiance_dispensaire,
                    updated_at_sim = EXCLUDED.updated_at_sim
                """,
                (run_id, agent_id, croyance_contacts, croyance_puits, croyance_invente,
                 confiance_dispensaire, updated_at_sim),
            )

    def get_collective_beliefs(self, run_id: str) -> dict[str, float]:
        """Retourne la moyenne des croyances par ville pour un run donné."""
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT
                    AVG(croyance_contacts) AS b_contacts,
                    AVG(croyance_puits) AS b_puits,
                    AVG(croyance_invente) AS b_invente,
                    AVG(confiance_dispensaire) AS confiance_moyenne_dispensaire,
                    COUNT(*) AS nb_agents
                FROM agent_beliefs
                WHERE run_id = %s
                """,
                (run_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else {}

    # --- Event log ---

    def save_event(
        self,
        run_id: str,
        event_type: str,
        agent_id: str | None,
        sim_time: str,
        payload: dict,
        sequence: int = 0,
        schema_version: int = 1,
    ) -> str:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO event_log
                    (run_id, event_type, agent_id, sim_time, payload, schema_version, sequence)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (run_id, event_type, agent_id, sim_time, json.dumps(payload),
                 schema_version, sequence),
            )
            row = cur.fetchone()
            return str(row[0])

    def get_events_by_agent(
        self,
        agent_id: str,
        limit: int = 100,
        run_id: str | None = None,
    ) -> list[dict]:
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            if run_id is None:
                cur.execute(
                    """
                    SELECT id, run_id, event_type, agent_id, sim_time, processed_time,
                           payload, schema_version, sequence
                    FROM event_log
                    WHERE agent_id = %s
                    ORDER BY sequence, sim_time
                    LIMIT %s
                    """,
                    (agent_id, limit),
                )
            else:
                cur.execute(
                    """
                    SELECT id, run_id, event_type, agent_id, sim_time, processed_time,
                           payload, schema_version, sequence
                    FROM event_log
                    WHERE agent_id = %s AND run_id = %s
                    ORDER BY sequence, sim_time
                    LIMIT %s
                    """,
                    (agent_id, run_id, limit),
                )
            return [dict(r) for r in cur.fetchall()]

    def get_run_events(self, run_id: str) -> list[dict]:
        """Retourne tous les événements d'un run, ordonnés pour le rejeu."""
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, run_id, event_type, agent_id, sim_time, processed_time,
                       payload, schema_version, sequence
                FROM event_log
                WHERE run_id = %s
                ORDER BY sequence, sim_time
                """,
                (run_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    # --- Indicateurs ---

    def save_indicator_snapshot(
        self,
        run_id: str,
        sim_time: str,
        a_contacts: float,
        a_puits: float,
        a_invente: float,
        h_entropie: float,
        e_emergence: float,
        confiance_moyenne: float,
    ) -> str:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO indicator_snapshots
                    (run_id, sim_time, a_contacts, a_puits, a_invente, h_entropie,
                     e_emergence, confiance_moyenne)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (run_id, sim_time, a_contacts, a_puits, a_invente, h_entropie,
                 e_emergence, confiance_moyenne),
            )
            row = cur.fetchone()
            return str(row[0])

    def get_run_indicators(self, run_id: str) -> list[dict]:
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT run_id, sim_time, a_contacts, a_puits, a_invente, h_entropie,
                       e_emergence, confiance_moyenne, created_at
                FROM indicator_snapshots
                WHERE run_id = %s
                ORDER BY sim_time
                """,
                (run_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    # --- Sobriété ---

    def save_run_metrics(self, run_id: str, rapport: dict) -> None:
        """Persiste le rapport de sobriété (CodeCarbon + compteurs LLM) du run."""
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO run_metrics
                    (run_id, nb_tours, nb_agents, mode, appels_s1, appels_s2, replis_s2,
                     tokens_entree_total, tokens_sortie_total, energie_kwh_total,
                     carbone_kgco2_total, duree_reelle_s, codecarbon_disponible, rapport)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (run_id) DO UPDATE SET
                    nb_tours = EXCLUDED.nb_tours,
                    nb_agents = EXCLUDED.nb_agents,
                    mode = EXCLUDED.mode,
                    appels_s1 = EXCLUDED.appels_s1,
                    appels_s2 = EXCLUDED.appels_s2,
                    replis_s2 = EXCLUDED.replis_s2,
                    tokens_entree_total = EXCLUDED.tokens_entree_total,
                    tokens_sortie_total = EXCLUDED.tokens_sortie_total,
                    energie_kwh_total = EXCLUDED.energie_kwh_total,
                    carbone_kgco2_total = EXCLUDED.carbone_kgco2_total,
                    duree_reelle_s = EXCLUDED.duree_reelle_s,
                    codecarbon_disponible = EXCLUDED.codecarbon_disponible,
                    rapport = EXCLUDED.rapport
                """,
                (
                    run_id,
                    rapport.get("nb_tours", 0),
                    rapport.get("nb_agents", 0),
                    rapport.get("mode"),
                    rapport.get("appels_s1", 0),
                    rapport.get("appels_s2", 0),
                    rapport.get("replis_s2", 0),
                    rapport.get("tokens_entree_total", 0),
                    rapport.get("tokens_sortie_total", 0),
                    rapport.get("energie_kwh_total", 0.0),
                    rapport.get("carbone_kgco2_total", 0.0),
                    rapport.get("duree_reelle_s", 0.0),
                    bool(rapport.get("codecarbon_disponible", False)),
                    json.dumps(rapport),
                ),
            )
