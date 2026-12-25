# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.0: GPS Renamer jako moduł (bez okien Qt) — do użycia z innych programów, np. z wtyczki QGIS.

Moduł korzysta wyłącznie z części programu, które nie zależą od PySide6, więc działa w Pythonie QGIS
(PyQt5/PyQt6). Wymagane biblioteki: Pillow (EXIF), pyproj (EPSG:2180); openpyxl tylko do list Excela.

Najważniejsze funkcje:
    read_photo(path)                    → {name, path, time, lat, lon, direction}
    read_photos(folder)                 → lista jak wyżej (JPG/JPEG/HEIC z GPS lub bez)
    load_objects(path)                  → ObjectList z Excela, CSV albo GeoPackage (budynki, słupy, szafki…)
    match_photos(photos, objects, ...)  → najbliższy obiekt dla każdego zdjęcia (z uwzględnieniem kierunku)
    file_name(photo, parts, ...)        → nazwa pliku jak w programie (szablon NameModel)
    terrain_info(lat, lon)              → działka (ULDK GUGiK) i las (Bank Danych o Lasach) — online
    write_geopackage(path, photos, objects, srs, tracks) → GeoPackage (EPSG:2180 albo inny) z warstwami „zdjecia”,
        „obiekty” i (15.2) „trasy”

Przykład:
    import gps_renamer_core as grc
    objects = grc.load_objects("budynki.gpkg")
    photos = grc.read_photos("D:/Zdjęcia/2026-12-13")
    for photo, match in zip(photos, grc.match_photos(photos, objects)):
        print(photo["name"], match and match["id"])
"""
import os
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # moduły programu importują się nawzajem po nazwach (object_list, app_core…)
    sys.path.insert(0, str(HERE))

from app_core import NAME_TEMPLATES, NameModel, distance_m, fid_text  # noqa: E402
from object_list import ObjectList, object_type, terrain_label  # noqa: E402
from photo_direction import angle_difference, bearing, view_tolerance  # noqa: E402
import geopackage  # noqa: E402
import terrain  # noqa: E402

__version__ = "19.01"
__all__ = ["read_photo", "read_photos", "load_objects", "match_photos", "file_name", "terrain_info",
           "write_geopackage", "NameModel", "NAME_TEMPLATES", "ObjectList", "object_type", "terrain_label"]
PHOTO_SUFFIXES = (".jpg", ".jpeg", ".heic", ".heif", ".tif", ".tiff", ".png")


def _ratio(value):
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        try:
            return value[0] / value[1]
        except (TypeError, IndexError, ZeroDivisionError):
            return None


def _dms(values, ref):
    try:
        degrees = sum(_ratio(part) / factor for part, factor in zip(values, (1, 60, 3600)))
    except TypeError:
        return None
    return -degrees if str(ref).upper() in ("S", "W") else degrees


def read_photo(path):
    """Czas, pozycja i kierunek zdjęcia z EXIF (Pillow). Brak danych → None w danym polu."""
    from PIL import Image
    path = Path(path)
    out = {"name": path.name, "path": str(path), "time": None, "lat": None, "lon": None, "direction": None}
    with Image.open(path) as image:
        exif = image.getexif()
        gps = exif.get_ifd(0x8825) if exif else {}
        stamp = (exif.get_ifd(0x8769) or {}).get(36867) or exif.get(306) if exif else None
    if stamp:
        try:
            out["time"] = datetime.strptime(str(stamp).strip()[:19], "%Y:%m:%d %H:%M:%S")
        except ValueError:
            pass
    if gps and 2 in gps and 4 in gps:
        out["lat"], out["lon"] = _dms(gps[2], gps.get(1, "N")), _dms(gps[4], gps.get(3, "E"))
    if gps and 17 in gps:
        out["direction"] = _ratio(gps[17])
    return out


def read_photos(folder):
    folder = Path(folder)
    return [read_photo(path) for path in sorted(folder.iterdir())
            if path.is_file() and path.suffix.casefold() in PHOTO_SUFFIXES]


def load_objects(path, name=None):
    """Lista obiektów z Excela (.xlsx), CSV albo GeoPackage (.gpkg) — rozpoznanie kolumn jak w programie."""
    return ObjectList.from_table(path, name)


def match_photos(photos, objects, radius_m=60):
    """Dla każdego zdjęcia najbliższy obiekt listy w promieniu (gdy zdjęcie ma kierunek — obiekty w kadrze
    mają pierwszeństwo). Zwraca listę {id, entry, meters, in_view} albo None (brak GPS / nic w pobliżu)."""
    out = []
    for photo in photos:
        if photo.get("lat") is None:
            out.append(None)
            continue
        near = objects.near(photo["lat"], photo["lon"], radius_m)
        best = None
        for meters, entry in near:
            in_view = None
            if photo.get("direction") is not None:
                diff = angle_difference(bearing(photo["lat"], photo["lon"], entry["lat"], entry["lon"]),
                                        photo["direction"])
                in_view = diff <= view_tolerance(meters)
            rank = (0 if in_view else 1 if in_view is None else 2, meters)
            if best is None or rank < best[0]:
                best = (rank, {"id": entry["id"], "entry": entry, "meters": round(meters, 1), "in_view": in_view})
        out.append(best[1] if best else None)
    return out


def file_name(photo, parts, *, fid="", camera="", note="", model=None, counter=1, suffix=".jpg"):
    """Nazwa pliku według szablonu, np. „Braniewo - 700-lecia - 39 - fid 4127 - 2026-11-26 - 10-00 - 001.jpg”.
    parts — (miejscowość, ulica, numer); dla obiektu terenowego np. ("Elbląg", "słup S-123", "")."""
    model = model or NameModel()
    when = photo.get("time")
    date, time = (when.strftime("%Y-%m-%d"), when.strftime("%H-%M")) if when else ("Brak_daty", "00-00")
    clean = [str(part).replace("/", "-").strip() for part in parts]
    pieces = model.compose(date=date, time=time, place=clean, fid=fid, note=note, camera=camera)
    return " - ".join(pieces + [f"{counter:03d}"]) + suffix


def terrain_info(lat, lon, user_agent="GPS_Renamer_core"):
    """Działka (id, numer, obręb, gmina) i las (adres leśny, nadleśnictwo, leśnictwo, oddział) dla punktu.
    Wymaga internetu (ULDK GUGiK, Bank Danych o Lasach)."""
    return terrain.lookup_info(lat, lon, fetch=lambda url, data=None: terrain._get(url, data, user_agent))


def write_geopackage(path, photos, objects=(), srs=2180, tracks=()):
    """GeoPackage z warstwami „zdjecia” i „obiekty” (pola: geopackage.PHOTO_FIELDS / OBJECT_FIELDS).
    15.2: srs — kod EPSG (2180, 2176–2179 albo inny; geopackage.resolve_srs("2000", długości) dobiera strefę PL-2000),
    tracks — ślady {"points": [(lat, lon), …], pola TRACK_FIELDS} → warstwa „trasy” ze stylem z pola „kolor”.
    Zdjęcia z kluczem „path” dostają pole „sciezka” — w QGIS załącznik z podglądem."""
    prepared = []
    for photo in photos:
        item = dict(photo)
        item.setdefault("nazwa", item.get("name", ""))
        item.setdefault("sciezka", os.fspath(item.get("path", "")))
        item.setdefault("kierunek", item.get("direction"))
        if item.get("time") and not item.get("data"):
            item["data"], item["godzina"] = item["time"].strftime("%Y-%m-%d"), item["time"].strftime("%H-%M")
        prepared.append(item)
    return geopackage.write(path, prepared, objects, srs=srs, tracks=tracks)
