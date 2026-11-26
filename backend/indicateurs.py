from monde import MAISON


def explication(h):
    """Explication principale d'un habitant : l'eau du puits ou les contacts."""
    return "contact" if h.croyance_contact >= h.croyance_puits else "puits"


def indicateurs(monde):
    """Exactitude = part dont l'explication principale est le contact (egalite incluse).

    La transmission du modele se fait uniquement par contact.
    contexte_commun = accord * exactitude : un consensus sur le puits vaut zero.
    """
    hs = monde.habitants
    n = len(hs)
    c = monde.compter()
    puits = sum(explication(h) == "puits" for h in hs)
    accord = max(puits, n - puits) / n
    exactitude = (n - puits) / n
    return {
        **c,
        "exactitude": exactitude,
        "contexte_commun": accord * exactitude,
        "contagion": c["I"],                                              # infectés en ce moment
        "cumul": c["I"] + c["R"],                                         # personnes déjà touchées
        "rumeur": sum(h.croyance_puits >= 0.5 for h in hs) / n,           # croient au puits contaminé
        "accord": accord,                              # part partageant la même explication
        "confiance": sum(h.confiance for h in hs) / n,                    # confiance moyenne envers le dispensaire
        "comportement": sum(h.lieu == MAISON for h in hs) / n,            # part restée à la maison
    }
