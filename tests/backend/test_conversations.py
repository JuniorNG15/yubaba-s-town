"""Tests d'intégration — conversations libres (A5)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.contrat import envelopper
from backend.monde import Monde, creer_habitant
from platform.kafka.publication import PublicationKafka
from simulation.agents.conversation import construire_question, generer_echange


class FauxClientConversation:
    def __init__(self, ok=True):
        self.ok = ok
        self.appels = []

    def generer(self, systeme, question, modele=None, temperature=0.7):
        self.appels.append({"systeme": systeme, "question": question,
                            "modele": modele, "temperature": temperature})
        if not self.ok:
            return {"ok": False, "categorie": "modele_indisponible"}
        return {
            "ok": True,
            "texte": "Le puits me semble suspect depuis hier.",
            "reponse": "Moi je crois plutôt que c'est le marché.",
            "_metriques": {"tokens_entree": 12, "tokens_sortie": 7},
        }


class _FauxProducteur:
    def __init__(self):
        self.messages = []

    def produce(self, topic, key=None, value=None):
        self.messages.append({"topic": topic, "key": key, "value": value})

    def flush(self, timeout=None):
        return 0


def _deux_agents(lieu="Marché"):
    return [
        creer_habitant("c-001", "Mara", "soignante", "haut", 0.9, 0.2, 0.8, 0.0, 1.0, [lieu]),
        creer_habitant("c-002", "Tomas", "commerçant", "bas", 0.5, 0.5, 0.3, 0.2, 0.8, [lieu]),
    ]


def _monde_avec(fake, actif=True):
    return Monde(
        habitants=_deux_agents(),
        graine=1,
        infectes_initiaux=[],
        llm_client=fake,
        conversation_active=actif,
        modele_conversation="qwen2.5:1.5b-instruct",
        temperature_conversation=0.7,
    )


def test_conversation_un_evenement_par_paire():
    fake = FauxClientConversation()
    monde = _monde_avec(fake)
    evts = monde.avancer()
    conversations = [e for e in evts if e.get("type") == "agent.conversation"]
    assert len(conversations) == 1, conversations
    e = conversations[0]
    assert {e["agent_id"], e["avec_id"]} == {"c-001", "c-002"}
    assert e["lieu"] == "Marché"
    assert e["texte"] and e["reponse"]
    assert e["modele"] == "qwen2.5:1.5b-instruct"
    assert e["sim_time"] == monde.sim_time_str
    assert len(fake.appels) == 1
    assert fake.appels[0]["modele"] == "qwen2.5:1.5b-instruct"
    assert monde.stats["appels_conversation"] == 1
    assert monde.stats["tokens_conversation_entree"] == 12
    assert monde.stats["tokens_conversation_sortie"] == 7
    souvenirs = [e for e in evts if e.get("type") == "souvenir"]
    assert {s["habitant"] for s in souvenirs} == {"Mara", "Tomas"}
    assert all(e["genre"] == "conversation" and e["detail"] for e in souvenirs)


def test_conversation_desactivee_aucun_appel():
    fake = FauxClientConversation()
    monde = _monde_avec(fake, actif=False)
    evts = monde.avancer()
    assert not [e for e in evts if e.get("type") == "agent.conversation"]
    assert fake.appels == []


def test_conversation_repli_si_llm_echoue():
    fake = FauxClientConversation(ok=False)
    monde = _monde_avec(fake)
    evts = monde.avancer()
    # Repli local : l'échange reste affiché même si le LLM échoue.
    conversations = [e for e in evts if e.get("type") == "agent.conversation"]
    assert len(conversations) == 1
    assert conversations[0]["texte"] and conversations[0]["reponse"]
    assert len(fake.appels) == 1
    assert monde.stats["appels_conversation"] == 1
    assert monde.stats["replis_conversation"] == 1


def test_conversation_alimente_la_memoire_des_deux_agents():
    """Chaque participant garde un souvenir propre de l'échange (A1)."""
    fake = FauxClientConversation()
    monde = _monde_avec(fake)
    monde.avancer()
    mara = monde.habitants["c-001"]
    tomas = monde.habitants["c-002"]
    assert mara.memoire and tomas.memoire
    assert mara.memoire[-1]["genre"] == "conversation"
    assert mara.memoire[-1]["avec"] == "Tomas"
    assert tomas.memoire[-1]["avec"] == "Mara"
    souvenir = tomas.rappeler(monde.tour)
    assert souvenir is not None
    assert souvenir["age_tours"] == 0
    assert "puits" in souvenir["detail"]


def test_conversation_modifie_la_croyance_du_destinataire():
    """A2 : l'échange déplace la croyance du destinataire et émet un événement."""
    fake = FauxClientConversation()
    monde = _monde_avec(fake)
    mara = monde.habitants["c-001"]
    tomas = monde.habitants["c-002"]
    avant = tomas.croyances()[mara.croyance_dominante()]
    evts = monde.avancer()
    cible = mara.croyance_dominante()
    apres = tomas.croyances()[cible]
    assert apres > avant
    changements = [e for e in evts
                   if e.get("type") == "agent.belief.changed"
                   and e.get("agent_id") == tomas.id]
    assert len(changements) == 1
    assert changements[0]["cible"] == cible
    assert changements[0]["source"] == "conversation"


def test_generer_echange_sans_client_retourne_none():
    assert generer_echange(None, locuteur={"nom": "A", "role": "x",
                                          "croyances": {"contacts": 1.0}},
                          auditeur={"nom": "B", "role": "y",
                                    "croyances": {"puits": 1.0}},
                          lieu="Marché", modele="m") is None


def test_question_contient_les_deux_croyances():
    question = construire_question(
        {"nom": "Mara", "role": "soignante", "croyances": {"contacts": 0.8, "puits": 0.2, "inventé": 0.0}},
        {"nom": "Tomas", "role": "commerçant", "croyances": {"contacts": 0.3, "puits": 0.5, "inventé": 0.2}},
        "Marché",
    )
    assert "Mara" in question and "Tomas" in question
    assert "contacts" in question and "puits" in question


def test_evenement_conversation_publie_et_archive():
    fake = FauxClientConversation()
    monde = _monde_avec(fake)
    e = [x for x in monde.avancer() if x.get("type") == "agent.conversation"][0]
    env = envelopper(e, "run-conv", 0)
    assert env["event_type"] == "agent.conversation"
    assert env["payload"]["texte"] == e["texte"]
    faux = _FauxProducteur()
    PublicationKafka(bootstrap="inutile", producer=faux).publier(env)
    assert len(faux.messages) == 1
    assert faux.messages[0]["key"] == b"run-conv"


if __name__ == "__main__":
    fonctions = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fonction in fonctions:
        fonction()
        print(f"OK {fonction.__name__}")
    print(f"\n{len(fonctions)} tests conversations réussis")


def test_conversation_locale_sans_client_llm():
    monde = Monde(
        habitants=_deux_agents(),
        graine=1,
        infectes_initiaux=[],
        llm_client=None,
        conversation_active=True,
        mode_conversation="local",
    )
    evts = monde.avancer()
    conversations = [e for e in evts if e.get("type") == "agent.conversation"]
    assert len(conversations) == 1, conversations
    assert conversations[0]["texte"]
    assert conversations[0]["reponse"]
    assert monde.stats["appels_conversation"] == 1
