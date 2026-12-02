"""QGIS-lisäosan seinälinjatasojen lisäkentät (qgis_plugin/maastomittaus/linjakentat.py) ilman QGIS:ää:
kantakarttavertailu synteettisellä talolla, julkisivun laatu ja etumerkkien korjaus kantakartasta."""
import ast
import importlib.util
import os
import sys

import numpy as np
import pytest

HAKEMISTO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISAOSA = os.path.join(HAKEMISTO, "qgis_plugin", "maastomittaus")
sys.path.insert(0, HAKEMISTO)
sys.path.insert(0, os.path.join(HAKEMISTO, "tests"))
import seinat_pilvesta as sp  # noqa: E402


def _lataa(nimi):
    spec = importlib.util.spec_from_file_location(nimi, os.path.join(LISAOSA, f"{nimi}.py"))
    moduuli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(moduuli)
    return moduuli


lk = _lataa("linjakentat")
ko = _lataa("karttaohjaus")

E0, N0 = 25496000.0, 6672000.0
# 12 x 8 m talo kartan koordinaateissa; vertailu paikallisissa (origo E0, N0)
TALO = [(E0, N0), (E0 + 12, N0), (E0 + 12, N0 + 8), (E0, N0 + 8)]
VIERESSA = [(E0 + 12, N0), (E0 + 20, N0), (E0 + 20, N0 + 8), (E0 + 12, N0 + 8)]


def _kartta(rakennukset=([TALO],), tunnisteet=None):
    return lk.Kantakartta(list(rakennukset), tunnisteet, origo=(E0, N0))


def _seg(p0, p1, **info):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    return sp.Segment(p0, p1, d, float(np.array([-d[1], d[0]]) @ p0), np.zeros((0, 2)), info=dict(info))


def test_ei_uusia_riippuvuuksia():
    nimet = set()
    for solmu in ast.walk(ast.parse(open(os.path.join(LISAOSA, "linjakentat.py"), encoding="utf-8").read())):
        if isinstance(solmu, ast.Import):
            nimet |= {a.name.split(".")[0] for a in solmu.names}
        elif isinstance(solmu, ast.ImportFrom):
            nimet.add(solmu.module.split(".")[0])
    assert nimet <= {"contextlib", "math", "numpy"}


@pytest.mark.parametrize("siirto", [0.05, -0.07])
def test_siirretty_sivu(siirto):
    """Eteläsivu siirrettynä ulos (+) tai sisään (-): ero sama koko matkalta, etumerkki kartan ulkopuolesta
    (linjan suunnasta riippumatta)."""
    k = _kartta(tunnisteet=["744152"])
    for a, b in (((1, -siirto), (11, -siirto)), ((11, -siirto), (1, -siirto))):
        v = k.vertaa([a, b])
        assert v["ka"] == pytest.approx(siirto) and v["min"] == pytest.approx(siirto)
        assert v["max"] == pytest.approx(siirto)
        assert v["kulma"] == pytest.approx(0, abs=1e-9) and v["peitto"] == 1.0 and v["rakennus"] == "744152"
    # pohjoissivu: ulos on +y
    v = k.vertaa([(2, 8 + siirto), (10, 8 + siirto)])
    assert v["ka"] == pytest.approx(siirto)


def test_kierretty_sivu():
    """Linja kierretty 2° eteläsivun keskeltä: keskiarvo 0, min ja max symmetrisesti ± (tan 2° · 4,875 m)."""
    kulma = np.radians(2)
    d = np.array([np.cos(kulma), np.sin(kulma)])
    keski = np.array([6.0, 0.0])
    v = _kartta().vertaa([keski - 5 * d, keski + 5 * d])
    reuna = np.tan(kulma) * (5 - 0.125) * np.cos(kulma)      # uloimmat näytteet 12,5 cm päistä
    assert v["ka"] == pytest.approx(0, abs=1e-9)
    assert v["min"] == pytest.approx(-reuna, abs=1e-6) and v["max"] == pytest.approx(reuna, abs=1e-6)
    assert v["kulma"] == pytest.approx(2, abs=1e-6) and v["peitto"] == 1.0


def test_vino_linja_ei_ole_sama_sivu():
    kulma = np.radians(20)
    d = np.array([np.cos(kulma), np.sin(kulma)])
    v = _kartta().vertaa([np.array([6.0, 0.0]) - 0.5 * d, np.array([6.0, 0.0]) + 0.5 * d])
    assert v["peitto"] == 0.0 and v["ka"] is None and v["rakennus"] is None


def test_osittainen_peitto():
    """16 m linja eteläsivun linjassa x = 0…16: kartan sivu x = 0…12 (+ 0,25 m nurkan jatke) peittää 49/64
    näytettä. Yli 1 m:n päässä oleva osa ei peity."""
    v = _kartta().vertaa([(0, -0.1), (16, -0.1)])
    assert v["peitto"] == pytest.approx(49 / 64) and v["ka"] == pytest.approx(0.1)
    kaukana = _kartta().vertaa([(0, -0.1), (6, -0.1), (6, -1.6), (12, -1.6)])    # porras 1,6 m ulos
    assert kaukana["peitto"] == pytest.approx(24 / 54) and kaukana["max"] == pytest.approx(0.1)


def test_sisapihan_sivu():
    """Sisäpiha (reikä): ulkopuoli on sisäpihan puoli. Reiän suunta ja ulkorenkaan suunta eivät vaikuta."""
    piha = [(E0 + 4, N0 + 3), (E0 + 8, N0 + 3), (E0 + 8, N0 + 5), (E0 + 4, N0 + 5)]
    for talo, reika in ((TALO, piha), (TALO[::-1], piha[::-1])):
        k = _kartta([[talo, reika]])
        assert k.vertaa([(4.5, 3.1), (7.5, 3.1)])["ka"] == pytest.approx(0.1)        # pihalle päin
        assert k.vertaa([(4.5, 2.9), (7.5, 2.9)])["ka"] == pytest.approx(-0.1)       # rakennukseen päin
        assert k.vertaa([(3.9, 3.5), (3.9, 4.5)])["ka"] == pytest.approx(-0.1)
        assert bool(k.sisalla([[6, 4]])[0]) is False and bool(k.sisalla([[2, 4]])[0]) is True


def test_kaksi_rakennusta_vierekkain():
    """Yhteinen julkisivu kahden rakennuksen edessä: ero kummastakin, rakennus = se, jonka kohdalla on
    enemmän linjaa. Yhteinen väliseinä ei ole samansuuntainen julkisivun kanssa."""
    k = _kartta([[TALO], [VIERESSA]], ["A", None])
    v = k.vertaa([(2, -0.03), (18, -0.03)])
    assert v["ka"] == pytest.approx(0.03) and v["peitto"] == 1.0 and v["rakennus"] == "A"
    v = k.vertaa([(10, -0.03), (19, -0.03)])
    assert v["rakennus"] == "2" and v["ka"] == pytest.approx(0.03)                 # ilman tunnistetta juokseva
    # väliseinän linja: ero 0, ulkopuolta ei voi päätellä
    s = _seg((12, 1), (12, 7))
    assert k.vertaa([s.p0, s.p1])["ka"] == pytest.approx(0) and k.ulkonormaali(s) is None
    # linja 0,3 m väliseinän vieressä: ero mitataan sen rakennuksen sivusta, jonka sisällä linja on
    # (koko linjalla sama etumerkki ja rakennus suunnasta riippumatta)
    for x, rakennus in ((11.7, "A"), (12.3, "2")):
        for a, b in (((x, 1), (x, 7)), ((x, 7), (x, 1))):
            v = k.vertaa([a, b])
            assert (v["ka"], v["min"], v["max"]) == pytest.approx((-0.3, -0.3, -0.3)) and v["rakennus"] == rakennus


def test_ei_karttaa():
    s = _seg((0, 0), (5, 0), pinta=0.01)
    assert lk.lisakentat(s, [s.p0, s.p1], None, None, pala=(s.p0, s.p1)) == [None] * 10
    tyhja = lk.Kantakartta([], origo=(E0, N0))
    assert tyhja.vertaa([(0, 0), (5, 0)])["peitto"] == 0.0 and tyhja.ulkonormaali(s) is None
    assert lk.korjaa_etumerkit([s], tyhja)["kartasta"] == 0


def test_ulkonormaali_kartasta():
    k = _kartta()
    for p0, p1, ulos in (((1, -0.05), (11, -0.05), (0, -1)), ((11, 0.02), (1, 0.02), (0, -1)),
                         ((12.1, 1), (12.1, 7), (1, 0)), ((10, 8), (2, 8), (0, 1))):
        assert k.ulkonormaali(_seg(p0, p1)) == pytest.approx(ulos)
    # ei samansuuntaista sivua 1 m:n päässä: ulkopuoli monikulmiosta (linja 0,3 m sisällä, vino 20°)
    assert k.ulkonormaali(_seg((3, 0.3), (3 + np.cos(np.radians(20)), 0.3 + np.sin(np.radians(20))))) == \
        pytest.approx([np.sin(np.radians(20)), -np.cos(np.radians(20))])
    assert k.ulkonormaali(_seg((3, 4), (9, 4))) is None                           # sisäseinä
    assert k.ulkonormaali(_seg((3, -5), (9, -5))) is None                         # kaukana talosta


def test_laatu_palalle():
    rivit = np.array([[0.125, 0.01], [0.375, np.nan], [0.625, -0.04], [0.875, 0.02], [1.125, np.nan],
                      [1.375, np.nan], [1.625, np.nan], [1.875, np.nan]])
    s = _seg((0, 0), (2, 0), julkisivu=rivit)
    assert lk.laatu(s, np.array([0, 0]), np.array([1, 0])) == (0.75, -0.04)
    assert lk.laatu(s, np.array([2, 0]), np.array([1, 0])) == (0.0, None)          # päätelty: ei tukea
    assert lk.laatu(_seg((0, 0), (2, 0)), (0, 0), (2, 0)) == (None, None)          # ei tarkistusta
    arvot = lk.lisakentat(s, [s.p0, (1, 0)], _kartta(), 12.345, pala=(s.p0, np.array([1.0, 0.0])))
    assert arvot == [0.0, 0.0, 0.0, 0.0, 100.0, "1", 75.0, -4.0, 12.35, None]


def test_korjaa_etumerkit():
    k = _kartta()
    vaara = _seg((1, 0), (11, 0), sokkeli=0.03, pinta=-0.01, kallistus=None, julkisivu=np.array([[0.1, 0.02]]),
                 julkisivu_ulos=(0.0, 1.0))
    vaara.info[lk.ULOS] = (0.0, 1.0, 0.03, -0.01, None)                            # moottori: ulos = talon sisään
    oikein = _seg((12, 1), (12, 7), sokkeli=0.02, pinta=0.005, kallistus=0.001, julkisivu=np.array([[0.1, 0.01]]),
                  julkisivu_ulos=(1.0, 0.0))
    oikein.info[lk.ULOS] = (1.0, 0.0, 0.02, 0.005, 0.001)
    vanha = _seg((0, 1), (0, 7), sokkeli=0.02, pinta=0.004, kallistus=None)
    vanha.info[lk.ULOS] = (1.0, 0.0, 0.02, 0.999, None)                            # arvot muuttuneet: ei merkintää
    kirjaus = lk._Kirjaus()
    kirjaus.merkitse([vanha])
    assert lk.ULOS not in vanha.info
    t = lk.korjaa_etumerkit([vaara, oikein, vanha, _seg((3, 4), (9, 4), pinta=0.0)], k)
    assert t == {"linjat": 4, "kartasta": 3, "tiedot_kaannetty": 1, "tiedot_ei_merkintaa": 1, "julkisivu": 2,
                 "julkisivu_kaannetty": 1}
    assert (vaara.info["sokkeli"], vaara.info["pinta"], vaara.info["kallistus"]) == (-0.03, 0.01, None)
    assert vaara.info[lk.ULOS][:2] == pytest.approx((0, -1)) and vaara.info["julkisivu"][0, 1] == -0.02
    assert (oikein.info["sokkeli"], oikein.info["pinta"], oikein.info["julkisivu"][0, 1]) == (0.02, 0.005, 0.01)
    assert vanha.info["pinta"] == 0.004
    # toinen korjaus ei käännä takaisin
    assert lk.korjaa_etumerkit([vaara], k)["tiedot_kaannetty"] == 0 and vaara.info["pinta"] == 0.01


def test_merkinta_uusimmasta_wall_infosta():
    """map_walls.resolve_crossings päivittää linjan pintatiedot ja palauttaa sitten vanhat lisätiedot: uusin
    wall_info voittaa. Kopioitu info säilyttää merkintänsä."""
    kirjaus = lk._Kirjaus()
    s = _seg((0, 0), (5, 0))
    s.info = {"pinta": 0.01, "sokkeli": None, "kallistus": None}
    uusi = (0.0, -1.0, None, 0.01, None)
    kirjaus.tiedot[id(s.info)] = (s.info, uusi)
    s.info[lk.ULOS] = (0.0, 1.0, None, 0.01, None)                                 # vanha merkintä palautettu
    kopio = _seg((0, 0), (5, 0))
    kopio.info = dict(s.info)
    kirjaus.merkitse([s, kopio])
    assert s.info[lk.ULOS] == uusi and kopio.info[lk.ULOS] == (0.0, 1.0, None, 0.01, None)


def _talo_pilvi(rng):
    """12 x 8 m talo, eteläseinässä 2 m:n syvennys (kuten test_karttaohjaus) ja 0,7 m korkea sokkeli 4 cm
    julkisivun ulkopuolella (0,7 m: karttasovitin käyttää pisteitä 0,3 m:stä ylöspäin)."""
    from test_karttaohjaus import _talo_syvennyksella
    from test_seinat_pilvesta import _surface
    sokkeli = [_surface(rng, (0, 0), (5, 0), 0, 0.7, offset=-0.04), _surface(rng, (7, 0), (12, 0), 0, 0.7, offset=-0.04)]
    return np.vstack([_talo_syvennyksella(rng)] + sokkeli)


@pytest.fixture(scope="module")
def talo():
    return _talo_pilvi(np.random.default_rng(3))


def _aja(xyz, kartalla):
    opt = sp.WallOptions.for_cloud(xyz, "stonex")
    with lk.kirjaa_ulkopuoli(sp) as kirjaus:
        if kartalla:
            segs = ko.seinat(sp, xyz, opt, ko.ohjain([[TALO]], (E0 - 5, N0 - 5, E0 + 17, N0 + 13), kulmat=True),
                             (E0, N0))
        else:
            segs = sp.extract_walls(xyz, opt)
        kirjaus.merkitse(segs)
    lk.julkisivun_tarkistus(sp, xyz, segs, opt)
    return segs


def _avaimet(segs):
    return sorted((np.round(s.p0, 9).tolist(), np.round(s.p1, 9).tolist(), s.info.get("pinta")) for s in segs)


@pytest.mark.parametrize("kartalla", [False, True])
def test_kirjaus_ei_muuta_tulosta(talo, kartalla):
    opt = sp.WallOptions.for_cloud(talo, "stonex")
    alkup = (sp.wall_info, sp.outward_normals)
    ilman = (ko.seinat(sp, talo, opt, ko.ohjain([[TALO]], (E0 - 5, N0 - 5, E0 + 17, N0 + 13), kulmat=True), (E0, N0))
             if kartalla else sp.extract_walls(talo, opt))
    kanssa = _aja(talo, kartalla)
    assert _avaimet(kanssa) == _avaimet(ilman) and (sp.wall_info, sp.outward_normals) == alkup
    assert all(lk.ULOS in s.info for s in kanssa if "pinta" in s.info)


def test_moduuli_palautuu_virheessa():
    alkup = (sp.wall_info, sp.outward_normals)
    with pytest.raises(RuntimeError):
        with lk.kirjaa_ulkopuoli(sp):
            raise RuntimeError("x")
    assert (sp.wall_info, sp.outward_normals) == alkup


def test_karttaohjattu_julkisivu_etumerkki_kartasta(talo):
    """Karttaohjauksessa syvennyksen yli yhdistetty julkisivu sovitetaan yksin (wall_info yhdelle linjalle),
    jolloin moottorin ulkopuoli on linjan suunnan mukainen: siemenillä 1–12 se osoitti talon sisään 8 kertaa
    (tällä siemenellä sisään: sokkeli -4 cm). Kartasta korjattuna sokkeli on ulompana (+4 cm) kuten
    muillakin seinillä."""
    segs = _aja(talo, True)
    k = _kartta()
    [etela] = [s for s in segs if abs(s.p0[1]) < 0.1 and abs(s.p1[1]) < 0.1 and s.length > 10]
    assert np.dot(etela.info[lk.ULOS][:2], (0, -1)) < 0                            # moottori: sisään
    sokkeli_ennen = etela.info["sokkeli"]
    t = lk.korjaa_etumerkit(segs, k)
    assert t["tiedot_kaannetty"] >= 1
    assert etela.info["sokkeli"] == pytest.approx(-sokkeli_ennen) and etela.info["sokkeli"] == pytest.approx(0.04, abs=0.01)
    assert all(np.dot(s.info[lk.ULOS][:2], k.ulkonormaali(s)) > 0 for s in segs if k.ulkonormaali(s) is not None
               and lk.ULOS in s.info)
    # kantakartta: linja julkisivussa (ero noin 0), palat (myös päätelty aukko) saavat arvot
    for a, b, mitattu, _ in ko.palat(sp, [etela]):
        arvot = lk.lisakentat(etela, [a, b], k, 0.0, pala=(a, b))
        assert abs(arvot[0]) < 2 and arvot[4] == 100.0 and arvot[5] == "1"
        assert (arvot[6] > 80) if mitattu else (arvot[6] is not None)


def test_ilman_karttaa_etumerkki_moottorin(talo):
    """Ilman karttaohjausta moottorin ulkopuoli on tällä talolla oikein: korjaus ei käännä mitään."""
    segs = _aja(talo, False)
    t = lk.korjaa_etumerkit(segs, _kartta())
    assert t["tiedot_kaannetty"] == 0 and t["julkisivu_kaannetty"] == 0 and t["kartasta"] >= 4
    sokkelit = [s.info["sokkeli"] for s in segs if s.info.get("sokkeli") is not None]
    assert sokkelit and all(v > 0 for v in sokkelit)


def test_julkisivun_tarkistus_kirjaa_ulkopuolen(talo):
    """Rivien etumerkki on facade_checkin ulkopuolen mukaan, ja se kirjataan linjalle: käännetyillä linjoilla
    (sama paikka, vastakkainen suunta) kirjattu ulkopuoli on sama ja rivien arvot samat (pinnan paikan 5 mm:n
    lokerot osuvat eri kohtiin, joten rivit eroavat millejä: verrataan etumerkkejä)."""
    opt = sp.WallOptions.for_cloud(talo, "stonex")
    segs = [s for s in sp.extract_walls(talo, opt) if "kaari" not in s.info]
    kaannetyt = [sp.Segment(s.p1.copy(), s.p0.copy(), -s.direction, -s.offset, s.points, info={}) for s in segs]
    k = _kartta()
    for linjat in (segs, kaannetyt):
        lk.julkisivun_tarkistus(sp, talo, linjat, opt)
        for s in linjat:
            u = k.ulkonormaali(s)
            if u is not None:
                assert np.dot(s.info[lk.JULKISIVU_ULOS], u) > 0
    a = np.concatenate([s.info[lk.JULKISIVU][:, 1] for s in segs])
    b = np.concatenate([r.info[lk.JULKISIVU][::-1, 1] for r in kaannetyt])
    selva = np.abs(a) > 0.006                                                        # histogrammin lokero 5 mm
    assert selva.sum() > 20 and np.all(np.sign(a[selva]) == np.sign(b[selva]))


def test_keskikohta():
    assert lk.keskikohta([(0, 0), (2, 0), (2, 2)]).tolist() == [2.0, 0.0]
    assert lk.keskikohta([(1, 1), (1, 1)]).tolist() == [1.0, 1.0]
