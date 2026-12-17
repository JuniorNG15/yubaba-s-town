import json
import os
import time
import urllib.error
import urllib.request

URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODELE = os.environ.get("OLLAMA_MODELE", "qwen2.5:1.5b-instruct")


def modeles():
    """Liste des modèles installés, ou None si Ollama ne répond pas."""
    try:
        with urllib.request.urlopen(URL + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except (urllib.error.URLError, OSError, ValueError):
        return None


def decider(systeme, question, options, timeout=120, raison_d_abord=False, trace=None, *, modele=None):
    """Demande un choix parmi `options`. Ne lève jamais d'exception : renvoie un dict."""
    schema = {
        "type": "object",
        "properties": {
            "choix": {"type": "string", "enum": list(options)},
            "raison": {"type": "string"},
        },
        "required": ["choix", "raison"],
    }
    if raison_d_abord:
        p = schema["properties"]
        schema["properties"] = {"raison": p["raison"], "choix": p["choix"]}
    corps = {
        "model": MODELE if modele is None else modele,
        "stream": False,
        "format": schema,
        "keep_alive": "10m",
        "options": {"temperature": 0, "seed": 42, "num_predict": 150, "num_ctx": 2048},
        "messages": [
            {"role": "system", "content": systeme},
            {"role": "user", "content": question},
        ],
    }
    if trace is not None:
        trace.clear()
        trace['requete'] = corps
    requete = urllib.request.Request(
        URL + "/api/chat",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    debut = time.monotonic()

    def ms():
        return int((time.monotonic() - debut) * 1000)

    metriques = {}
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as r:
            metriques["reponse_recue"] = True
            reponse = json.load(r)
            if isinstance(reponse, dict):
                metriques.update(tokens_entree=reponse.get("prompt_eval_count", 0),
                                 tokens_sortie=reponse.get("eval_count", 0))
            if trace is not None:
                trace['reponse_ollama'] = reponse
            contenu = reponse["message"]["content"]
        obj = json.loads(contenu)
        if not isinstance(obj, dict):
            raise ValueError("objet JSON attendu")
        choix = obj["choix"]
        if not isinstance(choix, str) or not isinstance(obj["raison"], str):
            raise ValueError("choix et raison doivent être des chaînes")
        raison = " ".join(obj["raison"].split())
        if trace is not None:
            trace['raison_integrale'] = raison
        if not raison:
            raise ValueError("raison vide")
        marqueurs = ("je suis une ia", "je suis un assistant", "en tant qu'assistant", "as an ai")
        if any(m in raison.casefold() for m in marqueurs):
            return dict(metriques, ok=False, categorie="hors_role_heuristique",
                        erreur="Sortie de rôle explicite détectée", ms=ms())
        if choix not in options:
            return dict(metriques, ok=False, categorie="choix_invalide",
                        erreur=f"choix invalide : {choix!r}", ms=ms())
        return dict(metriques, ok=True, choix=choix, raison=raison[:140], ms=ms())
    except urllib.error.HTTPError as e:
        categorie = "quota" if e.code == 429 else "modele_indisponible" if e.code == 404 else "http"
        return {"ok": False, "categorie": categorie, "erreur": f"Ollama HTTP {e.code}", "ms": ms()}
    except TimeoutError as e:
        return {"ok": False, "categorie": "delai_depasse", "erreur": str(e), "ms": ms()}
    except (urllib.error.URLError, OSError) as e:
        return {"ok": False, "categorie": "indisponible", "erreur": f"Ollama injoignable ({e})", "ms": ms()}
    except (KeyError, ValueError, TypeError, AttributeError) as e:
        return dict(metriques, ok=False, categorie="reponse_invalide",
                    erreur=f"réponse inexploitable ({e})", ms=ms())
