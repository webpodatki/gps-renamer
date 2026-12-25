"""16.0: projekt QGIS (.qgz) obok pliku GPS_Renamer_QGIS.gpkg.

Projekt zawiera warstwy danych z GeoPackage (zdjecia, obiekty, trasy — ze stylem programu) oraz grupę „Podkłady”:
OSM, ortofotomapa Geoportalu standardowa i wysokiej rozdzielczości, działki (KIEG), mapa hydrograficzna (wody),
lasy (Bank Danych o Lasach). Włączone są tylko OSM i ortofotomapa standardowa. Układ projektu = układ pliku GPKG.
Projekt powstaje tylko wtedy, gdy go nie ma (zmiany zrobione w QGIS zostają), chyba że force=True.
"""
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

PROJECT_NAME = "GPS_Renamer_QGIS.qgz"

# (id, nazwa w QGIS, adres WMS, warstwy, format, włączona) — nazwy warstw sprawdzone w GetCapabilities 2026-12-20;
# usługi Geoportalu HighResolution i HYDRO podają tylko EPSG:2180, więc wszystkie podkłady WMS są w 2180
# (QGIS przelicza je w locie do układu projektu).
WMS_LAYERS = [
    ("orto_std", "Ortofotomapa standardowa (Geoportal, cała Polska)",
     "https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution", ["Raster"], "image/jpeg", True),
    ("orto_hr", "Ortofotomapa wysokiej rozdzielczości (Geoportal, część kraju)",
     "https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/HighResolution", ["Raster"], "image/jpeg", False),
    ("dzialki", "Działki ewidencyjne (KIEG)",
     "https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaEwidencjiGruntow", ["dzialki", "numery_dzialek"],
     "image/png", False),
    ("wody", "Wody — mapa hydrograficzna (Geoportal)",
     "https://mapy.geoportal.gov.pl/wss/service/img/guest/HYDRO/MapServer/WMSServer", ["Raster"], "image/png", False),
    # 16.0: dodatkowe, wyłączone na start
    ("topo", "Mapa topograficzna (Geoportal)",
     "https://mapy.geoportal.gov.pl/wss/service/img/guest/TOPO/MapServer/WMSServer", ["Raster"], "image/png", False),
    ("budynki", "Budynki z ewidencji (KIEG)",
     "https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaEwidencjiGruntow", ["budynki"], "image/png", False),
    ("adresy", "Punkty adresowe i ulice (PRG)",
     "https://mapy.geoportal.gov.pl/wss/ext/KrajowaIntegracjaNumeracjiAdresowej", ["A07_Punkty_adresowe", "A08_Ulice"],
     "image/png", False),
    ("lasy", "Lasy — oddziały (Bank Danych o Lasach)",
     "https://mapserver.bdl.lasy.gov.pl/ArcGIS/services/WMS_BDL/mapserver/WMSServer",
     ["0", "1", "2", "3", "4", "5"], "image/png", False),
]
OSM = ("osm", "OpenStreetMap", "https://tile.openstreetmap.org/{z}/{x}/{y}.png", True)
DATA_LAYERS = [("wydarzenia", "Wydarzenia (notatki)", "Point"), ("postoje", "Postoje na trasie", "Point"),
               ("dziury_w_sladzie", "Dziury w śladzie", "Line"), ("kontrola_obchodu", "Kontrola obchodu — bez zdjęcia", "Point"), ("zdjecia", "Zdjęcia", "Point"), ("obiekty", "Obiekty z listy", "Point"), ("trasy", "Trasy", "Line")]


def project_path(gpkg_path):
    return Path(gpkg_path).with_name(PROJECT_NAME)


def wms_source(url, layers, fmt, crs="EPSG:2180"):
    parts = ["contextualWMSLegend=0", f"crs={crs}", "dpiMode=7", "featureCount=10", f"format={fmt}"]
    parts += [f"layers={name}" for name in layers] + ["styles=" for _ in layers]
    if fmt == "image/png":
        parts.append("transparent=true")
    return "&".join(parts + [f"url={url}"])


def xyz_source(url, zmax=19):
    return f"type=xyz&url={quote(url, safe=':/')}&zmax={zmax}&zmin=0"


SRS_3857 = ("<spatialrefsys><proj4>+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m "
            "+nadgrids=@null +wktext +no_defs</proj4><authid>EPSG:3857</authid>"
            "<description>WGS 84 / Pseudo-Mercator</description></spatialrefsys>")


def _srs_xml(code):
    import geopackage
    if int(code) == 3857:
        return SRS_3857
    name, wkt = geopackage.srs_definition(code)
    return (f"<spatialrefsys><wkt>{escape(wkt)}</wkt><authid>EPSG:{code}</authid>"
            f"<description>{escape(name)}</description></spatialrefsys>")


def _style_children(qml):
    """Elementy stylu (renderer, formularz, dymek) z dokumentu QML — wklejane do warstwy projektu."""
    if not qml:
        return ""
    text = qml.split("\n", 1)[1] if qml.startswith("<!DOCTYPE") else qml
    root = ET.fromstring(text)
    return "".join(ET.tostring(child, encoding="unicode") for child in root)


def build(gpkg_name, srs, extent=None, layers=("zdjecia", "obiekty"), styles=None):
    """Treść pliku .qgs (XML). gpkg_name — nazwa pliku GPKG obok projektu (ścieżka względna);
    extent — (xmin, ymin, xmax, ymax) w układzie srs; layers — warstwy obecne w pliku GPKG."""
    styles = styles or {}
    srs_xml = _srs_xml(srs)
    srs_2180 = _srs_xml(2180) if int(srs) != 2180 else srs_xml
    tree, maplayers, order = [], [], []

    def tree_layer(layer_id, name, source, provider, checked):
        state = "Qt::Checked" if checked else "Qt::Unchecked"
        return (f'<layer-tree-layer id="{layer_id}" name="{escape(name)}" source="{escape(source)}" '
                f'providerKey="{provider}" checked="{state}" expanded="0"><customproperties/></layer-tree-layer>')

    for table, title, geometry in DATA_LAYERS:
        if table not in layers:
            continue
        layer_id = f"gpsr_{table}"
        source = f"./{gpkg_name}|layername={table}"
        tree.append(tree_layer(layer_id, title, source, "ogr", True))
        order.append(layer_id)
        maplayers.append(
            f'<maplayer type="vector" geometry="{geometry}" hasScaleBasedVisibilityFlag="0">'
            f"<id>{layer_id}</id><datasource>{escape(source)}</datasource><layername>{escape(title)}</layername>"
            f"<srs>{srs_xml}</srs><provider encoding=\"UTF-8\">ogr</provider>{_style_children(styles.get(table))}"
            "</maplayer>")
    base = []
    for layer_id, title, url, names, fmt, checked in WMS_LAYERS:
        source = wms_source(url, names, fmt)
        base.append((f"gpsr_{layer_id}", title, source, checked, srs_2180))
    osm_id, osm_title, osm_url, osm_on = OSM
    base.append((f"gpsr_{osm_id}", osm_title, xyz_source(osm_url), osm_on, SRS_3857))
    group = []
    for layer_id, title, source, checked, layer_srs in base:
        group.append(tree_layer(layer_id, title, source, "wms", checked))
        order.append(layer_id)
        maplayers.append(
            f'<maplayer type="raster" hasScaleBasedVisibilityFlag="0"><id>{layer_id}</id>'
            f"<datasource>{escape(source)}</datasource><layername>{escape(title)}</layername>"
            f"<srs>{layer_srs}</srs><provider>wms</provider></maplayer>")
    tree.append('<layer-tree-group name="Podkłady" checked="Qt::Checked" expanded="1"><customproperties/>'
                + "".join(group) + "</layer-tree-group>")
    extent_xml = ""
    if extent and None not in extent:
        xmin, ymin, xmax, ymax = extent
        pad = max(200.0, (xmax - xmin) * 0.1, (ymax - ymin) * 0.1)
        extent_xml = (f"<extent><xmin>{xmin - pad}</xmin><ymin>{ymin - pad}</ymin><xmax>{xmax + pad}</xmax>"
                      f"<ymax>{ymax + pad}</ymax></extent>")
    return ('<!DOCTYPE qgis PUBLIC \'http://mrcc.com/qgis.dtd\' \'SYSTEM\'>\n'
            '<qgis projectname="GPS Renamer" version="3.34.0-Prizren">'
            '<homePath path=""/><title>GPS Renamer</title>'
            f"<projectCrs>{srs_xml}</projectCrs>"
            '<layer-tree-group><customproperties/>' + "".join(tree)
            + "<custom-order enabled=\"0\">" + "".join(f"<item>{i}</item>" for i in order) + "</custom-order>"
            "</layer-tree-group>"
            f'<mapcanvas name="theMapCanvas" annotationsVisible="1"><units>meters</units>{extent_xml}'
            f"<rotation>0</rotation><destinationsrs>{srs_xml}</destinationsrs><rendermaptile>0</rendermaptile>"
            "</mapcanvas>"
            "<projectlayers>" + "".join(maplayers) + "</projectlayers>"
            "<properties><Paths><Absolute type=\"bool\">false</Absolute></Paths></properties>"
            "</qgis>")


def gpkg_layers(gpkg_path):
    """(warstwy, zasięg) z tabeli gpkg_contents pliku GPKG."""
    import sqlite3
    from contextlib import closing
    import geopackage
    with closing(sqlite3.connect(geopackage._readonly_uri(gpkg_path), uri=True)) as db:
        rows = db.execute("SELECT table_name, min_x, min_y, max_x, max_y FROM gpkg_contents").fetchall()
    boxes = [row[1:] for row in rows if None not in row[1:]]
    extent = ((min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
              if boxes else None)
    return [row[0] for row in rows], extent


def write(gpkg_path, srs, force=False):
    """Zapisuje projekt .qgz obok GPKG, gdy go nie ma (albo force=True). Zwraca ścieżkę albo None (już był)."""
    import geopackage
    path = project_path(gpkg_path)
    if path.exists() and not force:
        return None
    layers, extent = gpkg_layers(gpkg_path)
    styles = {"zdjecia": geopackage.PHOTO_QML, "obiekty": geopackage.OBJECT_QML, "trasy": geopackage.TRACK_QML,
              "kontrola_obchodu": geopackage.WALK_QML, "wydarzenia": geopackage.EVENT_QML,
              "postoje": geopackage.STOP_QML, "dziury_w_sladzie": geopackage.GAP_QML}
    text = build(Path(gpkg_path).name, srs, extent, layers, styles)
    temporary = path.with_name(path.name + ".tmp")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(path.stem + ".qgs", text)
    temporary.replace(path)
    return path
