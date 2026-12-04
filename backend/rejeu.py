"""Vérification et republication du journal, sans moteur de simulation ni LLM."""
import argparse
from contextlib import closing
import json
import sqlite3
import sys
from pathlib import Path

if __package__:
    from .contrat import valider
else:
    from contrat import valider

TRANSITIONS_SANITAIRES = {
    "S": {"E"}, "E": {"Ia", "Is"}, "Ia": {"R"}, "Is": {"D", "R"}, "D": {"R"}, "R": set(),
}


def projeter_etat(etat):
    return etat if etat in ("S", "R") else "I"


def verifier(events, run_id):
    if not events:
        raise ValueError('Run absent ou vide')
    agents, ids, courbe = {}, set(), []
    sante = {}
    observations = {}
    discussions = {}
    pertes = {}
    temps = -1
    for sequence, e in enumerate(events):
        valider(e)
        if e['run_id'] != run_id or e['sequence'] != sequence or e['event_id'] in ids:
            raise ValueError('Run, identifiant ou séquence invalide')
        if e['sim_time'] < temps:
            raise ValueError('Tours décroissants')
        temps = e['sim_time']
        ids.add(e['event_id'])
        typ, aid, p = e['event_type'], e['agent_id'], e['payload']
        if typ == 'init':
            if aid in agents or p.get('etat') not in ('S', 'I', 'R'):
                raise ValueError('Initialisation SIR invalide')
            agents[aid] = p['etat']
            if "etat_sanitaire" in p:
                etat = p["etat_sanitaire"]
                if etat not in TRANSITIONS_SANITAIRES or projeter_etat(etat) != agents[aid]:
                    raise ValueError("Initialisation sanitaire détaillée invalide")
                sante[aid] = etat
        elif typ in ('contamination', 'guerison'):
            avant, apres = ('S', 'I') if typ == 'contamination' else ('I', 'R')
            if agents.get(aid) != avant:
                raise ValueError('Transition SIR invalide')
            agents[aid] = apres
        elif typ == "etat_sanitaire":
            avant, apres = p.get("etat_avant"), p.get("etat_sanitaire")
            if (aid not in sante or sante[aid] != avant
                    or apres not in TRANSITIONS_SANITAIRES[avant] or projeter_etat(apres) != agents[aid]):
                raise ValueError("Transition sanitaire détaillée invalide")
            sante[aid] = apres
        elif typ == "souvenir" and "observation" in p:
            observation = p["observation"]
            if (p.get("genre") != "vu_malade" or aid not in sante
                    or not isinstance(observation, dict)
                    or sante.get(observation.get("habitant_observe_id")) is None):
                raise ValueError("Souvenir sanitaire invalide")
            observations[(aid, observation.get("provenance"))] = (temps, p["detail"], observation)
        elif typ == "discussion_sociale":
            reprise = p.get("reprise")
            if reprise is not None:
                if not isinstance(reprise, dict):
                    raise ValueError("Rappel de discussion invalide")
                precedent = discussions.get(reprise.get("discussion_id"))
                if (precedent is None or precedent["tour"] >= temps
                        or precedent["agent"] != aid or precedent["sujet"] != p.get("sujet")
                        or any(reprise.get(cle) != precedent[cle]
                               for cle in ("tour", "sujet", "interlocuteur", "conclusion"))):
                    raise ValueError("Rappel sans discussion antérieure correspondante")
            if p.get("discussion_id") and p.get("actes") and p.get("participants"):
                discussions[p["discussion_id"]] = dict(tour=temps, agent=aid, sujet=p.get("sujet"),
                    interlocuteur=p["participants"][0]["nom"], conclusion=p["actes"][-1]["texte"])
            for preuve in p.get("preuves", []):
                observation = preuve.get("observation")
                if observation is None:
                    continue
                attendu = observations.get((preuve.get("origine"), preuve.get("provenance")))
                if (attendu != (preuve.get("tour"), preuve.get("texte"), observation)
                        or preuve["tour"] >= temps):
                    raise ValueError("Preuve sans souvenir sanitaire antérieur correspondant")
        elif typ == 'manque_a_gagner':
            perte, cumul = p.get('perte'), p.get('cumul')
            if (aid not in agents or type(perte) is not int or perte <= 0
                    or type(cumul) is not int or cumul != pertes.get(aid, 0) + perte):
                raise ValueError('Manque à gagner incohérent')
            pertes[aid] = cumul
        sir = {s: sum(v == s for v in agents.values()) for s in 'SIR'}
        if typ == 'indicateurs':
            if any(p.get(s) != sir[s] for s in 'SIR'):
                raise ValueError('Indicateurs SIR incohérents')
        if typ in ("indicateurs", "run_fin") and (sante or "sante_detaillee" in p):
            comptes = {etat: list(sante.values()).count(etat) for etat in TRANSITIONS_SANITAIRES}
            if (sante.keys() != agents.keys() or p.get("sante_detaillee") != comptes
                    or any(projeter_etat(etat) != agents[aid] for aid, etat in sante.items())):
                raise ValueError("Bilan sanitaire détaillé incohérent")
        if typ == 'tour_fin':
            courbe.append({'tour': temps, **sir})
        if typ == 'run_fin':
            if sequence != len(events) - 1:
                raise ValueError('run_fin doit être le dernier événement')
            fins = [p[k] for k in ('sir', 'comptes') if k in p]
            if not fins or any(fin != sir for fin in fins):
                raise ValueError('SIR final incohérent ou absent')
    if events[-1]['event_type'] != 'run_fin':
        raise ValueError('run_fin absent')
    resume = {'run_id': run_id, 'evenements': len(events), 'sir': sir, 'courbe_sir': courbe}
    fin = events[-1]['payload']
    if pertes or 'manque_a_gagner_total' in fin:
        total = sum(pertes.values())
        if type(fin.get('manque_a_gagner_total')) is not int or fin['manque_a_gagner_total'] != total:
            raise ValueError('Bilan du manque à gagner incohérent')
        resume.update(manque_a_gagner_total=total, manque_a_gagner_par_habitant=pertes)
    return resume


def charger(db, run_id):
    # URI mode=ro : ni création de base ni modification du journal/projections.
    with closing(sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True)) as conn:
        rows = conn.execute('SELECT event_id, run_id, sequence, event_type, agent_id, sim_time, envelope FROM events WHERE run_id=? ORDER BY sequence', (run_id,)).fetchall()
    events = []
    for row in rows:
        e = json.loads(row[-1])
        if tuple(e[k] for k in ('event_id', 'run_id', 'sequence', 'event_type', 'agent_id', 'sim_time')) != row[:-1]:
            raise ValueError('Index SQLite et enveloppe incohérents')
        events.append(e)
    return events


def publier(events, run_id, topic, bootstrap, producer_factory=None):
    resume = verifier(events, run_id)  # Avant même de créer le producteur.
    if producer_factory is None:
        from confluent_kafka import Producer
        producer_factory = Producer
    producteur = producer_factory({'bootstrap.servers': bootstrap,
                                  'enable.idempotence': True, 'message.timeout.ms': 10000})
    metadata = producteur.list_topics(topic, timeout=10)
    tm = metadata.topics.get(topic)
    if tm is None or tm.error or len(tm.partitions) != 1:
        raise ValueError('Le topic doit exister avec exactement une partition')
    erreurs = []

    def rapport(err, msg):
        if err is not None:
            erreurs.append(str(err))

    for e in events:
        producteur.produce(topic, key=run_id, partition=0,
                           value=json.dumps(e, ensure_ascii=False, allow_nan=False).encode('utf-8'),
                           callback=rapport)
        producteur.poll(0)
        if erreurs:
            raise RuntimeError('Livraison Kafka échouée : ' + '; '.join(erreurs))
    restants = producteur.flush(12)
    if restants or erreurs:
        raise RuntimeError(f'Livraison Kafka échouée : {restants} en attente ; {erreurs}')
    return resume


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default='data/corvale.sqlite')
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--topic', default='evenements-monde-v1')
    parser.add_argument('--bootstrap', default='localhost:9092')
    parser.add_argument('--verifier', action='store_true')
    args = parser.parse_args(argv)
    try:
        events = charger(args.db, args.run_id)
        resume = (verifier(events, args.run_id) if args.verifier else
                  publier(events, args.run_id, args.topic, args.bootstrap))
        print(json.dumps(resume, ensure_ascii=False, allow_nan=False))
        return 0
    except Exception as exc:
        print(f'Échec du rejeu : {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
