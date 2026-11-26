import sys

from indicateurs import indicateurs
from monde import MondeAgents


def main():
    graines = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    tours = 40
    somme = [dict() for _ in range(tours + 1)]
    conversations = 0
    for g in range(graines):
        m = MondeAgents(graine=g)
        for t in range(tours + 1):
            for cle, val in indicateurs(m).items():
                somme[t][cle] = somme[t].get(cle, 0.0) + val
            if t < tours:
                conversations += sum(1 for e in m.avancer() if e["type"] == "conversation")
    print(f"Moyennes sur {graines} parties (agents à règles, 5 habitants)\n")
    print("tour  infectés  touchés  croient puits  accord  confiance  à la maison")
    for t in range(0, tours + 1, 4):
        s = {k: v / graines for k, v in somme[t].items()}
        print(f"{t:>4}  {s['contagion']:>8.2f}  {s['cumul']:>7.2f}  {s['rumeur']:>12.0%}  {s['accord']:>6.0%}  "
              f"{s['confiance']:>9.2f}  {s['comportement']:>10.0%}")
    print(f"\nConversations (événements « conversation ») : {conversations / graines:.0f} par partie")
    print("« accord » : part des habitants qui partagent la même explication principale (puits ou contacts).")
    print("« confiance » est constante pour l'instant : elle ne varie pas encore dans le modèle.")


if __name__ == "__main__":
    main()
