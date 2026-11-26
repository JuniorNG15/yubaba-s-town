"""Journal SQLite durable et projections atomiques des enveloppes du contrat v1."""
import json
import sqlite3
from pathlib import Path

if __package__:
    from .contrat import valider
else:
    from contrat import valider


def encoder(objet):
    return json.dumps(objet, ensure_ascii=False, sort_keys=True, allow_nan=False)


class Store:
    """Chaque appel validé est immédiatement commité ; un doublon exact vaut False.

    Les événements nouveaux arrivent dans l'ordre des séquences. Les trous sont
    tolérés à l'ingestion mais interdits par le vérificateur de rejeu.
    """

    def __init__(self, path):
        if str(path) != ':memory:':
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute('PRAGMA foreign_keys=ON')
        self.conn.execute('PRAGMA journal_mode=WAL')
        self.conn.execute('PRAGMA busy_timeout=5000')
        self.conn.execute('PRAGMA synchronous=FULL')
        self.conn.executescript('''
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY, config TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs,
                sequence INTEGER NOT NULL, event_type TEXT NOT NULL,
                agent_id TEXT NOT NULL, sim_time REAL NOT NULL, envelope TEXT NOT NULL,
                UNIQUE(run_id, sequence));
            CREATE INDEX IF NOT EXISTS events_turn ON events(run_id, sim_time, sequence);
            CREATE TABLE IF NOT EXISTS current_agents (
                run_id TEXT NOT NULL REFERENCES runs, agent_id TEXT NOT NULL,
                state TEXT NOT NULL, event_id TEXT NOT NULL REFERENCES events,
                PRIMARY KEY(run_id, agent_id));
            CREATE TABLE IF NOT EXISTS memories (
                event_id TEXT PRIMARY KEY REFERENCES events, run_id TEXT NOT NULL,
                agent_id TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS decisions (
                event_id TEXT PRIMARY KEY REFERENCES events, run_id TEXT NOT NULL,
                agent_id TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS retrievals (
                event_id TEXT PRIMARY KEY REFERENCES events, run_id TEXT NOT NULL,
                agent_id TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS metrics (
                event_id TEXT NOT NULL REFERENCES events, run_id TEXT NOT NULL,
                sim_time REAL NOT NULL, name TEXT NOT NULL, value TEXT NOT NULL,
                PRIMARY KEY(event_id, name));
            CREATE TABLE IF NOT EXISTS metric_sources (
                metric_event_id TEXT NOT NULL, metric_name TEXT NOT NULL,
                source_event_id TEXT NOT NULL REFERENCES events,
                PRIMARY KEY(metric_event_id, metric_name, source_event_id),
                FOREIGN KEY(metric_event_id, metric_name) REFERENCES metrics(event_id, name));
        ''')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.conn.close()

    def commencer_run(self, run_id, config):
        if not isinstance(run_id, str) or not run_id.strip() or not isinstance(config, dict):
            raise ValueError('run_id non vide et config objet requis')
        texte = encoder(config)
        with self.conn:
            self.conn.execute('BEGIN IMMEDIATE')
            ancien = self.conn.execute('SELECT config FROM runs WHERE run_id=?', (run_id,)).fetchone()
            if ancien and ancien['config'] != texte:
                raise ValueError('Configuration du run en conflit')
            self.conn.execute('INSERT OR IGNORE INTO runs VALUES (?, ?)', (run_id, texte))

    def evenements(self, run_id):
        return [json.loads(r[0]) for r in self.conn.execute(
            'SELECT envelope FROM events WHERE run_id=? ORDER BY sequence', (run_id,))]

    def sources_indicateur(self, event_id, nom):
        """Dépendances conservatrices, incluant l'état hérité des tours précédents."""
        rows = self.conn.execute('''WITH RECURSIVE liens(id) AS (
            SELECT source_event_id FROM metric_sources WHERE metric_event_id=? AND metric_name=?
            UNION
            SELECT s.source_event_id FROM metric_sources s JOIN liens l ON s.metric_event_id=l.id
            WHERE s.metric_name=?
        ) SELECT e.envelope FROM events e JOIN liens l ON e.event_id=l.id
          ORDER BY e.sequence''', (event_id, nom, nom)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def enregistrer(self, event):
        valider(event)
        texte = encoder(event)
        e = json.loads(texte)
        rid, aid, eid = e['run_id'], e['agent_id'], e['event_id']
        typ, p = e['event_type'], e['payload']
        with self.conn:
            self.conn.execute('BEGIN IMMEDIATE')
            ancien = self.conn.execute('SELECT envelope FROM events WHERE event_id=?', (eid,)).fetchone()
            if ancien:
                if ancien[0] != texte:
                    raise ValueError('event_id en conflit')
                return False
            if not self.conn.execute('SELECT 1 FROM runs WHERE run_id=?', (rid,)).fetchone():
                raise ValueError('Run non commencé')
            dernier = self.conn.execute('SELECT sequence, event_type, sim_time FROM events WHERE run_id=? ORDER BY sequence DESC LIMIT 1', (rid,)).fetchone()
            if dernier and (e['sequence'] <= dernier['sequence'] or
                            e['sim_time'] < dernier['sim_time'] or dernier['event_type'] == 'run_fin'):
                raise ValueError('Séquence en conflit, tour décroissant ou run terminé')
            self.conn.execute('INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?)',
                              (eid, rid, e['sequence'], typ, aid, e['sim_time'], texte))
            row = self.conn.execute('SELECT state FROM current_agents WHERE run_id=? AND agent_id=?', (rid, aid)).fetchone()
            state = json.loads(row[0]) if row else None
            if typ == 'init':
                if state is not None or p.get('etat') not in ('S', 'I', 'R'):
                    raise ValueError('Initialisation agent invalide')
                state = dict(p)
            elif typ in ('deplacement', 'contamination', 'guerison', 'croyance', 'confiance', 'souvenir', 'decision', 'rag'):
                if state is None:
                    raise ValueError('Agent non initialisé')
                if typ == 'deplacement':
                    state['lieu'] = p['vers']
                elif typ in ('contamination', 'guerison'):
                    avant, apres = ('S', 'I') if typ == 'contamination' else ('I', 'R')
                    if state['etat'] != avant:
                        raise ValueError('Transition SIR invalide')
                    state['etat'] = apres
                elif typ == 'croyance':
                    state['croyance_' + p['cible']] = p['valeur']
                elif typ == 'confiance':
                    state['confiance'] = p['valeur']
                else:
                    state[typ] = p
                    table = {'souvenir': 'memories', 'decision': 'decisions', 'rag': 'retrievals'}[typ]
                    self.conn.execute(f'INSERT INTO {table} VALUES (?, ?, ?, ?)', (eid, rid, aid, encoder(p)))
            if state is not None and typ in ('init', 'deplacement', 'contamination', 'guerison', 'croyance', 'confiance', 'souvenir', 'decision', 'rag'):
                self.conn.execute('INSERT OR REPLACE INTO current_agents VALUES (?, ?, ?, ?)', (rid, aid, encoder(state), eid))
            if typ == 'indicateurs':
                for nom, valeur in sorted(p.items()):
                    if nom in ('type', 'tour', 'habitant'):
                        continue
                    self.conn.execute('INSERT INTO metrics VALUES (?, ?, ?, ?, ?)', (eid, rid, e['sim_time'], nom, encoder(valeur)))
                    self.conn.execute('''INSERT INTO metric_sources
                        SELECT ?, ?, event_id FROM events
                        WHERE run_id=? AND sim_time=? AND sequence<?
                        AND event_type NOT IN ('indicateurs', 'tour_fin', 'run_fin')
                        ORDER BY sequence''', (eid, nom, rid, e['sim_time'], e['sequence']))
                    self.conn.execute('''INSERT OR IGNORE INTO metric_sources
                        SELECT ?, ?, m.event_id FROM metrics m JOIN events e ON e.event_id=m.event_id
                        WHERE m.run_id=? AND m.name=? AND e.sequence<?
                        ORDER BY e.sequence DESC LIMIT 1''', (eid, nom, rid, nom, e['sequence']))
        return True
