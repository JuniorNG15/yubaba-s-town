# État des branches vis-à-vis des livrables attendus

Projet : **Mondes Vivants — 5A IABD, EIGSI Casablanca**
Référentiel : `Mondes-Vivants_Projet-5A-IABD (2).html`
Dépôt : `adaptation/yubaba-s-town` (remote `origin = git@github.com:JuniorNG15/yubaba-s-town.git`)

## 1. Branches en présence

| Branche | Position | Nature |
|---|---|---|
| `main` (origin/main) | Base | État de référence du remote, sans RAG ni sobriété mesurée |
| `feat/rag-decisions` (local) | `main` + 3 commits | Travail en cours : RAG vectoriel, mémoire collective, sobriété, conversations, routeur Laya, rejouabilité partielle |
| `publication/main-social-v2` (remote uniquement) | `main` + 8 commits | Variante V2 : monde sanitaire 5 états, contrat événements, social V2, monde Laya, analyses Kafka, docs MVP complets |
| `integre/rag-social-v2` (locale, fraîche) | Merge des deux | Branche d'intégration créée par merge de `feat/rag-decisions` + `publication/main-social-v2` (conflits résolus en faveur de `feat/rag-decisions` sur les fichiers d'architecture) |

## 2. Livrables attendus (référentiel HTML)

Le HTML définit **trois livrables** :

1. **Dépôt Git + README** — lancement reproductible sur une autre machine, procédure documentée, versions figées, choix nb agents / mode / modèles, schémas d'événements documentés, corpus fictif, au moins un run enregistré rejouable sans appel LLM.
2. **Rapport technique hybride** — partie technique (architecture, choix justifiés, architecture de données, modèle de temps, contraintes LLM gratuits, articulation simulation/Kafka/Godot) + partie scientifique (question, hypothèses, protocole, résultats avec dispersion, comparaison baseline, discussion, limites) + bilan de sobriété (coût mesuré vs apport démontré).
3. **Soutenance + démo live** — simulation en direct, inspection d'un agent, injection d'un événement, rejeu d'un run enregistré, réponses aux questions du jury (Q1–Q6).

## 3. État des branches par livrable

### Livrable 1 — Dépôt Git + README

| Exigence | `main` | `feat/rag-decisions` | `publication/main-social-v2` | `integre/rag-social-v2` |
|---|---|---|---|---|
| Dépôt versionné et clonable | 🟢 Oui | 🟢 Oui | 🟢 Oui (remote uniquement) | 🟢 Oui (branche locale à pousser) |
| README avec procédure de lancement | 🔴 Absent | 🔴 Absent | 🟡 Docs MVP présents (`docs/mvp/LANCEMENT.md` etc.), pas de README à la racine | 🟡 Idem |
| Schémas d'événements documentés | 🔴 Non | 🟡 `docs/schemas/agent.conversation.v1.json` présent | 🟡 `simulation/core/contrat.py` présent | 🟡 Les deux présents |
| Corpus fictif du monde | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| Run enregistré rejouable sans LLM (E3) | 🔴 Non | 🟡 Partiel (`11bc178` rejou Godot, rejeu sans LLM à confirmer) | 🔴 Non | 🟡 Partiel (conservé depuis `feat/rag-decisions`) |
| Choix nb agents / mode / modèles documenté | 🔴 Non | 🟡 Partiel (config + code) | 🟡 Partiel (tableau bord + config) | 🟡 Partiel |

**Verdict** : aucune branche ne couvre pleinement ce livrable. Il manque a minima un `README.md` à la racine, le corpus fictif documenté, et la preuve de rejeu sans appel LLM.

### Livrable 2 — Rapport technique hybride

| Partie | Exigence | `main` | `feat/rag-decisions` | `publication/main-social-v2` | `integre/rag-social-v2` |
|---|---|---|---|---|---|
| Technique | Architecture et choix justifiés | 🔴 Non | 🟡 Partiel (commits, `REPRISE_TRAVAIL.md`) | 🟡 Partiel (`docs/mvp/VALIDATION_INTEGRATION.md`) | 🟡 Partiel |
| Technique | Architecture de données (stockage, schémas, KB) | 🔴 Non | 🟡 `postgres_store.py`, `agent_beliefs`, `kb_chunks` | 🟡 `postgres_store.py`, `contrat.py` | 🟡 Les deux |
| Technique | Modèle de temps (simulé vs réel, sync/async) | 🔴 Non | 🟡 `sim_time_str`, modes sync/async | 🟡 `sim_time J3 · 14:00` | 🟡 |
| Technique | Contraintes LLM gratuits (sobriété) | 🔴 Non | 🟡 `sobriete.py` + CodeCarbon (E4) | 🟡 `sobriete.py` présent | 🟡 |
| Technique | Articulation simulation / Kafka / Godot | 🔴 Non | 🟡 Kafka + `event_stream.gd` | 🟡 Kafka + Godot V2 + `presentation_state.gd` | 🟡 Les deux |
| Scientifique | Question, hypothèses, protocole | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| Scientifique | Résultats avec dispersion (≥5 runs × ≥2 configs, E2) | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| Scientifique | Comparaison à baseline sans LLM (E1) | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| Scientifique | Discussion et limites | 🔴 Non | 🟡 `REPRISE_TRAVAIL.md` (limites listées) | 🟡 `VALIDATION_INTEGRATION.md` | 🟡 |
| Sobriété | Coût mesuré (appels, tokens, énergie) vs apport (E4/E5) | 🔴 Non | 🟡 Instrumentation présente, gain non démontré | 🟡 Instrumentation présente, gain non démontré | 🟡 |

**Verdict** : seule la partie technique est partiellement documentée (via `REPRISE_TRAVAIL.md` et `docs/mvp/`). La partie scientifique (protocole, runs répétés, baseline, dispersion) et le bilan de sobriété démontré sont absents sur toutes les branches.

### Livrable 3 — Soutenance + démo live

| Exigence | `main` | `feat/rag-decisions` | `publication/main-social-v2` | `integre/rag-social-v2` |
|---|---|---|---|---|
| Simulation en direct (Godot) | 🔴 Non démontré | 🟡 `tableau_bord.gd`, `node_3d.gd` modifiés | 🟡 `tableau_bord.gd` enrichi (onglets Démarrage/Discussions/Rumeurs) | 🟡 |
| Inspection d'un agent + mémoire (D2) | 🔴 Non | 🟡 `memoire`, `croyance_dominante`, `dernier_souvenir` | 🟡 `panneau_details`, `panneau_conversations` | 🟡 |
| Injection d'événement en direct (D3) | 🔴 Non | 🟡 `injecter()`, `inbox/`, `monde.injecter` | 🟡 Onglet Intervenir, rumeurs puits | 🟡 |
| Rejeu d'un run sans appel LLM (E3) | 🔴 Non | 🟡 `11bc178` (rejet Godot) | 🔴 Non | 🟡 |
| Réponses Q1–Q6 jury | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |

**Verdict** : la démo est techniquement amorcée (Godot, tableau bord, injections) mais aucune branche ne prépare explicitement les réponses aux questions du jury ni ne garantit un rejeu fiable sans LLM.

## 4. Exigences du défi commun (A–F) par branche

Socle = obligatoire pour valider. Standard = bonne note. Excellence = distingue les meilleurs projets.

### Bloc A — Agents qui pensent et se souviennent

| Req | Niveau | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|---|
| A1 Mémoire propre influençant les décisions | Socle | 🔴 | 🟢 `memoriser`/`rappeler`, `memoire_active` dans décisions | 🔴 (modèle simple) | 🟢 (conservé) |
| A2 Échanges modifient croyances/actions | Socle | 🔴 | 🟢 `ajuster_croyance`, `agent.belief.changed` | 🔴 | 🟢 |
| A3 Profils différents décident différemment | Standard | 🔴 | 🟡 `model_tier`, S1/S2 différenciés | 🔴 | 🟡 |
| A4 Robustesse aux dérives, incidents tracés | Standard | 🔴 | 🟡 Replis tracés, catégorie d'erreur jetée (à corriger) | 🔴 | 🟡 |
| A5 ≥2 tailles de modèle réellement utilisées | Standard | 🔴 | 🟢 `petit`/`grand` (0,5B/7B) | 🔴 | 🟢 |
| A6 Agents à règles + agents LLM cohabitent | Standard | 🔴 | 🟡 `regles_only`, `strategie_agent` | 🔴 | 🟡 |

### Bloc B — Contexte commun qui émerge et se mesure

| Req | Niveau | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|---|
| B1 Définition observable du contexte commun | Socle | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| B2 ≥1 indicateur d'émergence affiché synchronisé | Socle | 🔴 Non | 🟡 `indicator.emergence` (A,H,E) | 🔴 | 🟡 |
| B3 Indicateur distingue émergence / absence | Socle | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| B4 Échanges précédant une variation de l'indicateur | Excellence | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |

### Bloc C — Monde en flux, dans le temps

| Req | Niveau | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|---|
| C1 Événements par Kafka, granularité justifiée | Socle | 🔴 | 🟢 `publication.py`, `consumer.py`, `evenements-monde-v1` | 🟢 | 🟢 |
| C2 Nombre d'agents paramétrable sans code | Socle | 🔴 | 🟡 `nombre_agents` dans config | 🟢 | 🟡 |
| C3 Horloge simulée explicite, événement vs traitement | Socle | 🔴 | 🟢 `sim_time_str`, `sim_time` dans événements | 🟢 | 🟢 |
| C4 Modes synchrone et asynchrone sélectionnables | Socle | 🔴 | 🟢 `--mode sync/async`, `mode_monde` | 🔴 | 🟢 |
| C5 Comparaison sync vs async, hypothèse avant mesure | Standard | 🔴 | 🔴 Non | 🔴 Non | 🔴 Non |
| C6 Aucune action sur info non reçue, violations comptées | Standard | 🔴 | 🔴 Non | 🔴 Non | 🔴 Non |
| C7 Décalage événement → indicateur mesuré sous charge | Excellence | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| C8 ≥2 tailles de population en soutenance | Excellence | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |

### Bloc D — Monde qu'on regarde, qu'on interroge, qu'on perturbe

| Req | Niveau | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|---|
| D1 Godot affiche comportement agents + état monde en direct | Socle | 🔴 | 🟡 `tableau_bord.gd`, `node_3d.gd`, `event_stream.gd` | 🟡 `tableau_bord.gd` V2 | 🟡 |
| D2 Sélection agent, mémoire + justification décision | Socle | 🔴 | 🟡 `dernier_souvenir`, `croyance_dominante`, fiche agent | 🟡 `panneau_details` | 🟡 |
| D3 Injection d'événement en direct depuis l'interface | Socle | 🔴 | 🟡 `injecter()`, `inbox/`, bouton Intervenir | 🟡 Onglet Intervenir, rumeurs | 🟡 |

### Bloc E — Démarche qui prouve

| Req | Niveau | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|---|
| E1 Comparaison à baseline sans LLM | Socle | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| E2 ≥5 runs × ≥2 configs, dispersion présentée | Socle | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| E3 Rejeu d'un run sans appel LLM | Socle | 🔴 Non | 🟡 `11bc178` (rejet Godot), à confirmer | 🔴 Non | 🟡 |
| E4 Coût mesuré (appels, tokens, énergie) vs apport E1 | Socle | 🔴 Non | 🟡 `sobriete.py` + CodeCarbon, apport non démontré | 🟡 `sobriete.py` présent | 🟡 |
| E5 Répartition modèles/règles = levier de sobriété, gain démontré | Standard | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |

### Bloc F — Données qui se stockent, se retrouvent, se tracent

| Req | Niveau | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|---|
| F1 Décisions LLM s'appuient sur KB (RAG), pas seulement prompt | Socle | 🔴 Non | 🟢 `VectorRAG`, `embedding` bge-m3, injection S2 | 🟢 `monde_rag`, `rag_pgvector`, `rag_agents` | 🟢 |
| F2 Qualité de récupération démontrée sur échantillon | Socle | 🔴 Non | 🟡 `test_rag.py` unitaire uniquement | 🟡 `eval_rag.py`, `ablation_rag.py` présents | 🟡 |
| F3 Stockage justifié (flux/état/historique/KB) selon besoins | Socle | 🔴 Non | 🟡 `postgres_store.py`, justification à écrire | 🟡 `postgres_store.py`, `contrat.py` | 🟡 |
| F4 Schéma d'événement documenté et versionné, rejet non conforme | Socle | 🔴 Non | 🟢 `agent.conversation.v1.json` | 🟡 `contrat.py` | 🟢 |
| F5 Historique de runs interrogeable, requêtes reproductibles | Standard | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |
| F6 Traçabilité indicateur → événements bruts | Standard | 🔴 Non | 🔴 Non | 🔴 Non | 🔴 Non |

### Contraintes non négociables

| Contrainte | `main` | `feat/rag-decisions` | `publication` | `integre` |
|---|---|---|---|---|
| Kafka | 🔴 Non confirmé | 🟢 `publication.py`, `consumer.py` | 🟢 `ANALYSES_KAFKA.md`, topics spécialisés | 🟢 |
| Godot | 🔴 Non | 🟡 `tableau_bord.gd`, `node_3d.gd`, `event_stream.gd` | 🟡 `tableau_bord.gd` V2, `presentation_state.gd` | 🟡 |
| LLM 100% gratuits | 🔴 Non | 🟡 Ollama, modèles 0,5B/7B | 🟡 Qwen 1,5B/3B | 🟡 |
| Population paramétrable | 🔴 Non | 🟡 `nombre_agents` | 🟢 `agents` (7–200) dans tableau bord | 🟢 |
| Frameworks expliqués si utilisés | 🔴 N/A | 🔴 Non documenté | 🔴 Non documenté | 🔴 Non documenté |
| RAG obligatoire | 🔴 Non | 🟢 | 🟢 | 🟢 |
| Deux modes sync/async | 🔴 Non | 🟢 | 🔴 (publication semble sync par défaut) | 🟢 (conservé) |
| Monde fictif et neutre | 🟢 | 🟢 | 🟢 | 🟢 |

## 5. Ce qui reste à faire (checklist priorisée)

### Avant soutenance (Socle obligatoire — sans ça le projet est recalé)

- [ ] **F2** : démontrer la qualité de récupération RAG sur un échantillon de décisions réelles (au-delà du test unitaire).
- [ ] **F3** : documenter où vivent flux événements, état courant, historique des runs, base de connaissances (justification par besoins d'accès).
- [ ] **E1** : implémenter et documenter une baseline sans LLM (règles fixes) soumise aux mêmes scénarios.
- [ ] **E2** : formaliser le protocole expérimental (≥5 runs × ≥2 configurations, dispersion discutée).
- [ ] **E3** : valider le rejeu d'un run enregistré à l'identique sans nouvel appel LLM (Godot + backend).
- [ ] **F4** : confirmer qu'un événement non conforme au schéma est détecté et isolé sans arrêter la simulation.
- [ ] **D1–D3** : vérifier la démo Godot en direct (inspection agent, injection, affichage indicateurs).
- [ ] **C4** : vérifier que les modes synchrone et asynchrone sont réellement sélectionnables et fonctionnels.

### Pour une bonne note (Standard)

- [ ] **F5** : requêtes reproductibles sur l'historique de plusieurs runs pour comparer scénarios.
- [ ] **F6** : pour tout indicateur affiché, remonter aux événements bruts qui l'ont produit.
- [ ] **E5** : démontrer le gain de sobriété (répartition modèles de tailles différentes + agents à règles vs tout-grand-modèle, apport comparable).
- [ ] **C5** : comparer sync vs async sur mêmes scénarios, mesurer effet sur phénomène et coût, formuler hypothèse avant mesure.
- [ ] **C6** : détecter et compter les violations de cohérence temporelle.

### Excellence (optionnel, distingue les meilleurs projets)

- [ ] **B4** : présenter les échanges précédant une variation marquée de l'indicateur d'émergence.
- [ ] **C7** : mesurer le décalage événement → prise en compte dans les indicateurs sous charge.
- [ ] **C8** : faire tourner ≥2 tailles de population en soutenance.

### Livrables formels

- [ ] **README.md** à la racine : procédure de lancement reproductible, choix agents/mode/modèles, run enregistré rejouable.
- [ ] **Rapport technique hybride** écrit (partie technique + partie scientifique + bilan de sobriété).
- [ ] **Démo live** préparée avec réponses aux Q1–Q6 du jury.
- [ ] **Nettoyage du dépôt** : ajouter `data/runs/`, `*.log`, `.godot/`, `*.import` au `.gitignore` avant tout push.

## 6. Recommandation

1. Travailler sur `integre/rag-social-v2` (déjà créée, merge effectué).
2. Traiter la checklist ci-dessus, en priorité le **Socle** (F2, F3, E1–E3, D1–D3, C4).
3. Ajouter `.gitignore` pour exclure `data/runs/`, logs, `.godot/`, imports Godot.
4. Tester la simulation (`docker-compose up` ou `python simulation/core/main.py`) après chaque modification.
5. Pusher `integre/rag-social-v2` sur `origin` et ouvrir une PR vers `main`.
6. Rédiger le rapport technique hybride et le README, puis préparer la démo soutenance.

Dernière mise à jour : fusion `feat/rag-decisions` + `publication/main-social-v2` effectuée sur `integre/rag-social-v2` (commit `fe246db`).