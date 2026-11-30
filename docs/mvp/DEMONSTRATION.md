# Démonstration universitaire du MVP

## A — Démonstration principale hors ligne

Depuis la racine du dépôt, lancer le profil économique à 960 × 600.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Economique
~~~

1. Annoncer **Rejeu local**. Le journal de référence fournit les événements, décisions et états historiques.
2. F1 place la caméra en survol. Montrer les deux quartiers, les services, le pont et le marché. F2 ouvre la vue immersive. Clic droit et molette orientent et rapprochent la caméra. Les flèches ou ZQSD déplacent la cible. H masque ou rétablit les panneaux.
3. Choisir Ilse dans **Habitants**, puis F3. Ouvrir sa fiche et expliquer les valeurs de confiance, de croyance, la décision et les souvenirs effectivement reçus.
4. Utiliser **Pause**, **0,5×** puis **1×**. Dans le rejeu, le Marché ferme au tour 3 et rouvre au tour 8. L’onglet **Bilan** et les courbes montrent l’évolution. Les délais réseau sont indiqués comme non mesurés.
5. Laisser atteindre le tour 10 et conclure sur **S=5, I=0, R=2**. **Rejeu** ou R remet le journal au début. La vidéo ci-dessous reprend ce parcours et contient un plan de présentation des sept modèles.

## B — Démonstration complémentaire en direct

Préparer les services avant d’entrer en salle. Avec Docker Desktop ouvert, lancer dans un premier terminal.

~~~powershell
docker start kafka
.\.venv\Scripts\python.exe -B backend/preparer_kafka.py
.\.venv\Scripts\python.exe -B backend/serveur.py
~~~

Vérifier le topic à une partition et l’API sur le port 8780. Dans un deuxième terminal, lancer le client.

~~~powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\lancer_mvp.ps1 -Mode Direct -Economique
~~~

1. Annoncer **Simulation en direct**. Dans **Simulation**, configurer sept habitants et le rythme **Synchrone**, puis choisir **Règles** pour un démarrage rapide ou **Hybride** pour Ilse avec le modèle local.
2. Démarrer, vérifier le statut du pont et attendre le premier tour. Dans **Intervenir**, envoyer un message du dispensaire sur le puits et attendre le prochain tour. Présenter la décision et le bilan réellement affichés pour ce run.
3. Pour la variante hybride, vérifier auparavant que `qwen2.5:1.5b-instruct` est installé avec `ollama list`. Une requête minimale locale réchauffe ce modèle. Réserver une minute avant la présentation.

~~~powershell
$modele = 'qwen2.5:1.5b-instruct'
$tags = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 4
if ($modele -notin $tags.models.name) { throw 'Modèle local absent. Utiliser le mode Règles.' }
$requete = @{model=$modele; prompt='Réponds uniquement OK.'; stream=$false; keep_alive='10m'; options=@{num_predict=6}}
Invoke-RestMethod 'http://127.0.0.1:11434/api/generate' -Method Post -ContentType 'application/json' -Body ($requete | ConvertTo-Json -Depth 4) -TimeoutSec 45
~~~

Le contrôle de livraison avait observé un repli avec un délai de 8 s, puis deux décisions acceptées à environ 21,4 s et 10,9 s dans un essai distinct. En cas de délai dépassé, expliquer le repli sur règles. Pour reprendre, arrêter le run avec le bouton prévu, puis sélectionner **Règles**. Si Kafka ou l’API reste indisponible, ouvrir le scénario A ou sa vidéo.

## Supports de secours

[Vidéo du rejeu](soutenance/secours_mvp.avi) · [Survol](soutenance/aerienne.png) · [Place](soutenance/place.png) · [Sept habitants](soutenance/habitants.png) · [Immersion](soutenance/immersive.png) · [Fiche d’Ilse](soutenance/fiche.png) · [Tableau de bord](soutenance/tableau_bord.png)

[Prérequis et lancement](LANCEMENT.md) · [Rapport du gel](soutenance/RAPPORT.md) · [Restaurer la sauvegarde](soutenance/RESTAURATION.md)
