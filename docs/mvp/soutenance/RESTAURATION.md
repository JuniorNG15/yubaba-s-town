# Restaurer la sauvegarde locale du MVP

La sauvegarde associe un export Git du commit de stabilisation, les quatre fichiers scientifiques avec empreintes vérifiées et les supports de soutenance. Le projet Godot, le script de lancement, les GLB et leurs images importables, les sources Blender, le backend et les configurations du projet font partie de l’export. La zone témoin et la scène historique restent disponibles.

1. Vérifier le SHA-256 du ZIP avec le fichier `.sha256` fourni à côté. Extraire dans un nouveau dossier.
2. Retrouver **Godot 4.7.2** pour Windows. Ouvrir `project.godot` et attendre l’import. Le dossier `data` est exclu de l’import de l’éditeur et reste accessible au jeu.
3. À la racine extraite, lancer `powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Economique`. Pour une autre installation de Godot, ajouter `-Godot "C:/chemin/godot.exe"`. Le rejeu utilise les GLB, leurs ressources et le journal de référence.
4. Pour le direct, retrouver Python **3.14.3** et recréer l’environnement virtuel avec `requirements.txt`, qui fixe `confluent-kafka==2.16.0`. Kafka écoute sur 9092, l’API sur 8780 et le pont Godot sur 8765. Le conteneur testé utilise `apache/kafka@sha256:77e3df9054047a88b520d0cc46e16696d3b22022e1d580aeccd2632df6532837`. Ollama sur 11434 et le modèle local `qwen2.5:1.5b-instruct` servent à la variante hybride.
5. Le dossier `SOUTENANCE` contient les supports et leurs guides. Le fichier d’empreintes nomme les quatre chemins scientifiques depuis la racine de l’archive.

Les installations de logiciels, l’environnement virtuel, les conteneurs et volumes Docker, les poids Ollama, les caches et les configurations personnelles des services sont à retrouver sur la machine de restauration. Conserver ensemble SQLite, WAL et SHM si la base scientifique doit être restaurée.
