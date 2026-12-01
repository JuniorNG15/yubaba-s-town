# Piste d'évolution post-soutenance — Modèle épidémique SEIRHD

**Statut :** Proposition non implémentée — à étudier après la soutenance  
**Relation avec l'existant :** Le modèle actuel (S→E→Ia/Is→D→R, 5 états, phénotypes, graine fixe) est conservé pour la soutenance. Cette proposition décrit une évolution ultérieure.

---

## 1 · Motivation

Le modèle actuel (SEIR-like à 5 états avec phénotypes) est suffisant pour valider le couplage « virus ↔ croyances ↔ contacts ». Une évolution post-soutenance pourrait introduire une modélisation plus fine de la progression individuelle de la maladie, afin de répondre à des questions de santé publique plus granulaires (qui hospitalise ? qui décède ? quel effet de l'âge et des comorbidités ?).

---

## 2 · Modèle d'états proposé : SEIRHD

| État | Signification | Remplacement / ajout vs actuel |
|------|--------------|-------------------------------|
| **S** | Sain | Identique |
| **E** | Exposé / incubé | Identique |
| **I** | Infectieux | Fusionne Ia et Is en un seul état infectieux |
| **R** | Guéri / immunisé | Identique |
| **H** | Hospitalisé | **Nouveau** — agent retiré de la circulation, pris en charge |
| **D** | Décédé | **Nouveau** — agent retiré définitivement (remplace l'actuel « Détecté/isolé ») |

**Conflit de nommage à résoudre :** dans l'actuel, `D` = Détecté / isolé. Dans SEIRHD, `D` = Décédé. Il faudrait renommer l'état actuel (ex: `Iso` pour isolé) avant d'introduire `D`.

Cycle proposé :
```
S → E → I → R (guérison)
      ↘
       H → R (sortie d'hospitalisation)
       ↘
        D (décès)
```

---

## 3 · Paramètres individuels par agent

Chaque agent possède une fiche de caractéristiques propres, indépendantes de la maladie. Deux agents infectés par le même pathogène n'évoluent pas nécessairement de la même manière.

| Paramètre | Type | Description | Exemple Agent A | Exemple Agent B |
|-----------|------|-------------|-----------------|-----------------|
| `age` | entier | Âge de l'agent | 22 | 68 |
| `immune_strength` | float [0-1] | Capacité immunitaire | Élevée (0.8) | Faible (0.3) |
| `health_status` | float [0-1] | État de santé général | Bon (0.9) | Fragile (0.4) |
| `comorbidities` | liste | Facteurs de risque (diabète, cardiaque…) | [] | ["diabète", "hypertension"] |
| `infection_load` | float [0-100] | Charge infectieuse initiale simulée | 50 | 50 |
| `symptom_severity` | float [0-1] | Intensité de base des symptômes | 0.3 | 0.7 |
| `recovery_rate` | float [0-1] | Paramètre influençant la récupération | 0.7 | 0.3 |

**Attention :** ce sont des variables de simulation, pas des mesures médicales directement observables. Elles servent à calibrer les probabilités de transition.

---

## 4 · Symptômes dynamiques avec intensité

Les symptômes ne sont pas un boolème (présent/absent). Chaque symptôme possède sa propre dynamique.

### 4.1 Structure d'un symptôme

| Attribut | Type | Description |
|----------|------|-------------|
| `nom` | chaîne | Fièvre, fatigue, toux, douleurs, essoufflement… |
| `intensité_initiale` | float [0-100] | Niveau au début de l'infection |
| `vitesse_evolution` | float | Taux d'augmentation/diminution par tour |
| `durée` | entier | Nombre de tours avant résolution naturelle |
| `proba_disparition` | float [0-1] | Probabilité de disparaître à chaque tour |
| `dépendance_santé` | float [0-1] | Influence de l'état général sur l'intensité |

### 4.2 Exemple d'agent infecté

```
Agent A — Infection simulée
Fièvre      : 70/100
Fatigue     : 45/100
Toux        : 20/100
Douleurs    : 10/100
```

Un agent peut développer de la fièvre sans toux, tandis qu'un autre présente plusieurs symptômes simultanément. L'intensité de chaque symptôme évolue indépendamment selon ses propres paramètres et l'état général de l'agent.

---

## 5 · Paramètres globaux de la maladie (modifiables)

Un panneau de configuration permet de faire varier les caractéristiques de la maladie entre les runs, sans modifier le code.

| Paramètre | Type | Description | Exemple |
|-----------|------|-------------|---------|
| `taux_transmission` | float [0-1] | Probabilité de transmission par contact | 0.40 |
| `virulence` | float [0-1] | Sévérité potentielle de la maladie | 0.50 |
| `immunite_moyenne` | float [0-1] | Résistance collective de base | 0.60 |
| `duree_reference` | entier | Durée de référence en jours/tours | 14 |

Ces paramètres influencent toutes les transitions probabilistes du moteur de progression.

---

## 6 · Détermination de l'issue (guérison / hôpital / décès)

Au lieu d'une règle déterministe (`if infecté → guérit`), on utilise une fonction d'évolution probabiliste.

### 6.1 Facteurs d'évaluation

```python
factors = {
    "age": agent.age,
    "immunity": agent.immune_strength,
    "health": agent.health_status,
    "severity": disease.virulence,
    "comorbidities": len(agent.comorbidities),
    "symptom_load": somme_intensites_symptomes(agent),
}
```

### 6.2 Transitions possibles

| Transition | Dépendance principale | Issue typique |
|------------|----------------------|---------------|
| I → R | Immunité forte, santé bonne, âge jeune | Guérison rapide |
| I → I (prolongé) | Immunité moyenne, symptômes modérés | Symptômes prolongés |
| I → H | Virulence élevée, comorbidités, âge avancé | Hospitalisation |
| H → R | Soins efficaces, immunité résiduelle | Sortie d'hôpital |
| H → D | Virulence très forte, santé très faible | Décès |
| I → D | Complications rapides, vulnérabilité extrême | Décès sans hospitalisation |

Les probabilités doivent être calibrées à partir de données épidémiologiques pour obtenir des résultats réalistes.

---

## 7 · Architecture recommandée

```
┌─────────────────────────────────────────────────────────────┐
│              Disease Configuration (paramètres globaux)     │
│  taux_transmission, virulence, immunité, durée référence    │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              Agent Population (paramètres individuels)      │
│  âge, immunité, santé, comorbidities, infection_load…       │
└─────────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│         Disease Progression Engine (transitions prob.)      │
│  Infection → Symptômes dynamiques → Évolution → Issue       │
└─────────────────────────────────────────────────────────────┘
                           │
          ┌────────────────┴────────────────┐
          ▼                                 ▼
┌───────────────┐                   ┌───────────────┐
│   Recovery    │                   │ Complications │
│  (guérison)   │                   │ H → D         │
└───────────────┘                   └───────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│          Simulation Analytics (courbes, exports)            │
│  infection, guérisons, hospitalisations, décès, temps       │
└─────────────────────────────────────────────────────────────┘
```

---

## 8 · Stack technique suggérée (en complément de l'existant)

L'existant (Kafka, Godot, Ollama, PostgreSQL) reste intact. Pour cette évolution, on ajouterait :

| Outil | Rôle |
|-------|------|
| **Mesa** | Framework Python multi-agents (si on veut réécrire le cœur d'agents) |
| **NumPy / SciPy** | Distributions probabilistes, calculs de transition |
| **Pandas** | Collecte et analyse des résultats par run |
| **Matplotlib / Plotly** | Visualisation des courbes épidémiques |
| **Scikit-learn** | Calibration des paramètres sur données réelles (optionnel) |

Ces outils viendraient en **couche d'analyse et de moteur de progression**, sans remplacer le bus Kafka ni la visualisation Godot.

---

## 9 · Étapes d'implémentation (post-soutenance)

1. **Renommage d'état** : changer l'actuel `D` (Détecté/isolé) en `Iso` pour libérer `D` (Décédé).
2. **Ajout des états H et D** : étendre `EtatSante` dans `simulation/core/etat_agent.py`.
3. **Fiche agent enrichie** : ajouter `age`, `immune_strength`, `health_status`, `comorbidités`, `infection_load`, `symptom_severity`, `recovery_rate` à `creer_habitant()`.
4. **Système de symptômes** : créer une classe `Symptome` avec intensité, vitesse, durée, proba de disparition.
5. **Paramètres globaux** : ajouter un objet `DiseaseConfig` modifiable via l'interface Godot (panneau de configuration).
6. **Moteur de progression probabiliste** : remplacer la transition déterministe par une fonction de facteurs (âge, immunité, santé, virulence).
7. **Analytics** : exporter les courbes S/E/I/R/H/D par run dans `data/experiences/`.

---

## 10 · Impacts sur l'existant

| Composant | Impact | Commentaire |
|-----------|--------|-------------|
| `etat_agent.py` | Major | Nouveaux états, paramètres individuels, symptômes |
| `monde.py` | Major | Moteur de progression probabiliste |
| `contrat.py` | Mineur | Nouveaux types d'événements (`agent.hospitalisé`, `agent.décédé`) |
| `schémas Kafka` | Mineur | Nouveaux event types |
| `Godot` | Moyen | Panneau de configuration paramètres globaux, affichage H/D |
| `PostgreSQL` | Mineur | Colonnes supplémentaires dans `agent_beliefs` / nouvelle table `agent_params` |
| **Kafka / Ollama / Godot 3D** | Aucun | Contraintes non négociables préservées |

---

## 11 · Conclusion

Cette proposition transforme le modèle épidémique actuel (à 5 états, phénotypes, graine fixe) en un modèle **SEIRHD à paramètres individuels et symptômes dynamiques**. Elle est compatible avec l'architecture globale (Kafka, Godot, PostgreSQL, Ollama) mais nécessite un refactoring conséquent du cœur de simulation. Elle est donc différée à la phase post-soutenance.
