"""Archive le commit gelé et les supports de soutenance sans ressources privées."""
import argparse
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "1d4241da24f490cd0ec72d72908e4d10d92cb806"
RUN = "7a4df63c-5c2e-423e-bbff-e067c2dcaf93"
REFERENCES = {
    f"data/runs/{RUN}/events.jsonl": "8d3f68374aca8aee5dc54ed32ab52319ed938d7eb00adc0741eaa90243a5c756",
    "data/corvale.sqlite": "f960c01d2f8fe3b9582372a1775893f977e4d3b9aaad656ee4e8c5acb50eeaf8",
    "data/corvale.sqlite-wal": "9c4f612c5867e8349875ed1e84f6585417f3d8284b3fba0db66a6f1557e9c76d",
    "data/corvale.sqlite-shm": "7533c084fbf347835de10968717547efa097537fce13c83e854a848893fc3b1b",
}
SUPPORTS = [
    "aerienne.png", "place.png", "habitants.png", "immersive.png", "fiche.png", "tableau_bord.png",
    "secours_mvp.avi", "endurance.log", "memoire.csv", "RAPPORT.md",
    "lanceur-hors-ligne.log","video-verification.log",
    "validation-automatisee.log","validation-directe.log",
]


def empreinte(fichier):
    calcul = sha256()
    with fichier.open("rb") as flux:
        while bloc := flux.read(1024*1024):
            calcul.update(bloc)
    return calcul.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--commit", default=COMMIT)
    args = parser.parse_args()
    sortie = args.destination.resolve()
    sortie.parent.mkdir(parents=True,exist_ok=True)
    temporaire = sortie.with_suffix(".zip.partial")
    manifeste = sortie.with_suffix(".sha256")
    if any(fichier.exists() for fichier in (sortie,temporaire,manifeste)):
        parser.error("Choisir un nom de sauvegarde inédit.")
    if shutil.disk_usage(sortie.parent).free < 1024**3:
        parser.error("Moins d’un Gio disponible pour le fichier et sa vérification.")
    for chemin, attendu in REFERENCES.items():
        if empreinte(ROOT/chemin)!=attendu:
            parser.error(f"Empreinte inattendue pour {chemin}.")
    ressources = [f"docs/mvp/soutenance/{f}" for f in SUPPORTS]
    ressources += ["docs/mvp/DEMONSTRATION.md","docs/mvp/LANCEMENT.md","docs/mvp/VALIDATION_MVP.md","REPRISE_TRAVAIL.md",
                   "docs/mvp/soutenance/RESTAURATION.md","docs/mvp/soutenance/lanceurs.log"]
    for chemin in ressources:
        if not (ROOT/chemin).is_file():
            parser.error(f"Support absent : {chemin}")
    subprocess.run(["git","merge-base","--is-ancestor",COMMIT,args.commit],cwd=ROOT,check=True)
    subprocess.run(["git","archive","--format=zip","-o",str(temporaire),args.commit],cwd=ROOT,check=True)
    with ZipFile(temporaire,"a",compression=ZIP_DEFLATED) as paquet:
        existants = set(paquet.namelist())
        for chemin in REFERENCES:
            if chemin in existants:
                raise RuntimeError(f"Entrée d’archive en double : {chemin}")
            paquet.write(ROOT/chemin,chemin)
        paquet.writestr("data/.gdignore","")
        paquet.writestr("SOUTENANCE/.gdignore","")
        for chemin in ressources:
            codec = ZIP_STORED if chemin.endswith((".avi",".png")) else ZIP_DEFLATED
            paquet.write(ROOT/chemin,"SOUTENANCE/"+chemin,compress_type=codec)
        paquet.writestr("SOUTENANCE/EMPREINTES_SCIENTIFIQUES.txt",
                        "\n".join(f"{valeur}  {chemin}" for chemin,valeur in REFERENCES.items())+"\n")
    with ZipFile(temporaire) as paquet:
        erreur = paquet.testzip()
        if erreur:
            raise RuntimeError(f"CRC invalide : {erreur}")
        for chemin, attendu in REFERENCES.items():
            with paquet.open(chemin) as flux:
                calcul = sha256()
                while bloc := flux.read(1024*1024):
                    calcul.update(bloc)
            if calcul.hexdigest()!=attendu:
                raise RuntimeError(f"Archive scientifique incohérente : {chemin}")
    temporaire.rename(sortie)
    valeur = empreinte(sortie)
    manifeste.write_text(f"{valeur}  {sortie.name}\n",encoding="ascii")
    print(f"{sortie} ({sortie.stat().st_size} octets)\nSHA-256 {valeur}")


if __name__=="__main__":
    main()
