"""Karttaohjattu seinälinja: kantakartan rakennusten reunoista aloitettu seinähaku pistepilvestä.

Sääntöjen tiedosto map_walls.py on Pointless-sovelluksen tiedosto (resources/walls/map_walls.py)
muuttamattomana: päivitys on pelkkä tiedoston kopiointi, ja tiiviste kertoo version (ks.
qgis_plugin/map_walls_tiiviste.py). Tämä tiedosto sovittaa sen lisäosaan samalla tavalla kuin
Pointlessin ajuri run_walls.py, joten sama pilvi ja samat rakennukset antavat samat viivat.
Ei QGIS-riippuvuuksia (testataan ilman QGIS:ää); seinat_pilvesta annetaan parametrina (sp).
"""

import hashlib
import importlib.util
import json
import os
import urllib.parse

MAP_WALLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "map_walls.py")
GK25 = "EPSG:3879"
# Helsingin rakennukset kuten Pointless (app/Sources/BaseMap.swift: HelsinkiMap.wfsURL, BaseMapFetch.buildings)
HELSINKI_WFS = "https://kartta.hel.fi/ws/geoserver/avoindata/wfs"
WFS_SIVU = 2000
WFS_SIVUJA = 10


def helsinki_wfs_url(alue, alku, maara=WFS_SIVU):
    """Rakennussivu GeoJSON:na samalla pyynnöllä kuin Pointless, joten renkaat ovat samat kuin sovelluksella.
    QGIS:n WFS-taso pyytää GML:n, jonka kaarireunat QGIS pilkkoo tiheämmin (Liisankatu: 5/17 rakennusta eri
    kärjin; viivat silti samat)."""
    x0, y0, x1, y1 = alue
    return HELSINKI_WFS + "?" + urllib.parse.urlencode([
        ("service", "WFS"), ("version", "2.0.0"), ("request", "GetFeature"), ("typeNames", "avoindata:Rakennukset_alue"),
        ("outputFormat", "application/json"), ("srsName", GK25),
        ("bbox", "%.2f,%.2f,%.2f,%.2f,%s" % (x0, y0, x1, y1, GK25)), ("sortBy", "id"), ("count", str(maara)),
        ("startIndex", str(alku))])


def _rengas(karjet):
    out = []
    for p in karjet if isinstance(karjet, list) else []:
        if isinstance(p, list) and len(p) >= 2 and all(isinstance(v, (int, float)) for v in p[:2]):
            x, y = float(p[0]), float(p[1])
            out.append((y, x) if x < 1e7 and y > 2e7 else (x, y))   # pohjoinen ensin -> itä ensin
    return out if len(out) >= 2 else None


def _tunniste(f):
    """GeoJSON-kohteen tunniste: ominaisuus id (Helsingin WFS: sama kuin QGIS:n WFS-tason kenttä id), muuten
    kohteen id ilman tason nimeä, muuten None."""
    ominaisuudet = f.get("properties") if isinstance(f.get("properties"), dict) else {}
    for arvo in (ominaisuudet.get("id"), f.get("id")):
        if isinstance(arvo, bool) or arvo in (None, ""):
            continue
        if isinstance(arvo, float) and arvo.is_integer():
            arvo = int(arvo)
        return str(arvo).rsplit(".", 1)[-1] if isinstance(arvo, str) else str(arvo)
    return None


def geojson_rakennukset(sivu, tunnisteet=None):
    """GeoJSON-sivu -> (rakennukset kantakartta.py:n muodossa, palautettuja, osumia tai None) kuten Pointlessin
    BuildingParser: Polygon ja MultiPolygon (osa = rakennus), tilaa ei suodateta. tunnisteet: lista, johon
    lisätään kunkin rakennuksen tunniste (_tunniste) tai None samassa järjestyksessä."""
    d = json.loads(sivu)
    if not isinstance(d, dict) or not isinstance(d.get("features"), list):
        raise ValueError("Karttapalvelun vastaus ei ollut rakennusaineistoa.")
    rakennukset = []
    for f in d["features"]:
        g = f.get("geometry") if isinstance(f, dict) else None
        koord = g.get("coordinates") if isinstance(g, dict) else None
        if not isinstance(koord, list) or g.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        for osa in ([koord] if g["type"] == "Polygon" else koord):
            renkaat = [r for r in map(_rengas, osa if isinstance(osa, list) else []) if r]
            if renkaat:
                rakennukset.append(renkaat)
                if tunnisteet is not None:
                    tunnisteet.append(_tunniste(f))
    osumia = d.get("numberMatched", d.get("totalFeatures"))
    return rakennukset, d.get("numberReturned", len(d["features"])), osumia if isinstance(osumia, int) else None


def tiiviste(polku=MAP_WALLS):
    """map_walls.py:n SHA-256 (sama luku kuin Pointlessin kMapGuideSha samalle versiolle)."""
    with open(polku, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def lataa(polku=MAP_WALLS):
    """map_walls.py omana moduulinaan joka ajolle, kuten run_walls.py (moduulin tila ei siirry ajosta toiseen)."""
    spec = importlib.util.spec_from_file_location("map_walls", polku)
    moduuli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(moduuli)
    return moduuli


def _ala(rengas):
    """Suljetun renkaan etumerkillinen pinta-ala: + = vastapäivään (ensimmäisestä kärjestä, ei kumoutumista)."""
    x0, y0 = rengas[0]
    return sum((a[0] - x0) * (b[1] - y0) - (b[0] - x0) * (a[1] - y0) for a, b in zip(rengas, rengas[1:])) / 2


def ohjain(rakennukset, alue, kulmat=False, syvennykset=False):
    """Pointlessin karttaohjain (mapGuide) kantakartta.py:n rakennuksista.

    rakennukset: [[ulkorengas, sisärenkaat...], ...], rengas = [(e, n), ...] ETRS-GK25:ssä.
    alue: (x0, y0, x1, y1) ETRS-GK25, alue jolta rakennukset haettiin (Pointlessissa keilauksen rajaus).
    kulmat: "Yhdistä pilven tukemat kulmat" (joinCorners), syvennykset: "Säilytä syvennykset" (keepRecesses).
    Kuten Pointless: kaikki renkaat (myös sisärenkaat) samaan listaan suljettuina. Kiertosuunta kuten
    Helsingin WFS:ssä, jonka renkaat Pointless käyttää sellaisinaan: ulkorengas vastapäivään, sisärengas
    myötäpäivään. Suunta muuttaa tulosta (Liisankatu: 9/41 viivaa), ja esim. Shapefile antaa ulkorenkaat
    myötäpäivään, joten suunta yhtenäistetään. Renkaiden järjestys ja aloituskärki eivät muuta tulosta.
    Rengas kelpaa, kun siinä on vähintään 3 kärkeä annettuna (Pointless: ring.count >= 3)."""
    renkaat = []
    for rakennus in rakennukset:
        for k, rengas in enumerate(rakennus):
            karjet = [[float(e), float(n)] for e, n in rengas]
            if len(karjet) < 3:
                continue
            if karjet[0] != karjet[-1]:
                karjet.append(list(karjet[0]))
            if (_ala(karjet) > 0) != (k == 0):
                karjet.reverse()
            renkaat.append(karjet)
    if not renkaat:
        raise ValueError("Kantakartalta ei löytynyt rakennuksia.")
    x0, y0, x1, y1 = (float(v) for v in alue)
    if not (x0 < x1 and y0 < y1):
        raise ValueError("Virheellinen kantakartan alue.")
    tulos = {"crs": GK25, "box": [x0, y0, x1, y1], "rings": renkaat}
    if kulmat:
        tulos["joinCorners"] = True
    if syvennykset:
        tulos["keepRecesses"] = True
    return tulos


def rakennusten_laatikot(rakennukset):
    """[(rakennus, (x0, y0, x1, y1))]: rakennuksen kaikkien renkaiden rajat ruutujen valintaa varten."""
    out = []
    for rakennus in rakennukset:
        karjet = [p for rengas in rakennus for p in rengas]
        if karjet:
            xs, ys = [float(p[0]) for p in karjet], [float(p[1]) for p in karjet]
            out.append((rakennus, (min(xs), min(ys), max(xs), max(ys))))
    return out


def ruudun_ohjain(laatikoidut, alue, kulmat=False, syvennykset=False):
    """Karttaohjain yhdelle ruudulle (alue = ruutu limityksineen) koko alueen rakennuksista
    (rakennusten_laatikot): mukaan rakennukset, joiden rajat osuvat alueeseen, kuten rajattu WFS-haku.
    None, jos ruudun kohdalla ei ole rakennuksia."""
    x0, y0, x1, y1 = (float(v) for v in alue)
    omat = [r for r, (a0, b0, a1, b1) in laatikoidut if a0 <= x1 and a1 >= x0 and b0 <= y1 and b1 >= y0]
    if not omat:
        return None
    try:
        return ohjain(omat, alue, kulmat=kulmat, syvennykset=syvennykset)
    except ValueError:               # vain alle kolmen kärjen renkaita
        return None


def seinat(sp, xyz, opt, ohjain_, origo, historia=None, map_walls=None):
    """Seinälinjat kantakartan ohjaamina: [sp.Segment] paikallisissa koordinaateissa (kuten
    sp.extract_walls). origo = (e0, n0): kartan koordinaatti = paikallinen + origo.

    Sama kuin run_walls.py:n karttahaara: maanpinnan otos lasketaan kerran ja annetaan sekä
    karttasovittimelle että moottorille, ja maanpinnan ruutuindeksit lasketaan map_walls.py:n
    muistia säästävällä funktiolla. Muutokset moottorimoduuliin palautetaan ajon jälkeen, jotta
    muiden työkalujen (ilman karttaa) tulos ei muutu samassa QGIS-istunnossa.
    historia: lista, johon karttasovitin kirjaa korvatut moottorin linjat (Pointlessin mapHistory)."""
    mw = map_walls or lataa()
    otos_funktio = sp.ground_sample
    otos = otos_funktio(xyz)

    def sama_otos(pisteet, *args, **kwargs):
        if pisteet is xyz and not args and not kwargs:
            return otos
        return otos_funktio(pisteet, *args, **kwargs)

    indeksit = vars(sp.Ground)["_idx"]
    sp.Ground._idx = mw.map_ground_indices
    sp.ground_sample = sama_otos
    try:
        return mw.extract(sp, xyz, opt, ohjain_, [float(origo[0]), float(origo[1])], historia)
    finally:
        sp.ground_sample = otos_funktio
        sp.Ground._idx = indeksit


def palat(sp, segs):
    """Linjat mitattuihin ja pääteltyihin osiin [(alku, loppu, mitattu, varma)] kuten sp.measured_pieces.
    Karttasovitin antaa yhdistetyille aukoille omat osat (info["mapPieces"]): ne käytetään sellaisinaan,
    kuten Pointless (aukko on päätelty, pielten mitatut osat säilyvät). Ilman karttaa sama kuin
    sp.measured_pieces(segs)."""
    import numpy as np

    out = []
    for s in segs:
        osat = (s.info or {}).get("mapPieces")
        if osat is None:
            out.extend(sp.measured_pieces([s]))
        else:
            out.extend((np.asarray(p["a"], dtype=float), np.asarray(p["b"], dtype=float), bool(p["measured"]),
                        bool(p["snapped"])) for p in osat)
    return out


def taso(mitattu, varma):
    """DXF- ja QGIS-taso osalle kuten Pointlessin viennissä: ei pisteitä = PAATELTY."""
    return "PAATELTY" if not mitattu else "SEINA" if varma else "EPAVARMA"
