# Architecture et prises de décision — yubaba's-town

Ce document décrit l'architecture du projet (pipeline, composants, flux de données)
et la façon dont les décisions des habitants sont prises (stratégies, double
processus S1/S2, routeur Laya, secours, synchrone/asynchrone). Il complète
`docs/architecture.md` et s'appuie sur le code et `REPRISE_TRAVAIL.md`.

## 1. Objectif et séparation des responsabilités

Projet universitaire de simulation fictive d'une ville pendant la « fièvre grise ».
Le monde n'a pas vocation à prédire une épidémie ou un comportement humain réel.

```
UI[Godot 3D et tableau de bord] -->|HTTP local 8780| API[Serveur de commandes]
API --> M[Moteur Python indépendant]
M --> D[Décisions règles ou LLM]
D --> R[RAG lexical et mémoire individuelle]
D --> O[Ollama facultatif au lancement]
M --> P[Producteur central]
P --> DB[(SQLite : événements et projections)]
P --> K[Kafka : topic à une partition]
K --> B[Pont consommateur]
B -->|TCP JSON-lines 8765| UI
```

- **Godot** affiche la ville 3D et le tableau de bord. Il n'exécute **ni** les règles sanitaires ni les appels LLM.
- **Serveur de commandes** (`backend/serveur.py`, port 8780) : API locale, validation de configuration, contrôle des processus et fichiers de commande.
- **Moteur Python** : santé SIR, information, croyances, décisions.
- **Producteur central** : configuration, moteur temporel, publication Kafka, SQLite, JSONL, interventions.
- **Pont** (`backend/pont.py`, port 8765) : consommateur Kafka → TCP JSON-lines vers Godot.
- **Ollama** (`localhost:11434`) : modèle génératif facultatif.
- **Laya** (`localhost:8081/decider`) : modèle de décision 421M, ~1 Go VRAM, ~33 ms/appel, non autorégressif.

Les habitants n'importent pas Kafka. Les décisions produisent des déplacements ; seuls les contacts produits par le moteur sanitaire rendent une infection possible.

## 2. Carte du code et responsabilités

| Fichier | Rôle |
|---|---|
| `backend/monde.py` | Habitants, règles, contacts, SIR, mémoire courte, archives |
| `backend/monde_legacy.py` | Moteur historique (`Habitant`, `MondeAgents`, `PROFILS`) |
| `backend/monde_info.py` | Croyances, conversations à règles, oubli, confiance |
| `backend/monde_conseil.py` | Politique de fermeture et réouverture des lieux |
| `backend/monde_unifie.py` | Profils Corvale, décision règles/hybride, RAG, secours, Laya |
| `backend/temps.py` | `MondeTemporel`, synchrone/asynchrone, deadlines, workers |
| `backend/llm.py` | Client Ollama, schéma JSON, délais, catégories d'erreur |
| `backend/decision_llm.py` | Textes de rôles et situation présentée au décideur |
| `backend/affectations.py` | Affectations modèle par agent |
| `backend/contrat.py` | Validation/enveloppe versionnée des événements |
| `backend/producteur_monde.py` | Orchestre le moteur, publie Kafka, écrit SQLite, JSONL |
| `backend/pont.py` | Consommateur Kafka → TCP 8765 vers Godot |
| `backend/serveur.py` | API 8780, validation config, contrôle des processus |
| `backend/stockage.py`, `backend/rejeu.py` | Historique SQLite, vérification, republication sans LLM |
| `simulation/agents/router.py` | Routeur S1/S2 avec Laya |
| `simulation/agents/laya_client.py` | Client HTTP Laya + repli heuristique |
| `simulation/agents/system1.py` | Système 1 : réflexe (0,5B) |
| `simulation/agents/system2.py` | Système 2 : délibératif (7B+) |
| `node_3d.gd`, `tableau_bord.gd` | Ville et tableau de bord Godot |

Héritage : `MondeTemporel → MondeUnifie → MondeConseil → MondeInfo → MondeAgents`.

## 3. Données et supports

| Données | Support et rôle |
|---|---|
| Transport | Kafka `evenements-monde-v1` (une partition) |
| État actif | Objets du moteur Python |
| État durable projeté | SQLite `current_agents` |
| Historique des runs | SQLite `events` + export JSONL par run |
| Mémoire individuelle | Mémoire courte bornée, archives, table `memories` |
| Décisions et documents | SQLite `decisions`, `retrievals`, événements `appel_llm` |
| Corpus RAG | `data/corpus.jsonl`, distinct des événements |
| Sources des indicateurs | SQLite `metric_sources` |

SQLite est écrit avant Kafka : pas de transaction distribuée ni exactly-once global. Le rejeu refuse un run sans `run_fin`.

## 4. Contrat v1 (enveloppe des événements)

```json
{
  "event_id": "UUID unique",
  "event_type": "decision",
  "schema_version": 1,
  "run_id": "identifiant-du-run",
  "agent_id": "corvale-003",
  "sim_time": 3,
  "processed_at": "2026-11-16T14:00:00+00:00",
  "sequence": 42,
  "payload": { ... }
}
```

`agent_id` est indépendant du nom affiché. `sim_time` exprimé en **tours**. `processed_at` = heure de mise en enveloppe producteur.

Types : `init`, `contact`, `contamination`, `guerison`, `deplacement`, `decision`,
`conversation`, `croyance`, `confiance`, `souvenir`, `rag`, `appel_llm`,
`erreur_technique`, `tour_fin`, `run_fin`.

Une partition unique par topic assure l'ordre global. La clé est le `run_id`, la séquence augmente depuis 0.

## 5. Modèle SIR

- Une paire de personnes dans le même lieu public produit un contact par tour.
- Maisons = foyers distincts, aucune contamination domestique.
- Probabilité d'infection : `1 - (1 - beta)^n` pour `n` infectés.
- Guérison avec probabilité `gamma` par tour (loi géométrique).
- Scénario : 7 habitants, dont Oren et Silan infectés. Population 7 à 200.

## 6. Comment les décisions sont prises

### 6.1 Deux stratégies

| Stratégie | Comportement |
|---|---|
| `regles` | Tous les agents décident par règles. Aucun appel LLM. |
| `hybride` | Les agents listés (ou par affectation) utilisent le modèle ; les autres restent en règles. |

En `regles`, `archi` et `laya_url` sont transmis mais sans effet.

### 6.2 Deux architectures (`archi`)

| Architecture | Comportement |
|---|---|
| `unique` | Les agents dotés d'un modèle appellent directement le modèle génératif. Laya jamais consulté. |
| `routeur` | Laya arbitre par situation. `S1` → règles (aucun appel génératif), `S2` → modèle de l'agent. Repli heuristique si Laya indisponible. Les agents `regles` ne consultent jamais Laya. |

### 6.3 Double processus S1 / S2

Le routeur évalue, par situation, si l'agent reste en réflexe S1 ou monte en délibération S2, avec un budget d'appels S2 (`budget_s2`, 5 par tour, réinitialisé à chaque tour).

- **S1 (réflexe)** : rapide, bon marché, modèle 0,5B ou règles par défaut.
- **S2 (délibératif)** : coûteux, modèle 7B+. Consomme 1 unité du budget S2.

Laya retourne des probabilités calibrées : escalade (oui/non, seuil 0,5), raison dominante, confiance source.
Règle : escalade si `p(oui) > 0,5` **et** `budget_s2_restant > 0`.
Sinon S1.

Repli heuristique automatique si Laya indisponible.
Chaque décision porte `archi`, `routeur_source` (`laya`/`heuristique`), `niveau_ia` (`S1`/`S2`) et `p_escalade`.

### 6.4 Déclencheurs

Par défaut, chaque habitant éligible décide à chaque tour.
Avec `decisions_sur_evenement=true` : `demarrage` (tour 1), `symptomes`, `bulletin`, `intervention`, `action:lieu`.

### 6.5 Chemin de décision

1. Si `affectation == "regles"` → décision par règles, aucun LLM.
2. Si `decisions_sur_evenement` et aucun motif en attente → règles.
3. Secours de règles calculé.
4. Si `archi == "routeur"` : Laya évalue via `_evaluer_laya()`.
   - `S1` → secours de règles (aucun appel génératif).
   - `S2` → consomme 1 budget S2, puis appelle le modèle de l'agent.
5. Si `archi == "unique"` : appelle directement `llm.decider`.
6. Le LLM reçoit rôle, situation, documents RAG, lieux ouverts, format JSON `{choix, raison}`.
7. Si réponse invalide/timeout → repli sur les règles, circuit LLM ouvert, statistiques mises à jour.
8. La décision est appliquée ; si le lieu est fermé → repli Maison.

### 6.6 Synchrone vs asynchrone

- **Synchrone** : tous les agents décident au même tour.
- **Asynchrone** (`MondeTemporel`) : rythmes individuels, instantanés profonds, max 2 tâches LLM. Les résultats s'appliquent à partir d'un tick suivant.

Deadline dépassée → secours, résultat tardif ignoré. Pas de garantie temps réel dur.

### 6.7 Métadonnées et traçabilité

Chaque décision : `strategie_agent`, `modele_prevu`, `archi`, `routeur_source`, `niveau_ia`, `p_escalade`, et si `decisions_sur_evenement`, `motifs_llm`.

Statistiques : `appels`, `ok`, `replis`, `tokens_*`, `ms`, `appels_laya`, `replis_laya`.

## 7. RAG lexical

BM25 en Python pur sur `data/corpus.jsonl` (24 documents). Pas d'embeddings.
Documents visibles : `jour <= tour_de_decision`. Max 4 souvenirs dans les prompts.
Fonctionne aussi avec les agents à règles (indépendant du LLM).

## 8. Schéma Kafka

```mermaid
flowchart LR
    P[Producteur central<br/>backend/producteur_monde.py]
    S[(SQLite<br/>events + current_agents)]
    K1[Kafka broker<br/>kafka:29092 /<br/>localhost:9092]
    T1[Topic: evenements-monde-v1<br/>1 partition, clé run_id]
    B[Pont consommateur<br/>TCP 8765 vers Godot]
    G[Godot 3D + tableau de bord]
    I[Indicateurs batch<br/>PostgreSQL pgvector]

    P -->|écrit avant| S
    P -->|publie| K1
    K1 -->|topic| T1
    T1 -->|consomme| B
    B -->|TCP 8765| G
    K1 -.->|batch| I
    G -->|HTTP 8780 commandes| P
```

**Lien Draw.io** (éditable) :
https://app.diagrams.net/?grid=0&pv=0&border=10&edit=_blank#R7VpZk%2BI2EP4teXDt7AOUDzDwCGT2SCabTWaq8kgJWzbKGMsry8yQX5%2FW4dscu%2BuByTE1VdjtVlvS96kvMJzl9vk9Q8nmF%2BrjyLBN%2F9lwfjRs2xrZtiH%2BTX%2BvJJPZRAlCRnytVAruyV9YC00tzYiP05oipzTiJKkLPRrH2OM1GWKMPtXVAhrV35qgELcE9x6K2tI%2FiM83Wmq5s%2FLBB0zCjX711NbrWyPvMWQ0i%2FX7DNsJ5J96vEW5Lb3QdIN8%2BlQRObeGOTecJaOUFzfb5yWOxA7nm6dHG%2Fa7wzrFGhiO%2BYFhcuQPgwEIHwhnGD7h5qBJrnSEjR2KMr1ZP6PgEQmzt7YxNY3ZSILgbQgHaDJpdJ%2Bt0Rq9SQecPsV65Xyf7zbHzzDBxYZvIxBYcJlyRh%2FxkkaUgSSmMWguAhJFDRGKSBjDrQdLxCBf7DDjBHCc6wdb4vviNYsnMZ37BHninU%2FAWpBJnLBYmynM05hrJtrFvZ6kthHT8f3F6rCiCcDUy3mLM9aOkxIw2APhU5Hk8lxRxTyzYVduXDkGZ1WBhukgCuNWgtfD8z6mcexxkT5wbmzFB0Au6kMqSBebc1NxI4rkHmhvIKTgOGo2C%2FK02tthQ2fZjs2%2BofHh4%2Bg7npBFik1iVPeEDCFmVK6KwD4FbYVCUOHEhsBeMAt1gGT0xrPJmtiyf50bdfBH3LbMNfUKIKv9sH%2FPe%2F3cEenQA8%2FRJJpQbY%2BdgmXngHi0%2FlHBYCqoyJ3ViBb5TiprqxdIz5zGOEi8XsUCw%2BtfPoEV5wtg42u%2BDF7lhs%2BoXgnV4S3twHr8XC2AmYH8s973DjuYkmfOIkgnLMSezBTLxkoOw488lwPDTbA%2FLH9syc5UuxzYiCe97QFDTm6kEDewiJibj09hEBEjDnONoOHgfjLrRHyBpNvRbaTj9oO%2BecZrcD7mkfcD%2FQhHhiygzAIMlJT86VfgNxZcWZg1QcZbwV53Yg%2FfNgZ7UBtdQmQRZAaNwI%2BF6kjjdcsixewYtbw1Ol8QU45AlPZA6HnwwblmlS5ss0IYzoWqylT2c%2FDcZ41sUPaz3G9ot5gyY%2F7HP50Ys7kMgKz%2ByrPWdkpy7Sc4iSruDYkR0k4J2MOWC3CTcMIz4SVBn4eEsHuUaWSXKokCDgbzmaDWIhPqBv3nCc8vRt3yFj5o26SBKMJ4E16SCJs%2FBRutHvexnGdAWQLsaMe0kPqQzHR9NBqdJMBKXwSOIHzzuTPQgnKd1CQaRyyFoR4RoyYDwsVTrojtvDAUFVr%2BTeRichmph%2BlkRQByhH9S%2FIHV33G8PNpA9yvKc%2BPcWOUOk06JGPFDcaIY7WEUaZwErgtwbn34Y3YdqvwBZJFFcpfOJh6BeJREx9vHJ8KWoOR0FAwI2EWFUQsPuptJKqeHP%2F8Xd14dGMrXM%2F15cz8fAIe10UmU5NPAouRpHZJSnyMfbFeaMsLQBaI%2B5tTrCGqGHgA9rB5mP1Wd1miy4R6AWUbYekmMdQeJhs25XK3kA5CqhV5pjFBPISkQD1HFm%2BNj19ITJcOpikPGQY6kYRsGkijl4sWoTLfMvfnow10kKbFHXTSbjDHoD9to2xTGNXOyLrTGc%2BHjl2W6mEXSbTghRpyYrrFqX9Zxizc0jRVaL2Qoo75dFDyAtO9SEirLUa4DdMyNKl1WWABGLmGgsXFKBefRZx5o0ap3NVXeiUSUfTxEDOVw%2BusFf7oI1ycglJMFSo2KiVYQ3OfH9rM8IB72hsQqL%2BtV1Ny9L3Ffa58q8fejXyV8c9k129VDzvFFq1vmQ1l8zzy2O0w1YLP%2ByHOG8CU8Y3NKQxim5LaWO7S507KhCSkP%2BJOd9rEFDGqSAEw0GJ9fm1qbOI0BpHi%2BJrhnyQjwOUSR7rq7tuPfXNx0ItVKzuON6wGZAieVqr2RDmolDT6kVTqZMiDEOEhpKyZroPwLvqhqLXeRMV30AkVFIi5dR7hC04FX9wuy%2F1UlT4xohwXSZUWohVEpQN5Ouz4IyKFjvXQ%2Flgvfgqgc1r%2F8vCqiGsopoXlDdlc%2BDkWR5dD%2BWDJd%2BVHXnRyqmCXJTw34dyOXrOGNpXtOSS07qOBqvaZJTI%2FnT%2F66eByK86WosJ4GHknaHeM66ev0y28vs2LXpJu8zhuJZ3Ffc9HUstUVjWRMVcvs9R1%2Bv8oye5DffFTvLBev31R%2BVGk%2BWyPrzRxakF6EopfxR29%2F9k7BjsrSZaPXKXnZTLIp%2BH6hrm1frsxhNfAMTil162Wfnxx8mAPnmVadur4UOlFV9jQq16u26M12hXCHAwxudNqn9ajNdM%2BU%2FEeBDWfrCohpa%2FDXVu%2FwY%3D

## 9. Environnement et commandes (depuis la racine)

- Python : `python3` (venv : `source .venv/bin/activate` si présent).
- API : `http://127.0.0.1:8780` ; pont TCP : port 8765 ; Ollama : `http://127.0.0.1:11434`.
- Vérification : `python3 -B -m unittest discover -s backend -p "test_*.py"`
- Lancement démo :
  ```bash
  docker start kafka
  python3 -B backend/preparer_kafka.py
  python3 -B backend/serveur.py
  # puis dans un autre terminal :
  godot --path .
  ```
- Rejeu historique :
  ```bash
  python3 -B backend/rejeu.py --run-id reprise-regles-final-20261116 --verifier
  ```

## 10. Limites à préserver

- Quatre lieux requis : marché, école, atelier, dispensaire ; le code utilise aussi Puits et Maison.
- Pas de contagion domestique.
- RAG lexical BM25, pas d'embeddings.
- Contexte commun = accord × exactitude ; vérité fictive = contacts.
- En asynchrone, les réponses abandonnées ne sont pas toutes intégrées aux compteurs de tokens/latence.
- SQLite écrit avant Kafka : journal incomplet possible après crash ; pas de reprise automatique.
- `processed_at` date l'enveloppe producteur, pas l'affichage.
- Détection de sorties de rôle = heuristique de phrases, pas évaluation sémantique complète.
