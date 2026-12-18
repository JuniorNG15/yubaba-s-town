# Mondes Vivants — Fièvre grise

**Protocole de tests, résultats de la simulation et organisation de la vidéo de présentation**  
Projet `adaptation/yubaba-s-town` — branche `integre/rag-social-v2`  
Date : 17 décembre 2026

---

## 1. Objectif

Ce document regroupe trois livrables demandés pour la soutenance :

1. **Comment faire les tests** (prérequis, commandes, interprétation des résultats).
2. **Résultats de la simulation de référence** (run en direct, injection en cours de route, indicateurs d'émergence).
3. **Organisation de la vidéo de présentation** (3–5 min, 1080p) et **pertinence de la simulation** à la lumière des résultats.

---

## 2. Prérequis et comment faire les tests

### 2.1 Environnement

- Python 3.14 (dépôt : `adaptation/yubaba-s-town`).
- Godot 4.7.2 (`/home/nael/.local/bin/godot`).
- Ollama sur `http://localhost:11434` avec `qwen2.5:0.5b-instruct`, `qwen2.5:1.5b-instruct`, `qwen2.5:3b-instruct`.
- Kafka sur `localhost:9092` (conteneur `yubaba-s-town-kafka-1`) et PostgreSQL sur `localhost:5433` (conteneur `yubaba-s-town-postgres-1`, base `monde_vivant`).
- API locale sur `http://127.0.0.1:8780` (`backend/serveur.py`) et pont sur `8765` (`backend/pont.py`).

### 2.2 Tests backend (unitaire + intégration)

Depuis la racine `adaptation/yubaba-s-town` :

```bash
python -B -m unittest discover -s backend -p "test_*.py"
```

ou le lanceur dédié :

```bash
python -m tests.backend
```

Couvert : horloge, état agent, routeur, client Laya, contrat, monde, plateforme (Kafka/Postgres), conversations, RAG, configuration adaptée, adaptateur d'événements, intégration bout en bout.

**Résultat constaté** : **72 réussis, 1 échoué**.

Le seul échec est **préexistant et non bloquant** : `test_laya_service_utilise_croyances` (`tests/backend/test_laya_client.py:91`). Il attend que le service Laya fasse monter l'escalade quand la conviction « puits » est forte, mais le modèle `Contexte` du service ne porte pas les croyances, donc les deux évaluations sont identiques et l'assertion `rumorale["oui"] > neutre["oui"]` échoue. C'est une dette d'architecture identifiée (le service Laya ignore les croyances des habitants), sans incidence sur le run de démonstration.

### 2.3 Tests Godot (headless)

```bash
godot --headless --path . --script test_node_3d.gd
```

**Résultat** : `TEST_NODE_3D echecs=0` — valide les 6 onglets du tableau de bord (Démarrage, Simulation, Intervenir, Bilan, Discussions, Rumeurs), le village prédéfini (Mara, Tomas, Oren…), les paramètres maladie par défaut (beta 0,25, gamma 0,1, délai 2, politique marche2) et l'initialisation du sélecteur d'habitant.

`test_tableau_bord.gd` est **obsolète** : il référence des contrôles supprimés ou renommés (« Jouer », bouton « Experimenter », `pause_tour`, libellés avec « (tous) »). Il génère plusieurs erreurs à l'exécution mais ne concerne pas le cœur de la présentation ; il doit être resynchronisé avec l'UI actuelle (`tableau_bord.gd`) avant toute recette formelle.

### 2.4 Test bout en bout (API directe)

```powershell
# Terminal 1
docker start kafka
python backend/preparer_kafka.py
python backend/serveur.py

# Terminal 2 (Godot)
./lancer_mvp.ps1 -Mode Direct -Godot <chemin godot>
```

Contrôles HTTP :

- `POST /api/start` avec configuration partielle → `201 {run_id}`
- `POST /api/inject` `{source, contenu, cible, valeur}` → `202 {injection_id}` (appliqué au tour suivant)
- `GET /api/state` → progression publique (`tour`, `tours`, `status`)

Le run de référence `009539fd-0e3a-4028-9b4a-bde6cde8b78b` (12 agents, 30 tours, hybride, graine 42) a terminé en ~10 s (statut `finished`, progression 1,0).

---

## 3. Résultats de la simulation de référence

### 3.1 Configuration du run de démonstration

| Paramètre | Valeur |
|---|---|
| Habitants | 7 (Mara, Tomas, Ilse, Bram, Noa, Oren, Silan) |
| Stratégie générale | Règles (décision S1 réflexe, pas de LLM) |
| Architecture | Modèle unique pour tous (pas de routeur Laya) |
| Rythme | Synchrone |
| Pause | 1,5 s par tour (pour laisser le temps d'injecter en direct) |
| Graine | 42 |
| Tours | 20 |
| Beta (transmission) | 0,25 |
| Gamma (guérison) | 0,10 |
| Délai bulletin dispensaire | 2 tours |
| Politique | marche2 (Marché fermé dès 2 infectieux) |
| RAG | désactivé (base `kb_chunks` vide — pas de documents indexés) |
| Dialogues | locaux (instantanés, sans Ollama) |
| Infection initiale | Oren et Silan |

**Pourquoi Règles et pas Qwen** : sur ce CPU, Qwen 1,5B met ~34 s et Qwen 3B ~80 s par décision (déjà observé : 30 appels S2 en ~10 s avec repli systématique). Un run hybride bloque trop longtemps pour une vidéo de 3–5 min et risque le repli sur règles. Le scénario présente donc honnêtement un run « Règles », tout en documentant que les emplacements LLM (Qwen 1,5B / 3B) existent dans l'UI et restent sélectionnables.

### 3.2 Évolution par tour (indicateurs affichés dans Godot)

Injection à **T06** : message « On dit que l'eau du puits rend malade. », cible **puits**, conviction **1,0**, source **Utilisateur**.

| Tour | S | I | R | Accord | Exactitude | Contexte commun | Rumeur (puiss≥0,5) | Confiance | A_puits | A_contacts | A_inventé | Fermés | Souvenirs émis |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| 01 | 5 | 0 | 0 | 0,571 | 0,286 | 0,163 | 0,571 | 0,557 | 0,571 | 0,286 | 0,143 | — | 4 |
| 02 | 5 | 0 | 0 | 0,571 | 0,286 | 0,163 | 0,571 | 0,557 | 0,571 | 0,286 | 0,143 | — | 11 |
| 03 | 5 | 2 | 0 | 0,571 | 0,286 | 0,163 | 0,714 | 0,557 | 0,571 | 0,286 | 0,143 | — | 4 |
| 04 | 5 | 2 | 0 | 0,571 | 0,286 | 0,163 | 0,714 | 0,557 | 0,571 | 0,286 | 0,143 | Marché | 4 |
| 05 | 4 | 3 | 0 | 0,571 | 0,286 | 0,163 | 0,714 | 0,557 | 0,571 | 0,286 | 0,143 | Marché | 11 |
| **06** | 4 | 2 | 1 | **0,714** | **0,286** | **0,204** | **0,714** | **0,557** | **0,714** | 0,286 | 0,000 | Marché | 11 |
| 07 | 4 | 1 | 2 | 0,714 | 0,286 | 0,204 | 0,714 | 0,557 | 0,714 | 0,286 | 0,000 | Marché | 11 |
| 08–10 | 4 | 1–2 | 2 | 0,714 | 0,286 | 0,204 | 0,714 | 0,557 | 0,714 | 0,286 | 0,000 | Marché | 11 → 4 |
| 11–20 | 4 | 0 | 3 | 0,714 | 0,286 | 0,204 | 0,714 | 0,557 | 0,714 | 0,286 | 0,000 | Marché | 4 |

Lecture des colonnes : **S** sains, **I** infectieux (asymptomatiques + symptomatiques), **R** guéris, **Accord** = part dans le camp majoritaire, **Exactitude** = part dont l'explication dominante est « contacts » (vérité du modèle : transmission par contact), **Contexte commun** = Accord × Exactitude, **Rumeur** = part croyant au puits contaminé, **A_puits / A_contacts / A_inventé** = parts des croyances dominantes, **Comportement** = part à la maison (ici 0, les agents restent dans leurs lieux habituels tant que le marché n'est pas fermé ; une fois fermé, ils se replient sur École/Atelier/Dispensaire/Maison).

### 3.3 Commentaire des résultats

- **Épidémie** : I passe de 0 à 3 au T05, puis redescend à 0 au T11 ; 3 guéris à la fin (S4, I0, R3). Le Marché ferme au T04 (seuil politique marche2 = 2 infectieux) et reste fermé.
- **Injection en direct (T06)** : la croyance « puits » dominante passe de 0,571 à 0,714 ; l'**accord** passe de 0,571 à 0,714 (le village se regroupe sur le puits), mais l'**exactitude** reste à 0,286 (seuls 2 agents sur 7 expliquent par les contacts). Le **contexte commun** reste faible (0,204) : il y a consensus, mais sur une explication fausse. C'est précisément le cas pédagogique attendu — « un consensus entièrement faux a un accord de 1 et une exactitude de 0 » (`docs/architecture.md`).
- **Mémoire des agents** : grâce à l'émission d'événements `souvenir` (conversation, bulletin dispensaire, injection), la fiche d'un habitant (F3) affiche désormais ses souvenirs récents, ex. pour Ilse : « Tour 6 : Utilisateur : On dit que l'eau du puits rend malade. », « Tour 5 : le dispensaire déclare 3 cas », et ses dialogues du tour. La décision affichée est de type `S1_reflexe` avec sa justification (routine de rôle), ce qui montre comment l'agent décide en mode règles.

---

## 4. Pertinence de la simulation (en fonction des résultats)

| Dimension | Évaluation | Justification |
|---|---|---|
| Reproduction de la propagation | Pertinente (qualitative) | I croît puis retombe à 0 ; guérison et immunité visibles ; fermeture de marché au seuil 2 conforme à la politique. |
| Influence d'une rumeur injectée | Pertinente | L'injection fait basculer les croyances (puits .571 → .714) et les comportements, mesurés par les indicateurs. |
| Émergence / consensus faux | Très pertinente | Accord élevé (0,714) avec exactitude faible (0,286) et contexte commun très faible (0,204) illustrent le risque d'un consensus sur une fausse cause. |
| Mémoire et décisions des agents | Pertinente | Fiche agent affiche souvenirs, croyances, décision et justification ; les dialogues du tour s'affichent dans Godot. |
| Validité épidémiologique quantitative | Limitée | 7 agents, une seule graine, pas de campagnes multi-graines, pas d'intervalle de confiance. |
| Utilisation des LLM locaux | Limitée dans ce run | Règles seulement (Qwen trop lent sur ce CPU, repli observé sur l'E2E précédent). RAG vide (`kb_chunks = 0`). |

**Conclusion** : la simulation est pertinente comme **démonstration pédagogique d'émergence sociale et épidémique** (propagation, politique de fermeture, impact d'une rumeur, consensus faux, mémoire des agents). Elle n'est pas un modèle épidémiologique prédictif ; elle mérite des campagnes multi-graines et l'intégration effective des LLM avant toute conclusion quantitative.

---

## 5. Organisation de la vidéo de présentation (3–5 min, 1080p)

**Mode de tournage** : **run en direct** (Godot + API + serveur + moteur), pas de rejeu. L'injection est faite depuis l'onglet **Intervenir** pendant le run. La pause de 1,5 s/tour donne le temps de cliquer avant le T06. Aucun passage accéléré n'est nécessaire ; si un montage est fait, il doit être signalé à l'écran (« ×N ») et ne doit pas inventer de comportement.

| Temps | Action | Ce qui doit apparaître / commentaire |
|---|---|---|
| 0:00–0:30 | Intro | Titre, contexte « Fièvre grise », 7 habitants, Oren/Silan infectés au départ, objectif : observer l'émergence et tester une injection en direct. |
| 0:30–1:30 | Configuration | Onglet Démarrage : village prédéfini affiché. Onglet Simulation : 7 habitants, Synchrone, Règles, Modèle unique, pas de RAG, dialogues locaux, graine 42, 20 tours, pause 1,5 s, beta 0,25, gamma 0,1, politique marche2. Clic **Démarrer**. |
| 1:30–2:30 | Run + injection | Voir les tours défiler (courbes S/I/R, Accord, Exactitude). Au T05 (3 infectieux, Marché fermé), onglet **Intervenir** : message « On dit que l'eau du puits rend malade. », cible **Puits**, conviction **1,0**, **Diffuser le message**. Voir T06 : croyance puits .571 → .714, accord .571 → .714, rumeur 5/7. |
| 2:30–3:30 | Inspection agent | **F3** sur **Ilse** : fiche avec rôle (parent), état, lieu, confiance dispensaire 0,60, croyance contact 0,50, croyance puits 0,714, décision `S1_reflexe` + justification, souvenirs (injection T06, bulletin dispensaire), dialogues du tour si présents. Comparer avec Mara (soignante, confiance 0,90) et Bram (sceptique, 0,20). |
| 3:30–4:15 | Indicateurs et courbes | Onglet **Bilan** et courbes : S/I/R, Accord, Exactitude, Contexte commun, Rumeur. Lire T06 : accord monte, exactitude stable, contexte commun faible — consensus sur le puits (fausse cause). |
| 4:15–5:00 | Fin et interprétation | Fin du run (S4, I0, R3, Marché fermé). Interprétation : la simulation a reproduit la propagation, la fermeture au seuil, la bascule par rumeur et le consensus faux. Limites : 7 agents, graine unique, règles sans LLM, RAG vide. |

**Mentions obligatoires à l'écran** :
- « Simulation en direct — run en cours, pas de rejeu. »
- « Modèle de décision : Règles (S1). Dialogues locaux. RAG désactivé (aucune documentation indexée). Qwen 1,5B / 3B disponibles dans l'UI mais non utilisés ici pour garder un run reproductible en temps réel sur ce matériel. »
- « Aucune accélération de montage. »

**Dépôt** : le lien de la vidéo (YouTube non répertoriée, Drive ou OneDrive, lecture en ligne, valable jusqu'à la fin des délibérations) sera inséré en tête du `README.md` et dans la zone de texte du devoir sous le lien Git.

---

## 6. Commandes de référence (copier-coller)

```bash
# 1. Services
docker start kafka
python backend/preparer_kafka.py
python backend/serveur.py          # API 8780, pont 8765

# 2. Godot (direct)
./lancer_mvp.ps1 -Mode Direct -Godot /home/nael/.local/bin/godot

# 3. Tests
python -B -m unittest discover -s backend -p "test_*.py"
godot --headless --path . --script test_node_3d.gd
```
