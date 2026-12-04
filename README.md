# Fièvre grise — Yubaba's Town

Simulation universitaire fictive de la ville de yubaba's-town. Les comportements et paramètres sont
des hypothèses de modélisation ; le programme ne prédit pas une épidémie réelle.

## Démarrer la démonstration

Le MVP ouvre le village 3D complet dans Godot 4.7 sous Compatibility/OpenGL. Pour une démonstration hors ligne, ouvrir PowerShell dans la racine du dépôt et lancer le rejeu du journal historique.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1
```

Ajouter `-Godot "C:/chemin/godot.exe"` pour une autre installation. Le mode `-Economique` en 960 × 600 est recommandé pour la soutenance sur Iris Xe. Les décisions et les états du rejeu proviennent du journal enregistré.

[Guide de lancement](docs/mvp/LANCEMENT.md) · [Démonstration de soutenance](docs/mvp/DEMONSTRATION.md) · [Architecture et validation](docs/mvp/VALIDATION_MVP.md)

### Simulation en direct

Toutes les commandes ci-dessous partent de la racine du projet. Sous Windows,
ouvrir PowerShell dans ce dossier (Explorateur → Ouvrir dans le terminal).

**Terminal 1 — infrastructure et API**

1. Ouvrir Docker Desktop et attendre que son moteur soit prêt.
2. Exécuter :

```powershell
.\.venv\Scripts\Activate.ps1
docker compose up -d kafka
python backend/preparer_kafka.py
python backend/serveur.py
```

Résultat attendu : `KAFKA_PRET evenements-monde-v1 (1 partition)`, puis
`API prête sur http://127.0.0.1:8780`.

**Terminal 2 — visualisation**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Mode Direct
```

Dans l’éditeur Godot, ouvrir `project.godot` et appuyer sur **F5** pour lancer le village MVP. **F6** lance uniquement la scène ouverte dans l’éditeur. La scène historique se trouve dans `scenes/archives/village_historique.tscn`.
Dans l'onglet **Simulation**, choisir **Règles**, 7 habitants et le mode
**Synchrone**, puis cliquer sur **Démarrer**. Les deux ouvriers Oren et Silan
commencent infectés. L'onglet **Intervenir** permet de diffuser un message.
L'onglet **Bilan** affiche les indicateurs et les délais.

Le bouton Arrêter demande un arrêt propre au prochain tour. Espace/Pause suspend
seulement la lecture visuelle ; R relit le run reçu, sans relancer Python.
Sélectionner un habitant permet de consulter sa règle, ses souvenirs et les
documents récupérés. La section **Dialogues du tour** affiche ses échanges,
avec les observations antérieures citées. Les messages injectés sont appliqués
au prochain tour.

### Choisir la stratégie par habitant

Dans le tableau de bord Godot, choisissez un habitant puis sa décision.
**Par défaut** applique la stratégie générale du formulaire. Le récapitulatif
affiche les choix explicites avant **Démarrer**. Si la population diminue,
les choix des habitants retirés sont effacés.

Le fichier JSON du producteur et la requête `POST /api/start` acceptent le champ
`affectations`. Les clés sont les identifiants stables des habitants.

```json
{
  "affectations": {
    "corvale-001": "regles",
    "corvale-002": "qwen2.5:1.5b-instruct",
    "corvale-003": "qwen2.5:3b-instruct"
  }
}
```

Chaque entrée explicite prime pour cet habitant sur les réglages hérités
`strategie`, `agents_llm` et `OLLAMA_MODELE`. Les identifiants historiques
`corvale-*` figurent dans les archives et les événements. Le choix résolu
est enregistré dans la configuration SQLite du run et les événements
d'initialisation. Les décisions indiquent le modèle prévu et les événements
`appel_llm` portent le modèle interrogé.

### Activer les relations individuelles

Ajoutez `"relations_individuelles": true` à la configuration JSON ou à
`POST /api/start`. Au premier échange, la confiance de l'auditeur envers
l'interlocuteur part de la valeur de quartier. Elle augmente ensuite de
0,05 si leurs convictions initiales concordent et diminue du même pas en
cas de désaccord, entre 0 et 1. La nouvelle valeur s'applique aux échanges
suivants dans ce sens. Le journal conserve les valeurs avant et après.

### Mesurer le manque à gagner des fermetures

Activez `"economie_fermetures": true` dans le scénario JSON ou dans
`POST /api/start`. Une fermeture du marché coûte une unité fictive par
tour à chaque commerçant. La même règle s'applique aux ouvriers si leur
atelier ferme. Le décompte commence au tour de fermeture et s'arrête au
tour de réouverture. Le journal conserve les pertes et le rejeu restitue
les cumuls par identifiant et le total du run.

### Appeler le LLM sur événement

Activez `"decisions_sur_evenement": true` dans le scénario JSON ou dans
`POST /api/start`. Un habitant affecté à un LLM le consulte au démarrage,
à l'apparition de symptômes, à la fermeture ou réouverture d'un lieu
habituel, après un nouveau bulletin ou après une intervention. Entre ces
événements, il suit les règles du moteur. En asynchrone, le rythme habituel
s'applique aux décisions à règles et les motifs survenus pendant un appel
sont regroupés pour la prochaine décision LLM. Le journal conserve les
motifs dans `motifs_llm`. L'option est désactivée par défaut.

### Lire les mesures de délai

Godot affiche deux moyennes. **Réception** mesure le temps entre
l'horodatage UTC de l'événement et sa réception locale. **Attente avant
application** mesure le temps passé en attente dans Godot avec une horloge
monotone. Le rejeu visuel local ne recompte pas les événements déjà mesurés.
La republication d'une archive conserve son horodatage de production. Sur
ce flux, la première valeur inclut donc l'âge de l'archive.

Le bilan temporel distingue les tâches abandonnées, les réponses tardives
reçues avec leurs tokens et durées lorsqu'ils sont disponibles, et les
tâches annulées, terminées sans application ou encore en cours à l'arrêt.
Les tâches encore en cours sont comptées à la fin du délai d'attente d'arrêt.

Sous Linux/macOS, les commandes Python sont identiques après :

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Le conteneur `kafka` doit y être créé au préalable : l'existence de ce conteneur
est propre à cette machine. Le [guide officiel Kafka Docker](https://kafka.apache.org/41/getting-started/docker/)
décrit un démarrage autonome ; ne pas lancer deux brokers sur le même port 9092.

## Versions vérifiées sur cette machine

| Composant | Version observée |
|---|---|
| Python | 3.14.3 dans `.venv` |
| Godot | 4.7.2 stable |
| Client Kafka Python | 2.16.0 |
| Kafka du conteneur existant | 4.3.1 |
| SQLite | Bibliothèque standard Python, sans installation supplémentaire |
| Ollama | 0.40.16 ; Qwen2.5 1,5B Instruct installé et validé sur cinq tours hybrides |

L'image du conteneur existant est nommée `apache/kafka:latest`. Cette étiquette
est mutable : la version ci-dessus est celle lue dans le conteneur pendant la
validation, pas une garantie sur un prochain téléchargement de `latest`.

Pour recréer l'environnement Python Windows si nécessaire :

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Pas de clé API. `OLLAMA_URL` et `OLLAMA_MODELE` restent configurables par variables
d'environnement. Aucun modèle n'est téléchargé automatiquement.

La remise en service du premier LLM a réussi : voir le
[rapport de cette étape](docs/remise_en_service_llm.md) et `data/validation_llm.json`.

## Organisation

```text
config/
  demo.json                 scénario à règles
  hybride.json              Ilse en LLM + RAG
  asynchrone.json            règles + RAG, rythmes individuels
  degrade.json               test court avec service LLM absent
backend/
  monde.py                   habitants, règles, contacts, SIR, mémoire
  monde_info.py              conversations, oubli, confiance
  monde_conseil.py           fermeture/réouverture de lieux
  monde_unifie.py            stratégies règles/hybride et RAG communs
  temps.py                   ordonnanceur synchrone/asynchrone
  contrat.py                 enveloppe événementielle v1
  producteur_monde.py         publication centrale et journalisation
  pont.py                    Kafka → TCP JSON-lines
  serveur.py                 commandes HTTP locales
  stockage.py                événements et projections SQLite
  rejeu.py                   reconstruction et republication sans LLM
  experiences.py             protocole comparatif et exports
  validation_demo.py         preuve Kafka → Godot
  validation_api.py          preuve démarrage/injection/arrêt
  validation_robustesse.py    pic d'événements et reprise consommateur
node_3d.gd                   ville 3D et lecture des événements
tableau_bord.gd              contrôles, courbes et indicateurs
data/corpus.jsonl            documents fictifs pour le RAG
data/corvale.sqlite          historique durable et projections
data/runs/<run_id>/          configuration, JSONL, progression et logs
data/experiences/            résultats individuels, agrégats et SVG
docs/architecture.md         contrats et choix de modélisation
docs/validation_reprise.md   résultats, limites et travail restant
```

Les anciens scripts `monde_llm*`, `monde_rag`, bancs d'essai et scripts `patch_*`
sont conservés comme travaux antérieurs. La démonstration utilise désormais
`MondeTemporel → MondeUnifie → MondeConseil → MondeInfo → MondeAgents`.
Ne pas réexécuter les anciens scripts de patch sur les nouveaux fichiers.

## Valider

**Terminal 2, API arrêtée pour les tests intégrés :**

```powershell
python -B -m unittest discover -s backend -p "test_*.py"
godot --headless --path . --script test_node_3d.gd
godot --headless --path . --script test_tableau_bord.gd
python backend/validation_demo.py --run-id ma-validation-001
python backend/validation_api.py
python backend/validation_robustesse.py
```

Choisir un nouvel identifiant pour chaque nouveau run. Un run déjà enregistré
ne doit jamais être écrasé. Les tests unitaires fonctionnent sans Ollama ni Kafka ;
les trois validations intégrées nécessitent **un vrai Kafka**.

`validation_api.py` utilise temporairement les ports 8780 et 8765 : arrêter son
serveur de démonstration avant ce test. Ces validations terminent seulement les
processus qu'elles ont créés et conservent leurs petits topics de test.

Résultats attendus : `OK` pour unittest, `echecs=0` pour les deux tests Godot,
`VALIDATION_OK` pour la démonstration et `success: true` dans les rapports JSON.
Certains tests CLI affichent volontairement une erreur argparse pour vérifier
le refus d'un modèle absent ; c'est le bilan final unittest qui tranche.

## Rejouer sans Ollama

Remplacer l'identifiant par celui d'un run enregistré :

```powershell
python backend/rejeu.py --run-id ma-validation-001 --verifier
python backend/validation_demo.py --run-id ma-validation-001 --replay
```

La seconde commande republie les mêmes événements dans un topic de validation
isolé et vérifie leur application dans Godot. Elle n'appelle ni le moteur ni un LLM.

## Expériences

```powershell
python backend/experiences.py --graines 5 --tours 40 --sortie data/experiences
```

Cette commande produit 40 simulations exploratoires **hors transport Kafka** :
règles ± RAG, quatre dates de démenti dont l'absence de démenti, cinq graines.
Les CSV/JSON/SVG conservent les trajectoires, configurations et empreintes du code.
Leurs journaux bruts de tous les événements ne sont pas archivés : ce banc rapide
ne remplace donc pas encore une campagne officielle passant par le producteur,
SQLite et Kafka. Les runs de démonstration, eux, possèdent le journal intégral.

Après rétablissement volontaire d'Ollama et du modèle configuré :

```powershell
python backend/experiences.py --avec-llm --graines 5 --tours 40 --sortie data/experiences_llm
```

La commande refuse un service/modèle absent. Un repli sur les règles ne prouve
jamais qu'un LLM a été évalué. Le nouveau prompt unifié doit être évalué de
nouveau ; les scores des anciennes phases 7/8 ne lui sont pas transférables.

## Évaluation archivée du modèle actuel

Avec Ollama, Qwen2.5 1,5B Instruct et Kafka démarrés :

```powershell
python -B backend/evaluation_llm.py
python -B backend/rapport_evaluation.py data/experiences_llm/<identifiant-campagne>
```

Cette campagne réalise 20 runs de 20 tours : règles/hybride × sans/avec RAG ×
cinq graines. Ilse est le seul agent LLM. Chaque run emprunte le producteur
Kafka et conserve ses événements dans SQLite et `data/runs/`. Le rapport est
sauvegardé après chaque run et le modèle est déchargé à la fin.

Les exports incluent une synthèse, quatre courbes SIR avec dispersion,
les décisions à annoter et un échantillon systématique de réponses avec leurs
documents. Les annotations humaines ne sont pas remplies automatiquement.
Les taux de JSON valide ne prouvent ni la pertinence des raisons ni un bénéfice
sanitaire. Cette campagne ne compare pas les dates d'injection d'un démenti.

La première campagne archivée est terminée : **200 réponses LLM valides sur 200,
aucun repli**. Voir le [bilan et ses limites](docs/evaluation_llm.md).

Le complément de 24 appels contrôlés est également terminé : il révèle des
défauts de cohérence et une sortie de rôle provoquée par un document, détectée
par le secours. Les réponses brutes et prompts complets sont conservés.
Relancer avec `python -B backend/evaluation_controlee.py` ; voir le même bilan.

## Erreurs fréquentes

| Symptôme | Diagnostic et correction |
|---|---|
| Docker ne répond pas | Démarrer Docker Desktop, attendre puis relancer `docker ps`. |
| Connexion Kafka refusée | `docker compose up -d kafka`, puis `python backend/preparer_kafka.py`. |
| Topic à plusieurs partitions | Choisir un nouveau topic à une partition ; ne pas supprimer les données existantes. |
| Adresse TCP occupée | Arrêter l'ancien pont du projet avant de démarrer l'API ou les validations. |
| API inaccessible | Vérifier le terminal serveur ; le port est **8780**, pas 8080. |
| `REPLI_...` | Stratégie de secours explicite ; consulter l'erreur technique et l'état d'Ollama. |
| Identifiant déjà utilisé | Choisir un nouveau `--run-id` ; utiliser `--replay` pour relire l'ancien. |
| PowerShell refuse Activate.ps1 | Utiliser directement `.\.venv\Scripts\python.exe` à la place de `python`. |
| Certificats Godot | Signalé dans cet environnement ; les tests locaux TCP/HTTP ont tout de même réussi. |

## Checklist avant soutenance

- [ ] Relancer les 64 tests Python et les deux tests Godot.
- [ ] Relancer une validation complète et conserver son rapport.
- [ ] Ouvrir la scène graphiquement et vérifier la lisibilité à l'écran.
- [ ] Démontrer une intervention et un rejeu sans LLM.
- [ ] Réaliser la comparaison réelle règles/LLM quand Ollama sera disponible.
- [ ] Archiver la campagne scientifique par le chemin événementiel complet.
- [ ] Présenter la dispersion et les limites, sans affirmer un avantage des LLM.
