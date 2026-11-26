import sys

from indicateurs import explication, indicateurs
from monde import MondeAgents
from monde_info import MondeInfo

TOURS = 40


def jouer(fabrique, graines):
    somme = [dict() for _ in range(TOURS + 1)]
    fins = []
    for g in range(graines):
        m = fabrique(g)
        for t in range(TOURS + 1):
            for cle, val in indicateurs(m).items():
                somme[t][cle] = somme[t].get(cle, 0.0) + val
            if t < TOURS:
                m.avancer()
        fins.append(m)
    return somme, fins


def bilan_fin(fins):
    n = len(fins)
    consensus = sum(len({explication(h) for h in m.habitants}) == 1 for m in fins)
    camps = 0
    for m in fins:
        haut = {explication(h) for h in m.habitants if h.quartier == "haut"}
        bas = {explication(h) for h in m.habitants if h.quartier == "bas"}
        camps += len(haut) == 1 and len(bas) == 1 and haut != bas
    puits_majo = sum(sum(explication(h) == "puits" for h in m.habitants) >= 3 for m in fins)
    return consensus / n, camps / n, puits_majo / n


def afficher(titre, somme, fins, graines):
    print(f"\n=== {titre} ({graines} parties) ===")
    print("tour  infectés  croient puits  accord  confiance  à la maison")
    for t in (4, 8, 12, 20, 28, 40):
        s = {k: v / graines for k, v in somme[t].items()}
        print(f"{t:>4}  {s['contagion']:>8.2f}  {s['rumeur']:>12.0%}  {s['accord']:>6.0%}  "
              f"{s['confiance']:>9.2f}  {s['comportement']:>10.0%}")
    cons, camps, pm = bilan_fin(fins)
    touches = sum(v["cumul"] for v in somme[TOURS:]) / graines
    print(f"Fin de partie : consensus total {cons:.0%}   deux camps alignés sur les quartiers {camps:.0%}   "
          f"majorité « puits » {pm:.0%}   touchés {touches:.2f}/5")


def main():
    graines = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    s, f = jouer(lambda g: MondeAgents(graine=g), graines)
    afficher("Ancien modèle (moyenne des croyances)", s, f, graines)
    s, f = jouer(lambda g: MondeInfo(graine=g), graines)
    afficher("Nouveau modèle (transmission, démenti, oubli, confiance mobile)", s, f, graines)

    print("\n=== Sensibilité du nouveau modèle (un paramètre à la fois) ===")
    print(f"{'variante':<44}{'consensus':>10}{'camps/quartiers':>17}{'majorité puits':>16}{'croient puits t=40':>20}")
    variantes = [("paramètres par défaut", {}),
                 ("confiance entre quartiers identique (0,7)", {"confiance_autre_quartier": 0.70}),
                 ("confiance entre quartiers très faible (0,10)", {"confiance_autre_quartier": 0.10}),
                 ("gain faible (0,15)", {"gain": 0.15}),
                 ("gain fort (0,50)", {"gain": 0.50}),
                 ("oubli nul", {"oubli": 0.0}),
                 ("oubli fort (0,10)", {"oubli": 0.10}),
                 ("confiance qui ne baisse jamais", {"baisse_confiance": 0.0})]
    for nom, params in variantes:
        s, f = jouer(lambda g, p=params: MondeInfo(params=p, graine=g), graines)
        cons, camps, pm = bilan_fin(f)
        print(f"{nom:<44}{cons:>10.0%}{camps:>17.0%}{pm:>16.0%}{s[TOURS]['rumeur'] / graines:>20.0%}")


if __name__ == "__main__":
    main()
