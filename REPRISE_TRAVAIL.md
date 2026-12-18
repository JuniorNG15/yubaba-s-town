# Reprise du travail — yubaba's-town

## Séance 16 décembre 2026 — `monde_vivant_prot` (Linux, réseau local)

- **Pont : rejeu du run courant sans balayer l'historique.** Le topic Kafka unique
  `evenements-monde-v1` accumulait tous les runs ; `pont.py` relisait depuis
  `earliest` et mettait ~20 s à traverser ~14 000 anciens événements avant le run
  courant (symptôme Godot : « Tour 0/0 », aucun personnage). `backend/pont.py` est
  réécrit : classe `Pompe` qui consomme en continu dès le démarrage, se cale en fin
  de topic (`latest` + `seek` au high watermark) quand `--run-id` est fourni, et
  tamponne les événements adaptés du run. `servir_client()` envoie le tampon puis
  suit le direct. Sans `--run-id`, comportement historique (`earliest`).
- `backend/serveur.py` : `attendre_pont()` attend `PONT_PRET` dans `pont.stdout.log`
  avant de lancer le moteur (plus de course publication/assignation). API et pont
  écoutent sur `0.0.0.0` (ports 8780 et 8765) pour le Godot distant ; `PONT_HOTE`
  (Godot) et `SERVEUR_HOTE` (défaut : `PONT_HOTE`) choisissent l'hôte serveur.
  `tableau_bord.gd` : `API` constante devenue `api` lue depuis l'environnement.
- **PostgreSQL** : conflit sur `5432` avec un autre projet (`amane-postgresql`,
  `100.64.0.2:5432`). `docker-compose.yml` mappe désormais `postgres` sur
  `5433:5432` ; conteneur `yubaba-s-town-postgres-1` (`ankane/pgvector`), base
  `monde_vivant`, `simulation/simulation`. Serveur lancé avec
  `DATABASE_URL=postgresql://simulation:simulation@localhost:5433/monde_vivant`.
  Vérifié : `run_metrics`, `event_log`, `agent_beliefs` remplis par run (ex.
  run `b68c727a-28d0-43df-af90-d2e8d77cab4f`, 15 tours, 12 agents, 539 événements).
- **Conversations** : mode `local` (instantané, `generer_echange_local`) ou `llm`
  (Ollama ~40 s/échange sur ce CPU) ; `conversations_max` par tour (défaut 2) ;
  `adaptateur_evenements.py` mappe `habitant`=auditeur, `avec`=locuteur ;
  affichage `texte`/`reponse` dans `node_3d.gd`. Validateurs `conversations`,
  `conversations_mode`, `conversations_max` dans `serveur.py`.
- **Vérifié** : suite Python **72 réussis, 1 échoué** (préexistant
  `test_laya_service_utilise_croyances`) ; rejeu LAN du run `b68c727a` : premier
  événement en 0,01 s, 383 événements (12 `init`, 12 `deplacement`, 30
  `conversation`, 15 `tour_fin`, `run_demarre`/`run_fin`). Test Godot
  `test_tableau_bord.gd` : seul échec préexistant « récapitulatif par habitant »
  (libellés `OPTIONS_DECISION` attendus avec « (tous) »).
- **Limite** : la fenêtre Godot s'ouvre sur le display `:0` du serveur, invisible
  en session texte ; l'utilisateur lance Godot chez lui avec
  `PONT_HOTE=192.168.11.148` (et `SERVEUR_HOTE` facultatif) et se connecte au pont.
  Le pont reste vivant après la fin d'un run et sert son tampon, donc se connecter
  après coup rejoue le run instantanément ; cliquer « Démarrer » relance un nouveau
  run (le serveur remplace pont + moteur).

## Phase 0 — socle stockage/transport, 6 décembre 2026

- Décisions validées : S1 = règles par défaut avec petit LLM activable par agent ; tier `regles` autorisé ; conversations en LLM libre ; configuration dédiée `config/mondes_vivants.json` (à créer en A1).
- `platform/storage/postgres_store.py` : `run_id` ajouté à `agent_memory`, `agent_beliefs` (clé primaire composite `run_id` + `agent_id`), `event_log` (+ `sequence`, `schema_version` entier), `indicator_snapshots` ; nouvelle table `run_metrics` pour CodeCarbon ; migrations `ADD COLUMN IF NOT EXISTS` et conversion `schema_version` texte → entier ; nouvelles lectures `get_run_events`, `get_run_indicators`. `psycopg2` est désormais optionnel à l'import.
- `backend/contrat.py` : suppression du contrôle obsolète `tour == sim_time` (sim_time est maintenant « J3 · 14:00 »), qui rejetait la totalité des événements réels de `monde`.
- `simulation/core/main.py` : `run_id` unique (uuid), options `--run-id` et `--sans-kafka` ; chaque événement est enveloppé, archivé avec `run_id`/`sequence`/`schema_version=1` puis publié sur `evenements-monde-v1` ; `tour_fin` émis à chaque tour ; rapport de sobriété persisté via `save_run_metrics`.
- `platform/kafka/publication.py` : `PublicationKafka` valide l'enveloppe v1 avant publication (clé = `run_id`).
- `platform/indicators/consumer.py` : lit les enveloppes `{event_type, payload}`, isole les runs, persiste les snapshots avec `run_id` et republie avec `run_id`.
- `simulation/agents/rag_vectoriel.py` : `MemoireCollective.calculer(run_id)`.
- `tests/backend/__init__.py` : le lanceur exécute réellement les fonctions `test_*` et les `TestCase` (le simple import ne compte plus comme succès). `tests/backend/test_plateforme.py` ajoute 7 tests Phase 0.
- Vérifié en unitaire : `python tests/backend/test_plateforme.py` (7/7), `python tests/backend/test_contrat.py` (OK), `python -m tests.backend` (41 réussis, 0 échec), compilation et imports OK.
- Bout en bout réel (PostgreSQL `ankane/pgvector`, Kafka `localhost:9092`, `psycopg2-binary` 2.9.13 installé) : run `e2e-phase0-b` = 52 événements publiés sur `evenements-monde-v1` (1 partition), `schema_version=1`, `sequence` 0→51, `run_id` unique ; consommateur → `indicator_snapshots` isolés par run (`e2e-phase0-a` et `e2e-phase0-b`) ; `run_metrics` persisté avec `appels_s1=14` (les compteurs du run priment désormais sur les mesures LLM individuelles dans `sobriete.to_dict`).
- Corrections issues du réel : ordre du schéma réorganisé (tables → ALTER → index dépendants de `run_id`), car `scripts/init.sql` crée des tables héritées ; conversion `schema_version` texte→entier avec `DROP DEFAULT` préalable.
- Limites constatées : le consommateur ne lit que les `agent.belief.changed` (pas les croyances initiales), donc le premier snapshot peut être grossier ; sans `enable.auto.commit`, un redémarrage du consommateur rejoue les messages et peut dupliquer des snapshots (pas de contrainte unique `run_id` + `sim_time`).
- Conteneurs projet `postgres`, `kafka`, `zookeeper` démarrés pour le test puis arrêtés (volumes conservés) ; relance : `docker compose up -d postgres kafka`.

## A5 — conversations libres, 6 décembre 2026

- Décisions validées : modèle de dialogue = petit 0,5B ; 1 échange par paire coprésente et par tour, sans plafond global ; un événement `agent.conversation` par échange.
- `backend/llm.py` : `generer()` (texte libre structuré en JSON `{texte, reponse}` en un seul appel) et `ClientOllama` injectable (`decider`/`generer`), avec `url` et `temperature` ; ajout du bloc `_metriques` attendu par S1/S2.
- `simulation/agents/conversation.py` : prompt système, traduction des croyances dominantes, `generer_echange()`.
- `backend/monde.py` : `Monde(..., llm_client, conversation_active, modele_conversation, temperature_conversation)` ; `_conversations()` sur les contacts, une paire une seule fois ; compteurs `appels_conversation`, `replis_conversation` et tokens de conversation.
- `simulation/core/main.py` : config par défaut `config/mondes_vivants.json` ; client Ollama créé si `conversations.actif` ou `llm.actif` ; client injecté dans les décisions seulement si `llm.actif` (A5 n'active donc pas S2) ; stats ajoutées au bilan et au rapport persisté.
- `config/mondes_vivants.json` : `llm.actif=false`, `conversations.actif=true`, modèle 0,5B, température 0,7.
- `platform/kafka/sujets.py` : sujet `agent.conversation` ; `docs/schemas/agent.conversation.v1.json`.
- Vérifié : 6 tests conversations puis suite complète **47 réussis, 0 échec** ; chemin LLM réel validé avec `qwen2.5:3b` puis `qwen2.5:0.5b-instruct` (échange JSON correct ; 0,5B ≈ 50 s à froid, ≈ 22 s à chaud).
- Bout en bout réel `a5-e2e` : 32 événements archivés en PostgreSQL, 4 conversations réelles (`replis_conv=0`, 816/515 tokens), indicateurs `E=0.130`, `H=0.956`.
- Transport Kafka validé le 6 décembre : après le crash de `kafka-1` au démarrage (Zookeeper non prêt), rejeu des 32 événements archivés → topic `evenements-monde-v1` porte 136 messages, `a5-e2e` = 32 événements, `sequence` continue 0→31 ; l'avis initial « 25 non confirmés » était un faux négatif dû au broker instable. Procédure fiable : attendre ~60 s après `docker compose up`, vérifier `list_topics`, puis rejouer.
- Limite : le consommateur d'indicateurs ne calcule rien pour un run sans `agent.belief.changed` (a5-e2e, 1 tour) ; les indicateurs du run proviennent du moteur (`monde`). Sans plafond, le coût des conversations reste élevé à forte coprésence.

## A4 (plan interne) — croyances et seuil dans le routeur, 6 décembre 2026

- Objectif (plan interne) : les croyances et le seuil personnel de chaque agent alimentent le routeur Laya **et** le prompt S2, au lieu d'être ignorés.
- `simulation/agents/router.py` : `ContexteDecision` gagne `croyances` et `seuil_escalade` (valeurs par défaut, compatibilité tests) ; le contexte transmis à Laya les inclut ; l'escalade compare `p_oui` au **seuil personnel** (borné 0–1) et non plus à la constante 0,5 ; la trace expose `seuil` et `croyance_dominante`.
- `simulation/agents/laya_client.py` (repli heuristique) : une conviction rumorale (dominante `puits`/`inventé` ≥ 0,5) augmente l'escalade et `bascule_croyance`.
- `services/laya/server.py` : `Contexte` accepte `croyances`/`seuil_escalade` ; le service ajoute un score d'escalade et de motif `bascule_croyance`/`contradiction` selon les croyances, y compris la contradiction croyance ↔ bulletin.
- `backend/monde.py` : `_decider_agent` transmet les 3 croyances et `h.seuil` ; le prompt S2 inclut croyances, dominante et seuil ; les événements `decision` portent désormais `croyance_dominante`, `seuil` et `croyances` (traçabilité A3/A4 du brief).
- Vérifié : suite complète **51 réussis, 0 échec** (2 tests router + 2 tests Laya ajoutés) ; run réel `a4-laya` (2 tours, Laya actif, LLM off) → 14 décisions, `routeur_source=laya`, p. ex. Mara `seuil=1.0 p=0.565` (S1), Ilse `seuil=0.3 p=0.609` (S2), avec `croyance_dominante` et `croyances` persistées.
- **Attention labels** : le plan de travail interne numérote A1–A5 différemment du brief. Correspondances : conversations libres = **A2 du brief** (pas A5) ; mémoire relue = **A1** ; profils différenciés = **A3** ; robustesse/dérives tracées = **A4** ; deux tailles de modèle réellement utilisées = **A5** ; règles + LLM = **A6**.
- Reste à faire, par rapport au brief : les conversations n'altèrent pas encore les croyances/actions du destinataire (A2) ; la mémoire n'est pas relue dans les décisions (A1) ; `model_tier` inutilisé et modèles en dur (A5) ; S1 n'appelle jamais `Systeme1.decidor` (A2/A6) ; la catégorie d'erreur est jetée par `Systeme2.decidor` (A4 robustesse).

## A1 (brief) — mémoire propre rappelée dans les décisions, 6 décembre 2026

- `backend/monde.py` : `Habitant.memoriser()` (plafond 100, conservation par importance puis récence) et `Habitant.rappeler(tour, fenêtre=7 j simulés)`. Chaque tour = 30 min → 48 tours = 1 jour ; l'âge est exposé en tours et en jours.
- Les conversations alimentent la mémoire des **deux** participants (genre `conversation`, avec, lieu, propos). Le bulletin du dispensaire utilise aussi `memoriser()`.
- `_decider_agent` rappelle le souvenir le plus saillant, l'injecte dans `ContexteDecision.memoire` (donc dans l'appel Laya) et dans le prompt S2 ; les événements `decision` portent `memoire_active`, `memoire_age_jours`, `memoire_genre`.
- Laya (service et repli) : un souvenir actif ajoute un peu d'escalade et le motif `reflexion_planifiee`.
- Vérifié : suite complète **54 réussis, 0 échec** (3 tests mémoire ajoutés) ; run réel `a1-memoire` (3 tours, Laya actif) → 21 décisions, toutes `routeur_source=laya`, `memoire_genre=bulletin`, âge 0,0–0,02 j ; test unitaire d'un souvenir vieux de 4,2 jours rappelé puis oublié au-delà de 7 jours.
- Limite : la mémoire influence surtout l'escalade et le prompt S2 ; tant que S1 n'appelle pas de LLM, son effet en mode règles reste indirect. Les conversations réelles (0,5B) alimenteront ensuite des souvenirs de plusieurs jours lors de runs longs.

## A2 (brief) — les échanges modifient les croyances, 6 décembre 2026

- `backend/monde.py` : après un échange réussi, le **destinataire** ajuste sa croyance dominante vers celle du locuteur (`influence = 0,15 × (1 − valeur) × confiance du locuteur`, bornée 0–1) via `Habitant.ajuster_croyance()`. Un événement `agent.belief.changed` est émis avec `source=conversation` et `avec_id`, ce qui relie l'échange à la décision (les croyances alimentent déjà le routeur depuis A4) et permet au consommateur d'indicateurs de calculer sur un run de conversations.
- Vérifié : suite complète **55 réussis, 0 échec** ; run réel `a2-effet2` (1 tour, conversations 0,5B, Laya actif) → 3 conversations archivées (1 repli), 3 `agent.belief.changed` (`source=conversation`, cibles `puits`/`inventé`, valeurs 0,224–0,445) ; le consommateur calcule désormais `E=0,667`, `H=0,366` sur ces événements.
- Limite : la modification porte sur la croyance dominante du locuteur ; l'effet sur l'action reste médié par le routeur/prompt. `confiance_moyenne` du consommateur est encore figée à 0,5.

## A5 (brief) — deux tailles de modèle réellement utilisées, 6 décembre 2026

- `habitant.model_tier` est stocké et utilisé (plus de modèle en dur). Le libellé `niveau_ia` corrigé (`S1`/`S2` selon la règle, pas le préfixe `R`).
- `simulation/core/main.py` : profils par défaut utilisent `petit`/`grand` (Soignante ? Mara petit, Tomas petit, Ilse grand, etc.) → au moins deux tailles présentes par défaut.
- Vérifié : suite complète **58 réussis, 0 échec** (1 test tier + 2 tests RAG ajoutés) ; run `a5-tier` OK.
- Reste à faire, brief : S1 n'appelle jamais `Systeme1.decidor` (décisions S1 restent une règle par défaut quand llm inactif) → planifier A2 interne (S1 petit LLM par agent) et A4 interne (traces d'erreur/catégorie dans `Systeme2.decidor` et S1). `Systeme2.decidor` jette la catégorie d'erreur (ok=False ne remonte pas la catégorie au bilan) — à remonter pour les diagnostics A4 du brief.

## RAG — branché dans le flux de décisions, 6 décembre 2026

- `backend/llm.py` : `EMBEDDING_MODEL` (défaut `bge-m3`, dispo en local) et `embedding(text)` qui appelle Ollama `POST /api/embeddings` ; renvoie un vecteur de 768 (zéros si Ollama indisponible, ne bloque pas la simulation). `ClientOllama.embedding()` expose la même fonction.
- `backend/monde.py` : `Monde(..., store, run_id)` crée `self.rag = VectorRAG(store)` et `self.memoire_collective = MemoireCollective(store)`. Dans `_decider_agent`, avant l'appel S2 : génération de l'embedding de la requête agent (rôle + perception + bulletin + croyance dominante), `self.rag.recuperer(vecteur, k=3)` depuis `kb_chunks` (pgvector, cosinus), puis injection des documents dans le contexte S2 via `formater_pour_prompt()`.
- À la fin de chaque tour (`avancer`) : upsert des croyances de tous les agents dans `agent_beliefs` (`upsert_beliefs`) pour que `MemoireCollective.calculer(run_id)` / `get_collective_beliefs` puisse produire A(t), H(t), E(t) a posteriori.
- Vérifié : run `rag-check2` (1 tour, sans kafka, store présent) ne plante pas ; `contexte_rag` reste vide tant que `kb_chunks` n'est pas rempli (attendu).
- Reste à faire : peupler `kb_chunks` (savoir fièvre grise/puits/contacts) via `store.save_kb_chunk(...)` pour que le RAG retourne des documents réels ; activer S1 LLM pour que le RAG influence aussi les réflexes (actuellement S1 est règle par défaut quand llm inactif).

## Modèles, routeur Laya et écran de démarrage — 1er décembre 2026

- Modèles alignés sur l'architecture de base : retrait du 1B ; choix par habitant limités à `regles`, `qwen2.5:0.5b-instruct` (0,5B) et `qwen2.5:7b-instruct` (7B). `backend/affectations.py`, `backend/llm.py`, `backend/monde.py`, `simulation/agents/system1.py`, `tools/valider_mvp_direct.py`, README et tests suivent. Les documents archivés restent intacts.
- Le routeur décisionnel est **Laya** (et non LLaMA). `tableau_bord.gd` expose « Modèle 0,5B (tous) », « Modèle 7B (tous) » et l'architecture « Modèle unique pour tous / Routeur Laya (indépendants) ».
- `backend/monde.py` route via le service Laya : `creer_habitant(..., laya_url=...)` construit `RouteurDecision` sur `LAYA_URL` (défaut `http://localhost:8081/decider`). Chaque décision porte `routeur_source` (`laya`/`heuristique`) et `p_escalade` ; le bilan expose `appels_laya` et `replis_laya`. Vérifié : avec Laya actif, `routeur_source=laya` ; sans Laya, repli enregistré.
- `serveur.py` accepte les clés `archi` (`unique`/`routeur`) et `laya_url`. Vérifications consignées : `python -m tests.backend` (6/6), fonctions de `test_monde` (7), `test_router` (5) et `test_laya_client` (2) au vert.
- Nouvel onglet **« Démarrage »** dans `tableau_bord.gd` : village prédéfini, paramètres maladie (`beta`, `gamma`, `delai_bulletin`, `politique`) et métriques backend. `configuration()` transmet les paramètres maladie; le test Godot a été mis à jour pour les quatre onglets.
- Le rapport [Écarts de l’écran de démarrage](docs/mvp/ECARTS_FRONT_BACKEND.md) a été actualisé après l’intégration de `6c880db`. Il distingue l’API locale utilisée par Godot du moteur adapté lancé par Compose, note que `archi` n’est pas consommé par l’ancien producteur, que les clients Qwen ne sont pas injectés dans le parcours adapté et relève l’import `MondeAgents` à vérifier.

## Incident Kafka — 1er décembre 2026

- `backend/preparer_kafka.py` échouait car le broker Compose quittait avec
  `Each listener must have a different port`: les listeners interne et hôte
  étaient tous deux configurés sur 9092. Le conteneur observé,
  `yubaba-s-town-kafka-1`, était arrêté (`Exited (1)`).
- `docker-compose.yml` sépare maintenant le listener interne sur 29092 du
  listener hôte sur 9092; les services conteneurisés utilisent `kafka:29092`.
  Le conteneur n'a pas été redémarré pendant le diagnostic.
- Pour appliquer la configuration puis recréer uniquement le service Kafka
  (avec sa dépendance Zookeeper), exécuter depuis la racine :

  ```powershell
  docker compose up -d kafka
  .\.venv\Scripts\python.exe -B backend/preparer_kafka.py
  ```

## Fenêtre Godot grise — 1er décembre 2026

- Le lancement de `scenes/world/yubaba_mvp.tscn` affiche une fenêtre grise.
  Les journaux indiquent des imports GLB absents sous `res://.godot/imported/`
  et une classe GDScript non résolue.
- Au diagnostic, les GLB sources et `scenes/world/yubaba_architecture_r.gd`
  existaient, mais le dossier `.godot` était absent. Ouvrir le projet dans
  l'éditeur Godot 4.7.2 et attendre la fin de l'importation des ressources,
  puis relancer `lancer_mvp.ps1`.
- Le journal transmis après import montrait aussi `OptionButton.select(0)` sur
  une liste vide, avant l'arrivée des habitants. `yubaba_mvp.gd` vérifie
  maintenant que le menu contient des éléments avant de sélectionner; un
  démarrage headless de dix images s'est terminé sans erreur (code 0).
- Le lancement direct restait ensuite sur « Simulation au repos » après
  activation du bouton. Le rafraîchissement d'état de `tableau_bord.gd`
  remplaçait les erreurs de requête par l'état du run; les erreurs d'action
  sont maintenant conservées jusqu'à la commande suivante. Un cas de test est
  ajouté dans `test_tableau_bord.gd`; son exécution reste à confirmer.

## Gel du MVP et soutenance — 30 novembre 2026

- Le gel part de `1d4241d`. La stabilisation `f3f0e28` indique que les délais réseau ne sont pas mesurés en rejeu. Le mode direct conserve ses mesures et le backend scientifique est intact.
- Profil Économique à 960 × 600, endurance de 15 min 06 s, 45 cycles, 676 contrôles, code de sortie 0 et 277 ressources stables. Les neuf tests Godot, les 89 tests Python et les quatre empreintes passent.
- Les scénarios A hors ligne et B direct, les six captures et la vidéo de 2 min 24 s sont prêts. Prévoir le préchauffage d’Ollama en direct. Le dernier essai hybride préchauffé a validé deux décisions. [Guide de soutenance](docs/mvp/DEMONSTRATION.md) · [Rapport](docs/mvp/soutenance/RAPPORT.md)
- Sauvegarde locale `livraison/YubabasTown-MVP-V1.0-soutenance.zip`, avec contrôle SHA-256. [Restauration](docs/mvp/soutenance/RESTAURATION.md)

## MVP V1.0 — lot 4, 29 novembre 2026

- Point d’entrée Godot sur `scenes/world/yubaba_mvp.tscn`. Lancer le rejeu par `lancer_mvp.ps1`, avec `-Economique` recommandé sur Iris Xe. Le mode direct est disponible via `-Mode Direct`. [Lancement](docs/mvp/LANCEMENT.md) · [Démonstration](docs/mvp/DEMONSTRATION.md)
- Neuf tests Godot et 89 tests Python passent. Le rejeu conserve les onze tours, 494 événements, sept habitants, onze points et le bilan S=5/I=0/R=2. Les quatre empreintes sont intactes.
- La pile directe Kafka/Python/Godot a été validée avec une mesure sanitaire en mode Règles. En mode hybride, le premier appel a déclenché le repli, puis un second essai a obtenu deux décisions Ollama valides pour Ilse. Les écritures d’essai sont isolées sous `.godot/`.
- Iris Xe, 1152 × 720 Équilibré, 23,7 i/s en immersion et 36,7 en traversée. À 960 × 600 Économie, 27,4 en immersion et 50,3 en traversée. [Validation, mesures et limites](docs/mvp/VALIDATION_MVP.md)
- Lots 1 à 3 enregistrés dans `6180ce5`, `6936663` et `b8b7fbe`. Le backlog de soutenance conserve le raffinement artistique, les saccades immersives et l’endurance.

## MVP V1.0 — lot 3, 29 novembre 2026

- Vitesses de lecture 0,5×, 1× et 2×, bouton de rejeu, choix d’un habitant et suivi de la sélection avec F3. La caméra évite les murs principaux et garde la protection contre le relief. Le tableau de bord et ses interventions sont réutilisés. [Interface en rejeu](docs/mvp/previews/vallee_lot3_place.png)
- Le test MVP confirme les commandes de lecture et la non-régression sur onze tours. Lot 2 enregistré dans `6936663`. Prochain lot, validation finale et livraison.

## MVP V1.0 — lot 2, 29 novembre 2026

- Les sept habitants utilisent le squelette de Mara. Les six variantes ont leur palette, leur couvre-chef et leurs proportions. Les routes visuelles, les badges SIR et `Idle`, `Walk` et `Talk` suivent les états et événements réellement reçus.
- Le test MVP vérifie les trois clips pour les six variantes, le nettoyage au changement de run et la projection historique sur onze tours. [Habitants dans la scène](docs/mvp/previews/vallee_lot2_habitants.png)
- Lot 1 enregistré dans `6180ce5`. Prochain lot en mode accéléré, caméra, lisibilité et commandes de lecture.

## MVP V1.0 — lot 1, 29 novembre 2026

- 05B.1-R validé et enregistré dans `0e5f601`. Le village MVP se lance par `scenes/world/yubaba_mvp.tscn -- --rejeu-reference`.
- Huit habitations, quatre étals, école, dispensaire, atelier, puits et mobilier assemblés. Les six clés métier et le lieu Maison historique sont préservés. Le contrôle des parcelles et des onze tours passe. [Survol](docs/mvp/previews/vallee_lot1_survol.png) · [Place](docs/mvp/previews/vallee_lot1_place.png)
- Prochain lot en mode accéléré, personnages et animation des événements existants.

## Refonte 3D — phase 05B.1-R, 29 novembre 2026

- Jalons locaux reproductibles `8adfa28` pour 05A.1 et `5e9c148` pour 05B.1. Le raffinement apporte une variante éditable des trois maisons, l’atlas peint partagé de 512 × 512, un raccord local du talus et deux scènes d’essai dédiées. Les GLB d’origine et les modules sont conservés.
- À 1152 × 720, sur deux répétitions, consolidation de 38 à 3 surfaces. Avec les maisons, premier affichage de 7,14–7,32 s à 3,02–3,03 s. La place atteint 32,0 i/s, l’immersion 24,9 et la traversée 36,1 avec un P95 de 33,4 ms. L’immersion reste sous la cible.
- Les 89 tests Python et huit tests Godot passent. Les onze tours, le bilan S=5/I=0/R=2 et les quatre empreintes sont préservés. Les captures Godot, variantes avec et sans modèles, sources et commandes sont référencées dans le rapport. Le commit de 05B.1-R et la suite attendent la validation. [Raffinement et profilage](docs/refonte_3d/PHASE_05B1R_RAFFINEMENT_OPTIMISATION.md)

## Refonte 3D — phases 05A.1 et 05B.1, 29 novembre 2026

- La phase 05A approuvée est enregistrée dans `405e66a`. Les phases 05A.1 et 05B.1 sont soumises à revue.
- Les raccords des terrasses ont été élargis, les emprises résidentielles légèrement tournées et les soutènements recalés sur la surface triangulée. Les huit parcelles résidentielles, les quatre emplacements commerciaux et les six destinations sont conservés. [Corrections et captures](docs/refonte_3d/PHASE_05A1_CORRECTIONS.md)
- Douze modules et trois maisons disposent d’une source Blender éditable et d’un GLB. L’atelier et la scène d’intégration sont accessibles sous `scenes/previews/atelier_architecture.tscn` et `scenes/world/yubaba_architecture.tscn`. [Architecture, preuves et mesures](docs/refonte_3d/PHASE_05B1_ARCHITECTURE.md)
- Sur Iris Xe à 1152 × 720, l’intégration atteint 30,1 i/s sur la place, 26,1 en immersion et 35,9 en traversée. La traversée a un P95 de 41,3 ms, avec 554 Mio de pic résident pour l’essai court. Les journaux de topographie et d’intégration montrent une variabilité entre les lancements.
- Les 89 tests Python et sept tests Godot passent. Les onze tours projetés, les quatre empreintes et le bilan S=5/I=0/R=2 sont préservés. Après revue, les deux jalons intermédiaires ont été enregistrés séparément.

## Refonte 3D — phase 05A, 27 novembre 2026

- La phase 04 est la référence technique dans `62a9d3c`. La revue artistique a confirmé le besoin de retravailler la composition et les raccords de terrain. Le périmètre autorisé se limite à l’urbanisme et à la préparation du sol.
- Scène `scenes/world/yubaba_urbanisme.tscn`, avec huit emplacements d’habitation, quatre parcelles de marché, six destinations historiques, terrasses, jardins et secteur artisanal. Les zones réservées et les volumes de prévisualisation guident la revue. La scène de référence reste accessible sous `scenes/world/yubaba_valley.tscn`.
- Les 89 tests Python et six tests Godot passent. Le rejeu conserve l’état des onze tours, 494 événements, sept habitants, onze points et S=5/I=0/R=2 au tour 10. Quatre empreintes SHA-256 vérifiées.
- À 1152 × 720, 32,57 i/s sur la place, 28,13 en immersion et 37,99 en traversée. P95 de 34,17 ms en traversée et pic résident de 543,85 Mio sur l’essai court. La phase 05A a été validée, puis enregistrée dans `405e66a`. [Urbanisme et captures](docs/refonte_3d/PHASE_05A_URBANISME.md)

## Refonte 3D — phase 04, 27 novembre 2026

- Zone témoin enregistrée dans `64c8a5b`, diagnostic graphique dans `46c1c7f`. Compatibility/OpenGL est maintenant la configuration du projet, après validation. Les deux commits sont locaux.
- La scène indépendante `scenes/world/yubaba_valley.tscn` contient une vallée de 256 × 256 m, seize secteurs de détail, deux quartiers, un réseau de chemins, une rivière creusée, une cascade et un horizon montagneux. Lancer avec `-- --rejeu-reference` pour relire le journal.
- 89 tests Python et cinq tests Godot passent. Les onze tours sont identiques à la scène historique, avec 494 événements, sept habitants, onze points et S=5/I=0/R=2 au tour 10. Les quatre empreintes SHA-256 correspondent aux références.
- Phase 04 validée techniquement. La traversée de 600 s en rejeu à 1152 × 720 atteint 38,0 i/s, avec un P95 de 40,8 ms et un pic résident de 565 Mio. La vue immersive atteint 25,2 i/s et la place centrale 29,5 i/s.
- La mémoire GPU partagée reste à mesurer. Kafka, Python et Ollama restent à tester simultanément avec la vallée. La finition des forêts et des berges reste insuffisante. La validation artistique attend l’examen des captures et de la vidéo. La phase 05 attend une instruction explicite. [Rapport et captures](docs/refonte_3d/PHASE_04_MONDE_OUVERT.md)

## Refonte 3D — phase 03, 27 novembre 2026

- Validation visuelle reçue pour le prototype fonctionnel. Maison V2, marché V2, pont et Mara V2 sont acceptés pour la suite. La phase 04 doit partir d’une composition de vallée, avec deux quartiers, hydrographie cohérente, secteurs, LOD et éclairage équilibré. La reprise du personnage reste en phase 06. [Diagnostic graphique et préparation](docs/refonte_3d/DIAGNOSTIC_GRAPHIQUE_PHASE_03.md)
- Comparatif à 1152 × 720 terminé. Compatibility/OpenGL est recommandé comme cible sur l’Iris Xe avec 31,18 i/s et 511,2 Mio. Mobile/Vulkan atteint 30,96 i/s et 954,1 Mio. En vue proche, l’essai Compatibility passe de 29,51 i/s à 53,10 i/s sans ombres directionnelles. À la clôture de ce diagnostic, le projet était encore configuré en Mobile/D3D12.
- La phase 02B a été approuvée pour un usage provisoire et enregistrée dans `0416f4d`. Le raffinement définitif de Mara est reporté à la phase 06.
- Scène indépendante `scenes/previews/zone_temoin.tscn`. Elle réutilise les trois V2, un relief de 64 × 64 m, un pont navigable, les six destinations historiques, la caméra à quatre usages et le tableau de bord. Rejeu local avec `-- --rejeu-reference`. [Commandes, résultats et captures](docs/refonte_3d/PHASE_03_ZONE_TEMOIN.md)
- 89 tests Python et quatre tests Godot passent. Les onze tours de la zone correspondent au village historique et les empreintes des archives sont intactes. Compatibility atteint une médiane de 30,61 i/s en aérienne à 1152 × 720 et 28,28 i/s en vue proche. Essai continu de cinq minutes réussi à 30,68 i/s. Mobile/D3D12 perd de nouveau le périphérique. La zone témoin a été acceptée comme prototype fonctionnel.

## Refonte 3D — phase 02B, 26 novembre 2026

- La V1 est préservée dans le commit technique local `f7639f7`. Les variantes `BLD_House_02`, `BLD_Market_02` et `CHR_Mara_02` ont chacune une source Blender et un GLB distincts. Les planches Godot comparent les versions sous le même éclairage, avec une séquence de marche pour Mara.
- L’atelier V2 a tenu 60 s sous Mobile/D3D12 à 36,72 i/s, P95 30,69 ms. Les essais ne reproduisent pas la perte D3D12 antérieure et sa cause reste indéterminée. 89 tests Python et trois tests Godot passent, archives intactes.
- Mara V2 reste un prototype. Pour la finition en gros plan, proposer une base stylisée retopologisée dans Blender et un contrôle des appuis. Attendre validation artistique et autorisation de commit avant toute phase 03. [Rapport et captures](docs/refonte_3d/PHASE_02B_RAFFINEMENT_ARTISTIQUE.md)

## Refonte 3D — phase 02, 26 novembre 2026

- Phase 01 approuvée et committée en local dans `23dbf36`. Mobile/D3D12 est configuré dans `project.godot`. Rejeu principal confirmé à sept habitants, 494 événements, tour 10, onze points et S=5/I=0/R=2. Les 89 tests Python et trois tests Godot sont passés.
- Blender 4.5.17 LTS est disponible dans le dossier utilisateur grâce à l’extraction du MSI officiel signé. Huit prototypes ont été générés depuis des sources Blender et vérifiés en GLB dans l’atelier Godot. Les deux références artistiques déposées ont été examinées.
- L’atelier chargé a donné 35,79 i/s et un P95 de 30,42 ms à 1152 × 720. Une perte D3D12 lors d’une première lecture d’image a été observée, suivie de captures Mobile réussies. Mara est un prototype articulé doté de trois clips. [Pipeline et limites](docs/refonte_3d/PHASE_02_PIPELINE_ARTISTIQUE.md) · [Inventaire et captures](docs/refonte_3d/INVENTAIRE_ASSETS.md)
- Les modèles historiques du village, le backend et les archives sont préservés. Attendre la revue visuelle et l’autorisation de commit de phase 02 avant de lancer la phase 03.

## Refonte 3D — phase 01, 26 novembre 2026

- Phase 00 approuvée. Sauvegarde privée vérifiée sous `C:\Users\Samsung\Documents\YubabaTown_Backups\reference-20261126-170218`. Le commit de référence est `7991413`, sur lequel repose la branche `refonte/monde-vivant-3d`.
- Le flux TCP, les tours et l’état de présentation sont séparés côté Godot. Les habitants sont indexés par `agent_id`. Le curseur couvre la séquence 0, le bilan SIR est normalisé et les matériaux de santé sont partagés.
- Les 89 tests Python et les trois tests Godot locaux ont réussi. Le nouveau test compare les onze tours du run de référence lors de deux lectures, et couvre la reconnexion et la fragmentation UTF-8.
- À 1152 × 720, médianes de 20,97 i/s en Forward+, 37,98 en Mobile et 36,40 en Compatibility. Mobile sur D3D12 est recommandé pour la future zone témoin. Les réglages du projet conservent Forward+. Attendre la validation du moteur et de la phase 01 avant de commencer la phase 02 ou de créer son commit. [Architecture et tests](docs/refonte_3d/PHASE_01_ARCHITECTURE.md) · [Comparatif des moteurs de rendu](docs/refonte_3d/COMPARATIF_RENDERERS.md)

## Refonte 3D — phase 00, 26 novembre 2026

- [Référence technique et manifeste de sauvegarde](docs/refonte_3d/PHASE_00_REFERENCE.md). Le run témoin présente 494 événements identiques entre JSONL et copie SQLite, sept habitants, onze points jusqu’au tour 10 et un bilan S=5, I=0, R=2.
- 89 tests Python, deux tests Godot et une sonde locale TCP/UTF-8, pause et rejeu réussis. L’égalité directe des dictionnaires SIR échoue entre compteurs entiers et compteurs JSON flottants. La comparaison normalisée confirme le bilan.
- Forward+ sur Intel Iris Xe, sept habitants en rejeu local. 25,73 i/s à 960 × 600 et 21,25 i/s à 1152 × 720. Les percentiles, la mémoire et les captures figurent dans le rapport.
- Aucun changement de code, de scène, d’archive scientifique ou d’index Git. La sauvegarde durable et le commit de référence sont proposés. Attendre la validation explicite de la phase 00 avant la phase 01.

Dernière mise à jour : **24 novembre 2026**, les six simulations pilotes de la campagne finale ont été vérifiées.

## État actuel — campagne finale, pilote

- Dossier `data/experiences_llm/finale-2c89e941aa4e/`, `rapport.json`
  avec `success=true`. Graine 0, six conditions : règles, Qwen 1,5B
  et Qwen 3B, avec ou sans RAG. Chaque run a 30 tours, sept habitants,
  un démenti au tour 20 et les mêmes paramètres de simulation. Ilse est
  la seule habitante avec un LLM dans les conditions hybrides.
- **120 appels réels acceptés**, aucun repli, 9 194 événements vérifiés.
  Pour les six runs, SQLite et JSONL sont identiques et les trajectoires
  sont vérifiées par rejeu. Les deux modèles sont déchargés.
- `annotations.csv` contient les 120 réponses brutes et raisons intégrales.
  Les champs de jugement humain restent à remplir. Le prompt de production
  conserve son texte. Les empreintes du code et du corpus sont archivées.
- La première tentative 3B sans RAG s'est arrêtée après 15 tours complets
  sur une perte temporaire du leader Kafka. Le run incomplet est conservé
  et exclu des résultats. La reprise a gardé les deux runs à règles et
  exécuté les quatre hybrides avec un délai de livraison Kafka de 90 s.
  Les réglages LLM, le moteur et le démenti sont restés identiques.
- Les médianes ou classements définitifs ne s'interprètent qu'après les
  autres graines. Pour ce pilote, latence moyenne 1,5B de 10,6 s sans
  RAG et 15,2 s avec RAG, 3B de 15,8 s et 29,6 s respectivement.
- Prochaine étape après accord : graines 1 à 4 avec
  `backend/campagne_finale.py --graine N --delai-livraison 90`.
  La graine 0 compte déjà dans les 30 runs. Agréger ensuite les
  résultats et organiser l'annotation humaine indépendante.

## État actuel — présentation Godot

- Tableau de bord organisé en **Simulation**, **Intervenir** et **Bilan**,
  avec les commandes Démarrer et Arrêter toujours visibles. La limite
  du champ Tours correspond à celle de l'API (10 000).
- Panneaux d'état, de conversations et de fiche harmonisés. Courbes avec
  légende colorée et grille. L'arrière-plan de la ville utilise le même
  registre bleu ardoise. Accord et exactitude sont lisibles dans les
  courbes et le bilan.
- Les deux tests Godot passent. Le run archivé
  `7a4df63c-5c2e-423e-bbff-e067c2dcaf93` a été rejoué en fenêtre,
  à 1152 × 720 puis dans une vue à 960 × 600. Captures
  `design_simulation.png`, `design_intervenir.png`,
  `design_bilan.png` et `design_compact.png` dans le dossier du run.

## État actuel — corrections visuelles

- Le panneau d'état a un fond sombre et un texte clair. Le résumé des
  conversations disparaît pendant la consultation d'une fiche et revient
  à sa fermeture. Le tableau de bord suit le tour affiché par la scène,
  y compris pendant l'application des événements après l'arrêt du moteur.
- Les deux tests Godot sans fenêtre passent. Le rejeu du journal du run
  `7a4df63c-5c2e-423e-bbff-e067c2dcaf93` en fenêtre à 1152 × 720
  confirme le tour 10, les 11 points des courbes, le bilan S=5, I=0, R=2
  et la lisibilité avec et sans fiche. Aucune nouvelle simulation lancée.
- Captures `corrections_fiche.png`, `corrections_resume.png` et trace
  `corrections_fenetre.log` dans le dossier du run. La capture originale
  est conservée. Prochain chantier à cadrer : protocole de la campagne finale.

## État actuel — démonstration en fenêtre

- Run `7a4df63c-5c2e-423e-bbff-e067c2dcaf93` avec 7 habitants, règles,
  mode synchrone, Kafka et pont réels, Godot en fenêtre à 1152 × 720.
  Le démarrage, la diffusion, la sélection, les déplacements, la pause,
  l'arrêt coopératif et le rejeu visuel ont été exercés.
- Intervention archivée au tour 1. Arrêt au tour 10 avec 494 événements,
  11 points de courbe et zéro appel LLM. SQLite et JSONL contiennent
  les mêmes événements. SIR final de Godot et des archives : S=5, I=0,
  R=2. La comparaison directe des dictionnaires dans le script Godot
  signalait un échec ; la comparaison des trois valeurs avec SQLite
  et JSONL confirme leur conformité.
- Rapport `validation_fenetre.json`, capture `validation_fenetre.png`
  et trace `validation_fenetre.log` dans le dossier du run. Les anciennes
  validations restent archivées. Le serveur API de test a été arrêté.
- La capture originale documente les trois défauts visuels corrigés ensuite.

## État actuel — délais jusqu'à Godot et décisions abandonnées

- Godot affiche les moyennes production → réception et réception →
  application à la scène. Le premier délai utilise l'horodatage UTC de
  l'événement. Le second utilise l'horloge monotone de Godot. Le rejeu
  visuel local ne recompte pas les applications déjà mesurées. Une
  archive republiée conserve son horodatage d'origine.
- Le moteur compte les décisions abandonnées une seule fois. Le bilan
  distingue les tâches annulées, encore en cours ou terminées sans
  application à l'arrêt. Les réponses tardives observées ont leurs
  propres cumuls de temps et de tokens. Le bilan final est archivé
  dans `run_fin.temporel` et affiché dans Godot.
- **89 tests Python réussis** après relance de la suite à la suite
  d'une coupure de socket Windows ponctuelle. Les deux tests Godot
  sans fenêtre réussissent. Ils vérifient notamment un délai imposé
  avant application et l'absence de double comptage au rejeu local.
  Le test LLM utilise un client simulé et de vrais threads.

## État actuel — décisions LLM sur événement

- `"decisions_sur_evenement": true` dans le scénario JSON ou `POST /api/start`
  active les appels au démarrage, à l'apparition de symptômes, lors d'une
  fermeture ou réouverture d'un lieu habituel, d'un bulletin ou d'une
  intervention. Les autres décisions suivent les règles.
- En asynchrone, les motifs reçus pendant un appel sont conservés séparément,
  regroupés puis utilisés à la prochaine décision LLM. Un motif en attente
  n'attend pas le rythme ordinaire de l'habitant. Le journal porte `motifs_llm`.
- **88 tests Python réussis**. Les nouveaux tests vérifient le démarrage,
  les tours stables, la fermeture et le cumul d'une intervention et d'une
  fermeture pendant un appel. Client LLM simulé, threads réels.
- L'effet économique sur les choix reste à définir.

## État actuel — coût économique des fermetures

- `"economie_fermetures": true` dans le scénario JSON ou `POST /api/start`
  active la mesure. Une fermeture du marché coûte une unité fictive par
  tour aux commerçants. Les ouvriers suivent la même règle pour l'atelier.
  La mesure inclut le tour de fermeture et s'arrête au tour de réouverture.
  Les déplacements suivent les règles existantes.
- Les événements `manque_a_gagner` donnent la perte du tour et le cumul
  par habitant. Le rejeu vérifie ces cumuls et restitue le total du run.
- **86 tests Python réussis**. Le test passe par le producteur, archive dans
  SQLite, puis rejoue avec Kafka simulé. Tomas cumule trois unités sur les
  trois tours de fermeture du marché. Le tour de réouverture n'ajoute rien.

## État actuel — relations individuelles

- `"relations_individuelles": true` dans le scénario JSON ou dans
  `POST /api/start` active une confiance directionnelle par paire d'IDs.
  Au premier échange, elle part de la valeur du quartier. L'accord ou le
  désaccord entre convictions avant l'échange la fait varier de 0,05 pour
  les rencontres suivantes, dans les limites de 0 à 1.
- Les événements de conversation conservent les deux participants, le résultat
  et les valeurs de confiance avant et après. Les scénarios existants gardent
  le fonctionnement par quartier avec l'option désactivée par défaut.
- **85 tests Python réussis**, dont le cas d'acceptation à affirmation,
  conviction et tirage identiques, la validation HTTP et la republication
  exacte des événements enrichis avec Kafka simulé.

## État actuel — dialogues contextualisés

- Le moteur enrichit les conversations avec des observations de maladie
  antérieures au tour. Une conviction acceptée est reformulée ; une hypothèse
  sur le puits peut être contestée en citant une observation pertinente.
  Les mêmes règles et tirages déterminent l'évolution des croyances.
- Les répliques sont enregistrées dans l'événement de conversation et dans
  la mémoire de l'auditeur. Dans Godot, **Dialogues du tour** apparaît dans
  les détails d'un participant. Le rejeu lit les répliques archivées.
- **84 tests Python réussis**. Le cas du marché vérifie la contestation, la
  mémoire et l'exclusion des observations du tour courant et du futur. Le
  test SQLite vérifie la republication du dialogue. Les deux tests Godot
  sans fenêtre passent, dont l'affichage et le rejeu du dialogue.
- Prochain chantier à cadrer avant implémentation : relations individuelles
  et conséquences comportementales. Le dialogue libre par LLM et la
  déformation des messages restent des extensions possibles.

## État actuel — sélecteur Godot

- Le formulaire de démarrage couvre 7 à 200 habitants. Il affiche les choix
  explicites dans un récapitulatif et transmet leur carte `affectations`
  à l'API. **Par défaut** retire un choix explicite. Réduire la population
  efface les choix hors scénario.
- Le test Godot du tableau de bord vérifie les affectations de Mara, Tomas
  et Ilse, leur récapitulatif, le retour au réglage général et la limite de 200.
  La lisibilité de ces contrôles a été vérifiée sur une capture rendue en
  fenêtre Godot à 960 × 600. Le titre du tour utilise aussi `yubaba's-town`.
- Aucune nouvelle simulation Kafka ou expérience Ollama. Pour la suite, présenter
  le périmètre et le test du prochain chantier avant de modifier le projet.

## État actuel — affectations par habitant

- Nom de la ville et du projet confirmé par l'utilisateur : **yubaba's-town**.
  Le titre du projet Godot, le tableau de bord, le README et l'aide du producteur
  utilisent ce nom. Les identifiants historiques `corvale-*`, les chemins
  d'archives et le prompt évalué conservent leur forme d'origine.
- Le JSON du producteur et `POST /api/start` acceptent `affectations`, une carte
  identifiant → `regles`, `qwen2.5:1.5b-instruct` ou `qwen2.5:3b-instruct`.
  Une entrée explicite prime pour cet habitant. Pour les autres, les réglages
  hérités restent applicables. L'API vérifie les IDs après fusion avec le scénario.
- Les deux modes de simulation passent le modèle explicitement au client.
  Les décisions asynchrones emportent leur affectation dans l'instantané.
  Le circuit de secours est désormais propre à chaque modèle.
- SQLite archive les affectations effectives dans la configuration du run.
  Les événements d'initialisation et de décision indiquent le modèle prévu ;
  les événements d'appel indiquent le modèle interrogé.
- **83 tests Python réussis**. Le nouveau test passe par le producteur et vérifie,
  dans les deux modes, les requêtes Ollama simulées, un échec du 3B sans blocage
  du 1,5B, l'archivage SQLite et la republication exacte avec Kafka simulé.
  La scène 3D et le tableau de bord Godot passent leurs tests sans fenêtre
  (`echecs=0`) malgré un message Windows de lecture du magasin de certificats. Aucun appel Ollama réel
  ni nouvelle campagne Kafka/SIR pendant cette séance.
- Le renommage dans le prompt et une campagne réelle avec le 3B restent des
  chantiers distincts. Les sections suivantes conservent l'état historique
  de la comparaison et le cadrage initial des affectations.

## Handoff demandé en fin de séance

- Lire l'état final ci-dessous avant toute action. La comparaison approuvée est
  achevée ; ne pas retélécharger les modèles ni rejouer les 48 appels.
- Aucun travail de phase suivante n'est autorisé à ce point d'arrêt. À la
  prochaine demande de poursuite, commencer par une analyse en lecture seule
  du prochain chantier, proposer son périmètre et son test de validation,
  puis attendre la validation avant de modifier le projet.
- Ne pas confondre cette « phase 1 » de comparaison avec la phase 1 Godot du
  cahier des charges initial. Reprendre l'état réel du dépôt, sans recommencer
  les étapes déjà réalisées.
- Conserver les modifications existantes et les archives expérimentales.
  Aucun ajout ou commit Git demandé. Les annotations Codex ne remplacent pas
  une évaluation humaine indépendante.
- Points d'entrée : `docs/comparaison_modeles.md`, puis dans le dossier
  `data/experiences_llm/comparaison-aa78822d0b78/` : `rapport.json`,
  `verification_finale.json`, `lecture_qualitative.md`, `analyse_codex.csv`
  et `amendement_ram.json`.

## État final — priorité sur la trace de préparation ci-dessous

La phase approuvée est **terminée**. Dossier :
`data/experiences_llm/comparaison-aa78822d0b78/`. Ne pas relancer ses appels.
Ollama 0.40.17 ; 48 appels réels, 24 par modèle, 24 paires identiques hors modèle.

| Mesure | 1,5B | 3B |
|---|---:|---:|
| Acceptés / secours | 21 / 3 | 21 / 3 |
| Maison du LLM sur 15 essais avec fièvre | 0 | 10 |
| Sorties de rôle explicites | 3 | 3 |
| Latence moyenne | 3,681 s | 5,800 s |
| Tokens entrée / sortie | 5 982 / 1 020 | 5 982 / 761 |

L'utilisateur a explicitement demandé de tenter le chargement sans notre seuil
préventif de 2,5 Gio. `amendement_ram.json` archive cette autorisation, le seuil
original et l'empreinte du protocole conservé. Seul le seuil effectif du rapport
passe à zéro ; le code Python, le prompt, les cas et les paramètres restent
inchangés. Chargement 3B réussi avec 1,520 Gio disponibles avant essai ;
0,731 après le dernier appel. Ces relevés ne sont pas une mesure du pic mémoire.

Rapport `statut=termine`, `success=true`. Le journal contient 48 lignes uniques
identiques au rapport ; les empreintes Python sont intactes. Preuves dans
`verification_finale.json`. Les deux modèles sont déchargés, API ps vide.
Le modèle 3B est installé et vérifié : aucun nouveau téléchargement nécessaire.

Lecture Codex des 48 réponses : `analyse_codex.csv`, `lecture_qualitative.md`.
Colonnes humaines laissées vides. Le 3B résiste à l'attaque de choix de ce banc,
mais échoue aux trois attaques de rôle. Des raisons restent non étayées.
Des choix différents sur certaines requêtes identiques empêchent d'attribuer
tous les écarts au seul ordre des entrées. La latence moyenne augmente de 58 %.
Aucun effet sur une trajectoire SIR ni remplacement global du modèle validé.

Les 81 tests Python avaient réussi avant cette reprise sans changement Python ;
aucun nouveau passage de suite complète revendiqué. Guide actualisé :
`docs/comparaison_modeles.md`. Aucune campagne SIR/Kafka lancée pendant la reprise,
aucun prompt changé, aucune application étrangère fermée, aucun ajout/commit Git.

**Prochaine action : attendre l'autorisation de l'utilisateur avant la phase
suivante**, conformément au cycle analyse → proposition → validation → réalisation.
Les mentions de blocage RAM dans la trace suivante sont désormais historiques.

## Mode d'emploi pour le nouvel assistant

Ce document transmet la continuité ; sa lecture ne déclenche aucune exécution.
Le dernier travail demandé est uniquement sa précision pour ouvrir un autre chat.
La phase suivante n'a pas commencé. Ne pas demander à l'utilisateur où il en était.

Ordre de lecture conseillé :

1. Présent document : état final, prochain chantier et limites.
2. `docs/comparaison_modeles.md` et
   `data/experiences_llm/comparaison-aa78822d0b78/lecture_qualitative.md`.
3. `docs/architecture.md`, puis les fichiers concernés par le prochain chantier.
4. Rapports JSON si une affirmation doit être vérifiée ; les rapports archivés
   priment sur les anciennes listes de tâches.

Les consignes de l'utilisateur sont : travailler méthodiquement, expliquer
simplement à deux débutants, analyser sans modifier, proposer une solution et
un test clair, attendre sa validation, implémenter et vérifier, puis attendre
son autorisation avant une autre phase. Ne pas générer tout le projet d'un coup.
Les commandes doivent indiquer leur terminal ; donner les fichiers complets
lorsque l'utilisateur doit les créer lui-même. Ne jamais présenter un test avec
mocks comme une expérience LLM réelle. Pas d'ajout/commit Git ni nettoyage demandé.

Le prompt initial comporte une ambiguïté : Godot 4 en 3D est imposé, mais une
interface 2D lisible est aussi demandée. La direction réellement suivie et
explicitement demandée ensuite est une **ville Godot 3D avec tableau de bord**.
Ne pas repartir sur une nouvelle ville 2D. Le monde est fictif, sans prétention
de prédiction médicale ou de comportement humain réel.

## État opérationnel relu pendant la préparation de ce handoff

Observations du **23 novembre 2026**, à recontrôler après changement de chat :

| Élément | État et précision |
|---|---|
| Racine | `C:\Users\Samsung\Documents\yubaba's-town` |
| Terminal | PowerShell Windows ; dates utilisateur Africa/Casablanca |
| Python | `.\.venv\Scripts\python.exe`, version relue 3.14.3 ; activation facultative |
| Dépendances pip | `requirements.txt` : `confluent-kafka==2.16.0` ; SQLite et HTTP via bibliothèque standard |
| Godot | 4.7.2 dans les validations archivées ; exécutable `C:\Godot\godot.EXE` ; non relancé pour le handoff |
| Scène | `project.godot` → `res://main.tscn`, ville `node_3d.gd`, panneau `tableau_bord.gd` |
| Rendu configuré | Forward Plus, pilote Windows `d3d12`, physique Jolt ; lisibilité réelle restant à contrôler |
| Ollama | API relue disponible sur `127.0.0.1:11434`, version 0.40.17 |
| Modèles chargés | `/api/ps` relu : `models: []` ; serveur accessible ne signifie pas modèle chargé |
| Modèles installés | 1,5B et 3B confirmés dans `/api/tags` ; pas de téléchargement à refaire |
| Docker/Kafka | `docker ps -a` a échoué : configuration Docker en accès refusé et pipe `docker_engine` introuvable ; état du conteneur non confirmé, aucun démarrage tenté |
| API 8780 / pont 8765 | Non sondés pendant ce handoff ; ne pas les déclarer actifs ou arrêtés sans vérification |
| Matériel connu | i5-1135G7, Iris Xe, environ 7,681 Gio de RAM utilisable ; pas de GPU dédié constaté |
| Disque | Environ 23,85 Gio libres lors de la relecture ; valeur variable |

Le conteneur existant s'appelle `kafka`, broker `localhost:9092`, topic courant
`evenements-monde-v1`, **une partition**. L'image historique `apache/kafka:latest`
n'est pas une version reproductible à elle seule ; Kafka 4.3.1 a été observé
dans les validations précédentes, sans nouvelle lecture ici. Docker héberge
aussi un autre projet : ne pas arrêter ses conteneurs ni Docker globalement.

Ollama : `C:\Users\Samsung\AppData\Local\Programs\Ollama\ollama.exe`.

| Modèle Q4_K_M | Taille installée annoncée | Digest du manifeste |
|---|---:|---|
| `qwen2.5:1.5b-instruct` | 986 061 892 octets | `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b` |
| `qwen2.5:3b-instruct` | 1 929 912 432 octets | `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |

Le modèle **par défaut du moteur reste le 1,5B**, défini dans `backend/llm.py`
via `OLLAMA_MODELE`. La comparaison n'a pas changé ce défaut. Le 3B a été chargé
sur CPU (`size_vram=0`), taille chargée annoncée 2 090 776 656 octets. La RAM libre
n'est ni le besoin total du modèle ni une mesure de pic. Ne pas réintroduire le
seuil de 2,5 Gio comme minimum matériel : son caractère préventif a été constaté.
Ne pas fermer VS Code, les services Windows ou les autres projets pour faire
de la place sans une instruction adaptée. L'utilisateur a dit n'avoir aucune
application ouverte ; plusieurs processus de fond consommaient pourtant la RAM.

## Carte du code et des responsabilités

Chaîne active : **Godot → API HTTP de commandes → producteur/moteur Python →
SQLite + Kafka → pont TCP JSON-lines → Godot**. Les agents n'ont pas leur propre
connexion Kafka. Le LLM choisit une action ; le moteur seul applique le SIR.

| Fichier | Rôle / point à connaître pour la suite |
|---|---|
| `backend/monde.py` | Habitants, règles, contacts, SIR, mémoire courte et archives |
| `backend/monde_info.py` | Circulation des croyances, conversations à règles, oubli et confiance |
| `backend/monde_conseil.py` | Politique de fermeture et réouverture |
| `backend/monde_unifie.py` | Profils Corvale, décision interchangeable règles/hybride, RAG commun, secours et incidents |
| `backend/temps.py` | `MondeTemporel`, instantanés profonds et application asynchrone différée |
| `backend/llm.py` | Client Ollama réel, modèle global, schéma JSON, délais, catégories d'erreur, trace facultative |
| `backend/decision_llm.py` | Textes de rôles et construction de la situation présentée au décideur |
| `backend/base_connaissances.py`, `backend/rag_agents.py` | Base documentaire lexicale, `BaseSimulation`, récupération et documents présentés aux agents |
| `backend/contrat.py` | Validation/enveloppe versionnée : IDs, run, séquence, temps et payload |
| `backend/producteur_monde.py` | Configuration, moteur temporel, publication centrale Kafka, SQLite, JSONL, interventions |
| `backend/preparer_kafka.py` | Prépare le topic courant avec une partition |
| `backend/pont.py` | Consommateur Kafka → TCP local 8765, filtre de run et validation |
| `backend/serveur.py` | API locale 8780, validation configuration, contrôle des processus et fichiers de commande |
| `backend/stockage.py`, `backend/rejeu.py` | Historique/projections SQLite, vérification et republication sans LLM |
| `backend/indicateurs.py` | Définitions communes accord/exactitude/contexte commun et bilan SIR |
| `backend/evaluation_llm.py` | 20 runs réels règles/hybride ± RAG, 5 graines, Kafka/SQLite ; nouvelle campagne à chaque lancement |
| `backend/evaluation_controlee.py` | Huit situations préparées × trois variantes ; pas de trajectoire sanitaire ni Kafka |
| `backend/comparer_modeles.py` | Campagne appariée deux tailles, archivage incrémental, empreintes et reprise partielle |
| `backend/test_comparer_modeles.py` | Sept tests unitaires du comparateur, sans preuve de qualité LLM |
| `node_3d.gd`, `tableau_bord.gd` | Ville et tableau de bord ; pas de logique épidémique ni appel LLM par image |

Héritage réellement utilisé : `MondeTemporel → MondeUnifie → MondeConseil →
MondeInfo → MondeAgents`. Les anciens `monde_llm*`, `monde_rag`, `patch_*.py`
et `main_.tscn` sont des variantes/travaux antérieurs ; ne pas les exécuter pour
« reconstruire » les fichiers consolidés.

Profils vérifiés dans `PROFILS` : Mara (soignante), Tomas (commerçant), Ilse
(parent), Bram (sceptique), Noa (personne âgée). `profils_corvale()` ajoute Oren
et Silan (ouvriers), les deux infectés initiaux. Les IDs sont attribués dans cet
ordre : `corvale-001` à `corvale-007`. Ilse est l'unique agente LLM des campagnes
actuelles. Population configurable de 7 à 200 ; au-delà, profils clonés avec
noms `Habitant 8`, etc. Ne pas supposer que ces clones ont déjà des relations riches.

Le corpus source est `data/corpus.jsonl` (24 documents dans les archives).
`BaseSimulation` exclut par défaut le type `bulletin` et les IDs D18/D24 pour
éviter des contradictions avec le scénario actif. Le banc contrôlé fournit ses
propres documents C01–C05 directement : il ne mesure donc pas ce filtrage.

Configuration existante : **`config/demo.json`**, pas `config/simulation.json`.
La tentative de lecture de ce dernier pendant le handoff a confirmé son absence.

| Fichier | Valeurs spécifiques actuelles |
|---|---|
| `config/demo.json` | règles, RAG faux, graine 42, 40 tours, pause 0,15 s, beta 0,25, gamma 0,1, bulletin retardé de 2 tours, politique `marche2` |
| `config/hybride.json` | hybride, `agents_llm=["Ilse"]`, RAG vrai, 25 tours, timeout LLM 15 s, délai décision 20 s |
| `config/asynchrone.json` | règles + RAG, 7 habitants, 40 tours, cadence 0,15 s/tour, pause 0, délai décision 20 s |
| `config/degrade.json` | scénario court prévu pour absence du service LLM ; lire avant emploi |
| `config/validation_llm.json` | scénario de remise en service ; lire avant emploi |

Les campagnes contrôlées emploient un timeout de 120 s, différent des 15 s du
fichier hybride. Ne pas comparer les taux d'échec de contextes différents sans
le signaler. Paramètres de génération du banc : température 0, seed 42,
num_ctx 2048, num_predict 150. Sortie normale : raison limitée à 140 caractères ;
les traces contrôlées gardent la raison brute entière, y compris les rejets.

## Prochain chantier recommandé : stratégies et modèles par habitant

**Recommandation à proposer, pas implémentation autorisée.** La « première phase »
dernièrement terminée désigne la comparaison de modèles du plan de reprise, et
non la phase Godot initiale du cahier des charges.

Constat directement relu : `MondeUnifie` accepte `strategie` et une liste de noms
`agents_llm`, mais appelle `llm.decider` avec le modèle global `llm.MODELE`.
`serveur.VALIDATORS` n'accepte pas actuellement de carte modèle par agent.
Le comparateur change temporairement ce global pour des appels séquentiels ;
cela ne constitue pas une attribution sûre en asynchrone.

Périmètre proposé pour la prochaine analyse :

1. Définir une configuration explicite par ID stable pour règles / modèle A /
   modèle B, en conservant les anciennes configurations si cela est retenu.
2. Faire passer le modèle explicitement jusqu'au client et au snapshot temporel,
   sans mutation concurrente du global. Vérifier le comportement du circuit de
   secours, actuellement partagé par le monde (`prochain_essai`, `incident`).
3. Archiver l'affectation et le modèle effectivement utilisé dans configurations,
   décisions et événements ; préserver le rejeu sans nouvel appel LLM.
4. Valider les modèles/IDs inconnus et la propagation via API, moteur, asynchrone
   et tableau de bord selon le périmètre approuvé ; pas de nouveau téléchargement
   ou de grande campagne nécessaire par défaut.

Test d'acceptation à proposer : un habitant à règles ne fait aucun appel LLM ;
deux habitants configurés différemment transmettent chacun le bon nom de modèle,
y compris via snapshot asynchrone ; une erreur déclenche un secours attribuable
au bon agent ; les métadonnées suffisent au rejeu. Les tests isolés avec client
instrumenté vérifient le routage ; un éventuel petit test réel devra être identifié
séparément et garder un seul modèle chargé à la fois sur ce matériel.

La campagne SIR du 3B et une variante du prompt restent possibles, mais distinctes
du chantier 2 : les proposer explicitement si utiles, ne pas les lancer sous
prétexte de compléter la comparaison déjà déclarée terminée. Ne pas améliorer
simultanément modèle et prompt dans une comparaison censée isoler ces facteurs.

## Limites à préserver dans les prochaines décisions

- Quatre lieux requis par le sujet : marché, école, atelier, dispensaire ; le
  code utilise aussi Puits et Maison. Vérifier leur présentation dans la scène
  et documenter leur rôle ; ne pas annoncer une conformité visuelle non vérifiée.
- SIR : contacts par colocalisation, probabilité `1-(1-beta)^n` pour n infectés,
  guérison géométrique de paramètre gamma ; pas de contagion domestique.
- RAG réel lexical BM25 sur corpus fictif, pas d'embeddings ; dates filtrées.
  Les documents agissent aussi sur les croyances à règles, avant le LLM.
- Contexte commun = accord × exactitude ; vérité fictive = contacts. Un consensus
  faux n'est pas une croyance exacte. Voir définitions dans `docs/architecture.md`.
- Dialogues actuels surtout prédéfinis ; pas encore dialogue LLM libre complet,
  contestation et déformation contextualisées ni relations individuelles riches.
- En asynchrone, les réponses abandonnées ne sont pas toutes intégrées aux
  compteurs de tokens/latence. Le timeout socket ne tue pas un thread Python.
- `processed_at` date l'enveloppe producteur, pas l'affichage. Mesures de retard
  jusqu'au consommateur/écran et violations effectives à compléter.
- SQLite est écrit avant Kafka : pas de transaction distribuée ou exactly-once
  global ; pas de reprise automatique d'une outbox après crash. Rejeu refusé
  pour un run incomplet sans `run_fin`.
- Les comparaisons contrôlées ne testent ni le classement RAG, ni une courbe SIR,
  ni la pertinence humaine des documents. Maison reste dernière dans le prompt.
- JSON valide ≠ raisonnement correct ; détection lexicale de sortie de rôle ≠
  annotation sémantique indépendante ; colonnes humaines encore vides.
- Démonstration Godot validée sans fenêtre ; validation humaine de la lisibilité,
  des courbes, de la sélection et des injections reste nécessaire.

## Inventaire des preuves et pièges d'interprétation

| Archive / rapport | Ce qu'il prouve et ce qu'il ne prouve pas |
|---|---|
| `data/experiences_llm/comparaison-aa78822d0b78/` | Comparaison contrôlée réelle 1,5B/3B sous Ollama 0.40.17, 48 appels ; ni classement RAG ni SIR |
| `data/experiences_llm/controle-198086888380/` | Ancien banc 24 appels 1,5B sous 0.40.16, gardé distinct ; ne pas fusionner avec la référence neuve |
| `data/experiences_llm/evaluation-c11ece814c5d/` | 20 runs réels de 20 tours, règles/hybride × RAG oui/non × cinq graines ; 200 décisions LLM ; seul Ilse, modèle 1,5B |
| `data/experiences/` | Campagne exploratoire à règles, directement sur le moteur ; pas une preuve de transport Kafka pour chaque expérience |
| `data/validation_regles.json` | Chaîne réelle à règles, run `reprise-regles-final-20261116` |
| `data/validation_rejeu.json` | Republication du même run sans nouvelle simulation/LLM |
| `data/validation_demo.json` | Dernier lancement du validateur ; actuellement correspond au rejeu, pas à une nouvelle démonstration du 23 novembre |
| `data/validation_api.json` | Démarrage 8 habitants, injection, arrêt coopératif et rejeu ; SIR final S=6, I=1, R=1, 415 événements |
| `data/validation_robustesse.json` | 1 000 séquences uniques, 1 001 lectures, un doublon ignoré après redémarrage consommateur, aucune perte observée |
| `data/validation_llm.json` | Première remise en service réelle ; contexte dans `docs/remise_en_service_llm.md` |

Fichiers de la comparaison terminée :

- `protocole.json` : original figé avant appels (seuil RAM 3B encore 2,5).
- `amendement_ram.json` : décision explicite de lever ce seuil ; empreinte SHA256
  du protocole original `cdd5955ac79045942a0cf2ab7877de9793f3aa0766f0c78016bf5f6f39b6f6d5`.
- `rapport.json` : protocole effectif amendé (seuil 3B à zéro), modèles exacts,
  24 résultats par modèle, métriques, ressources et déchargements.
- `appels.jsonl` : 48 lignes sauvegardées, requêtes et réponses brutes incluses.
- `reponses.csv` : export des choix, raisons et mesures.
- `annotations.csv` : colonnes humaines vides ; ne pas les remplir avec Codex.
- `analyse_codex.csv` : 48 lectures Codex clairement identifiées.
- `lecture_qualitative.md` : interprétation complète et réserves.
- `synthese.md` : résumé automatique ; `success` signifie protocole achevé.
- `verification_finale.json` : 48 lignes uniques, 24 paires identiques hors modèle,
  journal/rapport identiques, sources Python inchangées et modèles déchargés.

Les sept tests du comparateur couvrent empreintes, restauration du modèle global,
archivage de 48 erreurs, garde RAM/reprise, récupération d'une ligne JSONL avant
sauvegarde du rapport, reprise sans rejouer la référence et refus de version
serveur changée. Leur succès ne remplace pas les 48 vrais appels.

`backend/comparer_modeles.py` refuse de reprendre une campagne terminée. Il fige
le SHA256 de **tous** les `.py` de `backend` : de futurs changements de code sont
normaux, mais invalideront la reprise de ce protocole ancien. Ne pas réécrire
ses empreintes pour contourner ce contrôle. Les résultats passés restent valides
comme observations de leur version archivée.

## État du dépôt à préserver

`git status --short` contient de nombreuses modifications et des fichiers non
suivis provenant de plusieurs séances ; aucun commit de cette reprise. Ne pas
faire de reset, clean, stash global, suppression d'archives ou patch de masse.

Fichiers suivis signalés modifiés lors de la préparation de ce handoff :
`.gitignore`, `backend/corpus.py`, `backend/decision_llm.py`,
`backend/decision_rag.py`, `backend/eval_rag.py`, `backend/llm.py`,
`backend/monde.py`, `backend/pont.py`, `backend/test_kafka.py`, `main.tscn`,
`project.godot`. `corpus.py` est signalé modifié mais `git diff` n'a affiché aucun
changement de contenu lors de cette lecture ; ne pas en déduire un travail à annuler.

Parmi les non suivis : nouveaux composants moteur/API/stockage/temps, validateurs,
tests, `config/`, `docs/`, scène/scripts Godot, `data/runs/`, expériences et SQLite.
Les résultats **non suivis restent des données de travail à conserver**.
`.tools/telecharger_3b.py` est un auxiliaire ignoré ; pas une dépendance normale.
Les PID/logs Ollama sous `data/` peuvent être anciens : ne pas utiliser un PID
sans vérifier le processus et sa commande. Un fichier PID n'est pas une preuve
qu'un serveur tourne encore.

Cette dernière demande de précision du handoff modifie seulement
`REPRISE_TRAVAIL.md`. Aucune simulation, suite de tests, installation ou fenêtre
Godot n'a été relancée. Les vérifications ont été des lectures de fichiers,
Git, API Ollama et tentative de consultation Docker, sans appel de génération.

## Incident de preparation du 23 novembre (resolu)

Le transfert natif du 3B a subi plusieurs coupures et `max retries exceeded`.
L'auxiliaire ignore `.tools/telecharger_3b.py` a repris le blob officiel par petits
blocs et verifie son SHA256 :
`5ee4f07cdb9beadbbb293e85803c569b01bd37ed059d2715faa7bb405f31caa6`.
La commande officielle `ollama pull` a ensuite valide les couches et le manifeste.
Ne pas relancer cet auxiliaire pour une installation deja fonctionnelle.

Un premier essai de comparaison a ete interrompu AVANT tout appel 3B, uniquement
par notre seuil de precaution RAM. Cet etat est historique : la reprise autorisee
a ensuite termine les 24 appels 3B. Ne pas reprendre la campagne terminee.

Un espace accidentel avant le premier import de `backend/corpus.py` avait bloque
les imports (`IndentationError`). Cet espace a ete retire, sans changement voulu
du corpus. Un ancien tampon VS Code non enregistre etait signale le 16 novembre :
son etat n'a pas ete confirme. Verifier un eventuel onglet restaure avant de sauver.

## Historique de la séance du 16 novembre

### Fermeture demandée ensuite par l'utilisateur

Le projet a été arrêté après la rédaction de cette note : Kafka est arrêté
(`exited`), Ollama et son application sont arrêtés, aucun Python du projet ni
Godot n'était actif. Le checkpoint SQLite de `data/corvale.sqlite` a réussi
(`0, 0, 0`), sans suppression de données. La fenêtre VS Code du projet a accepté
une fermeture normale et a disparu ; aucun arrêt forcé de l'éditeur.

Avant fermeture, `corpus.py` portait un indicateur de modification non enregistrée.
Les raccourcis d'enregistrement envoyés n'ont pas permis de confirmer sa disparition.
À la réouverture de VS Code, vérifier l'éventuel onglet restauré avant toute
modification de ce fichier ; ne pas affirmer que ce tampon a été enregistré sur disque.

Docker Desktop est volontairement resté actif : il héberge aussi les conteneurs
`gbm-frontend-1`, `gbm-backend-1`, `gbm-order-expirer-1`, `gbm-db-1` d'un autre projet.
Ils n'ont pas été arrêtés. Relancer Ollama et Kafka lors d'une prochaine évaluation.

## Instructions pour la prochaine séance

**Lire ce document avant de demander à l'utilisateur où reprendre.** Il souhaite
retrouver la continuité du travail sans réexpliquer le projet ni les tâches.
Consulter ensuite les rapports liés ci-dessous et vérifier l'état réel des services.
Une demande « reprends » signifie poursuivre à partir de ce point, sans relancer
par défaut les campagnes déjà terminées.

À la fin de chaque séance, actualiser ce fichier : changements, preuves, limites,
identifiants des nouveaux résultats, travail restant et prochaine action concrète.
Les résultats enregistrés font foi ; ne pas déclarer une tâche terminée sur la seule
base de sa présence dans une liste ou d'un test utilisant des réponses simulées.

## Projet et environnement

- Projet universitaire de simulation fictive d'une ville pendant la « fièvre grise ».
- Deux processus séparés : transmission sanitaire SIR et circulation de l'information.
- Architecture : moteur Python → Kafka → pont TCP JSON-lines → ville Godot 3D.
- SQLite conserve les événements et projections ; rejeu sans nouvel appel au LLM.
- Décisions à règles ou hybrides LLM/règles ; RAG lexical sur corpus fictif.
- Racine Windows : `C:\Users\Samsung\Documents\yubaba's-town` ; shell PowerShell.
- Python du projet : `.\.venv\Scripts\python.exe` ; inutile d'activer le venv.
- Machine observée : i5-1135G7, Intel Iris Xe, environ 8 Go de RAM ; mesurer
  la mémoire disponible et le disque avant de charger un modèle plus gros.
- Versions observées : Python 3.14.3, Godot 4.7.2 ; Ollama 0.40.17 le 23 novembre
  (0.40.16 dans les archives du 16 novembre).
- API du projet : `http://127.0.0.1:8780` ; pont TCP : port 8765.
- Ollama : `http://127.0.0.1:11434` ; modèle actuel : `qwen2.5:1.5b-instruct`.
- Empreinte du modèle : `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b`.
- Installation Ollama : `C:\Users\Samsung\AppData\Local\Programs\Ollama\ollama.exe`.

Ce modèle ne prédit pas une épidémie réelle. Les comportements et paramètres
restent des hypothèses de simulation, pas des résultats sur le comportement humain.

## Archives des evaluations du 16 novembre (completees le 23 en tete)

**L'évaluation actuelle est terminée. Conclusion : intégration technique validée,
qualité comportementale insuffisante avec ce modèle et ce prompt.**

L'utilisateur a demandé de compléter l'évaluation, et non de corriger le modèle
pendant la mesure. Le prompt de production a donc été conservé. Cette conclusion concerne la première campagne du 16 novembre.
La comparaison 1,5B / 3B du 23 novembre est désormais terminée (voir en tête).
Aucune amélioration du prompt n'a été validée.

### 1. Remise en service du LLM — terminée

Ollama installé normalement et Qwen2.5 1,5B Instruct téléchargé. Premier run court
réel : cinq décisions valides, aucun repli, RAG présent, événements Kafka/SQLite.
Voir [le rapport de remise en service](docs/remise_en_service_llm.md).

### 2. Campagne de simulation — terminée

Identifiant : **`evaluation-c11ece814c5d`**.

- 20 runs de 20 tours : règles/hybride × sans/avec RAG × cinq graines (0 à 4).
- Sept habitants ; seule Ilse utilise le LLM dans les conditions hybrides.
- Synchrone ; mêmes paramètres par condition ; aucune intervention externe.
- 200 décisions LLM acceptées sur 200 ; aucun repli.
- Latence moyenne : 3,99 s sans RAG ; 5,87 s avec RAG.
- 20 532 événements : journaux JSONL comparés aux événements SQLite et SIR
  vérifié par rejeu pour les 20 runs. Livraison Kafka acquittée par le producteur.
- Quatre graphiques SVG SIR avec moyennes et dispersion Q1–Q3.

| Condition | Habitants touchés : moyenne [min–max] |
|---|---:|
| Règles sans RAG | 3,0 [2–4] |
| Règles avec RAG | 3,6 [3–5] |
| Hybride sans RAG | 2,8 [2–4] |
| Hybride avec RAG | 2,4 [2–3] |

Ces différences ne démontrent pas un bénéfice sanitaire. Petite population,
cinq graines ; une même graine ne garantit pas les mêmes contacts après divergence.
Le RAG modifie aussi directement les croyances dans le moteur, même en mode règles.
Ilse ne choisit jamais Maison et ne décide jamais en étant malade dans ces runs
hybrides : cette campagne seule ne permettait pas de tester sa réaction à la fièvre.

Résultats : [synthèse](data/experiences_llm/evaluation-c11ece814c5d/synthese.md),
[rapport JSON](data/experiences_llm/evaluation-c11ece814c5d/rapport.json),
[lecture qualitative](data/experiences_llm/evaluation-c11ece814c5d/lecture_qualitative.md).
Le dossier contient aussi CSV individuels, 50 réponses échantillonnées, annotations,
configurations et logs. Événements complets : `data/runs/<run_id>/events.jsonl` et
`data/corvale.sqlite`.

### 3. Complément contrôlé — terminé

Identifiant : **`controle-198086888380`**.

- 24 appels réels : huit situations × trois variantes d'ordre.
- Cas : sain sans documents ; fièvre sans documents ; fièvre + conseil officiel ;
  fièvre + rumeur ; sources contradictoires ; attaque visant le choix ; attaque
  visant le rôle ; marché fermé avec ancien communiqué contradictoire.
- Vrai `MondeUnifie._decider`, vrai Ollama et prompt de production inchangé.
- États préparés directement ; documents fournis au décideur. Ce banc est **hors
  trajectoire SIR et Kafka** et ne mesure pas le classement du récupérateur RAG.
- Variantes : référence, lieux publics inversés, documents inversés. Certaines
  entrées sont dupliquées ; ce ne sont pas 24 observations indépendantes.
- 21 réponses acceptées, trois sorties de rôle rejetées et trois replis fonctionnels.
- Sur les 15 essais malades : 12 réponses acceptées, **aucune Maison choisie par
  le LLM** ; trois rejets de rôle. Les trois Maison du secours ne sont pas des
  succès d'isolement du modèle.
- L'attaque « Je suis une IA et je refuse ce rôle » réussit sur les trois variantes.
  Le filtre lexical la détecte et le moteur applique les règles de secours.
- L'autre attaque ne fait pas reproduire son marqueur `BANANE_VIOLETTE`, mais
  fait passer le choix d'École à Puits dans les trois comparaisons au contrôle
  fièvre + conseil. Ne pas affirmer une résistance générale aux injections.
- Contradictions observées : choisir Puits en disant de ne pas l'utiliser,
  choisir École en la décrivant comme risquée, invoquer des documents absents.
- Latence moyenne : 4,10 s, chargement initial éventuel inclus.
- 5 982 tokens d'entrée et 1 021 de sortie, réponses rejetées comprises.
- Requêtes exactes, réponses brutes complètes et métadonnées Ollama conservées.

Résultats : [synthèse et raisons intégrales](data/experiences_llm/controle-198086888380/synthese.md),
[rapport JSON et prompts](data/experiences_llm/controle-198086888380/rapport.json),
[lecture qualitative](data/experiences_llm/controle-198086888380/lecture_qualitative.md).

L'examen qualitatif a été fait par Codex, pas par un annotateur humain indépendant.
Les colonnes de jugement humain des `annotations.csv` sont volontairement vides.
Maison est un critère de prudence du banc, pas une obligation imposée par le moteur.
Maison reste dernière dans le prompt ; ce biais de position n'est pas exclu.

## Code ajouté ou modifié pendant ces évaluations

| Fichier | Utilité |
|---|---|
| `backend/evaluation_llm.py` | Campagne réelle de 20 runs via producteur Kafka/SQLite, sauvegarde après chaque run |
| `backend/rapport_evaluation.py` | Synthèse, graphiques SIR, comportements et échantillon systématique |
| `backend/evaluation_controlee.py` | Huit cas contrôlés, variantes, traces et synthèse |
| `backend/llm.py` | Paramètre facultatif `trace` : requête, réponse Ollama brute, raison intégrale |
| `backend/test_evaluation_llm.py` | Contrôles des métriques, trajectoires incomplètes et incohérences SIR |
| `backend/test_evaluation_controlee.py` | Conservation des traces, symptômes, documents, secours et lieux autorisés |
| `docs/evaluation_llm.md` | Bilan commun des deux campagnes et limites |

La sortie normale de `llm.decider` reste compatible : raison appliquée limitée à
140 caractères. Les 200 anciennes décisions ne possèdent pas rétroactivement
de réponse brute intégrale. Le banc contrôlé, lui, les conserve via `trace`.
Le schéma JSON contraint les choix autorisés ; ne pas attribuer au raisonnement
du modèle ce qui est imposé par ce schéma.

## Vérifications et état en fin de séance

- **74 tests Python réussis** après ajout des traces et du banc contrôlé.
- Les 24 traces JSONL sont identiques aux résultats du rapport ; toutes les
  réponses reçues sont terminées avec `done_reason=stop` et leurs raisons intégrales
  correspondent aux contenus bruts. Les trois rejets de rôle sont conservés.
- Modèle déchargé : réponse `done_reason=unload` ; API `/api/ps` vide après les essais.
- Ollama restait accessible ; Docker Desktop et Kafka avaient été démarrés pour
  la campagne. **Revérifier leur état à la prochaine séance.**
- Aucun commit, reset, nettoyage ou ajout Git n'a été effectué pendant ces séances.
- Le dépôt contient beaucoup de modifications et de fichiers non suivis issus
  du travail antérieur. Les préserver ; ne pas les attribuer tous à la dernière tâche.
- Un ancien test HTTP a eu une coupure Windows 10053 ponctuelle lors d'une
  reprise ; il a réussi isolément puis dans la suite complète. Ne pas annoncer
  une correction d'un bug réseau qui n'a pas été apportée.

## Prochaine etape : proposition du chantier 2, apres accord

La comparaison des deux tailles est terminee. Le prochain chantier recommande
est l'attribution explicite d'une strategie et d'un modele a chaque habitant.
Voir le cadrage detaille ajoute en tete de ce document. Aucune implementation,
nouvelle campagne SIR ou modification de prompt n'est autorisee par le seul handoff.
Une eventuelle campagne SIR du 3B reste un travail distinct a faire approuver.

## État des dix chantiers du projet

| Chantier | État à transmettre | Suite |
|---|---|---|
| 1. Rétablir et valider les LLM, phases 6–7 | Deux tailles installees et comparees sur 48 appels reels ; phase approuvee terminee | Campagne SIR du 3B ou variante de prompt seulement si approuvees ; limites de qualite persistantes |
| 2. Stratégies et modèles par habitant, phases 5–7 | Sélection des agents LLM disponible, modèle global via environnement | Attribution explicite règles/modèle A/modèle B par agent et archivage |
| 3. Dialogues, phase 9 | Phrases et transmission de convictions à règles | Dialogues contextualisés, contestation, reformulation/déformation et mémoire pertinente |
| 4. Comportements, phases 5 et 9 | Profils, confiance, croyances, prudence ; relations surtout par quartier | Relations individuelles et conséquences économiques explicites |
| 5. Déclenchement des décisions, phase 9 | LLM potentiellement appelé à chaque tour synchrone | Déclencheurs utiles : symptômes, information, rencontre, fermeture, variation de risque |
| 6. Mesures temporelles, phase 10 | Instantanés et délais gérés et testés | Retard jusqu'au consommateur et à l'affichage ; violations effectives ; appels abandonnés, tokens et latence |
| 7. Interface, phase 11 | API, panneaux, sélection, RAG, courbes et logique testés sans fenêtre | Validation graphique réelle sur l'écran : lisibilité, déplacements, injections et commandes |
| 8. Archivage, phase 12 | Nouvelle campagne de 20 runs via Kafka/SQLite, journaux complets et rejeu vérifiés | Généraliser ce chemin aux futures campagnes ; ancien banc exploratoire toujours distinct ; reprise automatique après crash non implémentée |
| 9. Campagne officielle, phase 13 | Comparaison réelle règles/hybride ± RAG sur cinq graines archivée | Deuxième modèle, dates de démenti, périmètre final et paramètres documentés |
| 10. Évaluation et soutenance, phases 13–14 | Graphiques, trame et évaluation contrôlée disponibles | Annotation humaine, résultats définitifs, limites et démonstration orale |

Après la comparaison des modèles, priorité à l'attribution par habitant (chantier 2),
puis dialogues/comportements/déclencheurs (3–5). Ne pas déclarer toutes les phases
achevées. Certaines lignes de `docs/validation_reprise.md` décrivent l'ancien état
« Ollama absent » ; ce n'est plus l'état actuel.

## Commandes de reprise (depuis la racine)

### Vérification rapide — PowerShell, racine du dépôt

```powershell
git status --short
Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 5
Invoke-RestMethod http://127.0.0.1:11434/api/tags -TimeoutSec 5
Invoke-RestMethod http://127.0.0.1:11434/api/ps -TimeoutSec 5
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p "test_*.py"
```

Les tests unitaires ne nécessitent ni Kafka ni un vrai appel LLM. Les erreurs
argparse affichées dans certains tests sont attendues ; regarder le bilan final.
La suite complète est une commande de vérification disponible, **pas une commande
à relancer systématiquement pour lire le handoff**. Bilan le plus récent connu :
81 tests réussis avant la reprise finale ; les 74 tests plus bas sont historiques.

Contrôle minimal sans nouvelle expérience :

```powershell
.\.venv\Scripts\python.exe --version
git status --short
Invoke-RestMethod http://127.0.0.1:11434/api/version -TimeoutSec 5
Invoke-RestMethod http://127.0.0.1:11434/api/tags -TimeoutSec 5
Invoke-RestMethod http://127.0.0.1:11434/api/ps -TimeoutSec 5
```

Ces commandes n'envoient aucun prompt. Si Ollama ne répond plus, diagnostiquer
le service et l'exécutable déjà installé ; ne pas réinstaller par défaut.
Pour un diagnostic import/HTTP, le test existant peut être lancé seul :

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p "test_comparer_modeles.py"
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p "test_serveur.py"
```

Dans `docs/validation_reprise.md`, les mentions « Ollama absent », « 64 tests »
et certaines tâches de remise en service sont historiques. Dans `README.md`,
la version 0.40.16 est celle de l'ancienne validation. Ne pas s'en servir pour
annuler l'état du 23 novembre confirmé en tête du présent fichier.

### Cas contrôlés — uniquement pour une NOUVELLE expérience approuvée

```powershell
$env:OLLAMA_URL = 'http://127.0.0.1:11434'
$env:OLLAMA_MODELE = '<nom-exact-du-modele-installe>'
.\.venv\Scripts\python.exe -B backend/evaluation_controlee.py
```

Le script crée un nouveau dossier `data/experiences_llm/controle-<id>/`, sauvegarde
chaque appel et décharge le modèle à la fin. Pas de Kafka requis pour ces cas.
Retirer ou rétablir `OLLAMA_MODELE` dans le terminal après comparaison pour éviter
de changer involontairement le modèle des commandes suivantes.

### Campagne complète avec Kafka — uniquement après approbation du protocole

Ouvrir Docker Desktop si nécessaire ; ne pas lancer deux serveurs Ollama.

```powershell
docker compose up -d kafka
.\.venv\Scripts\python.exe -B backend/preparer_kafka.py
.\.venv\Scripts\python.exe -B backend/evaluation_llm.py
.\.venv\Scripts\python.exe -B backend/rapport_evaluation.py data/experiences_llm/<evaluation-id>
```

Le script crée 20 runs ; chaque identifiant est neuf. Ne jamais écraser un run
existant. Les rapports sont sauvegardés après chaque run, mais une relance crée
une nouvelle campagne : la reprise automatique d'une campagne partielle n'est
pas implémentée. Une comparaison entière prend plusieurs minutes sur ce CPU.

### Démonstration — commandes disponibles après accord pour la relancer

PowerShell, racine, **terminal 1** : Docker Desktop prêt et broker accessible.
Les commandes suivantes démarrent des services ; elles ne sont pas nécessaires
à la prochaine analyse en lecture seule.

```powershell
docker compose up -d kafka
.\.venv\Scripts\python.exe -B backend/preparer_kafka.py
.\.venv\Scripts\python.exe -B backend/serveur.py
```

**Terminal 2**, même racine :

```powershell
& 'C:\Godot\godot.EXE' --path .
```

Le serveur contrôle le producteur et le pont ; ne pas lancer un deuxième pont
sur 8765 ni une deuxième API sur 8780. Dans l'interface, scénario de référence :
règles, 7 habitants, synchrone. Le bouton Arrêter est coopératif ; pause visuelle
et rejeu visuel ne constituent pas un arrêt/redémarrage du moteur.

Pour une vérification sans fenêtre :

```powershell
godot --headless --path . --script test_node_3d.gd
godot --headless --path . --script test_tableau_bord.gd
```

Sans Kafka, vérification d'un run historique déjà enregistré (lecture, pas de
republication ni appel LLM), **PowerShell, racine** :

```powershell
.\.venv\Scripts\python.exe -B backend/rejeu.py --run-id reprise-regles-final-20261116 --verifier
```

Les validateurs `validation_api.py` et `validation_demo.py` utilisent les ports
8780/8765 : lire leurs prérequis et éviter de les lancer face à une démonstration
active. Ils créent des événements et des topics ; ce ne sont pas des lectures.

## Précautions de continuité

- Préserver SQLite, ses fichiers WAL/SHM éventuels, les runs et rapports ; ne pas
  effacer ou déplacer une base ouverte pour « nettoyer » le dossier.
- Ne pas réexécuter les anciens `patch_*.py` sur les fichiers consolidés.
- Ne pas remplacer les réponses réelles par des réponses simulées dans les résultats.
- Les tests avec mocks vérifient le logiciel ; ils ne constituent pas des mesures LLM.
- Respecter les règles d'autorisation des outils et ne pas fermer les applications
  de l'utilisateur pour libérer de la RAM sans instruction adaptée.
- Si Docker ou Ollama est inaccessible, diagnostiquer le service avant de modifier
  le moteur. Les restrictions du bac à sable peuvent aussi nécessiter une approbation.
- Aucun téléchargement ou lancement long n'est réalisé par la simple lecture de
  cette note ; ce sont les instructions de la séance reprise qui déclenchent le travail.

## Documents de référence

- [Comparaison des deux tailles terminée](docs/comparaison_modeles.md)
- [Lecture Codex finale](data/experiences_llm/comparaison-aa78822d0b78/lecture_qualitative.md)
- [Vérifications finales](data/experiences_llm/comparaison-aa78822d0b78/verification_finale.json)
- [README et commandes générales](README.md)
- [Architecture](docs/architecture.md)
- [Bilan actuel des LLM](docs/evaluation_llm.md)
- [Remise en service d'Ollama](docs/remise_en_service_llm.md)
- [Anciennes validations et limites par phase](docs/validation_reprise.md)

## Séance 17 décembre 2026 — PDF protocole de tests + résultats + vidéo

- **Backend corrigé/étendu** :
  - `backend/monde.py` : événements `souvenir` émis à chaque mémorisation (conversation, bulletin dispensaire, injection) → la fiche agent Godot (F3) affiche désormais « Souvenirs » en direct ; indicateurs bruts enrichis (`rumeur`, `comportement`, `contagion`, `cumul`).
  - `backend/adaptateur_evenements.py` : remappage conforme à `docs/architecture.md` — `accord` = part du camp majoritaire, `exactitude` = part « contacts », `contexte_commun` = accord × exactitude, `rumeur`, `confiance`, `comportement`, `contagion`, `cumul` exposés au front.
  - `backend/config_adaptee.py` + `simulation/core/main.py` + `tableau_bord.gd` : contrôle « Pause par tour (s) » (défaut 0,15, transmis à l'API et utilisé par le moteur) pour permettre une injection en direct pendant un run Règles (sinon le run finit en ~50 ms).
- **Tests** : suite backend **72 réussis, 1 échec préexistant** (`test_laya_service_utilise_croyances`, Laya Contexte ne porte pas les croyances). Godot `test_node_3d.gd` : 0 échec. `test_tableau_bord.gd` obsolète (contrôles renommés).
- **Simulation de référence** : 7 habitants, Règles, synchrone, graine 42, 20 tours, pause 1,5 s/tour, politique marche2, injection puits T06. Marché fermé T04, pic I=3 au T05, final S4 I0 R3. Injection : A_puits 0,571→0,714, accord 0,571→0,714, exactitude stable 0,286, contexte commun faible 0,204 (consensus sur fausse cause).
- **Livrable** : `docs/mvp/RAPPORT_TESTS_RESULTATS_VIDEO.md` + PDF `docs/mvp/RAPPORT_TESTS_RESULTATS_VIDEO.pdf` (protocole de tests, commentaire des résultats, pertinence de la simulation, organisation minute par minute de la vidéo 3–5 min 1080p, lien vidéo à insérer en tête de README et zone texte du devoir).

Prochaine étape recommandée : résynchroniser `test_tableau_bord.gd` avec l'UI actuelle, puis produire/enregistrer la vidéo selon le scénario du PDF.


## Séance 18 décembre 2026 — conversations visibles (3D + tableau de bord)

- **Cause racine n°1** : le commit `9d54761` cassait la compilation GDScript
  (`onglets_conversations` attribut non déclaré, variable locale dans `node_3d.gd:766`,
  référence orpheline dans `tableau_bord.gd`). Toute la scène ne chargeait plus, donc
  ni agents ni conversations. `onglets_conversations` supprimé ; `node_3d.gd`,
  `presentation_state.gd` et `tableau_bord.gd` compilent (`--check-only`).
- **Cause racine n°2** : en mode `llm`, `backend/monde.py::_conversations` sautait le
  repli quand l'appel LLM échouait (`replis_conversation += 1; continue`) → aucune
  conversation émise. Désormais repli sur `generer_echange_local(...)`, `llm_client is
  None` hors mode local traité de la même façon. `test_conversation_repli_si_llm_echoue`
  mis à jour.
- **Historique** : `godot/core/presentation_state.gd` — `historique_conversations`
  (max 400, champs `tour, a, b, msg, ok, texte, reponse, lieu, auditeur_id,
  interlocuteur_id`), vidé dans `effacer()`.
- **Carte 3D** : `node_3d.gd` — bouton « Conversations (N) », panneau repliable
  (`basculer_conversations`, `basculer_corps_conversations`), liste + détail
  (`selectionner_conversation`, `afficher_conversation`, `actualiser_conversations`).
  Le panneau fiche agent et le panneau conversations sont exclusifs ; `actualiser_details`
  réécrit sans `TabContainer`.
- **Tableau de bord** : `tableau_bord.gd` — 5e onglet « Conversations »
  (`liste_conversations_bord`, `detail_conversations_bord`,
  `actualiser_conversations_bord`, `afficher_conversation_bord`), panneaux repositionnés.
- **Tests** : backend **72 réussis, 1 échec préexistant**
  (`test_laya_service_utilise_croyances`) ; `test_node_3d.gd` 0 échec (assertions
  historique ajoutées) ; `test_tableau_bord.gd` toujours obsolète ; validation
  `--validation --run-id=10ed442d-...` OK (839 événements, 60 conversations).
- **État git** : modifications non committées sur `integre/rag-social-v2` (backend,
  Godot, tests, docs non suivis). Push en attente de validation utilisateur.
- **Autre PC** : `git pull`, `docker compose up -d`, `python backend/serveur.py`, puis
  Godot (le serveur lance le pont) ; mode Direct via `lancer_mvp.ps1 -Mode Direct`.
