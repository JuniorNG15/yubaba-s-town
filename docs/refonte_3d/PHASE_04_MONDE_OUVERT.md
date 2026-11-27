# Phase 04 — Première vallée de Yubaba’s Town

La vallée possède une scène indépendante sous `scenes/world/yubaba_valley.tscn`. Le point d’entrée historique reste dans `main.tscn`. Compatibility/OpenGL est le profil de rendu du projet. [Diagnostic graphique approuvé](DIAGNOSTIC_GRAPHIQUE_PHASE_03.md)

## Lancement et commandes

Depuis la racine du dépôt sous PowerShell.

```powershell
$godot = 'C:/Godot/godot.EXE'
$vallee = 'scenes/world/yubaba_valley.tscn'
& $godot --path . --resolution 1152x720 $vallee -- --rejeu-reference
& $godot --path . --resolution 1152x720 $vallee -- --autonome
& $godot --path . --resolution 1152x720 $vallee -- --rejeu-reference --economie
& $godot --path . --resolution 1152x720 $vallee -- --rejeu-reference --qualite
# Utilise les services directs déjà disponibles
& $godot --path . --resolution 1152x720 $vallee
```

F1 pour le survol, F2 pour la vue immersive, F3 pour suivre Mara et F4 pour l’inspection libre. Flèches ou ZQSD, clic droit maintenu et molette permettent de se déplacer, pivoter et zoomer. F6 change le profil, M sélectionne Mara et H affiche ou masque l’interface. Début recentre la vue. Le mode autonome charge le tour initial du journal local. Le mode rejeu lit le journal complet.

## Plan directeur et terrain

Le plan de 256 × 256 m suit une rivière orientée du nord vers le sud. Le ressaut au nord est suivi d’un bassin. Le quartier haut s’étend à l’ouest sur une terrasse à environ 7,4 m autour de la Maison et de l’École. Le quartier bas se regroupe autour du Marché et du Puits à environ 3,85 m. Le Dispensaire est relié par le sentier sud. Le pont historique relie la place à la rive de l’Atelier. Des crêtes sculptent les versants et trois bandes minérales forment l’horizon hors de la surface jouable. [Plan directeur](previews_04/vallee_plan_directeur.png) · [Carte d’altitude](previews_04/vallee_carte_altitude.png)

- `plan_vallee.gd` combine crêtes, terrasses, profil de la rivière, berges et variations locales. Les jonctions échantillonnent les mêmes hauteurs et normales en coordonnées absolues. Les UV du terrain suivent ces mêmes coordonnées.
- Un pigment de 512 × 512 généré au chargement trace les chemins et les transitions terre-herbe. Il est partagé par les seize maillages. Le détail du tracé est plus fin que le pas géométrique de deux mètres.
- Les seize sols de 64 × 64 m restent en mémoire, soit 32 768 triangles pour le terrain principal. L’horizon n’a ni collision ni navigation. Cette organisation garde le sol et l’horizon continus pendant le chargement de la végétation et des décors.

## Secteurs et navigation

Un identifiant `(x,z)`, une origine mondiale et une graine déterministe établissent chaque secteur. Quatre détails proches sont préchargés. Le point visé par la caméra active les détails à 76 m et les libère au-delà de 104 m. Une instanciation au maximum par passage s’effectue sur le thread principal, avec un pas de traitement de 60 ms. Les mesures consignent les entrées et sorties et le temps de création. `--statique` garde tous les détails, à des fins de comparaison.

Le graphe AStar3D pré-calculé sur une grille de deux mètres couvre la vallée. Son coût favorise les chemins. Il exclut le lit immergé, les emprises et les dénivelés impraticables. La traversée au niveau du pont dispose d’une altitude de marche distincte. Les six lieux, les ancres et les habitants sont permanents. Les décisions et les contacts proviennent des événements de simulation, indépendamment de la caméra et des positions interpolées.

## Eau, végétation et éclairage

- La rivière suit un lit creusé. Le shader opaque module la couleur des berges, les rides et l’écume du bassin. La chute suit la même surface continue, avec un cadre de rochers et un ressaut d’environ 7,6 m. La direction d’animation suit le profil aval. Le maillage fait office de représentation proche et lointaine.
- Les massifs forestiers, prairies, lisières et berges guident les lots par secteur. Les feuillus et roches V1 réutilisent les GLB du projet. Conifères, herbes, fleurs et fougères utilisent des maillages procéduraux simples. Les arbustes reprennent des feuillus redimensionnés et les roseaux des tiges plus hautes. Les exclusions gardent les chemins et les arrivées praticables.
- Le profil Équilibré borne les ombres du soleil à 31 m. Qualité porte cette portée à 53 m. Économie coupe les ombres du soleil. Le ciel est bleu, l’ambiance froide adoucit les zones d’ombre et le soleil reste chaud. Le brouillard teinte les plans lointains. Les feuillus passent à un proxy très léger à 78 m, dont la silhouette reste à raffiner. La Maison et le Marché passent à leur V1 à 57 m.
- Les noms des habitants privilégient la sélection ou Mara en suivi. Les autres noms sont limités à 19 m et espacés à l’écran. Les repères provisoires et les indicateurs de fermeture des lieux sont conservés. Le diagnostic d’inspection affiche les secteurs actifs, les FPS, le temps d’image et les appels.

## Vérification scientifique

Les 89 tests Python, les quatre tests Godot historiques et `test_vallee.gd` ont réussi. Le nouveau test couvre le déterminisme et les raccords, la traversée du pont et des secteurs, le chargement et le déchargement, la persistance des lieux et des habitants, la pause, le rejeu et le changement de run. Il compare les onze projections à la scène historique par identifiant, y compris les souvenirs, décisions, conversations, fermetures et courbes.

Le run `7a4df63c-5c2e-423e-bbff-e067c2dcaf93` aboutit à **494 événements, sept habitants, onze points, tour 10 et S=5/I=0/R=2**.

| Archive | SHA-256 vérifié |
|---|---|
| `events.jsonl` | `8d3f68374aca8aee5dc54ed32ab52319ed938d7eb00adc0741eaa90243a5c756` |
| `corvale.sqlite` | `f960c01d2f8fe3b9582372a1775893f977e4d3b9aaad656ee4e8c5acb50eeaf8` |
| `corvale.sqlite-wal` | `9c4f612c5867e8349875ed1e84f6585417f3d8284b3fba0db66a6f1557e9c76d` |
| `corvale.sqlite-shm` | `7533c084fbf347835de10968717547efa097537fce13c83e854a848893fc3b1b` |

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p 'test_*.py'
foreach ($test in @('node_3d','tableau_bord','phase01','zone_temoin','vallee')) {
    $p = Start-Process $godot -WindowStyle Hidden -PassThru -Wait -ArgumentList @('--headless','--path','.','--script',"test_$test.gd")
    if ($p.ExitCode -ne 0) { throw "Échec de test_$test.gd" }
}
```

## Mesures et captures

```powershell
$mesurer = 'tools/art_pipeline/validators/mesurer_vallee.ps1'
powershell -NoProfile -ExecutionPolicy Bypass -File $mesurer -Essai Captures
powershell -NoProfile -ExecutionPolicy Bypass -File $mesurer -Essai Serie
powershell -NoProfile -ExecutionPolicy Bypass -File $mesurer -Essai Continu
```

Les mesures distinguent rejeu et autonome. Aucun essai de simulation directe complète n’a démarré Kafka ou Ollama. La mémoire GPU partagée n’est pas mesurée. La RAM est le pic résident du processus Godot échantillonné toutes les 300 ms. Appels et primitives sont les maxima relevés par vue, avec les passes additionnelles du moteur.

### Huit vues en rejeu

Profil Équilibré, médiane de trois répétitions par résolution. Chaque vue est mesurée pendant cinq secondes après cadrage et stabilisation courte. Dans le tableau, les temps sont en millisecondes et les compteurs correspondent aux maxima à 1152 × 720.

| Vue | FPS à 960 × 600 | P50 / P95 / P99 | FPS à 1152 × 720 | P50 / P95 / P99 | Appels | Primitives | Secteurs |
|---|---:|---:|---:|---:|---:|---:|---:|
| Aérienne | 45,75 | 21,01 / 24,68 / 27,83 | 37,75 | 26,23 / 28,62 / 33,95 | 271 | 123 661 | 5 |
| Immersive | 28,31 | 29,57 / 41,36 / 44,31 | 25,17 | 42,57 / 45,49 / 46,02 | 329 | 305 257 | 5 |
| Forêt | 57,61 | 16,82 / 20,26 / 32,80 | 47,32 | 21,44 / 24,17 / 26,83 | 122 | 60 545 | 6 |
| Cascade | 51,23 | 19,38 / 22,45 / 32,66 | 42,75 | 23,36 / 26,23 / 28,93 | 166 | 81 091 | 4 |
| Quartier haut | 38,33 | 25,81 / 28,12 / 29,06 | 33,19 | 30,29 / 31,66 / 33,97 | 184 | 156 039 | 6 |
| Place centrale | 32,40 | 31,02 / 41,30 / 50,84 | 29,48 | 33,46 / 44,43 / 51,26 | 268 | 231 931 | 7 |
| Suivi de Mara | 35,43 | 28,27 / 29,84 / 30,38 | 30,81 | 32,54 / 33,96 / 34,87 | 197 | 125 866 | 7 |
| Traversée | 40,59 | 23,34 / 31,71 / 39,92 | 36,88 | 26,71 / 40,34 / 42,69 | 293 | 219 354 | 7 |

Le premier affichage prend 4,42 à 4,54 s à 960 × 600 et 4,30 à 4,34 s à 1152 × 720. Le pic résident maximal par résolution est de 618,75 Mio et de 541,88 Mio. Les traversées courtes enregistrent au plus 6,42 ms de construction d’un secteur à 960 × 600 et 5,73 ms à 1152 × 720. Les images correspondant à une transition culminent respectivement à 38,37 ms et 32,85 ms. Les vues immersive et place centrale restent sous 30 i/s à 1152 × 720. Les essais sont archivés avec leurs variations par répétition. [Journaux des mesures](previews_04/mesures/)

Le premier assemblage atteignait 23,61 i/s en survol à 1152 × 720, avec 303 appels et environ 297 000 primitives. L’assemblage final avec niveaux de détail soumet 271 appels et environ 124 000 primitives pour 37,75 i/s. La végétation, le terrain et l’éclairage ont aussi évolué entre les deux assemblages. En vue immersive, l’essai Économie passe à 29,86 i/s, 250 appels et environ 222 000 primitives. Il désactive les ombres du soleil. Cette mesure pointe vers un coût des ombres proche du centre. L’essai autonome avec le profil Équilibré atteint 38,86 i/s en aérien et 30,78 i/s en immersion, avec un pic résident de 528,91 Mio. Il s’exécute au tour initial, avec une répartition différente des habitants. [Premier assemblage](previews_04/mesures/prototype-avant-lod.log) · [Économie](previews_04/mesures/economie-1152x720.log) · [Autonome](previews_04/mesures/autonome-1152x720.log)

Le mode statique conserve seize secteurs pendant le parcours. Le profil sectoriel atteint sept secteurs au maximum sur les séquences courtes. En traversée à 1152 × 720, l’essai statique obtient 35,19 i/s, 314 appels et 225 925 primitives, contre 36,88 i/s, 293 appels et 219 354 primitives en sectoriel. Le RSS statique de 537,91 Mio se situe dans la plage des trois essais sectoriels à cette résolution. La réduction du nombre de secteurs actifs est mesurable, le gain de mémoire résidente à cette échelle reste indéterminé. [Chargement statique](previews_04/mesures/statique-1152x720.log)

### Traversée continue

Le profil Équilibré à 1152 × 720 a parcouru la vallée pendant **600,02 s**, sous Godot 4.7.2 et OpenGL 3.3 sur Intel Iris Xe. Résultat **38,01 i/s**, médiane 24,40 ms, P95 40,78 ms, P99 45,26 ms. Le pire temps d’image atteint 210,88 ms. Le premier affichage est intervenu à 4,71 s et le pic RAM s’établit à 565,09 Mio. Le rendu a relevé jusqu’à 278 appels et 221 846 primitives en une image. La scène termine avec quatre secteurs de détail actifs, le tour 10 et S=5/I=0/R=2. La sortie du processus vaut 0. Le journal circulaire conserve 110 entrées dans ses 220 dernières transitions, dont un chargement à 6,46 ms. L’essai ne permet pas d’attribuer le pire temps d’image à une transition. [Journal de traversée](previews_04/mesures/continu-1152x720.log)

Les captures proviennent de Godot sur Iris Xe. Les deux cartes sont construites à partir des fonctions du terrain et affichées dans le moteur. [Survol](previews_04/vallee_vue_aerienne.png) · [Quartier haut](previews_04/vallee_quartier_haut.png) · [Quartier bas](previews_04/vallee_quartier_bas.png) · [Place](previews_04/vallee_place_centrale.png) · [Forêt](previews_04/vallee_foret.png) · [Rivière](previews_04/vallee_riviere.png) · [Cascade](previews_04/vallee_cascade.png) · [Montagnes](previews_04/vallee_montagnes.png) · [Immersion](previews_04/vallee_vue_immersive.png) · [Suivi de Mara](previews_04/vallee_suivi_mara.png) · [Secteurs actifs](previews_04/vallee_secteurs_actifs.png) · [Comparaison phase 03 à gauche, phase 04 à droite](previews_04/comparaison_phase_03_04.png)

La vidéo Godot de 36 s montre le survol, le passage du quartier haut au pont, la remontée de la rivière et le suivi de Mara. Le compteur des secteurs reste visible pendant le parcours. Le fichier exporté contient 865 images à 24 i/s, en 1152 × 648. [Vidéo de traversée](previews_04/vallee_traversee.avi) · [Journal d’encodage](previews_04/mesures/film.log)

## Limites artistiques

Les deux planches originales orientent l’étagement du paysage, le ciel bleu, les lisières et la place autour de l’eau. Les silhouettes de conifères, l’assise des rochers de cascade et le mobilier de la place restent schématiques. Les bâtiments provisoires rendent la densité urbaine très inférieure à celle des références. Les profils de montagne et la transition de forêt méritent une revue depuis le sol. En l’état, les niveaux de détail des arbres et des bâtiments échangent la géométrie à une distance fixe.

## Validation de la référence technique

La phase 04 est validée techniquement. À 1152 × 720 en profil Équilibré, la vue immersive atteint 25,2 i/s et la place centrale 29,5 i/s. La traversée a un P95 de 40,8 ms. La mémoire GPU partagée reste à mesurer. Kafka, Python et Ollama restent à tester simultanément avec la vallée.

La finition artistique des forêts et des berges reste insuffisante. La validation artistique attend l’examen des captures et de la vidéo. La phase 05 attend une instruction explicite.
