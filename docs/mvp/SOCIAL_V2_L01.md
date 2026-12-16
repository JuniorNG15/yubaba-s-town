# Social V2 L01

## Comparer les deux démonstrations

Démarrer Kafka, préparer le topic et laisser le serveur Python ouvert depuis la racine du dépôt.

```powershell
docker start kafka
.\.venv\Scripts\python.exe -B backend/preparer_kafka.py
.\.venv\Scripts\python.exe -B backend/serveur.py
```

Ouvrir le projet dans Godot et lancer avec **F5**. Dans **Simulation → Modèle social**, choisir **V2 · démonstration avec objection**, puis cliquer sur **Démarrer**. Ces préréglages utilisent sept habitants, le mode Règles synchrone et la graine 3698 sur 40 tours. Consulter **Discussions** au tour 24, puis la décision du tour 25. Relancer avec **V2 · démonstration sans objection** pour comparer. Ollama est facultatif pour le MVP et absent de ce scénario.

| Variante | Croyance de Tomas au tour 24 | Destinations admissibles au tour 25 | Destination |
|---|---:|---|---|
| Avec objection | 50,00 % → 50,66 % | Marché | Marché |
| Sans objection | 50,00 % → 49,81 % | Marché, Puits | Puits |

Ilse objecte que les symptômes observés par Mara ne permettent pas de déterminer la cause. Cela écarte l'indice en faveur des contacts qui contrebalance la rumeur. La différence franchit le seuil de l'évitement du puits et modifie la destination choisie.

**V2 · intervention manuelle** permet de diffuser soi-même une rumeur du puits depuis **Intervenir**, avec la population choisie. Tomas reçoit la rumeur au prochain tour. Elle peut ensuite circuler au fil des rencontres, avec sa provenance originale. Chaque échange dans un lieu public comprend une affirmation, une question, un élément de preuve ou l'expression d'un doute, une objection et une conclusion. Le modèle **Historique** conserve la diffusion globale du MVP et reste la sélection par défaut.

## Calcul et interprétation

Les preuves sont pondérées par leur fiabilité, leur pertinence, leur incertitude, la confiance envers la source et sa crédibilité thématique. Ces facteurs sont normalisés. Une objection recevable réduit le poids de l'argument qu'elle vise. Chaque provenance contribue au plus une fois par croyance révisée chez Tomas. La moyenne signée des contributions est multipliée par la résistance de la croyance et le gain maximal de 0,15. Les répliques du lot sont produites par des règles et la crédibilité thématique reste neutre. Les coefficients sont des hypothèses de travail.

Le lien comportemental compare les options et le choix avec et sans la contribution de la discussion, en conservant le même état du tirage et en appliquant l'oubli. L'attribution couvre l'évitement du puits et la prudence liée aux contacts au tour suivant. Les fermetures et décisions prioritaires conservent leurs effets. Une mise à jour intermédiaire qui empêche d'isoler la contribution est signalée.

## Contrôles

La démonstration avec objection a été publiée sur un topic Kafka de validation et vérifiée depuis une base d'essai isolée. Godot a décodé le journal réel et affiché la discussion et le lien causal en mode headless. Le fichier de configuration du producteur est [social_v2.json](../../config/social_v2.json).

Microbenchmark du L01 initial, avant généralisation des discussions. Mesure Python locale sur 25 répétitions de 40 tours par cas, hors Kafka et affichage. Mesure mémoire sur une répétition avec `tracemalloc`.

| Cas | Moyenne / P95 / max par tour | Pic des allocations Python | Événements métier sur 40 tours |
|---|---|---:|---:|
| Historique | 0,119 / 0,173 / 0,521 ms | 299 Kio | 1 650 |
| V2 sans débat | 0,161 / 0,297 / 1,345 ms | 300 Kio | 1 650 |
| V2 avec débat | 0,125 / 0,200 / 0,613 ms | 300 Kio | 1 645 |

Ces mesures dépendent de la machine et de l'activité concurrente. Elles couvrent les événements émis par le simulateur. Le test Kafka avec l'enveloppe, les initialisations et les événements de fin de tour en compte 1 735. La fluidité en fenêtre sur Intel Iris Xe reste à mesurer.
