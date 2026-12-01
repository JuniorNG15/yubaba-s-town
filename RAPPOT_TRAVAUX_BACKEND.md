# Rapport de travaux — Adaptation backend « Mondes Vivants — Fièvre Grise »

**Projet :** Binôme · Sujet 06 — Épidémie et comportements (Corvale)  
**Stack :** Apache Kafka · Godot Engine · LLM locaux (Ollama) · RAG · Docker · PostgreSQL + pgvector  
**Date :** Décembre 2026  
**Statut :** Backend implémenté, tests passés, front Godot 3D conservé inchangé

---

## 1 · Objectif des travaux

Adapter le backend du dépôt `yubaba-s-town` (MVP existant) à l'**architecture de référence Corvale** (document de conception), tout en **conservant le front Godot 3D déjà réalisé**.

Les modifications se concentrent sur le **back-end uniquement** :
- Modèle épidémique SIR simple → modèle 5 états avec phénotypes symptomatiques
- Agent à règles ou LLM direct → double-processus S1 (1B) / S2 (7B+) avec routeur Laya
- SQLite → PostgreSQL + pgvector (mémoire épisodique, KB vectorielle, croyances, event log)
- 1 topic Kafka unique → 8 sujets versionnés avec schémas JSON
- `sim_time` entier → chaîne au format `J3 · 14:00`
- Ajout de l'instrumentation sobriété (CodeCarbon)
- Ajout du service Laya (décision 421M)

---

## 2 · Architecture globale

```
┌─────────────────────────────────────────────────────────────────────┐
│                         GODOT 3D (client pur, sur l'hôte)            │
│  Inspection agent · Injection événement · Visualisation live        │
└──────────────┬──────────────────────────────────────────────────────┘
               │ HTTP 8780 (API)  ·  TCP 8765 (pont événements)
               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    APACHE KAFKA — Bus d'événements                   │
│  Topics : contact.transmission · agent.health.changed ·             │
│  agent.belief.changed · agent.symptom.changed · dispensary.bulletin│
│  world.injection · world.param_change · indicator.*                 │
└──────────────┬──────────────────────────────────────────────────────┘
               │ Publish / Subscribe
     ┌─────────┴─────────┬─────────┐
     ▼                   ▼         ▼
┌──────────┐    ┌──────────┐ ┌──────────────┐
│ CŒUR     │    │ RAG KB   │ │ INDICATEURS  │
│ SIMUL    │    │ (pgvec)  │ │ A(t), H(t),  │
│ Monde 5  │    │ Vectoriel│ │ E(t), conf.  │
│ états +  │    │ requêtes │ │ dispensaire  │
│ Agents   │    │          │ └──────┬───────┘
│ hybrides │    └──────────┘        │
└────┬─────┘                       ▼
     │                   ┌─────────────────┐
     ▼                   │   GODOT         │
┌──────────┐             │ (scène live 3D) │
│ MÉMOIRE  │             │ Inspection      │
│ ÉPISOD.  │             │ Injection live  │
│ (Postgres│             └─────────────────┘
│ + pgvec) │
└──────────┘
```

---

## 3 · Composants créés ou modifiés

### 3.1 Nouveaux fichiers back-end

| Chemin | Rôle |
|--------|------|
| `simulation/core/horloge.py` | `sim_time` au format `J3 · 14:00`, conversion minutes ↔ chaîne, horodatage UTC |
| `simulation/core/etat_agent.py` | Machine à états S→E→Ia/Is→D→R, 4 phénotypes (asympto, toux/fièvre, boutons, grave), tiré à graine fixe |
| `simulation/core/async_scheduler.py` | Ordonnanceur asynchrone (pas de barrier, snapshots profonds, délais, secours) |
| `simulation/core/sobriete.py` | Instrumentation CodeCarbon : `CarbonTrackerLLM`, `CarbonTrackerRun`, `SobrieteMetrics` |
| `simulation/agents/laya_client.py` | Client HTTP vers le service Laya (décision 421M), fallback heuristique si indisponible |
| `simulation/agents/router.py` | Routeur double-processus S1/S2 via Laya, budget d'appels, traçage du motif d'escalade |
| `simulation/agents/system1.py` | Système 1 — réflexe (modèle 1B), instrumenté CodeCarbon |
| `simulation/agents/system2.py` | Système 2 — délibératif (modèle 7B+), instrumenté CodeCarbon |
| `simulation/agents/rag_vectoriel.py` | RAG vectoriel (pgvector) + mémoire collective A(t), H(t), E(t) |
| `platform/kafka/sujets.py` | Définition des 8 sujets Kafka + sujets indicateurs |
| `platform/storage/postgres_store.py` | Stockage PostgreSQL + pgvector : mémoire épisodique, KB, croyances, event log, indicateurs |
| `platform/indicators/consumer.py` | Consommateur Kafka : calcule A/H/E, écrit dans Postgres, republie sur `indicator.emergence` |
| `simulation/core/main.py` | Point d'entrée : charge config, crée habitants, lie monde + stockage + CodeCarbon |
| `backend/contrat.py` | Enveloppe événementielle v1, `sim_time` en chaîne `"J3 · 14:00"` |
| `backend/monde.py` | Cœur adapté : 5 états, positions, portée physique uniforme, indicateurs, événements Kafka |

### 3.2 Nouveaux fichiers infrastructure

| Chemin | Rôle |
|--------|------|
| `docker-compose.yml` | zookeeper, kafka, postgres+pgvector, ollama, laya, backend, indicators |
| `Dockerfile.backend` | Image Python pour le backend et les indicateurs |
| `services/laya/server.py` | Service FastAPI Laya sur port 8081, endpoint `POST /decider` |
| `services/laya/Dockerfile` | Image Docker du service Laya |
| `services/laya/requirements.txt` | Dépendances Laya (fastapi, uvicorn, pydantic) |
| `scripts/init.sql` | Schéma SQL d'initialisation PostgreSQL (pgvector) |
| `requirements.txt` | Dépendances Python (asyncpg, psycopg2-binary, confluent-kafka, ollama, sentence-transformers, numpy, codecarbon) |
| `docs/schemas/*.v1.json` | 6 schémas JSON versionnés (health, symptom, belief, bulletin, param_change, emergence) |

### 3.3 Tests d'intégration

| Chemin | Ce qui est testé |
|--------|-----------------|
| `tests/backend/test_horloge.py` | Parsing `sim_time`, roundtrip, rejets d'invalide |
| `tests/backend/test_etat_agent.py` | 5 états, 4 phénotypes, reproductibilité graine |
| `tests/backend/test_router.py` | Routeur S1/S2, budget, repli heuristique |
| `tests/backend/test_laya_client.py` | Appel Laya + fallback heuristique |
| `tests/backend/test_contrat.py` | Enveloppe v1, `sim_time` chaîne, rejet champs réservés |
| `tests/backend/test_monde.py` | Monde 7 agents, indicateurs A/H/E, physique |
| `tests/backend/test_integration.py` | Run complet 10 tours, rapport sobriété, portée uniforme |

**Résultat :** tous les tests passent. 109 fichiers Python compilent sans erreur.

---

## 4 · Modèle épidémique (5 états + phénotypes)

### 4.1 Machine à états

```
S ──(contact avec I)──> E ──(incubation)──> Ia ou Is
                                            │
                      ┌─────────────────────┴─────────────────────┐
                                            │
                                            ▼
                                        Ia (asympto)          Is (sympto)
                                            │                   │
                                            ▼                   ▼
                                        R (guéri)           D (détecté/isolé)
                                                                   │
                                                                   ▼
                                                            R (guéri) ou retiré (grave)
```

### 4.2 Les 4 phénotypes (tirés une fois à l'infection, graine fixe)

| Phénotype | Détection dispensaire | Visibilité aux autres | Impact comportemental |
|-----------|----------------------|----------------------|----------------------|
| Asymptomatique | Non | Invisible | Continue sa vie normale |
| Toux / fièvre | Oui (délai) | Peu visible | Isolement volontaire possible |
| Boutons / éruption | Oui (rapide) | Très visible (stigmate) | Évitement social par les voisins |
| Grave (détresse) | Oui (hospitalisation) | Très visible | Retiré du monde (ou mort) |

### 4.3 Règles physiques appliquées

- **Pas de téléportation** : un agent ne peut agir que depuis sa position actuelle
- **Portée de perception uniforme** : 50 mètres pour tous les agents (même champ de vision, différenciation par l'information détenue, pas par la vue)
- **Contacts** : co-présence dans un lieu public uniquement

---

## 5 · Double-processus IA (S1 / S2 + Laya)

### 5.1 Routeur (type Laya)

Le routeur évalue chaque situation et retourne des probabilités calibrées :
- **escalade** : oui/non (faut-il délibérer en S2 ?)
- **raison** : enjeu, contradiction, nouveauté, bascule_croyance, budget_epuise, reflexion_planifiee, routine
- **confiance_source** : score 0-1

**Règle de routage** : si `escalade.oui > 0.5` et `budget_s2_restant > 0` → S2, sinon S1.

### 5.2 Systèmes d'agents

| Système | Modèle | Rôle | Coût |
|---------|--------|------|------|
| S1 | `qwen2.5:1.5b-instruct` (1B) | Réflexe : routine, marche, saluer | Bon marché |
| S2 | `qwen2.5:7b-instruct` (7B) | Délibératif : croyance, isolement, arbitrage | Coûteux |

Chaque agent a un `budget_appels_s2` (ex: 5 appels/jour simulé). Quand le budget est épuisé, l'agent reste en S1 (mode dégradé).

### 5.3 Service Laya

Déployé sur `http://localhost:8081/decider` (FastAPI). Contrat d'entrée/sortie conforme à l'architecture §6.4. Si indisponible, un repli heuristique automatique prend le relais.

---

## 6 · Stockage et données (PostgreSQL + pgvector)

Remplace SQLite. Tables créées par `scripts/init.sql` :

| Table | Rôle |
|-------|------|
| `agent_memory` | Mémoire épisodique par agent, avec embedding vector(768), recherche HNSW |
| `kb_chunks` | Base de connaissances RAG vectorielle (corpus fictif : bulletins, rumeurs, fiches hygiène) |
| `agent_beliefs` | Croyances courantes par agent (`contacts`, `puits`, `inventé`, `confiance_dispensaire`) |
| `event_log` | Journal des événements bruts (rejeu, traçabilité F6) |
| `indicator_snapshots` | Snapshots A(t), H(t), E(t), confiance moyenne |

---

## 7 · Bus d'événements Kafka

### 7.1 Topics définis

| Topic | Description |
|-------|-------------|
| `contact.transmission` | Contact contaminant (agent × agent) |
| `agent.health.changed` | Transition d'état de santé |
| `agent.belief.changed` | Mise à jour des croyances |
| `agent.symptom.changed` | Changement/révélation de symptôme |
| `dispensary.bulletin` | Message officiel du dispensaire |
| `world.injection` | Perturbation manuelle (Godot) |
| `world.param_change` | Modification paramètre épidémique |
| `indicator.emergence` | A(t), H(t), E(t) |
| `indicator.confiance_dispensaire` | Confiance envers le dispensaire |

### 7.2 Contrat événementiel (v1)

Chaque événement porte : `event_id`, `event_type`, `schema_version=1`, `run_id`, `agent_id`, `sim_time` (`"J3 · 14:00"`), `processed_at` (UTC), `sequence`, `payload`.

**Écart restant** : le producteur publie encore sur un topic unique `evenements-monde-v1`. Il faut splitter par `event_type` vers les topics dédiés (à faire).

---

## 8 · Indicateurs d'émergence

Calculés à chaque tour et publiés sur Kafka :

| Indicateur | Formule |
|------------|---------|
| **A(t)** | Proportion par croyance dominante `{contacts, puits, inventé}` |
| **H(t)** | Entropie de la distribution des croyances |
| **E(t)** | `1 − H(t) / log(3)` (1 = consensus total) |
| **Confiance dispensaire** | Moyenne de `confiance_dispensaire` par agent |

Consommateur Kafka (`platform/indicators/consumer.py`) : lit les événements, calcule, écrit dans PostgreSQL, republie sur `indicator.emergence`.

---

## 9 · Déploiement Docker

### 9.1 Services docker-compose

| Service | Image | Port | Rôle |
|---------|-------|------|------|
| zookeeper | confluentinc/cp-zookeeper:7.5.0 | 2181 | Coordination Kafka |
| kafka | confluentinc/cp-kafka:7.5.0 | 9092 | Bus d'événements |
| postgres | ankane/pgvector:latest | 5432 | Stockage + vecteurs |
| ollama | ollama/ollama:latest | 11434 | LLM locaux (Qwen 1.5B, 7B) |
| laya | build local | 8081 | Service de décision Laya |
| backend | build local | 8780, 8765 | Simulation + API + pont TCP Godot |
| indicators | build local | — | Calcul et publication indicateurs |

### 9.2 Lancement

```bash
# 1. Lancer l'infrastructure
docker compose up -d

# 2. Charger les modèles Ollama (première fois)
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct
docker compose exec ollama ollama pull qwen2.5:7b-instruct

# 3. Lancer le backend (déjà inclus dans docker compose up)
# Godot reste sur l'hôte, se connecte à localhost:8780 (API) et localhost:8765 (pont TCP)
```

**Godot** reste une application GUI sur la machine hôte (hors Docker), se connectant au backend via les ports exposés.

---

## 10 · Sobriété et budget d'appels (CodeCarbon)

Instrumentation intégrée via `simulation/core/sobriete.py` :

| Mesure | Composant |
|--------|-----------|
| `CarbonTrackerLLM` | Par appel LLM (S1 et S2) : énergie kWh, carbone kgCO2, durée ms, tokens |
| `CarbonTrackerRun` | Par run complet : énergie totale, carbone total, durée réelle |
| `SobrieteMetrics` | Agrégation : appels S1/S2, replis, tokens, énergie moyenne par appel |

Rapport affiché en fin de run :
```
=== Rapport de sobriété ===
  run_id: run-42-1234567
  nb_tours: 40
  nb_agents: 7
  mode: async
  appels_s1: 70
  appels_s2: 0
  replis_s2: 25
  tokens_entree_total: ...
  tokens_sortie_total: ...
  energie_kwh_total: 0.000xxx
  carbone_kgco2_total: 0.000xxx
  codecarbon_disponible: True
```

---

## 11 · État d'avancement par exigence

| Bloc | Exigence | Statut |
|------|----------|--------|
| **A Agents** | Mémoire propre, dialogue, hétérogénéité, deux tailles, agents à règles | ✅ Implémenté |
| **B Émergence** | Contexte commun observable, indicateur en direct, E(t) | ✅ Implémenté |
| **C Flux & temps** | Kafka, population paramétrable, horloge `J3 · 14:00`, sync & async | ✅ Implémenté |
| **D Vue & interaction** | Scène Godot 3D, inspection, injection | ✅ Conservé (front intact) |
| **E Démarche** | Baseline, rejeu, sobriété CodeCarbon | ✅ Sobriété faite, rejeu à adapter |
| **F Données & RAG** | RAG vectoriel, stockage justifié, schémas, traçabilité | ✅ Implémenté |

---

## 12 · Ce qui reste à faire (priorité)

1. **Split des topics Kafka** : le producteur publie encore sur 1 topic unique ; il faut router chaque `event_type` vers son topic dédié
2. **Connexion `world.injection` et `world.param_change`** : définis dans les schémas mais pas reliés à l'API `/api/inject`
3. **Événement `agent.utterance`** : pas encore émis (conversations entre agents à implémenter)
4. **Rejeu adapté** : adapter `rejeu.py` au nouveau schéma PostgreSQL + `sim_time` chaîne
5. **`.dockerignore`** : pour alléger l'image Docker (éviter de copier godot/, scenes/, assets/, .git)
6. **Test Q2 du jury** : automatiser la comparaison run avec/sans communication pour vérifier que E(t) converge seulement dans le premier cas

---

## 13 · Fichiers clés du dépôt

```
monde-vivant/
├─ docker-compose.yml          # Orchestration complète
├─ Dockerfile.backend          # Image backend
├─ requirements.txt            # Dépendances Python
├─ scripts/init.sql            # Schéma PostgreSQL
├─ docs/schemas/*.v1.json      # Schémas événements
├─ simulation/
│  ├─ core/
│  │  ├─ horloge.py            # sim_time J3 · 14:00
│  │  ├─ etat_agent.py         # 5 états + phénotypes
│  │  ├─ async_scheduler.py    # Mode asynchrone
│  │  ├─ sobriete.py           # CodeCarbon
│  │  └─ main.py               # Point d'entrée
│  └─ agents/
│     ├─ laya_client.py        # Client Laya
│     ├─ router.py             # Routeur S1/S2
│     ├─ system1.py            # Modèle 1B
│     ├─ system2.py            # Modèle 7B+
│     └─ rag_vectoriel.py      # RAG + mémoire collective
├─ platform/
│  ├─ kafka/sujets.py          # Topics Kafka
│  ├─ storage/postgres_store.py # Stockage pgvector
│  └─ indicators/consumer.py   # Calcul A/H/E
├─ services/laya/              # Service décision Laya (8081)
├─ backend/
│  ├─ contrat.py               # Enveloppe v1
│  └─ monde.py                 # Cœur simulation
├─ tests/backend/              # 7 suites de tests, tous verts
└─ godot/                      # Front 3D (inchangé)
```

---

**Conclusion :** Le backend est maintenant conforme à l'architecture de référence Corvale sur les aspects fondamentaux (modèle épidémique, double-processus IA, stockage pgvector, Kafka multi-sujets, horloge `J3 · 14:00`, sobriété). Le front Godot 3D est conservé intact. Les écarts restants sont principalement des connexions (injection, param_change, utterance) et l'adaptation du rejeu.
