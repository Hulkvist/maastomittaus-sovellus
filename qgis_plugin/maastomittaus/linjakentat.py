"""Seinälinjatasojen lisäkentät: kantakarttavertailu (kk_*), linjan oma laatu (tuki_pros, pinta_max_cm,
maa_z_m) ja etumerkkien korjaus kantakartan avulla. Ei QGIS-riippuvuuksia (testataan ilman QGIS:ää);
seinat_pilvesta annetaan parametrina (sp).

Etumerkit: moottori päättelee seinän ulkopuolen linjojen muodosta (seinat_pilvesta.outward_normals:
poispäin ketjun painopisteestä). Karttaohjatussa ajossa yksittäin sovitetun linjan ulkopuoli on sen
suunnan mukainen, ja kantakartan sivuista aloitettu linja osoittaa sisään. Kun rakennukset ovat käytössä,
ulkopuoli otetaan kantakartan rakennuksesta (monikulmion ulkopuoli) ja moottorin kentät sokkeli, pinta ja
kallistus sekä julkisivun tarkistus käännetään tarvittaessa (korjaa_etumerkit). Ilman karttaa ne jäävät
moottorin arvauksen varaan."""

import contextlib
import math

import numpy as np

# Kantakarttavertailu. Haku 1 m: kantakartan sivu on yleensä muutaman sentin, enintään noin puolen metrin
# päässä julkisivusta (rappaus, sokkeli, räystäästä piirretty sivu), mutta 1 m:n päässä on jo toinen seinä
# (syvennyksen takaseinä, viereinen talo kapean raon takana). Suuntaraja 15° kuten karttasovittimessa
# (map_walls.py: kartan sivun ja linjan vastaavuus): vinompi sivu ei ole sama seinä.
HAKU_M = 1.0
KULMARAJA_ASTE = 15.0
NAYTEVALI_M = 0.25                # kuten julkisivun tarkistus (seinat_pilvesta.facade_check)
PAAN_VARA_M = 0.25                # näyte saa osua sivun jatkeelle näin kauas nurkasta (eri nurkkapiste)
SISAAN_M = 0.6                    # ulkopuoli monikulmiosta, kun samansuuntaista sivua ei ole lähellä
KIISTA_M = 0.05                   # yhtä lähellä vastakkainen sivu (yhteinen seinä): ulkopuoli ei kartasta
RUUTU_M = 20.0                    # sivujen hakuruudukko

# Tasojen lisäkentät tässä järjestyksessä (lisakentat palauttaa arvot samassa järjestyksessä); tyyppi
# "luku", "teksti" tai "kokonaisluku".
LISAKENTAT = (("kk_ero_ka_cm", "luku"), ("kk_ero_min_cm", "luku"), ("kk_ero_max_cm", "luku"),
              ("kk_kulma_aste", "luku"), ("kk_peitto_pros", "luku"), ("kk_rakennus", "teksti"),
              ("tuki_pros", "luku"), ("pinta_max_cm", "luku"), ("maa_z_m", "luku"), ("ylapinta", "kokonaisluku"))

ULOS = "ulos_info"                # Segment.info: (ulos x, ulos y, sokkeli, pinta, kallistus) wall_infon ajalta
JULKISIVU = "julkisivu"           # Segment.info: julkisivun tarkistuksen rivit [(matka, ero m)]
JULKISIVU_ULOS = "julkisivu_ulos"  # Segment.info: ulkopuoli, jonka mukaan rivien etumerkki on laskettu
_ARVOT = ("sokkeli", "pinta", "kallistus")


def _ala(rengas):
    x0, y0 = rengas[0]
    return sum((a[0] - x0) * (b[1] - y0) - (b[0] - x0) * (a[1] - y0) for a, b in zip(rengas, rengas[1:])) / 2


class Kantakartta:
    """Kantakartan rakennusten sivut ulkonormaaleineen paikallisissa koordinaateissa.

    rakennukset: [[ulkorengas, sisärenkaat...], ...], rengas = [(e, n), ...] (kuten karttaohjaus.ohjain).
    tunnisteet: rakennusten tunnisteet samassa järjestyksessä (None = juokseva numero 1, 2, ...).
    origo: (e0, n0), paikallinen = kartan koordinaatti - origo. Ulkonormaali osoittaa rakennuksen
    ulkopuolelle; sisärenkaan (sisäpiha) sivulla sisäpihaan."""

    def __init__(self, rakennukset, tunnisteet=None, origo=(0.0, 0.0)):
        o = np.asarray(origo, float)[:2]
        alut, loput, omistajat, laatikot = [], [], [], []
        self.tunnisteet = []
        for k, rakennus in enumerate(rakennukset):
            tunniste = None if tunnisteet is None or k >= len(tunnisteet) else tunnisteet[k]
            self.tunnisteet.append(str(k + 1) if tunniste in (None, "") else str(tunniste))
            karjet = []
            for j, rengas in enumerate(rakennus):
                r = [(float(e), float(n)) for e, n in rengas]
                if len(r) >= 2 and r[0] == r[-1]:
                    r = r[:-1]
                if len(r) < 3:
                    continue
                r.append(r[0])
                if (_ala(r) > 0) != (j == 0):           # ulkorengas vastapäivään, sisärengas myötäpäivään
                    r.reverse()
                p = np.asarray(r) - o
                alut.append(p[:-1])
                loput.append(p[1:])
                omistajat.append(np.full(len(p) - 1, k))
                karjet.append(p)
            if karjet:
                kaikki = np.vstack(karjet)
                laatikot.append((k, kaikki.min(0), kaikki.max(0)))
        self.a = np.vstack(alut) if alut else np.zeros((0, 2))
        b = np.vstack(loput) if loput else np.zeros((0, 2))
        self.omistaja = np.concatenate(omistajat) if omistajat else np.zeros(0, int)
        v = b - self.a
        self.pituus = np.linalg.norm(v, axis=1)
        pois = self.pituus < 1e-9
        self.d = v / np.where(pois, 1.0, self.pituus)[:, None]
        self.n = np.c_[self.d[:, 1], -self.d[:, 0]]       # oikealle = ulos (suunnat yhtenäistetty yllä)
        self.b = b
        self.laatikot = laatikot
        # Hakuruudukko: sivu ruutuihin, joihin sen laatikko (haun ja pään varan verran isompana) osuu
        vara = HAKU_M + PAAN_VARA_M
        self._ruudut = {}
        for i in np.flatnonzero(~pois):
            lo = np.floor((np.minimum(self.a[i], b[i]) - vara) / RUUTU_M).astype(int)
            hi = np.floor((np.maximum(self.a[i], b[i]) + vara) / RUUTU_M).astype(int)
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    self._ruudut.setdefault((x, y), []).append(i)

    def __len__(self):
        return len(self.tunnisteet)

    def _ehdokkaat(self, pisteet):
        lo = np.floor(pisteet.min(0) / RUUTU_M).astype(int)
        hi = np.floor(pisteet.max(0) / RUUTU_M).astype(int)
        out = set()
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                out.update(self._ruudut.get((x, y), ()))
        return np.array(sorted(out), dtype=int)

    def _naytteet(self, pisteet):
        """Murtoviivan näytteet NAYTEVALI_M välein (kohdat (k + 0,5) · L / n kuten facade_check): pisteet
        ja paikalliset suunnat."""
        p = np.asarray(pisteet, float)[:, :2]
        v = np.diff(p, axis=0)
        osa = np.linalg.norm(v, axis=1)
        L = float(osa.sum())
        if L < 1e-9:
            return np.zeros((0, 2)), np.zeros((0, 2))
        n = max(1, int(round(L / NAYTEVALI_M)))
        s = (np.arange(n) + 0.5) * L / n
        raja = np.cumsum(osa)
        k = np.minimum(np.searchsorted(raja, s, side="right"), len(osa) - 1)
        alku = raja[k] - osa[k]
        suunta = v[k] / np.maximum(osa[k], 1e-12)[:, None]
        return p[k] + suunta * (s - alku)[:, None], suunta

    def _osumat(self, xy, u, kiista=False):
        """Näytteille lähin samansuuntainen sivu: (sivun indeksi tai -1, etumerkillinen ero m, + = ulompana).
        kiista: lisäksi totuusarvot näytteille, joilla on yhtä lähellä (KIISTA_M) vastakkaiseen suuntaan
        osoittava sivu (kahden rakennuksen yhteinen seinä: ulkopuolta ei voi päätellä)."""
        sivu = np.full(len(xy), -1)
        ero = np.full(len(xy), np.nan)
        kiistassa = np.zeros(len(xy), bool)
        if not len(xy) or not len(self.a):
            return (sivu, ero, kiistassa) if kiista else (sivu, ero)
        e = self._ehdokkaat(xy)
        if not len(e):
            return (sivu, ero, kiistassa) if kiista else (sivu, ero)
        rel = xy[:, None, :] - self.a[e][None, :, :]                       # näyte x sivu x 2
        t = np.einsum("sek,ek->se", rel, self.d[e])
        d = np.einsum("sek,ek->se", rel, self.n[e])
        cos = np.abs(u @ self.d[e].T)
        ok = ((cos >= math.cos(math.radians(KULMARAJA_ASTE))) & (np.abs(d) <= HAKU_M)
              & (t >= -PAAN_VARA_M) & (t <= self.pituus[e][None, :] + PAAN_VARA_M))
        etaisyys = np.where(ok, np.abs(d), np.inf)
        rivit = np.arange(len(xy))
        paras = np.argmin(etaisyys, axis=1)
        loytyi = np.isfinite(etaisyys[rivit, paras])
        vastaan = (self.n[e] @ self.n[e].T)[paras] < 0                           # näyte x sivu
        lahella = etaisyys <= etaisyys[rivit, paras][:, None] + KIISTA_M
        kiistassa = loytyi & np.any(vastaan & lahella, axis=1)
        # Yhteisellä seinällä valitaan sen rakennuksen sivu, jonka sisällä näyte on (ero < 0): muuten
        # etumerkki ja rakennus vaihtelisivat näytteittäin sen mukaan, kumpi sivu on hiukan lähempänä.
        sisalta = np.where(lahella & (d < 0), etaisyys, np.inf)
        paras = np.where(kiistassa & np.isfinite(sisalta.min(axis=1)), np.argmin(sisalta, axis=1), paras)
        sivu[loytyi] = e[paras[loytyi]]
        ero[loytyi] = d[rivit, paras][loytyi]
        return (sivu, ero, kiistassa) if kiista else (sivu, ero)

    def vertaa(self, pisteet):
        """Linjan (murtoviiva, paikalliset koordinaatit) vertailu kantakarttaan: {"ka", "min", "max" (m, + =
        linja ulompana kuin kartan sivu), "kulma" (astetta, keskimäärin), "peitto" (0–1), "rakennus"}.
        Näyte NAYTEVALI_M välein; kullekin lähin kantakartan sivu, joka on enintään HAKU_M päässä
        kohtisuoraan, enintään KULMARAJA_ASTE vinossa ja jonka kohdalla (tai PAAN_VARA_M jatkeella) näyte on.
        Ilman osumia arvot ovat None ja peitto 0."""
        xy, u = self._naytteet(pisteet)
        tyhja = {"ka": None, "min": None, "max": None, "kulma": None, "peitto": 0.0 if len(xy) else None,
                 "rakennus": None}
        if not len(xy):
            return tyhja
        sivu, ero = self._osumat(xy, u)
        ok = sivu >= 0
        if not ok.any():
            return tyhja
        kulma = np.degrees(np.arccos(np.clip(np.abs(np.einsum("ij,ij->i", u[ok], self.d[sivu[ok]])), 0, 1)))
        omistajat = self.omistaja[sivu[ok]]
        arvot, maarat = np.unique(omistajat, return_counts=True)
        return {"ka": float(np.mean(ero[ok])), "min": float(np.min(ero[ok])), "max": float(np.max(ero[ok])),
                "kulma": float(np.mean(kulma)), "peitto": float(ok.mean()),
                "rakennus": self.tunnisteet[int(arvot[np.argmax(maarat)])]}

    def sisalla(self, xy):
        """Onko piste (n x 2) jonkin rakennuksen sisällä (parillisuussääntö rakennuksittain: sisäpiha on ulkona)."""
        xy = np.atleast_2d(np.asarray(xy, float))
        out = np.zeros(len(xy), bool)
        for k, lo, hi in self.laatikot:
            ehdolla = np.all((xy >= lo) & (xy <= hi), axis=1)
            if not ehdolla.any():
                continue
            sivut = np.flatnonzero(self.omistaja == k)
            a, b = self.a[sivut], self.b[sivut]
            for i in np.flatnonzero(ehdolla & ~out):
                x, y = xy[i]
                ylittaa = (a[:, 1] > y) != (b[:, 1] > y)
                with np.errstate(divide="ignore", invalid="ignore"):
                    xr = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
                out[i] = bool(np.count_nonzero(ylittaa & (x < xr)) % 2)
        return out

    def ulkonormaali(self, s):
        """Suoran linjan (Segment) ulkonormaali kantakartasta tai None: linjan näytteiden lähimpien
        samansuuntaisten sivujen ulkonormaalit äänestävät; jos sellaisia ei ole, ulkopuoli on se puoli,
        jolla SISAAN_M päässä linjan keskeltä ei ole rakennusta (ja toisella puolella on)."""
        if "kaari" in (s.info or {}) or s.length < 1e-6:
            return None
        n = np.asarray(s.normal, float)
        xy, u = self._naytteet(np.array([s.p0[:2], s.p1[:2]]))
        sivu, _, kiistassa = self._osumat(xy, u, kiista=True)
        ok = (sivu >= 0) & ~kiistassa
        aani = float(np.sum(np.sign(self.n[sivu[ok]] @ n))) if ok.any() else 0.0
        if aani:
            return n if aani > 0 else -n
        keski = (np.asarray(s.p0[:2], float) + np.asarray(s.p1[:2], float)) / 2
        plus, miinus = self.sisalla(np.array([keski + SISAAN_M * n, keski - SISAAN_M * n]))
        if plus != miinus:
            return -n if plus else n
        return None


class _Kirjaus:
    def __init__(self):
        self.viimeisin = (None, None)
        self.tiedot = {}                  # id(info) -> (info, ulos): uusin wall_info samalle sanakirjalle

    def normaalit(self, segs):
        """Ulkonormaalit, joita moottori käytti viimeksi tälle listalle (outward_normals), tai None."""
        lista, n = self.viimeisin
        return n if lista is segs else None

    def merkitse(self, segs):
        """Lopullisille linjoille kenttä info[ULOS]: wall_infon käyttämä ulkopuoli ja silloiset arvot.
        Uusin wall_info samalle info-sanakirjalle voittaa (map_walls palauttaa vanhat lisätiedot päivityksen
        jälkeen); kopioitu sanakirja säilyttää merkintänsä, jos arvot ovat yhä samat. Muuten merkintä poistuu."""
        for s in segs:
            info = s.info
            if info is None:
                continue
            uusin = self.tiedot.get(id(info))
            if uusin is not None and uusin[0] is info:
                info[ULOS] = uusin[1]
            elif ULOS in info and tuple(info[ULOS][2:]) != tuple(info.get(k) for k in _ARVOT):
                del info[ULOS]


@contextlib.contextmanager
def kirjaa_ulkopuoli(sp):
    """Kirjaa moottorin käyttämän ulkopuolen: seinat_pilvesta.wall_info merkitsee linjoille info[ULOS] ja
    outward_normalsin viimeisin tulos jää talteen (julkisivun tarkistus). Ei muuta tulosta. Moduuli
    palautetaan ennalleen myös virheessä."""
    kirjaus = _Kirjaus()
    wall_info, outward = sp.wall_info, sp.outward_normals

    def outward_normals(segments, *a, **k):
        n = outward(segments, *a, **k)
        kirjaus.viimeisin = (segments, n)
        return n

    def wall_info_kirjaten(segs, *a, **k):
        wall_info(segs, *a, **k)
        n = kirjaus.normaalit(segs)
        if n is None:
            return
        for s, nn in zip(segs, n):
            if not s.info or "pinta" not in s.info:
                continue
            ulos = s.normal if s.normal @ nn >= 0 else -s.normal
            merkinta = (float(ulos[0]), float(ulos[1])) + tuple(s.info.get(k) for k in _ARVOT)
            s.info[ULOS] = merkinta
            kirjaus.tiedot[id(s.info)] = (s.info, merkinta)

    sp.wall_info, sp.outward_normals = wall_info_kirjaten, outward_normals
    try:
        yield kirjaus
    finally:
        sp.wall_info, sp.outward_normals = wall_info, outward


def julkisivun_tarkistus(sp, xyz, segs, opt):
    """seinat_pilvesta.facade_check ja sen käyttämä ulkopuoli linjoille: info[JULKISIVU] = rivit,
    info[JULKISIVU_ULOS] = ulkonormaali. Palauttaa rivit (kuten facade_check)."""
    with kirjaa_ulkopuoli(sp) as kirjaus:
        rivit = sp.facade_check(xyz, segs, opt)
        n = kirjaus.normaalit(segs)
    for s, r, nn in zip(segs, rivit, n if n is not None else [None] * len(segs)):
        if s.info is None:
            s.info = {}
        s.info[JULKISIVU] = r
        if nn is not None and "kaari" not in s.info:
            ulos = s.normal if s.normal @ nn >= 0 else -s.normal
            s.info[JULKISIVU_ULOS] = (float(ulos[0]), float(ulos[1]))
    return rivit


def korjaa_etumerkit(segs, kartta):
    """Kääntää moottorin etumerkilliset arvot (sokkeli, pinta, kallistus; julkisivun tarkistuksen rivit
    info[JULKISIVU]), kun moottorin ulkopuoli on kantakartan rakennuksen sisäpuoli. Palauttaa tilaston:
    linjat (suorat, joilla on moottorin arvoja), kartasta (ulkopuoli kartasta), tiedot_kaannetty,
    tiedot_ei_merkintaa, julkisivu (rivejä ja ulkopuoli), julkisivu_kaannetty."""
    tilasto = dict.fromkeys(("linjat", "kartasta", "tiedot_kaannetty", "tiedot_ei_merkintaa", "julkisivu",
                             "julkisivu_kaannetty"), 0)
    for s in segs:
        info = s.info or {}
        if "kaari" in info or ("pinta" not in info and JULKISIVU_ULOS not in info):
            continue
        tilasto["linjat"] += 1
        ulos = kartta.ulkonormaali(s)
        if ulos is None:
            continue
        tilasto["kartasta"] += 1
        if "pinta" in info:
            if ULOS not in info:
                tilasto["tiedot_ei_merkintaa"] += 1
            elif np.dot(info[ULOS][:2], ulos) < 0:
                for k in _ARVOT:
                    if info.get(k) is not None:
                        info[k] = -info[k]
                info[ULOS] = (float(ulos[0]), float(ulos[1])) + tuple(info.get(k) for k in _ARVOT)
                tilasto["tiedot_kaannetty"] += 1
        if JULKISIVU_ULOS in info and JULKISIVU in info:
            tilasto["julkisivu"] += 1
            if np.dot(info[JULKISIVU_ULOS], ulos) < 0:
                r = np.array(info[JULKISIVU], dtype=float, copy=True)
                if len(r):
                    r[:, 1] = -r[:, 1]
                info[JULKISIVU] = r
                info[JULKISIVU_ULOS] = (float(ulos[0]), float(ulos[1]))
                tilasto["julkisivu_kaannetty"] += 1
    return tilasto


def laatu(s, a, b):
    """Palan a–b (linjan s osa) laatu julkisivun tarkistuksesta (info[JULKISIVU]): (tuki 0–1 tai None,
    suurin itseisarvoltaan oleva ero m etumerkkeineen tai None). Tuki = osuus palan näytteistä (25 cm
    välein), joilta julkisivu löytyi."""
    rivit = (s.info or {}).get(JULKISIVU)
    if rivit is None or not len(rivit):
        return None, None
    r = np.asarray(rivit, float)
    p0, d = np.asarray(s.p0, float)[:2], np.asarray(s.direction, float)[:2]
    ta, tb = sorted((float((np.asarray(a, float)[:2] - p0) @ d), float((np.asarray(b, float)[:2] - p0) @ d)))
    sel = (r[:, 0] >= ta) & (r[:, 0] < tb)
    if not sel.any():
        return None, None
    ero = r[sel, 1]
    loytyi = ~np.isnan(ero)
    if not loytyi.any():
        return 0.0, None
    e = ero[loytyi]
    return float(loytyi.mean()), float(e[np.argmax(np.abs(e))])


def _cm(arvo_m):
    return None if arvo_m is None else round(float(arvo_m) * 100, 1)


def _pros(osuus):
    return None if osuus is None else round(float(osuus) * 100, 1)


def lisakentat(s, pisteet, kartta=None, maa_z=None, pala=None):
    """Lisäkenttien arvot (LISAKENTAT-järjestyksessä) linjan s palalle.

    pisteet: palan murtoviiva paikallisissa koordinaateissa (suora pala: [a, b]; kaari: kaaren pisteet).
    kartta: Kantakartta tai None (kk-kentät NULL). maa_z: maanpinta palan keskellä tai None.
    pala: (a, b) julkisivun tarkistuksen rajaukseen (None = ei laatua, esim. kaari)."""
    kk = kartta.vertaa(pisteet) if kartta is not None else None
    if kk is None:
        kk_arvot = [None] * 6
    else:
        kk_arvot = [_cm(kk["ka"]), _cm(kk["min"]), _cm(kk["max"]),
                    None if kk["kulma"] is None else round(kk["kulma"], 1), _pros(kk["peitto"]), kk["rakennus"]]
    tuki, pinta = laatu(s, *pala) if pala is not None else (None, None)
    return kk_arvot + [_pros(tuki), _cm(pinta), None if maa_z is None else round(float(maa_z), 2), None]


def keskikohta(pisteet):
    """Murtoviivan keskikohta (puolet pituudesta)."""
    p = np.asarray(pisteet, float)[:, :2]
    osa = np.linalg.norm(np.diff(p, axis=0), axis=1)
    L = float(osa.sum())
    if L < 1e-12:
        return p[0]
    raja = np.cumsum(osa)
    k = min(int(np.searchsorted(raja, L / 2)), len(osa) - 1)
    t = (L / 2 - (raja[k] - osa[k])) / max(osa[k], 1e-12)
    return p[k] + t * (p[k + 1] - p[k])


def tilasto_teksti(tilasto):
    """Lokirivi korjaa_etumerkit-tilastosta."""
    return (f"Etumerkit kantakartasta: ulkopuoli {tilasto['kartasta']}/{tilasto['linjat']} linjalle; "
            f"sokkeli, pinta ja kallistus käännetty {tilasto['tiedot_kaannetty']} linjalla, julkisivun "
            f"tarkistus {tilasto['julkisivu_kaannetty']}/{tilasto['julkisivu']} linjalla.")
