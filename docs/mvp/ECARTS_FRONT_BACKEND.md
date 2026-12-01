# Écran de démarrage Godot : écarts avec le backend adapté

**Périmètre :** affichage et contrôles de démarrage, choix des habitants et
modèles, puis raccordement aux chemins backend du dépôt. Audit statique; aucun
run ni appel de modèle n’a été lancé pour ce rapport.

## Conclusion

Depuis le commit `6c880db`, Godot dispose bien d’un onglet **Démarrage**, de
paramètres de maladie, d’un choix d’architecture **Modèle unique / Routeur
Laya**, et des choix Qwen 0,5B / 7B. Le rapport antérieur à ce commit n’était
donc plus à jour.

Le principal écart n’est plus l’absence d’options : c’est que l’écran envoie
ces options à l’API historique, alors que le chemin Docker adapté lance un
autre moteur. Dans le chemin historique, `archi` est validé mais n’est pas
consommé; dans le chemin adapté, Laya est raccordé, mais les clients Qwen ne
sont pas fournis. Le dépôt ne démontre donc pas encore un run Godot où le
routeur Laya utilise réellement Qwen 0,5B et 7B.

## Ce que l’écran affiche et transmet

Dans [tableau_bord.gd](../../tableau_bord.gd) :

- **Démarrage** affiche un village fixe de sept profils, les paramètres
  `beta` (0,25), `gamma` (0,1), délai du bulletin (2), politique (`marche2`)
  et un résumé des métriques reçues.
- **Simulation** permet de choisir la population (7 à 200, initialement 12),
  le mode, la stratégie générale, l’architecture, des affectations par
  habitant, le RAG, la graine (42) et le nombre de tours (30).
- `configuration()` envoie ces valeurs à `POST /api/start`, dont `archi`
  (`unique` ou `routeur`) et, si définies, les affectations individuelles
  (`regles`, `qwen2.5:0.5b-instruct` ou `qwen2.5:7b-instruct`).
- Le menu de choix individuel affiche « Modèle 0,5B (tous) » et « Modèle 7B
  (tous) ». Le mot « tous » est trompeur ici : ce menu affecte le modèle à un
  habitant sélectionné.

Le panneau Démarrage ne montre pas les choix de modèles et d’habitants; ils se
trouvent dans l’onglet Simulation. De plus, le panneau annonce sept habitants
alors que la population initiale configurée est 12. Le backend historique peut
générer des profils supplémentaires, mais ils ne figurent pas dans la liste
statique du village.

## Deux chemins backend différents

### API locale appelée par Godot

Godot appelle `http://127.0.0.1:8780/api/`. Le serveur local
[serveur.py](../../backend/serveur.py) valide les champs, fusionne la
configuration et lance [producteur_monde.py](../../backend/producteur_monde.py).
Ce producteur construit `MondeTemporel`, qui utilise l’ancien moteur
[monde_unifie.py](../../backend/monde_unifie.py).

Dans ce chemin :

- Les affectations par habitant et les modèles Qwen 0,5B/7B sont reconnus par
  [affectations.py](../../backend/affectations.py) et
  `MondeUnifie`; les décisions LLM appellent `llm.decider()` avec le modèle
  affecté. Cela décrit le code, pas la disponibilité effective de ces modèles
  dans Ollama.
- La stratégie générale, le mode et le RAG sont des contrôles de cet ancien
  moteur.
- `archi` est accepté par le validateur de l’API, mais le producteur ne le
  retire pas et ne le transmet à aucun routeur. Il passe les champs restants à
  `MondeTemporel`; le choix « Routeur Laya » n’est donc pas implémenté dans ce
  parcours. `laya_url`, s’il est fourni, n’est pas davantage raccordé à ce
  moteur.
- Il existe aussi un blocage de source à vérifier : [monde_info.py](../../backend/monde_info.py)
  importe `MondeAgents` depuis [monde.py](../../backend/monde.py), mais le
  fichier actuel définit `Monde` et ne définit pas `MondeAgents`. Cette
  incohérence peut empêcher l’import du producteur avant le démarrage du run.

### Moteur adapté lancé par Docker Compose

[docker-compose.yml](../../docker-compose.yml) lance `simulation.core.main`
dans le service `backend`. Ce point d’entrée utilise `backend/monde.py`, crée
les composants S1/S2 et le routeur Laya. Ce service n’expose pas l’API HTTP
locale du port 8780 : l’écran Godot ne lui transmet donc pas sa configuration.

Dans ce chemin :

- [monde.py](../../backend/monde.py) déclare S1 comme
  `qwen2.5:0.5b-instruct`, S2 comme `qwen2.5:7b-instruct` et crée un
  `RouteurDecision` avec `LAYA_URL`.
- [main.py](../../simulation/core/main.py) appelle `creer_habitant()` sans
  `llm_client`. Dans [system1.py](../../simulation/agents/system1.py), le
  moteur utilise actuellement l’action par défaut au lieu d’appeler le
  modèle; S2 ne peut pas appeler Qwen sans client. Les identifiants de modèles
  sont donc configurés, mais leur inférence n’est pas raccordée dans ce
  chemin.
- [router.py](../../simulation/agents/router.py) contacte Laya. Le service
  [server.py](../../services/laya/server.py) est une heuristique déterministe
  décrite comme « 421M équivalent »; ce n’est pas un modèle Qwen 0,5B chargé.
- `main.py` charge ses profils et paramètres depuis un fichier de configuration.
  Il ne lit pas les contrôles Godot via une API; les valeurs Compose
  `AGENT_COUNT` et `SIMULATION_MODE` ne sont pas lues par ce point d’entrée.

## Écarts et recommandations

| Contrôle / affichage | État dans le code | À faire |
|---|---|---|
| Village « 7 habitants » / population initiale 12 | Le premier onglet affiche sept profils fixes; l’onglet Simulation démarre à 12. Les profils supplémentaires du moteur historique ne sont pas montrés. | Synchroniser le nombre affiché et la population effective, ou préciser « 7 profils de base; habitants supplémentaires générés ». |
| Choix Qwen 0,5B / 7B par habitant | Les identifiants correspondent aux choix de l’ancien moteur. Le moteur adapté déclare les mêmes tailles, mais n’a pas de client LLM raccordé. | Garder les modèles comme choix seulement si l’API les transmet au moteur qui les exécute; afficher séparément disponibilité et appels réellement réussis. |
| Libellé « (tous) » dans le menu individuel | Le choix est appliqué à l’habitant courant, pas à l’ensemble du village. | Remplacer par « Qwen 0,5B pour cet habitant » / « Qwen 7B pour cet habitant ». |
| Architecture « Routeur Laya » | Visible et validée par l’API locale, mais non consommée par le producteur historique. Le moteur adapté utilise Laya, mais n’est pas piloté par cette API. | Relier `archi` au moteur adapté avant de présenter ce choix comme actif. Distinguer « modèle Qwen » et « routeur Laya ». |
| Stratégie Règles/Hybride | Appartient à `MondeUnifie`; ce n’est pas le sélecteur du routeur S1/S2. | Définir explicitement la relation entre stratégie et architecture, ou supprimer le doublon de l’écran adapté. |
| RAG | Le booléen correspond au moteur historique; il n’est pas transmis au point d’entrée adapté par l’interface. | Masquer/désactiver dans le parcours adapté jusqu’à ce que sa récupération soit raccordée au run. |
| Paramètres maladie, politique, graine et tours | Présents dans la configuration envoyée au serveur local et utilisés par le parcours historique. Ils ne sont pas transmis au service Docker par l’écran actuel. | Garder dans le parcours Godot uniquement si le même schéma est reçu par le moteur choisi et archivé comme configuration effective. |
| Métriques backend | Le panneau affiche les métriques reçues; il ne prouve pas à lui seul que Laya ou les modèles ont été appelés. | Ajouter des métriques distinctes : décisions routées par Laya, appels Qwen S1/S2, replis et erreurs. |

## Ordre de correction proposé

1. Corriger l’incohérence d’import `MondeAgents` et vérifier qu’un lancement
   local atteint effectivement le moteur.
2. Choisir un seul parcours de démarrage pour Godot et le backend adapté; faire
   transiter toute la configuration par le même contrat API.
3. Raccorder `archi`, `laya_url`, les profils, les affectations, le RAG et les
   paramètres de simulation au moteur retenu.
4. Fournir et vérifier les clients Qwen pour S1/S2; exposer à Godot les modèles
   installés, les appels réels et les replis, plutôt que seulement les noms
   configurés.
5. Clarifier dans l’écran la différence entre modèle de décision et routeur,
   corriger les libellés per-habitant et aligner la population affichée.
6. Ajouter un test d’intégration qui démarre par l’API Godot et vérifie les
   affectations effectives, le chemin Laya et les appels modèles. Les tests UI
   actuels vérifient surtout la forme de la configuration, pas son exécution par
   le moteur adapté.

## Limite

Cet audit compare les sources et contrats présents dans le dépôt. Il ne
confirme pas en exécution que Kafka, Ollama ou Laya sont disponibles, ni que
les modèles Qwen sont installés ou chargés.
