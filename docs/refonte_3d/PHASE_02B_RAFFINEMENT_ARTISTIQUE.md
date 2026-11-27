# Phase 02B — Raffinement artistique

Le commit local `f7639f7` conserve les huit prototypes V1, leurs sources, générateurs, GLB et captures. Les trois V2 sont des fichiers distincts et s’inspectent dans l’atelier. Les références déposées sont conservées hors du commit.

## Diagnostic et décisions

Les planches donnent la priorité aux débords de toiture, aux rangées de tuiles, aux encadrements de bois, aux retombées de toile et aux silhouettes humaines compactes. Dans la première génération, les tuiles se lisaient comme des aplats, les côtés des maisons comme des pans nus, le marché comme un comptoir uniforme. Chez Mara, les épaules, les poignets et les chaussures révélaient les jonctions entre volumes. L’ancien atelier à fond vert renforçait ces contrastes. [Planche artistique](references/references/direction_artistique.png) · [Référence de composition](references/references/village_reference.png) · [Atelier V1 historique](previews/atelier.png)

| Modèle | Travail V2 |
|---|---|
| Maison | Environ 200 tuiles à relief regroupées dans un maillage à trois surfaces. Rangées décalées, variations de teinte et d’épaisseur. Fenêtres et volets latéraux, assises de cheminée, lanterne et réserve de bois. Le plan reste compact et le pignon sobre. |
| Marché | Retombées festonnées, cheville, lanterne, sacs, herbes suspendues, courges, caisses et réserve côté vendeur. L’enseigne reprend le cartouche de la V1. |
| Mara | Tête, tunique, bras, jambes, chaussures et tablier définis par sections de maillage. Iris et reflets distincts, mèches, sourire et bandoulière plus lisible. Continuité aux coudes et aux genoux. Les épaules restent des jonctions entre îlots distincts. |

Les nouvelles géométries utilisent des sections et profils déterministes, des rangées de tuiles et des couleurs PBR statiques. Les matériaux utilisés dans les GLB ne dépendent ni de nœuds procéduraux Blender ni de textures cuites. Le générateur V2 réutilise en mémoire le pipeline de la V1. Les sorties sont séparées par identifiant et le script refuse de remplacer un fichier existant.

## Comparaison visuelle et animation

Rangée haute V1, rangée basse V2. De gauche à droite, face, profil, arrière, trois-quarts, détail. Les deux versions utilisent la même lumière, le même cadrage et le même fond neutre. La séquence de marche comporte huit échantillons espacés régulièrement. [Maison](previews_02b/Maison_V1-V2.png) · [Marché](previews_02b/Marche_V1-V2.png) · [Mara](previews_02b/Mara_V1-V2.png) · [Marche](previews_02b/Mara_Walk_V2.png) · [Atelier V2](previews_02b/Atelier_V2.png)

La V2 conserve onze os et les clips `Idle`, `Walk` et `Talk`. La marche sur place associe flexion des genoux, balancement des bras et léger mouvement du bassin, sans translation horizontale de la racine. Les prises de vue montrent des phases d’appui encore approximatives. Le contrôle de pied, la jonction à l’épaule, les doigts et les chevilles restent à reprendre pour les gros plans.

## Budgets

Les sommets sont comptés par primitive GLB, avec éventuels doublons de bord ou de matériau. Aucun de ces modèles ne comporte de texture image.

| Asset | Triangles V1 → V2 | Sommets V1 → V2 | Surfaces V1 → V2 | Matériaux V1 → V2 | GLB V2 |
|---|---:|---:|---:|---:|---:|
| Maison | 4 646 → 7 942 | 10 060 → 16 702 | 14 → 19 | 11 → 15 | 521 676 octets |
| Marché | 3 144 → 4 516 | 7 248 → 10 680 | 12 → 19 | 10 → 13 | 373 296 octets |
| Mara | 7 752 → 3 776 | 6 488 → 3 869 | 10 → 12 | 10 → 12 | 264 312 octets |

La maison de près dépasse de 32 % le haut du budget indicatif. Le gain correspond au relief réel et à sa lecture en trois-quarts. Pour l’instancier en nombre, prévoir une réduction du support de toit et un LOD à rangées simplifiées ou en relief cuit. Les surfaces de la maison et du marché sont les premières candidates au regroupement selon les mesures.

## Stabilité et mesures

Godot 4.7.2, Mobile/D3D12, Iris Xe, 1152 × 720, vue des trois modèles V2 après deux secondes de stabilisation. La mémoire résidente est échantillonnée toutes les 500 ms. Les appels correspondent au compteur Godot de la vue.

| Essai | Durée | FPS | P95 | Appels | Pic résident | Sortie |
|---|---:|---:|---:|---:|---:|---:|
| Avec captures | 9,02 s | 37,01 | 30,67 ms | 43 | 350,6 Mio | 0 |
| Continu | 60,02 s | 36,72 | 30,69 ms | 43 | 331,6 Mio | 0 |
| Court | 9,00 s | 36,76 | 30,49 ms | 43 | 332,3 Mio | 0 |

La perte D3D12 ne s’est pas reproduite lors de ces trois essais. La durée, le contenu limité et l’absence des services de simulation en charge bornent ce résultat.

L’incident phase 02 est une perte D3D12 lors de la création du tampon de lecture d’image, code `0x887a0005`. Le code localise l’échec sans identifier sa cause. Les essais séparent capture et rendu continu. La consultation locale du journal Windows n’a pas donné de corrélation exploitable. Le réglage du projet reste Mobile. Le mode de secours se lance avec `--rendering-method gl_compatibility --rendering-driver opengl3`. [Journal des essais](previews_02b/stabilite-mobile.txt) · [Incident initial](PHASE_02_PIPELINE_ARTISTIQUE.md)

## Alternatives pour Mara

- **Base interne retopologisée dans Blender.** Travail manuel de topologie et de poids, avec contrôle de pied. C’est l’option recommandée pour obtenir une silhouette stylisée réutilisable et garder la maîtrise des détails.
- **Base humaine sous licence compatible.** MakeHuman documente les assets de base sous CC0. Il faudrait styliser la morphologie et contrôler séparément la licence des ressources tierces. [Licence MakeHuman](https://static.makehumancommunity.org/about/license.html)
- **Rigging et clips réutilisables.** Rigify fournit une base de contrôle humanoïde. Mixamo fournit des clips avec un compte Adobe et les conditions d’utilisation du service. Prévoir retargeting, ajustement des poids et correction des appuis. [Rigify](https://docs.blender.org/manual/en/5.3/addons/rigify/basics.html) · [Adobe Mixamo](https://helpx.adobe.com/be_en/creative-cloud/faq/mixamo-faq.html)
- **Image vers 3D.** Piste pour la silhouette, avec coûts et droits propres au fournisseur, éventuel envoi des références et retopologie nécessaire. Aucun modèle tiers, compte ou service n’a été utilisé.

## Tests et reproduction

- Les **89 tests Python et trois tests Godot** passent. Le test Godot de rejeu compare 22 états sur deux lectures et retrouve les 494 événements, sept habitants, onze points, tour 10 et S=5/I=0/R=2. L’avertissement du magasin de certificats Windows subsiste en mode sans fenêtre.
- Les empreintes SHA-256 du JSONL, de SQLite, du WAL et du SHM correspondent à la référence. Le backend, le registre des destinations, la configuration Mobile et la scène principale sont préservés.
- Blender a évalué les pistes Idle, Talk et Walk séparément. Les poses de contrôle modifient les os attendus et la somme des poids vaut 1 pour chacun des 1 970 sommets du maillage source de Mara. Godot a instancié les versions V1/V2 et rendu la séquence Walk de la V2.
- Le contrôle des scènes importées retrouve les triangles et surfaces du tableau. Les deux ancres Arrival se trouvent à l’avant des bâtiments. La maison et le marché gardent respectivement une et cinq formes de collision. Les trois clips de Mara sont disponibles dans Godot.
- Le générateur se lance avec Blender 4.5.17 LTS et `--background --factory-startup --python-exit-code 10 --python tools/art_pipeline/generators/refine_assets.py -- --seed 42 --output <dossier neuf>`. Après import des GLB, lancer Godot en fenêtre avec `--script tools/art_pipeline/validators/comparer_versions.gd -- <dossier captures> 9`.

Message de commit proposé — `feat: raffiner les prototypes 3D et comparer les variantes`. La validation artistique des modèles revient au propriétaire.
