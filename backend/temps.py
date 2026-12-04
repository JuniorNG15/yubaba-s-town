"""Phase 10 : ordonnanceur local, sans transport Kafka.

Integration : instancier MondeTemporel puis appeler avancer() et close() en finally.
En async avancer() cadence les DEBUTS des ticks (pas de rattrapage en rafale).
Tous les agents sont eligibles au premier tick, puis tous les N tours. Une
decision en attente conserve le lieu courant. Les reponses disponibles au debut
d'un tick sont appliquees meme hors rythme ; aucune application au tick de depart.
information_cutoff est le temps simule de la phase information du tick de depart.
Le snapshot contient les donnees profondes de MondeUnifie, jamais l'ordonnanceur.
Les documents dates apres ce tick sont retires avant l'appel.
Le hasard de secours du clone reste local ; on ne rembobine jamais le generateur
du monde lors d'une fusion. Les compteurs LLM excluent les resultats abandonnes ;
stats_temps compte aussi soumissions, saturation et depassements de deadline.

close attend au plus son delai ; Python ne peut tuer un thread actif. Le timeout
HTTP est un timeout socket, pas une garantie de duree totale ni de fin du processus
(ThreadPoolExecutor attend ses threads a la sortie de Python). Appels avancer et
close reserves au thread de simulation. La copie et le moteur restent synchrones :
la cadence est un objectif, pas une garantie temps reel dur.
"""
import copy
import math
import time
from concurrent.futures import ThreadPoolExecutor, wait

from monde import MAISON
from monde_conseil import MondeConseil
from monde_unifie import MondeUnifie


def _positif(nom, valeur):
    if (isinstance(valeur, bool) or not isinstance(valeur, (int, float))
            or not math.isfinite(valeur) or valeur <= 0):
        raise ValueError(f"{nom} doit etre un nombre fini positif")


def _travail(clone, nom, risque, vu):
    debut = time.monotonic()
    try:
        h = next(h for h in clone.habitants if h.nom == nom)
        resultat = clone._decider(h, risque, vu)
        erreur = None
    except Exception as exc:
        resultat, erreur = None, f"{type(exc).__name__}: {exc}"
    return resultat, clone, erreur, time.monotonic(), time.monotonic() - debut


class MondeTemporel(MondeUnifie):
    def __init__(self, mode="synchrone", secondes_par_tour=.05, rythmes=None,
                 delai_decision=.2, workers=2, **kw):
        if mode not in ("synchrone", "asynchrone"):
            raise ValueError("mode invalide")
        if mode != "synchrone" and kw.get("mode_social") == "social_v2":
            raise ValueError("Social V2 L01 requiert le mode synchrone")
        for nom, valeur in (("secondes_par_tour", secondes_par_tour),
                            ("delai_decision", delai_decision)):
            _positif(nom, valeur)
        if type(workers) is not int or not 1 <= workers <= 2:
            raise ValueError("workers doit etre 1 ou 2")
        if rythmes is not None and not isinstance(rythmes, dict):
            raise ValueError("rythmes doit etre un dictionnaire")
        super().__init__(**kw)
        _positif("llm_timeout", self.llm_timeout)
        self._cles_monde = tuple(self.__dict__)
        noms = {h.nom for h in self.habitants}
        if any(n not in noms or type(r) is not int or r < 1
               for n, r in (rythmes or {}).items()):
            raise ValueError("rythmes : noms connus et entiers positifs requis")
        self.mode = mode
        self.secondes_par_tour = secondes_par_tour
        self.delai_decision = delai_decision
        self.workers = workers
        self.rythmes = {h.nom: (rythmes or {}).get(h.nom, 1 + i % 3)
                       for i, h in enumerate(self.habitants)}
        self._executor = None
        self._taches = {}
        self._pretes = set()
        self._dernier_tick = None
        self._ferme = False
        self.stats_temps = dict(soumis=0, appliques=0, violations=0, delais_depasses=0,
                                ignores=0, satures=0, abandonnees=0,
                                arret_annulees=0, arret_en_cours=0, arret_terminees=0,
                                reponses_tardives=0, tardives_ms=0,
                                tardives_tokens_entree=0, tardives_tokens_sortie=0)

    def _snapshot(self, T):
        clone = object.__new__(MondeUnifie)
        clone.__dict__.update(copy.deepcopy({k: self.__dict__[k]
                                             for k in self._cles_monde}))
        clone.evenements_decision = []
        clone.stats = dict(appels=0, ok=0, replis=0, tokens_entree=0,
                           tokens_sortie=0, invalides=0, hors_role_heuristique=0, ms=[])
        for nom, docs in clone.documents_decision.items():
            clone.documents_decision[nom] = [r for r in docs if r['doc']['jour'] <= T]
        if clone.base is not None:
            clone.base.docs = [d for d in clone.base.docs if d['jour'] <= T]
        return clone

    def avancer(self):
        if self._ferme:
            raise RuntimeError("monde ferme")
        if self.mode == "synchrone":
            return super().avancer()
        maintenant = time.monotonic()
        if self._dernier_tick is not None:
            time.sleep(max(0, self.secondes_par_tour - (maintenant - self._dernier_tick)))
        self._dernier_tick = time.monotonic()
        self._pretes = {n for n, t in self._taches.items() if t['future'].done()}
        return super().avancer()

    def _appliquer(self, h, T, evts, resultat, meta=None):
        choix, regle, detail = resultat
        if choix in self.lieux_fermes:
            choix, regle, detail = MAISON, "R4_ferme", "lieu ferme depuis la decision"
        metadonnees = dict(self.metadonnees_decision(h), **(meta or {}))
        h.decision = dict(tour=T, choix=choix, regle=regle, detail=detail,
                          risque_percu=h.risque_percu, **metadonnees)
        h.historique_decisions.append(dict(h.decision))
        evts.append(dict(h.decision, habitant=h.nom, type="decision"))
        if choix != h.lieu:
            evts.append(dict(tour=T, habitant=h.nom, type="deplacement", de=h.lieu, vers=choix))
            h.lieu = choix

    def _secours(self, h, risque, vu):
        rng = self.rng
        self.rng = self.rng_decision
        try:
            return MondeConseil._decider(self, h, risque, vu)
        finally:
            self.rng = rng

    def _decisions(self, T, evts, risque):
        if self.mode == "synchrone":
            return super()._decisions(T, evts, risque)
        for h in self.habitants:
            vu = any(m['genre'] == 'vu_malade' and m['tour'] >= self.tour - 1
                     for m in h.memoire)
            h.risque_percu = min(1., h.confiance * h.croyance_contact * risque + (.4 if vu else 0))
            t = self._taches.get(h.nom)
            if t:
                fini = h.nom in self._pretes
                reponse = t['future'].result() if fini else None
                fin = reponse[3] if fini else time.monotonic()
                if not t['expire'] and fin - t['debut'] > self.delai_decision:
                    t['expire'] = True
                    self.stats_temps['delais_depasses'] += 1
                    self.stats_temps['abandonnees'] += 1
                    self.stats['replis'] += 1
                    meta = dict(t['meta'], processing_seconds=fin-t['debut'], violation=False, deadline_depassee=True)
                    evts.append(dict(meta, tour=T, habitant=h.nom, type='erreur_technique',
                                     composant='llm', categorie='delai_depasse',
                                     detail='deadline reelle depassee', secours='regles'))
                    choix, regle, detail = self._secours(h, risque, vu)
                    self._appliquer(h, T, evts, (choix, 'REPLI_' + regle, detail), meta)
                if fini:
                    del self._taches[h.nom]
                    if t['expire']:
                        self.stats_temps['ignores'] += 1
                        self._compter_reponse_tardive(reponse)
                    else:
                        resultat, clone, erreur, _, duree = reponse
                        meta = dict(t['meta'], processing_seconds=duree,
                                    latency_seconds=fin-t['debut'], violation=False)
                        if erreur:
                            self.stats['replis'] += 1
                            evts.append(dict(meta, tour=T, habitant=h.nom,
                                             type='erreur_technique', composant='llm',
                                             categorie='exception', detail=erreur, secours='regles'))
                            c, r, d = self._secours(h, risque, vu)
                            resultat = c, 'REPLI_' + r, d
                        else:
                            for k, v in clone.stats.items():
                                if k == 'ms':
                                    self.stats[k].extend(v)
                                else:
                                    self.stats[k] += v
                            for e in clone.evenements_decision:
                                evts.append(dict(e, tour=T, **meta))
                            self.forces_maison += clone.forces_maison - t['forces_maison']
                            modele = meta['modele_prevu']
                            if any(e['type'] == 'erreur_technique'
                                   for e in clone.evenements_decision):
                                circuit = clone.circuits_llm[modele]
                                if circuit[0] >= self.circuits_llm.get(modele, (0, ''))[0]:
                                    self.circuits_llm[modele] = circuit
                        self.stats_temps['appliques'] += 1
                        self._appliquer(h, T, evts, resultat, meta)
                continue
            motifs = self.motifs_en_attente.get(h.id)
            if not motifs and (T - 1) % self.rythmes[h.nom]:
                continue
            modele = self.affectations[h.id]
            if modele == 'regles' or (self.decisions_sur_evenement and not motifs):
                self._appliquer(h, T, evts, MondeConseil._decider(self, h, risque, vu))
                continue
            if motifs:
                prochain_essai, _ = self.circuits_llm.get(modele, (0, ''))
                if T < prochain_essai or all(lieu in self.lieux_fermes for lieu in h.habituels):
                    self._appliquer(h, T, evts, self._decider(h, risque, vu))
                    continue
            if len(self._taches) >= self.workers:
                self.stats_temps['satures'] += 1
                self._appliquer(h, T, evts, self._secours(h, risque, vu),
                               {'motif_secours': 'ordonnanceur_sature'})
                continue
            clone = self._snapshot(T)
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=self.workers,
                                                    thread_name_prefix='decision')
            debut = time.monotonic()
            meta = dict(decision_started_sim_time=T,
                        information_cutoff=T,
                        information_cutoff_tour=T,
                        **clone.metadonnees_decision(h))
            if motifs:
                meta['motifs_llm'] = sorted(motifs)
            future = self._executor.submit(_travail, clone, h.nom, risque, vu)
            if motifs:
                del self.motifs_en_attente[h.id]
            self._taches[h.nom] = dict(future=future, debut=debut, meta=meta,
                                       expire=False, forces_maison=clone.forces_maison)
            self.stats_temps['soumis'] += 1
            evts.append(dict(meta, tour=T, habitant=h.nom, type='decision_started'))

    def _compter_reponse_tardive(self, reponse):
        clone = reponse[1]
        for evenement in clone.evenements_decision:
            if evenement["type"] != "appel_llm":
                continue
            resultat = evenement["resultat"]
            if resultat.get("reponse_recue", resultat["ok"]):
                self.stats_temps["reponses_tardives"] += 1
                self.stats_temps["tardives_ms"] += resultat["ms"]
                self.stats_temps["tardives_tokens_entree"] += resultat.get("tokens_entree", 0)
                self.stats_temps["tardives_tokens_sortie"] += resultat.get("tokens_sortie", 0)

    def close(self, timeout=.05):
        """Idempotent ; attend au plus timeout secondes, ignore toute reponse restante."""
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not math.isfinite(timeout) or timeout < 0:
            raise ValueError('timeout doit etre fini et positif ou nul')
        self._ferme = True
        if self._executor is not None:
            futures = {t['future']: t for t in self._taches.values()}
            annulees = {f for f in futures if f.cancel()}
            terminees, en_cours = wait(futures.keys() - annulees, timeout=timeout)
            self.stats_temps["arret_annulees"] += len(annulees)
            self.stats_temps["arret_en_cours"] += len(en_cours)
            self.stats_temps["arret_terminees"] += len(terminees)
            for f, tache in futures.items():
                if not tache["expire"]:
                    self.stats_temps["abandonnees"] += 1
                if f in terminees:
                    reponse = f.result()
                    if reponse[3] - tache["debut"] > self.delai_decision:
                        self.stats_temps["ignores"] += 1
                        self._compter_reponse_tardive(reponse)
            self._taches.clear()
            self._executor.shutdown(wait=False, cancel_futures=True)
            self._executor = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
