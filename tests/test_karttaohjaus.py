"""QGIS-lisäosan karttaohjattu seinälinja (qgis_plugin/maastomittaus/karttaohjaus.py ja Pointlessin
map_walls.py) ilman QGIS:ää. Pointlessin kanssa samaa tulosta oikealla aineistolla ei testata tässä (aineisto
ei kuulu repoon): ks. Pointlessin raportti docs/qgis-vienti.md."""
import ast
import importlib.util
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

HAKEMISTO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISAOSA = os.path.join(HAKEMISTO, "qgis_plugin", "maastomittaus")
sys.path.insert(0, HAKEMISTO)
sys.path.insert(0, os.path.join(HAKEMISTO, "tests"))
import seinat_pilvesta as sp  # noqa: E402
from test_seinat_pilvesta import _ground_ring, _surface  # noqa: E402

_spec = importlib.util.spec_from_file_location("karttaohjaus", os.path.join(LISAOSA, "karttaohjaus.py"))
ko = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ko)

E0, N0 = 25496000.0, 6672000.0
TALO = [(E0, N0), (E0 + 12, N0), (E0 + 12, N0 + 8), (E0, N0 + 8), (E0, N0)]   # vastapäivään
ALUE = (E0 - 5, N0 - 5, E0 + 17, N0 + 13)


def _tuonnit(polku):
    nimet = set()
    for solmu in ast.walk(ast.parse(open(polku, encoding="utf-8").read())):
        if isinstance(solmu, ast.Import):
            nimet |= {a.name.split(".")[0] for a in solmu.names}
        elif isinstance(solmu, ast.ImportFrom):
            nimet.add((solmu.module or "").split(".")[0] if not solmu.level else ".")
    return nimet


def test_ei_uusia_riippuvuuksia():
    # QGIS:n Pythonissa on numpy; muuta ei saa tarvita (map_walls.py on Pointlessin tiedosto sellaisenaan)
    assert _tuonnit(os.path.join(LISAOSA, "map_walls.py")) <= {"numpy"}
    assert _tuonnit(os.path.join(LISAOSA, "karttaohjaus.py")) <= {"hashlib", "importlib", "json", "os", "urllib", "numpy"}


def test_tiivisteskripti(tmp_path):
    skripti = os.path.join(HAKEMISTO, "qgis_plugin", "map_walls_tiiviste.py")
    tulos = subprocess.run([sys.executable, skripti], capture_output=True, text=True)
    assert tulos.returncode == 0 and ko.tiiviste() in tulos.stdout
    sama = subprocess.run([sys.executable, skripti, ko.MAP_WALLS], capture_output=True, text=True)
    assert sama.returncode == 0 and "sama" in sama.stdout
    muutettu = tmp_path / "map_walls.py"
    shutil.copy(ko.MAP_WALLS, muutettu)
    with open(muutettu, "a") as f:
        f.write("\n")
    eri = subprocess.run([sys.executable, skripti, str(muutettu)], capture_output=True, text=True)
    assert eri.returncode == 1 and "ERI" in eri.stdout


def test_ohjain_renkaat_kuten_pointless():
    reika = [(E0 + 4, N0 + 3), (E0 + 4, N0 + 5), (E0 + 6, N0 + 5), (E0 + 6, N0 + 3)]   # myötäpäivään, auki
    g = ko.ohjain([[TALO, reika]], ALUE)
    assert g == {"crs": "EPSG:3879", "box": list(ALUE), "rings": [[list(p) for p in TALO], [list(p) for p in reika + reika[:1]]]}
    # Shapefile-tyyli (ulkorengas myötäpäivään, reikä vastapäivään) -> sama suunta kuin Helsingin WFS:ssä
    g2 = ko.ohjain([[TALO[::-1], (reika + reika[:1])[::-1]]], ALUE, kulmat=True, syvennykset=True)
    assert [ko._ala(r) > 0 for r in g2["rings"]] == [True, False]
    assert g2["joinCorners"] is True and g2["keepRecesses"] is True
    assert "joinCorners" not in g and "keepRecesses" not in g
    # vajaa rengas jää pois; ei rakennuksia tai väärä alue = virhe
    assert len(ko.ohjain([[TALO], [[(E0, N0), (E0 + 1, N0)]]], ALUE)["rings"]) == 1
    kolmio = [(E0, N0), (E0 + 1, N0), (E0, N0 + 1)]
    assert ko.ohjain([[kolmio]], ALUE)["rings"] == [[list(p) for p in kolmio + kolmio[:1]]]
    with pytest.raises(ValueError):
        ko.ohjain([], ALUE)
    with pytest.raises(ValueError):
        ko.ohjain([[TALO]], (E0, N0, E0, N0 + 1))


def test_helsingin_rakennukset_geojsonina_kuten_pointless():
    url = ko.helsinki_wfs_url((25497680.181, 6673457.019, 25497798.149, 6673610.364), 2000)
    assert url.startswith(ko.HELSINKI_WFS + "?service=WFS&version=2.0.0&request=GetFeature&typeNames=avoindata")
    assert "outputFormat=application%2Fjson" in url and "sortBy=id&count=2000&startIndex=2000" in url
    assert "bbox=25497680.18%2C6673457.02%2C25497798.15%2C6673610.36%2CEPSG%3A3879" in url
    ulko = [[E0, N0], [E0 + 12, N0], [E0 + 12, N0 + 8], [E0, N0 + 8], [E0, N0]]
    reika = [[E0 + 4, N0 + 3], [E0 + 4, N0 + 5], [E0 + 6, N0 + 5], [E0 + 4, N0 + 3]]
    sivu = {"type": "FeatureCollection", "numberMatched": 3, "numberReturned": 3, "features": [
        {"geometry": {"type": "Polygon", "coordinates": [ulko, reika]}},
        {"geometry": {"type": "MultiPolygon", "coordinates": [[[[y, x] for x, y in ulko]], [[[1, 2]]]]}},  # N, E -> E, N
        {"geometry": {"type": "LineString", "coordinates": ulko}}]}
    rakennukset, palautettu, osumia = ko.geojson_rakennukset(json.dumps(sivu).encode())
    assert (palautettu, osumia) == (3, 3)
    assert rakennukset == [[[tuple(p) for p in ulko], [tuple(p) for p in reika]], [[tuple(p) for p in ulko]]]
    with pytest.raises(ValueError):
        ko.geojson_rakennukset(b'{"virhe": 1}')


def test_palat_ja_tasot():
    mitattu = sp.Segment(np.array([0.0, 0.0]), np.array([4.0, 0.0]), np.array([1.0, 0.0]), 0.0,
                         np.column_stack([np.r_[np.linspace(0, 1.5, 20), np.linspace(2.5, 4, 20)], np.zeros(40)]),
                         snapped=True)
    assert [(a.tolist(), b.tolist(), m, v) for a, b, m, v in ko.palat(sp, [mitattu])] == \
        [(a.tolist(), b.tolist(), m, v) for a, b, m, v in sp.measured_pieces([mitattu])]
    # karttasovittimen aukko: sen omat osat, vaikka pisteiden mukaan aukkoa ei olisi
    aukko = sp.Segment(np.array([0.0, 0.0]), np.array([4.0, 0.0]), np.array([1.0, 0.0]), 0.0,
                       np.column_stack([np.linspace(0, 4, 80), np.zeros(80)]), snapped=True,
                       info={"mapPieces": [{"a": [0, 0], "b": [1.8, 0], "measured": True, "snapped": True},
                                           {"a": [1.8, 0], "b": [2.2, 0], "measured": False, "snapped": True}]})
    palat = ko.palat(sp, [aukko])
    assert [(a.tolist(), b.tolist(), m, v) for a, b, m, v in palat] == \
        [([0.0, 0.0], [1.8, 0.0], True, True), ([1.8, 0.0], [2.2, 0.0], False, True)]
    assert [ko.taso(m, v) for _, _, m, v in palat] == ["SEINA", "PAATELTY"] and ko.taso(True, False) == "EPAVARMA"


def _talo_syvennyksella(rng):
    """12 x 8 m talo, eteläseinässä 2 m leveä ja 0,6 m syvä koko korkeuden syvennys (x 5–7)."""
    seinat = [_surface(rng, (12, 0), (12, 8), 0, 6), _surface(rng, (12, 8), (0, 8), 0, 6),
              _surface(rng, (0, 8), (0, 0), 0, 6),
              _surface(rng, (0, 0), (5, 0), 0, 6), _surface(rng, (7, 0), (12, 0), 0, 6),
              _surface(rng, (5, 0), (5, 0.6), 0, 6), _surface(rng, (5, 0.6), (7, 0.6), 0, 6),
              _surface(rng, (7, 0.6), (7, 0), 0, 6)]
    return np.vstack([_ground_ring(rng, (-4, -4), (16, 12), (0, 0), (12, 8))] + seinat)


@pytest.fixture(scope="module")
def syvennys():
    return _talo_syvennyksella(np.random.default_rng(5))


def _aja(xyz, rakennukset, **liput):
    return ko.seinat(sp, xyz, sp.WallOptions.for_cloud(xyz, "stonex"), ko.ohjain(rakennukset, ALUE, kulmat=True, **liput),
                     (E0, N0))


def _syvennyksessa(segs):
    return [s for s in segs if max(s.p0[1], s.p1[1]) > 0.3 and min(s.p0[1], s.p1[1]) < 1.0
            and 4.5 < min(s.p0[0], s.p1[0]) < 7.5]


def test_syvennys_suljetaan_oletuksena(syvennys):
    segs = _aja(syvennys, [[TALO]])
    assert not _syvennyksessa(segs), [(s.p0, s.p1) for s in _syvennyksessa(segs)]
    [julkisivu] = [s for s in segs if abs(s.p0[1]) < 0.05 and abs(s.p1[1]) < 0.05]
    assert julkisivu.length > 11.9
    tasot = [(ko.taso(m, v), round(float(np.linalg.norm(b - a)), 1)) for a, b, m, v in ko.palat(sp, [julkisivu])]
    assert tasot == [("SEINA", 5.0), ("PAATELTY", 2.0), ("SEINA", 5.0)]


def test_syvennys_sailyy_valittaessa(syvennys):
    segs = _aja(syvennys, [[TALO]], syvennykset=True)
    taka = [s for s in _syvennyksessa(segs) if abs(s.p0[1] - 0.6) < 0.05 and abs(s.p1[1] - 0.6) < 0.05]
    assert len(taka) == 1 and taka[0].length > 1.9
    assert all(ko.taso(m, v) == "SEINA" for s in segs for _, _, m, v in ko.palat(sp, [s]))


def test_renkaan_suunta_ei_muuta_tulosta(syvennys):
    a = _aja(syvennys, [[TALO]])
    b = _aja(syvennys, [[TALO[::-1]]])
    assert [(s.p0.tolist(), s.p1.tolist()) for s in a] == [(s.p0.tolist(), s.p1.tolist()) for s in b]


def test_moottori_palautuu_ennalleen(syvennys):
    otos, indeksit = sp.ground_sample, vars(sp.Ground)["_idx"]
    ennen = [(s.p0.tolist(), s.p1.tolist()) for s in sp.extract_walls(syvennys, sp.WallOptions.for_cloud(syvennys, "stonex"))]
    _aja(syvennys, [[TALO]])
    assert sp.ground_sample is otos and vars(sp.Ground)["_idx"] is indeksit
    with pytest.raises(ValueError):   # kartta ei osu pilveen: virhe, ja moottori silti ennallaan
        ko.seinat(sp, syvennys, sp.WallOptions.for_cloud(syvennys, "stonex"),
                  ko.ohjain([[[(x + 900, y + 900) for x, y in TALO]]], (E0 + 890, N0 + 890, E0 + 920, N0 + 920)),
                  (E0, N0))
    assert sp.ground_sample is otos and vars(sp.Ground)["_idx"] is indeksit
    jalkeen = [(s.p0.tolist(), s.p1.tolist()) for s in sp.extract_walls(syvennys, sp.WallOptions.for_cloud(syvennys, "stonex"))]
    assert jalkeen == ennen


def test_ilmakeilaus_ja_sisatila_eivat_kelpaa(syvennys):
    for opt in (sp.WallOptions.for_cloud(syvennys, "als"), sp.WallOptions.for_cloud(syvennys, "stonex", indoor=True)):
        with pytest.raises(ValueError):
            ko.seinat(sp, syvennys, opt, ko.ohjain([[TALO]], ALUE), (E0, N0))
