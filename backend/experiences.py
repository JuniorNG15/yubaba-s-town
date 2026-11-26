"""Expériences appariées sur le moteur réel, sans dépendance supplémentaire.

Exécution depuis la racine : python backend/experiences.py --graines 5 --tours 40
Les graines sont 0..N-1. Les statistiques descriptives ne sont pas une preuve
causale ni une validation épidémiologique. Aucun service LLM n'est simulé ici.
"""
import argparse
import csv
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape

import llm
from monde_unifie import DEMENTI, MondeUnifie
from indicateurs import indicateurs


AVERTISSEMENT = (
    "Simulation fictive : contexte_commun = accord * exactitude est une "
    "heuristique, pas une mesure validée. La vérité du moteur (puits=0, "
    "contact=1) est indépendante du consensus. Même graine ne garantit pas "
    "les mêmes tirages après divergence des comportements. Le RAG est lexical. "
    "Un repli en règles ne constitue jamais une preuve LLM."
)


def statistiques(valeurs):
    """Quartiles par interpolation linéaire (n-1)*p ; écart type population."""
    v = sorted(valeurs)
    if not v:
        return dict(n=0, moyenne=None, ecart_type=None, q1=None, mediane=None,
                    q3=None, min=None, max=None)

    def quantile(p):
        x = (len(v) - 1) * p
        i = int(x)
        return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (x - i)

    return dict(n=len(v), moyenne=statistics.mean(v),
                ecart_type=statistics.pstdev(v), q1=quantile(.25),
                mediane=quantile(.5), q3=quantile(.75), min=v[0], max=v[-1])


def observer(monde):
    """Même indicateur que le moteur et Godot : consensus et exactitude séparés."""
    mesures = indicateurs(monde)
    return dict(tour=monde.tour, **{k: mesures[k] for k in
                ("S", "I", "R", "accord", "exactitude", "contexte_commun")})


def executer(graine, tours=40, rag=False, dementi=None, strategie="regles",
             nombre_agents=7, **parametres):
    monde = MondeUnifie(graine=graine, rag=rag, strategie=strategie,
                        nombre_agents=nombre_agents, **parametres)
    courbe = [observer(monde)]
    debut = time.perf_counter()
    for tour in range(1, tours + 1):
        if tour == dementi:
            monde.injecter(DEMENTI, cible="puits", valeur=0,
                           source="Dispensaire", identifiant=f"dementi-{tour}")
        monde.avancer()
        courbe.append(observer(monde))
    duree = time.perf_counter() - debut
    s = monde.stats
    pic = max(p["I"] for p in courbe)
    decisions = sum(len(h.historique_decisions) for h in monde.habitants)
    eligibles = s["ok"] + s["replis"]
    resume = dict(pic=pic, moment_pic=next(p["tour"] for p in courbe if p["I"] == pic),
                  infectes_cumules=nombre_agents - courbe[-1]["S"],
                  I_final=courbe[-1]["I"], accord=courbe[-1]["accord"],
                  exactitude=courbe[-1]["exactitude"],
                  contexte_commun=courbe[-1]["contexte_commun"],
                  appels=s["appels"], ok=s["ok"], replis=s["replis"],
                  decisions=decisions,
                  taux_appel=s["appels"] / decisions if decisions else None,
                  taux_ok=s["ok"] / s["appels"] if s["appels"] else None,
                  taux_repli=s["replis"] / eligibles if eligibles else None)
    # Chronométrage réel séparé des résultats scientifiques reproductibles.
    return dict(graine=graine, condition=strategie + ("_rag" if rag else ""),
                dementi=dementi, nombre_agents=nombre_agents, resume=resume,
                courbe=courbe, injections=monde.journal_injections,
                technique=dict(duree_secondes=duree, latences_ms=s["ms"],
                               latence_ms=statistiques(s["ms"]),
                               tokens_entree=s["tokens_entree"],
                               tokens_sortie=s["tokens_sortie"]),
                preuve_llm=s["ok"] > 0,
                comparaison_llm_sans_repli=(strategie == "hybride" and
                                            s["ok"] > 0 and s["replis"] == 0))


def cle(r):
    return r["condition"] + "_dementi_" + str(r["dementi"] or "aucun")


def agreger(resultats):
    groupes = {}
    for r in resultats:
        groupes.setdefault(cle(r), []).append(r)
    sortie = {}
    for nom, runs in groupes.items():
        sortie[nom] = dict(
            graines=[r["graine"] for r in runs],
            resume={k: statistiques([r["resume"][k] for r in runs
                                    if r["resume"][k] is not None])
                    for k in runs[0]["resume"]},
            latence_ms=statistiques([v for r in runs for v in r["technique"]["latences_ms"]]),
            courbe=[dict(tour=t, **{k: statistiques([r["courbe"][t][k] for r in runs])
                                   for k in ("S", "I", "R", "accord", "exactitude", "contexte_commun")})
                    for t in range(len(runs[0]["courbe"]))])
    return sortie


def graphique(groupe, nom, chemin):
    """SVG autonome : moyenne et enveloppe interquartile pour S, I, R."""
    points = groupe["courbe"]
    n = sum(points[0][k]["moyenne"] for k in "SIR")
    def xy(t, y):
        return f"{55 + 700 * t / max(1, len(points)-1):.2f},{330 - 270*y/max(1,n):.2f}"
    elements = ['<svg xmlns="http://www.w3.org/2000/svg" width="820" height="410" viewBox="0 0 820 410">',
                '<rect width="820" height="410" fill="white"/>',
                f'<title>{escape(nom)} : moyennes SIR et dispersion Q1–Q3</title>',
                f'<text x="20" y="25" font-size="15">{escape(nom)}</text>',
                '<path d="M55 60V330H755" fill="none" stroke="black"/>',
                f'<text x="15" y="65">{n:g}</text><text x="30" y="335">0</text>',
                f'<text x="55" y="355">0</text><text x="735" y="355">{len(points)-1}</text>',
                '<text x="350" y="375">Tour (initial inclus)</text>']
    for i, (k, couleur) in enumerate(zip("SIR", ("#238443", "#d73027", "#2166ac"))):
        bande = [xy(p["tour"], p[k]["q1"]) for p in points]
        bande += [xy(p["tour"], p[k]["q3"]) for p in reversed(points)]
        ligne = " ".join(xy(p["tour"], p[k]["moyenne"]) for p in points)
        elements += [f'<polygon points="{" ".join(bande)}" fill="{couleur}" opacity="0.18"/>',
                     f'<polyline points="{ligne}" fill="none" stroke="{couleur}" stroke-width="2"/>',
                     f'<text x="{120+i*210}" y="397" fill="{couleur}">{k} moyenne ; bande Q1–Q3</text>']
    chemin.write_text("\n".join(elements + ["</svg>"]), encoding="utf-8")


def ecrire_csv(chemin, lignes):
    lignes = list(lignes)
    with chemin.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(lignes[0]))
        writer.writeheader()
        writer.writerows(lignes)


def exporter(resultats, sortie, tours):
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    groupes = agreger(resultats)
    rapport = dict(avertissement=AVERTISSEMENT,
                   protocole=dict(moteur="MondeUnifie", tours=tours,
                                  graines=sorted({r["graine"] for r in resultats}),
                                  dementis=[None, 3, 10, 20],
                                  contenu=DEMENTI, cible="puits", valeur=0, source="Dispensaire",
                                  verite=dict(puits=0, contact=1),
                                  quartiles="interpolation lineaire (n-1)*p",
                                  ecart_type="population", moment_pic="premier maximum, tour 0 inclus",
                                  taux_appel="appels / toutes decisions",
                                  taux_ok="ok / appels ; null si aucun appel",
                                  taux_repli="replis / (ok + replis), circuit ouvert inclus",
                                  modele=llm.MODELE if any(r["condition"].startswith("hybride") for r in resultats) else None,
                                  python=sys.version,
                                  sources_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                  for p in sorted(Path(__file__).parent.glob("*.py"))},
                                  corpus_sha256=hashlib.sha256(Path(__import__("corpus").CHEMIN).read_bytes()).hexdigest()),
                   individus=resultats, groupes=groupes)
    (sortie / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2,
                                                   allow_nan=False), encoding="utf-8")
    ecrire_csv(sortie / "individus.csv", (dict(condition=r["condition"], dementi=r["dementi"],
                graine=r["graine"], **r["resume"], preuve_llm=r["preuve_llm"],
                duree_secondes=r["technique"]["duree_secondes"],
                latence_ms_moyenne=r["technique"]["latence_ms"]["moyenne"])
                for r in resultats))
    ecrire_csv(sortie / "trajectoires.csv", (dict(condition=r["condition"], dementi=r["dementi"],
                graine=r["graine"], **p) for r in resultats for p in r["courbe"]))
    ecrire_csv(sortie / "statistiques.csv", (dict(groupe=nom, indicateur=k, **s)
                for nom, g in groupes.items() for k, s in g["resume"].items()))
    for nom, groupe in groupes.items():
        graphique(groupe, nom, sortie / (nom + ".svg"))
    return rapport


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graines", type=int, default=5)
    parser.add_argument("--tours", type=int, default=40)
    parser.add_argument("--sortie", default="data/experiences")
    parser.add_argument("--avec-llm", action="store_true")
    args = parser.parse_args(argv)
    if args.graines < 5 or args.tours < 20:
        parser.error("Il faut au moins 5 graines et 20 tours (démenti au tour 20).")
    if args.avec_llm:
        disponibles = llm.modeles()
        if disponibles is None or llm.MODELE not in disponibles:
            parser.error(f"Ollama indisponible ou modèle requis absent : {llm.MODELE}")
    resultats = []
    for strategie in (["regles", "hybride"] if args.avec_llm else ["regles"]):
        for rag in (False, True):
            for dementi in (None, 3, 10, 20):
                for graine in range(args.graines):
                    resultats.append(executer(graine, args.tours, rag, dementi, strategie))
                print(f"{strategie} rag={rag} dementi={dementi} : {args.graines} graines", flush=True)
    exporter(resultats, args.sortie, args.tours)
    print(AVERTISSEMENT)
    print(f"Exports : {args.sortie}")
    if args.avec_llm and not any(r["preuve_llm"] for r in resultats):
        print("Aucune décision LLM réussie : comparaison LLM non réalisée.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
