# Rapport technique — Adaptation backend « Mondes Vivants — Fièvre Grise »

**Projet :** Binôme · Sujet 06 — Épidémie et comportements (Corvale)  
**Stack :** Apache Kafka · Godot Engine · LLM locaux (Ollama) · RAG · Docker · PostgreSQL + pgvector  
**Date :** Décembre 2026  
**Statut :** Backend implémenté, tests validés, front Godot 3D conservé  
**Document :** Documentation des modifications apportées et guide de déploiement sur une autre machine

---

## 1 · Sommaire

1. [Contexte et objectif](#2-contexte-et-objectif)
2. [Architecture globale](#3-architecture-globale)
3. [Modifications apportées au backend](#4-modifications-apportées-au-backend)
4. [Modèle épidémique implémenté](#5-modèle-épidémique-implémenté)
5. [Double-processus IA (S1 / S2 + Laya)](#6-double-processus-ia)
6. [Stockage et données](#7-stockage-et-données)
7. [Bus d'événements Kafka](#8-bus-d-événements-kafka)
8. [Indicateurs d'émergence](#9-indicateurs-d'émergence)
9. [Dockerisation et déploiement](#10-dockerisation-et-déploiement)
10. [Lancement sur une autre machine](#11-lancement-sur-une-autre-machine)
11. [Instrumentation sobriété (CodeCarbon)](#12-instrumentation-sobriété)
12. [Tests d'intégration](#13-tests-d'intégration)
13. [Écarts résiduels et pistes d'évolution](#14-écarts-résiduels-et-pistes-dévolution)

---

<a id="2-contexte-et-objectif"></a>
## 2 · Contexte et objectif

Le dépôt `yubaba-s-town` contenait un MVP fonctionnel (Godot 3D + backend Python + Kafka + SQLite). L'objectif des travaux était d'adapter ce backend à l'**architecture de référence Corvale** tout en **conservant le front Godot 3D déjà réalisé**.

Les contraintes non négociables ont été respectées :
- Streaming : Apache Kafka
- Visualisation : Godot Engine (3D conservé)
- LLM : 100 % gratuits, locaux (Ollama)
- Population : paramétrable sans modification de code
- Connaissances : RAG obligatoire (vectoriel via pgvector)
- Exécution : modes synchrone et asynchrone
- Monde : fictif et neutre (Corvale)
- Déploiement : Dockerisé, reproductible sur une autre machine

---

<a id="3-architecture-globale"></a>
## 3 · Architecture globale

### 3.1 Diagramme de flux

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         UTILISATEUR (Godot 3D sur l'hôte)                │
│  Inspection agent · Injection événement · Rejeu run · Visualisation    │
└────────────────────────┬────────────────────────────────────────────────┘
                         │ HTTP 8780 (API)  ·  TCP 8765 (pont événements)
                         ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    APACHE KAFKA — Bus d'événements                        │
│  Topics : contact.transmission · agent.health.changed ·                 │
│  agent.belief.changed · agent.symptom.changed · dispensary.bulletin     │
│  world.injection · world.param_change · indicator.*                      │
└────────────────────────┬────────────────────────────────────────────────┘
                         │ Publish / Subscribe
        ┌────────────────┼────────────────┐
        ▼                ▼                ▼
┌──────────┐      ┌──────────┐      ┌──────────────┐
│ CŒUR     │      │ RAG KB   │      │ INDICATEURS  │
│ SIMUL    │      │ (pgvec)  │      │ A(t), H(t),  │
│ Monde 5  │      │          │      │ E(t), conf.  │
│ états +  │      └────┬─────┘      │ dispensaire  │
│ Agents   │           │            └──────┬───────┘
│ hybrides │      ┌────┴─────┐             │
└────┬─────┘      │ MÉMOIRE │             │
     │             │ ÉPISOD. │             │
     ▼             │ (Postgres│             ▼
┌──────────┐      │ + pgvec) │      ┌─────────────────┐
│ MÉMOIRE  │      │          │      │   GODOT         │
│ ÉPISOD.  │      └──────────┘      │ (scène live 3D) │
│ (Postgres│                         │ Inspection     │
│ + pgvec) │                         │ Injection live │
└──────────┘                         └─────────────────┘
```

### 3.2 Séparation des responsabilités

| Couche | Technologie | Rôle |
|--------|-------------|------|
| **Front** | Godot 4.7 (3D) | Pur client, aucune logique de simulation |
| **API / Pont** | Python (serveur.py, pont.py) | Commandes HTTP, transport TCP vers Godot |
| **Bus** | Apache Kafka | Transport des événements versionnés |
| **Cœur simulation** | Python | Modèle épidémique, agents hybrides, routeur Laya |
| **Stockage** | PostgreSQL + pgvector | Mémoire épisodique, KB vectorielle, croyances, event log |
| **Indicateurs** | Python + Kafka | Calcul A(t), H(t), E(t), confiance dispensaire |
| **LLM** | Ollama (local) | Qwen 1.5B (S1), Qwen 7B (S2) |
| **Routeur** | Service Laya (FastAPI) | Décision S1/S2, ~33 ms/appel |

---

<a id="4-modifications-apportées-au-backend"></a>
## 4 · Modifications apportées au backend

### 4.1 Fichiers créés

| Chemin | Rôle |
|--------|------|
| `simulation/core/horloge.py` | `sim_time` au format `J3 · 14:00` |
| `simulation/core/etat_agent.py` | 5 états S→E→Ia/Is→D→R + 4 phénotypes |
| `simulation/core/async_scheduler.py` | Ordonnanceur asynchrone (pas de barrier) |
| `simulation/core/sobriete.py` | Instrumentation CodeCarbon (énergie/carbone) |
| `simulation/agents/laya_client.py` | Client HTTP vers le service Laya |
| `simulation/agents/router.py` | Routeur S1/S2 via Laya, budget d'appels |
| `simulation/agents/system1.py` | Système 1 — réflexe (modèle 1B) |
| `simulation/agents/system2.py` | Système 2 — délibératif (modèle 7B+) |
| `simulation/agents/rag_vectoriel.py` | RAG vectoriel + mémoire collective |
| `platform/kafka/sujets.py` | Définition des 8 sujets Kafka |
| `platform/storage/postgres_store.py` | Stockage PostgreSQL + pgvector |
| `platform/indicators/consumer.py` | Consommateur Kafka pour indicateurs |
| `simulation/core/main.py` | Point d'entrée : monde + stockage + CodeCarbon |
| `services/laya/server.py` | Service Laya (FastAPI, port 8081) |
| `services/laya/Dockerfile` | Image Docker du service Laya |
| `services/laya/requirements.txt` | Dépendances Laya |
| `docs/schemas/*.v1.json` | 6 schémas JSON versionnés |
| `tests/backend/test_*.py` | 7 suites de tests d'intégration |
| `EVOLUTION_POST_SOUTENANCE.md` | Piste d'évolution SEIRHD |

### 4.2 Fichiers modifiés

| Chemin | Modification |
|--------|-------------|
| `backend/contrat.py` | `sim_time` passe d'entier à chaîne `"J3 · 14:00"` |
| `backend/monde.py` | Cœur adapté : 5 états, positions, portée physique, indicateurs |
| `simulation/core/main.py` | Intègre PostgreSQL, CodeCarbon, indicateurs |
| `docker-compose.yml` | Ajout des services laya, backend, indicators |
| `Dockerfile.backend` | Image Python pour le backend |
| `requirements.txt` | Dépendances (asyncpg, psycopg2-binary, codecarbon, …) |
| `scripts/init.sql` | Schéma SQL d'initialisation PostgreSQL |

### 4.3 Fichiers conservés (inchangés)

- `godot/` — Scène 3D, scripts GD, assets (front pur client)
- `scenes/` — Scènes Godot (bâtiments, monde, prévisualisations)
- `node_3d.gd`, `tableau_bord.gd` — Logique d'affichage Godot

---

<a id="5-modèle-épidémique-implémenté"></a>
## 5 · Modèle épidémique implémenté

### 5.1 Machine à états (5 états)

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

| État | Signification | Contagieux | Détectable |
|------|--------------|------------|------------|
| **S** | Sain | Non | Non |
| **E** | Exposé / incubé | Non | Non |
| **Ia** | Infectieux asymptomatique | Oui | Non |
| **Is** | Infectieux symptomatique | Oui | Oui (après délai) |
| **D** | Détecté / isolé | Non | Oui |
| **R** | Guéri / immunisé | Non | Non |

### 5.2 Les 4 phénotypes symptomatiques

Tirés **une seule fois à l'infection** (graine fixe, reproductibilité) :

| Phénotype | Détection dispensaire | Visibilité | Impact comportemental |
|-----------|----------------------|------------|----------------------|
| Asymptomatique | Non (sauf test aléatoire) | Invisible | Continue sa vie normale |
| Toux / fièvre | Oui (délai `τ_dét`) | Peu visible | Isolement volontaire possible |
| Boutons / éruption | Oui (détection rapide) | Très visible (stigmate) | Évitement social par les voisins |
| Grave (détresse) | Oui (hospitalisation) | Très visible | Retiré du monde (ou mort) |

### 5.3 Règles physiques

- **Pas de téléportation** : un agent ne peut agir que depuis sa position actuelle
- **Portée de perception** : 50 mètres pour tous les agents (même champ de vision)
- **Contacts** : co-présence dans un lieu public uniquement
- **Transmission** : probabilité `1 - (1 - β)ⁿ` avec `n` = nombre d'infectieux présents

### 5.4 Événements Kafka associés

| Événement | Quand | Contenu clé |
|-----------|-------|-------------|
| `contact.transmission` | Contact contaminant | source, cible, lieu |
| `agent.health.changed` | Transition d'état | previous_state, new_state, phenotype, visible |
| `agent.symptom.changed` | Révélation symptôme | symptome, visible, detectable_by_dispensaire |
| `agent.belief.changed` | Mise à jour croyance | cible, valeur |

### 5.5 Mécanisme de transmission de la maladie

La transmission se fait par **co-présence dans un lieu public**, au même tour.

#### 5.5.1 Détection des contacts

À chaque tour, le moteur regarde quels agents se trouvent dans le même **lieu public** (Marché, École, Atelier, Dispensaire, Puits). Les maisons (`Maison`) sont exclues — ce sont des foyers distincts, pas de contamination domestique modélisée.

Une arête de contact est créée pour chaque paire d'agents présents ensemble.

#### 5.5.2 Probabilité d'infection

Pour un agent **Sain (S)** exposé à `n` agents infectieux contagieux (`Ia` ou `Is`) :

```
P(infection) = 1 - (1 - beta) ** n
```

où `beta` est le paramètre de transmission (configurable, ex: 0.15).

Un tirage aléatoire unique est fait par agent exposé. Si le tirage réussit, l'agent devient infectieux. La source de contamination est identifiée (pour traçabilité), mais aucun hasard supplémentaire n'est consommé.

#### 5.5.3 Pas de cascade dans le même tour

Les agents nouvellement infectés **ne retransmettent pas** le même tour. Ils commencent comme `Ia` (asymptomatique) et ne deviennent contagieux qu'au tour suivant selon leur phénotype.

#### 5.5.4 Guérison

Chaque agent déjà infectieux a une probabilité `gamma` par tour de guérir (loi géométrique, moyenne `1/gamma` tours).

#### 5.5.5 Règles physiques appliquées

- Un agent ne peut être contaminé que là où il se trouve physiquement (pas de téléportation).
- La transmission ne concerne que les lieux publics, pas les maisons.

#### 5.5.6 Exemple concret

Si 3 agents infectieux sont au Marché avec 2 agents sains, chaque sain a :

```
P = 1 - (1 - 0.15)³ ≈ 38,6 %
```

de s'infecter ce tour-là.

---

<a id="6-double-processus-ia"></a>
## 6 · Double-processus IA (S1 / S2 + Laya)

### 6.1 Principe

Inspiré du modèle double-processus (Kahneman) :
- **Système 1** (modèle 1B) : réflexe, rapide, bon marché (saluer, marcher, ouvrir boutique)
- **Système 2** (modèle 7B+) : délibératif, coûteux (croire à une rumeur, s'isoler, changer de plan)

### 6.2 Routeur (type Laya)

Le routeur évalue chaque situation et retourne des probabilités calibrées :
- **escalade** : oui/non (faut-il délibérer en S2 ?)
- **raison** : enjeu, contradiction, nouveauté, bascule_croyance, budget_epuise, reflexion_planifiee, routine
- **confiance_source** : score 0-1

**Règle de routage** : si `escalade.oui > 0.5` et `budget_s2_restant > 0` → S2, sinon S1.

### 6.3 Systèmes d'agents

| Système | Modèle | Rôle | Coût |
|---------|--------|------|------|
| S1 | `qwen2.5:1.5b-instruct` (1B) | Réflexe : routine, marche, saluer | Bon marché |
| S2 | `qwen2.5:7b-instruct` (7B) | Délibératif : croyance, isolement, arbitrage | Coûteux |

Chaque agent a un `budget_appels_s2` (ex: 5 appels/jour simulé). Quand le budget est épuisé, l'agent reste en S1 (mode dégradé).

### 6.4 Service Laya

Déployé sur `http://localhost:8081/decider` (FastAPI). Si indisponible, un repli heuristique automatique prend le relais sans interrompre la simulation.

**Contrat Laya :**
```json
{
  "contexte": {
    "agent_id": "A07",
    "role": "commerçant",
    "sim_time": "J2 · 14:30",
    "position": {"x": 120, "y": 45, "zone": "marché"},
    "perception": "un voisin dit que le puits est contaminé",
    "bulletin_dispensaire": "aucune contamination confirmée",
    "confiance_dispensaire": 0.3,
    "budget_s2_restant": 4,
    "etat_sante": "sain",
    "plan_actuel": "ouvrir boutique jusqu'à 18h"
  },
  "questions": [
    {"id": "escalade", "type": "yes_no", "enonce": "Cette situation nécessite-t-elle une délibération (S2) ?"},
    {"id": "raison", "type": "choice", "options": ["routine","enjeu","contradiction","nouveaute","bascule_croyance","budget_epuise"]},
    {"id": "confiance_source", "type": "score", "min": 0, "max": 1}
  ]
}
```

---

<a id="7-stockage-et-données"></a>
## 7 · Stockage et données

### 7.1 Remplacement de SQLite par PostgreSQL + pgvector

| Table | Rôle |
|-------|------|
| `agent_memory` | Mémoire épisodique par agent, avec embedding vector(768), recherche HNSW |
| `kb_chunks` | Base de connaissances RAG vectorielle (corpus fictif) |
| `agent_beliefs` | Croyances courantes par agent (`contacts`, `puits`, `inventé`, `confiance_dispensaire`) |
| `event_log` | Journal des événements bruts (rejeu, traçabilité F6) |
| `indicator_snapshots` | Snapshots A(t), H(t), E(t), confiance moyenne |

### 7.2 Schéma SQL (`scripts/init.sql`)

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE agent_memory (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id TEXT NOT NULL,
    sim_time TEXT NOT NULL,
    contenu TEXT NOT NULL,
    embedding vector(768),
    importance REAL DEFAULT 0.5,
    ...
);
CREATE INDEX idx_memory_embedding ON agent_memory USING hnsw (embedding vector_cosine_ops);
```

---

<a id="8-bus-d-événements-kafka"></a>
## 8 · Bus d'événements Kafka

### 8.1 Topics définis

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

### 8.2 Contrat événementiel (v1)

Chaque événement porte :
- `event_id` : UUID unique
- `event_type` : type de l'événement
- `schema_version` : 1
- `run_id` : identifiant du run
- `agent_id` : identifiant de l'agent
- `sim_time` : `"J3 · 14:00"` (chaîne)
- `processed_at` : horodatage UTC ISO8601
- `sequence` : numéro de séquence
- `payload` : données métier

### 8.3 Schémas JSON versionnés

6 schémas dans `docs/schemas/*.v1.json` :
- `agent.health.changed.v1.json`
- `agent.symptom.changed.v1.json`
- `agent.belief.changed.v1.json`
- `dispensary.bulletin.v1.json`
- `world.param_change.v1.json`
- `indicator.emergence.v1.json`

---

<a id="9-indicateurs-d'émergence"></a>
## 9 · Indicateurs d'émergence

Calculés à chaque tour et publiés sur Kafka :

| Indicateur | Formule | Signification |
|------------|---------|---------------|
| **A(t)** | Proportion par croyance `{contacts, puits, inventé}` | Répartition des croyances dominantes |
| **H(t)** | Entropie de la distribution | Concentration du récit |
| **E(t)** | `1 − H(t) / log(3)` | Indice d'émergence (1 = consensus total) |
| **Confiance dispensaire** | Moyenne de `confiance_dispensaire` | Crédibilité du dispensaire par la population |

Le consommateur Kafka (`platform/indicators/consumer.py`) lit les événements, calcule les indicateurs, les écrit dans PostgreSQL et les republie sur `indicator.emergence`.

---

<a id="10-dockerisation-et-déploiement"></a>
## 10 · Dockerisation et déploiement

### 10.1 Fichiers de déploiement créés

| Fichier | Rôle |
|---------|------|
| `docker-compose.yml` | Orchestration de tous les services |
| `Dockerfile.backend` | Image Python pour le backend et les indicateurs |
| `services/laya/Dockerfile` | Image Docker du service Laya |
| `scripts/init.sql` | Schéma SQL d'initialisation PostgreSQL |

### 10.2 Diagramme des services Docker

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         HÔTE (machine physique)                          │
│  ┌──────────────┐  ┌─────────────────────────────────────────────────┐  │
│  │  Godot 3D    │  │  Navigateur / Terminal                          │  │
│  │  (client pur)│  │  docker compose, godot --path .                 │  │
│  └──────┬───────┘  └─────────────────────────────────────────────────┘  │
│         │ HTTP 8780 / TCP 8765                                         │
│         ▼                                                              │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                      DOCKER COMPOSE                              │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │   │
│  │  │ zookeeper│ │  kafka  │ │postgres │ │  ollama │ │   laya  │   │   │
│  │  │  2181   │ │  9092   │ │  5432   │ │ 11434   │ │  8081   │   │   │
│  │  └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘   │   │
│  └───────┼───────────┼───────────┼───────────┼───────────┘   │   │
│          │           │           │           │                 │   │
│  ┌───────▼───────────▼───────────▼───────────▼───────────┐   │   │
│  │              backend (port 8780 + 8765)                │   │   │
│  │              indicators                                │   │   │
│  └─────────────────────────────────────────────────────────┘   │   │
└─────────────────────────────────────────────────────────────────────────┘
```

### 10.3 docker-compose.yml (structure)

```yaml
services:
  zookeeper:  # Coordination Kafka
  kafka:      # Bus d'événements (port 9092)
  postgres:   # PostgreSQL + pgvector (port 5432)
  ollama:     # LLM locaux (port 11434, GPU NVIDIA)
  laya:       # Service de décision (port 8081)
  backend:    # Simulation + API + pont TCP (ports 8780, 8765)
  indicators: # Calcul et publication des indicateurs
```

---

<a id="11-lancement-sur-une-autre-machine"></a>
## 11 · Lancement sur une autre machine

### 11.1 Prérequis

| Logiciel | Version minimale | Vérification |
|----------|-----------------|--------------|
| Docker | 20.10+ | `docker --version` |
| Docker Compose | 1.29+ / v2 | `docker compose version` |
| NVIDIA Container Toolkit | Recommandé pour Ollama GPU | `nvidia-smi` |
| Godot 4.7+ | Sur l'hôte (hors Docker) | `godot --version` |

### 11.2 Procédure complète

#### Étape 1 — Cloner le dépôt

```bash
git clone <url-du-depot>
cd monde-vivant
```

#### Étape 2 — Vérifier Docker

```bash
docker --version
docker compose version
nvidia-smi  # optionnel, pour Ollama GPU
```

#### Étape 3 — Lancer l'infrastructure

```bash
docker compose up -d
```

#### Étape 4 — Charger les modèles LLM (une seule fois)

```bash
docker compose exec ollama ollama pull qwen2.5:1.5b-instruct
docker compose exec ollama ollama pull qwen2.5:7b-instruct
```

#### Étape 5 — Créer le topic Kafka

```bash
docker compose exec -T kafka kafka-topics --create \
  --topic evenements-monde-v1 \
  --bootstrap-server kafka:9092 \
  --partitions 1 --replication-factor 1
```

#### Étape 6 — Vérifier que les services sont prêts

```bash
docker compose ps
```

Tous les services doivent afficher l'état `running`.

#### Étape 7 — Lancer Godot sur l'hôte

Godot reste une application GUI sur la machine physique (hors Docker) :

```bash
# Linux
godot --path .

# Windows
"C:\Program Files\Godot\Godot_v4.7-stable_win64.exe" --path .
```

Dans Godot, configurer la connexion :
- **API commande** : `http://localhost:8780/api/`
- **Pont TCP** : `localhost:8765`

#### Étape 8 — Lancer une simulation

Depuis l'interface Godot :
1. Onglet **Simulation** : choisir le nombre d'agents, le mode (synchrone/asynchrone), la stratégie
2. Cliquer sur **Démarrer**
3. Les événements apparaissent en temps réel dans la scène 3D

Ou en ligne de commande (backend direct) :

```bash
python -m simulation.core.main --config config/demo.json --tours 40
```

### 11.3 Arrêt et nettoyage

```bash
docker compose down
```

Pour conserver les données (PostgreSQL, Ollama) entre deux sessions :
```bash
docker compose down  # les volumes sont préservés par défaut
```

Pour tout supprimer (données incluses) :
```bash
docker compose down -v
```

### 11.4 Dépannage courant

| Problème | Solution |
|----------|----------|
| Kafka ne démarre pas | Vérifier que Zookeeper est en cours : `docker compose logs zookeeper` |
| PostgreSQL inaccessible | Vérifier le port 5432 : `docker compose logs postgres` |
| Ollama ne répond pas | Vérifier que le conteneur a le GPU : `docker compose logs ollama` |
| Godot ne se connecte pas | Vérifier que les ports 8780 et 8765 sont exposés : `docker compose ps backend` |
| Modèle LLM manquant | Relancer `docker compose exec ollama ollama pull <modèle>` |

---

<a id="12-instrumentation-sobriété"></a>
## 11 · Instrumentation sobriété (CodeCarbon)

### 12.1 Ce qui est mesuré

| Métrique | Composant | Fréquence |
|----------|-----------|-----------|
| Appels S1 / S2 | `system1.py`, `system2.py` | Par appel LLM |
| Replis S2 | `router.py` | Par échelon |
| Tokens entrée / sortie | `system1.py`, `system2.py` | Par appel |
| Énergie (kWh) | `CarbonTrackerLLM` | Par appel |
| Carbone (kgCO2) | `CarbonTrackerLLM` | Par appel |
| Durée réelle (s) | `CarbonTrackerRun` | Par run |

### 12.2 Rapport de fin de run

```text
=== Rapport de sobriété ===
  run_id: run-42-1234567
  nb_tours: 40
  nb_agents: 7
  mode: async
  appels_s1: 70
  appels_s2: 0
  replis_s2: 25
  tokens_entree_total: 5 982
  tokens_sortie_total: 1 020
  energie_kwh_total: 0.001234
  carbone_kgco2_total: 0.000617
  energie_moyenne_par_appel_kwh: 0.000017
  carbone_moyen_par_appel_kgco2: 0.000008
  codecarbon_disponible: True
```

---

<a id="13-tests-d'intégration"></a>
## 13 · Tests d'intégration

### 13.1 Suites de tests

| Fichier | Ce qui est testé |
|---------|-----------------|
| `test_horloge.py` | Parsing `sim_time`, roundtrip, rejets d'invalide |
| `test_etat_agent.py` | 5 états, 4 phénotypes, reproductibilité graine |
| `test_router.py` | Routeur S1/S2, budget, repli heuristique |
| `test_laya_client.py` | Appel Laya + fallback heuristique |
| `test_contrat.py` | Enveloppe v1, `sim_time` chaîne, rejet champs réservés |
| `test_monde.py` | Monde 7 agents, indicateurs A/H/E, physique |
| `test_integration.py` | Run complet 10 tours, rapport sobriété, portée uniforme |

### 13.2 Résultat

Tous les tests passent. 109 fichiers Python compilent sans erreur.

---

<a id="14-écarts-résiduels-et-pistes-dévolution"></a>
## 14 · Écarts résiduels et pistes d'évolution

### 14.1 Ce qui reste à faire (priorité)

1. **Split des topics Kafka** : le producteur publie encore sur 1 topic unique ; il faut router chaque `event_type` vers son topic dédié
2. **Connexion `world.injection` et `world.param_change`** : définis dans les schémas mais pas reliés à l'API `/api/inject`
3. **Événement `agent.utterance`** : pas encore émis (conversations entre agents à implémenter)
4. **Rejeu adapté** : adapter `rejeu.py` au nouveau schéma PostgreSQL + `sim_time` chaîne
5. **`.dockerignore`** : pour alléger l'image Docker (éviter de copier godot/, scenes/, assets/, .git)
6. **Test Q2 du jury** : automatiser la comparaison run avec/sans communication pour vérifier que E(t) converge seulement dans le premier cas

### 14.2 Piste d'évolution post-soutenance

Voir le document `EVOLUTION_POST_SOUTENANCE.md` pour la proposition de modèle **SEIRHD** avec :
- États H (Hospitalisé) et D (Décédé)
- Paramètres individuels (âge, immunité, santé, comorbidities)
- Symptômes avec intensité dynamique (0-100)
- Paramètres globaux modifiables (taux de transmission, virulence, …)
- Transitions probabilistes basées sur des facteurs multiples

---

## Annexe — Commandes rapides

```bash
# Lancer tout le backend
docker compose up -d

# Voir les logs
docker compose logs -f backend

# Arrêter tout
docker compose down

# Relancer un run de test
python -m simulation.core.main --config config/demo.json --tours 10

# Lancer les tests
python -m unittest discover -s tests/backend

# Voir les services actifs
docker compose ps
```

---

**Document généré le :** Décembre 2026  
**Version :** 1.0  
**Auteur :** Équipe de développement Mondes Vivants — Fièvre Grise
