# Architecture et contrats — reprise de novembre 2026

## Objectif et séparation des responsabilités

```mermaid
flowchart LR
  UI[Godot 3D et tableau de bord] -->|HTTP local 8780| API[Serveur de commandes]
  API --> M[Moteur Python indépendant]
  M --> D[Décisions règles ou LLM]
  D --> R[RAG lexical et mémoire individuelle]
  D --> O[Ollama facultatif au lancement]
  M --> P[Producteur central]
  P --> DB[(SQLite : événements et projections)]
  P --> K[Kafka : topic à une partition]
  K --> B[Pont consommateur]
  B -->|TCP JSON-lines 8765| UI
```

Les habitants n'importent pas Kafka. Godot n'exécute ni les règles sanitaires ni
les appels LLM. Les décisions produisent des déplacements ; seuls les contacts
produits par le moteur sanitaire rendent une infection possible.

Les agents à règles sont autonomes et fonctionnent sans Ollama. Le RAG est BM25
en Python pur, choix adapté à un corpus de 24 documents et à une mémoire limitée.
Il ne s'agit pas d'une imitation d'une base vectorielle : c'est une récupération
lexicale réelle, avec ses limites de vocabulaire.

## Données séparées

| Données | Support et rôle |
|---|---|
| Transport | Kafka `evenements-monde-v1` |
| État actif | Objets du moteur Python |
| État durable projeté | SQLite `current_agents` |
| Historique complet des runs publiés | SQLite `events` + export JSONL par run |
| Mémoire individuelle | Mémoire courte bornée, archives consultables, table `memories` pour souvenirs publiés |
| Décisions et documents récupérés | SQLite `decisions`, `retrievals`, événements `appel_llm` |
| Corpus RAG | `data/corpus.jsonl`, distinct des événements |
| Résultats exploratoires | CSV/JSON/SVG dans `data/experiences/` |
| Sources des indicateurs | SQLite `metric_sources` |

Les archives individuelles permettent de retrouver un souvenir sorti de la
mémoire courte. Les prompts reçoivent quatre souvenirs sélectionnés au maximum,
jamais la totalité des archives. La sélection est une heuristique lexicale
explicite, non un modèle d'embedding. La table historique conserve aussi les
conversations, même si elles ne deviennent pas toutes un souvenir important.

## Contrat v1

Tous les événements publiés par le nouveau producteur possèdent :

```json
{
  "event_id": "UUID unique",
  "event_type": "decision",
  "schema_version": 1,
  "run_id": "identifiant-du-run",
  "agent_id": "corvale-003",
  "sim_time": 3,
  "processed_at": "2026-11-16T14:00:00+00:00",
  "sequence": 42,
  "payload": {
    "tour": 3,
    "habitant": "Ilse",
    "type": "decision",
    "choix": "Maison",
    "regle": "R2_prudence",
    "detail": "pression supérieure au seuil"
  }
}
```

Les champs métier sont également présents à plat pour les lecteurs historiques.
Le contrat exige leur cohérence. `agent_id` est indépendant du nom affiché.
Pour les événements collectifs, il vaut `Monde`, `Conseil` ou `Dispensaire`.
`sim_time` est exprimé en **tours**, y compris les dates de début/coupure des
décisions asynchrones. Les latences sont exprimées séparément en secondes/ms.
`processed_at` est l'heure réelle de mise en enveloppe par le producteur, pas
l'heure de réception dans Godot.

Types : `init`, `contact`, `contamination`, `guerison`, `deplacement`, `decision`,
`decision_started`, `conversation`, `croyance`, `confiance`, `souvenir`, `rag`,
`publication`, `mesure`, `injection`, `appel_llm`, `erreur_technique`,
`indicateurs`, `tour_fin`, `run_fin`.

| Topic | Producteur | Consommateurs |
|---|---|---|
| `evenements-monde-v1` | Producteur central ou outil de rejeu | Pont Godot |
| `validation-demo-<uuid>` | Producteur central ou rejeu | Pont isolé du test |
| `charge-<uuid>` | Validation de charge | Consommateur de validation avec reprise |

L'ancien topic `evenements-monde` est conservé et n'est plus utilisé par la
nouvelle démonstration. Aucun topic existant n'a été supprimé.

## Ordre, doublons et erreurs

Une partition unique par topic assure l'ordre global reçu. La clé est le run,
la séquence augmente strictement à partir de zéro. Le producteur Kafka utilise
l'idempotence. Le pont et Godot filtrent le run et dédupliquent les identifiants.
SQLite impose l'unicité des événements/séquences et rejette les conflits.

Les sources d'un indicateur comprennent les événements de son tour et le point
précédent du même indicateur. `Store.sources_indicateur` remonte récursivement
jusqu'aux événements initiaux : c'est une dépendance conservatrice de l'état,
pas une attribution causale statistique à chaque contact individuel.

Godot attend `tour_fin` et les séquences manquantes avant d'appliquer un tour.
Un événement versionné arrivé après la clôture d'un tour déjà appliqué est
refusé. Le pont ignore les messages invalides en les signalant dans son log.
Les erreurs de livraison interrompent le producteur avec un code non nul ;
aucun succès n'est annoncé pour une file Kafka non vidée.

SQLite est écrit avant la publication Kafka : il n'y a pas de transaction
distribuée SQLite/Kafka. Un crash peut laisser un journal incomplet ou des
événements enregistrés mais non livrés. Le rejeu refuse un run sans `run_fin`.
Il n'existe pas encore de reprise automatique d'une boîte d'envoi après crash.
La garantie est une déduplication explicite, pas un « exactly once » global.

## Modèle SIR

- Une paire de personnes dans le même lieu public produit un contact par tour.
- Les maisons représentent des foyers distincts : aucune contamination domestique
  n'est modélisée.
- Un susceptible exposé à `n` infectés est infecté avec probabilité
  `1 - (1 - beta)^n`. Les nouveaux infectés ne retransmettent pas dans le même tour.
- Chaque infecté déjà présent récupère avec probabilité `gamma` par tour.
- La durée suit une loi géométrique : moyenne `1/gamma` tours si `gamma > 0`.
  `gamma=0` désactive la guérison ; `gamma=1` la rend certaine au prochain tour.
- Une infection enregistre ses contacts sources et une attribution de source
  fondée sur le tirage, sans prétendre identifier une cause médicale réelle.

Le scénario unifié démarre avec sept habitants, dont Oren et Silan, deux ouvriers
infectés. La population est configurable de 7 à 200. Les anciens scripts gardent
leurs valeurs historiques à cinq habitants/un infecté pour comparaison.

## Information et RAG

Les échanges utilisent un instantané des convictions avant les conversations :
une information reçue ne peut pas être retransmise en cascade au même tour.
Les dialogues à règles possèdent des phrases prédéfinies ; ce ne sont pas des
conversations génératives libres par LLM.

Les documents visibles ont `jour <= tour_de_decision`. Les étiquettes `verite`
et `tags` servent à l'évaluation, pas aux décisions ou à la mise à jour des
croyances. `AFFIRMATIONS` est une annotation éditoriale explicite du sens de
quelques documents, pas un oracle donnant leur vérité. Une rumeur fausse peut
donc renforcer une croyance erronée. Un document déjà lu ne renforce pas à
nouveau artificiellement la croyance à chaque tour.

Les documents passent d'abord par une mise à jour transparente selon la source,
puis le LLM reçoit les croyances, le profil, les souvenirs et les textes retrouvés.
Le RAG fonctionne aussi avec les agents à règles : il est indépendant du LLM.

## Synchrone et asynchrone

En synchrone, tous les agents prennent leur décision au même tour ; le temps
réel avance pendant les appels. En asynchrone, les rythmes individuels sont
différents et les appels partent sur des instantanés profonds, avec au maximum
deux tâches LLM. Les résultats ne sont applicables qu'à partir d'un tick suivant.
Un lieu fermé entre-temps est vérifié au moment de l'application.

Une deadline réelle dépassée déclenche un secours, et le résultat tardif est
ignoré. Ce dépassement est distinct d'une utilisation d'information future.
Les tâches HTTP actives ne peuvent pas être tuées par Python ; leur timeout
socket limite les opérations mais ne constitue pas une garantie temps réel dur.
Les compteurs d'appels/tokens fusionnés excluent encore les réponses abandonnées :
la mesure complète de consommation asynchrone reste à finaliser.

## Indicateurs définis avant la nouvelle campagne

Explication principale = contacts si `croyance_contact >= croyance_puits`, sinon
puits. L'égalité est explicitement classée « contacts ».

- **Accord** : proportion dans le camp majoritaire.
- **Exactitude** : proportion dont l'explication principale est « contacts »,
  conformément à la vérité du monde fictif.
- **Contexte commun** : accord × exactitude, heuristique annoncée comme telle.
- **Rumeur** : proportion avec croyance puits >= 0,5.
- **Comportement** : proportion actuellement à la maison.

Un consensus entièrement faux a un accord de 1 et une exactitude de 0. Le contexte
commun vaut alors 0. Les expériences, l'interface et le moteur utilisent la même
fonction. Le pic SIR inclut le tour initial et sa date est le premier maximum.

Les erreurs LLM distinguent indisponibilité, timeout, quota, modèle absent,
réponse invalide et choix interdit. La détection de sorties de rôle explicites
est une heuristique de phrases, pas une évaluation sémantique complète. Une
annotation humaine restera nécessaire pour le taux de sortie de rôle défendable.

Le rappel RAG standard est désormais `pertinents retrouvés / pertinents visibles`.
Le score historique plafonné est conservé sous un autre nom. Les résultats de la
phase 8 restent historiques et ne doivent pas être renommés rétrospectivement.
