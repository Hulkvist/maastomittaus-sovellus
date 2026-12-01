"""
map_walls_tiiviste.py -- Kertoo lisäosan karttaohjauksen sääntötiedoston (maastomittaus/map_walls.py)
SHA-256-tiivisteen ja vertaa sitä Pointless-sovelluksen lähteeseen.

    python3 qgis_plugin/map_walls_tiiviste.py [<Pointlessin repo tai sen resources/walls/map_walls.py>]

map_walls.py on Pointlessin tiedosto muuttamattomana (lisäosan sovitus on karttaohjaus.py:ssä).
Päivitys: kopioi Pointlessin resources/walls/map_walls.py tiedostoksi qgis_plugin/maastomittaus/map_walls.py,
aja tämä lähteen kanssa (tiivisteiden pitää olla samat), testit ja rakenna_zip.py. Repon kanssa
verrataan myös Pointlessin kiinnitettyyn tiivisteeseen (core/src/walls/engine.cpp, kMapGuideSha).
Poistumiskoodi 1, jos tiivisteet eroavat.
"""

import hashlib
import os
import re
import sys

LISAOSAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "maastomittaus", "map_walls.py")


def tiiviste(polku):
    with open(polku, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(argv):
    oma = tiiviste(LISAOSAN)
    print(f"lisäosa   {oma}  {LISAOSAN}")
    if len(argv) < 2:
        return 0
    lahde = argv[1]
    vertailut = []
    if os.path.isdir(lahde):
        moottori = os.path.join(lahde, "core", "src", "walls", "engine.cpp")
        lahde = os.path.join(lahde, "resources", "walls", "map_walls.py")
        if os.path.isfile(moottori):
            with open(moottori, encoding="utf-8") as f:
                osuma = re.search(r'kMapGuideSha\s*=\s*"([0-9a-f]{64})"', f.read())
            if osuma:
                vertailut.append(("kMapGuideSha", osuma.group(1), moottori))
    vertailut.insert(0, ("lähde", tiiviste(lahde), lahde))
    eroja = 0
    for nimi, arvo, polku in vertailut:
        sama = arvo == oma
        eroja += not sama
        print(f"{nimi:<9} {arvo}  {polku}  {'sama' if sama else 'ERI'}")
    return 1 if eroja else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
