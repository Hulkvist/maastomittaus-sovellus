"""Kantakartan rakennukset seinälinjan vertailuun: QGIS:n rakennustasosta tai Helsingin
avoimesta WFS:stä. Palauttaa rakennukset samassa muodossa kuin sovellus
(hae_kiintopisteet.rakennusten_renkaat): [[ulkorengas, sisärenkaat...], ...], rengas = [(e, n), ...]."""

from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeatureRequest,
                       QgsPointXY, QgsRectangle, QgsVectorLayer)

GK25 = "EPSG:3879"
HELSINKI_WFS_URL = "https://kartta.hel.fi/ws/geoserver/avoindata/wfs"
HELSINKI_RAKENNUKSET_LAYER = "avoindata:Rakennukset_alue"
HELSINKI_BBOX_3067 = (370000, 6660000, 410000, 6690000)   # sama kuin hae_kiintopisteet.py


def _renkaat(geometria):
    """QgsGeometry (EPSG:3879) -> rakennukset renkaina; moniosaisen osat ovat omia rakennuksiaan."""
    if geometria.isEmpty():
        return []
    g = geometria
    g.convertToStraightSegment()   # kaarevat reunat murtoviivoiksi (muuttaa paikallaan)
    osat = g.asMultiPolygon() if g.isMultipart() else [g.asPolygon()]
    return [[[(p.x(), p.y()) for p in rengas] for rengas in osa] for osa in osat if osa]


TUNNISTEKENTAT = ("id", "vtj_prt", "rakennustunnus", "prt", "ratu", "fid", "gid", "objectid")


def _tunnistekentta(kentat):
    """Rakennustason tunnistekenttä (TUNNISTEKENTAT-järjestyksessä, kirjainkoosta riippumatta) tai None."""
    nimet = {kentat.at(i).name().lower(): kentat.at(i).name() for i in range(kentat.count())}
    return next((nimet[n] for n in TUNNISTEKENTAT if n in nimet), None)


def _arvo_tekstina(arvo):
    if arvo is None or str(arvo) in ("", "NULL"):
        return None
    if isinstance(arvo, float) and arvo.is_integer():
        arvo = int(arvo)
    return str(arvo)


def _rakennukset(lahde, lahde_crs, alue, transform_context, voimassa_kentta=None, tunnisteet=None):
    gk25 = QgsCoordinateReferenceSystem(GK25)
    alue_gk25 = QgsRectangle(*alue)
    lahteeseen = QgsCoordinateTransform(gk25, lahde_crs, transform_context)
    gk25een = QgsCoordinateTransform(lahde_crs, gk25, transform_context)
    pyynto = QgsFeatureRequest().setFilterRect(lahteeseen.transformBoundingBox(alue_gk25))
    kentta = _tunnistekentta(lahde.fields()) if tunnisteet is not None else None
    tulos = []
    for f in lahde.getFeatures(pyynto):
        if voimassa_kentta and f.fields().indexOf(voimassa_kentta) >= 0:
            tila = f[voimassa_kentta]
            if tila and str(tila) != "voimassa":
                continue
        g = f.geometry()
        if g is None or g.isEmpty():
            continue
        g.transform(gk25een)
        if not g.boundingBox().intersects(alue_gk25):
            continue
        osat = _renkaat(g)
        tulos.extend(osat)
        if tunnisteet is not None:
            # moniosaisen kohteen osat saavat saman tunnisteen; ilman kenttää None (juokseva numero myöhemmin)
            tunnisteet.extend([_arvo_tekstina(f[kentta]) if kentta else None] * len(osat))
    return tulos


def rakennukset_tasosta(lahde, alue, context, tunnisteet=None):
    """Rakennukset QGIS:n polygonitasosta (mikä tahansa koordinaatisto) alueelta (EPSG:3879). tunnisteet:
    lista, johon lisätään rakennusten tunnisteet (kenttä TUNNISTEKENTAT-listasta tai None)."""
    return _rakennukset(lahde, lahde.sourceCrs(), alue, context.transformContext(), tunnisteet=tunnisteet)


def on_helsingissa(alue, transform_context):
    """Onko alueen (EPSG:3879) keskipiste Helsingin kantakartan alueella."""
    muunnos = QgsCoordinateTransform(QgsCoordinateReferenceSystem(GK25), QgsCoordinateReferenceSystem("EPSG:3067"),
                                     transform_context)
    p = muunnos.transform(QgsPointXY((alue[0] + alue[2]) / 2, (alue[1] + alue[3]) / 2))
    x0, y0, x1, y1 = HELSINKI_BBOX_3067
    return x0 <= p.x() <= x1 and y0 <= p.y() <= y1


def hae_helsinki_geojson(alue, tunnisteet=None):
    """Helsingin kantakartan rakennukset alueelta (EPSG:3879) samalla GeoJSON-pyynnöllä kuin Pointless
    (karttaohjaus.helsinki_wfs_url), joten karttaohjaus saa samat renkaat kuin sovellus. Ei tila-suodatusta.
    tunnisteet: lista, johon lisätään rakennusten tunnisteet (WFS:n id)."""
    from qgis.core import QgsBlockingNetworkRequest
    from qgis.PyQt.QtCore import QUrl
    from qgis.PyQt.QtNetwork import QNetworkRequest

    from . import karttaohjaus as ko   # vain lisäosassa (Processing-skriptiversiossa ei karttaohjausta)

    rakennukset, alku = [], 0
    for _ in range(ko.WFS_SIVUJA):
        pyynto = QgsBlockingNetworkRequest()
        if pyynto.get(QNetworkRequest(QUrl(ko.helsinki_wfs_url(alue, alku))), True) != \
                QgsBlockingNetworkRequest.ErrorCode.NoError:
            raise RuntimeError(f"Helsingin kantakartan WFS-palveluun ei saatu yhteyttä ({pyynto.errorMessage()})")
        osat, palautettu, osumia = ko.geojson_rakennukset(bytes(pyynto.reply().content()), tunnisteet)
        rakennukset += osat
        alku += palautettu
        if palautettu < ko.WFS_SIVU or (osumia is not None and alku >= osumia):
            return rakennukset
    raise RuntimeError(f"Alueella on yli {ko.WFS_SIVU * ko.WFS_SIVUJA} rakennusta: rajaa pienempi alue.")


def hae_helsinki(alue, transform_context):
    """Helsingin kantakartan voimassa olevat rakennukset alueelta (WFS, QGIS:n oma yhteys)."""
    uri = (f"url='{HELSINKI_WFS_URL}' typename='{HELSINKI_RAKENNUKSET_LAYER}' version='2.0.0' "
           f"srsname='{GK25}' restrictToRequestBBOX='1'")
    taso = QgsVectorLayer(uri, "Helsingin rakennukset", "WFS")
    if not taso.isValid():
        raise RuntimeError("Helsingin kantakartan WFS-palveluun ei saatu yhteyttä")
    return _rakennukset(taso, taso.crs(), alue, transform_context, voimassa_kentta="tila")
