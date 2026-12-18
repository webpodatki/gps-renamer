# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.0: GeoPackage dla QGIS — zapis wyników i odczyt listy obiektów.

Zapis (bez GDAL, samym sqlite3): plik .gpkg w układzie EPSG:2180 z warstwami
- „zdjecia” — punkt zdjęcia, kierunek, nazwa i pełna ścieżka pliku (w QGIS: załącznik z podglądem),
  adres, fid obiektu, typ obiektu, stan, data, aparat, notatka;
- „obiekty” — obiekty z listy (budynki, słupy, szafki…) ze stanem dokumentacji i liczbą zdjęć.
Każda warstwa ma domyślny styl QGIS (tabela layer_styles): strzałka w kierunku zdjęcia, kolory stanów.

Odczyt: dowolna warstwa punktów lub poligonów z pliku .gpkg jako tabela listy obiektów
(kolumny atrybutów + lat/lon środka obiektu w WGS84)."""
import math
import os
import sqlite3
import struct
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SRS_PL1992 = 2180
STATE_COLORS = {"zatwierdzony": "26,127,55", "zapisane": "130,80,223", "udokumentowany": "130,80,223",
                "czeka na zapis": "191,135,0", "brak zdjęcia": "207,34,46", "wybrany": "31,111,235"}
PHOTO_FIELDS = [("nazwa", "TEXT"), ("sciezka", "TEXT"), ("data", "TEXT"), ("godzina", "TEXT"),
                ("aparat", "TEXT"), ("kierunek", "REAL"), ("miejscowosc", "TEXT"), ("ulica", "TEXT"),
                ("numer", "TEXT"), ("fid_obiektu", "TEXT"), ("typ", "TEXT"), ("stan", "TEXT"), ("notatka", "TEXT"),
                # 15.0: działka i las w osobnych kolumnach (z ULDK GUGiK i Banku Danych o Lasach)
                ("dzialka_id", "TEXT"), ("dzialka_nr", "TEXT"), ("obreb", "TEXT"), ("gmina", "TEXT"),
                ("las_adres", "TEXT"), ("nadlesnictwo", "TEXT"), ("lesnictwo", "TEXT"), ("oddzial", "TEXT"),
                ("obszar", "TEXT")]
OBJECT_FIELDS = [("fid_obiektu", "TEXT"), ("typ", "TEXT"), ("miejscowosc", "TEXT"), ("ulica", "TEXT"),
                 ("numer", "TEXT"), ("stan", "TEXT"), ("liczba_zdjec", "INTEGER"), ("data_zdjec", "TEXT"),
                 ("notatka", "TEXT")]
PL1992_WKT = ('PROJCS["ETRF2000-PL / CS92",GEOGCS["ETRF2000-PL",DATUM["ETRF2000_Poland",SPHEROID["GRS 1980",'
              '6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
              'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",19],'
              'PARAMETER["scale_factor",0.9993],PARAMETER["false_easting",500000],PARAMETER["false_northing",-5300000],'
              'UNIT["metre",1],AUTHORITY["EPSG","2180"]]')


def _readonly_uri(path):
    """URI SQLite tylko do odczytu; znaki #, ?, %, spacje w ścieżce są kodowane."""
    from urllib.parse import quote
    return "file:" + quote(Path(path).resolve().as_posix(), safe="/:") + "?mode=ro"


# --------------------------------------------------------------------------- współrzędne
def to_pl1992(lat, lon):
    try:
        from pyproj import Transformer
        return Transformer.from_crs(4326, 2180, always_xy=True).transform(lon, lat)
    except Exception:
        from app_core import _pl1992
        return _pl1992(lat, lon)


def to_wgs84(x, y, srs_id):
    """(lat, lon) z układu warstwy. 4326 bez przeliczeń; inne przez pyproj."""
    if srs_id in (4326, 4258, 0, -1, None):
        return y, x
    from pyproj import Transformer
    lon, lat = Transformer.from_crs(srs_id, 4326, always_xy=True).transform(x, y)
    return lat, lon


# --------------------------------------------------------------------------- geometria GPKG
def point_blob(x, y, srs_id=SRS_PL1992):
    """Nagłówek GeoPackage (bez obwiedni, little-endian) + WKB punktu."""
    return b"GP" + bytes([0, 0b00000001]) + struct.pack("<i", srs_id) + struct.pack("<BIdd", 1, 1, x, y)


def _wkb_points(data, offset=0):
    """Wszystkie punkty (x, y) z WKB dowolnego typu; zwraca (punkty, nowy offset)."""
    order = "<" if data[offset] == 1 else ">"
    kind = struct.unpack_from(order + "I", data, offset + 1)[0]
    offset += 5
    has_z = kind > 1000 and (kind // 1000) in (1, 3) or bool(kind & 0x80000000)
    has_m = kind > 1000 and (kind // 1000) in (2, 3) or bool(kind & 0x40000000)
    base = (kind & 0x0FFFFFFF) % 1000
    step = 16 + 8 * (has_z + has_m)
    points = []
    if base == 1:
        points.append(struct.unpack_from(order + "dd", data, offset))
        offset += step
    elif base == 2:
        count = struct.unpack_from(order + "I", data, offset)[0]
        offset += 4
        for _ in range(count):
            points.append(struct.unpack_from(order + "dd", data, offset))
            offset += step
    elif base == 3:
        rings = struct.unpack_from(order + "I", data, offset)[0]
        offset += 4
        for ring in range(rings):
            count = struct.unpack_from(order + "I", data, offset)[0]
            offset += 4
            for _ in range(count):
                if ring == 0:
                    points.append(struct.unpack_from(order + "dd", data, offset))
                offset += step
    elif base in (4, 5, 6, 7):
        count = struct.unpack_from(order + "I", data, offset)[0]
        offset += 4
        for _ in range(count):
            inner, offset = _wkb_points(data, offset)
            points.extend(inner)
    else:
        raise ValueError(f"Nieobsługiwany typ geometrii WKB: {kind}")
    return points, offset


def blob_center(blob):
    """Środek geometrii z bloba GeoPackage: (x, y, srs_id) albo None."""
    if not blob or bytes(blob[:2]) != b"GP":
        return None
    blob = bytes(blob)
    flags = blob[3]
    order = "<" if flags & 1 else ">"
    srs_id = struct.unpack_from(order + "i", blob, 4)[0]
    envelope = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}.get((flags >> 1) & 0b111, 0)
    if flags & 0b10000:  # pusta geometria
        return None
    points, _ = _wkb_points(blob, 8 + envelope)
    if not points:
        return None
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    if len(points) == 1:
        return xs[0], ys[0], srs_id
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, srs_id


# --------------------------------------------------------------------------- odczyt listy obiektów
def feature_tables(path):
    with closing(sqlite3.connect(_readonly_uri(path), uri=True)) as db:
        return [row[0] for row in db.execute(
            "SELECT table_name FROM gpkg_contents WHERE data_type='features' ORDER BY table_name")]


def read_table(path, layer=None):
    """Warstwa GeoPackage jako (nagłówki, wiersze) — jak Excel listy; na końcu kolumny „lat” i „lon”.
    Bez wskazania warstwy: „obiekty”, jeśli jest, inaczej warstwa z największą liczbą obiektów."""
    with closing(sqlite3.connect(_readonly_uri(path), uri=True)) as db:
        layers = {row[0]: row[1] for row in db.execute(
            "SELECT c.table_name, g.column_name FROM gpkg_contents c JOIN gpkg_geometry_columns g "
            "ON g.table_name = c.table_name WHERE c.data_type = 'features'")}
        if not layers:
            raise ValueError("Plik GeoPackage nie ma warstwy z obiektami.")
        if layer is None:
            if "obiekty" in layers:
                layer = "obiekty"
            else:
                layer = max(layers, key=lambda name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0])
        geometry = layers[layer]
        cursor = db.execute(f'SELECT * FROM "{layer}"')
        names = [item[0] for item in cursor.description]
        index = names.index(geometry)
        headers = [name for i, name in enumerate(names) if i != index]
        if "fid" in headers and "fid_obiektu" in headers:
            headers[headers.index("fid")] = "gpkg_fid"  # własny fid obiektu ma pierwszeństwo przed numerem wiersza
        rows = []
        for row in cursor:
            center = blob_center(row[index])
            lat = lon = None
            if center:
                lat, lon = to_wgs84(*center)
            rows.append([value for i, value in enumerate(row) if i != index] + [lat, lon])
    return headers + ["lat", "lon"], rows


# --------------------------------------------------------------------------- zapis
def _create(db):
    db.executescript("""
        PRAGMA application_id = 1196444487;
        PRAGMA user_version = 10300;
        CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY,
            organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL, definition TEXT NOT NULL,
            description TEXT);
        CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL,
            identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change DATETIME NOT NULL,
            min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE, srs_id INTEGER);
        CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL,
            geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL, m TINYINT NOT NULL,
            CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name));
        CREATE TABLE layer_styles (id INTEGER PRIMARY KEY AUTOINCREMENT, f_table_catalog TEXT,
            f_table_schema TEXT, f_table_name TEXT, f_geometry_column TEXT, styleName TEXT, styleQML TEXT,
            styleSLD TEXT, useAsDefault BOOLEAN, description TEXT, owner TEXT, ui TEXT, update_time DATETIME);
    """)
    db.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?, ?, ?, ?, ?, ?)", [
        ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", ""),
        ("Undefined geographic SRS", 0, "NONE", 0, "undefined", ""),
        ("WGS 84 geodetic", 4326, "EPSG", 4326, 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,'
         '298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4326"]]', ""),
        ("ETRF2000-PL / CS92", SRS_PL1992, "EPSG", 2180, PL1992_WKT, "Układ PL-1992"),
    ])


def _layer(db, name, title, fields, features, qml, now):
    columns = ", ".join(f'"{field}" {kind}' for field, kind in fields)
    db.execute(f'CREATE TABLE "{name}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom POINT, {columns})')
    xs, ys = [], []
    for x, y, values in features:
        xs.append(x)
        ys.append(y)
        db.execute(f'INSERT INTO "{name}" (geom, {", ".join(chr(34) + f + chr(34) for f, _ in fields)}) '
                   f'VALUES (?, {", ".join("?" for _ in fields)})',
                   [point_blob(x, y), *[values.get(field) for field, _ in fields]])
    bounds = (min(xs), min(ys), max(xs), max(ys)) if xs else (None, None, None, None)
    db.execute("INSERT INTO gpkg_contents VALUES (?, 'features', ?, ?, ?, ?, ?, ?, ?, ?)",
               (name, title, title, now, *bounds, SRS_PL1992))
    db.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', 'POINT', ?, 0, 0)", (name, SRS_PL1992))
    db.execute("INSERT INTO layer_styles (f_table_catalog, f_table_schema, f_table_name, f_geometry_column, "
               "styleName, styleQML, styleSLD, useAsDefault, description, owner, ui, update_time) "
               "VALUES ('', '', ?, 'geom', ?, ?, '', 1, 'GPS Renamer', '', '', ?)", (name, name, qml, now))


def write(path, photos, objects=()):
    """photos / objects: listy słowników z kluczami lat, lon i polami jak w PHOTO_FIELDS / OBJECT_FIELDS.
    Plik jest zapisywany od nowa (atomowo: plik tymczasowy, potem podmiana). Zwraca ścieżkę."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    handle, temporary = tempfile.mkstemp(prefix=".gpkg_", suffix=".tmp", dir=path.parent)
    os.close(handle)
    os.unlink(temporary)
    try:
        with closing(sqlite3.connect(temporary)) as db:
            _create(db)

            def features(items):
                out = []
                for item in items:
                    if item.get("lat") is None or item.get("lon") is None:
                        continue
                    x, y = to_pl1992(float(item["lat"]), float(item["lon"]))
                    out.append((x, y, item))
                return out
            _layer(db, "zdjecia", "Zdjęcia (GPS Renamer)", PHOTO_FIELDS, features(photos), PHOTO_QML, now)
            _layer(db, "obiekty", "Obiekty z listy (GPS Renamer)", OBJECT_FIELDS, features(objects), OBJECT_QML, now)
            db.commit()
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path


# --------------------------------------------------------------------------- style QGIS
def _marker(name, shape, color, size, rotate_field=None):
    rotation = ""
    if rotate_field:
        rotation = ('<data_defined_properties><Option type="Map"><Option name="name" value="" type="QString"/>'
                    '<Option name="properties" type="Map"><Option name="angle" type="Map">'
                    '<Option name="active" value="true" type="bool"/>'
                    f'<Option name="field" value="{rotate_field}" type="QString"/>'
                    '<Option name="type" value="2" type="int"/></Option></Option>'
                    '<Option name="type" value="collection" type="QString"/></Option></data_defined_properties>')
    return (f'<symbol type="marker" name="{name}" alpha="1" clip_to_extent="1" force_rhr="0">'
            '<layer class="SimpleMarker" enabled="1" pass="0" locked="0"><Option type="Map">'
            f'<Option name="name" value="{shape}" type="QString"/>'
            f'<Option name="color" value="{color},255" type="QString"/>'
            f'<Option name="size" value="{size}" type="QString"/>'
            '<Option name="outline_color" value="255,255,255,255" type="QString"/>'
            '<Option name="outline_width" value="0.3" type="QString"/>'
            f'</Option>{rotation}</layer></symbol>')


def _categorized(field, categories, shape, size, rotate_field=None):
    cats = "".join(f'<category value="{value}" symbol="{i}" label="{value}" render="true"/>'
                   for i, (value, _color) in enumerate(categories))
    symbols = "".join(_marker(str(i), shape, color, size, rotate_field) for i, (_value, color) in enumerate(categories))
    return (f'<renderer-v2 type="categorizedSymbol" attr="{field}" symbollevels="0" enableorderby="0" forceraster="0">'
            f'<categories>{cats}</categories><symbols>{symbols}</symbols></renderer-v2>')


ATTACHMENT = ('<fieldConfiguration><field name="sciezka" configurationFlags="None"><editWidget type="ExternalResource">'
              '<config><Option type="Map"><Option name="DocumentViewer" value="1" type="int"/>'
              '<Option name="DocumentViewerHeight" value="300" type="int"/>'
              '<Option name="DocumentViewerWidth" value="0" type="int"/>'
              '<Option name="FileWidget" value="true" type="bool"/>'
              '<Option name="FileWidgetButton" value="true" type="bool"/>'
              '<Option name="FullUrl" value="true" type="bool"/><Option name="StorageMode" value="0" type="int"/>'
              '<Option name="UseLink" value="true" type="bool"/></Option></config></editWidget></field>'
              '</fieldConfiguration>')
QML_HEAD = "<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>\n<qgis version=\"3.34\" styleCategories=\"AllStyleCategories\">"
PHOTO_QML = (QML_HEAD + _categorized("stan", [("zapisane", STATE_COLORS["zapisane"]),
                                              ("zatwierdzony", STATE_COLORS["zatwierdzony"]),
                                              ("wybrany", STATE_COLORS["wybrany"])], "arrow", 5, "kierunek")
             + ATTACHMENT + '<mapTip>[% "nazwa" %]&lt;br&gt;&lt;img src="file:///[% replace("sciezka", \'\\\\\', \'/\') %]" '
             'width="320"/&gt;</mapTip><displayfield>nazwa</displayfield></qgis>')
OBJECT_QML = (QML_HEAD + _categorized("stan", [("udokumentowany", STATE_COLORS["udokumentowany"]),
                                               ("czeka na zapis", STATE_COLORS["czeka na zapis"]),
                                               ("brak zdjęcia", STATE_COLORS["brak zdjęcia"])], "circle", 3)
              + '<displayfield>fid_obiektu</displayfield></qgis>')
