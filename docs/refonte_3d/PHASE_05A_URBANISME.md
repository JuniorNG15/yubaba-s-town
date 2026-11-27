# Phase 05A — Urbanisme et préparation du terrain

La scène `scenes/world/yubaba_urbanisme.tscn` assemble les parcelles de prévisualisation dans la vallée validée techniquement. La scène de référence de phase 04 reste accessible par `scenes/world/yubaba_valley.tscn`. Les deux scènes utilisent Compatibility/OpenGL, la vallée de 256 × 256 m et les seize secteurs.

## Implantation

| Secteur | Parcelles et espaces | Organisation |
|---|---|---|
| Quartier haut | H01 à H05, ECO, jardin nord | Les terrasses à 7,1–9,25 m s’échelonnent autour de la Maison et de l’École. La montée rejoint la place en biais. Trois murs modulaires soulignent les changements de niveau. |
| Quartier bas | H06 à H08, DSP, jardin sud | Les petites parcelles à 3,8–4,15 m encadrent le chemin du Dispensaire et les accès sud à la place. |
| Place et marché | M01 à M04, PUI, bancs | Le marché existant borde la place au nord. Trois emprises d’étals complètent ses bords, en dégageant les circuits entre le puits, la montée et le pont. |
| Secteur artisanal | ATL et cour riveraine | Le pont ouvre l’accès à l’Atelier sur la rive est. La cour attenante réserve un espace de travail et d’attente. |

Chaque parcelle possède des coordonnées X/Z, une emprise, une altitude d’assise et un point d’entrée. Le plus proche périmètre détermine le raccord de terrain entre deux parcelles. Les volumes sobres réservent les futures façades, les espaces d’accès et les vues. Le registre conserve Maison, Marché, École, Atelier, Dispensaire et Puits. Les nouvelles emprises servent uniquement au rendu et à la navigation visuelle.

[Plan directeur](previews_05a/vallee_plan_directeur.png) · [Parcelles](previews_05a/vallee_plan_parcelles.png) · [Carte des pentes](previews_05a/vallee_carte_pentes.png)

## Chemins et paysage

Les chemins suivent des courbes composées et des profils altimétriques en coordonnées mondiales. La pente théorique maximale des segments est de 25 %. La carte échantillonne les pentes réelles du terrain et montre les talus abrupts qui subsistent en bordure. L’entrée de chaque parcelle reste à moins de 3,5 m du réseau ou de l’emprise de la place. Une échancrure sur le versant aval dégage le parvis de la Maison.

La rivière conserve son tracé général, la chute au nord et le franchissement historique. La berge près du pont est adoucie localement, avec des groupes rocheux et des échelles dissymétriques autour de la cascade. Les crêtes lointaines ont des profils moins réguliers. Les lisières et le sous-bois sont modulés par la position, avec un retrait autour des parcelles et de la place. La correction de caméra échantillonne quatre points sur la ligne de visée dans les modes proches. Elle relève la caméra de cinq mètres au maximum. Les reculs autour des parcelles dégagent les vues principales. En forêt, une branche peut encore couper la ligne de visée.

## Lancer et reproduire

```powershell
$godot = 'C:/Godot/godot.EXE'
& $godot --path . --resolution 1152x720 scenes/world/yubaba_urbanisme.tscn -- --rejeu-reference
powershell -NoProfile -ExecutionPolicy Bypass -File tools/art_pipeline/validators/mesurer_urbanisme.ps1 -Essai Tout
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p 'test_*.py'
foreach ($n in @('node_3d','tableau_bord','phase01','zone_temoin','vallee','urbanisme')) {
    $p = Start-Process $godot -WindowStyle Hidden -PassThru -Wait -ArgumentList @('--headless','--path','.','--script',"test_$n.gd")
    if ($p.ExitCode -ne 0) { throw "Échec de test_$n.gd" }
}
```

## Validation scientifique

Les 89 tests Python et les six tests Godot passent. L’essai de la nouvelle scène reprend la comparaison par identifiant sur les onze tours et vérifie en plus les coins et seuils des emprises, les raccords piétons et le profil des chemins. Le rejeu conserve **494 événements, sept habitants, onze points de courbe, le tour final 10 et S=5/I=0/R=2**. Les empreintes du journal, de SQLite, du WAL et du SHM sont comparées aux valeurs de référence consignées dans le rapport précédent. [Référence des empreintes](PHASE_04_MONDE_OUVERT.md) · [Test urbanisme](previews_05a/test-urbanisme.log)

## Comparatif en jeu

Le protocole reprend le même observateur, les huit cadrages, le rejeu, le profil Équilibré, 1152 × 720 et cinq secondes par vue dans chaque scène. Le RSS est échantillonné par processus. Le parcours court caractérise les transitions. Le relevé de 565 Mio de phase 04 provient d’une traversée de dix minutes. Les volumes de prévisualisation utilisent un maillage partagé et sont regroupés par matériau et zone de 18 m pour réduire les appels de rendu. [Référence 04](previews_05a/reference-04.log) · [Avant regroupement](previews_05a/urbanisme-05a-avant-regroupement.log) · [Urbanisme 05A](previews_05a/urbanisme-05a-optimise.log)

| Vue | 04 i/s | 05A i/s | 04 P95 (ms) | 05A P95 (ms) |
|---|---:|---:|---:|---:|
| Aérienne | 37,55 | 37,54 | 28,93 | 28,78 |
| Immersive | 25,27 | 28,13 | 45,40 | 40,23 |
| Forêt | 47,26 | 49,79 | 24,17 | 21,94 |
| Cascade | 43,37 | 44,10 | 25,68 | 28,77 |
| Quartier haut | 33,00 | 35,53 | 32,07 | 33,37 |
| Place centrale | 29,78 | 32,57 | 42,74 | 40,36 |
| Suivi de Mara | 30,74 | 32,87 | 33,91 | 31,97 |
| Traversée | 36,58 | 37,99 | 39,00 | 34,17 |

Le regroupement des volumes réduit les appels maximaux en aérienne de 362 à 324 et sur la place de 327 à 295. Le pic résident passe de 541,53 Mio en phase 04 à 543,85 Mio en 05A à protocole identique. Le premier affichage passe de 4,71 à 6,99 s. La traversée active quatre à sept secteurs et relève sept entrées. Le plus long chargement d’un secteur passe de 4,83 à 15,86 ms. Le pire temps d’image relevé pendant une transition en 05A est de 33,06 ms, dans cet essai de cinq secondes.

Sept vues atteignent 30 i/s. L’immersion reste sous ce seuil et quatre vues dépassent le P95 visé de 33,3 ms. La génération du terrain urbain et certaines transitions coûtent davantage. Ces essais courts caractérisent la scène en rejeu. La mémoire GPU partagée et la pile directe restent hors de cette mesure.

## Captures et revue artistique

[Survol](previews_05a/vallee_aerienne.png) · [Quartier haut](previews_05a/vallee_quartier_haut.png) · [Quartier bas](previews_05a/vallee_quartier_bas.png) · [Place](previews_05a/vallee_place_centrale.png) · [Secteur artisanal](previews_05a/vallee_secteur_artisanal.png) · [Terrasses](previews_05a/vallee_terrasses_soutenements.png) · [Pont et berges](previews_05a/vallee_pont_berges.png) · [Cascade](previews_05a/vallee_cascade.png) · [Avant/après](previews_05a/comparaison_04_05a.png)

La vidéo Godot dure 36 secondes et contient 865 images à 24 i/s en 1152 × 648. Elle traverse les deux rives et remonte vers la cascade avant de suivre Mara. [Traversée](previews_05a/traversee_05a.avi)

Les volumes provisoires donnent l’échelle des rues et des façades. Leur silhouette et leur matériau restent des repères de composition. Les soutènements, les rochers et les lisières appellent une revue en vue basse. Le comparatif avant/après utilise la même consigne de cadrage. La correction de ligne de visée s’applique au terrain 05A.

Message de commit proposé `feat: préparer l’urbanisme et les terrasses du village`. La validation de 05A précède la production des bâtiments.
