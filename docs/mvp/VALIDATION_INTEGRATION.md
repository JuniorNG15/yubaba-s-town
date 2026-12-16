# Validation de la branche d’intégration

La branche `integration/phase-1` réunit le MVP, les discussions V2 et les ajouts de la PR backend. Le chemin direct Godot et le rejeu de référence constituent le périmètre de validation. Le routage Laya, le modèle sanitaire étendu et le stockage d’analyse restent des modes optionnels.

## Intégrité et reproductibilité

Les quatre SHA-256 du ZIP scientifique correspondent aux références de la phase 04. Le journal relu contient 494 événements et se termine à S=5, I=0, R=2. Les tests Godot couvrent le rejeu et les contrôles du tableau de bord.

Pour chaque mode déterministe, cinq graines ont été rejouées deux fois avec 12 habitants, 40 tours et la même intervention. Les graines étaient 0, 7, 42, 3698 et 2026. Les événements métier et les bilans étaient identiques entre les répétitions de chaque configuration. Les différences d’un mode à l’autre restent à interpréter en tenant compte des règles sanitaires et des décisions propres à ce mode.

| Mode | Événements métier par run | Discussions argumentées | Moyenne / P95 / max par tour | Pic Python |
|---|---:|---:|---|---:|
| Historique | 3 619–3 718 | 0 | 0,433 / 0,631 / 1,611 ms | 1 681 Kio |
| V2 | 3 063–3 354 | 364–607 | 0,831 / 1,502 / 6,133 ms | 3 083 Kio |
| Santé étendue | 2 951–3 366 | 0 | 0,453 / 0,822 / 1,264 ms | 1 387 Kio |
| Santé étendue avec V2 | 2 764–3 053 | 206–419 | 0,730 / 1,122 / 4,648 ms | 2 865 Kio |

Les durées couvrent les calculs Python de 200 tours par mode, hors Kafka, interface et LLM. La mémoire est le pic des allocations Python d’un run de graine 42 sous `tracemalloc`, avec conservation en mémoire de ses événements pour la comparaison.

## Godot et Ollama sur le poste cible

Sur Intel Iris Xe et OpenGL Compatibility, le rejeu économique à 960 × 600 a terminé deux cycles en 27,9 s, avec un P95 de 35,4 ms, un maximum de 296,5 ms et un pic observé de 369,3 Mio de mémoire résidente pour le processus. Les deux cycles se terminent à 277 ressources Godot. Il s’agit d’un essai court du rejeu, sans mesure de la mémoire GPU partagée ni qualification d’endurance de la pile complète.

| Parcours Laya | Graine | Réponses Qwen appliquées | Latences S2 / S1 | Routage | Rejeu |
|---|---:|---:|---|---|---:|
| Vectoriel | 42 | 2 | 22,8 / 19,2 s | 2 réponses Laya | 56 événements |
| BM25 | 7 | 2 | 27,4 / 18,5 s | 1 réponse Laya, 1 repli heuristique | 76 événements |

Le second essai a satisfait le contrôle des décisions Qwen et le rejeu. Son contrôle initial demandait zéro repli du routeur et a donc signalé l’écart. Les deux expériences diffèrent par la graine et la récupération documentaire, ce qui empêche d’attribuer les écarts de latence au seul type de RAG. Les raisons Qwen peuvent contredire la destination choisie, même lorsque la destination est autorisée. Le mode reste expérimental.

La suite Python de 105 tests et les neuf tests Godot passent. Le contrôle HTTP des demandes rejetées a été répété quinze fois après la correction d’une fermeture prématurée de socket sous Windows pour les corps de taille bornée.

## Exploitation

- [Démarrage du MVP et des modes sanitaires](LANCEMENT.md)
- [Analyse Kafka et PostgreSQL](ANALYSES_KAFKA.md)
- [Laya, Qwen et comparaison documentaire](LAYA_RAG.md)

Le jalon du direct intégré est `5b0829b`, et la sauvegarde du V2 d’origine est `a6e0041` sur `refonte/monde-vivant-3d`. Pour retrouver un état antérieur, utiliser une copie de travail distincte au commit choisi. Le ZIP de soutenance fournit les données scientifiques à restaurer.

La branche est prête pour revue avant fusion avec le mode historique comme référence et les nouveaux modes activés explicitement. Une comparaison scientifique plus large et une mesure d’endurance du direct sur la pile complète restent ouvertes.
