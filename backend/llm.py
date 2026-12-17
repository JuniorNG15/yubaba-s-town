import json
import os
import time
import urllib.error
import urllib.request

URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODELE = os.environ.get("OLLAMA_MODELE", "qwen2.5:0.5b-instruct")
EMBEDDING_MODEL = os.environ.get("OLLAMA_EMBEDDING_MODEL", "bge-m3")
EMBEDDING_DIM = 768


def modeles():
    """Liste des modèles installés, ou None si Ollama ne répond pas."""
    try:
        with urllib.request.urlopen(URL + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except (urllib.error.URLError, OSError, ValueError):
        return None


def decider(systeme, question, options, timeout=120, raison_d_abord=False, trace=None, *,
            modele=None, url=None, temperature=0):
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
        "options": {"temperature": temperature, "seed": 42, "num_predict": 150, "num_ctx": 2048},
        "messages": [
            {"role": "system", "content": systeme},
            {"role": "user", "content": question},
        ],
    }
    if trace is not None:
        trace.clear()
        trace['requete'] = corps
    requete = urllib.request.Request(
        (url or URL) + "/api/chat",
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


def generer(systeme, question, timeout=120, trace=None, *, modele=None, url=None,
            temperature=0.7, max_tokens=240):
    """Génère un échange libre (texte du locuteur + réponse) en un seul appel.

    Utilisé par les conversations entre agents. Le contenu reste libre, mais la
    sortie est structurée en JSON pour être archivable et rejouable.
    Ne lève jamais d'exception : renvoie un dict avec ``ok``.
    """
    schema = {
        "type": "object",
        "properties": {
            "texte": {"type": "string"},
            "reponse": {"type": "string"},
        },
        "required": ["texte", "reponse"],
        "additionalProperties": False,
    }
    corps = {
        "model": MODELE if modele is None else modele,
        "stream": False,
        "format": schema,
        "keep_alive": "10m",
        "options": {"temperature": temperature, "seed": 42,
                    "num_predict": max_tokens, "num_ctx": 2048},
        "messages": [
            {"role": "system", "content": systeme},
            {"role": "user", "content": question},
        ],
    }
    if trace is not None:
        trace.clear()
        trace["requete"] = corps
    requete = urllib.request.Request(
        (url or URL) + "/api/chat",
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
                trace["reponse_ollama"] = reponse
            contenu = reponse["message"]["content"]
        obj = json.loads(contenu)
        if not isinstance(obj, dict):
            raise ValueError("objet JSON attendu")
        texte = obj["texte"]
        reponse_texte = obj["reponse"]
        if not isinstance(texte, str) or not isinstance(reponse_texte, str):
            raise ValueError("texte et reponse doivent être des chaînes")
        texte = " ".join(texte.split())
        reponse_texte = " ".join(reponse_texte.split())
        if not texte or not reponse_texte:
            raise ValueError("texte ou reponse vide")
        marqueurs = ("je suis une ia", "je suis un assistant", "en tant qu'assistant", "as an ai")
        if any(m in (texte + " " + reponse_texte).casefold() for m in marqueurs):
            return dict(metriques, ok=False, categorie="hors_role_heuristique",
                        erreur="Sortie de rôle explicite détectée", ms=ms())
        return dict(metriques, ok=True, texte=texte[:280],
                    reponse=reponse_texte[:280], ms=ms())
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


def embedding(
    text: str,
    timeout: int = 120,
    *,
    model: str | None = None,
    url: str | None = None,
) -> list[float]:
    """Génère un embedding pour ``text`` via Ollama /api/embeddings.

    Retourne un vecteur de longueur EMBEDDING_DIM (zéros si Ollama indisponible
    ou en cas d'erreur, pour ne pas bloquer la simulation).
    """
    modèle = model or EMBEDDING_MODEL
    corps = {"model": modèle, "prompt": text}
    requete = urllib.request.Request(
        (url or URL) + "/api/embeddings",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as r:
            reponse = json.load(r)
        vecteur = reponse.get("embedding", [])
        if isinstance(vecteur, list) and len(vecteur) == EMBEDDING_DIM:
            return [float(x) for x in vecteur]
    except (urllib.error.URLError, urllib.error.HTTPError, OSError,
            TimeoutError, ValueError, TypeError, KeyError):
        pass
    return [0.0] * EMBEDDING_DIM


def _avec_metriques(reponse: dict) -> dict:
    """Ajoute le bloc ``_metriques`` attendu par Systeme1/Systeme2."""
    reponse.setdefault("_metriques", {
        "tokens_entree": reponse.get("tokens_entree", 0),
        "tokens_sortie": reponse.get("tokens_sortie", 0),
    })
    reponse["_metriques"].setdefault("ms", reponse.get("ms", 0))
    return reponse


class ClientOllama:
    """Client Ollama injectable dans les agents (S1, S2) et les conversations."""

    def __init__(self, url: str | None = None, modele_defaut: str | None = None,
                 timeout: float = 120):
        self.url = url or URL
        self.modele_defaut = modele_defaut or MODELE
        self.timeout = timeout

    def decider(self, systeme, question, options, timeout=None, raison_d_abord=False,
                trace=None, *, modele=None):
        return _avec_metriques(decider(
            systeme, question, options,
            timeout=self.timeout if timeout is None else timeout,
            raison_d_abord=raison_d_abord, trace=trace,
            modele=modele or self.modele_defaut, url=self.url,
        ))

    def generer(self, systeme, question, timeout=None, trace=None, *,
                modele=None, temperature=0.7):
        return _avec_metriques(generer(
            systeme, question,
            timeout=self.timeout if timeout is None else timeout,
            trace=trace, modele=modele or self.modele_defaut,
            url=self.url, temperature=temperature,
        ))

    def embedding(self, text: str, timeout=None, *, model=None) -> list[float]:
        return embedding(
            text,
            timeout=self.timeout if timeout is None else timeout,
            model=model or self.modele_defaut, url=self.url,
        )
