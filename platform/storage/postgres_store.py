"""Stockage PostgreSQL + pgvector : mémoire épisodique, KB vectorielle, croyances, event_log.

Remplace SQLite. Toutes les tables sont créées à l'initialisation.
"""

from __future__ import annotations

import json
from typing import Any

import psycopg2
import psycopg2.extras

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

-- Mémoire épisodique individuelle (par agent, croissante)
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
    zone TEXT,
    CONSTRAINT chk_importance CHECK (importance >= 0 AND importance <= 1)
);
CREATE INDEX IF NOT EXISTS idx_memory_agent ON agent_memory(agent_id);
CREATE INDEX IF NOT EXISTS idx_memory_sim_time ON agent_memory(sim_time);
CREATE INDEX IF NOT EXISTS idx_memory_embedding ON agent_memory USING hnsw (embedding vector_cosine_ops);

-- Base de connaissances partagée (RAG vectoriel, figée)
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

-- Croyances courantes par agent (mémoire collective calculée à la volée)
CREATE TABLE IF NOT EXISTS agent_beliefs (
    agent_id TEXT PRIMARY KEY,
    croyance_contacts REAL DEFAULT 0.33,
    croyance_puits REAL DEFAULT 0.33,
    croyance_invente REAL DEFAULT 0.33,
    confiance_dispensaire REAL DEFAULT 0.5,
    updated_at_sim TEXT,
    CONSTRAINT chk_confiance CHECK (confiance_dispensaire >= 0 AND confiance_dispensaire <= 1)
);

-- Journal des événements bruts (rejeu, traçabilité)
CREATE TABLE IF NOT EXISTS event_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type TEXT NOT NULL,
    agent_id TEXT,
    sim_time TEXT NOT NULL,
    processed_time TIMESTAMP DEFAULT now(),
    payload JSONB NOT NULL,
    schema_version TEXT DEFAULT '1.0'
);
CREATE INDEX IF NOT EXISTS idx_event_sim_time ON event_log(sim_time);
CREATE INDEX IF NOT EXISTS idx_event_agent ON event_log(agent_id);
CREATE INDEX IF NOT EXISTS idx_event_type ON event_log(event_type);

-- Indicateurs calculés (A(t), H(t), E(t), confiance)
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
CREATE INDEX IF NOT EXISTS idx_indicators_sim_time ON indicator_snapshots(sim_time);
"""


class PgStore:
    """Accès PostgreSQL + pgvector."""

    def __init__(self, dsn: str):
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
                    (agent_id, sim_time, contenu, embedding, importance, source, zone, acteur)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (agent_id, sim_time, contenu,
                 embedding if embedding else None,
                 importance, source, zone, acteur),
            )
            row = cur.fetchone()
            return str(row[0])

    def retrieve_memory(
        self,
        agent_id: str,
        query_embedding: list[float],
        k: int = 5,
        min_importance: float = 0.0,
    ) -> list[dict]:
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, agent_id, sim_time, contenu, embedding, importance, source, zone, acteur,
                       1 - (embedding <=> %s::vector) AS similarity
                FROM agent_memory
                WHERE agent_id = %s AND importance >= %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (query_embedding, agent_id, min_importance, query_embedding, k),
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
                    (agent_id, croyance_contacts, croyance_puits, croyance_invente,
                     confiance_dispensaire, updated_at_sim)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (agent_id) DO UPDATE SET
                    croyance_contacts = EXCLUDED.croyance_contacts,
                    croyance_puits = EXCLUDED.croyance_puits,
                    croyance_invente = EXCLUDED.croyance_invente,
                    confiance_dispensaire = EXCLUDED.confiance_dispensaire,
                    updated_at_sim = EXCLUDED.updated_at_sim
                """,
                (agent_id, croyance_contacts, croyance_puits, croyance_invente,
                 confiance_dispensaire, updated_at_sim),
            )

    def get_collective_beliefs(self) -> dict[str, float]:
        """Retourne la moyenne des croyances par ville (mémoire collective à la volée)."""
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
                """
            )
            row = cur.fetchone()
            return dict(row) if row else {}

    # --- Event log ---

    def save_event(
        self,
        event_type: str,
        agent_id: str | None,
        sim_time: str,
        payload: dict,
        schema_version: str = "1.0",
    ) -> str:
        with self.conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO event_log (event_type, agent_id, sim_time, payload, schema_version)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (event_type, agent_id, sim_time, json.dumps(payload), schema_version),
            )
            row = cur.fetchone()
            return str(row[0])

    def get_events_by_agent(
        self,
        agent_id: str,
        limit: int = 100,
    ) -> list[dict]:
        with self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, event_type, agent_id, sim_time, processed_time, payload, schema_version
                FROM event_log
                WHERE agent_id = %s
                ORDER BY sim_time
                LIMIT %s
                """,
                (agent_id, limit),
            )
            return [dict(r) for r in cur.fetchall()]

    # --- Indicateurs ---

    def save_indicator_snapshot(
        self,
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
                    (sim_time, a_contacts, a_puits, a_invente, h_entropie, e_emergence, confiance_moyenne)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (sim_time, a_contacts, a_puits, a_invente, h_entropie, e_emergence, confiance_moyenne),
            )
            row = cur.fetchone()
            return str(row[0])
