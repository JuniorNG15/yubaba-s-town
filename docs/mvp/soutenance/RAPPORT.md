# Rapport de gel — Yubaba’s Town MVP V1.0

Le gel part de `1d4241d`. Le commit local de stabilisation `f3f0e2897143d3a48b3197e89f56b2f39b5e25c2` corrige l’affichage du délai réseau. Le tableau de bord indiquait l’âge du journal comme un délai de réception en rejeu. Il affiche désormais « Délais réseau non mesurés en lecture locale ». Le calcul des événements, le transport, les archives et la mesure en direct sont préservés.

## Endurance et tests

L’essai utilise Godot 4.7.2, Iris Xe, Compatibility/OpenGL, 960 × 600 et le profil Économique. Il répète le rejeu jusqu’au bilan, contrôle les boutons de pause et de reprise, les trois vitesses, les sept sélections, les fiches, les quatre vues et le suivi. Chaque cycle doit produire onze points sur les courbes et S=5/I=0/R=2 au tour 10. Les compteurs Godot sont relevés en fin de cycle et la mémoire du processus toutes les dix secondes. [Journal d’endurance](endurance.log) · [Mémoire échantillonnée](memoire.csv)

Le test final a duré **15 min 06 s** et s’est terminé avec le code 0 après **45 rejeux complets, 676 contrôles et 315 changements de vue**. Le P95 du temps d’image est de **30,6 ms**. Le pire relevé est de 218,3 ms. Aucun plantage, blocage ni erreur de script n’est apparu pendant le test. Les essais partiels précédents sont conservés à part.

Sur 92 échantillons, le pic de RAM résidente est de **538 Mio**. La mémoire privée médiane passe de **371 Mio** entre 2 et 4 minutes à **374 Mio** en fin d’essai. Les compteurs alternent avec les mêmes états de scène, entre 796 et 805 nœuds, et restent à 277 ressources en fin de cycle. Cette série ne montre pas d’accumulation progressive.

Les neuf tests Godot et les 89 tests Python passent. Les quatre empreintes scientifiques correspondent aux références du dossier de phase 04. [Validation automatisée](validation-automatisee.log)

## Lancement et démonstration

Lancer depuis la racine du projet.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Economique
~~~

Le lancement exact a ouvert une fenêtre utilisable avec Kafka, l’API et le pont arrêtés. Les seize relevés du processus indiquent zéro socket TCP ou UDP. Ollama était disponible sur le poste et le rejeu ne l’a pas sollicité. Le lanceur direct, le topic Kafka à une partition et la réponse de l’API locale ont également été vérifiés. [Contrôle hors ligne](lanceur-hors-ligne.log) · [Preuve des lanceurs](lanceurs.log) · [Scénarios A et B](../DEMONSTRATION.md)

Le nouvel essai direct en mode Règles confirme 359 événements et un bilan Godot de S=5/I=0/R=2. À froid, l’appel Ollama a expiré après environ 22,2 s et le repli a permis de terminer le run hybride. Le préchauffage proposé dans le guide a répondu en 3,3 s. L’essai hybride préchauffé a terminé avec 98 événements et **deux décisions Ollama valides**, en 18,8 et 11,5 s. Le scénario A reste le parcours principal de soutenance. [Bilan direct du gel](validation-directe.log) · [Validation du MVP](../VALIDATION_MVP.md)

## Supports consommables

[Vidéo de secours](secours_mvp.avi) · [Vue aérienne](aerienne.png) · [Place centrale](place.png) · [Sept habitants](habitants.png) · [Immersion](immersive.png) · [Fiche d’Ilse](fiche.png) · [Tableau de bord](tableau_bord.png)

Les vues proviennent de la scène Godot. La vidéo muette dure **2 min 24 s**, en 960 × 600 à 8 i/s. Son index AVI et les dimensions des images sont contrôlés. L’ouverture dans le lecteur multimédia Windows WPF confirme sa durée. Le plan des sept habitants est identifié comme un portrait de groupe. Les autres plans montrent le village et le rejeu, avec les états du journal. [Vérification de la vidéo](video-verification.log) · [Restauration](RESTAURATION.md)

## Limites

Les pointes de temps d’image en immersion et le chargement au premier appel Ollama restent possibles. Le scénario A dépend du journal archivé, présent dans la sauvegarde locale. Le scénario B requiert la pile de services et peut revenir aux règles ou au rejeu selon le service indisponible.

## Sauvegarde

Paquet local `livraison/YubabasTown-MVP-V1.0-soutenance.zip` avec son fichier `.sha256`. Il contient le commit applicatif stabilisé, les archives scientifiques de référence et les supports de présentation. Les dépendances et les étapes de restauration sont détaillées dans le guide. [Restauration](RESTAURATION.md)
