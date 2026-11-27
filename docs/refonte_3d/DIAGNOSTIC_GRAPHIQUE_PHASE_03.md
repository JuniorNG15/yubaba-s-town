# Diagnostic graphique de la zone témoin

La zone et les prototypes maison V2, marché V2, pont et Mara V2 sont acceptés comme base fonctionnelle. La finition définitive de Mara reste en phase 06. Ce document prépare la phase 04.

## Protocole

Godot 4.7.2, Intel Iris Xe, même zone, même caméra aérienne, mêmes réglages de scène et même journal local en 1152 × 720. Chaque exécution réussie mesure les intervalles d’image après deux secondes de stabilisation pendant seize secondes, puis vérifie le tour relevé et le bilan. Aucun service de simulation n’est sollicité. Le seul essai qui masque l’interface sert à isoler une condition de repro D3D12. Il est séparé de la comparaison à contenu identique. Les mesures de RAM concernent le processus Godot en échantillonnage à 500 ms. Les différences de compilation des shaders et la charge de fond ne sont pas contrôlées.

| Moteur et pilote | FPS moyen | Médiane | P95 | Pic de RAM Godot | Appels au dernier relevé | Chargement |
|---|---:|---:|---:|---:|---:|---:|
| Compatibility / OpenGL | 31,18 | 31,87 ms | 35,03 ms | 511,2 Mio | 260 | 553 ms |
| Mobile / D3D12 | 25,89 | 38,41 ms | 40,05 ms | 569,7 Mio | 228 | 392 ms |
| Mobile / Vulkan | 30,96 | 31,74 ms | 37,60 ms | 954,1 Mio | 228 | 3 384 ms |
| Forward+ / D3D12 | 16,64 | 59,24 ms | 63,28 ms | 867,2 Mio | 224 | 3 143 ms |
| Forward+ / Vulkan | 14,55 | 56,78 ms | 97,88 ms | 1 154,7 Mio | 224 | 4 925 ms |

Les cinq essais se terminent au tour 10 avec S=5, I=0, R=2. Cette comparaison comporte un lancement par paire moteur/pilote. Elle s’ajoute à l’essai de cinq minutes réussi sous Compatibility lors de la phase 03. Ces temps de chargement incluent le premier rendu et peuvent dépendre du cache. La mémoire GPU partagée reste hors mesure.

Le code DXGI `0x887a0005` correspond à `DXGI_ERROR_DEVICE_REMOVED`. Le premier appel à échouer indique où la perte devient visible. Il ne détermine pas la cause de la perte ni sa provenance. Les journaux de cette série n’incluent pas la cause détaillée retournée par `GetDeviceRemovedReason` ni une trace DRED. [Codes DXGI de Microsoft](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/dxgi-error) · [Journaux](previews_03/diagnostic/synthese.txt)

Mobile/D3D12 a également terminé avec l’interface masquée, à 26,96 i/s contre 25,89 avec interface. Les deux essais courts réussis et la perte précédemment enregistrée caractérisent un incident intermittent. Cette série ne permet pas d’attribuer l’incident à l’interface. [Perte enregistrée en phase 03](previews_03/essai-mobile.log)

## Coûts et optimisations à mesurer

Trois essais rapprochés sous Compatibility à 1152 × 720, sept secondes après stabilisation, une variable modifiée par lancement à partir de la référence. Les variantes ont été réalisées dans des scripts de mesure temporaires.

| Variante | FPS moyen | P95 | Appels au dernier relevé | Primitives au dernier relevé |
|---|---:|---:|---:|---:|
| Référence | 29,51 | 36,70 ms | 318 | 541 738 |
| Interface masquée | 30,74 | 34,82 ms | 229 | 534 860 |
| Ombres directionnelles coupées | 53,10 | 24,06 ms | 170 | 139 662 |

L’écart sans ombres en fait le premier coût à traiter sur ce cadrage. La phase 04 pourra préserver les ombres de proximité sur les bâtiments et personnages, réduire leur portée et exclure le décor secondaire avant de reprofiler. L’essai sans ombres mesure une limite de coût. La recette visuelle doit inclure les ombres retenues. [Mesures d’isolation](previews_03/diagnostic/optimisations.txt)

| Priorité | Observation | Expérience proposée |
|---|---|---|
| 1. Végétation sectorisée | La vue proche de phase 03 rapporte environ 542 000 primitives, contre 263 000 en aérienne, et 318 appels contre 256–260. Ces compteurs incluent les passages du moteur. Les arbres sont actuellement regroupés en grands lots. | Découper les MultiMesh par secteur et essence. Comparer les mêmes caméras avec et sans regroupement par secteur, puis avec et sans ombres du décor secondaire. Un lot MultiMesh global est soumis comme un seul objet de visibilité. [MultiMesh Godot](https://docs.godotengine.org/en/stable/tutorials/performance/using_multimesh.html) |
| 2. LOD des silhouettes | La maison V2 compte 7 942 triangles et 19 surfaces. Les tuiles en relief contribuent à sa lecture rapprochée. | Conserver le toit détaillé près du visiteur. Comparer un toit simplifié à rangées fusionnées et un étage de végétation lointaine. Mutualiser les matériaux et mesurer l’effet sur les appels et la mémoire. |
| 3. Éclairage mesuré | Les captures montrent des surfaces crème saturées, un horizon beige et des ombres dures. Les rendus peuvent différer selon le moteur. | Fixer un point de référence pierre/bois/enduit, équilibrer soleil et ambiance, puis tester l’exposition, la durée des ombres et la distance de projection. Garder un shader d’eau opaque sans réflexion écran. [Comparaison des moteurs Godot](https://docs.godotengine.org/en/stable/tutorials/rendering/renderers.html) |
| 4. Lisibilité en jeu | Les étiquettes se recouvrent et le tableau de bord réduit la place de l’image. | Prioriser l’habitant suivi ou sélectionné, limiter les autres noms à distance et tester un panneau replié. Garder un mode complet pour les mesures de simulation. Comparer séparément performance et lisibilité avec les deux états d’interface. |

## Préparation de la phase 04

Partir d’une carte de composition dessinée avant de régler le bruit. La vallée doit rester lisible de loin avec un profil principal et quelques ruptures de pente. Distinguer trois échelles de production.

1. **Échelle de la vallée.** Fixer crêtes, silhouettes des montagnes, versants, thalweg et sens du cours d’eau. Relier la cascade à un ressaut réel du profil. Maintenir les montagnes lointaines en maillages légers et peu ombrés.
2. **Échelle du village.** Tracer les terrasses du quartier haut et du quartier bas, un chemin de liaison et la place centrale. Définir une clairière ouverte, des lisières denses et les vues cadrées vers la rivière. Réutiliser la maison, le marché, le pont et Mara V2 comme repères.
3. **Échelle du sol.** Appliquer le bruit à l’intérieur de masques de composition. Faire varier érosion et petites bosses sans brouiller les terrasses. Utiliser un profil transversal partagé pour creuser le lit, placer l’eau sous les berges et grouper roches et plantes sur les rives. Réserver les rides à deux fréquences et amplitudes distinctes. Un ruban de chemin à largeur variable ou un masque plus net améliore son bord. [Référence de composition](references/references/village_reference.png) · [Planche artistique](references/references/direction_artistique.png)

Le plan de vallée porterait les courbes de niveau, les splines rivière et chemins, les zones végétales, les exclusions et les repères. Chaque secteur produirait terrain, décor et navigation visuelle selon sa distance à la caméra. Le registre des six destinations et l’état de présentation restent en mémoire à travers le chargement visuel. L’approche conserve les trajectoires et contacts déclarés par Python. Commencer par mesurer deux secteurs adjacents, le franchissement de leur limite et les transitions LOD sur la machine cible avant d’étendre la carte.

```mermaid
flowchart LR
    Plan["Plan de vallée · relief, eau, chemins et biomes"] --> Secteurs["Secteurs visuels et LOD"]
    Camera["Caméra"] --> Secteurs
    Secteurs --> Vue["Terrain, végétation, bâtiments et navigation"]
    Python["Événements Python"] --> Etat["État projeté et registre pérenne"]
    Etat --> Vue
```

## Décision technique

Prendre **Compatibility/OpenGL comme cible de développement et de recette sur cette Iris Xe** pour la phase 04. C’est la combinaison qui a ici la meilleure marge de mémoire et le P95 le plus bas. Le passage à Mobile/Vulkan reste une option à recontrôler avec le budget mémoire de la pile complète. Il consomme ici environ 443 Mio de plus pour une cadence moyenne équivalente. Forward+ reste sous la cible de 30 i/s avec les deux pilotes. Conserver Mobile/D3D12 dans le projet tant qu’aucun changement de réglage n’est approuvé. Le lancement explicite de Compatibility est décrit dans le [rapport de la zone](PHASE_03_ZONE_TEMOIN.md).

La scène, le réglage de rendu du projet, les règles métier et les résultats scientifiques sont préservés. La phase 04 attend une autorisation explicite.
