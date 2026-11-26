# Phase 02 — Pipeline artistique et prototypes

## Validation et environnement

La phase 01 a été validée et enregistrée sur `refonte/monde-vivant-3d` dans `23dbf36`. `project.godot` sélectionne désormais Mobile et D3D12 sous Windows. `main.tscn` conserve son village et ses interactions.

Blender était absent du PATH et des emplacements habituels. Après autorisation, WinGet n’a pas trouvé la version 4.5.17. Le MSI officiel signé a été téléchargé et son installation silencieuse a retourné 1603. L’extraction administrative du même MSI a réussi dans `%LOCALAPPDATA%/Programs/BlenderPhase02-4.5.17/Blender Foundation/Blender 4.5/`. Blender **4.5.17 LTS** a exécuté `bpy` et les exports GLB en arrière-plan. Sur cette machine à 8 Go et GPU intégré, les fichiers du premier lot ont pu être produits. Les scènes Blender lourdes, le rendu Cycles et le fonctionnement conjoint avec les services de simulation restent à mesurer. [Blender 4.5 LTS](https://www.blender.org/releases/4-5/) · [Configuration requise](https://www.blender.org/download/requirements/)

Les deux planches présentes dans `docs/refonte_3d/references/references/` ont été examinées avant la deuxième passe. Les silhouettes et choix de matériaux retenus sont décrits dans la [charte](CHARTE_ARTISTIQUE.md).

## Organisation

| Chemin | Contenu |
|---|---|
| `assets/source/blender/` | Sources éditables classées par famille. `.gdignore` dans `assets/source/` réserve l’import Godot aux GLB. |
| `assets/models/` | Huit GLB et métadonnées d’import Godot. |
| `assets/materials/` | Palette partagée utilisée par le script Blender. |
| `tools/art_pipeline/` | Générateur, export de scènes Blender et validateurs. |
| `scenes/buildings/` | Scènes enveloppes pour la maison et le marché avec collisions simplifiées. |
| `scenes/previews/` | Atelier indépendant, caméra orbitale, zoom, comparaison à l’échelle, inspection par asset, sélection des clips et compteurs de rendu. |
| `docs/refonte_3d/` | Planches conceptuelles, charte, statistiques, captures et protocole. |

## Reproduction

Depuis la racine du dépôt. Choisir un dossier de sortie neuf pour préserver les sources existantes.

```powershell
$blender = Join-Path $env:LOCALAPPDATA 'Programs/BlenderPhase02-4.5.17/Blender Foundation/Blender 4.5/blender.exe'
$env:BLENDER_USER_RESOURCES = Join-Path $env:TEMP 'yubaba-blender-phase02-profile'
& $blender --background --factory-startup --python-exit-code 10 `
  --python tools/art_pipeline/generators/produce_assets.py -- --seed 42 `
  --output (Join-Path $env:TEMP 'yubaba-exports-neufs')
```

L’argument `--toiture` accepte `terracotta`, `ocre` et `ardoise` pour la maison. On peut limiter la production avec un ou plusieurs identifiants après les options. La toiture regroupe les variations de teinte sur une surface continue. Les pièces statiques sont regroupées par matériau et Mara est regroupée dans un maillage skinné.

Pour réexporter un fichier édité, lancer Blender avec le `.blend` source en arrière-plan, puis `--python tools/art_pipeline/exporters/export_glb.py -- --output <nouveau.glb>`. L’export conserve les matériaux, marqueurs et clips. Le test avec la source de la clôture a produit un GLB de 136 triangles et deux surfaces, avec le même budget que l’export du générateur. [API glTF de Blender](https://docs.blender.org/api/4.5/bpy.ops.export_scene.html)

```powershell
python -B tools/art_pipeline/validators/glb_stats.py assets/models/buildings/BLD_House_01.glb
& 'C:/Godot/godot.EXE' --path . scenes/previews/asset_showcase.tscn
```

Importer les GLB dans l’éditeur Godot avant de lancer l’atelier. L’atelier est autonome vis-à-vis de Python, Kafka et Ollama. Pour refaire les planches dans un dossier existant, lancer `--script tools/art_pipeline/validators/capturer_assets.gd -- <dossier>` en fenêtre. Pour le mode de secours, ajouter `--rendering-method gl_compatibility --rendering-driver opengl3` au lancement sans modifier le projet.

## Validation technique

- Les fichiers GLB passent le compteur statique. L’import Godot a été isolé dans une copie sans données scientifiques, puis seules les métadonnées d’import des huit GLB et le cache d’import correspondant ont été récupérés. Le premier scan avait été interrompu par la recherche de Blender dans l’éditeur. Le dossier source est maintenant ignoré par l’importeur.
- Les huit modèles s’instancient dans Godot. Les modèles importés ont une échelle racine unitaire. Les ancres d’arrivée sont au sol côté +Z. Maison à `(-0.1, 0, 2.45)` avec une forme de collision. Marché à `(0, 0, 2.6)` avec cinq formes. Mara expose onze os et trois clips, avec variation mesurée de la rotation d’une cuisse lors de `Walk`.
- Le rejeu de la scène principale en Mobile par défaut a confirmé les 494 événements, sept habitants, onze points et `S=5/I=0/R=2` au tour 10. Un essai à 1152 × 720 a donné 36,47 i/s, un P95 de 28,92 ms et 530,3 Mio de pic résident. Cette mesure concerne le diorama.
- Les 89 tests Python et les trois tests Godot existants ont passé, avec 22 états de tour comparés dans le test de phase 01. Le mode sans fenêtre signale l’ancien problème de lecture du magasin Windows de certificats. L’éditeur en bac à sable signale aussi des refus d’écriture de sa configuration utilisateur. La compilation en jeu et l’import des modèles sont contrôlés séparément.

L’atelier chargé avec la maison, Mara et le marché donne **35,79 i/s**, un P95 de **30,42 ms** et un pic résident de **357,1 Mio** sous Mobile/D3D12 à 1152 × 720, sur 287 intervalles après deux secondes de stabilisation. L’essai mesure la vue d’atelier, sans simulation connectée. Sa charge diffère du rejeu du diorama et du futur monde ouvert. Un premier essai chargé avait rencontré une perte du périphérique D3D12 `0x887a0005` lors de la lecture d’image. Les répétitions Mobile suivantes ont terminé, dont la capture du lot final. Conserver Compatibility comme solution de secours documentée.

## Limites et validation visuelle

La maison et le marché sont des prototypes de référence. Les fenêtres sont colorées. Les tuiles gagneraient en lecture avec des rangées plus marquées, et le signal de fermeture reste à raccorder pendant l’intégration. Mara combine des volumes assemblés, pondérés et animés. Dans les poses testées, le visage et la sacoche restent lisibles, les articulations restent segmentées et l’appui du pied n’est pas verrouillé en marche. Une retopologie autour des épaules, coudes, hanches et genoux et une passe de poids manuelle seront nécessaires pour les flexions plus fortes et les vues rapprochées. Les trois clips restent des essais sur place.

La [liste des modèles, budgets et prévisualisations](INVENTAIRE_ASSETS.md) est soumise à validation visuelle humaine. Le terrain, l’intégration au monde vivant et le remplacement des modèles historiques relèvent des phases suivantes.

Message de commit proposé — `feat: établir le pipeline artistique et les premiers prototypes 3D`.
