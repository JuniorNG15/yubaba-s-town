# Lancer Yubaba’s Town MVP

## Rejeu hors ligne

Utiliser Windows, Godot 4.7 et les ressources du dépôt importées par l’éditeur. Le journal historique doit être présent sous `data/runs/7a4df63c-5c2e-423e-bbff-e067c2dcaf93/events.jsonl`. Ce fichier appartient aux archives scientifiques locales du projet. Copier une archive de référence vérifiée si la machine de démonstration ne la possède pas.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Economique
```

Le lancement normal utilise 1152 × 720 et le profil Équilibré. Le lancement économique utilise 960 × 600 et coupe les ombres directionnelles. F6 permet de changer de profil en jeu. Le rejeu utilise les événements archivés et le tableau de bord désactive ses commandes de simulation et d’injection.

## Direct

Sur la branche d’intégration, l’onglet **Démarrage** présente les sept profils de base et permet de régler les paramètres sanitaires du prochain run. Dans **Simulation**, **V2 · intervention manuelle** permet de choisir la population, la graine et la pause entre les tours. Les démonstrations V2 appliquent le scénario contrôlé indiqué dans l’interface.

Utiliser l’environnement Python existant et sa dépendance `confluent-kafka==2.16.0`. Docker Desktop et le conteneur Kafka du projet sont nécessaires. Les ports locaux utilisés sont 9092 pour Kafka, 8780 pour l’API et 8765 pour le pont Godot. En mode hybride, Ollama répond sur 11434 avec le modèle local affecté à l’habitant.

```powershell
docker start kafka
.\.venv\Scripts\python.exe -B backend/preparer_kafka.py
.\.venv\Scripts\python.exe -B backend/serveur.py
```

Dans un deuxième terminal.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Mode Direct
```

Dans **Simulation**, sélectionner **Règles**, sept habitants et **Synchrone**, puis cliquer sur **Démarrer**. Laisser le run se terminer ou demander l’arrêt dans le tableau de bord. Les nouveaux runs sont archivés dans `data/runs/`. Dans l’éditeur, **F5** lance le MVP. Pour consulter la scène historique, ouvrir `scenes/archives/village_historique.tscn` et utiliser **F6**.

Le contrôle technique direct automatisé s’exécute avec `.\.venv\Scripts\python.exe -B tools/valider_mvp_direct.py --hybride` lorsque Kafka est prêt et les ports 8780 et 8765 sont libres. Il utilise une copie du backend et une base séparée sous `.godot/`.

Sur une installation avec le broker Compose et le port 9092 libre, `docker compose up -d kafka` peut démarrer le broker à la place du conteneur existant. Le moteur adapté complet de la PR se trouve dans `simulation/core/monde.py`. Son point d’entrée Docker reste `simulation.core.main` et ses dépendances sont dans `requirements-adaptees.txt`.

### Santé étendue expérimentale

Dans **Simulation → Mode de simulation**, choisir **Santé étendue · expérimental**. L’onglet **Démarrage** règle la probabilité de transmission par contact (`beta`), la probabilité de guérison par tour (`gamma`), le délai du bulletin et la politique. La population, la graine, la durée et la pause entre les tours se règlent dans **Simulation**. Le journal du run conserve la configuration réellement utilisée.

Ce mode utilise les états du collaborateur et les lieux du moteur direct. Les nouvelles expositions passent par une incubation de deux à cinq tours. Les deux infections initiales commencent au stade infectieux. Les cas symptomatiques peuvent être détectés et isolés, puis rentrer chez eux au tour suivant. Un cas grave isolé reste retiré selon le modèle adapté. Le bulletin compte les cas isolés avec le délai configuré. Ces choix définissent une variante expérimentale de la simulation.

**Bilan** et la fiche d’un habitant distinguent les six états. La courbe compacte **En cours** regroupe les exposés, les infectieux et les isolés. Pour reproduire un essai qui montre toute la chaîne, régler **12 habitants, 35 tours, graine 0, bêta 0,65, gamma 0,15 et politique Aucune fermeture**. L’expérience tourne en Règles synchrones.

### Santé étendue avec discussions V2

Choisir **Simulation → Mode de simulation → Santé étendue · discussions V2**. Utiliser **Intervenir → Rumeur puits** pour lancer une rumeur, puis consulter **Discussions**. Les interlocuteurs sont tirés parmi les habitants présents dans le même lieu public. Une rumeur peut circuler d’un habitant à l’autre en conservant son origine.

Les agents peuvent citer un symptôme observé lors d’un tour antérieur. La preuve indique le lieu, le tour et le symptôme visible. Le fait de voir des symptômes permet de réagir à la situation et reste un indice limité sur la cause de la maladie.

La décision suivante tient compte du bulletin et des interventions reçues entre-temps. Le calcul compare les règles de décision avec et sans l’effet de la discussion, en gardant ces autres informations dans les deux cas. L’isolement prime toujours. Pour reproduire le test de référence combiné, reprendre les paramètres de l’essai sanitaire, décocher la graine aléatoire et injecter la rumeur dès le démarrage.

Le [guide des analyses Kafka et PostgreSQL](ANALYSES_KAFKA.md) décrit le consommateur facultatif de la phase 4.

Pour lancer le [routage expérimental Laya avec Qwen et le RAG](LAYA_RAG.md), utiliser le mode **Routeur Laya · expérimental**.
