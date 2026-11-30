"""Assemble les images Godot en AVI MJPEG muet et vérifie sa longueur."""
import argparse
from pathlib import Path
import struct

FPS, DUREE, LARGEUR, HAUTEUR = 8, 144, 960, 600


def bloc(nom, data):
    return nom + struct.pack("<I",len(data)) + data + (b"\0" if len(data)%2 else b"")


def liste(nom, data):
    return bloc(b"LIST",nom+data)


def assembler(dossier, destination):
    jalons = [int(ligne) for ligne in (dossier/"chronologie.txt").read_text().splitlines()]
    if not jalons or jalons != sorted(set(jalons)) or jalons[-1]<FPS*DUREE-12:
        raise ValueError("Chronologie incomplète")
    cadres = FPS*DUREE
    vmax = max((dossier/f"{i}.jpg").stat().st_size for i in jalons)
    avih = struct.pack("<14I",1000000//FPS,vmax*FPS,0,0x10,cadres,0,1,vmax,LARGEUR,HAUTEUR,0,0,0,0)
    strh = struct.pack("<4s4sIHHIIIIIIIIhhhh",b"vids",b"MJPG",0,0,0,0,1,FPS,0,cadres,vmax,0xffffffff,0,
                       0,0,LARGEUR,HAUTEUR)
    strf = struct.pack("<IiiHH4sIiiII",40,LARGEUR,HAUTEUR,1,24,b"MJPG",LARGEUR*HAUTEUR*3,0,0,0,0)
    information = liste(b"hdrl",bloc(b"avih",avih)+liste(b"strl",bloc(b"strh",strh)+bloc(b"strf",strf)))
    index, position = [],0
    courant = (dossier/f"{jalons[position]}.jpg").read_bytes()
    with destination.open("xb") as sortie:
        sortie.write(b"RIFF\0\0\0\0AVI "+information)
        borne = sortie.tell()
        sortie.write(b"LIST\0\0\0\0movi")
        for i in range(cadres):
            while position+1<len(jalons) and jalons[position+1]<=i:
                position += 1
                courant = (dossier/f"{jalons[position]}.jpg").read_bytes()
            index.append(struct.pack("<4sIII",b"00dc",0x10,sortie.tell()-borne-8,len(courant)))
            sortie.write(bloc(b"00dc",courant))
        fin_images = sortie.tell()
        sortie.write(bloc(b"idx1",b"".join(index)))
        fin = sortie.tell()
        sortie.seek(borne+4)
        sortie.write(struct.pack("<I",fin_images-borne-8))
        sortie.seek(4)
        sortie.write(struct.pack("<I",fin-8))
    print(f"VIDEO_OK {cadres} images, {len(jalons)} prises distinctes, {DUREE} s, {fin} octets")


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dossier",type=Path)
    p.add_argument("destination",type=Path)
    arguments = p.parse_args()
    assembler(arguments.dossier,arguments.destination)
