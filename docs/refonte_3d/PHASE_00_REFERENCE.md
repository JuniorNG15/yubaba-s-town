# Phase 00 — Référence avant la refonte 3D

Vérification du 26 novembre 2026. La décision de valider cette phase et de démarrer la suivante appartient au propriétaire du projet.

## État initial et sécurisation

- `HEAD` à `c16fea5` (clôture RAG), précédé de `d8f4ee7` (intégration), `9bfb9aa` (BM25), `2950b63` (mesures LLM), `f235bd3` (Ollama) et `20c6ea3` (souvenirs).
- Index initial vide de changements. Dix chemins suivis signalés modifiés. Le diff textuel contient 351 ajouts et 125 suppressions sur dix chemins selon Git, avec avertissements CRLF/LF. `backend/corpus.py` est signalé par le statut, sans écart textuel affiché. L’origine personnelle ou automatisée des changements ne peut pas être déduite du diff. Tous sont à préserver.
- 397 fichiers non suivis avant cette phase, dont 35 Python sous `backend/`, cinq scénarios et 339 fichiers sous `data/`. Les données totalisent environ 302 Mio hors cache. `data/corvale.sqlite` représente 244,5 Mio et son WAL environ 4 Mio.
- Ignorés observés : `.godot/`, `.venv/`, `.tools/`, `backend/__pycache__/`, `backend/events.jsonl`, `node_3d.gd.avant_9d`.
- Aucun fichier de clé privée ou de configuration secrète identifié par le contrôle des noms et signatures usuelles sur le code et les scénarios. Ce contrôle est partiel. Les logs, paramètres locaux, traces LLM brutes et archives restent hors du nouvel ajout Git et demandent une revue avant partage.

### Manifeste du commit proposé

Le commit partirait du parent `c16fea5` et conserverait les fichiers déjà suivis. Avant tout ajout, vérifier de nouveau l’index et relire les chemins ci-dessous. Le manifeste est une proposition, sans mise en index effectuée.

- **Chemins suivis à revoir avec leurs changements actuels** : `.gitignore`, `backend/corpus.py`, `backend/decision_llm.py`, `backend/decision_rag.py`, `backend/eval_rag.py`, `backend/llm.py`, `backend/monde.py`, `backend/pont.py`, `backend/test_kafka.py`, `main.tscn`, `project.godot`.
- **Entrées et ressources Godot** : ajouter `node_3d.gd`, `node_3d.gd.uid`, `tableau_bord.gd`, `test_node_3d.gd`, `test_tableau_bord.gd`. Conserver dans le parent `main.gd`, `main.gd.uid`, `icon.svg`, `icon.svg.import`. `main_.tscn` est une enveloppe facultative à conserver dans la sauvegarde hors Git.
- **Exécution Python** : ajouter `backend/affectations.py`, `backend/contrat.py`, `backend/indicateurs.py`, `backend/monde_conseil.py`, `backend/monde_info.py`, `backend/monde_unifie.py`, `backend/preparer_kafka.py`, `backend/producteur_monde.py`, `backend/rejeu.py`, `backend/serveur.py`, `backend/stockage.py`, `backend/temps.py`. Conserver notamment `backend/base_connaissances.py`, `backend/rag_agents.py` et `data/corpus.jsonl`, déjà suivis.
- **Études et validation** : ajouter `backend/campagne_finale.py`, `backend/comparer_modeles.py`, `backend/etude_conseil.py`, `backend/etude_indicateurs.py`, `backend/etude_rumeur.py`, `backend/evaluation_controlee.py`, `backend/evaluation_llm.py`, `backend/experiences.py`, `backend/rapport_evaluation.py`, `backend/validation_api.py`, `backend/validation_demo.py`, `backend/validation_llm.py`, `backend/validation_robustesse.py`.
- **Tests Python** : ajouter `backend/test_comparer_modeles.py`, `backend/test_evaluation_controlee.py`, `backend/test_evaluation_llm.py`, `backend/test_experiences.py`, `backend/test_phase9.py`, `backend/test_serveur.py`, `backend/test_stockage.py`, `backend/test_temps.py`, `backend/test_unifie.py`, `backend/test_validation_llm.py`.
- **Configuration** : ajouter `requirements.txt`, `config/asynchrone.json`, `config/degrade.json`, `config/demo.json`, `config/hybride.json`, `config/validation_llm.json`.
- **Documentation** : ajouter `AGENTS.md`, `README.md`, `REPRISE_TRAVAIL.md`, `docs/architecture.md`, `docs/comparaison_modeles.md`, `docs/evaluation_llm.md`, `docs/remise_en_service_llm.md`, `docs/validation_reprise.md`, `docs/refonte_3d/PHASE_00_REFERENCE.md`, `docs/refonte_3d/reference-960x600.png` et `docs/refonte_3d/reference-1152x720.png`.
- **Exclure des nouveaux ajouts** : `data/runs/`, `data/experiences/`, `data/experiences_llm/`, `data/*.sqlite*`, `data/validation_*`, `data/ollama-serve.*`, `backend/events.jsonl`, caches, environnement virtuel, outils locaux, copies `*.avant_9d`, `patch_conversation.py`, `patch_godot3d.py`, `patch_pont2.py` et toute donnée secrète. Les fichiers historiques déjà suivis restent dans le parent.

### Sauvegarde proposée

1. Faire une copie locale privée du dossier de travail et des métadonnées Git, y compris les fichiers non suivis utiles, vers un emplacement distinct approuvé. Recréer les caches et l’environnement depuis les dépendances. Consigner la version Kafka observée et l’identité des modèles Ollama.
2. Archiver séparément les résultats scientifiques, y compris les runs incomplets. Utiliser le mécanisme de sauvegarde SQLite si la base est active, ou copier la base et ses fichiers associés dans un état stable. Vérifier l’ouverture de la copie, les SHA-256 et le rejeu du run témoin.
3. Après accord, ajouter uniquement les chemins du manifeste validé, relire le diff indexé puis créer le commit local. Aucun push prévu.

Message proposé : `chore: établir la référence avant la refonte 3D`.

## Dépendances et environnement

Python 3.14.3, SQLite 3.50.4 et confluent-kafka 2.16.0 ont été lus dans `.venv`. Godot 4.7.2 a été exécuté depuis `C:/Godot/godot.EXE`. Blender n’a été trouvé ni dans le PATH ni sous `C:/Program Files/Blender Foundation`. Ce contrôle ne couvre pas une installation portable ailleurs. Le dossier `docs/` ne contenait aucune référence artistique identifiable lors de la préparation.

Kafka 4.3.1 et Ollama 0.40.17 sont des versions archivées. Les processus Docker Desktop, WSL et Ollama étaient présents. Une sonde TCP locale a trouvé les ports 9092 et 11434 ouverts, 8765 et 8780 refusés. L’accès Docker au pipe a été refusé dans le contexte de vérification. L’identité et la charge du conteneur, ainsi que les modèles Ollama éventuellement chargés, n’ont pas été mesurées. Le rejeu de référence a lu le JSONL local, sans solliciter ces services.

## Référence fonctionnelle

Run `7a4df63c-5c2e-423e-bbff-e067c2dcaf93`. Copie temporaire de SQLite et des fichiers associés, empreintes originales contrôlées avant et après. `backend.rejeu.charger()` a relu la copie en mode lecture seule et obtenu une égalité événement par événement avec le JSONL. `backend.rejeu.verifier()` a validé le contrat, les séquences 0 à 493, les identifiants, les transitions SIR et la clôture.

- **494 événements, sept habitants uniques, tour final 10, onze points, S=5, I=0, R=2.** SIR des tours 0 à 3 : 5/2/0, du tour 4 : 5/1/1, puis 5/0/2 jusqu’au tour 10.
- États finaux : Mara S au Dispensaire, Tomas S au Marché, Ilse S à l’École, Bram S au Marché, Noa S au Marché, Oren R à l’Atelier et Silan R à l’Atelier.
- SHA-256 de `events.jsonl` : `8d3f68374aca8aee5dc54ed32ab52319ed938d7eb00adc0741eaa90243a5c756`.
- SHA-256 de la base originale : `f960c01d2f8fe3b9582372a1775893f977e4d3b9aaad656ee4e8c5acb50eeaf8`.

**Échec historique des dictionnaires SIR reproduit.** En Godot, `compter_sir()` produit des compteurs `TYPE_INT` (2). Le bilan décodé du JSON contient des `TYPE_FLOAT` (3). L’égalité directe des dictionnaires renvoie `false` pendant ce rejeu. Convertir les trois valeurs archivées en `int` donne une égalité et confirme le contrôle par compteur. Les fichiers historiques ont été conservés.

## Tests exécutés

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p 'test_*.py'
$godot = 'C:/Godot/godot.EXE'
foreach ($test in 'test_node_3d.gd', 'test_tableau_bord.gd') {
    $journal = Join-Path $env:TEMP "$test.log"
    $processus = Start-Process -FilePath $godot -WindowStyle Hidden -PassThru -Wait -ArgumentList @(
        '--headless', '--path', '.', '--log-file', ('"' + $journal + '"'), '--script', $test
    )
    Get-Content -Encoding UTF8 $journal
    if ($processus.ExitCode -ne 0) { throw "Échec de $test" }
}
```

La commande de vérification du rejeu, à pointer vers une copie stable de la base, est `.\.venv\Scripts\python.exe -B backend/rejeu.py --db <copie-sqlite> --run-id 7a4df63c-5c2e-423e-bbff-e067c2dcaf93 --verifier`.

| Vérification | Résultat |
|---|---|
| Suite Python locale | 89 tests, 12,037 s, `OK`. Messages `argparse` attendus pour les scénarios invalides testés. |
| Godot, lecteur de tours | `TEST_NODE_3D echecs=0`. Contrôles du run étranger, trou de séquence, doublon, ordre, rejeu, délais, anciens événements, dialogues et compteurs. |
| Godot, tableau de bord | `TEST_TABLEAU_BORD echecs=0`. Contrôles d’affectations, changement de run, remise à zéro, panneaux, courbes, horloge et coût LLM. |
| Sonde temporaire de la scène réelle | TCP sur boucle locale et port éphémère. La ligne de Tomas a été coupée entre les octets de « ç ». La première partie est restée dans le tampon et le message complet a conservé « commerçant ». Le doublon injecté avec l’archive a été éliminé. La pause de 1,7 s a conservé le tour et la position observée. Rejeu et second rejeu ont produit sept habitants, onze points et le bilan attendu. |

Godot a émis `Failed to read the root certificate store` pendant les essais sans fenêtre, avec codes de sortie 0. Les validations intégrées avec Kafka et des appels Ollama réels, les charges à 30 et 200 habitants et les comparaisons de moteur de rendu sont hors de ces essais.

## Mesures initiales en fenêtre

Godot 4.7.2, **Forward+**, D3D12 12_0 et Intel Iris Xe. Une exécution par résolution, avec la caméra d’origine, sept habitants et le tableau de bord actif. La sonde a injecté en mémoire les 494 lignes du JSONL via le lecteur existant, appliqué le tour initial, vérifié la pause, puis laissé le temps d’affichage normal faire avancer le village. Fenêtre de mesure d’environ 16,5 s après 0,5 s d’amorce. Aucune republication Kafka, requête de génération Ollama ou API de simulation utilisée dans le rejeu. Docker, WSL et Ollama étaient présents en arrière-plan, avec les limites d’identification ci-dessus.

| Résolution | Images échantillonnées | FPS moyen | Médiane | P95 | RAM résidente max. | Mémoire privée max. |
|---|---:|---:|---:|---:|---:|---:|
| 960 × 600 | 425 | 25,73 | 38,58 ms | 41,39 ms | 609,5 Mio | 600,8 Mio |
| 1152 × 720 | 351 | 21,25 | 46,61 ms | 49,41 ms | 621,3 Mio | 607,8 Mio |

Le FPS est le nombre d’intervalles divisé par leur durée cumulée. Les intervalles proviennent de l’horloge monotone entre appels de la boucle d’image. La médiane et le P95 sont les rangs supérieurs dans la série triée. Les maxima mémoire concernent le processus Godot, échantillonné environ toutes les 500 ms, 39 fois par fenêtre. La mémoire GPU et la mémoire système agrégée n’ont pas été mesurées. Ces deux essais documentent le diorama actuel. La cible de 30 i/s à 1152 × 720 reste à vérifier sur la future zone témoin. Aucune préférence de moteur de rendu ne peut être déduite sans essai comparatif.

Les deux exécutions ont quitté avec le code 0 et le bilan attendu au tour 10. Captures : [960 × 600](reference-960x600.png), [1152 × 720](reference-1152x720.png).

## Risques et préparation de la phase 01

- Conserver le run actif, les champs v1 et plats, l’ordre, le filtrage et la compatibilité avec les événements historiques couverts. L’application actuelle vérifie la continuité à partir de 1, bien que le producteur commence à 0. Ajouter un cas de régression qui distingue un v1 à zéro des anciens lecteurs à un lors de la phase 01.
- Conserver pause, nettoyage lors d’un changement de run, fin affichée après application du dernier tour, calcul des délais sans double comptage et état final par habitant. Couvrir les octets UTF-8 séparés par TCP et les événements hors ordre.
- Extraire en premier le transport, puis la file des tours et l’état de présentation. Utiliser `agent_id` comme clé stable et un rapprochement par nom pour les anciens événements effectivement supportés. Les commandes HTTP du tableau de bord restent des entrées de validation.
- Le lecteur balaie les séquences à chaque tour, conserve le journal en mémoire et traite le TCP sur le fil principal. Les coûts de rafales et de rejeu long restent à quantifier. La scène réactualise des matériaux et marqueurs pendant les déplacements. Ces points sont consignés pour la suite.
- Critère de passage : copie d’archive vérifiable, référence chiffrée reproductible, tests Python et Godot locaux concluants, anomalie SIR expliquée, conditions de mesure consignées, puis validation explicite du propriétaire. La phase 01 doit produire la même projection et les mêmes courbes sur le run témoin avant toute évolution graphique.

**Statut : référence technique établie, validation du propriétaire attendue.** La copie temporaire a servi à vérifier l’intégrité du run. La sauvegarde durable et le commit de référence restent soumis à autorisation. Aucun changement de code, de scène ou d’index et aucun travail de phase 01 pendant cette mission.
