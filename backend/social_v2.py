"""Discussion déterministe du puits et provenance des éléments examinés."""

from collections import deque

from monde_info import message_de, observation_anterieure
import llm

PARTICIPANTS = ("Tomas", "Mara", "Ilse")
GAIN_MAX = 0.15
QUESTIONS_RUMEUR = {
    "source": "D’où vient cette information ?",
    "temoignage": "Est-ce que tu le tiens de quelqu’un qui l’a vu ?",
    "relais": "Sais-tu qui en a parlé en premier ?",
}


def poids(preuve, confiance, credibilite=0.5, objection=0.0):
    return (preuve["fiabilite"] * preuve["pertinence"] * (1 - preuve["incertitude"])
            * (0.5 + 0.5 * confiance) * (0.5 + 0.5 * credibilite) * (1 - objection))


def reviser(avant, contributions, deja_evaluees):
    """Évalue une seule fois chaque provenance, dans l'ordre des arguments."""
    nouvelles = {}
    for provenance, signal in contributions:
        if provenance not in deja_evaluees:
            nouvelles.setdefault(provenance, signal)
    deja_evaluees.update(nouvelles)
    signal = sum(nouvelles.values()) / len(nouvelles) if nouvelles else 0.0
    resistance = 1 - 0.5 * abs(2 * avant - 1)
    apres = max(0.0, min(1.0, avant + GAIN_MAX * resistance * signal))
    return apres, nouvelles, resistance


class DiscussionPuits:
    def __init__(self, variante=None, dialogues_ollama=False):
        self.variante = variante
        self.rumeurs = deque()
        self.rumeurs_connues = {}
        self.evaluees = set()
        self.provenances_par_croyance = {}
        self.traces = {}
        self.echanges_recents = {}
        self.formulations_restantes = 2 if dialogues_ollama else 0
        self.rumeurs_formulees = set()

    def formuler_question(self, acte, rumeur, reprise):
        provenance = rumeur["provenance"]
        if not self.formulations_restantes or provenance in self.rumeurs_formulees:
            return None
        self.formulations_restantes -= 1
        self.rumeurs_formulees.add(provenance)
        contexte = ("L’auditeur a déjà discuté du puits." if reprise
                    else "L’auditeur entend cette affirmation pour la première fois.")
        choix = llm.decider(
            "Choisis une formulation pour demander l’origine d’une rumeur. Réponds en JSON.",
            f"{contexte} Le locuteur rapporte un message sur le puits. "
            f"Choisis une clé dans {QUESTIONS_RUMEUR}. Donne une raison courte.",
            QUESTIONS_RUMEUR, timeout=12)
        cle = choix.get("choix")
        if choix["ok"] and cle in QUESTIONS_RUMEUR:
            acte["texte"] = QUESTIONS_RUMEUR[cle]
            return dict(statut="ollama", modele=llm.MODELE, acte_id=acte["id"], ms=choix["ms"])
        self.formulations_restantes = 0
        return dict(statut="repli", modele=llm.MODELE, acte_id=acte["id"], ms=choix["ms"],
                    categorie=choix.get("categorie", "reponse_invalide"))

    def argumenter(self, monde, tour, evts, auditeur, auteur, sujet, conviction,
                   confiance, souvenir, souvenir_auditeur):
        connues = self.rumeurs_connues.get(auteur.id, {})
        recues = self.rumeurs_connues.get(auditeur.id, {})
        rumeur = next((r for p, r in connues.items() if p not in recues and r["tour_reception"] < tour), None)
        if rumeur:
            sujet = "puits"
        theme = "le puits pourrait être en cause" if sujet == "puits" else "les contacts pourraient expliquer la fièvre"
        autre_sujet = "contact" if sujet == "puits" else "puits"
        alternative = "les contacts rapprochés" if sujet == "puits" else "le puits"
        accord = message_de(auditeur)[0] == sujet
        if rumeur and rumeur["valeur"] < 0.5:
            accord = not accord
            alternative = "le puits"
            autre_sujet = "puits"
        avant = getattr(auditeur, "croyance_" + sujet)
        preuves = []
        contributions = []
        actes = []
        precedents = self.echanges_recents.setdefault(auditeur.id, deque(maxlen=12))
        reprise = next((e for e in reversed(precedents) if e["tour"] < tour
                        and e["sujet"] == sujet), None) if not self.variante else None

        def dire(habitant, type_acte, texte, references=(), vise=None):
            destinataire = auteur if habitant is auditeur else auditeur
            actes.append(dict(id=len(actes) + 1, auteur=habitant.nom, type=type_acte,
                              destinataires=[destinataire.id], texte=texte,
                              preuves=list(references), vise=vise))

        def repondre(reserve, references=(), vise=None):
            if accord:
                texte = f"Je penche aussi dans ce sens. {reserve}"
                dire(auditeur, "accord", texte, references, vise)
            else:
                conviction_auditeur = getattr(auditeur, "croyance_" + autre_sujet)
                texte = (f"Je privilégie {alternative} pour le moment." if conviction_auditeur >= 0.5
                         else f"J’envisage plutôt une autre piste : {alternative}.")
                dire(auditeur, "objection", f"{texte} {reserve}", references, vise)

        if reprise:
            dire(auditeur, "rappel", f'Au tour {reprise["tour"]}, j’en ai parlé avec '
                 f'{reprise["interlocuteur"]}. {reprise["conclusion"]} Qu’avons-nous appris depuis ?')
        if rumeur:
            dire(auteur, "affirmation", f'J’ai entendu ceci : « {rumeur["texte"]} ».', [rumeur["id"]])
        else:
            dire(auteur, "affirmation", f"Je pense que {theme}.")
        dire(auditeur, "question", "Sur quoi te fondes-tu ?")
        question = actes[-1]
        objection = 0.0
        if rumeur:
            preuves.append(dict(rumeur, source=auteur.id))
            dire(auteur, "témoignage", f'Ce message remonte à {rumeur["origine"]}. Je ne l’ai pas vérifié.',
                 [rumeur["id"]])
            objection = 0.5
            repondre("Il nous faudrait une observation indépendante pour vérifier cette rumeur.",
                      [rumeur["id"]], vise=len(actes))
            contributions.append((rumeur["provenance"], (2 * rumeur["valeur"] - 1)
                                  * poids(rumeur, confiance, objection=objection)))
            self.rumeurs_connues.setdefault(auditeur.id, {})[rumeur["provenance"]] = dict(
                rumeur, tour_reception=tour)
        elif souvenir:
            reference = f'observation:{auteur.id}:{souvenir["tour"]}:{souvenir["detail"]}'
            observation = souvenir.get("observation")
            provenance = observation["provenance"] if observation else f'episode:{souvenir["tour"]}:{souvenir["detail"]}'
            preuve = dict(id=reference, type="observation_directe", provenance=provenance,
                          tour=souvenir["tour"], origine=auteur.id, source=auteur.id,
                          texte=souvenir["detail"], fiabilite=0.9,
                          pertinence=0.3 if sujet == "contact" else 0.0, incertitude=0.5)
            if observation:
                preuve["observation"] = observation
            preuves.append(preuve)
            dire(auteur, "preuve", f'Voici ce que j’ai constaté : {souvenir["detail"]}.', [reference])
            objection = 1.0 if sujet == "puits" else 0.5
            if souvenir_auditeur and (souvenir_auditeur["tour"], souvenir_auditeur["detail"]) == (souvenir["tour"], souvenir["detail"]):
                objection = 1.0
                texte = "J’ai vu la même chose. Ce récit ne constitue pas une nouvelle observation."
            else:
                texte = "Les symptômes seuls ne permettent pas de départager le puits et les contacts."
            repondre(texte, [reference], vise=len(actes))
            contributions.append((provenance, poids(preuve, confiance, objection=objection) * conviction))
        else:
            dire(auteur, "doute", "C’est mon hypothèse. Je n’ai pas d’observation à l’appui.")
            repondre("Il nous manque un élément pour choisir entre les deux explications.",
                      vise=2 if reprise else 1)
        cle = (auditeur.id, sujet)
        apres, retenues, resistance = reviser(
            avant, contributions, self.provenances_par_croyance.setdefault(cle, set()))
        if apres > avant:
            conclusion = "Cette piste me paraît un peu plus plausible."
        elif apres < avant:
            conclusion = "Cette piste me paraît un peu moins plausible."
        else:
            conclusion = "Je garde mon avis en attendant un nouvel élément."
        dire(auditeur, "conclusion", conclusion)
        discussion_id = f"echange:{tour}:{auditeur.id}:{auteur.id}"
        if apres != avant:
            self.traces[auditeur.id] = dict(discussion_id=discussion_id, tour=tour,
                                           sujet=sujet, avant=avant, apres=apres)
        monde._changer(evts, tour, auditeur, sujet, apres)
        participants = [
            dict(id=h.id, nom=h.nom, puits=avant if h is auditeur and sujet == "puits" else h.croyance_puits,
                 contact=avant if h is auditeur and sujet == "contact" else h.croyance_contact,
                 informations=[p["id"] for p in preuves] if h is auteur else [])
            for h in (auteur, auditeur)
        ]
        evt = dict(type="discussion_sociale", tour=tour, habitant=auditeur.nom,
                         discussion_id=discussion_id, version_sociale=1, lieu=auditeur.lieu,
                         sujet=sujet, participants=participants, actes=actes, preuves=preuves,
                         position_initiale="accord" if accord else "désaccord",
                         avant=avant, apres=apres, incertitude="La cause de la maladie reste ouverte.",
                         facteurs=dict(contributions=retenues, confiance=confiance, objection=objection,
                                       resistance=resistance, gain=GAIN_MAX))
        if reprise:
            evt["reprise"] = reprise.copy()
        if rumeur and (formulation := self.formuler_question(question, rumeur, reprise)):
            evt["formulation"] = formulation
        evts.append(evt)
        if not self.variante:
            precedents.append(dict(discussion_id=discussion_id, tour=tour, sujet=sujet,
                                   interlocuteur=auteur.nom, conclusion=conclusion))
        auditeur.se_souvenir(tour, "discussion_sociale", f"{discussion_id} : {conclusion}", 1)
        return apres != avant

    def recevoir(self, injection, tour, tomas):
        rumeur = dict(id="rumeur:" + injection["id"], type="rumeur",
                           provenance=injection["id"], tour=tour,
                           origine=injection["source"], source=tomas.id,
                           texte=injection["contenu"], valeur=injection["valeur"],
                           fiabilite=0.35, pertinence=1.0, incertitude=0.5,
                           tour_reception=tour)
        if self.variante:
            self.rumeurs.append(rumeur)
        else:
            self.rumeurs_connues.setdefault(tomas.id, {})[rumeur["provenance"]] = rumeur
        tomas.se_souvenir(tour, "intervention", injection["contenu"], 3)

    def discuter(self, monde, tour, evts):
        if not self.rumeurs:
            return ()
        trio = {h.nom: h for h in monde.habitants if h.nom in PARTICIPANTS}
        if len(trio) != len(PARTICIPANTS) or any(h.lieu != "Marché" for h in trio.values()):
            return ()
        tomas, mara, ilse = (trio[nom] for nom in PARTICIPANTS)
        souvenir = observation_anterieure(mara, tour)
        if souvenir is None:
            return ()
        rumeur = self.rumeurs.popleft()
        numero = next(i for i, archive in enumerate(mara.archives) if archive == souvenir)
        reference = f"observation:{mara.id}:{numero}"
        observation = dict(id=reference, provenance=reference, type="observation_directe",
                           origine=mara.id, source=mara.id, tour=souvenir["tour"],
                           texte=souvenir["detail"], fiabilite=0.9, pertinence=0.5,
                           incertitude=0.5)
        savoirs = [
            dict(id=h.id, nom=h.nom, puits=h.croyance_puits, contact=h.croyance_contact,
                 informations=[rumeur["id"]] if h is tomas else
                 [reference] if h is mara else [])
            for h in (tomas, mara, ilse)
        ]
        actes = []

        def dire(auteur, type_acte, texte, preuves=(), vise=None):
            actes.append(dict(id=len(actes) + 1, auteur=auteur.nom, type=type_acte,
                              destinataires=[h.id for h in trio.values() if h is not auteur],
                              texte=texte, preuves=list(preuves), vise=vise))

        dire(tomas, "affirmation", f'On m’a transmis ceci : « {rumeur["texte"]} ».',
             [rumeur["id"]])
        dire(ilse, "question", "Est-ce un témoignage direct ?")
        dire(mara, "preuve", f'Voilà ce que j’ai observé : {souvenir["detail"]}.',
             [reference])
        objection = 0.0
        if self.variante == "objection":
            objection = 1.0
            dire(ilse, "objection", "Voir quelqu’un de malade ne permet pas d’identifier le puits comme cause.",
                 [reference], vise=3)
        confiance = monde.confiance_interpersonnelle.get(
            (tomas.id, mara.id), monde.p["confiance_autre_quartier"])
        avant = tomas.croyance_puits
        # Le récit des symptômes apporte au mieux un faible indice en faveur
        # des contacts. Une objection peut écarter entièrement cette inférence.
        contributions = [(rumeur["provenance"], (2 * rumeur["valeur"] - 1)
                          * poids(rumeur, 0.35)),
                         (reference, -poids(observation, confiance, objection=objection))]
        apres, retenues, resistance = reviser(avant, contributions, self.evaluees)
        direction = "plus plausible" if apres > avant else "moins plausible" if apres < avant else "aussi plausible"
        dire(tomas, "conclusion", f"Le puits me paraît {direction}. Je garde un doute sur la cause.")
        discussion_id = f"puits:{tour}:{tomas.id}"
        self.traces[tomas.id] = dict(discussion_id=discussion_id, tour=tour, sujet="puits",
                                     avant=avant, apres=apres)
        monde._changer(evts, tour, tomas, "puits", apres)
        evts.append(dict(type="discussion_sociale", tour=tour, habitant=tomas.nom,
                         discussion_id=discussion_id, version_sociale=1, lieu="Marché",
                         sujet="puits", participants=savoirs, actes=actes,
                         preuves=[rumeur, observation], avant=avant, apres=apres,
                         facteurs=dict(contributions=retenues, confiance=confiance,
                                       objection=objection, resistance=resistance, gain=GAIN_MAX),
                         incertitude="La cause de la maladie reste ouverte."))
        for h in trio.values():
            h.se_souvenir(tour, "discussion_sociale", f"{discussion_id} : débat sur le puits", 2)
        return tuple(h.id for h in trio.values())
