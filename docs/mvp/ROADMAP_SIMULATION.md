# Feuille de route de la simulation sociale

Une étape est livrée avec un test manuel. La suivante démarre après validation explicite de l’étape livrée. Ce tableau sert de suivi.

| Étape | Statut | Livraison et vérification |
|---|---|---|
| **1. Simplifier le lancement** | **Validée** | Lancer une partie santé étendue + V2 depuis **Démarrage → Jouer**. Ouvrir **Expérimenter** pour retrouver les modes et les réglages. Vérifier que la pause est réglable aussi en Historique et que les options imposées par un mode sont expliquées. Le rejeu local reste accessible par son lanceur. |
| **2. Reprendre une discussion plus tard** | **Validée** | Un habitant cite un échange qui a réellement eu lieu lors d’un tour précédent. Le joueur ouvre cet échange depuis la nouvelle discussion, avec sa conclusion et ses preuves. |
| **3. Donner des raisons d’agir** | **Validée** | Ajouter un premier objectif lié au rôle. Tester une situation où Tomas pèse son activité au marché et une prudence sanitaire, puis vérifier le motif du choix dans sa fiche. |
| **4. Suivre une rumeur** | **Validée** | Consulter l’origine, les relais, les changements de croyance et les décisions liées. Sélectionner un relais ouvre l’échange concerné. |
| **5. Enrichir les répliques avec Ollama** | **À valider** | Faire choisir à Ollama une formulation de la demande de provenance au premier relais d’une rumeur. Vérifier la variante affichée, la latence et le repli. |

## Vérifier manuellement l’étape 5

Démarrer Ollama avec le modèle installé `qwen2.5:1.5b-instruct`, puis redémarrer l’API et Godot. Choisir **V2 · intervention manuelle** ou **Santé étendue · discussions V2**. Cocher **Formulation Ollama (essai limité)** et injecter une **Rumeur puits**. Au premier relais, ouvrir l’échange depuis **Rumeurs**. La fiche affiche la variante choisie, le modèle et la durée, ou l’indication de repli.

Le test réel a obtenu « D’où vient cette information ? » au tour 2 en 7,2 s. Ollama choisit parmi des formulations autorisées de la question de provenance. Le contenu brut de la rumeur, les preuves, les conclusions, les croyances et les décisions restent traités par Python. Deux appels sont permis par partie, pour des origines différentes, et un appel peut attendre jusqu’à douze secondes. Après un échec, la partie poursuit avec les formulations standard.

## Vérifier manuellement l’étape 1

1. Démarrer Kafka et l’API du projet depuis la racine, puis lancer le projet avec **F5**.
2. Dans **Démarrage**, cliquer sur **Jouer · santé étendue et discussions**. Attendre les premiers tours. Vérifier les états dans **Bilan** et les échanges dans **Discussions**.
3. Arrêter la partie ou attendre la fin. Cliquer sur **Démarrage → Expérimenter**, choisir **Historique**, régler la pause à **4 secondes** et démarrer. Vérifier que le rythme et les stratégies restent sélectionnables.
4. Pour le rejeu de référence, lancer `lancer_mvp.ps1 -Economique` depuis la racine. [Guide de lancement](LANCEMENT.md)

Les boutons et le réglage de pause sont couverts par `test_tableau_bord.gd`.

## Vérifier manuellement l’étape 2

Redémarrer l’API Python et relancer Godot avec **F8**, puis **F5**. Lancer une nouvelle partie avec **Santé étendue · discussions V2** ou **V2 · intervention manuelle**. Dans **Discussions**, ouvrir un échange marqué **Reprend un échange du tour…**, puis cliquer sur **Voir l’échange précédent**.

Pour suivre un cas contrôlé, choisir **Santé étendue · discussions V2**, désactiver la graine aléatoire, régler la graine à **0**, puis choisir **12 habitants**, **35 tours**, **bêta 0,65**, **gamma 0,15** et **Aucune fermeture**. L’essai automatisé injecte une rumeur au démarrage et retrouve un premier rappel dès le tour 2. Les rappels utilisent les douze derniers échanges reçus par l’auditeur. Ils conservent l’hypothèse, la conclusion et l’identifiant de la discussion antérieure. Le rappel sert de contexte aux répliques. Les preuves sont évaluées selon leur provenance et leur poids habituels.

Le test de rejeu rejette un rappel vers un échange inexistant. Le test Godot vérifie la navigation vers l’échange précédent.

## Vérifier manuellement l’étape 4

Lancer **V2 · intervention manuelle** ou **Santé étendue · discussions V2**. Dans **Intervenir**, saisir un message et cliquer sur **Rumeur puits**. Dans **Rumeurs**, vérifier l’origine et le premier destinataire au tour suivant. Laisser avancer la partie jusqu’à un relais, puis le sélectionner pour ouvrir les répliques dans **Discussions**. Plusieurs injections apparaissent séparément. Si aucune rencontre ne transmet la rumeur, la liste reste vide.

Les valeurs affichées sont les variations observées pendant l’échange. Une décision liée apparaît quand le moteur a établi ce lien et que la rumeur a contribué au calcul de la croyance. D’autres preuves peuvent aussi avoir pesé dans le même échange.

## Vérifier manuellement l’étape 3

Redémarrer l’API Python et Godot. Dans **Simulation**, choisir **Santé étendue · discussions V2**, puis laisser **Tomas tient son étal** coché. Utiliser **12 habitants**, **graine 0** avec la graine aléatoire décochée, **bêta 0,65**, **gamma 0,15**, **Aucune fermeture**, et une pause de **4 secondes** pour lire les fiches. Sélectionner Tomas dès le premier tour.

Dans le scénario contrôlé, Tomas va au marché au tour 1 et reporte l’ouverture au tour 2. La fiche affiche l’objectif, la raison, le risque perçu et le seuil de l’étal. Lorsque le marché est ouvert, un risque inférieur à 40 % peut faire du marché sa destination prioritaire pour y tenir son étal. À partir de 40 %, il en reporte l’ouverture. À faible risque, une fois déjà au marché, il peut reprendre ses déplacements habituels. L’isolement, les symptômes et les fermetures conservent leur priorité. Le seuil est une règle de simulation configurable dans le code.
