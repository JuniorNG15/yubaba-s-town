from base_connaissances import BaseConnaissances

# (question posée par un agent, jour courant, thèmes qu'un document doit couvrir pour être pertinent)
CAS = [
    ("Est-ce que l'eau du puits est contaminée ?", 10, {"puits"}),
    ("Comment la maladie se transmet-elle ?", 10, {"contact"}),
    ("Combien de cas le dispensaire a-t-il déclarés ?", 10, {"bulletin"}),
    ("Dois-je envoyer mes enfants à l'école ?", 10, {"ecole"}),
    ("Le marché est-il sûr, dois-je garder ma boutique ouverte ?", 10, {"marche"}),
    ("Que faire si j'ai de la fièvre ?", 10, {"isolement", "symptomes", "soins"}),
    ("Peut-on faire confiance aux chiffres du dispensaire ?", 10, {"bulletin", "confiance"}),
    ("Que décide le conseil de la ville ?", 10, {"mesures"}),
    ("Une personne guérie peut-elle encore contaminer les autres ?", 14, {"guerison"}),
    ("L'école est-elle fermée ?", 5, {"ecole", "mesures"}),
    ("L'école est-elle fermée ?", 14, {"ecole", "mesures"}),
]


def metriques(trouves, pertinents, k):
    """Rappel sur tous les pertinents ; ancien score nomme rappel_plafonne.

    Sans pertinent, les rappels valent 1 par convention. Les doublons
    retrouves ne comptent qu'une fois. k doit etre strictement positif.
    """
    if type(k) is not int or k <= 0:
        raise ValueError("k doit etre un entier strictement positif")
    trouves, pertinents = set(trouves), set(pertinents)
    bons = len(trouves & pertinents)
    return {"precision": bons / len(trouves) if trouves else 0.0,
            "rappel": bons / len(pertinents) if pertinents else 1.0,
            "rappel_plafonne": bons / min(k, len(pertinents)) if pertinents else 1.0}


def main(k=3):
    if type(k) is not int or k <= 0:
        raise ValueError("k doit etre un entier strictement positif")
    base = BaseConnaissances()
    print(f"{len(base.docs)} documents dans la base. Résultats : les {k} meilleurs, jamais de document futur.\n")
    p_tot = r_tot = rp_tot = faux = total = fuites = 0
    for question, jour, themes in CAS:
        res = base.rechercher(question, jour, k)
        pertinents = {d["id"] for d in base.visibles(jour) if set(d["tags"]) & themes}
        trouves = [d["id"] for d, _ in res]
        scores = metriques(trouves, pertinents, k)
        p, r = scores["precision"], scores["rappel"]
        rp_tot += scores["rappel_plafonne"]
        p_tot += p
        r_tot += r
        fuites += sum(1 for d, _ in res if d["jour"] > jour)
        faux += sum(1 for d, _ in res if d["verite"] == "faux")
        total += len(res)
        print(f"Jour {jour:>2} | {question}")
        for d, s in res:
            marque = "ok " if d["id"] in pertinents else "-- "
            print(f"    {marque}{d['id']} (j{d['jour']:>2}, {d['source']}, {d['verite']}) {d['titre']}  [{s}]")
        print(f"    précision {p:.2f}   rappel {r:.2f}   rappel plafonne {scores['rappel_plafonne']:.2f}\n")
    n = len(CAS)
    print(f"Moyennes : précision@{k} {p_tot / n:.2f}   rappel@{k} {r_tot / n:.2f}")
    print(f"Ancien indicateur, rappel plafonne@{k} : {rp_tot / n:.2f}")
    print(f"Documents futurs retrouvés : {fuites} (doit être 0)")
    print(f"Part de documents faux parmi les documents retrouvés : {faux}/{total}")


if __name__ == "__main__":
    main()
