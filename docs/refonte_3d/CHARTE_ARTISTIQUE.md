# Charte artistique — Organic Cozy Fantasy

La vallée évoque une maquette artisanale à l’échelle des habitants. La lecture repose sur des volumes arrondis, des toits bien reconnaissables, des transitions de couleurs chaudes et une opposition claire entre pierre, bois, enduit et tissu.

Les deux planches déposées montrent des toitures terracotta aux rives irrégulières, des joints et ambrages visibles, un marché rayé crème et rouge, des lanternes dorées et des personnages compacts avec vêtements et accessoires distinctifs. La vallée combine des lisières verdoyantes, une eau bleue et des sols chauds. Pour les prototypes, la maison reprend le soubassement de moellons, les croisées et la silhouette à débords. Le marché reprend les bandes crème et terracotta. Mara porte la palette crème et sauge demandée et une sacoche. [Direction artistique](references/references/direction_artistique.png) · [Vue du village](references/references/village_reference.png)

## Palette et matériaux

| Famille | Références sRGB |
|---|---|
| Végétation | `#304F35`, `#53783E`, `#788F45`, `#A6BB65` |
| Bois et enduit | `#503326`, `#805034`, `#C49A6C`, `#EAD5B4` |
| Toitures | `#79382E`, `#B95137`, `#C38D48`, `#466D85` |
| Eau et lanterne | `#235D78`, `#397EAA`, `#83C7D4`, `#E8AE52` |

Le [nuancier JSON](../../assets/materials/organic_cozy_fantasy.json) est utilisé par le générateur Blender, avec conversion sRGB vers linéaire et matériaux nommés. Conserver des aplats rugueux, quelques variations locales et des arêtes adoucies. Le premier lot utilise une couleur par matériau et des variations par surface. Un futur atlas de matières peut enrichir les détails à proximité.

## Échelle et conventions de production

| Sujet | Convention proposée pour les premiers modèles |
|---|---|
| Unités | 1 unité Blender et 1 unité Godot correspondent à 1 m. Mara fait environ 1,9 m dans son prototype. Porte de maison environ 1 m de large et 1,8 à 2 m de haut, hors seuil. Adapter la clairance aux futurs avatars. |
| Axes | Blender Z vers le haut, façade vers −Y. Export glTF Y-up. Dans Godot, le devant visible du modèle est +Z. Une scène d’habitant pourra aligner ce devant avec sa direction de marche. |
| Origine et transformations | Pivot au centre du modèle au sol, échelle 1. Appliquer rotation et échelle des maillages avant export. Les lampes et caméras d’atelier restent hors du GLB. |
| Noms | `BLD_`, `CHR_`, `PROP_`, `NAT_`, nom descriptif et suffixe de variante. Même identifiant pour source et GLB. Garder les clés métier `Maison` et `Marché` dans le registre, indépendamment du nom du modèle. |
| Ancres | `Entrance`, `Arrival`, `Waiting`, `Closure`. Arrivée et attente au sol à l’extérieur de la collision, marqueur de fermeture à hauteur lisible. La fermeture effective reste pilotée par la simulation. |
| Collisions | Primitives simples dans les scènes enveloppes Godot. Laisser les passages ouverts au marché. Utiliser des formes convexes simples pour les futurs obstacles. |
| Animations | Armature commune étudiée autour de racine, buste, tête et membres. Clips `Idle`, `Walk`, `Talk`, bouclage prévu dans Godot. Marche sur place, vitesse fournie par le futur contrôleur visuel. Prévoir des poses de contrôle à 24 i/s et examiner épaules, coudes, hanches et genoux. |
| Textures | 256 à 1024 px selon la taille projetée, sRGB pour la couleur et linéaire pour les données, atlasser les petits objets compatibles. Privilégier les matériaux partagés avant d’ajouter des textures. |
| LOD | LOD0 pour les vues rapprochées. Statistiques avant et après import. Prévoir la simplification de la végétation et des petites décorations à distance selon les mesures. Aucun LOD de production fixé pour ce lot. |

## Budgets à mesurer

Maison 2 000–6 000 triangles, bâtiment important 4 000–10 000, habitant proche 3 000–8 000, arbre 500–2 000, petit accessoire 50–500. Vérifier ensemble silhouettes, matériaux, surfaces, mémoire, lisibilité et temps d’image. Un marché ouvert peut rester sous le budget indicatif d’un bâtiment important.

La validation humaine doit porter en priorité sur la façade et la courbure de la toiture, la lecture du marché depuis la place, puis le visage et la continuité des articulations de Mara. Les poses montrent un essai de rig. Les volumes et la finition des références constituent la cible de la prochaine passe artistique.

La passe 02B rend les tuiles lisibles par recouvrement et relief, ajoute une retombée aux bandes de toile et privilégie des profils continus pour les membres de Mara. Toute comparaison visuelle utilise le même fond minéral, la même lumière et les mêmes caméras sur les deux versions. [Raffinement et planches](PHASE_02B_RAFFINEMENT_ARTISTIQUE.md)

## Composition de la vallée en phase 04

Les terrasses habitables, les crêtes et le cours d’eau donnent la structure du paysage. La prairie vise #718E49 et la forêt #345D3D, avec des feuillages éclaircis vers #A5B875. Les chemins de terre autour de #B99B72 et les aménagements en bois contrastent avec le ciel et la rivière. Les variations de pigment restent locales. Marquer les lisières et les berges avant de densifier les éléments de détail. [Première vallée et revue visuelle](PHASE_04_MONDE_OUVERT.md)
