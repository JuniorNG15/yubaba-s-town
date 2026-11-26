# Reprise : preuves et limites

Mise à jour après remise en service d'Ollama : une première campagne réelle
règles/hybride ± RAG est terminée (20 runs, 200 décisions LLM valides, aucun
repli). Voir [le bilan détaillé](evaluation_llm.md). Les mentions d'Ollama absent
ci-dessous décrivent l'état antérieur ; la campagne complète comparant aussi
les dates de démenti et l'annotation humaine restent à faire.

## Résultats vérifiés le 16 novembre 2026

- 64 tests Python réussis, sans dépendance à Kafka ou Ollama pour les tests unitaires.
- Deux tests Godot réussis : lecture/filtrage/déduplication et tableau de bord.
- Chaîne réelle Python → Kafka → pont → Godot 3D validée jusqu'au SIR final.
- Scénario à règles de 40 tours : S=5, I=0, R=2 pour la graine 42.
- Scénario asynchrone à règles + RAG exécuté et livré : S=4, I=0, R=3.
- Rejeu du run enregistré, via Kafka et Godot, sans nouvel appel au moteur/LLM.
- API réelle : démarrage à huit habitants, démenti appliqué, arrêt coopératif avant
  le tour 40 et même SIR final dans Godot.
- Mode hybride dégradé réel : huit tours sans Ollama, deux tentatives d'appel,
  deux incidents tracés, repli sur règles et livraison Kafka sans erreur.
- Pic de 1 000 événements Kafka, redémarrage du consommateur après écriture
  durable mais avant commit du dernier offset : 1 001 lectures, un doublon
  ignoré, aucune perte parmi les 1 000 séquences uniques.
- 40 simulations exploratoires : règles ± RAG, cinq graines et démenti absent
  ou publié aux tours 3/10/20 ; résultats individuels et dispersion exportés.

Les rapports automatisés sont dans `data/validation_demo.json`,
`data/validation_api.json`, `data/validation_robustesse.json`. Le rapport démo
correspond au dernier lancement et conserve commandes, sorties et codes retour.
Les anciens runs restent dans SQLite et `data/runs/`.

Les tests graphiques ont été exécutés sans fenêtre : la logique et le chargement
de la scène sont validés, mais la lisibilité visuelle doit encore être vérifiée
en ouvrant Godot normalement.

## Objectifs et validation par phase

| Phase | Objectif et test de validation | Situation |
|---|---|---|
| 9 | Même santé pour les trois stratégies, contacts et information séparés, mémoire/RAG testés | Moteur consolidé ; dialogues à règles textuels, dialogue LLM libre restant |
| 10 | Rythmes distincts, instantanés sans futur, délais réels et secours testés | Implémenté et testé ; mesure des appels abandonnés à compléter |
| 11 | Démarrer, injecter, arrêter, observer les événements jusqu'à Godot | API et logique testées réellement ; contrôle visuel humain restant |
| 12 | Journal durable, projections et rejeu identique sans LLM | Validé pour les runs publiés ; reprise automatique après crash non implémentée |
| 13 | Comparaisons avec dispersion, charge et dégradation | Baseline et robustesse vérifiées ; vraie campagne hybride bloquée par l'absence d'Ollama |
| 14 | Graphiques et explication défendable | Exports et documentation présents ; conclusions finales et soutenance après campagne hybride |

Il n'est donc pas affirmé que toutes les phases sont entièrement terminées.
Les validations LLM simulées dans les tests ne sont pas des résultats d'un modèle.

## Lecture prudente des premiers résultats

Pour les cinq graines exploratoires, les moyennes d'habitants touchés sont :

| Variante | Sans démenti | Tour 3 | Tour 10 | Tour 20 |
|---|---:|---:|---:|---:|
| Règles sans RAG | 3,4 | 3,6 | 3,6 | 3,4 |
| Règles avec RAG | 3,6 | 3,4 | 3,4 | 3,6 |

Ces écarts faibles sur sept habitants ne démontrent aucun bénéfice sanitaire.
La date du démenti modifie les croyances, mais les contacts et le hasard restent
déterminants. Examiner les CSV et bandes interquartiles, pas seulement ces moyennes.
Une même graine assure la répétabilité d'une configuration à règles ; après
divergence des comportements, elle ne garantit pas des contacts ou tirages appariés.

Cette campagne exploratoire tourne directement sur le moteur. Avant de retenir
des résultats définitifs, exécuter et archiver la campagne par le même chemin
Kafka/SQLite que la démonstration, en conservant toutes les sorties LLM.

## Travail restant, dans l'ordre

1. Ouvrir la scène 3D et vérifier les contrôles et courbes sur l'écran utilisé.
2. Décider de rétablir Ollama et confirmer le modèle réellement disponible.
3. Tester un run hybride réel court avant toute longue campagne. Mesurer validité,
   latence, tokens, erreurs et comportement ; ne pas transférer les scores du vieux prompt.
4. Compléter la journalisation des appels asynchrones abandonnés et la mesure
   du retard transport/affichage. La date `processed_at` seule ne suffit pas à
   mesurer la fraîcheur d'une courbe réellement affichée.
5. Archiver au moins cinq runs par configuration officielle via Kafka/SQLite,
   avec le même corpus, les mêmes paramètres et des journaux complets.
6. Annoter un échantillon de décisions pour les sorties de rôle et la pertinence
   RAG ; l'heuristique de phrases ne remplace pas cette évaluation.
7. Finaliser les dialogues génératifs si exigés par le jury, puis réévaluer
   les délais et le coût ; les échanges actuels sont des dialogues à règles.
8. Refaire les graphiques, choisir les résultats et compléter la présentation.

## Trame de soutenance

1. Problème fictif, deux processus distincts : maladie et information.
2. Architecture : ce que font Python, Kafka, SQLite, Godot et Ollama.
3. Démonstration à règles, intervention, puis rejeu sans LLM.
4. SIR et contacts : paramètres, récupération géométrique et graine.
5. Profils, croyances, confiance, mémoire et récupération documentaire.
6. Cohérence temporelle, erreurs et secours.
7. Protocole comparatif, résultats individuels et dispersion.
8. Limites : modèle simplifié, faible population, corpus construit par les auteurs,
   petits modèles, prompts sensibles, absence de validité prédictive humaine.

Aucun ajout ni commit Git n'a été effectué pendant cette reprise.
