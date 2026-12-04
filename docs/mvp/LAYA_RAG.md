# Laya, Qwen et recherche documentaire

## Lancer depuis Godot

1. Utiliser le projet de la branche d’intégration et la pile directe Kafka, API Python et Godot.
2. Depuis le dossier d’intégration, lancer `docker compose up -d --build laya`. Laya répond sur le port 8081. Le service du dépôt applique une heuristique de routage.
3. Vérifier les modèles installés avec `ollama list`. Sur ce poste, les modèles utilisés sont `qwen2.5:1.5b-instruct` pour S1 et `qwen2.5:3b-instruct` pour S2. Définir `YUBABA_MODELE_S1` et `YUBABA_MODELE_S2` avant de lancer l’API pour utiliser deux autres modèles déjà installés.
4. Sélectionner **Simulation → Mode de simulation → Routeur Laya · expérimental**, puis **Documents Laya → BM25** ou **Vectoriel**. Le préréglage de l’interface route les décisions d’Ilse. Les autres habitants utilisent les règles. Ce mode expérimental est distinct des modes de santé étendue et des discussions V2.

Laya choisit un niveau de délibération selon le contexte et le budget de l’agent. Le budget permet une décision S2 par jour simulé de huit tours. Python demande à Ollama une destination autorisée et une raison courte. La fiche de l’habitant montre la route utilisée. **Bilan** compte les routes, choix Qwen réussis et replis du routeur. Le journal conserve le modèle effectif, le niveau, les identifiants des documents et le résultat de l’appel. Si Laya est injoignable, une heuristique locale propose la route. Si Ollama échoue, la décision revient aux règles du moteur.

## Configurer le RAG vectoriel

```powershell
$env:YUBABA_PG_PORT = '55433'
docker compose up -d postgres
ollama pull nomic-embed-text:v1.5
..venv\Scripts\python.exe -m pip install -r requirements-analyse.txt
$env:YUBABA_RAG_DATABASE_URL = Read-Host "URL PostgreSQL du RAG sur le port 55433"
```

Le port hôte 55433 évite un conflit avec un PostgreSQL déjà installé sous Windows. Saisir l’URL de son installation et lancer l’API depuis ce même terminal. Dans le worktree local, utiliser le Python partagé du dépôt principal. Au premier lancement, l’index est construit dans la table `yubaba_rag_documents`. Les lancements suivants réutilisent les vecteurs des documents pour le même corpus. En cas d’échec du chargement, la partie passe à BM25 et enregistre la raison.

BM25 et pgvector partent du même corpus filtré de 16 documents, des mêmes questions et de la même date simulée. Les documents donnent du contexte aux choix d’Ilse. Leur contenu reste un témoignage, et les étiquettes d’évaluation sont réservées à la comparaison.

## Vérification du corpus

| Recherche | Résultats pertinents selon les étiquettes | Résultats consultés |
|---|---:|---:|
| BM25 | 30 | 43 |
| pgvector | 26 | 49 |

L’essai interroge les sept questions aux jours 2, 5, 10 et 22, avec deux résultats au maximum par question. Les deux méthodes respectent la date de publication. Au jour 5 sur le puits, BM25 remonte `D07` et `D02`, et pgvector remonte `D02` et `D06`. Sur ce petit jeu de données et avec ces étiquettes, BM25 reste le choix initial de l’interface.

## Essai en direct

Godot a lancé une simulation de deux tours avec sept habitants et le RAG vectoriel. Le service Laya a routé Ilse vers S2 puis S1. Les deux appels Ollama ont répondu et les choix ont été appliqués. S2 a répondu en 22,8 s et S1 en 19,2 s sur cet essai. Le second appel a reçu le document `D02`. Les 56 événements du journal sont passés au vérificateur de rejeu.

La validation des réponses contrôle la destination autorisée et la présence d’une justification. Pendant l’essai, S1 a choisi le puits tout en citant la rumeur de contamination. La cohérence des justifications et l’impact de la latence sur les parties longues restent à évaluer.
