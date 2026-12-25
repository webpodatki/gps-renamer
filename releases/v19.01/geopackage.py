# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.0: GeoPackage dla QGIS — zapis wyników i odczyt listy obiektów.

Zapis (bez GDAL, samym sqlite3): plik .gpkg w układzie EPSG:2180 (15.2: albo PL-2000 2176–2179 lub dowolny
kod EPSG z Ustawień › QGIS) z warstwami
- „zdjecia” — punkt zdjęcia, kierunek, nazwa i pełna ścieżka pliku (w QGIS: załącznik z podglądem),
  adres, fid obiektu, typ obiektu, stan, data, aparat, notatka;
- „obiekty” — obiekty z listy (budynki, słupy, szafki…) ze stanem dokumentacji i liczbą zdjęć.
- „trasy” (15.2) — ślady z zegarka / Stravy (linie) z kolorem i rodzajem linii jak w programie.
Każda warstwa ma domyślny styl QGIS (tabela layer_styles): strzałka w kierunku zdjęcia, kolory stanów.

Odczyt: dowolna warstwa punktów lub poligonów z pliku .gpkg jako tabela listy obiektów
(kolumny atrybutów + lat/lon środka obiektu w WGS84)."""
import math
import os
import re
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
                ("obszar", "TEXT"),
                ("czas", "DATETIME"),
                ("rodzaj", "TEXT"), ("oznaczone", "TEXT"),  # 16.0: data i godzina zdjęcia — oś czasu w QGIS (Kontroler czasu)
                # 18.1: identyfikator z programu, który przygotował listę; ścieżka względem folderu zdjęć;
                # stały identyfikator zdjęcia; skąd położenie punktu („zdjęcie” / „obiekt” / „brak”)
                ("obiekt_ref", "TEXT"), ("sciezka_wzgl", "TEXT"), ("zdjecie_id", "TEXT"), ("polozenie", "TEXT")]
OBJECT_FIELDS = [("fid_obiektu", "TEXT"), ("typ", "TEXT"), ("miejscowosc", "TEXT"), ("ulica", "TEXT"),
                 ("numer", "TEXT"), ("stan", "TEXT"), ("liczba_zdjec", "INTEGER"), ("data_zdjec", "TEXT"),
                 ("notatka", "TEXT"),
                 # 16.0: kontrola obchodu — odległość do najbliższego śladu trasy i wynik
                 ("odl_trasa_m", "REAL"), ("obchod", "TEXT"), ("obiekt_ref", "TEXT")]
PL1992_WKT = ('PROJCS["ETRF2000-PL / CS92",GEOGCS["ETRF2000-PL",DATUM["ETRF2000_Poland",SPHEROID["GRS 1980",'
              '6378137,298.257222101]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
              'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",19],'
              'PARAMETER["scale_factor",0.9993],PARAMETER["false_easting",500000],PARAMETER["false_northing",-5300000],'
              'UNIT["metre",1],AUTHORITY["EPSG","2180"]]')


PL2000_ZONES = {2176: (5, 15), 2177: (6, 18), 2178: (7, 21), 2179: (8, 24)}  # EPSG: (strefa, południk osiowy)
TRACK_FIELDS = [("nazwa", "TEXT"), ("plik", "TEXT"), ("zrodlo", "TEXT"), ("data", "TEXT"), ("od", "TEXT"),
                ("do", "TEXT"), ("dystans_km", "REAL"), ("kolor", "TEXT"), ("linia", "TEXT"),
                ("czas_od", "DATETIME"), ("czas_do", "DATETIME")]  # 16.0: oś czasu w QGIS
WALK_RADIUS_M = 50  # 16.0: obiekt dalej niż tyle od każdego śladu = „poza trasą”
WALK_NEAR = "trasa obok — brak zdjęcia"
WALK_FAR = "poza trasą"
WALK_DONE = "sfotografowany"


def photo_time(item):
    """16.0: „RRRR-MM-DDTGG:MM:SS” z pól data i godzina (godzina też jako GG-MM albo GG:MM)."""
    date = re.sub(r"[^0-9]", "-", str(item.get("data") or "")).strip("-")
    hour = re.findall(r"\d+", str(item.get("godzina") or ""))
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or not hour:
        return None
    hour = (hour + ["0", "0"])[:3]
    return f"{date}T{int(hour[0]):02d}:{int(hour[1]):02d}:{int(hour[2]):02d}"


STOP_FIELDS = [("trasa", "TEXT"), ("od", "TEXT"), ("do", "TEXT"), ("minuty", "INTEGER"), ("fid_obiektu", "TEXT"),
               ("obiekt", "TEXT"), ("odl_m", "REAL")]
GAP_FIELDS = [("trasa", "TEXT"), ("od", "TEXT"), ("do", "TEXT"), ("m", "INTEGER")]


def stop_items(tracks, objects=(), radius_m=30):
    """16.0: postoje z tras (track["stops"]) jako punkty; najbliższy obiekt listy w promieniu radius_m."""
    out = []
    for track in tracks or ():
        for stop in track.get("stops") or ():
            item = {"lat": stop["lat"], "lon": stop["lon"], "trasa": track.get("nazwa") or track.get("name", ""),
                    "od": stop["start"], "do": stop["end"], "minuty": stop["minutes"]}
            k = math.cos(math.radians(stop["lat"]))
            best = None
            for obj in objects or ():
                if obj.get("lat") is None or obj.get("lon") is None:
                    continue
                d = math.hypot((float(obj["lat"]) - stop["lat"]) * 111320, (float(obj["lon"]) - stop["lon"]) * 111320 * k)
                if d <= radius_m and (best is None or d < best[0]):
                    best = (d, obj)
            if best:
                obj = best[1]
                item.update(fid_obiektu=obj.get("fid_obiektu", ""), odl_m=round(best[0], 1),
                            obiekt=" ".join(str(obj.get(f) or "") for f in ("miejscowosc", "ulica", "numer")).strip())
            out.append(item)
    return out


def walk_check(objects, tracks, radius_m=WALK_RADIUS_M):
    """16.0: kontrola obchodu — kopie obiektów z polami odl_trasa_m (do najbliższego punktu śladu) i obchod.
    Bez tras: pola puste. Obiekt ze zdjęciem = „sfotografowany”."""
    points = [(lat, lon) for track in tracks or () for lat, lon in track.get("points") or ()]
    grid = {}  # siatka ~0,001° — szybkie szukanie punktów śladu w pobliżu obiektu
    for lat, lon in points:
        grid.setdefault((int(lat * 1000), int(lon * 1000)), []).append((lat, lon))
    sample = points[::20] or points
    out = []
    for item in objects:
        item = dict(item)
        if points and item.get("lat") is not None and item.get("lon") is not None:
            lat, lon = float(item["lat"]), float(item["lon"])
            k = math.cos(math.radians(lat))
            cell = (int(lat * 1000), int(lon * 1000))
            near = [p for dy in (-1, 0, 1) for dx in (-1, 0, 1) for p in grid.get((cell[0] + dy, cell[1] + dx), ())]
            best = min(math.hypot((plat - lat) * 111320, (plon - lon) * 111320 * k) for plat, plon in near or sample)
            if near and best > radius_m:  # sąsiednie komórki mogą nie zawierać najbliższego punktu
                best = min(best, min(math.hypot((plat - lat) * 111320, (plon - lon) * 111320 * k)
                                     for plat, plon in sample))
            item["odl_trasa_m"] = round(best, 1)
            if item.get("stan") != "brak zdjęcia":
                item["obchod"] = WALK_DONE
            else:
                item["obchod"] = WALK_NEAR if best <= radius_m else WALK_FAR
        out.append(item)
    return out


def pl2000_zone(lon):
    """15.2: EPSG strefy PL-2000 dla długości geograficznej (granice stref: 16,5°, 19,5°, 22,5°E)."""
    return 2176 if lon < 16.5 else 2177 if lon < 19.5 else 2178 if lon < 22.5 else 2179


def resolve_srs(setting, lons=()):
    """15.2: kod EPSG z ustawienia „qgis_epsg”: "2180", "2000" (strefa PL-2000 większości punktów),
    "2176"…"2179" albo dowolny kod liczbowy. Zwraca (kod, opis do dziennika)."""
    text = str(setting or "2180").strip()
    if text == "2000":
        lons = [float(lon) for lon in lons if lon is not None]
        if not lons:
            return 2180, "EPSG:2180 (brak punktów do wyboru strefy PL-2000)"
        counts = {}
        for lon in lons:
            code = pl2000_zone(lon)
            counts[code] = counts.get(code, 0) + 1
        code = max(counts, key=counts.get)
        note = f"EPSG:{code} (PL-2000, strefa {PL2000_ZONES[code][0]}, wg położenia zdjęć)"
        if len(counts) > 1:
            note += f" — uwaga: punkty leżą w {len(counts)} strefach, wybrano strefę większości"
        return code, note
    try:
        code = int(text.upper().replace("EPSG:", ""))
    except ValueError:
        return 2180, "EPSG:2180"
    return code, f"EPSG:{code}"


def srs_definition(code):
    """(nazwa, WKT) układu EPSG — z pyproj; dla 2180 i 2176–2179 także bez pyproj."""
    try:
        from pyproj import CRS
        crs = CRS.from_epsg(code)
        return crs.name, crs.to_wkt("WKT1_GDAL")
    except Exception:
        if code == SRS_PL1992:
            return "ETRF2000-PL / CS92", PL1992_WKT
        if code in PL2000_ZONES:
            zone, meridian = PL2000_ZONES[code]
            return (f"ETRF2000-PL / CS2000/{meridian}", PL1992_WKT.replace("CS92", f"CS2000/{meridian}")
                    .replace('"central_meridian",19', f'"central_meridian",{meridian}')
                    .replace('"scale_factor",0.9993', '"scale_factor",0.999923')
                    .replace('"false_easting",500000', f'"false_easting",{zone}500000')
                    .replace('"false_northing",-5300000', '"false_northing",0')
                    .replace('"EPSG","2180"', f'"EPSG","{code}"'))
        raise ValueError(f"Nieznany układ EPSG:{code} (sprawdź kod w Ustawieniach › QGIS).")


def check_epsg(code):
    """15.2: czy kod EPSG istnieje (do pola „Inny kod EPSG” w Ustawieniach). Zwraca nazwę układu albo ''."""
    try:
        return srs_definition(int(str(code).upper().replace("EPSG:", "").strip()))[0]
    except (ValueError, TypeError):
        return ""


def projector(code):
    """Funkcja (lat, lon) → (x, y) w układzie EPSG; x = wschód (jak w QGIS)."""
    if code == SRS_PL1992:
        return to_pl1992
    if code in (4326, 4258):
        return lambda lat, lon: (lon, lat)
    from pyproj import Transformer
    transform = Transformer.from_crs(4326, code, always_xy=True).transform
    return lambda lat, lon: transform(lon, lat)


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


def line_blob(points, srs_id=SRS_PL1992):
    """15.2: nagłówek GeoPackage + WKB linii (LINESTRING) z listy (x, y)."""
    body = struct.pack("<BII", 1, 2, len(points)) + b"".join(struct.pack("<dd", x, y) for x, y in points)
    return b"GP" + bytes([0, 0b00000001]) + struct.pack("<i", srs_id) + body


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
def _create(db, srs=SRS_PL1992):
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
    ])
    if srs != 4326:
        name, wkt = srs_definition(srs)
        db.execute("INSERT INTO gpkg_spatial_ref_sys VALUES (?, ?, 'EPSG', ?, ?, ?)",
                   (name, srs, srs, wkt, "Układ PL-1992" if srs == SRS_PL1992 else name))


def _layer(db, name, title, fields, features, qml, now, srs=SRS_PL1992, kind="POINT"):
    """features: (x, y, wartości) dla punktów albo ([(x, y), …], wartości) dla linii (kind="LINESTRING")."""
    columns = ", ".join(f'"{field}" {kind_}' for field, kind_ in fields)
    db.execute(f'CREATE TABLE "{name}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom {kind}, {columns})')
    xs, ys = [], []
    for feature in features:
        if kind == "POINT":
            x, y, values = feature
            blob = None  # 18.1: zdjęcie bez położenia — wiersz bez punktu na mapie
            if x is not None:
                xs.append(x)
                ys.append(y)
                blob = point_blob(x, y, srs)
        else:
            points, values = feature
            xs.extend(p[0] for p in points)
            ys.extend(p[1] for p in points)
            blob = line_blob(points, srs)
        db.execute(f'INSERT INTO "{name}" (geom, {", ".join(chr(34) + f + chr(34) for f, _ in fields)}) '
                   f'VALUES (?, {", ".join("?" for _ in fields)})',
                   [blob, *[values.get(field) for field, _ in fields]])
    bounds = (min(xs), min(ys), max(xs), max(ys)) if xs else (None, None, None, None)
    db.execute("INSERT INTO gpkg_contents VALUES (?, 'features', ?, ?, ?, ?, ?, ?, ?, ?)",
               (name, title, title, now, *bounds, srs))
    db.execute("INSERT INTO gpkg_geometry_columns VALUES (?, 'geom', ?, ?, 0, 0)", (name, kind, srs))
    db.execute("INSERT INTO layer_styles (f_table_catalog, f_table_schema, f_table_name, f_geometry_column, "
               "styleName, styleQML, styleSLD, useAsDefault, description, owner, ui, update_time) "
               "VALUES ('', '', ?, 'geom', ?, ?, '', 1, 'GPS Renamer', '', '', ?)", (name, name, qml, now))


def write(path, photos, objects=(), srs=SRS_PL1992, tracks=()):
    """photos / objects: listy słowników z kluczami lat, lon i polami jak w PHOTO_FIELDS / OBJECT_FIELDS.
    15.2: srs — kod EPSG układu pliku; tracks — słowniki z kluczem „points” [(lat, lon), …] i polami TRACK_FIELDS.
    Plik jest zapisywany od nowa (atomowo: plik tymczasowy, potem podmiana). Zwraca ścieżkę."""
    srs = int(srs or SRS_PL1992)
    project = projector(srs)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    handle, temporary = tempfile.mkstemp(prefix=".gpkg_", suffix=".tmp", dir=path.parent)
    os.close(handle)
    os.unlink(temporary)
    try:
        with closing(sqlite3.connect(temporary)) as db:
            _create(db, srs)

            def features(items, keep_all=False):
                out = []
                for item in items:
                    if item.get("lat") is None or item.get("lon") is None:
                        if keep_all:
                            out.append((None, None, item))
                        continue
                    x, y = project(float(item["lat"]), float(item["lon"]))
                    out.append((x, y, item))
                return out
            photos = [dict(item, czas=item.get("czas") or photo_time(item)) for item in photos]
            objects = walk_check(objects, tracks)
            _layer(db, "zdjecia", "Zdjęcia (GPS Renamer)", PHOTO_FIELDS, features(photos, True), PHOTO_QML, now, srs)
            _layer(db, "obiekty", "Obiekty z listy (GPS Renamer)", OBJECT_FIELDS, features(objects), OBJECT_QML,
                   now, srs)
            stops = stop_items(tracks, objects)
            if stops:  # 16.0: postoje na trasie — najbliższy obiekt listy (do 30 m) jako podpowiedź budynku
                _layer(db, "postoje", "Postoje na trasie (GPS Renamer)", STOP_FIELDS, features(stops), STOP_QML, now, srs)
            gaps = [([project(*gap["from"]), project(*gap["to"])], {"trasa": track.get("nazwa") or track.get("name", ""),
                                                                    "od": gap["start"], "do": gap["end"], "m": gap["m"]})
                    for track in tracks for gap in track.get("gaps") or ()]
            if gaps:  # 16.0: dziury w śladzie — odcinki bez punktów
                _layer(db, "dziury_w_sladzie", "Dziury w śladzie (GPS Renamer)", GAP_FIELDS, gaps, GAP_QML, now,
                       srs, "LINESTRING")
            events = [item for item in photos if item.get("notatka")]
            if events:  # 16.0: wydarzenia — zdjęcia z notatką, kolor wg rodzaju (Usterka, Uwaga…)
                _layer(db, "wydarzenia", "Wydarzenia — notatki ze zdjęć (GPS Renamer)", PHOTO_FIELDS,
                       features(events), EVENT_QML, now, srs)
            missing = [item for item in objects if item.get("obchod") in (WALK_NEAR, WALK_FAR)]
            if missing:  # 16.0: obiekty bez zdjęcia — przy trasie (pomarańczowe) albo poza nią (czerwone)
                _layer(db, "kontrola_obchodu", "Kontrola obchodu — obiekty bez zdjęcia (GPS Renamer)", OBJECT_FIELDS,
                       features(missing), WALK_QML, now, srs)
            lines = [([project(lat, lon) for lat, lon in track["points"]], track)
                     for track in tracks if len(track.get("points") or []) > 1]
            if lines:
                _layer(db, "trasy", "Trasy z zegarka / Stravy (GPS Renamer)", TRACK_FIELDS, lines, TRACK_QML, now,
                       srs, "LINESTRING")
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
             'width="320"/&gt;</mapTip><displayfield>nazwa</displayfield>'
             + '<temporal enabled="1" mode="1" startField="czas" endField="" durationField="" durationUnit="min" '
               'fixedDuration="30" accumulate="1" startExpression="" endExpression="" limitMode="0">'
               '<fixedRange><start></start><end></end></fixedRange></temporal></qgis>')
OBJECT_QML = (QML_HEAD + _categorized("stan", [("udokumentowany", STATE_COLORS["udokumentowany"]),
                                               ("czeka na zapis", STATE_COLORS["czeka na zapis"]),
                                               ("brak zdjęcia", STATE_COLORS["brak zdjęcia"])], "circle", 3)
              + '<displayfield>fid_obiektu</displayfield></qgis>')


# 15.2: trasy — kolor i rodzaj linii z pól „kolor” (#rrggbb) i „linia” (ciągła / przerywana), jak w programie.
TRACK_QML = (QML_HEAD + '<renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">'
             '<symbols><symbol type="line" name="0" alpha="0.9" clip_to_extent="1" force_rhr="0">'
             '<layer class="SimpleLine" enabled="1" pass="0" locked="0"><Option type="Map">'
             '<Option name="line_color" value="43,47,54,255" type="QString"/>'
             '<Option name="line_width" value="0.8" type="QString"/>'
             '<Option name="line_width_unit" value="MM" type="QString"/>'
             '<Option name="line_style" value="solid" type="QString"/>'
             '<Option name="capstyle" value="round" type="QString"/>'
             '<Option name="joinstyle" value="round" type="QString"/></Option>'
             '<data_defined_properties><Option type="Map"><Option name="name" value="" type="QString"/>'
             '<Option name="properties" type="Map">'
             '<Option name="outlineColor" type="Map"><Option name="active" value="true" type="bool"/>'
             '<Option name="field" value="kolor" type="QString"/><Option name="type" value="2" type="int"/></Option>'
             '<Option name="outlineStyle" type="Map"><Option name="active" value="true" type="bool"/>'
             '<Option name="expression" value="CASE WHEN &quot;linia&quot; = \'przerywana\' THEN \'dash\' '
             'ELSE \'solid\' END" type="QString"/><Option name="type" value="3" type="int"/></Option>'
             '</Option><Option name="type" value="collection" type="QString"/></Option></data_defined_properties>'
             '</layer></symbol></symbols></renderer-v2><displayfield>nazwa</displayfield>'
             '<temporal enabled="1" mode="2" startField="czas_od" endField="czas_do" durationField="" '
             'durationUnit="min" fixedDuration="0" accumulate="1" startExpression="" endExpression="" limitMode="0">'
             '<fixedRange><start></start><end></end></fixedRange></temporal></qgis>')
# 16.0: postoje (białe kółka) i dziury w śladzie (czerwone kropki)
STOP_QML = (QML_HEAD + '<renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">'
            '<symbols>' + _marker("0", "circle", "255,255,255", 3.5).replace(
                'name="outline_color" value="255,255,255,255"', 'name="outline_color" value="47,93,138,255"').replace(
                'name="outline_width" value="0.3"', 'name="outline_width" value="0.6"')
            + '</symbols></renderer-v2><displayfield>od</displayfield></qgis>')
GAP_QML = (QML_HEAD + '<renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0">'
           '<symbols><symbol type="line" name="0" alpha="1" clip_to_extent="1" force_rhr="0">'
           '<layer class="SimpleLine" enabled="1" pass="0" locked="0"><Option type="Map">'
           '<Option name="line_color" value="224,49,49,255" type="QString"/>'
           '<Option name="line_width" value="0.9" type="QString"/>'
           '<Option name="line_width_unit" value="MM" type="QString"/>'
           '<Option name="line_style" value="dot" type="QString"/></Option></layer></symbol></symbols>'
           '</renderer-v2><displayfield>od</displayfield></qgis>')
# 16.0: wydarzenia (notatki) — kolor wg rodzaju; dymek z notatką i zdjęciem (oznaczonym, jeśli jest)
EVENT_QML = (QML_HEAD + _categorized("rodzaj", [("Usterka", "224,49,49"), ("Uwaga", "245,159,0"),
                                                ("Do zrobienia", "28,126,214"), ("Informacja", "134,142,150"),
                                                ("", "134,142,150")], "star", 6)
             + ATTACHMENT + '<mapTip>[% "rodzaj" %]: [% "notatka" %]&lt;br&gt;&lt;img src="file:///[% replace('
             'coalesce(nullif("oznaczone", \'\'), "sciezka"), \'\\\\\', \'/\') %]" width="320"/&gt;</mapTip>'
             '<displayfield>notatka</displayfield></qgis>')
# 16.0: kontrola obchodu — obiekty bez zdjęcia: trasa przeszła obok (pomarańcz) / poza trasą (czerwień)
WALK_QML = (QML_HEAD + _categorized("obchod", [(WALK_NEAR, "247,159,0"), (WALK_FAR, "224,49,49")], "circle", 4.5)
            + '<displayfield>fid_obiektu</displayfield></qgis>')
