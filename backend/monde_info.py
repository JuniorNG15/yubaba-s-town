import math

from monde import MAISON, MondeAgents

# Paramètres du modèle d'information : tous sont des hypothèses de modélisation, à discuter et à justifier.
PARAMS_INFO = {
    "gain": 0.30,                      # force avec laquelle un message accepté déplace une croyance
    "opposition": 0.5,                 # un message sur une explication affaiblit l'explication concurrente
    "oubli": 0.03,                     # retour vers la croyance de départ à chaque tour
    "confiance_meme_quartier": 0.70,   # confiance envers un habitant du même quartier
    "confiance_autre_quartier": 0.35,  # confiance envers un habitant de l'autre quartier
    "pas_confiance_individuelle": 0.05, # variation par accord ou désaccord
    "baisse_confiance": 0.03,          # le dispensaire annonce moins de cas que ceux que l'habitant a vus
    "hausse_confiance": 0.01,          # les bulletins concordent avec ce que l'habitant a vu
}


def message_de(h):
    """Explication que l'habitant défend quand il parle, et la force de sa conviction."""
    if h.croyance_puits > h.croyance_contact:
        return "puits", h.croyance_puits
    return "contact", h.croyance_contact


def observation_anterieure(h, tour):
    return max((m for m in h.memoire if m["genre"] == "vu_malade" and m["tour"] < tour),
               key=lambda m: m["tour"], default=None)


def repliques(message, accepte, observation_parleur, observation_auditeur):
    sujet = "l’eau du puits" if message == "puits" else "les contacts rapprochés"
    texte = f"Je pense que la fièvre pourrait s’expliquer par {sujet}."
    if message == "contact" and observation_parleur:
        texte += f" Je me souviens de ceci : {observation_parleur['detail']}."
    if accepte:
        reponse = f"Si je te comprends bien, la fièvre pourrait s’expliquer par {sujet}. C’est plausible."
    elif message == "puits" and observation_auditeur:
        reponse = (f"Je doute que le puits suffise à l’expliquer. "
                   f"Je me souviens de ceci : {observation_auditeur['detail']}. "
                   "Les contacts restent une autre piste.")
    else:
        reponse = f"Je garde mes doutes sur cette explication par {sujet}."
    return texte, reponse


class MondeInfo(MondeAgents):
    """Même moteur sanitaire et mêmes règles de décision que MondeAgents, mais la propagation de l'information
    est un processus à part : transmission avec probabilité (confiance x conviction), possibilité de convaincre
    ou de démentir, oubli, et confiance envers le dispensaire qui évolue."""

    def __init__(self, params=None, relations_individuelles=False, **kw):
        if type(relations_individuelles) is not bool:
            raise ValueError("relations_individuelles doit être un booléen")
        super().__init__(**kw)
        self.p = dict(PARAMS_INFO, **(params or {}))
        for nom, valeur in self.p.items():
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)) or not math.isfinite(valeur) or not 0 <= valeur <= 1:
                raise ValueError(f"{nom} doit etre une probabilite finie entre 0 et 1")
        self.prior = {h.nom: (h.croyance_puits, h.croyance_contact) for h in self.habitants}
        self.relations_individuelles = relations_individuelles
        self.confiance_interpersonnelle = {}

    # --- propagation de l'information -------------------------------------------------------------------
    def _assimiler_information(self, T, evts, h, cible, valeur, poids):
        avant = getattr(h, "croyance_" + cible)
        self._changer(evts, T, h, cible, avant + poids * (valeur - avant))

    def _information_officielle(self, T, evts, bulletin, nouveau):
        if bulletin > 0:
            for h in self.habitants:
                self._assimiler_information(T, evts, h, "contact", 1, 0.1 * h.confiance)
                if nouveau:
                    h.se_souvenir(T, "bulletin", f"le dispensaire déclare {bulletin} cas", 2)

    def _observer_malade(self, T, h, malade, lieu):
        h.se_souvenir(T, "vu_malade", f"{malade.nom} semble malade ({lieu})", 2)

    def _conversations(self, T, evts, auditeurs_exclus=(), argumenter=None, echanges_supplementaires=False):
        presents = {}
        for h in self.habitants:
            if h.lieu != MAISON:
                presents.setdefault(h.lieu, []).append(h)
        messages = {h.id: message_de(h) for h in self.habitants}
        observations = {h.id: observation_anterieure(h, T) for h in self.habitants}
        for lieu, groupe in presents.items():
            for h in groupe:
                autres = [x for x in groupe if x is not h]
                if not autres:
                    continue
                malade = next((x for x in autres if x.etat == "I"), None)
                if malade:
                    self._observer_malade(T, h, malade, lieu)
                if h.id in auditeurs_exclus:
                    continue
                parleur = self.rng.choice(autres)
                if argumenter is not None:
                    interlocuteurs = [parleur]
                    if echanges_supplementaires and len(autres) > 1:
                        candidats = [x for x in autres if x is not parleur]
                        interlocuteurs.append(self.rng.choice(candidats))
                    for auteur in interlocuteurs:
                        sujet, conviction = messages[auteur.id]
                        quartier = ("confiance_meme_quartier" if auteur.quartier == h.quartier
                                    else "confiance_autre_quartier")
                        poids = self.confiance_interpersonnelle.get((h.id, auteur.id), self.p[quartier])
                        if argumenter(self, T, evts, h, auteur, sujet, conviction, poids,
                                      observations[auteur.id], observations[h.id]):
                            break
                    continue
                message, force = messages[parleur.id]
                cle_quartier = ("confiance_meme_quartier" if parleur.quartier == h.quartier
                                else "confiance_autre_quartier")
                confiance = self.p[cle_quartier]
                relation = {}
                if self.relations_individuelles:
                    paire = (h.id, parleur.id)
                    confiance = self.confiance_interpersonnelle.get(paire, confiance)
                    accord = message == messages[h.id][0]
                    pas = self.p["pas_confiance_individuelle"]
                    confiance_apres = min(1.0, max(0.0, confiance + (pas if accord else -pas)))
                    self.confiance_interpersonnelle[paire] = confiance_apres
                    relation = dict(interlocuteur_id=parleur.id, accord_initial=accord,
                                    confiance_avant=confiance, confiance_apres=confiance_apres)
                accepte = self.rng.random() < confiance * force
                avant = h.croyance_puits
                if accepte:
                    g, o = self.p["gain"], self.p["opposition"]
                    if message == "puits":
                        self._changer(evts, T, h, "puits", h.croyance_puits + g * (1 - h.croyance_puits))
                        self._changer(evts, T, h, "contact", h.croyance_contact - g * o * h.croyance_contact)
                    else:
                        self._changer(evts, T, h, "contact", h.croyance_contact + g * (1 - h.croyance_contact))
                        self._changer(evts, T, h, "puits", h.croyance_puits - g * o * h.croyance_puits)
                texte, reponse = repliques(message, accepte, observations[parleur.id],
                                          observations[h.id])
                h.se_souvenir(T, "conversation",
                              f"{parleur.nom} dit : {message} ({lieu}). {texte} Réponse : {reponse}", 1)
                evts.append({"tour": T, "habitant": h.nom, "type": "conversation", "avec": parleur.nom,
                             "lieu": lieu, "message": message, "accepte": accepte,
                             "texte": texte, "reponse": reponse,
                             "avant": round(avant, 2), "apres": round(h.croyance_puits, 2),
                             **relation})

    def _oubli_et_confiance(self, T, evts, bulletin):
        for h in self.habitants:
            p0, c0 = self.prior[h.nom]
            self._changer(evts, T, h, "puits", h.croyance_puits + self.p["oubli"] * (p0 - h.croyance_puits))
            self._changer(evts, T, h, "contact", h.croyance_contact + self.p["oubli"] * (c0 - h.croyance_contact))
            vus = {m["detail"].split(" semble")[0] for m in h.memoire
                   if m["genre"] == "vu_malade" and m["tour"] >= T - 3}
            ancienne = h.confiance
            if len(vus) > bulletin:
                h.confiance = max(0.05, h.confiance - self.p["baisse_confiance"])
            elif bulletin > 0:
                h.confiance = min(0.95, h.confiance + self.p["hausse_confiance"])
            if h.confiance != ancienne:
                evts.append({"tour": T, "habitant": h.nom, "type": "confiance", "valeur": h.confiance})

    # --- décisions individuelles (mêmes règles que MondeAgents) -----------------------------------------
    def _decisions(self, T, evts, risque):
        for h in self.habitants:
            a_vu = any(m["genre"] == "vu_malade" and m["tour"] >= self.tour - 1 for m in h.memoire)
            h.risque_percu = min(1.0, h.confiance * h.croyance_contact * risque + (0.4 if a_vu else 0.0))
            choix, regle, detail = self._decider(h, risque, a_vu)
            h.decision = {"tour": T, "choix": choix, "regle": regle, "detail": detail,
                          "risque_percu": h.risque_percu}
            h.historique_decisions.append(dict(h.decision))
            evts.append({"tour": T, "habitant": h.nom, "type": "decision",
                         "choix": choix, "regle": regle, "detail": detail})
            if choix != h.lieu:
                evts.append({"tour": T, "habitant": h.nom, "type": "deplacement", "de": h.lieu, "vers": choix})
                h.lieu = choix

    def avancer(self):
        T = self.tour + 1
        evts = []
        bulletin = self.bulletin()
        risque = min(1.0, 2.0 * bulletin / len(self.habitants))
        nouveau = bulletin != self.dernier_bulletin
        self.dernier_bulletin = bulletin
        self._information_officielle(T, evts, bulletin, nouveau)
        self._decisions(T, evts, risque)
        self._conversations(T, evts)
        self._oubli_et_confiance(T, evts, bulletin)
        self._sante(T, evts)
        for h in self.habitants:
            for m in h.nouveaux:
                evt = {"tour": T, "habitant": h.nom, "type": "souvenir", "genre": m["genre"], "detail": m["detail"]}
                if "observation" in m:
                    evt["observation"] = m["observation"]
                evts.append(evt)
            h.nouveaux.clear()
        self.tour = T
        self.historique_infectes.append(self.compter()["I"])
        return evts
