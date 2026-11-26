# Phase 01 — Comparatif des moteurs de rendu

## Protocole

Godot 4.7.2 sur Windows et Intel Iris Xe. Même scénario JSONL de référence, scène `main.tscn`, caméra orthographique, tableau de bord actif, géométrie inchangée, graine 42 et sept habitants. Chaque essai initialise le tour 0, attend le premier rendu, stabilise la vue deux secondes en pause et mesure environ 16,5 s après reprise. Le test contrôle le bilan au tour 10 avant de quitter. Les exécutions sont séquentielles. Chaque répétition visite 960 × 600 puis 1152 × 720, et chaque résolution passe par Forward+, Mobile, puis Compatibility.

Le moteur et le pilote ont été choisis par arguments de lancement. Forward+ et Mobile utilisent D3D12, Compatibility utilise OpenGL 3. Les éclairages, ombres, environnement, tonemapping et glow ont gardé les mêmes réglages. Les captures montrent donc le rendu réellement obtenu avec chaque pilote. `project.godot` est identique au commit de référence.

Les intervalles entre appels de la boucle d’image sont chronométrés avec l’horloge monotone Godot. Le FPS moyen est le nombre d’intervalles divisé par leur durée cumulée. La médiane et le P95 par essai sont les rangs supérieurs dans la série triée. Le temps de chargement va de l’instanciation à la première image, journal et tour 0 inclus. Le pic de RAM résidente est le plus grand `WorkingSet64` observé, avec une sonde système environ toutes les 500 ms. Les compteurs de mémoire GPU ou partagée n’étaient pas instrumentés pour cette série.

Docker Desktop, WSL et Ollama étaient présents en arrière-plan. La sonde locale a trouvé les ports 9092 et 11434 ouverts et les ports de l’API et du pont refusés. Le rejeu lit le journal local sans appeler ces services. La charge de fond et l’état des caches de shaders n’ont pas été contrôlés. Quelques tests sans fenêtre ont été exécutés pendant les premiers essais. Les répétitions permettent de voir la dispersion, avec un ordre moteur fixe qui laisse un effet potentiel de chauffe ou de cache.

La série a été exécutée avant l’ajout du contrôle final de fermeture des objets JSON. Ce contrôle intervient pendant le chargement du journal, avant la fenêtre chronométrée des images.

Commande de répétition depuis la racine, à adapter avec les couples `forward_plus d3d12`, `mobile d3d12` et `gl_compatibility opengl3`.

```powershell
& 'C:/Godot/godot.EXE' --path . --rendering-method mobile --rendering-driver d3d12 `
    --resolution 1152x720 --script docs/refonte_3d/mesurer_rendu.gd -- "$env:TEMP/mobile.png"
```

## Mesures

Les valeurs agrégées correspondent à la médiane des résultats par essai, sauf la RAM qui est le maximum des pics observés. Les mesures par essai incluent le pilote effectivement utilisé, la résolution, les intervalles comptés, le résultat du processus et les alertes du moteur. [Mesures brutes JSONL](renderers-mesures.jsonl)

| Résolution | Moteur / pilote | FPS | Médiane image (ms) | P95 (ms) | Pic RSS (Mio) | Chargement (ms) |
|---|---|---:|---:|---:|---:|---:|
| 960 × 600 | Forward+ / d3d12 | 25,15 | 39,18 | 43,99 | 620,5 | 344,32 |
| 960 × 600 | Mobile / d3d12 | 41,39 | 24,17 | 25,99 | 578,3 | 349,06 |
| 960 × 600 | Compatibility / opengl3 | 42,50 | 22,62 | 29,47 | 514,7 | 338,56 |
| 1152 × 720 | Forward+ / d3d12 | 20,97 | 46,80 | 52,11 | 616,7 | 376,17 |
| 1152 × 720 | Mobile / d3d12 | 37,98 | 25,90 | 28,74 | 534,5 | 301,42 |
| 1152 × 720 | Compatibility / opengl3 | 36,40 | 27,32 | 32,98 | 490,6 | 330,58 |

18 essais sont retenus, soit trois par couple moteur et résolution. Deux essais terminés avec succès ont mesuré une fenêtre effectivement ouverte à 1920 × 1051. Ils restent dans les mesures brutes avec `retenu=false` et ont été répétés à la bonne taille. Les 20 lancements ont quitté avec le code 0. Aucun avertissement ni erreur du moteur n’a été relevé dans leurs journaux. Les premiers chargements observés à 960 × 600 avec Mobile et Compatibility ont pris environ 2,24 s et 5,64 s. Les résultats de chargement des premiers essais et des lancements suivants figurent séparément dans le JSONL.

## Captures et différences visuelles

- [Forward+ · D3D12 · 1152 × 720](rendu-forward_plus.png) conserve le fond bleu ardoise, les toits chauds et les ombres directionnelles à bordure douce.
- [Mobile · D3D12 · 1152 × 720](rendu-mobile.png) restitue un fond, des couleurs de surface et une ambiance proches de Forward+ sur ce cadrage.
- [Compatibility · OpenGL 3 · 1152 × 720](rendu-gl_compatibility.png) affiche un fond cyan clair, des surfaces sensiblement plus lumineuses et des contours d’ombre plus marqués. Les panneaux et les courbes restent lisibles.

Les captures montrent le même tour final. La position 3D exacte d’un personnage en déplacement peut varier entre deux images, selon les intervalles d’actualisation, même avec le même journal et la même suite pseudo-aléatoire.

## Recommandation

**Tester la future zone témoin avec Mobile sur D3D12 en premier.** À 1152 × 720, Mobile atteint 37,98 i/s et un P95 de 28,74 ms, avec un rendu proche de Forward+ sur les captures. Compatibility atteint 36,40 i/s, avec un pic résident inférieur d’environ 44 Mio et un P95 de 32,98 ms. Garder Compatibility comme option mesurable si la pression mémoire devient prioritaire et si le rendu est adapté à la palette.

Forward+ atteint 20,97 i/s contre 21,25 i/s dans l’essai unique de phase 00 à 1152 × 720. À 960 × 600, les valeurs sont de 25,15 contre 25,73 i/s. Les écarts sont faibles sur ce protocole, avec un P95 un peu plus haut en phase 01 et des conditions de fond différentes. Le test permet de choisir une première piste de rendu pour le prototype. La fluidité avec de nouveaux assets, davantage d’habitants et les services actifs ensemble reste à vérifier. Le réglage du projet demeure Forward+ jusqu’à validation.
