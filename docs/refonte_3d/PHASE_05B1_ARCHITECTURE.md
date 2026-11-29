# Phase 05B.1 — Bibliothèque architecturale

L’atelier présente les trois prototypes sous la même lumière, à l’échelle d’export. Une scène d’essai distincte les installe dans trois parcelles. L’ensemble des autres volumes d’étude reste visible.

| Prototype | Composition | Triangles | Surfaces | Matériaux | GLB |
|---|---|---:|---:|---:|---:|
| A, cottage traditionnel | Pignon étroit, terre cuite, colombages et jardinières | 4 894 | 12 | 12 | 396 948 octets |
| B, habitation familiale | Toiture asymétrique, aile latérale, porche et fenêtres décentrées | 7 354 | 14 | 14 | 577 840 octets |
| C, maison de terrasse | Soubassement pierre haut, toiture bleu patiné et cinq marches extérieures | 5 250 | 12 | 12 | 427 452 octets |

La bibliothèque comprend douze modules. Ils couvrent l’enduit et les colombages, les poutres et charpentes, la fondation, la toiture, la porte, la fenêtre, le volet, la cheminée, l’auvent, la jardinière, l’escalier et le soutènement. Les sources `.blend` préservent les pièces éditables dans `assets/source/blender/architecture` et `assets/source/blender/buildings`. Les GLB exportés regroupent les pièces en primitives de matériaux partagés. Les tuiles superposées et les moellons restent intégrés aux maillages. La palette utilise des aplats stylisés. Les fichiers n’embarquent aucune texture raster. [Statistiques des quinze GLB](previews_05b1/geometrie.json)

## Intégration d’essai

B occupe H04 et C occupe H05 dans le quartier haut. A occupe H08 dans le quartier bas. L’emprise horizontale est adaptée aux parcelles, en gardant la hauteur des portes. Les marqueurs `Entrance` et `Arrival` sont disponibles dans les trois GLB. Ils n’ajoutent aucune destination au registre métier et ne changent pas les associations historiques. Les trois modèles sont sans ombres portées dans le parcours de vallée. Ils sont éclairés avec ombres dans l’atelier.

[Face](previews_05b1/vallee_maisons_face.png) · [Arrière](previews_05b1/vallee_maisons_arriere.png) · [Trois quarts](previews_05b1/vallee_maisons_trois_quarts.png) · [Silhouettes](previews_05b1/vallee_silhouettes.png) · [Matériaux](previews_05b1/vallee_materiaux.png) · [Vue à hauteur d’habitant](previews_05b1/vallee_hauteur_habitant.png) · [Quartier haut](previews_05b1/vallee_integration_haut.png) · [Quartier bas](previews_05b1/vallee_integration_bas.png)

## Reproduction

```powershell
$godot = 'C:/Godot/godot.EXE'
$blender = Join-Path $env:LOCALAPPDATA 'Programs/BlenderPhase02-4.5.17/Blender Foundation/Blender 4.5/blender.exe'
$env:BLENDER_USER_RESOURCES = Join-Path $env:TEMP 'yubaba-blender-05b1'
$sortie = Join-Path $env:TEMP "yubaba-05b1-$([Guid]::NewGuid())"
& $blender --background --factory-startup --python-exit-code 10 --python tools/art_pipeline/generators/produce_architecture.py -- --output $sortie
& $godot --path . scenes/previews/atelier_architecture.tscn
& $godot --path . --resolution 1152x720 scenes/world/yubaba_architecture.tscn -- --rejeu-reference
powershell -NoProfile -ExecutionPolicy Bypass -File tools/art_pipeline/validators/mesurer_architecture.ps1
```

## Validation scientifique

Les 89 tests Python et les sept tests Godot passent. Les tests couvrent les raccords de terrasses, les trois paires de marqueurs importées et la stabilité du registre métier. Le rejeu compare les onze projections et conserve 494 événements, sept habitants, onze points de courbe et S=5/I=0/R=2 au tour 10. Les quatre empreintes SHA-256 correspondent aux valeurs documentées en phase 04. [Test architecture](previews_05b1/test-architecture.log) · [Référence des empreintes](PHASE_04_MONDE_OUVERT.md)

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p 'test_*.py'
foreach ($n in @('node_3d','tableau_bord','phase01','zone_temoin','vallee','urbanisme','architecture')) {
    $p = Start-Process $godot -WindowStyle Hidden -PassThru -Wait -ArgumentList @('--headless','--path','.','--script',"test_$n.gd")
    if ($p.ExitCode -ne 0) { throw "Échec de test_$n.gd" }
}
```

## Mesures

Intel Iris Xe, Compatibility/OpenGL, profil Équilibré et 1152 × 720. L’observateur enchaîne les mêmes huit cadrages en rejeu, avec cinq secondes par vue. La phase 05A est la mesure de référence archivée. La seconde colonne de résultats isole la topographie. Les mesures restent des essais courts. [Phase 05A](previews_05a/urbanisme-05a-optimise.log) · [Topographie](previews_05b1/topographie.log) · [Architecture](previews_05b1/architecture.log)

| Vue | 05A i/s | 05A.1 i/s | 05B.1 i/s | 05B.1 P95 (ms) | 05B.1 appels max. |
|---|---:|---:|---:|---:|---:|
| Aérienne | 37,54 | 21,91 | 34,84 | 34,03 | 360 |
| Immersive | 28,13 | 20,98 | 26,07 | 47,43 | 401 |
| Forêt | 49,79 | 27,78 | 49,74 | 24,05 | 117 |
| Cascade | 44,10 | 22,02 | 43,56 | 30,70 | 175 |
| Quartier haut | 35,53 | 29,39 | 33,57 | 42,40 | 212 |
| Place centrale | 32,57 | 22,40 | 30,07 | 46,55 | 331 |
| Suivi de Mara | 32,87 | 27,72 | 31,87 | 36,94 | 242 |
| Traversée | 37,99 | 35,48 | 35,92 | 41,26 | 386 |

| Indicateur | 05A | 05A.1 | 05B.1 |
|---|---:|---:|---:|
| Premier affichage | 6,99 s | 13,97 s | 10,87 s |
| Pic résident | 543,85 Mio | 544,41 Mio | 554,27 Mio |
| Chargement maximal d’un secteur en traversée | 15,86 ms | 29,92 ms | 16,43 ms |

La place atteint 30 i/s de justesse et l’immersion reste sous la cible. En traversée, le P95 monte de 34,17 à 41,26 ms par rapport à la référence. Les maisons ajoutent 37 appels au maximum en immersion et 36 sur la place. L’essai topographique est particulièrement lent jusque dans des cadrages où la scène d’architecture soumet les mêmes appels. Ces essais courts ne permettent pas d’attribuer l’écart de cadence à la seule topographie. Ils établissent le coût mesuré des appels et documentent la variabilité. Les ombres de l’atelier et les réglages de la vallée sont distincts.

## Points à examiner

Les trois maisons partagent des fenêtres, du bois et des matériaux de façade. Le caractère de B repose surtout sur son aile et le profil du toit, celui de C sur son soubassement et son escalier. Les silhouettes arrière restent plus proches entre elles que les façades. Les raccords des seuils sont contrôlés dans les parcelles d’essai. Les autres implantations restent à valider lors de leur mise en place. Les résultats en immersion et la hausse du temps de premier affichage restent les principales limites techniques.
