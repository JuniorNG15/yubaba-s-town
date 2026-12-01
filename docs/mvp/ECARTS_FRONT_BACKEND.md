# Écran de démarrage Godot : écarts avec le backend adapté

**Périmètre :** contrôles et libellés de démarrage, choix des habitants et
modèles, puis comparaison avec le chemin d’exécution backend présent dans le
dépôt. Audit statique des sources; aucun run ou appel de modèle n’a été lancé
pour ce rapport.

## Conclusion

L’écran de démarrage de [tableau_bord.gd](../../tableau_bord.gd) présente encore
les options de l’ancien parcours direct : stratégie « Règles/Hybride », choix
per-habitant « Règles / Qwen 1,5B / Qwen 3B », RAG et configuration envoyée à
l’API locale `127.0.0.1:8780`.

Le backend adapté décrit une autre architecture : un routeur Laya choisit entre
S1 et S2; le code déclare Qwen2.5 1,5B pour S1 et Qwen2.5 7B pour S2. Toutefois,
le chemin de démarrage du conteneur ne fournit pas de client Ollama aux systèmes
S1/S2, et S1 utilise actuellement son action déterministe par défaut. Laya est
un service heuristique déterministe décrit comme « 421M équivalent », pas un
modèle neuronal 0,5B chargé. Les choix affichés ne représentent donc ni le
routage Laya, ni les modèles effectivement appelés.

Plus fondamentalement, l’écran et le backend adapté ne sont pas reliés par une
API commune : Godot appelle le serveur historique, tandis que Compose lance
`simulation.core.main`. Avant de refaire les libellés, il faut choisir et
connecter un seul chemin de démarrage, puis afficher la configuration effective
renvoyée par ce backend.

## Deux chemins backend distincts

### Chemin appelé par l’écran Godot

Le tableau de bord envoie `POST /api/start` à
`http://127.0.0.1:8780/api/` ([tableau_bord.gd](../../tableau_bord.gd)). Le
serveur local [serveur.py](../../backend/serveur.py) fusionne la requête avec
`config/demo.json` puis lance
[producteur_monde.py](../../backend/producteur_monde.py), lequel importe
[temps.py](../../backend/temps.py) et l’ancien moteur `MondeUnifie`.

Les choix historiques `qwen2.5:1.5b-instruct` et `qwen2.5:3b-instruct` sont
acceptés par [affectations.py](../../backend/affectations.py) et par le
validateur de cette API. Cela ne les rend pas compatibles avec le backend
adapté.

De plus, la chaîne historique n’est pas raccordée proprement aux sources
actuelles : `monde_info.py` importe `MondeAgents` depuis `monde.py`, alors que
la version actuelle de [monde.py](../../backend/monde.py) définit `Monde` et ne
définit pas `MondeAgents`. Le producteur lancé par l’API risque donc de
s’arrêter à l’import, avant d’exécuter une simulation.

### Backend adapté lancé par Docker Compose

[docker-compose.yml](../../docker-compose.yml) lance le service `backend` avec
[Dockerfile.backend](../../Dockerfile.backend), dont la commande est
`python -m simulation.core.main`. Ce chemin n’expose pas l’API Godot sur le
port 8780; l’interface ne peut pas lui envoyer sa configuration directement.

Le point d’entrée
[main.py](../../simulation/core/main.py) charge un fichier de configuration et
crée des habitants, mais :

- il ne lit pas `AGENT_COUNT=30` ni `SIMULATION_MODE=async` définis dans Compose;
- sans `profils` dans le fichier, il crée ses sept profils codés en dur;
- le mode vient de l’argument CLI `--mode` (`sync`/`async`), dont la valeur par
  défaut est `sync`;
- les réglages Godot `nombre_agents`, `mode`, `affectations`, `rag`, `graine` et
  `tours` ne lui sont pas transmis par une API.

**Écart d’intégration prioritaire :** le formulaire Godot pilote le serveur
historique, pas ce service adapté. L’affichage ne peut donc pas refléter le
run Docker tant que ces deux chemins ne sont pas unifiés.

## Modèles et routeur : affichage vs réalité du code

| Élément | Affiché aujourd’hui dans Godot | Déclaré par le backend adapté | Ce qui est effectivement raccordé |
|---|---|---|---|
| Modèle léger / S1 | Qwen 1,5B sélectionnable par habitant | `Systeme1` déclare `qwen2.5:1.5b-instruct` | `creer_habitant()` ne reçoit pas de `llm_client`; `Monde._decider_agent()` appelle `action_par_defaut()`, pas `Systeme1.decidor()`. Pas d’appel Qwen S1 dans ce chemin. |
| Modèle délibératif / S2 | Qwen 3B sélectionnable par habitant | `Systeme2` déclare `qwen2.5:7b-instruct` | Le routeur peut demander S2, mais le client est `None`; `Systeme2.decidor()` retourne alors `None` et le moteur se replie. Le 7B est déclaré, pas effectivement appelé. |
| Routeur | Aucun contrôle ou statut Laya | [RouteurDecision](../../simulation/agents/router.py) appelle Laya, seuil d’escalade 0,5 et budget S2 | Le routeur est créé par `creer_habitant()` et appelé par `_decider_agent()`. Il utilise Laya si le service répond, sinon le repli heuristique local. |
| Laya / cible 0,5B | Non affiché | Laya est décrit comme « 421M équivalent » | [server.py](../../services/laya/server.py) calcule des scores par règles et bruit déterministe; aucune charge de poids ni inférence neuronale. La dépendance ne contient que FastAPI, Uvicorn et Pydantic. Ce n’est pas un modèle réel de 0,5B. |
| Qwen 3B | Proposé dans le menu Godot | Aucun modèle 3B dans le chemin S1/S2 adapté | Option héritée, non représentative du backend adapté. |
| Champ `model_tier` par habitant | Aucun tier S1/S2 explicite | Profils marqués `1B` ou `7B` | `model_tier` est stocké sur l’habitant mais n’est pas consulté par le routeur ni par `_decider_agent()`. Il ne sélectionne donc pas le modèle réellement utilisé. |

Le code déclare ainsi trois notions différentes qu’il ne faut pas confondre :

1. **Laya** : routeur de décision/escalade, actuellement simulé par des règles;
2. **S1** : modèle léger déclaré Qwen 1,5B, mais non appelé dans le chemin
   actuel;
3. **S2** : modèle Qwen 7B déclaré, mais non appelé faute de client Ollama.

Le dépôt ne montre pas de modèle génératif réel de **0,5B**. Si la cible 0,5B
désigne Laya, il faut l’afficher comme un routeur simulé jusqu’à l’intégration
de ses vrais poids. Si elle désigne un modèle S1 distinct, son identifiant et
son client manquent encore. Ce choix doit être clarifié avant d’ajouter une
étiquette « 0,5B » à l’écran.

## Contrôles de démarrage à revoir

| Contrôle actuel | Écart avec le backend adapté | Recommandation d’affichage |
|---|---|---|
| **Habitants** : 7–200, valeur initiale 12 | Le point d’entrée adapté crée sept profils par défaut. `AGENT_COUNT=30` n’est pas lu. | Garder le contrôle seulement après transmission du nombre/profils au backend; afficher la population effective retournée. D’ici là, ne pas annoncer que 12 ou 30 seront lancés. |
| **Rythme** : Synchrone/Asynchrone | Godot envoie `synchrone`/`asynchrone`; le point d’entrée adapté attend `sync`/`async` via CLI. La variable Compose `SIMULATION_MODE` n’est pas lue. | Garder après définition d’un champ API et mapping explicite; sinon masquer/désactiver ce contrôle. |
| **Stratégie générale** : Règles/Hybride | « Hybride » est une option de l’ancien moteur. Le backend adapté route automatiquement S1/S2 selon Laya et le budget. | Remplacer par un indicateur explicite « Routage automatique Laya (S1/S2) ». Ne pas le faire passer pour le mode `hybride` historique. |
| **Stratégie par habitant** : Par défaut/Règles/Qwen 1,5B/Qwen 3B | Ces valeurs sont des affectations de l’ancien backend; le backend adapté ne reçoit pas cette carte et ne consomme pas `model_tier`. | Retirer les choix de modèles actuels. Réintroduire une affectation uniquement après décision sur la sémantique du tier et son implémentation backend. |
| **Documents RAG** | Le booléen contrôle le RAG lexical de l’ancien moteur. `VectorRAG` existe, mais n’est pas appelé par le point d’entrée adapté. | Masquer jusqu’à ce que l’ingestion, les embeddings, la récupération et leur activation soient réellement reliés au run. |
| **Graine** et **Tours** : 42 et 30 | Le nouveau point d’entrée sait lire graine/tours dans un fichier de configuration (démo : 42 et 40), mais ne reçoit pas les modifications de Godot. | Garder ces réglages si l’API les transmet et renvoie la configuration effective; sinon les rendre indisponibles pour éviter un faux sentiment de contrôle. |
| **Choix des individus** | La liste Godot construit des IDs `corvale-*`; le chemin adapté charge des profils depuis un fichier et n’expose pas de sélection à l’écran. | Garder le sélecteur d’individu pour consultation/affectation seulement après une API de profils commune. Ne pas supposer que les IDs choisis modifient déjà les profils Docker. |

Le test actuel du tableau de bord, [test_tableau_bord.gd](../../test_tableau_bord.gd),
valide précisément les anciens choix Qwen 1,5B/3B et les chaînes
`synchrone`/`asynchrone`. Il devra être mis à jour en même temps que l’écran et
le contrat API; le test actuel protège l’ancien affichage, pas la compatibilité
avec l’architecture adaptée.

## Ce qu’on peut garder, retirer ou transformer

### À garder, sous condition de raccordement

- La structure de lancement et le récapitulatif de configuration.
- La graine, le nombre de tours et le rythme, si l’API les transmet réellement
  au point d’entrée adapté.
- La liste des habitants si elle provient des profils effectivement chargés par
  le backend et si les IDs affichés sont ceux du run.
- Un réglage par habitant uniquement si le backend définit et consomme un vrai
  choix par profil (par exemple tier autorisé), plutôt qu’un nom de modèle
  arbitraire.

### À retirer ou masquer dans l’écran actuel

- Les choix **Qwen 1,5B / Qwen 3B** présentés comme modèles réellement utilisés.
- Le toggle **Règles / Hybride** présenté comme équivalent au routeur S1/S2.
- Le toggle **RAG** tant que le chemin adapté ne l’active pas.
- Les valeurs 12 habitants/30 tours présentées comme configuration effective
  quand le backend lancé ne les reçoit pas.

### À ajouter lorsque le raccordement sera effectif

- Une ligne non ambiguë : **Routeur : Laya automatique**, avec état disponible /
  repli heuristique, seuil et budget restant.
- Les identifiants réels des modèles **S1** et **S2**, leurs tailles et leur
  statut Ollama (installé, chargé, appel réussi); ces valeurs doivent venir du
  backend, pas de chaînes codées en dur dans Godot.
- Un résumé de configuration effective après fusion des réglages, plus la
  population et les profils réellement démarrés.
- Dans le bilan, les comptes d’escalades Laya, appels S1/S2, replis et erreurs
  de modèle, avec distinction entre routeur et génération.

## Ordre de correction proposé

1. **Choisir le point d’entrée unique** : créer/adopter une API pour
   `simulation.core.main` ou décider explicitement que l’interface pilote
   l’ancien moteur; ne pas mélanger les deux.
2. **Raccorder réellement les modèles** : fournir un client Ollama à S1/S2,
   décider si S1 doit être un vrai modèle 0,5B ou le Qwen 1,5B déjà déclaré,
   et faire respecter `model_tier` si ce réglage reste.
3. **Décider le rôle produit de Laya** : routeur 0,5B réel à intégrer, ou
   simulateur déterministe à présenter comme tel. Laya ne doit pas être
   étiqueté comme un modèle chargé tant qu’il n’y a pas de poids.
4. **Aligner les contrôles** : profils/population, mode, tours/graine, modèles
   et RAG doivent être des champs du même schéma API et figurer dans le JSON
   effectif du run.
5. **Reconcevoir l’écran** autour du routage S1/S2 et actualiser les tests
   Godot/API sur les valeurs et les effets réellement pris en charge.

## Limite de cet audit

Ce rapport porte sur l’affichage de démarrage et le raccordement aux chemins
backend. Il ne valide pas en exécution la disponibilité de Kafka, PostgreSQL,
Ollama ou Laya. L’incompatibilité distincte du contrat d’événements Godot/Python
reste à traiter lors de l’intégration bout en bout.
