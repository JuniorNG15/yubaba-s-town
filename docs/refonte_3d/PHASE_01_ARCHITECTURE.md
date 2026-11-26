# Phase 01 — Lecture, tours et état de présentation Godot

## Référence sécurisée

La phase 00 a été validée par le propriétaire. La sauvegarde privée a été créée dans `C:\Users\Samsung\Documents\YubabaTown_Backups\reference-20261126-170218`. Le disque disposait de 30 311 374 848 octets libres avant copie. La sauvegarde contient 1 210 fichiers et 452 995 529 octets hors manifeste, dont les métadonnées Git, les fichiers de travail et les archives. Les caches, l’environnement virtuel et les dossiers d’outils locaux ont été exclus. L’ACL du dossier horodaté a été configurée pour le compte Windows courant, avec héritage désactivé.

Les SHA-256 des fichiers sauvegardés ont été comparés aux sources, puis relus sur la copie. SHA-256 de `SHA256SUMS.txt` : `0a641ad251c34c2e03106888d06208670f284829d7142e5c016af97ef46483da`. Une copie temporaire de la base sauvegardée a fourni les 494 enveloppes attendues, identiques au journal JSONL. Les journaux et sources n’ont pas été modifiés pour cette vérification.

Le commit local `7991413` contient les 67 chemins modifiés ou ajoutés du manifeste soumis à validation. `backend/corpus.py` faisait partie des 68 chemins examinés, avec un contenu Git inchangé. Le contrôle d’index a signalé une ligne vide de fin de fichier déjà présente dans le journal de reprise. Les données de campagne restent dans le dossier de travail et dans la sauvegarde. La branche `refonte/monde-vivant-3d` part du commit de référence.

## Avant et après

Avant, `node_3d.gd` pilotait le socket, le décodage, l’ordre des événements, l’horloge de lecture, la projection des habitants et la scène 3D. Le tableau de bord changeait lui-même le filtre de run et reconnectait le socket lors d’un démarrage.

```mermaid
flowchart LR
    TCP["Pont Python · JSON Lines · TCP 8765"] --> Flux["EventStream"]
    Flux -->|"evenement_recu"| Village["node_3d · coordination"]
    Village --> Tours["TurnController"]
    Tours -->|"Lot fermé et ordonné"| Village
    Village --> Etat["PresentationState · agents par ID"]
    Etat --> Registre["LocationRegistry · six destinations"]
    Etat -->|"habitant_modifie / lieu_modifie"| Vue["Village et personnages 3D"]
    Village -->|"evenement_applique / lecture_reinitialisee"| UI["Tableau de bord"]
    UI -->|"changer_run(id)"| Village
    UI -->|"HTTP 8780 · commandes existantes"| API["API Python"]
```

### Composants et interfaces

| Fichier | Responsabilité |
|---|---|
| `godot/core/event_stream.gd` | Connexion et reconnexion sur le port historique, tampon d’octets, découpage LF, décodage et contrôles de l’enveloppe, filtre du run et mémorisation des événements acceptés. `ajouter_ligne()` et `recevoir_octets()` permettent le rejeu ou les tests directs. |
| `godot/core/turn_controller.gd` | Index des lots, curseur de séquence contiguë, tri, cadence, pause, réinitialisation, disponibilité de la fin et rejeu. Un tour 1 ou ultérieur attend également l’application du précédent. |
| `godot/core/presentation_state.gd` | État des habitants indépendant des nœuds 3D. Indexation par `agent_id` et résolution par nom pour les anciens événements. Projette santé, profil, destination, décisions, affectations, croyances, confiance, souvenirs, conversations, documents, indicateurs et courbes. |
| `godot/world/location_registry.gd` | Identifiants de lieu stables représentés par les six clés historiques, et état d’ouverture. Les ancres, scènes et points d’attente pourront se rattacher à ces clés. |
| `node_3d.gd` | Coordonne ces objets et pilote la vue. Les personnages temporaires sont stockés séparément dans `visuels` par identifiant, avec références explicites au corps et à l’anneau. Le tableau de bord reçoit des signaux. Les points d’entrée utilisés pour les validations existantes sont conservés. |
| `tableau_bord.gd` | Délègue le changement de run à `changer_run(id)`. Les commandes HTTP et la mise en page existantes sont conservées. |

## Corrections et compatibilité

- Le curseur démarre à **0** et n’avance que sur une suite contiguë. Par exemple, la réception de 1 à 493 ne permet d’ouvrir aucun tour en l’absence de 0. La fin attend également la dernière séquence. Le tri se fait dans le lot à appliquer, sans rescanner toutes les séquences antérieures.
- Le décodeur rejette une ligne sans accolade de fermeture, cas que le parseur JSON Godot peut accepter. Les fragments TCP restent dans le tampon jusqu’au retour à la ligne.
- Les **55 journaux locaux** sous `data/runs/*/events.jsonl` commencent par une enveloppe v1 de séquence 0. Le test historique synthétique utilisait une numérotation à partir de 1 et réutilisait le même `agent_id` pour deux habitants. Ses assertions ont été conservées et les messages de test ont été alignés sur le contrat réel. Le test des événements historiques plats reste exercé.
- Les compteurs SIR reçus dans le bilan sont normalisés en entiers avant présentation. Un compteur fractionnaire est refusé par le normaliseur. L’égalité directe du dictionnaire de la scène avec le bilan archivé passe. L’archive garde ses octets d’origine.
- Le script de référence recherchait le corps par un nom de nœud implicite et pouvait recréer son matériau à chaque mise à jour. Le visuel référence désormais le corps explicitement, partage un matériau par état et actualise l’indicateur uniquement sur les événements concernés.

## Vérifications

| Exécution | Résultat |
|---|---|
| `python -B -m unittest discover -s backend -p 'test_*.py'` dans `.venv` | 89 tests, 11,953 s, `OK`. |
| Godot sans fenêtre, `test_node_3d.gd` | `echecs=0`, dont trous de séquence intermédiaires, ordre, retard, anciens événements, dialogue et rejeu. |
| Godot sans fenêtre, `test_tableau_bord.gd` | `echecs=0`, dont reconfiguration du run, affectations, courbes, panneau individuel et bilan. |
| Godot sans fenêtre, `test_phase01.gd` | `echecs=0`, snapshots de **22 tours** sur deux lectures. TCP réel en boucle locale avec fragmentation entre les deux octets de « ç », message incomplet, reconnexion, doublon, séquence 0 manquante, pause et reprise. Fermetures, sélection, santé et comparaison SIR vérifiées. |

Le test de non-régression reconstruit les résultats attendus depuis les charges utiles du journal, indépendamment de `PresentationState`. À chaque tour il compare identité, nom, rôle, quartier, lieu, état de santé, confiance, deux croyances, décision, souvenirs récents, stratégie, modèle prévu, conversations, fermetures et indicateurs retenus. La courbe affiche le SIR du tour. Les deux lectures retrouvent **494 enveloppes acceptées, sept habitants, le tour 10, onze points et S=5/I=0/R=2**.

Les tests Godot ont toujours signalé l’erreur Windows de lecture du magasin racine des certificats avec code de sortie 0. Les commandes et la projection ont été testées localement, sans relancer la chaîne Kafka, l’API réelle ou la génération Ollama. Voir le [protocole de rendu](COMPARATIF_RENDERERS.md) pour les essais en fenêtre.

## Fichiers et limites

- **Créés** : les quatre scripts de composants ci-dessus, `test_phase01.gd`, `docs/refonte_3d/mesurer_rendu.gd`, le présent rapport et les résultats du comparatif.
- **Modifiés** : `node_3d.gd`, `tableau_bord.gd`, `test_node_3d.gd`, `REPRISE_TRAVAIL.md`. Le code Python, les scènes, la configuration de rendu et les archives de référence ont été préservés.
- Le tableau de bord conserve ses requêtes HTTP et des accès directs aux panneaux et aux compteurs. La caméra, les ancres de position, la création du décor et des capsules restent dans le script du village. Le flux garde le journal reçu en mémoire pour le rejeu complet. Le lecteur Godot travaille sur les enveloppes déjà validées par le pont Python et contrôle leur structure pour les entrées locales. La validation exhaustive Kafka/Python demeure dans `backend/contrat.py`.
- La préparation de la phase 02 peut partir du registre de lieux et du signal de mise à jour des habitants. Les premières scènes modulaires devront pouvoir reprendre les ancres sans changer les destinations simulées. Garder le run témoin et les mêmes vues pour évaluer les premiers assets.

Message de commit proposé : `refactor: séparer le flux et la projection Godot`.
