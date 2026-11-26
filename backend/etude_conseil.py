import math
import sys

from monde_conseil import MondeConseil
from monde_info import MondeInfo

TOURS = 40

POLITIQUES = [
    ("aucune mesure", {"mesures": ()}),
    ("fermer l'école dès 2 cas", {"mesures": ("École",), "seuil_fermeture": 2}),
    ("fermer le marché dès 3 cas (tardif)", {"mesures": ("Marché",), "seuil_fermeture": 3}),
    ("fermer le marché dès 2 cas", {"mesures": ("Marché",), "seuil_fermeture": 2}),
    ("fermer le marché dès 1 cas (réactif)", {"mesures": ("Marché",), "seuil_fermeture": 1}),
    ("fermer école et marché dès 2 cas", {"mesures": ("École", "Marché"), "seuil_fermeture": 2}),
]


def verifier_regression(n=100):
    """Sans mesure, MondeConseil doit reproduire exactement MondeInfo."""
    for g in range(n):
        a, b = MondeInfo(graine=g), MondeConseil(graine=g, conseil={"mesures": ()})
        for _ in range(TOURS):
            a.avancer()
            b.avancer()
        if a.compter() != b.compter() or [h.croyance_puits for h in a.habitants] != [h.croyance_puits for h in b.habitants]:
            return False
    return True


def moyenne_et_erreur(valeurs):
    n = len(valeurs)
    m = sum(valeurs) / n
    var = sum((v - m) ** 2 for v in valeurs) / (n - 1)
    return m, math.sqrt(var / n)


def jouer(conseil, graines):
    touches, pics, fermes, prives, premieres = [], [], [], [], []
    for g in range(graines):
        m = MondeConseil(graine=g, conseil=conseil)
        pic = ferme = prive = 0
        premiere = None
        for t in range(TOURS):
            m.avancer()
            pic = max(pic, m.compter()["I"])
            ferme += len(m.lieux_fermes)
            prive += sum(any(l in m.lieux_fermes for l in h.habituels) for h in m.habitants)
            if m.lieux_fermes and premiere is None:
                premiere = m.tour
        c = m.compter()
        touches.append(c["I"] + c["R"])
        pics.append(pic)
        fermes.append(ferme)
        prives.append(prive)
        if premiere is not None:
            premieres.append(premiere)
    return {"touches": moyenne_et_erreur(touches), "pic": sum(pics) / graines, "ferme": sum(fermes) / graines,
            "prive": sum(prives) / graines, "premiere": sum(premieres) / len(premieres) if premieres else None}


def main():
    graines = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    print("Sans mesure, le nouveau code reproduit-il exactement MondeInfo (100 parties) ?",
          "OUI" if verifier_regression() else "NON (anormal)")
    print(f"\nEffet de la politique du conseil ({graines} parties de {TOURS} tours, 5 habitants, modèle d'information 9b)\n")
    print(f"{'politique':<38}{'touchés (± erreur)':>20}{'pic':>6}{'tours fermés':>14}{'1re fermeture':>15}{'agent-tours privés':>20}")
    for nom, conseil in POLITIQUES:
        s = jouer(conseil, graines)
        prem = f"tour {s['premiere']:.1f}" if s["premiere"] else "-"
        m, e = s["touches"]
        print(f"{nom:<38}{f'{m:.2f} ± {e:.2f}':>20}{s['pic']:>6.2f}{s['ferme']:>14.1f}{prem:>15}{s['prive']:>20.1f}")
    print("\ntouchés : habitants déjà infectés ou guéris en fin de partie (sur 5) ; ± : erreur standard de la moyenne.")
    print("agent-tours privés : nombre cumulé de tours où un habitant avait un de ses lieux habituels fermé (coût de la mesure).")
    print("Deux moyennes dont l'écart est inférieur à environ deux erreurs standard ne sont pas distinguables.")


if __name__ == "__main__":
    main()
