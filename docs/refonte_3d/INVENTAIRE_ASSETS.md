# Inventaire des premiers assets

Sources dans `assets/source/blender/<catégorie>/`. Modèles dans `assets/models/<catégorie>/`. Les fichiers Blender et GLB portent le même identifiant.

| Identifiant | Catégorie | Triangles GLB | Surfaces | Matériaux | Taille GLB |
|---|---|---:|---:|---:|---:|
| BLD_House_01 | buildings | 4 646 | 14 | 11 | 323 672 octets |
| BLD_Market_01 | buildings | 3 144 | 12 | 10 | 249 876 octets |
| CHR_Mara_01 | characters | 7 752 | 10 | 10 | 420 212 octets |
| NAT_Tree_01 | nature | 1 824 | 4 | 4 | 184 572 octets |
| NAT_Rock_01 | nature | 160 | 2 | 2 | 18 576 octets |
| PROP_Lantern_01 | props | 204 | 3 | 3 | 17 708 octets |
| PROP_Fence_01 | props | 136 | 2 | 2 | 11 884 octets |
| PROP_Crate_01 | props | 264 | 3 | 3 | 23 272 octets |

Le compteur additionne les triangles des maillages uniques par fichier. Les nombres de triangles et de surfaces ont été retrouvés à l’identique après import dans Godot. Les matériaux n’utilisent aucune texture image dans ce lot. Les scènes enveloppes ajoutent les collisions. Hauteurs mesurées après import de 3,83 m pour la maison, 3,29 m pour le marché et 1,93 m pour Mara. Mara comprend une armature de onze os et les pistes `Idle`, `Walk` et `Talk`.

## Variantes phase 02B

| Identifiant | Triangles | Sommets par primitive | Surfaces | Matériaux | GLB |
|---|---:|---:|---:|---:|---:|
| BLD_House_02 | 7 942 | 16 702 | 19 | 15 | 521 676 octets |
| BLD_Market_02 | 4 516 | 10 680 | 19 | 13 | 373 296 octets |
| CHR_Mara_02 | 3 776 | 3 869 | 12 | 12 | 264 312 octets |

La V2 est issue du générateur `refine_assets.py`. Les trois sources et les trois GLB sont stockés dans leurs catégories respectives. Les enveloppes de bâtiment V2 conservent les collisions simplifiées et les ancres métier. [Comparaisons et limites](PHASE_02B_RAFFINEMENT_ARTISTIQUE.md)

## Assemblage de la zone témoin

La scène de phase 03 assemble les trois modèles V2 et les cinq accessoires et éléments naturels V1. Le relief, la rivière, la placette, le tablier du pont et la petite végétation de sol sont générés dans Godot. Les garde-corps du pont réutilisent la clôture V1. [Zone témoin](PHASE_03_ZONE_TEMOIN.md)

Les huit modèles sont générés localement par les scripts du projet. Aucun modèle, texture, rig ni clip tiers n’a été incorporé. Les deux planches fournies restent des références visuelles. Leur provenance de dépôt est connue et leur éventuelle republication dépend des droits du propriétaire.

## Captures

Pour la vallée, la Maison V2, le Marché V2, Mara V2, le pont et les accessoires existants sont réutilisés. Les V1 de maison et marché servent de modèles distants. Les maillages de sol, les silhouettes de montagne, le lit d’eau, les conifères, les frondes et les tiges de prairie sont produits dans Godot. Les feuillus et rochers sont regroupés par secteur à partir des GLB V1. [Assemblage et captures de la vallée](PHASE_04_MONDE_OUVERT.md)

Les planches montrent des images du moteur Mobile, dans l’ordre face, profil, trois-quarts, arrière, détail et vue haute. La planche de poses montre `Idle`, `Talk` et `Walk`, dans cet ordre. [Maison](previews/BLD_House_01.png) · [Marché](previews/BLD_Market_01.png) · [Mara](previews/CHR_Mara_01.png) · [Poses animées](previews/CHR_Mara_01-poses.png) · [Atelier à l’échelle](previews/atelier.png)
