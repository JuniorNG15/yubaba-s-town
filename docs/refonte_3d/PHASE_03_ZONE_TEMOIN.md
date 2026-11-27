# Phase 03 — Zone témoin

Les prototypes V2 ont été approuvés pour un usage provisoire et enregistrés dans le commit local `0416f4d`. Le raffinement de Mara reste prévu en phase 06. La zone est une scène Godot indépendante et le village historique reste la scène principale.

## Lancer la zone

Dans PowerShell, depuis la racine du projet.

```powershell
$godot = 'C:/Godot/godot.EXE'
$zone = 'scenes/previews/zone_temoin.tscn'
& $godot --path . $zone -- --autonome
& $godot --path . $zone -- --rejeu-reference
& $godot --path . $zone
```

Autonome affiche l’environnement et, si le journal est disponible, les habitants à leur état initial. Rejeu applique le journal complet en mémoire. Ces deux modes coupent la lecture TCP et l’interrogation périodique de l’API. En mode direct, utiliser le tableau de bord et les services habituels. Aucun changement des ports, commandes ou formats.

En cas de perte du périphérique D3D12, ajouter le moteur de secours pour ce lancement.

```powershell
& $godot --path . --rendering-method gl_compatibility --rendering-driver opengl3 $zone -- --rejeu-reference
```

| Commande | Effet |
|---|---|
| F1, F2, F3, F4 | Aérienne, immersive, suivi de Mara, inspection |
| Clic droit + déplacement, molette | Orbite et zoom |
| ZQSD, WASD, flèches | Déplacement latéral et avant/arrière |
| Début | Retour à la vue aérienne |
| M, H | Fiche de Mara, masquer ou rétablir l’interface |
| Espace, R | Pause, rejeu visuel |

## Organisation spatiale et technique

- `terrain_temoin.gd` construit un maillage indexé avec relief, colline, berges et couleurs de sommet. Les chemins et la placette sont des transitions de couleur sur le sol. La zone navigable de départ est de 64 × 64 m avec un pourtour décoratif moins dense. Taille, graine, amplitude, largeur des chemins et densité d’herbe sont réglables. Le shader d’eau anime des rides opaques, sans réflexions écran.
- `decor_temoin.gd` réutilise les GLB de l’arbre, des rochers, de la lanterne, de la caisse et de la clôture. Les arbres sont regroupés et espacés des édifices et chemins. Les MultiMesh regroupent arbres, arbustes à partir d’arbres réduits, rochers, herbes, fleurs et lames du pont. Les petites herbes et fleurs sont dépourvues d’ombres. Le tablier en bois et sa collision simple relient les deux rives. La placette et le pont conservent un rôle exclusivement visuel dans la simulation.
- La maison et le marché V2 utilisent les ancres importées. École, Atelier, Dispensaire et Puits gardent chacun un emplacement et une arrivée distincts. L’atelier se trouve de l’autre côté du pont. École, Atelier et Dispensaire sont repérés par des panneaux provisoires. Le puits est une structure visuelle réalisée à partir de la géométrie réutilisée de la scène historique. La simulation conserve exactement ses six destinations.
- `navigation_temoin.gd` construit un graphe AStar3D au chargement, à partir du relief, des empreintes des bâtiments et d’une bande praticable sur le tablier. Il écarte le lit immergé et les pentes trop fortes. Les diagonales demandent deux voisins latéraux libres. Un événement de déplacement crée un trajet vers l’ancre correspondante. Si le graphe ne trouve pas de trajet, le visuel reste en place et son lieu métier reste celui donné par Python.
- `camera_temoin.gd` possède ses quatre cadrages, sa transition et sa garde au-dessus du terrain. La scène réutilise le tableau de bord, le registre, le lecteur de tours et l’état de présentation existants. L’inspection ajoute le mode, le FPS, le temps d’image approximatif et les appels de rendu.
- Mara V2 est attachée à `corvale-001`. Le déplacement visuel cadence `Walk`, l’arrêt `Idle` et une conversation reçue peut déclencher `Talk` à l’arrêt. L’orientation interpole vers le prochain point. La pause fige la marche. Les six autres habitants gardent leurs représentations temporaires et leurs états métier.

## Vérification fonctionnelle

Le test `test_zone_temoin.gd` compare les onze tours de la zone à la scène historique, par identifiant. La projection compare les lieux, la santé, les croyances, les décisions, les souvenirs, les conversations, les fermetures et les courbes. Le test exerce la traversée du pont, une destination hors zone, le zoom, le suivi, la pause, le rejeu et le changement de run. Résultat de référence **494 événements, sept habitants, onze points, tour 10 et S=5/I=0/R=2**.

Les 89 tests Python, les trois tests Godot existants et le test de zone passent. Les SHA-256 du journal, de la base SQLite, du WAL et du SHM correspondent à la référence.

## Mesures et captures

Mesures de Godot 4.7.2 sur Iris Xe. Compatibility/OpenGL, deux secondes de stabilisation, mesures depuis la boucle d’image. La médiane des résultats de trois lancements est indiquée pour chaque résolution aérienne en rejeu. Le pic résident est le maximum relevé par groupe. Les essais courts durent sept secondes, le lancement de capture seize secondes. L’autonome reste au tour initial.

| Mode, résolution | FPS moyen | Médiane | P95 | RAM résidente | Appels au dernier relevé |
|---|---:|---:|---:|---:|---:|
| Rejeu, aérienne, 960 × 600 | 30,88 | 32,47 ms | 34,19 ms | 527,7 Mio | 256 |
| Rejeu, aérienne, 1152 × 720 | 30,61 | 32,56 ms | 34,65 ms | 520,1 Mio | 256–260 |
| Rejeu, proche, 1152 × 720 | 28,28 | 35,12 ms | 37,92 ms | 512,0 Mio | 318 |
| Autonome, aérienne, 1152 × 720 | 31,19 | 32,04 ms | 34,15 ms | 506,5 Mio | 232 |

Le chargement aérien varie de 339 à 1 988 ms à 1152 × 720. La vue proche relève environ 542 000 primitives contre 263 000 en aérienne et davantage d’appels de rendu. Les compteurs agrègent les passages du moteur. Le regroupement de la végétation et les repères provisoires légers réduisent les appels du premier prototype aérien, de 455 à environ 260. Les lots MultiMesh étendus peuvent augmenter les primitives soumises en vue proche. Pour la suite, les diviser par secteurs et mesurer séparément le coût des ombres. La mémoire GPU partagée n’a pas été mesurée.

Sur la configuration actuelle, l’objectif de 30 i/s est atteint en aérienne sous Compatibility et reste sous le seuil en vue proche. Mobile/D3D12 a de nouveau perdu le périphérique, code `0x887a0005`. Le dernier essai a été interrompu pour éviter la répétition massive des erreurs. Le premier tampon signalé était demandé par le dessin des courbes, sans preuve que le tableau de bord soit la cause. Le réglage du projet reste Mobile/D3D12. Aucun service externe n’a été démarré pour une mesure directe. [Mesures par essai](previews_03/mesures-finales.txt) · [Journal D3D12](previews_03/essai-mobile.log)

Le rejeu et son maintien à l’écran pendant **cinq minutes** sous Compatibility à 1152 × 720 se sont terminés avec le code 0, tour 10 et bilan attendu. FPS moyen **30,68**, médiane **32,54 ms**, P95 **34,33 ms**, pic résident **512,0 Mio** et 260 appels au relevé final. [Journal de stabilité](previews_03/essai-stabilite-5min.log)

Les neuf captures ont été rendues sous Compatibility. [Aérienne](previews_03/zone_temoin_vue_aerienne.png) · [Entrée](previews_03/zone_temoin_entree.png) · [Maison](previews_03/zone_temoin_maison.png) · [Marché](previews_03/zone_temoin_marche.png) · [Rivière](previews_03/zone_temoin_riviere.png) · [Pont](previews_03/zone_temoin_pont.png) · [Mara](previews_03/zone_temoin_mara.png) · [Immersive](previews_03/zone_temoin_vue_immersive.png) · [Interface](previews_03/zone_temoin_interface.png)

Le parcours enregistré par Godot Movie Maker présente une orbite, le suivi de Mara, le pont et le retour sur le bilan. Le fichier AVI contient 415 images, soit 17,29 s à 24 i/s en 1152 × 648. [Vidéo du rejeu](previews_03/zone_temoin_parcours.avi)

## Limites et préparation du monde ouvert

Le graphe travaille sur les zones géométriques et conserve une vue discrète du relief. Il ne modélise pas les croisements entre agents, les itinéraires piétons sur plusieurs secteurs ou une foule. Les tours rapides peuvent réorienter un habitant avant son arrivée graphique. Le cycle de jour et de nuit, les intérieurs et les autres bâtiments définitifs restent hors de cette phase. La maison conserve son modèle détaillé V2. Pour l’extension du monde, comparer un LOD de toit par secteur avec le modèle actuel avant de le généraliser.

Message de commit proposé — `feat: intégrer la première zone témoin du monde vivant`.
