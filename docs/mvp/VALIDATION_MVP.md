# MVP V1.0 — architecture et validation

Le moteur Python calcule les décisions, contacts, transitions et interventions. Kafka transporte les événements versionnés. Le pont TCP relaie le run vers Godot, dont le lecteur valide l’ordre des tours avant de projeter l’état et les courbes. Le tableau de bord envoie les commandes à l’API HTTP locale. SQLite et le journal JSONL servent au contrôle et au rejeu. Ollama intervient uniquement pour les agents configurés en mode hybride.

La scène `scenes/world/yubaba_mvp.tscn` assemble le village sur la vallée sectorisée. La navigation AStar3D, les animations et la caméra appartiennent à la représentation visuelle. Les ancres des six destinations et les identifiants des agents gardent leur rôle historique. Les parcelles décoratives ne créent pas de lieux métier supplémentaires.

## Tests et intégrité

Les 89 tests Python et les neuf tests Godot passent. Le test MVP compare les onze projections à la scène historique et contrôle les habitations, étals, destinations, itinéraires, clips, changement de run, commandes de lecture et coupure de caméra devant la Maison. Le rejeu historique conserve 494 événements, sept habitants, onze tours et points de courbe et **S=5, I=0, R=2** au tour 10. Les quatre empreintes SHA-256 correspondent aux valeurs du rapport de la vallée. [Rapport de phase 04](../refonte_3d/PHASE_04_MONDE_OUVERT.md) · [Test MVP](previews/final-test-mvp.log)

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s backend -p 'test_*.py'
$godot = 'C:/Godot/godot.EXE'
foreach ($n in @('node_3d','tableau_bord','phase01','zone_temoin','vallee','urbanisme','architecture','architecture_r','mvp')) {
    $p = Start-Process $godot -WindowStyle Hidden -Wait -PassThru -ArgumentList @('--headless','--path','.','--script',"test_$n.gd")
    if ($p.ExitCode -ne 0) { throw "Échec de test_$n.gd" }
}
powershell -NoProfile -ExecutionPolicy Bypass -File tools/art_pipeline/validators/mesurer_mvp.ps1 -Suffixe '-livraison'
```

## Validation en direct

Le validateur a démarré l’API locale avec les routes existantes, le producteur Python, le pont Kafka et la scène MVP en Godot sans fenêtre. Il a utilisé des copies et une base neuve sous `.godot/`, puis a comparé le bilan publié dans SQLite avec le bilan projeté par Godot.

| Essai direct | Journal du contrat | Tour final | Bilan Godot |
|---|---:|---:|---|
| Règles, sept habitants | 359 événements | 7 | S=5, I=0, R=2 |
| Hybride, Ilse avec Qwen 1,5B | 98 événements | 2 | S=5, I=2, R=0 |

En mode Règles, le message du dispensaire a été journalisé et Godot a projeté une mesure. En mode hybride, deux décisions Ollama ont été acceptées et projetées. L’appel a pris environ 21,4 s puis 10,9 s dans les métriques enregistrées. Un premier essai avec un délai de huit secondes avait activé le repli existant. Ces essais courts vérifient la chaîne de transport et la projection, avec un bilan propre à chaque run. [Premier essai](previews/final-direct-premier.log) · [Validation directe](previews/final-direct.log)

## Mesures sur Iris Xe

Rejeu dans le village MVP sous Compatibility/OpenGL, cinq secondes par vue. Les deux résolutions utilisent aussi des profils différents. Le profil Économique désactive les ombres directionnelles. Il convient à la soutenance sur la machine testée.

| Vue | 1152 × 720 Équilibré | P95 | 960 × 600 Économie | P95 |
|---|---:|---:|---:|---:|
| Survol | 29,4 i/s | 39,4 ms | 38,7 i/s | 29,5 ms |
| Immersion | 23,7 i/s | 49,0 ms | 27,4 i/s | 60,8 ms |
| Place | 26,3 i/s | 42,9 ms | 33,1 i/s | 45,7 ms |
| Suivi de Mara | 27,1 i/s | 67,3 ms | 44,1 i/s | 27,4 ms |
| Traversée | 36,7 i/s | 35,3 ms | 50,3 i/s | 27,1 ms |

Premier affichage à 5,51 s en Équilibré et à 4,66 s en Économie. Pics de RAM résidente de 585,5 et 540,1 Mio. Chargement maximal d’un secteur en traversée de 17,56 et 8,69 ms. L’immersion garde des pics de temps d’image sur les deux profils. La mémoire GPU partagée et un essai d’endurance du MVP restent à mesurer. [Équilibré](previews/final-1152x720-livraison.log) · [Économie](previews/final-960x600-livraison.log)

## Limites et suite après la soutenance

- Les six variantes partagent la morphologie et les clips de Mara. Les palettes, couvre-chefs et proportions permettent de les distinguer en jeu.
- Les chemins sont visuels. Les déplacements physiques n’entrent pas dans le calcul scientifique des contacts. Les interventions disponibles restent celles prévues par le moteur existant.
- Les services, le puits, les décors et les animations utilisent des réemplois stylisés. Le raffinement des silhouettes, des forêts et des berges relève du backlog.
- Le mode de démonstration hors ligne exige le journal historique local. Le mode direct dépend de la pile locale. Les mesures de rendu restent des essais courts sur la machine cible.
