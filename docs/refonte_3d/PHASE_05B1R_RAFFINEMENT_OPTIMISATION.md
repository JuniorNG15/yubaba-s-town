# Phase 05B.1-R — Raffinement architectural et optimisation

Les jalons reproductibles 05A.1 et 05B.1 sont enregistrés séparément dans `8adfa28` et `5e9c148`. Les scènes d’essai du raffinement sont `scenes/previews/atelier_architecture_r.tscn` et `scenes/world/yubaba_architecture_r.tscn`. Elles utilisent les emplacements H04, H05 et H08 et les six destinations historiques.

## Travail artistique

- **A, cottage traditionnel.** Fenêtres latérales, colombages légèrement irréguliers, ferrure de cheminée et petite lanterne. Les veinures du bois et les variations de l’enduit restent lisibles en plan rapproché.
- **B, habitation familiale.** Lucarne et toiture dissymétrique, encadrements plus sombres, ouvertures latérales et détails du porche. La lucarne rend le profil plus haut depuis l’arrière et les trois quarts.
- **C, maison de terrasse.** Soubassement latéral renforcé, balustres supplémentaires et fenêtre latérale. La largeur de l’implantation maintient le passage d’accès et l’échelle verticale du seuil.
- Les façades, portes, volets, tuiles et pierres utilisent un atlas original de **512 × 512** généré dans Blender. Les fenêtres et lanternes obtiennent leur teinte de l’albédo. L’éclairage de la vallée est celui de la 05B.1.

[Face avant/après](previews_05b1r/face_avant_apres.png) · [Arrière](previews_05b1r/arriere_avant_apres.png) · [Trois quarts](previews_05b1r/trois_quarts_avant_apres.png) · [Profil A](previews_05b1r/profil_A_avant_apres.png) · [Profil B](previews_05b1r/profil_B_avant_apres.png) · [Profil C](previews_05b1r/profil_C_avant_apres.png) · [Silhouettes](previews_05b1r/silhouettes_avant_apres.png) · [Matériaux](previews_05b1r/materiaux_avant_apres.png) · [Hauteur d’habitant](previews_05b1r/hauteur_habitant_avant_apres.png)

Les planches placent l’ancienne version à gauche et le raffinement à droite. Les deux rendus d’atelier partagent caméra, lumière et échelle. [Quartier haut](previews_05b1r/integration_haut.png) · [Quartier bas](previews_05b1r/integration_bas.png)

## Topographie locale

Le talus aval du quartier haut concentrait des ruptures de pente autour du raccord des parcelles. Un masque de transition amortit le relief à l’ouest du parvis, tout en conservant le maillage sectoriel et sa subdivision précédente. Les empreintes des parcelles, seuils et trajets du registre passent à nouveau les contrôles. Les soutènements gardent leur calage sur la surface rendue. Les talus extérieurs à cette zone montrent encore des facettes localement. [Comparatif du talus](previews_05b1r/talus_avant_apres.png)

## Coût des modèles

| Maison | Triangles B.1 → R | Surfaces B.1 → R | Matériaux par GLB B.1 → R | Taille B.1 → R |
|---|---:|---:|---:|---:|
| A | 4 894 → 6 046 | 12 → 1 | 12 → 1 | 397 → 735 ko |
| B | 7 354 → 8 458 | 14 → 1 | 14 → 1 | 578 → 911 ko |
| C | 5 250 → 5 882 | 12 → 1 | 12 → 1 | 427 → 724 ko |
| Total | 17 498 → 20 386 | 38 → 3 | 38 → 3 dans les fichiers | 1,40 → 2,37 Mo |

Chaque GLB embarque l’atlas pour rester autonome. Les trois instances emploient un seul matériau et une seule texture active dans Godot. L’atlas source PNG pèse 260 ko. La rangée de tuiles est simplifiée, tandis que la lucarne, les ferrures et les fenêtres latérales augmentent le nombre de triangles de 16,5 % au total. Le regroupement cible le coût des surfaces. Les trois maisons restent sans ombres portées en vallée, comme en 05B.1. L’atelier les affiche avec ombres dans les deux versions. [Mesures des GLB](previews_05b1r/geometrie.json)

## Profilage

Les quatre configurations principales sont la 05B.1 et le raffinement, chacune avec les trois maisons ou avec les volumes de prévisualisation des mêmes parcelles. Deux répétitions par configuration à 1152 × 720, OpenGL, Iris Xe, profil Équilibré et rejeu. Chaque lancement échantillonne les huit mêmes vues à trois secondes par vue. Les résultats 05A et 05B.1 historiques duraient cinq secondes par vue. Les comparaisons causales utilisent en priorité les quatre configurations de cette séance.

Le chronométrage encadre la génération du pigment, les maillages de sol, le graphe de navigation, la lecture des GLB et leur instanciation. Le compteur de primitives de Godot agrège les passes de rendu. La RAM correspond au pic du processus échantillonné toutes les 300 ms. L’index spatial élimine les segments de chemin à plus de 5 m avant de rechercher la distance. Le pigment bilinéaire réutilise une grille d’altitude au pas de deux mètres. Ces deux changements restent propres à la scène raffinée.

Le profil de mémoire GPU exposé par Compatibility est consigné dans les journaux. Un zéro indique que la mémoire partagée n’a pas été mesurée. Le premier affichage inclut le temps résiduel d’amorçage GPU. L’essai ne sépare pas la compilation des shaders du rendu de cette image. L’import éditeur avec analyse du projet et import des nouveaux GLB a duré 8,46 s. Ce relevé est distinct du lancement et ne mesure pas à lui seul le coût des trois GLB. [Journal d’import](previews_05b1r/import.log)

### Temps d’image et appels de rendu

Les fréquences et P95 sont les médianes des deux essais. Les appels et primitives sont les maxima observés, toutes passes confondues.

| 1152 × 720 | B.1 sans maisons i/s | B.1 avec i/s | R sans maisons i/s | R avec i/s | P95 B.1 → R, avec | Appels B.1 → R, avec | Primitives B.1 → R, avec |
|---|---:|---:|---:|---:|---:|---:|---:|
| Aérienne | 34,65 | 35,08 | 33,09 | 34,37 | 32,74 → 39,46 ms | 360 → 325 | 146 381 → 149 917 |
| Immersion | 29,22 | 23,85 | 22,69 | 24,92 | 47,17 → 44,55 ms | 392 → 357 | 301 122 → 304 010 |
| Forêt | 48,13 | 43,51 | 47,94 | 47,85 | 33,51 → 29,16 ms | 115 → 115 | 51 578 → 51 578 |
| Cascade | 44,54 | 42,17 | 44,42 | 45,07 | 33,10 → 24,83 ms | 177 → 177 | 79 598 → 79 598 |
| Quartier haut | 35,91 | 33,03 | 34,78 | 34,91 | 40,05 → 31,77 ms | 215 → 191 | 156 072 → 157 808 |
| Place centrale | 32,57 | 30,59 | 31,77 | 32,01 | 45,78 → 36,20 ms | 337 → 308 | 250 836 → 277 274 |
| Suivi de Mara | 32,68 | 31,34 | 32,20 | 35,52 | 37,79 → 30,74 ms | 276 → 251 | 156 920 → 158 656 |
| Traversée | 35,03 | 33,75 | 34,70 | 36,14 | 38,27 → 33,36 ms | 386 → 351 | 212 268 → 215 724 |

L’immersion montre 355 appels sans maisons en B.1 et en R. Les maisons portent le maximum à 392 dans la version initiale et à 357 après consolidation. Sur la place, les maxima passent de 303 à 337 en B.1 et de 301 à 308 en R. La fusion réduit le surcoût des prototypes en appels. Les primitives et la cadence varient aussi avec les positions des habitants et la composition du cadrage. La dispersion de l’immersion sans maisons est de 25,55 à 32,89 i/s en B.1 et de 19,76 à 25,61 i/s en R, à compteurs de rendu équivalents. La mesure ne permet pas d’attribuer ces différences à la topographie. Avec maisons raffinées, la place varie de 31,39 à 32,63 i/s et la traversée de 35,48 à 36,80 i/s. [Journaux 05B.1](previews_05b1r/b1-avec-1.log) · [Journaux 05B.1-R](previews_05b1r/r-avec-1.log)

### Chargement et mémoire

| Mesure | B.1 avec maisons | R avec maisons | B.1 sans maisons | R sans maisons |
|---|---:|---:|---:|---:|
| Premier affichage | 7,14–7,32 s | 3,02–3,03 s | 7,16–7,56 s | 3,00–3,19 s |
| Pigment du terrain | 4,85–4,92 s | 1,26–1,30 s | 4,93–5,10 s | 1,25–1,28 s |
| Maillages de sol | 1,21 s | 0,89 s | 1,20–1,29 s | 0,89–0,96 s |
| Graphe de navigation | 603–654 ms | 422–433 ms | 596–668 ms | 411–529 ms |
| Lecture des trois ressources importées | 13–14 ms | 32 ms | — | — |
| Instanciation des trois maisons | 0,10–0,11 ms | 0,10–0,11 ms | — | — |
| RAM résidente, pics échantillonnés | 550,41–555,27 Mio | 555,74–556,86 Mio | 545,40–546,06 Mio | 545,04–545,70 Mio |
| Mémoire vidéo comptée par Godot | 25,90 Mio | 26,97 Mio | 24,76 Mio | 24,76 Mio |
| Temps maximal de construction d’un secteur en traversée | 15,94 ms | 10,63 ms | 16,27 ms | 8,01 ms |

Le gain de premier affichage se retrouve avec et sans maisons. Le pigment représente la majeure partie de cette différence. Le léger surcoût de lecture des prototypes raffinés coïncide avec des GLB plus lourds. Les compteurs au premier affichage indiquent 200 `MeshInstance3D` avec les maisons, dont trois pour les prototypes, et 197 avec les volumes d’étude groupés en MultiMesh. La réduction porte principalement sur les surfaces et matériaux. Le compteur GPU de Godot mesure une partie des allocations du moteur. L’occupation totale de la mémoire partagée de l’Iris Xe reste non mesurée.

### Ombres et limites

Le relevé sans ombres directionnelles tombe de 357 à 276 appels en immersion et de 308 à 258 sur la place. Il atteint 28,33 i/s en immersion et 36,43 i/s sur la place. La traversée de cet essai isolé descend à 27,89 i/s, avec un pic d’image de 108 ms. Cette observation indique le coût des passes d’ombre près du village et la variabilité du parcours. Les ombres restent actives dans le profil de référence. [Essai sans ombres](previews_05b1r/r-sans-ombres.log)

La cible est atteinte sur la place. Le P95 de traversée, à 33,36 ms, revient près des 34,2 ms historiques et le premier affichage descend sous sept secondes. L’immersion reste sous 30 i/s et la traversée sous 38 i/s. Un prochain essai ciblé pourrait isoler les ombres des décors hors champ et le poids des géométries visibles dans le cadrage immersif, avec un trajet et une position d’agents figés. À leur nombre actuel, les prototypes ont été conservés à leur résolution de détail complète. Une variante lointaine devra justifier ses transitions par un comparatif visuel et des mesures.

## Reproduction

```powershell
$godot = 'C:/Godot/godot.EXE'
$blender = Join-Path $env:LOCALAPPDATA 'Programs/BlenderPhase02-4.5.17/Blender Foundation/Blender 4.5/blender.exe'
$sortie = Join-Path $env:TEMP "yubaba-05b1r-$([Guid]::NewGuid())"
& $blender --background --factory-startup --python-exit-code 10 --python tools/art_pipeline/generators/refine_architecture.py -- --output $sortie
& $godot --path . scenes/previews/atelier_architecture_r.tscn
& $godot --path . --resolution 1152x720 scenes/world/yubaba_architecture_r.tscn -- --rejeu-reference
powershell -NoProfile -ExecutionPolicy Bypass -File tools/art_pipeline/validators/mesurer_architecture_r.ps1
```

Les sources `.blend` raffinées se trouvent sous `assets/source/blender/buildings`. Le maillage consolidé et ses UV sont éditables. Le script conserve la construction paramétrique des pièces, et le jalon 05B.1 contient les modules séparés. Les exports se trouvent dans `assets/models/buildings`. L’atlas autonome est sous `assets/materials/architecture_05B1R.png`.

## Non-régression

Les **89 tests Python et huit tests Godot** passent. Le nouveau scénario vérifie la correspondance de l’index spatial avec la recherche exhaustive, le matériau partagé, les surfaces uniques, les fondations, les seuils et les trajets entre les six destinations. Les onze tours et points de courbe, les 494 événements, les sept habitants et **S=5/I=0/R=2 au tour 10** sont identiques à la référence. Les quatre empreintes SHA-256 correspondent aux valeurs publiées en phase 04. [Tests](previews_05b1r/test-architecture_r.log) · [Empreintes publiées](PHASE_04_MONDE_OUVERT.md)

Le commit du raffinement attend la validation. Message proposé `feat: raffiner les maisons et partager leur atlas`.
