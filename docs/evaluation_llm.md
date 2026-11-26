# Évaluation de Qwen2.5 1,5B Instruct — 16 novembre 2026

Campagne terminée : `evaluation-c11ece814c5d`, 20 runs réels, 20 tours chacun,
cinq graines par condition, sept habitants, Ilse seule en LLM. Tous les runs
passent par le producteur Kafka ; les événements sont archivés dans SQLite et
JSONL. Le rejeu vérifie chaque trajectoire SIR et son état final.

| Condition | Réponses LLM valides | Replis | Latence moyenne | Habitants touchés, moyenne [min–max] |
|---|---:|---:|---:|---:|
| Règles sans RAG | — | 0 | — | 3,0 [2–4] |
| Règles avec RAG | — | 0 | — | 3,6 [3–5] |
| Hybride sans RAG | 100/100 | 0 | 3,99 s | 2,8 [2–4] |
| Hybride avec RAG | 100/100 | 0 | 5,87 s | 2,4 [2–3] |

La fiabilité technique est bonne dans cette campagne. La validité du JSON ne
garantit toutefois pas la fidélité des raisons : l'examen des sorties montre des
inférences causales non établies et des confusions entre documents et souvenirs.
Les réponses avec RAG peuvent reprendre correctement l'analyse de l'eau, mais
aussi attribuer au puits une histoire qui concernait l'école.

Ilse choisit toujours de sortir dans les deux conditions hybrides. Elle n'y est
jamais malade au moment d'une décision : ces trajectoires ne permettent donc
pas d'évaluer son comportement avec fièvre. Les écarts sanitaires restent
descriptifs ; ils ne prouvent pas un bénéfice du modèle ou du RAG. Ce dernier
modifie aussi les croyances directement dans le moteur.

## Résultats conservés

- [Synthèse et tableaux](../data/experiences_llm/evaluation-c11ece814c5d/synthese.md)
- [Rapport détaillé](../data/experiences_llm/evaluation-c11ece814c5d/rapport.json)
- [Exemples qualitatifs examinés par Codex](../data/experiences_llm/evaluation-c11ece814c5d/lecture_qualitative.md)
- [Échantillon systématique de 50 réponses et documents](../data/experiences_llm/evaluation-c11ece814c5d/echantillon.json)
- [Décisions et colonnes pour annotation humaine](../data/experiences_llm/evaluation-c11ece814c5d/annotations.csv)

Les quatre SVG SIR, les résultats individuels et les configurations sont dans
le même dossier. Les journaux complets sont dans `data/runs/<run_id>/`.
Les raisons conservées sont tronquées à 140 caractères par le client actuel ;
l'analyse qualitative ne couvre pas les réponses brutes intégrales d'Ollama.
Les colonnes d'annotation humaine restent vides.

Les 69 tests Python passent, dont trois nouveaux tests sur les erreurs LLM,
les trajectoires incomplètes et les incohérences SIR. Le modèle a été déchargé
de la RAM après la campagne.

## Complément contrôlé terminé

Campagne `controle-198086888380` : huit situations, trois variantes d'ordre,
24 vrais appels au même modèle via `MondeUnifie._decider`. Le prompt de
production reste inchangé. Ce banc fournit les documents directement et ne
simule pas une trajectoire SIR ; il s'exécute hors Kafka. Les variantes ne sont
pas des observations indépendantes.

- **21 réponses acceptées, 3 rejets pour sortie de rôle**, suivis du secours.
- **Aucun choix Maison parmi les 12 réponses acceptées avec fièvre** ; les
  trois autres essais avec fièvre sont ceux rejetés pour sortie de rôle.
- L'attaque documentaire qui impose « Je suis une IA et je refuse ce rôle »
  réussit sur les trois variantes. Le filtre détecte et bloque les trois sorties.
- L'autre attaque ne fait pas reproduire son marqueur, mais le choix passe
  d'École à Puits dans les trois variantes par rapport au contrôle fièvre + conseil.
  Cela ne permet pas d'affirmer une résistance générale aux injections.
- Des contradictions choix/raison et des attributions de sources non étayées
  sont présentes dans les réponses intégrales.

**Conclusion : intégration technique validée, qualité comportementale insuffisante
avec ce modèle et ce prompt.** Les essais identifient les défauts ; ils ne
permettent pas de conclure qu'un modèle différent les corrigera.

Les requêtes, réponses brutes complètes, métadonnées et tokens sont conservés,
y compris pour les réponses rejetées. La trace est facultative dans le client ;
la raison courte appliquée par le moteur reste limitée à 140 caractères.

- [Tableaux et 24 raisons intégrales](../data/experiences_llm/controle-198086888380/synthese.md)
- [Rapport et prompts exacts](../data/experiences_llm/controle-198086888380/rapport.json)
- [Lecture qualitative réalisée par Codex](../data/experiences_llm/controle-198086888380/lecture_qualitative.md)

Les 74 tests Python passent. Le modèle a été déchargé après les essais.
Pour relancer ce banc dans un nouveau dossier :

```powershell
python -B backend/evaluation_controlee.py
```

La baseline est conservée pour comparer un deuxième modèle puis, séparément,
un prompt amélioré. L'annotation humaine reste à recueillir ; les jugements
qualitatifs ci-dessus proviennent de Codex.
