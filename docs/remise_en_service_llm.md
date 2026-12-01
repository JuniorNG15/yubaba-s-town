# Remise en service du LLM local

## Objectif et critère de réussite

Installer Ollama normalement sous Windows, récupérer le modèle local
`qwen2.5:1.5b-instruct`, puis obtenir cinq décisions LLM valides dans le moteur
unifié avec RAG, Kafka et SQLite. Une décision de secours ne compte pas comme
une décision LLM réussie. La validation concerne le fonctionnement technique,
pas encore la qualité du comportement ni un bénéfice épidémique.

## Matériel vérifié

- Windows 11 Famille, processeur Intel i5-1135G7, graphique Intel Iris Xe.
- Environ 8 Go de RAM ; la disponibilité doit être contrôlée avant le test.
- Environ 20,8 Go libres sur le disque avant téléchargement.
- Installation vérifiée : Ollama 0.40.16, installateur officiel complet Windows.
- Modèle installé : Qwen2.5 1,5B Instruct quantifié Q4_K_M, environ 986 Mo sur disque.

L'installateur complet inclut les bibliothèques GPU, même si ce test utilise
le CPU. Aucun autre modèle n'est récupéré à cette étape. L'exécutable téléchargé
doit avoir l'empreinte SHA256 suivante (manifest winget 0.40.16) :

```text
84db4f756ddc9e091142a85cdc0f7ae5db68bc9b3e075f114388b326f8ed912d
```

Sources : [Windows Ollama](https://docs.ollama.com/windows),
[modèle](https://ollama.com/library/qwen2.5:1.5b-instruct),
[version 0.40.16](https://github.com/ollama/ollama/releases/tag/v0.40.16).

## Fichiers de cette étape

```text
config/validation_llm.json       run court : Ilse en LLM, cinq tours, RAG activé
backend/validation_llm.py        vérification réelle et rapport
backend/test_validation_llm.py   contrôle du calcul des métriques de validation
data/validation_llm.json         rapport du dernier essai, créé à l'exécution
data/runs/<run_id>/              événements et rapport propres à chaque essai
.tools/OllamaSetup-0.40.16.exe    téléchargement temporaire, ignoré par Git
```

## Commandes Windows après installation

Terminal PowerShell 1, après ouverture d'un nouveau terminal pour actualiser PATH :

```powershell
ollama --version
ollama pull qwen2.5:1.5b-instruct
ollama list
```

Ollama Windows démarre normalement son serveur en arrière-plan. Si l'API ne
répond pas et qu'aucun serveur Ollama n'est déjà lancé, exécuter dans ce terminal :

```powershell
ollama serve
```

Terminal PowerShell 2, depuis la racine du projet :

```powershell
.\.venv\Scripts\Activate.ps1
$env:OLLAMA_URL = 'http://127.0.0.1:11434'
$env:OLLAMA_MODELE = 'qwen2.5:1.5b-instruct'
docker compose up -d kafka
python backend/preparer_kafka.py
python backend/validation_llm.py
```

Le test commence par un appel JSON réel, qui charge le modèle. Il lance ensuite
le producteur du projet et vérifie le journal SQLite. Le premier appel dispose
de 180 secondes ; chaque décision du run dispose de 120 secondes pour tenir
compte du CPU et de la pression mémoire.

## Résultat attendu et test

Le rapport doit contenir :

- `success: true` ;
- cinq appels et cinq décisions LLM valides pour Ilse ;
- aucun repli ;
- au moins une décision exposée à des documents RAG ;
- une version serveur et une empreinte du modèle installé ;
- les tokens et latences ;
- un journal permettant de reconstruire le même SIR.

Le modèle est déchargé de la RAM à la fin du test. Ses fichiers restent installés.
Le paramètre `--garder-charge` désactive seulement ce déchargement final.

## Erreurs et diagnostic

| Erreur | Correction |
|---|---|
| `ollama` introuvable | Ouvrir un nouveau PowerShell ou utiliser le chemin complet de l'exécutable installé. |
| API inaccessible | Vérifier Ollama, le port 11434 et `OLLAMA_URL`. |
| Modèle absent | Terminer `ollama pull`, puis contrôler `ollama list`. |
| RAM insuffisante | Fermer proprement les applications inutiles ; conserver les sessions avec travail non enregistré. |
| Kafka indisponible | Vérifier Docker et `python backend/preparer_kafka.py`. |
| Réponse invalide ou timeout | Examiner `data/validation_llm.json` et le log du producteur ; le secours continue à être tracé mais ne valide pas l'étape. |

## Checklist

- [x] Installateur complet téléchargé et SHA256 conforme, signature Windows valide.
- [x] Installation standard terminée (code 0) et version vérifiée.
- [x] Modèle téléchargé et présent dans `ollama list`.
- [x] Premier appel JSON valide.
- [x] Cinq décisions du moteur unifié réellement issues du modèle.
- [x] RAG présent, journal SQLite vérifié et rapport enregistré.
- [x] Modèle déchargé après le test pour libérer la mémoire.

L'état réel est déterminé par le rapport produit à l'exécution ; la présence de
ce guide ou de la configuration n'implique pas que la validation a réussi.

## Résultat réel du 16 novembre 2026

Run : `validation-llm-872fa1fd8d0e4dd0be649fd96286341a`.
Le rapport `data/validation_llm.json` indique `success: true`.

| Mesure | Résultat |
|---|---:|
| Premier appel structuré, chargement inclus | 4 191 ms |
| Décisions LLM valides | 5 / 5 |
| Replis sur règles | 0 |
| Décisions exposées au RAG | 4 / 5 |
| Latence moyenne des décisions | 3 485,8 ms |
| Latence maximale | 4 955 ms |
| Tokens d'entrée | 1 824 |
| Tokens de sortie | 206 |
| Durée totale du test | 23,6 s |

Modèle : `qwen2.5:1.5b-instruct`, identifiant court `65ec06548149`.
Les décisions, documents et transitions sanitaires ont été publiés via Kafka
et archivés dans SQLite ; le vérificateur de rejeu retrouve le SIR final S=5,
I=0, R=2. Le modèle a répondu au déchargement avec `done_reason: unload`.

Après le test, le serveur installé a été relancé en arrière-plan, sans fenêtre,
avec `OLLAMA_NUM_PARALLEL=1` et `OLLAMA_MAX_LOADED_MODELS=1`. Ces réglages sont
propres à ce processus ; ils ne modifient pas les variables Windows permanentes.
L'API répond sur `http://127.0.0.1:11434` et `ollama ps` ne montre aucun modèle
actuellement chargé. Les journaux de ce serveur sont dans
`data/ollama-serve.stdout.log` et `data/ollama-serve.stderr.log`.

Cette réussite valide la remise en service technique d'un premier modèle.
La comparaison de plusieurs modèles et l'évaluation comportementale restent
des étapes distinctes à effectuer ensuite.
