# Phase 05A.1 — Corrections des terrasses et des accès

La phase 05A approuvée est enregistrée dans `405e66a`. Les corrections s’appliquent à `scenes/world/yubaba_urbanisme.tscn` et servent de base à la scène d’intégration architecturale. La vallée conserve sa taille, ses secteurs, ses six destinations historiques et le passage du pont.

## Terrain et implantation

- Les raccords des plateformes utilisent la distance à l’emprise orientée et une influence progressive sur 3,25 m. Le parvis de la Maison s’ouvre sur une échancrure plus large. Le maillage subdivise localement les cellules des terrasses autour d’un sommet central. Les arêtes des secteurs restent aux mêmes positions.
- Sept parcelles d’habitation reçoivent des rotations de 3 à 8 degrés. H02 à H04 changent légèrement de retrait ou de largeur. La Maison historique, les quatre emplacements commerciaux, les jardins et la cour artisanale restent en place.
- Les soubassements des volumes d’étude et les modules des murs prennent leur profondeur à partir de la surface triangulée. Les emprises de navigation englobent les volumes tournés. Les seuils et les racines des destinations restent accessibles.

[Terrasses avant et après, phase 05A à gauche](previews_05b1/terrasses_avant_apres.png) · [Survol des parcelles corrigées](previews_05b1/vallee_parcelles_corrigees.png)

## Contrôles

Le scénario `test_urbanisme.gd` vérifie les quatre coins orientés de chaque emprise, les seuils, le raccord aux chemins, les trajets entre les six lieux et les projections sur onze tours. Le profil théorique maximal des chemins reste à 25 %. L’essai de terrain garde les talus hors axe et les façades de masse visibles pour la revue. Les raccords peuvent encore montrer des facettes aux abords des talus raides.

```powershell
$godot = 'C:/Godot/godot.EXE'
& $godot --path . --resolution 1152x720 scenes/world/yubaba_urbanisme.tscn -- --rejeu-reference
& $godot --headless --path . --script test_urbanisme.gd
& $godot --path . --resolution 1152x720 --script tools/art_pipeline/validators/capturer_terrasses.gd -- --rejeu-reference
```

[Test d’urbanisme](previews_05b1/test-urbanisme.log) · [Mesure topographique](previews_05b1/topographie.log)
