# Analyse des simulations · phase 4

Godot continue de recevoir le flux ordonné `evenements-monde-v1` par le pont TCP. Le consommateur d’analyse lit ce même flux indépendamment et valide la séquence de chaque partie. À chaque `tour_fin`, il produit des événements spécialisés et archive un instantané d’indicateurs dans PostgreSQL. Le JSONL reste le journal de rejeu du jeu.

| Topic | Contenu |
|---|---|
| `yubaba.analytics.beliefs.v1` | Croyances et confiance envers le dispensaire |
| `yubaba.analytics.health.v1` | Contaminations, guérisons et transitions sanitaires détaillées |
| `yubaba.analytics.discussions.v1` | Conversations et discussions argumentées |
| `yubaba.analytics.interventions.v1` | Interventions, annonces du dispensaire et mesures du conseil |
| `yubaba.analytics.indicators.v1` | Instantané d’indicateurs pour chaque tour complet |

Les quatre premiers topics conservent le message d’origine, y compris son `event_id`, son `run_id` et sa séquence dans le flux Godot. Le cinquième contient le tour, le topic d’origine, le `run_id`, l’identifiant et la séquence de `tour_fin`, la confiance moyenne réellement observée, les proportions d’hypothèses dominantes, leur entropie et les compteurs du moteur. Le calcul conserve les dernières croyances de tous les habitants, même si certains ne changent pas d’avis pendant le tour. L’indice d’émergence vaut `1 − H/log(2)` pour les deux hypothèses du moteur direct. C’est un indicateur de concentration des croyances qui peut aussi être élevé lors d’un accord sur une hypothèse fausse.

## Lancer l’analyse

Avec un Kafka existant, préparer PostgreSQL et installer les dépendances d’analyse dans l’environnement Python du projet.

```powershell
docker compose up -d postgres
..venv\Scripts\python.exe -m pip install -r requirements-analyse.txt
$env:DATABASE_URL = Read-Host "URL de connexion PostgreSQL"
..venv\Scripts\python.exe -B -m backend.analyse_kafka
```

Saisir l’URL PostgreSQL de cette installation. Depuis un worktree qui partage l’environnement du dépôt principal, utiliser le chemin absolu de ce Python. Pour analyser une seule partie et s’arrêter sur `run_fin`, ajouter `--run-id <identifiant> --jusqua-fin`. Le `run_id` correspond au dossier créé sous `data/runs/`.

Avec la pile Compose du projet et le port 9092 disponible, `docker compose --profile analyse up -d --build indicators` lance le Kafka et le PostgreSQL de cette pile, puis le consommateur. Ce service peut démarrer indépendamment d’Ollama et de Laya.

## Retrouver une partie dans PostgreSQL

```sql
SELECT tour, snapshot, publie
FROM yubaba_analyse_tours
WHERE run_id = 'identifiant-du-run'
ORDER BY tour;
```

La ligne est unique par topic source, préfixe d’analyse, partie et tour. Un redémarrage relit le flux disponible depuis le début et ignore les tours déjà publiés. Il faut conserver l’initialisation de la partie dans le topic source ou la republier depuis le journal. Le verrou PostgreSQL limite à un le nombre de consommateurs actifs pour une même paire source/préfixe dans cette base.

En cas d’arrêt après la livraison Kafka et avant le marquage PostgreSQL, une nouvelle tentative peut republier certains messages. Un consommateur aval peut les dédupliquer avec `event_id` pour les événements bruts et `source_event_id` pour les instantanés. Le consommateur d’analyse est facultatif et sa disponibilité ne conditionne pas le direct ou le rejeu dans Godot.
