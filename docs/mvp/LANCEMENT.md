# Lancer Yubaba’s Town MVP

## Rejeu hors ligne

Utiliser Windows, Godot 4.7 et les ressources du dépôt importées par l’éditeur. Le journal historique doit être présent sous `data/runs/7a4df63c-5c2e-423e-bbff-e067c2dcaf93/events.jsonl`. Ce fichier appartient aux archives scientifiques locales du projet. Copier une archive de référence vérifiée si la machine de démonstration ne la possède pas.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Economique
```

Le lancement normal utilise 1152 × 720 et le profil Équilibré. Le lancement économique utilise 960 × 600 et coupe les ombres directionnelles. F6 permet de changer de profil en jeu. Le rejeu utilise les événements archivés et le tableau de bord désactive ses commandes de simulation et d’injection.

## Direct

Utiliser l’environnement Python existant et sa dépendance `confluent-kafka==2.16.0`. Docker Desktop et le conteneur Kafka du projet sont nécessaires. Les ports locaux utilisés sont 9092 pour Kafka, 8780 pour l’API et 8765 pour le pont Godot. En mode hybride, Ollama répond sur 11434 avec le modèle local affecté à l’habitant.

```powershell
docker compose up -d kafka
.\.venv\Scripts\python.exe -B backend/preparer_kafka.py
.\.venv\Scripts\python.exe -B backend/serveur.py
```

Dans un deuxième terminal.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Mode Direct
```

Dans **Simulation**, sélectionner **Règles**, sept habitants et **Synchrone**, puis cliquer sur **Démarrer**. Laisser le run se terminer ou demander l’arrêt dans le tableau de bord. Les nouveaux runs sont archivés dans `data/runs/`. Pour lancer la scène historique, ouvrir explicitement `main.tscn`.

Le contrôle technique direct automatisé s’exécute avec `.\.venv\Scripts\python.exe -B tools/valider_mvp_direct.py --hybride` lorsque Kafka est prêt et les ports 8780 et 8765 sont libres. Il utilise une copie du backend et une base séparée sous `.godot/`.
