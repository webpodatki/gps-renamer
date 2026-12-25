# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
# GPS Renamer 19.0 — analiza lokalna i weryfikacja adresów w Qt.

import csv
import collections
import json
import math
import hashlib
import os
import queue
import sqlite3
from contextlib import closing
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from zipfile import BadZipFile
import re
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import QEvent, QObject, QPoint, QSignalBlocker, QTimer, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QDialog, QFileDialog, QFrame, QHBoxLayout, QMenu,
    QComboBox, QGridLayout, QHeaderView, QInputDialog, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QSizePolicy, QStyle, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)
from qt_interface import (
    FILE_DIALOG_OPTIONS, Value, bound_label, button, configure_application,
    header, section, set_button,
)
from qt_address_review import read_photos
from qt_home import (HOME_STYLE, RecentPanel, ReorderDialog, SettingsDialog, Tile, TracksDialog, ask_online,
                     line_icon)
from app_core import NameModel, load_work_state, save_work_state
from qt_workbench import Workbench
from network_wait import NetworkWait, WaitCancelled
import foreign_data
from address_engine import NUMBER_LIMIT_M, address_key, covers, evaluate
from photo_direction import (apply_direction, direction_candidates, frozen_gps, gps_fix_age_seconds, neighbour_after,
                             neighbour_before,
                             parse_pose, true_direction)
from object_list import (DONE, MISSING, PENDING, ObjectList, Project, apply_object_list, fold, photo_key, projects_root,
                         saved_projects)
from photo_id import photo_id
import launch
from countries import HOME_COUNTRY, country_at
from overpass_area import OverpassArea
from camera_stats import COLUMNS as STATS_COLUMNS, SHORT_TITLES as STATS_SHORT_TITLES, CameraStats
from gpx_track import TRACK_SUFFIXES, Track, default_styles, folder_tracks, is_plan, read_plan, track_source
from prg_regions import Regions, data_directory, ensure_region, REGION_NAMES

from PIL import Image
from shiboken6 import isValid

# Katalog roboczy jest indywidualny dla użytkownika Windows.
# Nie zapisujemy w programie prywatnej ścieżki autora (np. katalogu z Braniewa).
def _user_config_dir():
    appdata = os.environ.get("APPDATA")
    root = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
    return root / "GPS_Renamer"

USER_CONFIG_DIR = _user_config_dir()
USER_SETTINGS_FILE = USER_CONFIG_DIR / "settings.json"


def _default_photo_folder():
    """Zwraca Pulpit bieżącego użytkownika, bez zależności od języka Windows."""
    # USERPROFILE jest ustawiany przez Windows dla aktualnie zalogowanego użytkownika.
    # Nazwa folderu Pulpit może być lokalizowana/przekierowana, dlatego najpierw
    # korzystamy z profilu użytkownika, a następnie z bezpiecznego katalogu domowego.
    profile = os.environ.get("USERPROFILE")
    user_root = Path(profile).expanduser() if profile else Path.home()

    # Typowa ścieżka fizyczna Pulpitu. W razie przekierowania (np. OneDrive)
    # próbujemy także ścieżki z katalogu OneDrive bieżącego użytkownika.
    candidates = [
        user_root / "Desktop",
        user_root / "OneDrive" / "Desktop",
    ]
    one_drive = os.environ.get("OneDrive")
    if one_drive:
        candidates.insert(0, Path(one_drive).expanduser() / "Desktop")

    for candidate in candidates:
        if candidate.is_dir():
            return candidate

    # Gdy Pulpit został przeniesiony w niestandardowe miejsce, nie zgadujemy
    # ścieżki. Otwieramy katalog profilu użytkownika.
    return user_root if user_root.is_dir() else Path.home()


def _load_last_photo_folder():
    try:
        settings = json.loads(USER_SETTINGS_FILE.read_text(encoding="utf-8"))
        last = Path(settings.get("last_photo_folder", ""))
        if last.is_dir():
            return last
    except (OSError, ValueError, TypeError):
        pass
    return _default_photo_folder()


def _save_user_setting(key, value):
    try:
        try:
            settings = json.loads(USER_SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeError):
            settings = {}
        if not isinstance(settings, dict):
            settings = {}
        settings[key] = value
        USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        USER_SETTINGS_FILE.write_text(json.dumps(settings, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass


def _save_last_photo_folder(folder):
    _save_user_setting("last_photo_folder", str(Path(folder).resolve()))


PHOTO_FOLDER = _load_last_photo_folder()
DEFAULT_PHOTO_FOLDER = PHOTO_FOLDER
RENAME_JOURNAL_NAME = "GPS_Renamer_dziennik_zmian.json"
DATA_FOLDER_NAME = "GPS_Renamer_Dane"
GEOPACKAGE_NAME = "GPS_Renamer_QGIS.gpkg"  # 15.0
PDF_REPORT_NAME = "GPS_Renamer_raport.pdf"  # 15.0
TERRAIN_FILE_NAME = "teren.json"  # 15.0: działki i lasy dla punktów zdjęć
EMAIL = os.environ.get("GPS_RENAMER_CONTACT", "").strip()
EXTENSIONS = {".jpg", ".jpeg"}
CHOOSE_PHOTOS = "Najpierw wybierz zdjęcia. Trasy i lista budynków są opcjonalne."
PHOTOS_READY = "Zdjęcia wybrane — kliknij „Uruchom analizę”. Trasy i lista budynków są opcjonalne."

# Pliki robocze trzymamy osobno od zdjęć. Raport XLSX i dziennik zmian
# pozostają w folderze zdjęć, bo są przeznaczone dla użytkownika.
def _configure_photo_paths(folder):
    global PHOTO_FOLDER, DATA_FOLDER, LEGACY_CACHE, CACHE_V2, CACHE_V3
    global CACHE_V4, CACHE_V5, CACHE_V6, CACHE_V7
    global RESULTS_FILE, LOCATION_AUDIT_FILE, CAMERA_MAP_FILE
    global PROGRESS_FILE, ERROR_FILE, CLIENT_REPORT_FILE

    PHOTO_FOLDER = Path(folder)
    DATA_FOLDER = PHOTO_FOLDER / DATA_FOLDER_NAME
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)

    working_names = [
        "adresy_cache.json", "adresy_cache_v2.json", "adresy_cache_v3.json",
        "adresy_cache_v4.json", "adresy_cache_v5.json", "adresy_cache_v6.json",
        "adresy_cache_v7.json", "wyniki_analizy_v7.csv",
        "kontrola_lokalizacji_v7.csv", "identyfikatory_aparatow_v7.json",
        "postep_analizy_v7.json", "bledy_analizy_v7.txt",
    ]
    migration_notes = []
    for name in working_names:
        old_path = PHOTO_FOLDER / name
        new_path = DATA_FOLDER / name
        if old_path.is_file() and not new_path.exists():
            try:
                shutil.move(str(old_path), str(new_path))
                migration_notes.append(name)
            except OSError as exc:
                migration_notes.append(f"Nie przeniesiono {name}: {exc}")

        # Zachowujemy również plik odzyskiwania po nieudanym zapisie JSON.
        recovery_old = old_path.with_name(old_path.stem + ".recovery" + old_path.suffix)
        recovery_new = new_path.with_name(new_path.stem + ".recovery" + new_path.suffix)
        if recovery_old.is_file() and not recovery_new.exists():
            try:
                shutil.move(str(recovery_old), str(recovery_new))
                migration_notes.append(recovery_old.name)
            except OSError as exc:
                migration_notes.append(f"Nie przeniesiono {recovery_old.name}: {exc}")

    LEGACY_CACHE = DATA_FOLDER / "adresy_cache.json"
    CACHE_V2 = DATA_FOLDER / "adresy_cache_v2.json"
    CACHE_V3 = DATA_FOLDER / "adresy_cache_v3.json"
    CACHE_V4 = DATA_FOLDER / "adresy_cache_v4.json"
    CACHE_V5 = DATA_FOLDER / "adresy_cache_v5.json"
    CACHE_V6 = DATA_FOLDER / "adresy_cache_v6.json"
    CACHE_V7 = DATA_FOLDER / "adresy_cache_v7.json"
    RESULTS_FILE = DATA_FOLDER / "wyniki_analizy_v8.csv"
    LOCATION_AUDIT_FILE = DATA_FOLDER / "kontrola_lokalizacji_v8.csv"
    CAMERA_MAP_FILE = DATA_FOLDER / "identyfikatory_aparatow_v7.json"
    PROGRESS_FILE = DATA_FOLDER / "postep_analizy_v7.json"
    ERROR_FILE = DATA_FOLDER / "bledy_analizy_v7.txt"
    CLIENT_REPORT_FILE = PHOTO_FOLDER / "Raport_dla_klienta_GPS_Renamer.xlsx"
    return migration_notes


import shutil

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
OVERPASS_ENDPOINT = "https://overpass-api.de/api/interpreter"
# 12.0: zamienniki kodów fabrycznych modeli (producent, model) -> nazwa handlowa.
MODEL_ALIASES = {
    ("oneplus", "cph2581"): "OnePlus 12",
}
GPS_FIX_STALE_S = 15
VIEW_POOL_M = 60
APP_VERSION = "19.01"
# 12.5: porównanie GPS telefonu z trasą GPX z zegarka.
GPX_CONFLICT_M = 30      # różnica telefon–zegarek, od której zdjęcie idzie do sprawdzenia
GPX_STALE_S = 15         # pozycja w telefonie starsza niż tyle sekund — pierwszeństwo ma trasa z zegarka
USER_AGENT = f"GPS_Renamer/{APP_VERSION} (+https://github.com/webpodatki/gps-renamer" + (f"; {EMAIL}" if EMAIL else "") + ")"
NOMINATIM_DELAY = 1.1
SERVICE_FAILURE_LIMIT = 3
SERVICE_COOLDOWN = 60.0
PRG_CANDIDATE_RADIUS = 50
PRG_PATH = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "prg-wm.sqlite"
PRG_BOUNDARIES = PRG_PATH.with_name("prg-boundaries.json.gz")
COUNTRIES_PATH = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "countries.json.gz"
PRG_SOURCE = "GUGiK – PRG (lokalnie, 04.12.2026)"
HTTP_TIMEOUT = 4
ONLINE_REQUEST_BUDGET = 8
ONLINE_BUDGET_SECONDS = 45
OVERPASS_RADIUS_M = 25  # domyślny promień wyszukiwania
SEARCH_RADIUS_OPTIONS = (25, 35, 50, 100, 200)


def log_error(message):
    try:
        with ERROR_FILE.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now().isoformat(timespec='seconds')} | {message}\n")
    except OSError:
        pass


def load_json(path, default):
    path = Path(path)
    recovery = recovery_json_path(path)
    candidates = [path, recovery]
    for candidate in candidates:
        if not candidate.exists():
            continue
        try:
            with candidate.open("r", encoding="utf-8") as f:
                value = json.load(f)
            if isinstance(value, type(default)):
                if candidate == recovery:
                    log_error(f"Odzyskano dane z pliku {recovery.name}")
                return value
        except (OSError, json.JSONDecodeError) as exc:
            log_error(f"Nie można odczytać {candidate.name}: {exc}")
    return default


def recovery_json_path(path):
    path = Path(path)
    return path.with_name(path.stem + ".recovery" + path.suffix)


def save_json(path, data):
    """Bezpieczny zapis JSON z ponawianiem przy blokadach synchronizacji plików."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.stem}.{uuid.uuid4().hex}.tmp")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

        last_error = None
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                return True
            except PermissionError as exc:
                last_error = exc
                time.sleep(0.25 * (attempt + 1))
            except OSError as exc:
                last_error = exc
                if getattr(exc, "winerror", None) not in (5, 32):
                    raise
                time.sleep(0.25 * (attempt + 1))

        # Plik docelowy może być chwilowo blokowany przez synchronizację.
        # Zachowujemy kompletne dane w pliku odzyskiwania i kontynuujemy analizę.
        recovery = recovery_json_path(path)
        with recovery.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        log_error(f"Zapis {path.name} zablokowany; dane zachowano w {recovery.name}: {last_error}")
        return False
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass


def coord_key(lat, lon):
    return f"{lat:.9f},{lon:.9f}"


def rational(value):
    if isinstance(value, tuple):
        return float(value[0]) / float(value[1])
    return float(value)


def gps_decimal(values, ref):
    result = rational(values[0]) + rational(values[1]) / 60 + rational(values[2]) / 3600
    if ref in ("S", "W", b"S", b"W"):
        result = -result
    return result


def capture_date(exif):
    """18.1: data ZROBIENIA zdjęcia (DateTimeOriginal), potem zapisu cyfrowego (DateTimeDigitized), a dopiero na końcu
    DateTime — to pole programy graficzne zmieniają na datę edycji. Zapis bez daty („0000:00:00…”) jest pomijany."""
    try:
        details = exif.get_ifd(34665)
    except Exception:  # uszkodzony blok EXIF — zostaje pole główne
        details = {}
    for value in (details.get(36867), exif.get(36867), details.get(36868), exif.get(306)):
        if isinstance(value, bytes):
            value = value.decode("ascii", "ignore")
        try:
            return datetime.strptime(str(value or "").strip(" \x00")[:19], "%Y:%m:%d %H:%M:%S")
        except ValueError:
            continue
    return None


def read_photo(path):
    """Odczytuje datę, GPS i identyfikatory aparatu z EXIF; nie modyfikuje zdjęcia."""
    with Image.open(path) as im:
        exif = im.getexif()
        date_value = capture_date(exif)
        gps = None
        gps_error_m = None
        direction_deg = direction_ref = None
        gps_fix_age = None
        try:
            g = exif.get_ifd(34853)
            lat, lon = gps_decimal(g[2], g[1]), gps_decimal(g[4], g[3])
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                gps = (lat, lon)
                if 31 in g:
                    error = rational(g[31])
                    if math.isfinite(error) and error > 0:
                        gps_error_m = error
                # 12.0: kierunek zdjęcia (GPSImgDirection 17, GPSImgDirectionRef 16).
                if 17 in g:
                    try:
                        value = rational(g[17])
                        if math.isfinite(value) and 0 <= value <= 360:
                            direction_deg = value
                            ref = g.get(16, "T")
                            direction_ref = (ref.decode("ascii", "ignore") if isinstance(ref, bytes)
                                             else str(ref)).strip()[:1].upper() or "T"
                    except (TypeError, ValueError, ZeroDivisionError):
                        pass
                # 12.0: wiek pozycji GPS względem chwili zdjęcia (GPSTimeStamp 7, GPSDateStamp 29).
                if 7 in g:
                    try:
                        gps_fix_age = gps_fix_age_seconds(date_value, g.get(29),
                                                          [rational(value) for value in g[7]])
                    except (TypeError, ValueError, ZeroDivisionError):
                        gps_fix_age = None
        except (KeyError, TypeError, IndexError, ValueError, ZeroDivisionError):
            pass
        make = str(exif.get(271) or "").strip()
        model = str(exif.get(272) or "").strip()
        # 12.0: ten sam telefon bywa opisany kodem fabrycznym (np. Open Camera: „CPH2581”).
        model = MODEL_ALIASES.get((make.casefold(), model.casefold()), model)
        artist = str(exif.get(315) or "").strip()
        serial = ""
        pose = {}
        try:
            exif_ifd = exif.get_ifd(34665)
            serial = str(exif_ifd.get(42033) or exif_ifd.get(42037) or "").strip()
            pose = parse_pose(exif_ifd.get(37510))
        except Exception:
            pass
        camera = {"make": make, "model": model, "serial": serial, "artist": artist,
                  "gps_error_m": gps_error_m, "direction_deg": direction_deg,
                  "direction_ref": direction_ref, "pitch_deg": pose.get("pitch"),
                  "gps_fix_age_s": gps_fix_age}
        return date_value, gps, camera


def service_refused(error):
    return isinstance(error, urllib.error.HTTPError) and (error.code in (403, 429) or error.code >= 600)


def service_retry_delay(error):
    retry_after = error.headers.get("Retry-After", "") if isinstance(error, urllib.error.HTTPError) and error.headers else ""
    if retry_after.isascii() and retry_after.isdecimal() and len(retry_after) <= 9:
        return max(SERVICE_COOLDOWN, int(retry_after))
    if retry_after:
        try:
            from email.utils import parsedate_to_datetime
            delay = parsedate_to_datetime(retry_after).timestamp() - time.time()
            return max(SERVICE_COOLDOWN, delay)
        except (ValueError, TypeError, OverflowError, OSError):
            pass
    return SERVICE_COOLDOWN


def http_json(url, data=None, language="pl"):
    # 12.0: Referer i Accept — Overpass odrzuca (406) zapytania, które się nie przedstawiają.
    # 12.6: language="" — nazwy miejscowe (za granicą: „Kaunas”, nie „Kowno”).
    headers = {"User-Agent": USER_AGENT, "Accept-Language": language or "*", "Accept": "*/*",
               "Referer": "https://github.com/webpodatki/gps-renamer"}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as response:
        raw = response.read()
        status = getattr(response, "status", 200)
        content_type = response.headers.get("Content-Type", "")
    if status != 200 or not raw.strip():
        raise RuntimeError(f"HTTP {status} lub pusta odpowiedź")
    try:
        obj = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        snippet = " ".join(raw[:200].decode("utf-8", "replace").split())[:90]
        host = urllib.parse.urlsplit(url).hostname
        raise RuntimeError(f"{host}: odpowiedź nie jest JSON ({content_type}): {snippet}") from exc
    if not isinstance(obj, dict):
        raise RuntimeError("Nieprawidłowy format JSON")
    return obj


def address_parts(address):
    city = (address.get("city") or address.get("town") or address.get("village") or
            address.get("municipality") or address.get("hamlet") or address.get("suburb") or
            address.get("county") or "")
    street = (address.get("road") or address.get("residential") or address.get("pedestrian") or
              address.get("living_street") or address.get("street") or "")
    number = address.get("house_number") or ""
    return (str(city), str(street), str(number))


def complete(parts):
    return len(parts) >= 3 and bool(str(parts[0]).strip() and str(parts[2]).strip())


def reverse_lookup(lat, lon, radius_m=OVERPASS_RADIUS_M):
    params = urllib.parse.urlencode({"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18, "addressdetails": 1})
    try:
        abroad = country_at(lat, lon, COUNTRIES_PATH) not in ("", HOME_COUNTRY)
    except Exception:
        abroad = False
    obj = http_json(NOMINATIM_URL + "?" + params, language="" if abroad else "pl")
    address = obj.get("address") or {}
    place = next((str(address[key]).strip() for key in ("city", "town", "village", "hamlet", "isolated_dwelling", "municipality", "city_district", "county")
                  if address.get(key) and str(address[key]).strip()), "")
    try:
        distance = haversine(lat, lon, float(obj.get("lat")), float(obj.get("lon")))
    except (TypeError, ValueError):
        distance = None
    if distance is not None and distance > radius_m:
        parts = ("", "", "")
        return {"parts": parts, "source": "Nominatim — wynik poza promieniem",
                "confidence": "BRAK", "status": "POZA_PROMIENIEM",
                "distance_m": round(distance, 1), "candidates": [], "place_name": place}
    parts = address_parts(address)
    return {"parts": parts, "source": "Nominatim", "confidence": "WYSOKA" if complete(parts) else "DO_SPRAWDZENIA",
            "status": "ADRES_KOMPLETNY" if complete(parts) else "NIEPEŁNY_WYNIK",
            "distance_m": round(distance, 1) if distance is not None else "", "candidates": [], "place_name": place}


def haversine(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(min(1, math.sqrt(a)))


def prg_candidates(database, lat, lon, radius_m=PRG_CANDIDATE_RADIUS):
    latitude_margin = radius_m / 110000
    longitude_margin = latitude_margin / max(0.01, abs(math.cos(math.radians(lat))))
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        records = db.execute(
            "SELECT lat, lon, city, street, number FROM addresses "
            "WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
            (lat - latitude_margin, lat + latitude_margin, lon - longitude_margin, lon + longitude_margin),
        ).fetchall()
    nearest = {}
    fix = foreign_data.respeller(database) if foreign_data.is_foreign_file(database) else lambda name: name  # 19.0
    for address_lat, address_lon, city, street, number in records:
        city = fix(city)
        distance = haversine(lat, lon, address_lat, address_lon)
        address = (city, street, number)
        if distance <= radius_m and (address not in nearest or distance < nearest[address][0]):
            nearest[address] = (distance, address_lat, address_lon)
    return [{"city": city, "street": street, "number": number, "distance_m": distance,
             "lat": point_lat, "lon": point_lon, "geometry": "point"}
            for (city, street, number), (distance, point_lat, point_lon)
            in sorted(nearest.items(), key=lambda item: (item[1], item[0]))]


_OVERPASS_AREA = None


def overpass_area():
    global _OVERPASS_AREA
    if _OVERPASS_AREA is None:
        _OVERPASS_AREA = OverpassArea(USER_CONFIG_DIR / "osm_obszary", USER_AGENT)
    return _OVERPASS_AREA


def overpass_candidates(lat, lon, radius_m=None):
    radius_m = int(radius_m or OVERPASS_RADIUS_M)
    if radius_m not in SEARCH_RADIUS_OPTIONS:
        raise ValueError("Nieobsługiwany promień wyszukiwania.")
    # 12.0: jedno zapytanie na kafelek ok. 1 km zamiast zapytania na każdą lokalizację.
    # Gdy kafelka nie da się pobrać, plan awaryjny: zapytanie wokół punktu (jak w 11.0).
    area = overpass_area()
    elements = None
    area_error = None
    if not area.recently_failed(lat, lon, radius_m):
        try:
            elements = area.elements_for(lat, lon, radius_m)
        except Exception as exc:  # noqa: BLE001 — każdy błąd obszaru przechodzi na zapytanie punktowe
            area_error = exc
    if elements is None:
        q = (f"[out:json][timeout:8];(node(around:{radius_m},{lat},{lon})[\"addr:housenumber\"];"
             f"way(around:{radius_m},{lat},{lon})[\"addr:housenumber\"];"
             f"relation(around:{radius_m},{lat},{lon})[\"addr:housenumber\"];);out center;")
        data = urllib.parse.urlencode({"data": q}).encode()
        try:
            obj = http_json(OVERPASS_ENDPOINT, data=data)
        except Exception as exc:
            if area_error is not None:
                raise RuntimeError(f"obszar: {area_error} · punkt: {exc}") from exc
            raise
        if obj.get("remark") or not isinstance(obj.get("elements"), list):
            raise ValueError(obj.get("remark") or "Niepełna odpowiedź Overpass")
        elements = obj["elements"]
    candidates = []
    for el in elements:
        tags = el.get("tags", {})
        number = tags.get("addr:housenumber", "")
        street = tags.get("addr:street") or ""
        city = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or tags.get("addr:place") or ""
        if not number or not (street or city):
            continue
        if el.get("type") == "node" and "lat" in el and "lon" in el:
            point_lat, point_lon = el["lat"], el["lon"]
            geometry = "point"
        else:
            center = el.get("center") or {}
            if "lat" not in center or "lon" not in center:
                continue
            point_lat, point_lon = center["lat"], center["lon"]
            geometry = "center"
        d = haversine(lat, lon, point_lat, point_lon)
        if d <= radius_m:
            candidates.append({"city": city, "street": street, "number": number, "distance_m": d,
                               "lat": point_lat, "lon": point_lon, "geometry": geometry})
    unique = {}
    for c in candidates:
        k = (c["city"].casefold(), c["street"].casefold(), c["number"].casefold())
        if k not in unique or (c["geometry"] != "point", c["distance_m"]) < (
                unique[k]["geometry"] != "point", unique[k]["distance_m"]):
            unique[k] = c
    return sorted(unique.values(), key=lambda x: x["distance_m"])


def classify_address(result):
    """Zwraca spójny status; kompletność adresu nie oznacza automatycznie pewnego dopasowania."""
    parts = (list(result.get("parts", ())) + ["", "", ""])[:3]
    is_complete = complete(parts)
    confidence = str(result.get("confidence", "BRAK")).strip().upper()
    if is_complete:
        status = "KOMPLETNY_WYSOKA_PEWNOŚĆ" if confidence == "WYSOKA" else "KOMPLETNY_DO_POTWIERDZENIA"
    elif result.get("error") or str(result.get("status", "")).startswith("BŁĄD"):
        status = "BRAK_WYNIKU_BŁĄD_USŁUGI"
    else:
        status = "NIEPEŁNY_ADRES"
    return is_complete, status

def _metres(value):
    """12.0: odległość w pełnych metrach (np. 8.88 -> 9)."""
    try:
        return round(float(value))
    except (TypeError, ValueError):
        return value


def direction_columns(row, camera):
    """Kolumny diagnostyczne 12.0: kierunek, nachylenie i wiek pozycji GPS."""
    info = row.get("direction_info") or {}
    direction = info.get("direction")
    pitch = camera.get("pitch_deg")
    age = camera.get("gps_fix_age_s")
    return [f"{direction:.0f}" if direction is not None else "", info.get("in_view", ""),
            info.get("agreement", "BRAK DANYCH"), f"{pitch:.0f}" if pitch is not None else "",
            "" if age is None else age, "TAK" if age is not None and abs(age) > GPS_FIX_STALE_S else ""]


def camera_signature(camera):
    """Numer seryjny odróżnia egzemplarze; bez niego używamy producenta i modelu."""
    make = re.sub(r"\s+", " ", str(camera.get("make", "")).strip()).casefold()
    model = re.sub(r"\s+", " ", str(camera.get("model", "")).strip()).casefold()
    serial = re.sub(r"\s+", "", str(camera.get("serial", "")).strip()).casefold()
    if serial:
        return (make, model, "serial", serial)
    if make or model:
        return (make, model, "model", "")
    return None


def camera_signature_key(signature):
    return json.dumps(list(signature), ensure_ascii=False, separators=(",", ":"))


def clean_name(value):
    value = str(value or "").strip().replace("ł", "l").replace("Ł", "L")
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    value = re.sub(r'[<>:"/\\|?*]', "", value)
    value = re.sub(r"\s+", "_", value)
    return re.sub(r"_+", "_", value).strip("._ ") or "Brak_danych"



TERRAIN_PREFIX = re.compile(r"^(obr|dz|leśn|oddz|Nadl)\. ")


def filename_part(value):
    """Czyści element nazwy pliku, zachowując polskie znaki i spacje."""
    value = str(value or "").strip()
    if value.startswith("dz. "):
        value = re.sub(r"(?<=\d)/(?=\d)", "-", value)  # 15.0: działka „45/3” → „dz. 45-3” (ukośnik zakazany w Windows)
    value = re.sub(r'[<>:"/\\|?*]', "", value)
    value = re.sub(r"[\x00-\x1f]", "", value)
    return re.sub(r"\s+", " ", value).strip(" .")


def proper_polish_name(value):
    """Ujednolica zapis nazw miejsc i ulic z zachowaniem polskich znaków."""
    value = filename_part(value)
    if not value:
        return ""
    if TERRAIN_PREFIX.match(value):
        return value  # 15.0: „obr. 12”, „leśn. Bażyny”, „oddz. 93C” — skróty małą literą
    letters = [c for c in value if c.isalpha()]
    if any(c.isupper() for c in letters) and any(c.islower() for c in letters):
        # 12.6: zapis już mieszany (PRG, lista obiektów) zostaje bez zmian: „700-lecia”, „gen. Grota Roweckiego”.
        return value
    particles = {"i", "z", "ze", "w", "we", "na", "do", "od", "nad", "pod"}
    result = []
    for wi, word in enumerate(value.split()):
        chunks = word.split("-")
        formatted = []
        for ci, chunk in enumerate(chunks):
            if ci > 0 and chunks[ci - 1][:1].isdigit():
                formatted.append(chunk.casefold())  # 12.6: „700-LECIA” → „700-lecia”
            elif wi > 0 and chunk.casefold() in particles:
                formatted.append(chunk.casefold())
            else:
                formatted.append(chunk[:1].upper() + chunk[1:].lower() if chunk else chunk)
        result.append("-".join(formatted))
    return " ".join(result)


def camera_filename_label(camera):
    """Pobiera nazwę aparatu z pól Make/Model EXIF, zamiast APARAT01."""
    make = re.sub(r"\s+", " ", str(camera.get("make", "")).strip())
    model = re.sub(r"\s+", " ", str(camera.get("model", "")).strip())
    if model and make and model.casefold().startswith(make.casefold()):
        label = model
    elif model and make:
        label = f"{make} {model}"
    else:
        label = model or make
    return filename_part(label) or "Aparat nieznany"


def _csv_rows(path):
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=";"))


def create_client_excel_report(photo_csv, location_csv, output_path):
    """Tworzy czytelny raport XLSX; nie modyfikuje plików źródłowych ani zdjęć."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError(
            "Do tworzenia raportu Excel potrzebna jest biblioteka openpyxl. "
            "W terminalu PyCharm uruchom: pip install openpyxl"
        ) from exc

    photos = _csv_rows(photo_csv)
    locations = _csv_rows(location_csv)
    if not photos:
        raise ValueError("Plik wyników analizy nie zawiera żadnych zdjęć.")

    def is_complete(row):
        return str(row.get("Adres kompletny", "")).strip().upper() == "TAK"

    def confidence_label(value):
        raw = str(value or "").strip().upper()
        mapping = {
            "WYSOKA": "Wysoka",
            "ŚREDNIA": "Średnia",
            "NISKA": "Niska",
            "DO_PORÓWNANIA": "Wymaga porównania",
            "DO_SPRAWDZENIA": "Wymaga sprawdzenia",
            "NIEPEŁNY": "Brak oceny dopasowania",
            "BRAK": "Brak danych",
        }
        return mapping.get(raw, str(value or "Nie określono"))

    def status_label(row):
        status = str(row.get("Klasyfikacja adresu", "")).strip()
        mapping = {
            "KOMPLETNY_WYSOKA_PEWNOŚĆ": "Adres kompletny — wysoka pewność",
            "KOMPLETNY_DO_POTWIERDZENIA": "Adres kompletny — wymaga potwierdzenia",
            "BRAK_WYNIKU_BŁĄD_USŁUGI": "Brak wyniku — błąd usługi geokodowania",
            "NIEPEŁNY_ADRES": "Adres niekompletny",
            "BRAK_GPS": "Brak danych GPS",
        }
        return mapping.get(status, status or "Nie określono")

    incomplete_photos = [row for row in photos if not is_complete(row)]
    low_confidence_photos = [
        row for row in photos
        if str(row.get("Pewność dopasowania", "")).strip().upper() == "NISKA"
    ]
    review_photos = [
        row for row in photos
        if (not is_complete(row)) or row.get("Weryfikacja korelacji")
        or str(row.get("Pewność dopasowania", "")).strip().upper() == "NISKA"
    ]
    complete_locations = sum(
        1 for row in locations
        if str(row.get("Adres kompletny", "")).strip().upper() == "TAK"
    )
    incomplete_locations = len(locations) - complete_locations
    gps_photos = sum(1 for row in photos if str(row.get("GPS", "")).strip())
    no_gps_photos = len(photos) - gps_photos
    unique_cameras = sorted({
        str(row.get("ID aparatu", "")).strip()
        for row in photos if str(row.get("ID aparatu", "")).strip()
    })
    status_counts = collections.Counter(status_label(row) for row in photos)

    wb = Workbook()
    ws = wb.active
    ws.title = "Podsumowanie"
    detail = wb.create_sheet("Wykaz zdjęć")
    review = wb.create_sheet("Do weryfikacji")

    navy = "203864"
    blue = "D9EAF7"
    pale = "F2F6FA"
    orange = "FCE4D6"
    green = "E2F0D9"
    white = "FFFFFF"
    thin_gray = Side(style="thin", color="D9E1F2")

    def title(sheet, text, last_col=2):
        sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=last_col)
        cell = sheet.cell(1, 1, text)
        cell.font = Font(name="Aptos Display", size=16, bold=True, color=white)
        cell.fill = PatternFill("solid", fgColor=navy)
        cell.alignment = Alignment(vertical="center")
        sheet.row_dimensions[1].height = 30

    def header_row(sheet, row_num, headers):
        for col, value in enumerate(headers, 1):
            cell = sheet.cell(row_num, col, value)
            cell.font = Font(bold=True, color=white)
            cell.fill = PatternFill("solid", fgColor=navy)
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            cell.border = Border(bottom=thin_gray)
        sheet.row_dimensions[row_num].height = 32

    title(ws, "GPS Renamer — raport z analizy zdjęć", 3)
    ws["A3"] = "Wskaźnik"
    ws["B3"] = "Wynik"
    ws["C3"] = "Objaśnienie"
    header_row(ws, 3, ["Wskaźnik", "Wynik", "Objaśnienie"])
    summary = [
        ("Zdjęcia łącznie", len(photos), "Liczba przeanalizowanych plików JPG/JPEG."),
        ("Zdjęcia z GPS", gps_photos, "Zdjęcia zawierające współrzędne GPS w EXIF."),
        ("Zdjęcia bez GPS", no_gps_photos, "Dla tych zdjęć program nie przypisuje adresu na podstawie GPS."),
        ("Unikalne lokalizacje GPS", len(locations), "Liczba różnych lokalizacji po zgrupowaniu współrzędnych."),
        ("Lokalizacje z kompletnym adresem", complete_locations, "Kompletność oznacza miasto, ulicę i numer budynku; nie oznacza automatycznie wysokiej pewności."),
        ("Lokalizacje niekompletne", incomplete_locations, "Lokalizacje bez pełnego adresu; wymagają dodatkowej weryfikacji."),
        ("Zdjęcia z niekompletnym adresem", len(incomplete_photos), "Liczba zdjęć przypisanych do lokalizacji z niepełnym adresem lub bez wyniku."),
        ("Zdjęcia z niską oceną dopasowania", len(low_confidence_photos), "Adres jest kompletny, ale analiza oznaczyła dopasowanie jako NISKIE; wymaga ręcznego sprawdzenia."),
        ("Rozpoznane identyfikatory aparatów", len(unique_cameras), ", ".join(unique_cameras) if unique_cameras else "Brak rozpoznanych aparatów."),
    ]
    if "Grupa korelacji" in photos[0]:
        summary.extend([
            ("Zdjęcia w grupach", sum(bool(row.get("Grupa korelacji")) for row in photos), "Grupy zachowane w starszych raportach."),
            ("Zmienione adresy zdjęć", sum(bool(row.get("Decyzja korelacji")) for row in photos), "Adresy ujednolicone lub potwierdzone dla sesji."),
            ("Grupy ze wspólnym adresem", len({row["Grupa korelacji"] for row in photos if row.get("Decyzja korelacji")}), "Grupy z zastosowanym wspólnym adresem."),
            ("Weryfikacja korelacji", sum(bool(row.get("Weryfikacja korelacji")) for row in photos), "Zdjęcia wymagające sprawdzenia."),
        ])
    for row_num, values in enumerate(summary, 4):
        for col, value in enumerate(values, 1):
            c = ws.cell(row_num, col, value)
            c.alignment = Alignment(vertical="top", wrap_text=True)
            c.fill = PatternFill("solid", fgColor=(pale if row_num % 2 == 0 else white))
    status_start = 4 + len(summary) + 2
    ws.cell(status_start, 1, "Klasyfikacja wyników")
    ws.cell(status_start, 1).font = Font(bold=True, color=navy, size=12)
    header_row(ws, status_start + 1, ["Status", "Liczba zdjęć", "Znaczenie"])
    descriptions = {
        "Adres kompletny — wysoka pewność": "Kompletny adres i oznaczenie wysokiej pewności dopasowania.",
        "Adres kompletny — wymaga potwierdzenia": "Miasto, ulica i numer są dostępne, ale dopasowanie nie ma statusu wysokiej pewności.",
        "Brak wyniku — błąd usługi geokodowania": "Usługa nie zwróciła wyniku; nie należy traktować tego jako potwierdzenia braku adresu.",
        "Adres niekompletny": "Wynik nie zawiera wszystkich elementów adresu.",
        "Brak danych GPS": "Zdjęcie nie zawiera współrzędnych GPS.",
        "Brak oceny dopasowania": "Dane źródłowe nie zawierają oceny wiarygodności dopasowania; nie jest to ocena dokładności.",
    }
    for idx, (label, count) in enumerate(sorted(status_counts.items()), status_start + 2):
        ws.cell(idx, 1, label)
        ws.cell(idx, 2, count)
        ws.cell(idx, 3, descriptions.get(label, "Status zapisany w danych analizy."))
        for c in ws[idx]:
            c.alignment = Alignment(vertical="top", wrap_text=True)
            c.fill = PatternFill("solid", fgColor=pale if idx % 2 == 0 else white)

    note_row = status_start + 2 + len(status_counts) + 2
    ws.merge_cells(start_row=note_row, start_column=1, end_row=note_row + 1, end_column=3)
    note = ws.cell(note_row, 1,
        "Ważne: kompletność adresu i ocena dopasowania to dwa różne kryteria. "
        "Adres kompletny nie jest równoznaczny z adresem potwierdzonym z wysoką pewnością. "
        "Brak oceny dopasowania oznacza brak takiej oceny w danych, a nie niską jakość adresu. "
        "Arkusz weryfikacji obejmuje adresy niekompletne oraz kompletne adresy z niską oceną dopasowania. "
        "Raport zawiera propozycje nazw plików — program nie zmienia nazw ani nie modyfikuje zdjęć."
    )
    note.font = Font(italic=True, color="7F6000")
    note.fill = PatternFill("solid", fgColor="FFF2CC")
    note.alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[note_row].height = 34
    ws.row_dimensions[note_row + 1].height = 28
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 88
    ws.freeze_panes = "A4"

    photo_headers = [
        "Oryginalna nazwa", "Proponowana nazwa", "Data", "Godzina", "GPS",
        "Miasto", "Ulica", "Numer budynku", "Adres kompletny",
        "Klasyfikacja adresu", "Opis klasyfikacji", "Źródło", "Odległość m",
        "Ocena dopasowania", "Kandydaci", "ID aparatu", "Producent aparatu",
        "Model aparatu", "Uwagi"
    ]
    title(detail, "Wykaz wszystkich przeanalizowanych zdjęć", len(photo_headers))
    header_row(detail, 3, photo_headers)
    for r_idx, row in enumerate(photos, 4):
        values = [
            row.get("Oryginalna nazwa", ""), row.get("Proponowana nazwa", ""),
            row.get("Data", ""), row.get("Godzina", ""), row.get("GPS", ""),
            row.get("Miasto", ""), row.get("Ulica", ""), row.get("Numer budynku", ""),
            row.get("Adres kompletny", ""), row.get("Klasyfikacja adresu", ""),
            status_label(row), row.get("Źródło", ""), row.get("Odległość m", ""),
            confidence_label(row.get("Pewność dopasowania", "")), row.get("Kandydaci", ""),
            row.get("ID aparatu", ""), row.get("Producent aparatu", ""),
            row.get("Model aparatu", ""), row.get("Uwagi", "")
        ]
        for c_idx, value in enumerate(values, 1):
            cell = detail.cell(r_idx, c_idx, value)
            cell.alignment = Alignment(vertical="top", wrap_text=(c_idx in (1, 2, 11, 15, 19)))
            if r_idx % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=pale)
            if c_idx == 9 and str(value).upper() == "NIE":
                cell.fill = PatternFill("solid", fgColor=orange)
    detail.freeze_panes = "A4"
    detail.auto_filter.ref = f"A3:{get_column_letter(len(photo_headers))}{len(photos)+3}"
    widths = [30, 66, 13, 13, 24, 18, 28, 15, 15, 34, 43, 20, 14, 22, 55, 16, 20, 25, 38]
    for i, width in enumerate(widths, 1):
        detail.column_dimensions[get_column_letter(i)].width = width

    review_headers = [
        "Oryginalna nazwa", "Proponowana nazwa", "GPS", "Miasto", "Ulica",
        "Numer budynku", "Klasyfikacja", "Opis", "Ocena dopasowania",
        "Źródło", "Kandydaci", "Uwagi"
    ]
    title(review, "Zdjęcia wymagające weryfikacji", len(review_headers))
    header_row(review, 3, review_headers)
    for r_idx, row in enumerate(review_photos, 4):
        values = [
            row.get("Oryginalna nazwa", ""), row.get("Proponowana nazwa", ""),
            row.get("GPS", ""), row.get("Miasto", ""), row.get("Ulica", ""),
            row.get("Numer budynku", ""), row.get("Klasyfikacja adresu", ""),
            status_label(row), confidence_label(row.get("Pewność dopasowania", "")),
            row.get("Źródło", ""), row.get("Kandydaci", ""), row.get("Uwagi", "")
        ]
        for c_idx, value in enumerate(values, 1):
            cell = review.cell(r_idx, c_idx, value)
            cell.alignment = Alignment(vertical="top", wrap_text=(c_idx in (1, 2, 8, 11, 12)))
            cell.fill = PatternFill("solid", fgColor=orange if r_idx % 2 == 0 else pale)
    review.freeze_panes = "A4"
    review.auto_filter.ref = f"A3:{get_column_letter(len(review_headers))}{max(3, len(review_photos)+3)}"
    for i, width in enumerate([30, 66, 24, 18, 28, 15, 34, 43, 22, 20, 55, 38], 1):
        review.column_dimensions[get_column_letter(i)].width = width

    for sheet in wb.worksheets:
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.page_setup.orientation = "landscape"
        sheet.sheet_properties.outlinePr.summaryBelow = True

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


WINDOWS_INVALID_CHARS = set('<>:"/\\|?*')
RESERVED_WINDOWS_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

def validate_target_filename(name):
    """Walidacja pojedynczej nazwy pliku zgodnie z ograniczeniami Windows."""
    name = str(name or "").strip()
    if not name:
        return "Pusta nazwa"
    if name in {".", ".."}:
        return "Niedozwolona nazwa"
    if any(ord(ch) < 32 or ch in WINDOWS_INVALID_CHARS for ch in name):
        return "Nazwa zawiera niedozwolone znaki Windows"
    if name.endswith((" ", ".")):
        return "Nazwa nie może kończyć się spacją ani kropką"
    stem = Path(name).stem.upper()
    if stem in RESERVED_WINDOWS_NAMES:
        return "Nazwa jest zarezerwowana przez Windows"
    if len(name) > 240:
        return "Nazwa jest zbyt długa"
    return ""


def _rename_journal_path(folder):
    return Path(folder) / RENAME_JOURNAL_NAME


def _photo_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def photo_identity(path, stat=None):
    if stat is None:
        stat = path.stat()
    if stat.st_ino:
        return f"{stat.st_dev}:{stat.st_ino}:{stat.st_size}:{stat.st_mtime_ns}"
    return _photo_digest(path)


def _confirmation_alias(stat):
    return f"file:{stat.st_dev}:{stat.st_ino}:{stat.st_size}" if stat.st_ino else None


def persisted_decisions(folder, photos):
    saved = load_json(Path(folder) / DATA_FOLDER_NAME / "decyzje_adresowe_v8.json", {})
    decisions = {}
    for path, *_ in photos:
        try:
            stat = path.stat()
            identity = photo_identity(path, stat)
            parts = saved.get(identity)
            record = saved.get(_confirmation_alias(stat))
            if isinstance(record, dict) and (record.get("identity") == identity
                                            or record.get("sha256") == _photo_digest(path)):
                parts = record.get("address")
        except OSError:
            continue
        if isinstance(parts, list) and len(parts) == 3 and all(isinstance(part, str) for part in parts):
            decisions[path] = {"applied": tuple(parts), "confirmed": True, "manual": True}
    return decisions


def save_confirmations(folder, decisions):
    path = Path(folder) / DATA_FOLDER_NAME / "decyzje_adresowe_v8.json"
    saved = load_json(path, {})
    for photo, decision in decisions.items():
        if not decision.get("confirmed") or not photo.is_file():
            continue
        stat = photo.stat()
        identity = photo_identity(photo, stat)
        parts = list(decision["applied"])
        alias = _confirmation_alias(stat)
        if alias:
            record = saved.get(alias)
            digest = (record["sha256"] if isinstance(record, dict) and record.get("identity") == identity
                      and isinstance(record.get("sha256"), str) else _photo_digest(photo))
            saved[alias] = {"identity": identity, "sha256": digest, "address": parts}
        saved[identity] = parts
    _atomic_json_write(path, saved)


NOTES_FILE_NAME = "notatki_zdjec.json"
NOTE_NAME_LIMIT = 40


def _note_key(path):
    """12.4: klucz notatki nie zależy od nazwy pliku — notatka zostaje po zmianie nazwy."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return _confirmation_alias(stat) or photo_identity(path, stat)


def load_photo_notes(folder, paths):
    """12.4: notatki zdjęć {ścieżka: {"text": tekst, "name": czy dodać do nazwy pliku}}."""
    saved = load_json(Path(folder) / DATA_FOLDER_NAME / NOTES_FILE_NAME, {})
    notes = {}
    for path in paths:
        key = _note_key(path)
        record = saved.get(key) if key else None
        if isinstance(record, dict) and str(record.get("text", "")).strip():
            notes[path] = {"text": str(record["text"]).strip(), "name": bool(record.get("name")),
                           "kind": str(record.get("kind") or "")}  # 16.0: rodzaj notatki
    return notes


MARKED_FOLDER_NAME = "Oznaczone"  # 16.0: kopie zdjęć z oznaczeniami (strzałka, kółko, podpis)
from app_core import NOTE_COLORS, NOTE_KINDS  # noqa: E402,F401  16.0: rodzaje notatek


def save_photo_notes(folder, paths, text, in_name, kind=""):
    """12.4: zapisuje (pusty tekst — usuwa) notatkę dla podanych zdjęć. 16.0: kind — rodzaj notatki."""
    file = Path(folder) / DATA_FOLDER_NAME / NOTES_FILE_NAME
    saved = load_json(file, {})
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    for path in paths:
        key = _note_key(path)
        if not key:
            continue
        if text:
            saved[key] = {"text": text, "name": bool(in_name), "file": path.name, "kind": kind or ""}
        else:
            saved.pop(key, None)
    _atomic_json_write(file, saved)


def write_notes_to_photos(folder, notes):
    """16.0: notatki zapisane w plikach JPG (EXIF, IPTC, XMP, komentarz) — {ścieżka: {"text", "kind"}}.
    Zapis zmienia rozmiar pliku, więc klucze zdjęcia w notatkach, decyzjach adresowych i dzienniku zmian nazw
    są przepisywane na nowe (cofanie zmiany nazw działa dalej). Zwraca (liczba zapisanych, błędy)."""
    from photo_note_write import write_note
    folder = Path(folder)
    moves, errors = [], []
    for path, note in notes.items():
        path = Path(path)
        try:
            stat = path.stat()
            old = (photo_identity(path, stat), _confirmation_alias(stat), _note_key(path))
            write_note(path, note.get("text", ""), note.get("kind", ""))
            stat = path.stat()
            moves.append((old, (photo_identity(path, stat), _confirmation_alias(stat), _note_key(path)), path))
        except Exception as exc:  # plik tylko do odczytu, nietypowy JPEG…
            errors.append(f"{path.name}: {exc}")
    if not moves:
        return 0, errors
    notes_file = folder / DATA_FOLDER_NAME / NOTES_FILE_NAME
    saved_notes = load_json(notes_file, {})
    decisions_file = folder / DATA_FOLDER_NAME / "decyzje_adresowe_v8.json"
    decisions = load_json(decisions_file, {})
    journal = load_rename_journal(folder)
    ids = {}
    for (old_id, old_alias, old_key), (new_id, new_alias, new_key), path in moves:
        if old_key in saved_notes and old_key != new_key:
            saved_notes[new_key] = saved_notes.pop(old_key)
        if old_id in decisions:
            decisions[new_id] = decisions.pop(old_id)
        if old_alias and old_alias in decisions:
            record = decisions.pop(old_alias)
            if isinstance(record, dict):
                record["identity"] = new_id
                record["sha256"] = _photo_digest(path)
            decisions[new_alias or old_alias] = record
        ids[old_id] = new_id
    for transaction in journal.get("transactions", []):
        for item in transaction.get("items", []):
            if item.get("photo_id") in ids:
                item["photo_id"] = ids[item["photo_id"]]
    _atomic_json_write(notes_file, saved_notes)
    if decisions:
        _atomic_json_write(decisions_file, decisions)
    if journal.get("transactions"):
        _atomic_json_write(_rename_journal_path(folder), journal)
    return len(moves), errors


def note_filename_part(text):
    """12.4: notatka w nazwie pliku — bez znaków niedozwolonych i bez „ - ” (separator części nazwy),
    skrócona do NOTE_NAME_LIMIT znaków na granicy słowa."""
    value = filename_part(re.sub(r"[/\\|]", " ", str(text or ""))).replace(" - ", " ").strip(" -")
    if len(value) > NOTE_NAME_LIMIT:
        cut = value[:NOTE_NAME_LIMIT]
        value = (cut.rsplit(" ", 1)[0] if " " in cut[NOTE_NAME_LIMIT // 2:] else cut).strip(" .-")
    return value


def _completed_rename_items(folder, journal):
    """Zakończone zmiany nazw. 15.1: gdy plik zmieniono jeszcze raz (np. „Zmień kolejność w nazwach”),
    A → B liczy się dalej jako zmienione, jeśli dalsza zmiana B → C też jest zakończona."""
    folder = Path(folder)
    active = [transaction for transaction in journal["transactions"]
              if not transaction.get("status", "").startswith("UNDO")]
    later = {}
    for index, transaction in enumerate(active):
        for item in transaction["items"]:
            if item.get("status") == "RENAMED":
                later.setdefault(item["original"].casefold(), []).append((index, item["target"]))
    for index, transaction in enumerate(active):
        for item in transaction["items"]:
            name, seen = item["target"], {item["target"].casefold()}
            step = index
            while not (folder / name).exists():
                nxt = next(((i, t) for i, t in later.get(name.casefold(), []) if i > step), None)
                if nxt is None or nxt[1].casefold() in seen:
                    break
                step, name = nxt
                seen.add(name.casefold())
            original = folder / item["original"]
            try:
                if not original.exists() and item.get("photo_id") == photo_identity(folder / name):
                    yield item
            except OSError:
                continue


def completed_renames(folder):
    return {name for item in _completed_rename_items(folder, load_rename_journal(folder))
            for name in (item["original"], item["target"])}


class RenameInterrupted(RuntimeError):
    def __init__(self, changed, requested, error):
        super().__init__(f"Zmieniono {changed} z {requested} nazw. Przyczyna przerwania: {error}")


class PhotoLocked(PermissionError):
    """18.1: jedno zdjęcie trzyma inny program — pomijamy je i zmieniamy nazwy pozostałych."""


class RenameSkipped(RenameInterrupted):
    """18.1: nazwy zmienione, ale część zdjęć była zablokowana przez inny program."""
    def __init__(self, transaction, skipped, requested):
        shown = ", ".join(skipped[:5]) + (f" i jeszcze {len(skipped) - 5}" if len(skipped) > 5 else "")
        changed = requested - len(skipped)
        RuntimeError.__init__(self, f"Zmieniono {changed} z {requested} nazw. Pominięte, bo otwarte w innym programie: "
                                    f"{shown}. Zamknij ten program i kliknij „Zatwierdź i zmień nazwy” jeszcze raz.")
        self.transaction, self.skipped = transaction, skipped


def _atomic_json_write(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        # Antivirus, indexers and sync clients can briefly hold the destination open.
        for delay in (0.05, 0.1, 0.2, 0.4, None):
            try:
                os.replace(tmp, path)
                break
            except PermissionError as exc:
                if delay is None or getattr(exc, "winerror", None) not in {5, 32, 33}:
                    raise
                time.sleep(delay)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def load_rename_journal(folder):
    path = _rename_journal_path(folder)
    if not path.exists():
        return {"version": 1, "transactions": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("transactions"), list):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    raise RuntimeError(f"Dziennik zmian jest uszkodzony: {path}")


def build_rename_preview(folder, rows):
    """Podgląd zmiany nazw zdjęć z GPS lub potwierdzonym adresem."""
    folder = Path(folder)
    existing = {p.name.casefold(): p.name for p in folder.iterdir() if p.is_file()}
    normalized = []
    target_groups = {}

    for row in rows:
        item = dict(row)
        original = str(item.get("Oryginalna nazwa", "")).strip()
        proposed = str(item.get("Proponowana nazwa", "")).strip()
        gps_text = str(item.get("GPS", "")).strip()
        confidence = str(item.get("Pewność dopasowania", "")).strip().upper()
        candidates = str(item.get("Kandydaci", "")).strip()

        item["_original"] = original
        item["_target"] = proposed
        item["_approved"] = False
        item["_confidence"] = confidence or "BRAK OCENY"
        item["_has_gps"] = bool(gps_text) or item.get("Zweryfikowano") == "TAK"
        item["_candidates"] = candidates
        item["_reason"] = ""

        source_path = folder / original
        if not original or not source_path.is_file():
            item["_reason"] = "Nie znaleziono pliku źródłowego"
        elif not item["_has_gps"]:
            item["_reason"] = "Brak GPS — zdjęcie pozostaje bez zmian"
        else:
            invalid = validate_target_filename(proposed)
            if invalid:
                item["_reason"] = invalid
            elif item.get("Weryfikacja korelacji"):
                item["_reason"] = item["Weryfikacja korelacji"]
            elif confidence in {"WYSOKA", "HIGH"}:
                item["_approved"] = True
                if str(item.get("Adres kompletny", "")).strip().upper() != "TAK":
                    item["_reason"] = "Adres niepełny — można użyć dostępnych danych"
            else:
                item["_reason"] = "Doprecyzować ręcznie — niepewne dopasowanie"
                if candidates:
                    item["_reason"] += f" | Kandydaci: {candidates}"

        target_groups.setdefault(proposed.casefold(), []).append(item)
        normalized.append(item)

    for target_key, group in target_groups.items():
        if len(group) > 1:
            for item in group:
                item["_approved"] = False
                item["_reason"] = "Kolizja: kilka zdjęć ma tę samą proponowaną nazwę"
        existing_name = existing.get(target_key)
        if existing_name:
            for item in group:
                if existing_name.casefold() == item["_original"].casefold():
                    continue
                item["_approved"] = False
                item["_reason"] = f"Kolizja: plik docelowy już istnieje ({existing_name})"
    for item in normalized:
        item["_safe"] = item["_approved"]
    return normalized


def _rename_with_retry(source, destination):
    """14.0: zmiana nazwy z krótkim ponowieniem, gdy plik chwilowo trzyma antywirus, indeksowanie Windows
    albo podgląd w Eksploratorze (WinError 5/32/33). Nigdy nie nadpisuje pliku docelowego."""
    for delay in (0.1, 0.3, 0.8, None):
        if destination.exists():
            raise FileExistsError(f"Plik docelowy już istnieje: {destination.name}")
        try:
            source.rename(destination)
            return
        except PermissionError as exc:
            if delay is None or getattr(exc, "winerror", None) not in {5, 32, 33}:
                raise PhotoLocked(f"Plik jest zablokowany (np. otwarty w innym programie): {source.name}") from exc
            time.sleep(delay)


MAX_LOCKED = 5


def execute_rename_transaction(folder, selected_rows, kind=""):
    """Zmienia nazwy wyłącznie zatwierdzonych pozycji; nigdy nie nadpisuje plików.
    15.1: kind="reorder" — zmiana kolejności pól w nazwie (cofnięcie nie zdejmuje znacznika ●)."""
    folder = Path(folder)
    if not selected_rows:
        raise RuntimeError("Nie wybrano zdjęć do zmiany nazw.")
    journal_path = _rename_journal_path(folder)
    journal = load_rename_journal(folder)
    transaction = {
        "id": uuid.uuid4().hex,
        "created": datetime.now().isoformat(timespec="seconds"),
        "status": "IN_PROGRESS",
        "folder": str(folder),
        "items": [],
    }
    if kind:
        transaction["kind"] = kind
    # Walidacja całej paczki przed pierwszą zmianą.
    targets = set()
    for row in selected_rows:
        original = str(row["_original"])
        target = str(row["_target"])
        err = validate_target_filename(target)
        if err:
            raise RuntimeError(f"{original}: {err}")
        if target.casefold() in targets:
            raise RuntimeError(f"Powtórzona nazwa docelowa: {target}")
        targets.add(target.casefold())
        source = folder / original
        destination = folder / target
        if not source.is_file():
            raise RuntimeError(f"Brak pliku źródłowego: {original}")
        if source.resolve() == destination.resolve():
            raise RuntimeError(f"Plik ma już tę nazwę: {original}")
        if destination.exists():
            raise RuntimeError(f"Plik docelowy już istnieje: {target}")
        transaction["items"].append({"original": original, "target": target, "status": "PENDING",
                                     "photo_id": photo_identity(source)})
    journal["transactions"].append(transaction)
    _atomic_json_write(journal_path, journal)

    changed, skipped = 0, []
    try:
        for item in transaction["items"]:
            source, destination = folder / item["original"], folder / item["target"]
            if photo_identity(source) != item["photo_id"]:
                raise RuntimeError(f"Plik źródłowy zmienił się w trakcie operacji: {source.name}")
            if destination.exists():
                raise FileExistsError(f"Plik docelowy pojawił się w trakcie operacji: {destination.name}")
            try:
                _rename_with_retry(source, destination)
            except PhotoLocked:
                skipped.append(item["original"])
                item["status"] = "SKIPPED"
                if not changed and len(skipped) >= MAX_LOCKED:  # cały folder zablokowany — nie próbujemy dalej
                    raise
                continue
            changed += 1
            item["status"] = "RENAMED"
            item["renamed_at"] = datetime.now().isoformat(timespec="seconds")
    except (OSError, RuntimeError) as exc:
        transaction["status"] = "PARTIAL"
        transaction["error"] = str(exc)
        try:
            _atomic_json_write(journal_path, journal)
        except OSError as write_error:
            raise RenameInterrupted(changed, len(selected_rows),
                                    f"{exc}. Nie zapisano stanu końcowego: {write_error}") from exc
        raise RenameInterrupted(changed, len(selected_rows), exc) from exc
    transaction["status"] = "COMPLETED"
    try:
        _atomic_json_write(journal_path, journal)
    except OSError as exc:
        raise RenameInterrupted(changed, len(selected_rows),
                                f"Nie zapisano stanu końcowego dziennika: {exc}") from exc
    if skipped:
        raise RenameSkipped(transaction, skipped, len(selected_rows))
    return transaction


def _latest_undoable_items(folder, journal):
    for transaction in reversed(journal["transactions"]):
        if transaction.get("status") in {"COMPLETED", "PARTIAL", "IN_PROGRESS"}:
            renamed = list(_completed_rename_items(folder, {"transactions": [transaction]}))
            if renamed:
                return transaction, renamed
    return None, []


def undo_last_rename_transaction(folder):
    """Cofa ostatnią transakcję tylko tam, gdzie odwrócenie jest jednoznacznie bezpieczne."""
    folder = Path(folder)
    journal_path = _rename_journal_path(folder)
    journal = load_rename_journal(folder)
    transaction, renamed = _latest_undoable_items(folder, journal)
    if not renamed:
        raise RuntimeError("Brak zmian nazw, które można cofnąć.")
    # Najpierw kontrola całego cofnięcia.
    for item in renamed:
        current = folder / item["target"]
        original = folder / item["original"]
        if not current.is_file():
            raise RuntimeError(f"Nie znaleziono pliku po zmianie: {item['target']}")
        if original.exists():
            raise RuntimeError(f"Nie można cofnąć — oryginalna nazwa jest już zajęta: {item['original']}")
    undo = {
        "id": uuid.uuid4().hex,
        "created": datetime.now().isoformat(timespec="seconds"),
        "status": "UNDO_IN_PROGRESS",
        "folder": str(folder),
        "items": [{"original": item["target"], "target": item["original"],
                   "photo_id": item["photo_id"], "status": "PENDING"} for item in reversed(renamed)],
        "undo_of": transaction["id"],
    }
    if transaction.get("kind"):
        undo["kind"] = transaction["kind"]
    journal["transactions"].append(undo)
    _atomic_json_write(journal_path, journal)
    try:
        for item in undo["items"]:
            current = folder / item["original"]
            original = folder / item["target"]
            if photo_identity(current) != item["photo_id"]:
                raise RuntimeError(f"Plik zmienił się w trakcie cofania: {current.name}")
            if original.exists():
                raise FileExistsError(f"Oryginalna nazwa została zajęta w trakcie cofania: {original.name}")
            _rename_with_retry(current, original)
            item["status"] = "RENAMED"
        undo["status"] = "UNDO_COMPLETED"
        transaction["status"] = "UNDONE"
    except Exception as exc:
        undo["status"] = "UNDO_PARTIAL"
        undo["error"] = str(exc)
        _atomic_json_write(journal_path, journal)
        raise
    _atomic_json_write(journal_path, journal)
    return undo


class WorkbenchBackend:
    def __init__(self, app):
        self.app = app
        self.folder = Path(PHOTO_FOLDER)
        self.confirmation_file = self.folder / DATA_FOLDER_NAME / "decyzje_adresowe_v8.json"

    def read(self):
        completed = completed_renames(self.folder)
        rows = [row for row in _csv_rows(RESULTS_FILE)
                if row["Oryginalna nazwa"] not in completed
                and (self.folder / row["Oryginalna nazwa"]).is_file()]
        preview = {row["_original"]: row for row in build_rename_preview(self.folder, rows)}
        photos = [photo for photo in read_photos(RESULTS_FILE) if photo.name in preview]
        return preview, photos

    def renamed(self):
        """12.4: zdjęcia, którym nazwy już zmieniono — zostają widoczne w sekcji „Zmienione nazwy”.
        Zwraca {nowa nazwa: (wiersz raportu, zdjęcie pod nową nazwą, adres)}."""
        from dataclasses import replace
        try:
            items = list(_completed_rename_items(self.folder, load_rename_journal(self.folder)))
        except (OSError, RuntimeError, ValueError):
            return {}
        targets = {item["original"]: item["target"] for item in items}
        for original in list(targets):
            target, seen = targets[original], {original}
            while target in targets and target not in seen:  # A → B → C: ostatnia nazwa
                seen.add(target)
                target = targets[target]
            targets[original] = target
        rows = {row.get("Oryginalna nazwa", ""): row for row in _csv_rows(RESULTS_FILE)}
        saved = load_json(self.confirmation_file, {})
        out = {}
        firsts = {target: original for original, target in targets.items()}
        for photo in read_photos(RESULTS_FILE):
            target = targets.get(photo.name)
            if target is None and photo.name in firsts:
                # po ponownej analizie raport zna zdjęcie już pod nową nazwą
                target, photo = photo.name, replace(photo, name=firsts[photo.name])
            path = self.folder / target if target else None
            if path is None or not path.is_file() or target in out:
                continue
            row = dict(rows.get(photo.name) or rows.get(target) or {})
            parts = None
            try:
                stat = path.stat()
                record = saved.get(_confirmation_alias(stat)) if _confirmation_alias(stat) else None
                parts = record.get("address") if isinstance(record, dict) else saved.get(photo_identity(path, stat))
            except OSError:
                pass
            if not (isinstance(parts, list) and len(parts) == 3):
                parts = photo.address or (row.get("Miasto", ""), row.get("Ulica", ""), row.get("Numer budynku", ""))
            row.update({"_original": photo.name, "_target": target, "_safe": True, "_reason": "",
                        "Miasto": parts[0], "Ulica": parts[1], "Numer budynku": parts[2]})
            out[target] = (row, replace(photo, name=target, confirmed=True), tuple(parts))
        return out

    def editable(self):
        context = self.app.correlation_context
        return bool(not self.app.running and context and context[0] == self.folder)

    def decisions(self):
        if not self.editable():
            return None
        return dict(self.app.correlation_context[3]), load_json(self.confirmation_file, {})

    def _write(self, photos, results, updated, raw=None):
        if raw is None:
            save_confirmations(self.folder, updated)
        else:
            _atomic_json_write(self.confirmation_file, raw)
        self.app.correlation_context = (self.folder, photos, results, updated)
        self.app._write_report(photos, results, updated)
        self.app._refresh_counts_from_report(self.folder)

    def save(self, choices, replace=False):
        """replace=True (12.4) — zmienia także adres już zatwierdzonych zdjęć („Zmień adres”)."""
        if not self.editable():
            raise ValueError("Uruchom analizę zdjęć przed zapisem adresów.")
        _, photos, results, decisions = self.app.correlation_context
        paths = {path.name: path for path, *_ in photos if path.is_file()}
        updated = dict(decisions)
        for name, parts in choices.items():
            if name not in paths or len(parts) != 3 or not parts[0]:
                raise ValueError("Wybierz istniejące zdjęcie i podaj nazwę obszaru lub adres.")
            path = paths[name]
            if decisions.get(path, {}).get("confirmed") and not replace:
                continue
            updated[path] = {"applied": tuple(parts), "confirmed": True, "manual": True}
        self._write(photos, results, updated)

    def unconfirm(self, names):
        """12.4: zdjęcia tracą zatwierdzony adres i wracają do sprawdzenia (odznaczony ptaszek)."""
        if not self.editable():
            raise ValueError("Uruchom analizę zdjęć przed zmianą adresów.")
        _, photos, results, decisions = self.app.correlation_context
        updated = dict(decisions)
        raw = load_json(self.confirmation_file, {})
        for path, *_ in photos:
            if path.name not in names or not updated.get(path, {}).get("confirmed"):
                continue
            updated.pop(path, None)
            try:
                stat = path.stat()
            except OSError:
                continue
            raw.pop(photo_identity(path, stat), None)
            alias = _confirmation_alias(stat)
            if alias:
                raw.pop(alias, None)
        self._write(photos, results, updated, raw)

    def notes(self):
        """12.4: {nazwa pliku: {"text", "name"}} dla zdjęć bieżącej analizy."""
        context = self.app.correlation_context
        if not context:
            return {}
        return {path.name: note for path, note in load_photo_notes(self.folder, [p for p, *_ in context[1]]).items()}

    def set_notes(self, names, text, in_name, kind=""):
        """12.4: zapis notatki dla zdjęć i przeliczenie nazw (notatka może być częścią nazwy).
        16.0: rodzaj notatki; przy włączonym ustawieniu notatka trafia też do pliku zdjęcia (EXIF/IPTC/XMP)."""
        if not self.editable():
            raise ValueError("Uruchom analizę zdjęć przed zapisem notatki.")
        _, photos, results, decisions = self.app.correlation_context
        paths = [path for path, *_ in photos if path.name in names]
        save_photo_notes(self.folder, paths, text, in_name, kind)
        self.note_file_message = ""
        if load_json(USER_SETTINGS_FILE, {}).get("notes_to_photo", True):
            written, errors = write_notes_to_photos(
                self.folder, {path: {"text": text, "kind": kind} for path in paths if path.is_file()})
            self.note_file_message = (f" · w pliku zdjęcia: {written}" if written else "") + (
                f" · błędy: {len(errors)}" if errors else "")
            for error in errors:
                log_error(f"Notatka w pliku zdjęcia: {error}")
        self.app.correlation_context = (self.folder, photos, results, decisions)
        self.app._write_report(photos, results, decisions)
        self.app._refresh_counts_from_report(self.folder)

    def restore(self, snapshot):
        if snapshot is None:
            return
        if not self.editable():
            raise ValueError("Uruchom analizę zdjęć przed cofnięciem adresów.")
        _, photos, results, _ = self.app.correlation_context
        decisions, raw = snapshot
        self._write(photos, results, decisions, raw)

    # ------------------------------------------------------------------ 15.0: QGIS i raport PDF
    def results_folder(self):
        return self.folder / DATA_FOLDER_NAME

    def geopackage_path(self):
        return self.results_folder() / GEOPACKAGE_NAME

    def pdf_path(self):
        return self.results_folder() / PDF_REPORT_NAME

    def export_items(self, with_terrain=True):
        """Zdjęcia z nazwą zmienioną (●) i zatwierdzone (✔) oraz obiekty listy — wspólne dane GeoPackage i PDF."""
        project = getattr(self.app, "project", None)
        objects = project.objects if project is not None else None
        photos = []

        def photo_item(name, row, gps, parts, state):
            entry = objects.match(*parts) if objects is not None and parts else None
            try:
                direction = float(str(row.get("Kierunek zdjęcia (°)", "")).replace(",", "."))
            except ValueError:
                direction = None
            brand = str(row.get("Producent aparatu") or "").strip()
            model = str(row.get("Model aparatu") or "").strip()
            camera = model if brand and model.casefold().startswith(brand.casefold()) else " ".join(
                part for part in (brand, model) if part)
            return {"lat": gps[0] if gps else None, "lon": gps[1] if gps else None, "nazwa": name,
                    "sciezka": str((self.folder / name).resolve()), "data": row.get("Data", ""),
                    "godzina": row.get("Godzina", ""), "aparat": camera, "kierunek": direction,
                    "miejscowosc": parts[0] if parts else "", "ulica": parts[1] if parts else "",
                    "numer": parts[2] if parts else "", "fid_obiektu": entry["id"] if entry else "",
                    "typ": (entry.get("type") or "budynek") if entry else "", "stan": state, "notatka": "",
                    "obiekt_ref": entry.get("ref", "") if entry else "", "sciezka_wzgl": name,
                    "zdjecie_id": photo_id(self.folder / name), "polozenie": "zdjęcie" if gps else "brak",
                    "obiekt_lat": entry.get("lat") if entry else None, "obiekt_lon": entry.get("lon") if entry else None}
        done = self.renamed()
        for target, (row, photo, parts) in done.items():
            photos.append(photo_item(target, row, photo.gps, tuple(parts), "zapisane"))
        rows = {row.get("Oryginalna nazwa", ""): row for row in _csv_rows(RESULTS_FILE)}
        for photo in read_photos(RESULTS_FILE):
            if photo.confirmed and photo.address and photo.name not in done and (self.folder / photo.name).is_file():
                photos.append(photo_item(photo.name, rows.get(photo.name, {}), photo.gps, photo.address,
                                         "zatwierdzony"))
        notes = load_photo_notes(self.folder, [self.folder / item["nazwa"] for item in photos])  # 16.0
        marked = self.results_folder() / MARKED_FOLDER_NAME
        for item in photos:
            note = notes.get(self.folder / item["nazwa"]) or {}
            item["notatka"], item["rodzaj"] = note.get("text", ""), note.get("kind", "")
            copy = marked / (Path(item["nazwa"]).stem + "_oznaczone.jpg")
            item["oznaczone"] = str(copy.resolve()) if copy.exists() else ""
        if with_terrain:
            cache = self.terrain_cache()
            for item in photos:
                if item.get("lat") is not None:
                    item.update(cache.get(item["lat"], item["lon"]) or {})
        items = []
        if project is not None:
            states = project.states(getattr(project, "session", None))
            words = {DONE: "udokumentowany", PENDING: "czeka na zapis", MISSING: "brak zdjęcia"}
            for entry in objects.entries:
                info = states.get(entry["id"], {"state": MISSING, "photos": 0, "dates": [], "notes": []})
                items.append({"lat": entry.get("lat"), "lon": entry.get("lon"), "fid_obiektu": entry["id"],
                              "typ": entry.get("type") or "budynek", "miejscowosc": entry["city"],
                              "ulica": entry["street"], "numer": entry["number"], "stan": words[info["state"]],
                              "liczba_zdjec": info["photos"], "data_zdjec": ", ".join(info["dates"]),
                              "notatka": "; ".join(info.get("notes", [])), "obiekt_ref": entry.get("ref", "")})
        return photos, items

    def terrain_cache(self):
        import terrain
        return terrain.InfoCache(self.results_folder() / TERRAIN_FILE_NAME)

    def store_terrain(self, lat, lon, info):
        """15.0: działka i las dla punktu zdjęcia (z propozycji terenowych) — do kolumn GeoPackage."""
        if not info:
            return
        cache = self.terrain_cache()
        cache.put(lat, lon, info)
        cache.save()

    def missing_terrain(self):
        """Punkty zdjęć (do GeoPackage) bez danych działki/lasu."""
        cache = self.terrain_cache()
        photos, _ = self.export_items(with_terrain=False)
        return sorted({(round(p["lat"], 4), round(p["lon"], 4)) for p in photos
                       if p.get("lat") is not None and cache.get(p["lat"], p["lon"]) is None})

    def fill_terrain(self, points, fetch, progress=lambda done, total: None):
        """Uzupełnia działki i lasy dla podanych punktów (wołane w osobnym wątku). Zwraca liczbę błędów."""
        import terrain
        cache, errors = self.terrain_cache(), 0
        for index, (lat, lon) in enumerate(points, 1):
            try:
                cache.put(lat, lon, terrain.lookup_info(lat, lon, fetch=fetch))
            except Exception:
                errors += 1
            progress(index, len(points))
            if index % 10 == 0:
                cache.save()
        cache.save()
        return errors

    def save_geopackage(self):
        """15.0: GeoPackage dla QGIS (zdjęcia ze ścieżką jako załącznik + obiekty listy).
        15.2: układ z Ustawień › QGIS (EPSG:2180, PL-2000 2176–2179 albo inny kod) i warstwa „trasy”."""
        import geopackage
        photos, items = self.export_items()
        for item in photos:  # 18.1: wnętrza — zdjęcie bez GPS dostaje na mapie punkt przypisanego obiektu
            if item["lat"] is None and item["obiekt_lat"] is not None:
                item.update(lat=item["obiekt_lat"], lon=item["obiekt_lon"], polozenie="obiekt")
        setting = load_json(USER_SETTINGS_FILE, {}).get("qgis_epsg") or "2180"
        srs, note = geopackage.resolve_srs(setting, [item.get("lon") for item in [*photos, *items]])
        layers_fn = getattr(self.app, "track_layers", None)
        tracks = layers_fn(for_qgis=True) if callable(layers_fn) else []
        path = geopackage.write(self.geopackage_path(), photos, items, srs=srs, tracks=tracks)
        try:  # 16.0: projekt QGIS z podkładami (OSM, ortofoto, działki, wody, lasy) — tylko gdy go jeszcze nie ma
            import qgis_project
            settings = load_json(USER_SETTINGS_FILE, {})
            force = bool(settings.get("qgis_project_reset"))
            project = qgis_project.write(path, srs, force=force)
            if force:
                _save_user_setting("qgis_project_reset", False)
            if project is not None:
                self.app.events.put(("log", f"Projekt QGIS z podkładami: {project.name} (otwórz dwuklikiem)."))
        except Exception as exc:  # projekt to dodatek — plik GPKG i tak jest zapisany
            log_error(f"Projekt QGIS: {exc}")
        if note != getattr(self, "_srs_note", None):
            self._srs_note = note
            try:
                self.app.events.put(("log", f"Plik dla QGIS: układ {note}."))
            except AttributeError:
                pass
        return path

    def save_qgis_project(self):
        """16.0: przycisk „QGIS” — zapis GeoPackage i otwarcie projektu z podkładami (gdy jest), inaczej GPKG."""
        import qgis_project
        path = self.save_geopackage()
        project = qgis_project.project_path(path)
        return project if project.exists() else path

    def has_intervals_tracks(self):
        track = getattr(self.app, "track", None)
        if track is None:
            return False
        files = [path for path, _part in getattr(track, "parts", None) or []] or list(getattr(track, "files", None) or [])
        return any(Path(path).name.startswith("Intervals - ") for path in files)

    def intervals_reports(self):
        """16.1: [(numer aktywności, nazwa trasy, opis)] dla tras pobranych z Intervals.icu — adresy i notatki
        ze zdjęć zrobionych w czasie aktywności."""
        import track_accounts
        layers_fn = getattr(self.app, "track_layers", None)
        layers = [layer for layer in (layers_fn(for_qgis=True) if callable(layers_fn) else [])
                  if Path(layer.get("plik") or "").name.startswith("Intervals - ")]
        if not layers:
            return []
        photos, _items = self.export_items(with_terrain=False)
        out = []
        for layer in layers:
            text = track_accounts.describe_photos(photos, layer["czas_od"], layer["czas_do"])
            ident = track_accounts.activity_id(layer["plik"])
            if text and ident:
                out.append((ident, layer.get("nazwa") or ident, text))
        return out

    def send_intervals_reports(self, reports):
        import track_accounts
        account = track_accounts.load_accounts().get("Intervals") or {}
        if not account.get("api_key"):
            raise track_accounts.AccountError("Konto Intervals.icu nie jest połączone.")
        for ident, _name, text in reports:
            track_accounts.intervals_describe(account["api_key"], ident, text)
        return len(reports)

    def save_pdf_report(self):
        """15.0: raport PDF z kontrolą kompletności (Qt — bez dodatkowych bibliotek)."""
        from report_pdf import write_report
        photos, items = self.export_items()
        project = getattr(self.app, "project", None)
        import geopackage
        layers_fn = getattr(self.app, "track_layers", None)
        items = geopackage.walk_check(items, layers_fn(for_qgis=True) if callable(layers_fn) else [])  # 16.0
        return write_report(self.pdf_path(), folder=self.folder, photos=photos, objects=items,
                            list_name=project.objects.name if project is not None else "", version=APP_VERSION)

    def rename(self, rows):
        try:
            result = execute_rename_transaction(self.folder, rows)
        finally:
            self._mark_project_renamed(rows)
            self.excel_text = self.save_excel()
            try:
                self.save_geopackage()  # 15.0: plik dla QGIS odświeża się przy każdym zapisie
            except Exception as exc:  # brak pyproj, dysk tylko do odczytu… — zmiana nazw i tak się udała
                log_error(f"GeoPackage: {exc}")
            self.app._refresh_counts_from_report(self.folder)
            self.app._save_work_state()  # 14.0: stan pracy po każdej zmianie nazw (także przerwanej)
        self.app.active_photo_folder = self.folder.resolve()
        return result

    def map_bridge(self):
        """12.3: jeden „most” mapa → program na cały czas działania programu."""
        if getattr(self.app, "_map_bridge", None) is None:
            from map_bridge import MapBridge
            self.app._map_bridge = MapBridge()
        return self.app._map_bridge

    def prg_databases(self):
        """15.0: lokalne bazy PRG (najbliższy adres dla propozycji terenowych)."""
        from address_lookup import prg_databases
        return prg_databases([data_directory(), PRG_PATH])

    def foreign(self):
        """19.0: dane zagraniczne (adresy i nazwy miejsc poza Polską) według ustawień użytkownika."""
        return foreign_data.from_settings(load_json(USER_SETTINGS_FILE, {}))

    def address_lookup(self):
        """12.3: podpowiedzi adresów i „adres w tym miejscu” — lista obiektów + lokalne bazy PRG."""
        from address_lookup import AddressLookup, prg_databases
        project = getattr(self.app, "project", None)
        return AddressLookup(prg_databases([data_directory(), PRG_PATH]) + self.foreign().databases("adresy"), project.objects if project else None)

    def save_excel(self):
        """12.3: zakładka „Dokumentacja zdjęciowa” zapisuje się sama; zwraca krótki tekst do okna."""
        if getattr(self.app, "project", None) is None:
            return ""
        return self.app.save_documentation_excel()

    def excel_pending(self):
        return bool(getattr(self.app, "_excel_pending", False)) and getattr(self.app, "project", None) is not None

    def excel_busy(self):
        """12.5: plik listy nadal otwarty w Excelu → nie ponawiamy zapisu (bez zbędnych wpisów w komunikatach)."""
        project = getattr(self.app, "project", None)
        if project is None:
            return False
        from excel_status import documentation_busy
        try:
            return documentation_busy(project)
        except OSError:
            return True

    def documentation_rows(self):
        """12.5: wiersze zakładki „Dokumentacja zdjęciowa” do podglądu w oknie (zakładka „Tabela”)."""
        project = getattr(self.app, "project", None)
        if project is None:
            return None
        from excel_status import HEADERS, documentation_rows
        lines, counts = documentation_rows(project, getattr(project, "session", None))
        return HEADERS[:-1], [(state, line[:-1]) for state, line in lines], counts

    def _mark_project_renamed(self, rows):
        """12.3: po zmianie nazw budynki z listy przechodzą z ◐ (czeka na zapis) na ✔ (udokumentowany)."""
        project = getattr(self.app, "project", None)
        if project is None:
            return
        try:
            done = completed_renames(self.folder)
            names = {str(row["_original"]): str(row["_target"]) for row in rows
                     if str(row["_original"]) in done and str(row["_target"]) in done}
            if names and project.mark_renamed(names):
                project.save()
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            log_error(f"Postęp listy po zmianie nazw: {exc}")

    def undo_count(self):
        try:
            return len(_latest_undoable_items(self.folder, load_rename_journal(self.folder))[1])
        except (OSError, RuntimeError):
            return 0

    def can_undo(self):
        return self.undo_count() > 0

    def undo_names(self):
        result = undo_last_rename_transaction(self.folder)
        project = getattr(self.app, "project", None)
        if project is not None:
            # 12.3: po cofnięciu zmiany nazw budynek wraca z ✔ na ◐ (zdjęcia czekają na zapis).
            names = {item["original"]: item["target"] for item in result.get("items", [])
                     if item.get("status") == "RENAMED"}
            try:
                # 15.1: cofnięcie zmiany kolejności zostawia zdjęcie jako zapisane (●), tylko pod starą nazwą.
                if names and project.mark_renamed(names, renamed=result.get("kind") == "reorder"):
                    project.save()
            except OSError as exc:
                log_error(f"Postęp listy po cofnięciu zmiany nazw: {exc}")
            self.excel_text = self.save_excel()
        self.app._refresh_counts_from_report(self.folder)
        return result

    def preview(self, name, address, note=""):
        if not address[0]:
            return ""
        context = self.app.correlation_context
        if context:
            for path, dt, _, camera in context[1]:
                if path.name == name:
                    return self.app._preview_address_filename(path, dt, camera, address, _, note)
        return next((row.get("Proponowana nazwa", "") for row in _csv_rows(RESULTS_FILE)
                     if row.get("Oryginalna nazwa") == name), "")


def quantity_pl(number, forms=("zdjęcie", "zdjęcia", "zdjęć")):
    slot = 0 if number == 1 else 1 if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14 else 2
    return forms[slot]


def _html_escape(text):
    import html
    return html.escape(str(text))


class _ResizeWatcher(QObject):
    """12.3: przy zmianie rozmiaru okna przestawia bloki ustawień."""

    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self.callback = callback

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Resize:
            QTimer.singleShot(0, self.callback)
        return False


class GPSRenamerApp:
    def __init__(self, root):
        self.root = root
        # Własna ikona aplikacji — widoczna na pasku tytułu i pasku zadań Windows.
        _icon_png_b64 = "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"
        import base64

        icon = QPixmap()
        icon.loadFromData(base64.b64decode(_icon_png_b64))
        QApplication.instance().setWindowIcon(QIcon(icon))
        self.root.setWindowTitle(f"GPS Renamer {APP_VERSION} — Analiza zdjęć")
        # 12.3: okno mieści się na ekranie 1280 × 720 (także Full HD ze skalą 150%).
        self.root.setMinimumSize(900, 600)
        screen = QApplication.primaryScreen()
        free = screen.availableGeometry() if screen is not None else None
        width, height = 1200, 760
        if free is not None:
            width, height = min(width, free.width() - 16), min(height, free.height() - 40)
        self.root.resize(width, height)
        self.events = queue.Queue()
        self.worker = None
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.cancel_event = threading.Event()
        self.network_wait = NetworkWait()
        self.running = False
        self._next_nominatim_at = 0.0
        self._online_retry_at = {}
        self._online_failures = collections.Counter()
        self.correlation_context = None
        self.total = 0
        self.done = 0
        self.selected_photo_paths = None
        self.launch = launch.Launch()  # 18.1: parametry --folder, --lista, --wynik
        self.active_photo_folder = Path(PHOTO_FOLDER)
        startup_migration_notes = _configure_photo_paths(PHOTO_FOLDER)
        self._build_ui()
        self._refresh_counts_from_report(PHOTO_FOLDER)
        if startup_migration_notes:
            self.add_log("Uporządkowano istniejące pliki robocze w folderze GPS_Renamer_Dane.")
        self.add_log(f"Dane robocze programu: {DATA_FOLDER}")
        QTimer.singleShot(150, self.root, self._poll)

    def _build_ui(self):
        """14.0: nowy ekran główny — trzy kafelki (Zdjęcia | Trasy | Lista budynków), jeden duży
        „Uruchom analizę”, podsumowanie i komunikaty schowane pod „Szczegóły”."""
        # 17.0: dwa tryby — Wycieczki (lista wycieczek) i Teren (ekran 16.1) w jednym oknie.
        from PySide6.QtWidgets import QStackedWidget
        from modes import initial_mode
        self.root.setObjectName("home")
        self.root.setStyleSheet(HOME_STYLE)
        outer = QVBoxLayout(self.root)
        outer.setContentsMargins(0, 0, 0, 0)
        self.mode_stack = QStackedWidget()
        outer.addWidget(self.mode_stack)
        self.terrain_page = QWidget()
        self.terrain_page.setObjectName("home")
        self.mode_stack.addWidget(self.terrain_page)
        self.trips_page = None
        layout = QVBoxLayout(self.terrain_page)
        layout.setContentsMargins(14, 12, 14, 8)
        layout.setSpacing(10)
        settings_data = load_json(USER_SETTINGS_FILE, {})
        self.app_mode = initial_mode(settings_data)
        self.name_model = NameModel.from_settings(settings_data)
        self._active_naming_order = self.name_model.order
        radius = settings_data.get("search_radius", OVERPASS_RADIUS_M)
        self.search_radius_var = Value(str(radius if radius in SEARCH_RADIUS_OPTIONS else OVERPASS_RADIUS_M))
        self.online_lookup_var = Value(False, lambda _checked: self._refresh_param_bar())
        self.place_fallback = Value(True)

        # --- góra: nazwa programu i trzy przyciski
        header = QFrame()
        header.setObjectName("homeHeader")
        top = QHBoxLayout(header)
        top.setContentsMargins(16, 8, 10, 8)
        top.setSpacing(8)
        for text, name in (("GPS Renamer", "brand"), (APP_VERSION, "brandVersion")):  # 17.0: tryb mówi przełącznik
            caption = QLabel(text)
            caption.setObjectName(name)
            top.addWidget(caption)
        top.addStretch(1)
        from qt_trips import mode_pill
        top.addWidget(mode_pill("terrain", self.set_mode))  # 17.0: przełącznik Wycieczki | Teren
        top.addStretch(1)
        self.update_link = QPushButton("")
        self.update_link.setObjectName("linkButton")
        self.update_link.hide()
        top.addWidget(self.update_link)
        self.prg_link = QPushButton("Nowsze adresy PRG")  # 19.01
        self.prg_link.setObjectName("linkButton")
        self.prg_link.setToolTip("GUGiK udostępnił nowsze dane dla pobranych województw")
        self.prg_link.clicked.connect(lambda: self.show_prg())
        self.prg_link.hide()
        top.addWidget(self.prg_link)
        button(top, "⇄ Zmień kolejność w nazwach", self.show_reorder)  # 15.1
        settings_btn = button(top, "Ustawienia", self.show_settings)
        settings_btn.setToolTip("Ustawienia nazwy i wyszukiwania")
        settings_btn.setIcon(line_icon("gear", "#3a4450"))
        self.stats_btn = button(top, "Statystyki aparatów", self.show_camera_stats)
        button(top, "Pomoc", self.show_help)
        button(top, "O programie", self.show_about)
        QShortcut(QKeySequence("F1"), self.root).activated.connect(self.show_help)
        layout.addWidget(header)

        # --- trzy kafelki
        tiles = QHBoxLayout()
        tiles.setSpacing(10)
        layout.addLayout(tiles)
        self.photo_tile = Tile("photo", "Zdjęcia")
        self.select_photos_btn = self.photo_tile.add_button("Wybierz zdjęcia…", self.choose_photos)
        photo_menu = QMenu(self.select_photos_btn)
        photo_menu.addAction("Wybrane zdjęcia…", self._pick_photos)
        photo_menu.addAction("Cały folder…", self._pick_folder)
        self.select_photos_btn.setMenu(photo_menu)
        self.folder_btn = self.photo_tile.add_button("Otwórz folder", self.open_folder)
        self.folder_btn.setToolTip("Otwiera folder zdjęć w Eksploratorze Windows.")
        self.track_tile = Tile("route", "Trasy")
        self.track_btn = self.track_tile.add_button("Wczytaj trasę / plan…", self.choose_track)
        self.track_folder_btn = self.track_tile.add_button("Wybierz trasy…", self.show_tracks)  # 15.2
        self.track_folder_btn.setToolTip("Kolekcje tras (np. cały eksport ze Stravy), wybór tras do wczytania "
                                         "i kolor śladu każdej trasy.")
        self.track_combo = self.track_tile.combo
        self.track_combo.activated.connect(self._on_track_combo)
        self.track_drop_btn = self.track_tile.detach
        self.track_drop_btn.setToolTip("Odłącz trasę (albo folder z trasami)")
        self.track_drop_btn.clicked.connect(self.detach_track)
        self.objects_tile = Tile("building", "Lista budynków")
        load_list = self.objects_tile.add_button("Wczytaj…", self.choose_object_list)
        load_list.setToolTip("Excel lub CSV z adresami budynków do udokumentowania (z kolumną fid, jeśli jest).")
        self.excel_btn = self.objects_tile.add_button("Otwórz w Excelu", self.open_object_list_file)
        self.excel_btn.setToolTip("Otwiera wczytaną listę w Excelu na zakładce „Dokumentacja zdjęciowa”.\n"
                                  "Zakładka zapisuje się sama po każdej zmianie nazw (i po cofnięciu).")
        self.objects_combo = self.objects_tile.combo
        self.objects_combo.setToolTip("Wczytane listy budynków. „Automatycznie” wybiera listę według miejscowości "
                                      "ze zdjęć po każdej analizie.")
        self.objects_combo.activated.connect(self._on_objects_combo)
        self.objects_tile.detach.setToolTip("Odłącz listę budynków (postęp zostaje zapisany)")
        self.objects_tile.detach.clicked.connect(self.detach_object_list)
        for tile in (self.photo_tile, self.track_tile, self.objects_tile):
            tiles.addWidget(tile, 1)
        self.project = self._load_active_project()
        self.track = self._load_saved_track()

        # --- przykładowa nazwa i pasek parametrów
        self.name_example_label = QLabel()
        self.name_example_label.setObjectName("example")
        self.name_example_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # 14.0: przykładowa nazwa i parametry w jednym wierszu (więcej miejsca na „Ostatnie prace” przy 150%).
        params = QHBoxLayout()
        params.setSpacing(0)
        params.addStretch()
        params.addWidget(self.name_example_label)
        gap = QLabel("   ·   ")
        gap.setObjectName("paramBar")
        params.addWidget(gap)
        self.param_bar = QLabel()
        self.param_bar.setObjectName("paramBar")
        params.addWidget(self.param_bar)
        change = QPushButton("zmień ⚙")
        change.setObjectName("linkButton")
        change.clicked.connect(self.show_settings)
        params.addWidget(change)
        params.addStretch()
        layout.addLayout(params)

        # --- analiza: jeden duży przycisk; w trakcie procent, etap, Wstrzymaj, Zatrzymaj i sześć liczb
        run = QFrame()
        run.setObjectName("runPanel")
        self.status_panel = run
        run_column = QVBoxLayout(run)
        run_column.setContentsMargins(16, 14, 16, 12)
        run_column.setSpacing(8)
        start_row = QHBoxLayout()
        start_row.addStretch()
        self.start_btn = QPushButton("Uruchom analizę")
        self.start_btn.setObjectName("runButton")
        self.start_btn.setIcon(line_icon("play", "white"))
        self.start_btn.clicked.connect(self.start)
        self.start_btn.setMinimumWidth(380)
        start_row.addWidget(self.start_btn)
        self.approve_btn = QPushButton("Sprawdź i zmień nazwy →")
        self.approve_btn.setObjectName("reviewButton")
        self.approve_btn.clicked.connect(self.open_rename_review)
        self.approve_btn.hide()
        start_row.addWidget(self.approve_btn)
        start_row.addStretch()
        run_column.addLayout(start_row)
        self.progress_panel = QWidget()
        self.progress_panel.setObjectName("progressPanel")
        progress_layout = QVBoxLayout(self.progress_panel)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(6)
        stage_row = QHBoxLayout()
        self.stage_label = QLabel("Przygotowanie…")
        self.stage_label.setObjectName("stage")
        stage_row.addWidget(self.stage_label, 1)
        self.pause_btn = button(stage_row, "Wstrzymaj", self.toggle_pause, enabled=False)
        self.stop_btn = button(stage_row, "Zatrzymaj", self.stop, enabled=False)
        progress_layout.addLayout(stage_row)
        self.progress = QProgressBar()
        self.progress.setFormat("%p%")
        progress_layout.addWidget(self.progress)
        self.count_var = Value("")
        # drugi pasek — tylko przy geokodowaniu online (sprawdzenie konkurencyjnych numerów w OSM)
        self.hard_row = QWidget()
        hard_row = QHBoxLayout(self.hard_row)
        hard_row.setContentsMargins(0, 0, 0, 0)
        self.hard_progress_label = bound_label(hard_row, "Sprawdzenie konkurencji w OSM", "muted")
        self.hard_progress = QProgressBar()
        self.hard_progress.setRange(0, 1)
        self.hard_progress.setMaximumHeight(10)
        self.hard_progress.setTextVisible(False)
        hard_row.addWidget(self.hard_progress, 2)
        self.hard_row.hide()
        progress_layout.addWidget(self.hard_row)
        numbers = QHBoxLayout()
        numbers.setSpacing(6)
        self._big_numbers = {}
        for key, caption in (("photos", "zdjęć"), ("gps", "z GPS"), ("no_gps", "bez GPS"),
                             ("locations", "lokalizacji"), ("proposed", "z propozycją"),
                             ("review_photos", "do sprawdzenia")):
            cell = QVBoxLayout()
            cell.setSpacing(0)
            value = QLabel("—")
            value.setObjectName("bigNumber")
            value.setAlignment(Qt.AlignmentFlag.AlignCenter)
            text = QLabel(caption)
            text.setObjectName("bigCaption")
            text.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cell.addWidget(value)
            cell.addWidget(text)
            numbers.addLayout(cell, 1)
            self._big_numbers[key] = value
        progress_layout.addLayout(numbers)
        self.progress_panel.hide()
        run_column.addWidget(self.progress_panel)
        self._status_label = QLabel(CHOOSE_PHOTOS)
        self._status_label.setObjectName("hint")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status_label.setWordWrap(True)
        run_column.addWidget(self._status_label)
        self.status_var = Value(self._status_label.text(), self._status_label.setText)
        layout.addWidget(run)

        # --- „Szczegóły” (zwinięte): wąska kolumna podsumowania i szerokie komunikaty
        details = QFrame()
        details.setObjectName("detailsBar")
        details_column = QVBoxLayout(details)
        details_column.setContentsMargins(16, 6, 16, 6)
        toggle_row = QHBoxLayout()
        self.details_toggle = QPushButton("▸ Szczegóły")
        self.details_toggle.setObjectName("detailsToggle")
        self.details_toggle.clicked.connect(self.toggle_details)
        toggle_row.addWidget(self.details_toggle)
        toggle_row.addStretch()
        self.details_caption = QLabel("Komunikaty i pełne podsumowanie")
        self.details_caption.setObjectName("hint")
        toggle_row.addWidget(self.details_caption)
        details_column.addLayout(toggle_row)
        self.details_body = QWidget()
        body = QHBoxLayout(self.details_body)
        body.setContentsMargins(0, 4, 0, 4)
        summary_box = QVBoxLayout()
        summary_box.setSpacing(2)
        summary_title = QLabel("Podsumowanie analizy")
        summary_title.setStyleSheet("font-weight: 600;")
        summary_box.addWidget(summary_title)
        self.summary_vars = {}
        for key, title in (
            ("photos", "Zdjęcia łącznie"), ("gps", "Zdjęcia z GPS"), ("no_gps", "Zdjęcia bez GPS"),
            ("locations", "Unikalne lokalizacje"),
            ("proposed", "Zdjęcia z propozycją do zatwierdzenia"),
            ("confirmed", "Zdjęcia z potwierdzonym adresem"),
            ("confirmed_full", "Zdjęcia z potwierdzonym pełnym adresem"),
            ("renamed", "Zdjęcia ze zmienioną nazwą"),
            ("prg", "Lokalizacje z propozycją PRG"),
            ("paused", "Lokalizacje z pominiętym etapem online"),
            ("review_photos", "Zdjęcia do weryfikacji"),
        ):
            row = QHBoxLayout()
            label = QLabel(title)
            label.setStyleSheet("font-size: 8pt;")
            row.addWidget(label, 1)
            count = QLabel("—")
            count.setAlignment(Qt.AlignmentFlag.AlignRight)
            count.setStyleSheet("font-size: 8pt;")
            count.setMinimumWidth(count.fontMetrics().horizontalAdvance("10000"))
            row.addWidget(count)
            summary_box.addLayout(row)
            big = self._big_numbers.get(key)
            self.summary_vars[key] = Value("—", (lambda text, c=count, b=big: (c.setText(text),
                                                                                b and b.setText(text))))
        self.cache_var = bound_label(summary_box, "Lokalizacje z propozycją z cache: 0", "muted")
        self.error_var = bound_label(summary_box, "Błędy usług: 0", "muted")
        self.review_var = Value("")
        summary_box.addStretch()
        summary_widget = QWidget()
        summary_widget.setLayout(summary_box)
        summary_widget.setFixedWidth(290)
        body.addWidget(summary_widget)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet("font-size: 8pt;")
        body.addWidget(self.log, 1)
        self.details_body.hide()
        details_column.addWidget(self.details_body, 1)
        self.details_frame = details
        layout.addWidget(details)
        # 14.0: pod „Szczegółami” — „Ostatnie prace” z przyciskiem „Kontynuuj” (znika, gdy Szczegóły są rozwinięte).
        self._details_spacer = QWidget()
        recent_box = QVBoxLayout(self._details_spacer)
        recent_box.setContentsMargins(0, 0, 0, 0)
        self.recent_panel = RecentPanel()
        self.recent_panel.continue_requested.connect(self.continue_work)
        self.recent_panel.remove_requested.connect(self._forget_work)
        recent_box.addWidget(self.recent_panel)
        recent_box.addStretch(1)
        layout.addWidget(self._details_spacer, 1)

        # --- dół: raport, cache, copyright
        footer = QHBoxLayout()
        self.report_btn = QPushButton("Utwórz raport")
        self.report_btn.setObjectName("footerLink")
        self.report_btn.clicked.connect(self.generate_client_report)
        self.report_btn.setEnabled(False)
        footer.addWidget(self.report_btn)
        self.clear_cache_btn = QPushButton("Wyczyść cache")
        self.clear_cache_btn.setObjectName("footerDanger")
        self.clear_cache_btn.clicked.connect(self._clear_folder_cache)
        footer.addWidget(self.clear_cache_btn)
        footer.addStretch()
        copyright_label = QLabel("Copyright © 2026 Rafał Kotyła · Licencja GNU GPL v3")
        copyright_label.setObjectName("muted")
        footer.addWidget(copyright_label)
        layout.addLayout(footer)

        if self.project is not None:
            objects = self.project.objects
            self.events.put(("log", f"Aktywna lista obiektów: {objects.name} — udokumentowano "
                                    f"{len(self.project.documented())} z {len(objects.entries)} adresów."))
        self._refresh_objects_label()
        self._refresh_track_controls()
        self._refresh_naming_buttons()
        self._refresh_param_bar()
        self._refresh_photo_tile()
        self._refresh_recent_works()
        QTimer.singleShot(3000, self._start_update_check)
        if self.app_mode == "trips":
            self.set_mode("trips", save=False)
            # 17.0: kreator „Pierwsze kroki” — uruchamia go main() dopiero po zamknięciu ekranu powitalnego
            self.wants_welcome = not settings_data.get("welcome_done") and not settings_data.get("photo_folders")
        if "app_mode" not in settings_data:  # nowa instalacja = Wycieczki, aktualizacja z 16.x = Teren — na stałe
            _save_user_setting("app_mode", self.app_mode)

    def set_mode(self, mode, save=True):
        """17.0: przełącza tryb (Wycieczki / Teren). Ustawienia nazwy trybu Teren zostają bez zmian."""
        if mode == "trips" and self.trips_page is None:
            from address_lookup import prg_databases
            from qt_trips import TripsPage
            self.trips_page = TripsPage(settings=lambda: load_json(USER_SETTINGS_FILE, {}),
                                        save_setting=_save_user_setting,
                                        prg_databases=lambda: prg_databases([data_directory(), PRG_PATH]),
                                        switch_mode=self.set_mode, show_help=self.show_help,
                                        show_about=self.show_about, version=APP_VERSION)
            self.mode_stack.addWidget(self.trips_page)
        self.app_mode = mode
        self.mode_stack.setCurrentWidget(self.trips_page if mode == "trips" else self.terrain_page)
        self.root.setWindowTitle(f"GPS Renamer {APP_VERSION} — " + ("Wycieczki" if mode == "trips" else
                                                                     "Teren · analiza zdjęć"))
        if save:
            _save_user_setting("app_mode", mode)

    def show_about(self):
        from qt_about import AboutDialog
        AboutDialog(self.root, APP_VERSION, self.check_updates_now).exec()

    def toggle_details(self, *_args, show=None):
        if show is None:
            show = not self.details_body.isVisible()
        self.details_body.setVisible(show)
        self.details_toggle.setText(("▾ " if show else "▸ ") + "Szczegóły")
        self._details_spacer.setVisible(not show)
        self.terrain_page.layout().setStretchFactor(self.details_frame, 1 if show else 0)

    def show_foreign(self, parent=None):
        """19.0: okno „Dane zagraniczne” — co jest na dysku, co można pobrać i ile to zajmie."""
        from qt_foreign import ForeignDialog
        ForeignDialog(parent or self.root, lambda: load_json(USER_SETTINGS_FILE, {}), _save_user_setting).exec()

    def show_settings(self):
        dialog = SettingsDialog(self.root, self.name_model, int(self.search_radius_var.get()), SEARCH_RADIUS_OPTIONS,
                                bool(self.online_lookup_var.get()), getattr(self, "track_folder", ""),
                                qgis_epsg=load_json(USER_SETTINGS_FILE, {}).get("qgis_epsg") or "2180",
                                photo_lons=getattr(self, "photo_lons", []),
                                notes_to_photo=load_json(USER_SETTINGS_FILE, {}).get("notes_to_photo", True))
        dialog.foreign_button.clicked.connect(lambda: self.show_foreign(dialog))
        dialog.prg_button.clicked.connect(lambda: self.show_prg(dialog))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        self.name_model = values["model"]
        for key, value in self.name_model.to_settings().items():
            _save_user_setting(key, value)
        self.set_search_radius(values["radius"])
        if values["online"] != bool(self.online_lookup_var.get()):
            self.online_lookup_var.set(values["online"])
            self._confirm_online_lookup()
        if values["track_folder"] != getattr(self, "track_folder", ""):
            self.track_folder = values["track_folder"]
            _save_user_setting("gpx_folder", self.track_folder)
            self._refresh_track_controls()
        if values["qgis_epsg"] != (load_json(USER_SETTINGS_FILE, {}).get("qgis_epsg") or "2180"):  # 15.2
            _save_user_setting("qgis_epsg", values["qgis_epsg"])
            label = "PL-2000, strefa wg położenia zdjęć" if values["qgis_epsg"] == "2000" else f"EPSG:{values['qgis_epsg']}"
            self.add_log(f"Plik dla QGIS: układ {label} (od następnego zapisu).")
            _save_user_setting("qgis_project_reset", True)  # 16.0: projekt QGIS w nowym układzie
        _save_user_setting("notes_to_photo", bool(values.get("notes_to_photo", True)))  # 16.0
        if values.get("qgis_project_reset"):  # 16.0
            _save_user_setting("qgis_project_reset", True)
            self.add_log("Projekt QGIS zostanie utworzony od nowa przy następnym zapisie.")
        self._refresh_naming_buttons()
        self._refresh_param_bar()
        self.add_log("Ustawienia zapisane: " + self.name_model.example() + " (od następnej analizy).")
        if RESULTS_FILE.exists():
            self.status_var.set("Ustawienia zapisane — uruchom analizę ponownie, aby nowe nazwy objęły zdjęcia.")

    def _refresh_param_bar(self):
        bar = getattr(self, "param_bar", None)
        if bar is None:
            return
        online = "Online włączone" if self.online_lookup_var.get() else "Online wyłączone"
        bar.setText(f"Promień {self.search_radius_var.get()} m · PRG offline · {online} · ")

    def _photo_count(self):
        if self.selected_photo_paths:
            return len(self.selected_photo_paths)
        try:
            return sum(1 for path in PHOTO_FOLDER.iterdir() if path.suffix.lower() in (".jpg", ".jpeg"))
        except OSError:
            return 0

    def _refresh_photo_tile(self, counts=None):
        tile = getattr(self, "photo_tile", None)
        if tile is None:
            return
        count = self._photo_count() if PHOTO_FOLDER.is_dir() else 0
        if not count:
            tile.set_info("Nie wybrano zdjęć.", "Wskaż folder albo pliki JPG.")
        else:
            what = "wybrane" if self.selected_photo_paths else "w folderze"
            counts = counts or getattr(self, "_last_counts", None)
            sub = PHOTO_FOLDER.name
            if counts and counts.get("photos"):
                sub = (f"z GPS {counts.get('gps', 0)} · bez GPS {counts.get('no_gps', 0)}"
                       + (f" · aparaty: {counts['cameras']}" if counts.get("cameras") else ""))
            tile.set_info(f"<b>{count}</b> {quantity_pl(count)} {what}", sub)
            tile.info.setToolTip(str(PHOTO_FOLDER))
        self.folder_btn.setEnabled(bool(count))
        if not self.running:
            self.start_btn.setEnabled(bool(count))
            if hasattr(self, "status_var") and self.status_var.get() in {CHOOSE_PHOTOS, PHOTOS_READY}:
                self.status_var.set(PHOTOS_READY if count else CHOOSE_PHOTOS)

    def show_help(self):
        from qt_help import show_help
        show_help(self.root, "Tryb Wycieczki" if self.app_mode == "trips" else "")

    def _clear_folder_cache(self):
        if self.running:
            return
        folder = PHOTO_FOLDER
        data_folder = folder / DATA_FOLDER_NAME
        if data_folder.resolve().parent != folder.resolve():
            self.status_var.set("Nie można wyczyścić cache poza wybranym katalogiem.")
            return
        caches = [data_folder / name for name in (
            "adresy_cache.json", *(f"adresy_cache_v{version}.json" for version in range(2, 9)),
        )]
        paths = [path for cache in caches for path in (cache, recovery_json_path(cache))]
        # 12.0: kafelki OSM pobrane „po obszarach”.
        paths += sorted((USER_CONFIG_DIR / "osm_obszary").glob("osm_*.json"))
        existing = [path for path in paths if path.is_file() or path.is_symlink()]
        if not existing:
            self.status_var.set("Brak plików cache w wybranym katalogu.")
            return
        decision = QMessageBox.question(
            self.root, "Wyczyść cache", f"Usunąć pliki pamięci podręcznej z katalogu?\n{data_folder}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        )
        if decision != QMessageBox.StandardButton.Yes:
            return
        removed = 0
        failures = []
        for path in existing:
            try:
                path.unlink(missing_ok=True)
                removed += 1
            except OSError as exc:
                failures.append(f"{path.name}: {exc}")
        if failures:
            self.add_log("Nie udało się usunąć części pamięci: " + "; ".join(failures))
        overpass_area().memory.clear()
        self.add_log(f"Usunięto pliki cache: {removed}.")
        self.status_var.set("Cache wyczyszczony." if not failures else "Cache wyczyszczony częściowo.")

    def _set_status_tone(self, tone):
        self.status_panel.setProperty("statusTone", tone)
        style = self.status_panel.style()
        style.unpolish(self.status_panel)
        style.polish(self.status_panel)
        for label in self.status_panel.findChildren(QLabel):
            style = label.style()
            style.unpolish(label)
            style.polish(label)

    def _refresh_naming_buttons(self):
        """14.0: przykładowa nazwa według ustawień (fid wyróżniony, jak na liście w oknie Sprawdź)."""
        label = getattr(self, "name_example_label", None)
        if label is None:
            return
        import html as _html
        text = _html.escape(self.name_model.example())
        text = re.sub(r"(fid \d+)", r"<span style='background:#fff3c4; padding:0 3px'>\1</span>", text)
        label.setText(f"<span style='color:#6a737c'>Przykładowa nazwa:</span> {text}")

    def _confirm_online_lookup(self):
        """Wymaga świadomego potwierdzenia przed wysłaniem współrzędnych GPS."""
        if not self.online_lookup_var.get():
            self.add_log("Geokodowanie online wyłączone — współrzędne GPS nie będą wysyłane.")
            return
        accepted = ask_online(self.root)
        self.online_lookup_var.set(bool(accepted))
        self.add_log("Użytkownik świadomie włączył geokodowanie online." if accepted
                     else "Geokodowanie online pozostaje wyłączone.")

    def set_search_radius(self, radius):
        radius = int(radius)
        if radius not in SEARCH_RADIUS_OPTIONS:
            return
        previous = self.search_radius_var.get()
        self.search_radius_var.set(str(radius))
        self._refresh_param_bar()
        if previous != str(radius):
            _save_user_setting("search_radius", radius)
            self.add_log(f"Promień wyszukiwania adresu ustawiono na {radius} m.")

    def add_log(self, text):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.appendPlainText(f"{stamp}  {text}")

    def generate_client_report(self):
        try:
            if not RESULTS_FILE.exists() or not LOCATION_AUDIT_FILE.exists():
                self.add_log("Brak danych do raportu. Najpierw uruchom analizę zdjęć — potrzebne są wyniki i kontrola lokalizacji.")
                self.status_var.set("Nie można utworzyć raportu — brak danych analizy.")
                return
            output_path = create_client_excel_report(
                RESULTS_FILE, LOCATION_AUDIT_FILE, CLIENT_REPORT_FILE
            )
            self.add_log(f"Utworzono raport dla klienta: {output_path.name}")
            self.status_var.set(f"Raport zapisany: {output_path.name}")
            self.add_log(f"Raport Excel zapisany: {output_path}")
        except Exception as exc:
            log_error(f"BŁĄD GENEROWANIA RAPORTU: {exc}")
            self.status_var.set("Nie udało się utworzyć raportu.")
            self.add_log(f"BŁĄD RAPORTU: {exc}")

    # ------------------------------------------------------------ 12.0: lista obiektów
    def _load_active_project(self):
        folder = load_json(USER_SETTINGS_FILE, {}).get("active_project", "")
        if folder and (Path(folder) / "lista.json").is_file():
            try:
                return Project(folder)
            except (OSError, ValueError, KeyError) as exc:
                log_error(f"Nie można wczytać projektu {folder}: {exc}")
        return None

    def _refresh_objects_label(self):
        """14.0: kafelek „Lista budynków” — nazwa listy, ✔ ◐ ✖, wybór listy (gdy kilka) i × odłącz."""
        self._refresh_objects_combo()
        tile = getattr(self, "objects_tile", None)
        if tile is None:
            return
        if self.project is None:
            tile.set_info("Brak listy (opcjonalnie).", "Excel z budynkami do dokumentacji.")
            tile.detach.hide()
            self.excel_btn.setEnabled(False)
            tile.info.setToolTip("Wczytaj Excel lub CSV z adresami budynków do udokumentowania.")
            return
        objects = self.project.objects
        name = objects.name if len(objects.name) <= 48 else objects.name[:47] + "…"
        tile.set_info(f"<b>{_html_escape(name)}</b> · {len(objects.entries)} adresów",
                      self._list_stats_text().replace("Lista: ", ""))
        tile.info.setToolTip(f"{objects.name}\n" + objects.summary() + "\nRozpoznane kolumny: " + objects.mapping_text)
        tile.detach.show()
        self.excel_btn.setEnabled(True)

    def choose_object_list(self):
        path, _ = QFileDialog.getOpenFileName(self.root, "Wybierz listę obiektów (Excel, CSV lub GeoPackage)",
                                              str(PHOTO_FOLDER), "Listy (*.xlsx *.xlsm *.csv *.txt *.gpkg);;Wszystkie pliki (*)")
        if not path:
            return
        try:
            objects = ObjectList.from_table(path)
        except Exception as exc:
            QMessageBox.warning(self.root, "Lista obiektów", f"Nie udało się wczytać listy.\n\n{exc}")
            return
        answer = QMessageBox.question(self.root, "Lista obiektów",
                                      f"{objects.summary()}\n\nRozpoznane kolumny:\n{objects.mapping_text}\n\n"
                                      "Pozostałe kolumny zostaną pominięte. Czy rozpoznanie jest prawidłowe?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            project = Project.from_objects(objects)
        except OSError as exc:
            QMessageBox.warning(self.root, "Lista obiektów", f"Nie udało się zapisać projektu.\n\n{exc}")
            return
        _save_user_setting("project_auto", True)
        self.project = project
        _save_user_setting("active_project", str(project.folder))
        self._refresh_objects_label()
        self.events.put(("log", f"Wczytano listę obiektów: {objects.name} — {len(objects.entries)} adresów. "
                                + objects.summary() + f" Projekt zapisany w: {project.folder}"))
        self.status_var.set(f"Wczytano listę obiektów: {objects.name} ({len(objects.entries)} adresów).")

    def _list_stats_text(self):
        """12.4: „Lista: ✔ 12 · ◐ 3 · ✖ 25 z 40” — stany budynków z wczytanej listy."""
        try:
            states = self.project.states(getattr(self.project, "session", None))
        except Exception as exc:
            log_error(f"Stan listy: {exc}")
            return ""
        counts = {DONE: 0, PENDING: 0, MISSING: 0}
        for info in states.values():
            counts[info["state"]] = counts.get(info["state"], 0) + 1
        return (f"Lista: <b>✔ {counts[DONE]}</b> · ◐ {counts[PENDING]} · ✖ {counts[MISSING]}"
                f" z {len(self.project.objects.entries)}")

    def _refresh_objects_combo(self):
        """12.3: rozwijana lista wczytanych list obiektów; pierwsza pozycja „Automatycznie”."""
        combo = getattr(self, "objects_combo", None)
        if combo is None:
            return
        self._saved_projects = saved_projects()
        auto = load_json(USER_SETTINGS_FILE, {}).get("project_auto", True)
        with QSignalBlocker(combo):
            combo.clear()
            combo.addItem("Automatycznie", "auto")
            for folder, name, _cities in self._saved_projects:
                combo.addItem(name, str(folder))
            current = str(self.project.folder) if self.project is not None else ""
            index = 0 if auto else max(0, combo.findData(current))
            combo.setCurrentIndex(index)
        combo.setVisible(len(self._saved_projects) > 1)

    def _on_objects_combo(self, index):
        data = self.objects_combo.itemData(index)
        if data == "auto":
            _save_user_setting("project_auto", True)
            self.events.put(("log", "Lista obiektów: wybór automatyczny według miejscowości ze zdjęć."))
            return
        _save_user_setting("project_auto", False)
        self._switch_project(Path(data), "wybrana ręcznie")

    def _switch_project(self, folder, reason):
        try:
            project = Project(folder)
        except (OSError, ValueError, KeyError) as exc:
            log_error(f"Nie można wczytać projektu {folder}: {exc}")
            return False
        self.project = project
        _save_user_setting("active_project", str(project.folder))
        self.events.put(("log", f"Lista obiektów: {project.objects.name} ({reason}) — udokumentowano "
                                f"{len(project.documented())} z {len(project.objects.entries)}."))
        self.events.put(("objects_refresh",))
        return True

    def _auto_select_project(self, photo_cities):
        """12.3: po analizie wybiera listę, której miejscowości pasują do zdjęć (tylko w trybie automatycznym)."""
        if self.launch.objects or not load_json(USER_SETTINGS_FILE, {}).get("project_auto", True):
            return  # 18.1: lista podana przy uruchomieniu ma pierwszeństwo
        from object_list import best_project_for_cities
        projects = getattr(self, "_saved_projects", None) or saved_projects()
        if len(projects) < 2:
            return
        folder = best_project_for_cities(projects, photo_cities)
        if folder is None or (self.project is not None and Path(folder) == Path(self.project.folder)):
            return
        self._switch_project(folder, "wybrana automatycznie według miejscowości ze zdjęć")

    def open_object_list_file(self):
        """12.3: otwiera plik wczytanej listy (Excel otwiera się na zakładce „Dokumentacja zdjęciowa”)."""
        if self.project is None:
            QMessageBox.information(self.root, "Otwórz w Excelu", "Najpierw wczytaj listę budynków (przycisk „Wczytaj…”).")
            return
        source = Path(self.project.objects.source)
        target = source if source.suffix.lower() in {".xlsx", ".xlsm"} else source.with_name(source.stem + "_dokumentacja.xlsx")
        if not target.is_file():
            target = source
        if not target.is_file():
            QMessageBox.warning(self.root, "Otwórz w Excelu", f"Nie znaleziono pliku listy: {source}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(target)))

    def save_documentation_excel(self, quiet=True):
        """12.3: zapis zakładki „Dokumentacja zdjęciowa” — wywoływany sam po zmianie nazw i po cofnięciu.
        Zwraca krótki tekst (jedna linijka) do pokazania w oknie sprawdzania."""
        if self.project is None:
            return ""
        from excel_status import ExcelBusy, write_documentation
        try:
            target, backup, counts = write_documentation(self.project, getattr(self.project, "session", None))
        except ExcelBusy:
            self._excel_pending = True
            self.events.put(("log", "Excel: plik listy jest otwarty — zamknij go; program zapisze zmiany sam."))
            return "Excel: zamknij plik"
        except Exception as exc:
            self._excel_pending = True
            log_error(f"Zapis w Excelu: {exc}")
            self.events.put(("log", f"Excel: nie udało się zapisać zakładki ({exc})."))
            return "Excel: błąd zapisu"
        self._excel_pending = False
        text = f"Excel ✔ {counts[DONE]} · ◐ {counts[PENDING]} · ✖ {counts[MISSING]}"
        self.events.put(("log", f"Zapisano zakładkę „Dokumentacja zdjęciowa” w pliku {target.name}: {text}."
                                + (f" Kopia: {backup.name}" if backup is not None else "")))
        if not quiet:
            QMessageBox.information(self.root, "Excel", text)
        return text

    def _start_update_check(self):
        """12.3: raz na dobę, w tle — czy na GitHubie jest nowsza wersja. 19.01: raz w miesiącu także dane PRG."""
        from prg_regions import CHECK_DAYS, check_due, downloaded_regions, local_info
        from update_check import due, installed_by_setup, is_newer, latest_release, remove_old_setups, update_folder
        settings = load_json(USER_SETTINGS_FILE, {})
        check_program = not settings.get("update_check_disabled") and due(settings.get("update_check_date"))
        check_prg = settings.get("prg_check", True) and check_due(settings.get("prg_check_date"))

        def work():
            if installed_by_setup():
                remove_old_setups(update_folder(), APP_VERSION)
            release = latest_release(USER_AGENT) if check_program else None
            if release is not None:
                _save_user_setting("update_check_date", datetime.now().date().isoformat())
                if is_newer(release.version, APP_VERSION) and settings.get("update_skipped") != release.version:
                    self.events.put(("update", release))
                    return  # jedna wiadomość naraz — dane PRG przy następnym uruchomieniu
            folder = data_directory()
            if not check_prg or not downloaded_regions(folder):
                return
            from qt_prg import find_newer
            states, _failed = find_newer(folder)
            if not states:
                return
            _save_user_setting("prg_check_date", datetime.now().date().isoformat())
            old = [code for code, path in downloaded_regions(folder).items() if states.get(code)
                   and (datetime.now().astimezone() - datetime.fromisoformat(local_info(path)["downloaded"])).days >= CHECK_DAYS]
            if old:
                self.events.put(("prg_update", states, old))

        threading.Thread(target=work, name="update-check", daemon=True).start()

    def _show_update(self, release):
        # 14.0: dyskretny odnośnik na górnym pasku zostaje do końca pracy
        self.update_link.setText(f"Dostępna nowa wersja {release.version}")
        self.update_link.setToolTip(release.url)
        try:
            self.update_link.clicked.disconnect()
        except (RuntimeError, TypeError):
            pass
        self.update_link.clicked.connect(lambda: self._open_update(release))
        self.update_link.show()
        self.events.put(("log", f"Dostępna jest nowa wersja GPS Renamera: {release.version} — {release.url}"))
        self._open_update(release)

    def _open_update(self, release):
        """19.01: opis zmian, pobranie po zgodzie, instalacja. Drugi raz — to samo okno (może trwać pobieranie)."""
        from qt_update import UpdateDialog
        dialog = getattr(self, "update_dialog", None)
        if dialog is None or dialog.release != release:
            dialog = self.update_dialog = UpdateDialog(
                self.root, release, APP_VERSION, USER_AGENT, self._update_blocked, QApplication.quit,
                lambda version: _save_user_setting("update_skipped", version))
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _update_blocked(self):
        """Dlaczego nie można teraz zamknąć programu („” = można)."""
        if self.running:
            return "Trwa analiza zdjęć. Zainstaluj po jej zakończeniu."
        others = [window.windowTitle() for window in QApplication.topLevelWidgets()
                  if window.isVisible() and window.windowTitle() and window not in (self.root, self.update_dialog)]
        return f"Najpierw zamknij okno „{others[0]}”, żeby nie stracić rozpoczętej pracy." if others else ""

    def check_updates_now(self, parent):
        """19.01: przycisk w oknie „O programie” — sprawdza od razu, także wersję wcześniej pominiętą."""
        from update_check import is_newer, latest_release
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            release = latest_release(USER_AGENT)
        finally:
            QApplication.restoreOverrideCursor()
        if release is None:
            QMessageBox.information(parent, "Aktualizacje", "Nie udało się sprawdzić. Sprawdź połączenie z internetem.")
        elif is_newer(release.version, APP_VERSION):
            parent.accept()
            self._show_update(release)
        else:
            QMessageBox.information(parent, "Aktualizacje", f"Masz najnowszą wersję ({APP_VERSION}).")

    def show_prg(self, parent=None):
        """19.01: okno „Adresy w Polsce (PRG)” — z kiedy są dane województw i odświeżanie."""
        from qt_prg import PrgDialog
        PrgDialog(parent or self.root, data_directory(), lambda: load_json(USER_SETTINGS_FILE, {}), _save_user_setting,
                  lambda: self.running, getattr(self, "prg_states", None)).exec()

    def _show_prg_update(self, states, old):
        self.prg_states = states
        self.prg_link.show()
        names = ", ".join(REGION_NAMES[code] for code in old)
        self.add_log(f"Są nowsze adresy PRG: {names}.")
        box = QMessageBox(QMessageBox.Icon.Information, "Nowsze adresy",
                          f"GUGiK udostępnił nowsze adresy dla województw: {names}.\n\n"
                          "Program niczego nie pobiera bez Twojej zgody.", parent=self.root)
        show = box.addButton("Pokaż i odśwież…", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Później", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is show:
            self.show_prg()

    def detach_object_list(self):
        if self.project is not None:
            self.events.put(("log", f"Odłączono listę obiektów: {self.project.objects.name}. "
                                    "Postęp zostaje zapisany — po ponownym wczytaniu wróci."))
            self.status_var.set("Lista obiektów odłączona.")
        self.project = None
        _save_user_setting("active_project", "")
        self._refresh_objects_label()

    def _pick_photos(self):
        self.choose_photos()
        self._refresh_photo_tile()

    def _pick_folder(self):
        self.choose_folder()
        self._refresh_photo_tile()

    def choose_photos(self):
        """Wybór konkretnych zdjęć; analiza obejmuje wyłącznie wskazane pliki."""
        # 12.3: zwykłe okno Windows, takie jak przy wyborze listy obiektów.
        folder = PHOTO_FOLDER.parent if PHOTO_FOLDER.name.casefold() == DATA_FOLDER_NAME.casefold() else PHOTO_FOLDER
        selected, _ = QFileDialog.getOpenFileNames(
            self.root, "Wybierz zdjęcia do zmiany nazw",
            str(folder if folder.is_dir() else _default_photo_folder()),
            "Zdjęcia JPG/JPEG (*.jpg *.jpeg);;Wszystkie pliki (*)", options=FILE_DIALOG_OPTIONS)
        if any(Path(item).parent.name.casefold() == DATA_FOLDER_NAME.casefold() for item in selected):
            QMessageBox.information(self.root, "Wybierz zdjęcia",
                                    f"Folder „{DATA_FOLDER_NAME}” zawiera dane robocze programu, a nie zdjęcia do zmiany "
                                    "nazw. Wybierz zdjęcia z folderu nadrzędnego.")
            return
        if not selected:
            return
        paths = [Path(item) for item in selected]
        parents = {path.parent for path in paths}
        folders = {str(parent.resolve()).casefold() for parent in parents}
        if len(folders) != 1:
            self.add_log("Wybierz zdjęcia z jednego folderu. Nie można mieszać folderów w jednej analizie.")
            self.status_var.set("Wybrane zdjęcia muszą pochodzić z jednego folderu.")
            return
        # Nowy wybór rozpoczyna nową sesję widoku: czyścimy komunikaty,
        # postęp i podsumowanie, ale nie kasujemy żadnych plików wynikowych.
        self.log.clear()
        self.progress_panel.hide()
        self.count_var.set("0 / 0")
        self.progress.setMaximum(100)
        self.progress.setValue(0)
        self.hard_progress.setMaximum(1)
        self.hard_progress.setValue(0)
        self.hard_progress_label.set("Sprawdzenie konkurencji w OSM")
        self.cache_var.set("Lokalizacje z propozycją z cache: 0")
        self.review_var.set("Zdjęcia do weryfikacji: 0")
        self.error_var.set("Błędy usług: 0")
        for variable in self.summary_vars.values():
            variable.set("—")
        set_button(self.approve_btn, enabled=False)
        set_button(self.report_btn, enabled=False)
        # Ustawiamy folder roboczy na katalog wskazanych zdjęć, aby podgląd,
        # raport i bezpieczna zmiana nazw pracowały na właściwych plikach.
        folder = paths[0].parent
        if folder != PHOTO_FOLDER:
            self._set_photo_folder(folder)
        _save_last_photo_folder(folder)
        self.active_photo_folder = Path(folder).resolve()
        self.selected_photo_paths = sorted(paths, key=lambda p: p.name.casefold())
        self._last_counts = {}  # 19.01: „z GPS / bez GPS” dotyczy dopiero następnej analizy
        self.status_var.set(f"Wybrano {len(self.selected_photo_paths)} zdjęć do analizy")
        self._set_status_tone("")
        self.add_log(f"Wybrano {len(self.selected_photo_paths)} zdjęć do zmiany nazw.")

    def _set_photo_folder(self, selected):
        _configure_photo_paths(selected)
        _save_last_photo_folder(PHOTO_FOLDER)
        self.active_photo_folder = PHOTO_FOLDER.resolve()
        self._last_counts = {}

    def choose_folder(self):
        selected = QFileDialog.getExistingDirectory(
            self.root, "Wybierz folder ze zdjęciami JPG/JPEG",
            str(PHOTO_FOLDER) if PHOTO_FOLDER.is_dir() else str(_default_photo_folder()),
            options=FILE_DIALOG_OPTIONS | QFileDialog.Option.ShowDirsOnly,
        )
        if not selected:
            return
        _configure_photo_paths(selected)
        _save_last_photo_folder(PHOTO_FOLDER)
        self.active_photo_folder = PHOTO_FOLDER.resolve()
        self.selected_photo_paths = None
        self._last_counts = {}
        self.status_var.set(f"Wybrany folder: {PHOTO_FOLDER}")
        self.add_log(f"Wybrano folder zdjęć: {PHOTO_FOLDER}")
        self.add_log(f"Dane robocze programu: {DATA_FOLDER}")

    def _active_rename_review(self):
        review = getattr(self, "rename_review", None)
        if review is None:
            return None
        if not isValid(review) or review._closed:
            self.rename_review = None
            return None
        if not isValid(review.search) or not all(isValid(field) for field in review.fields):
            self.rename_review = None
            review.close()
            return None
        return review

    def open_rename_review(self):
        if not RESULTS_FILE.exists():
            self.add_log("Brak wyników analizy. Najpierw uruchom analizę zdjęć.")
            self.status_var.set("Brak danych do podglądu.")
            return
        review = self._active_rename_review()
        if review is not None:
            review.window.show()
            review.window.raise_()
            review.window.activateWindow()
            return
        try:
            self.rename_review = Workbench(self, WorkbenchBackend(self))
            self.rename_review.show()
        except (OSError, RuntimeError, ValueError) as exc:
            self.status_var.set(f"Nie można otworzyć kolejki: {exc}")

    def open_folder(self):
        """Otwiera w Eksploratorze Windows folder używany w bieżącej operacji."""
        import os
        folder = Path(
            getattr(self, "active_photo_folder", PHOTO_FOLDER) or PHOTO_FOLDER
        ).resolve()
        if folder.is_dir():
            try:
                os.startfile(str(folder))
                self.add_log(f"Otwarto folder zdjęć w Eksploratorze: {folder}")
                self.status_var.set(f"Otworzono folder: {folder}")
            except Exception as exc:
                self.add_log(f"Nie udało się otworzyć folderu {folder}: {exc}")
                self.status_var.set("Nie udało się otworzyć folderu zdjęć.")
        else:
            self.add_log(f"Nie znaleziono folderu: {folder}")
            self.status_var.set("Folder zdjęć nie istnieje.")

    def start(self):
        if self.running:
            return
        if not PHOTO_FOLDER.is_dir():
            self.add_log(f"Nie znaleziono folderu zdjęć: {PHOTO_FOLDER}. Wybierz poprawny folder.")
            self.status_var.set("Nie znaleziono folderu zdjęć.")
            return
        review = self._active_rename_review()
        if review is not None:
            self.rename_review = None
            review.window.close()
        self.correlation_context = None
        self._active_place_fallback = bool(self.place_fallback.get())
        self.running = True
        self._refresh_recent_works()  # 14.0: „Kontynuuj” nieaktywne w trakcie analizy
        self.progress_panel.show()
        self.progress.reset()
        self.count_var.set("0 / 0")
        self._active_name_model = NameModel(**{k: getattr(self.name_model, k) for k in
                                               ("order", "country", "camera", "fid", "note", "auto_review")})
        self._active_naming_order = self._active_name_model.order
        self._active_include_country = self._active_name_model.country
        self.approve_btn.hide()
        self.stage_label.setText("Przygotowanie zdjęć…")
        for value in self.summary_vars.values():
            value.set("—")
        self._active_search_radius = int(self.search_radius_var.get())
        self._active_online_lookup = bool(self.online_lookup_var.get())
        set_button(self.approve_btn, enabled=False)
        self.cancel_event = threading.Event()
        self.pause_event.set()
        set_button(self.start_btn, enabled=False)
        set_button(self.pause_btn, enabled=True, text="Wstrzymaj")
        set_button(self.stop_btn, enabled=True)
        self.pause_btn.show()
        self.stop_btn.show()
        self.hard_row.hide()
        set_button(self.clear_cache_btn, enabled=False)
        set_button(self.report_btn, enabled=False)
        set_button(self.select_photos_btn, enabled=False)
        self.status_var.set("Przygotowanie zdjęć…")
        self._set_status_tone("running")
        self.hard_progress.setMaximum(1)
        self.hard_progress.setValue(0)
        self.hard_progress_label.set("Sprawdzenie konkurencji w OSM")
        self.worker = threading.Thread(target=self._worker, daemon=True)
        try:
            self.worker.start()
        except RuntimeError as exc:
            self._set_idle("Nie udało się uruchomić analizy.", "error")
            self.add_log(f"Błąd uruchamiania analizy: {exc}")

    def toggle_pause(self):
        if self.pause_event.is_set():
            self.pause_event.clear()
            set_button(self.pause_btn, text="Wznów")
            self.status_var.set("Analiza wstrzymana — kliknij „Wznów”, aby kontynuować.")
            self._set_status_tone("partial")
        else:
            self.pause_event.set()
            set_button(self.pause_btn, text="Wstrzymaj")
            self.status_var.set("Wznawianie analizy…")
            self._set_status_tone("running")

    def stop(self):
        if not self.running:
            return
        self.cancel_event.set()
        self.pause_event.set()
        set_button(self.stop_btn, enabled=False)
        set_button(self.pause_btn, enabled=False)
        self.add_log("Zatrzymaj: przerwano oczekiwanie na kolejne odpowiedzi.")
        self.status_var.set("Zatrzymywanie — zapisuję dotychczasowe wyniki…")
        self._set_status_tone("partial")

    def _wait_if_paused(self):
        while not self.pause_event.wait(0.2):
            if self.cancel_event.is_set():
                return False
        return not self.cancel_event.is_set()

    def _wait_for_nominatim(self):
        while self._wait_if_paused():
            remaining = self._next_nominatim_at - time.monotonic()
            if remaining <= 0:
                self._next_nominatim_at = time.monotonic() + NOMINATIM_DELAY
                return True
            if self.cancel_event.wait(min(remaining, 0.1)):
                break
        return False

    def _pause_online_after_error(self, service, error):
        self._online_failures[service] += 1
        retry_after = isinstance(error, urllib.error.HTTPError) and error.headers and error.headers.get("Retry-After")
        if not (service_refused(error) or retry_after or self._online_failures[service] >= SERVICE_FAILURE_LIMIT):
            return False
        self._online_retry_at[service] = time.monotonic() + service_retry_delay(error)
        self._online_failures[service] = 0
        self.events.put(("log", f"{service}: przerwa po błędach usługi."))
        return True

    def _refresh_counts_from_report(self, folder, *, emit=False):
        if folder != PHOTO_FOLDER or not RESULTS_FILE.is_file():
            return 0
        try:
            rows = _csv_rows(RESULTS_FILE)
            renamed = completed_renames(folder)
        except (OSError, UnicodeError) as exc:
            self.events.put(("log", f"Nie można odczytać podsumowania: {exc}"))
            return 0
        gps = {row["GPS"] for row in rows if row.get("GPS")}
        pending = [row for row in rows if row.get("Oryginalna nazwa") not in renamed]
        confirmed = [row for row in rows if row.get("Zweryfikowano") == "TAK"]
        confirmed_pending = sum(row.get("Zweryfikowano") == "TAK" for row in pending)
        counts = {
            "photos": len(rows),
            "gps": sum(bool(row.get("GPS")) for row in rows),
            "locations": len(gps),
            "proposed": sum(bool(row.get("Kandydaci adresowi JSON") or row.get("Kandydaci GUGiK JSON")
                                 or row.get("Kandydaci")
                                 or row.get("Proponowana ulica")) for row in pending
                            if row.get("Zweryfikowano") != "TAK"),
            "confirmed": len(confirmed),
            "confirmed_full": sum(row.get("Adres kompletny") == "TAK" for row in confirmed),
            "renamed": len(rows) - len(pending),
            "review_photos": len(pending) - confirmed_pending,
            "prg": len({row["GPS"] for row in rows if row.get("Propozycja PRG") == "TAK"}),
            "paused": len({row["GPS"] for row in rows if row.get("Online pominięte")}),
            "cached": len({row["GPS"] for row in rows if row.get("Trafienie z cache") == "TAK"}),
        }
        counts["no_gps"] = counts["photos"] - counts["gps"]
        counts["cameras"] = len({row.get("ID aparatu") for row in rows
                                 if row.get("ID aparatu") and row.get("ID aparatu") != "APARAT_NIEZNANY"})
        if emit:
            self.events.put(("summary", counts))
        else:
            self._set_summary(counts)
        return counts["review_photos"]

    def _set_summary(self, counts):
        self._last_counts = dict(counts)
        if not self.running:
            self._refresh_photo_tile(counts)
        for key, value in counts.items():
            if key in self.summary_vars:
                self.summary_vars[key].set(str(value))
        if "cached" in counts:
            self.cache_var.set(f"Lokalizacje z propozycją z cache: {counts['cached']}")
        if "review_photos" in counts:
            self.review_var.set(f"Zdjęcia do weryfikacji: {counts['review_photos']}")

    def _foreign_areas(self, points, radius, status):
        """19.0: okolice zdjęć spoza Polski — {klucz: (pliki z adresami, wersja)}. Pobiera tylko to, czego nie ma na dysku;
        gdzie nie ma adresu w promieniu, dociąga nazwy ulic i miejsc. Po dwóch nieudanych próbach nie czeka na resztę."""
        data = foreign_data.from_settings(load_json(USER_SETTINGS_FILE, {}))
        places = {key: (point, code) for key, point in points.items() if (code := foreign_data.abroad(*point))}
        out, failures = {}, 0

        def ensure(kinds, point, code):
            nonlocal failures
            if failures >= 2:
                return all(data.has_area(kind, *point) for kind in kinds)
            stop = self.cancel_event.is_set

            def work():
                whole = data.path(code, "adresy").is_file()
                data.warm([kind for kind in kinds if not (whole and kind == "adresy")], *point, cancelled=stop)
                return all([data.ensure_area(kind, *point, country=code, cancelled=stop) for kind in kinds])
            try:
                return self.network_wait.call("Dane zagraniczne", self.cancel_event, work)
            except WaitCancelled:
                raise
            except Exception as exc:
                failures += 1
                log_error(f"Dane zagraniczne {code}: {exc}")
                self.events.put(("log", f"Dane zagraniczne: {exc}"))
                return False

        for index, (key, (point, code)) in enumerate(places.items(), 1):
            if not self._wait_if_paused():
                break
            if data.online and failures < 2:
                status(f"Zdjęcia z zagranicy: adresy i nazwy okolicy {index}/{len(places)}"
                       + (" · pierwszy raz może potrwać 1–2 minuty" if index == 1 and not data.has_area("miejscowosci", *point)
                          else ""))
            try:
                ready = bool(foreign_data.COUNTRIES[code][1]) and ensure(("miejscowosci", "adresy"), point, code)
                files = []
                if ready:
                    whole = data.path(code, "adresy")
                    files = [whole] if whole.is_file() else [p for p in data.databases("adresy")
                                                             if p.name == foreign_data.AREA_FILE]
                found = [item for path in files for item in prg_candidates(path, *point, radius_m=radius)]
                if not found:
                    ensure(("miejscowosci", "drogi", "nazwy"), point, code)
            except WaitCancelled:
                break
            except (OSError, sqlite3.Error) as exc:
                self.events.put(("log", f"Dane zagraniczne: {exc}"))
                continue
            if files:
                stamp = files[0].stat().st_mtime_ns if files[0].name != foreign_data.AREA_FILE else data.catalog.state.get("release", "")
                out[key] = (files, f"zagranica-v1|{code}|{foreign_data.spelling()}|{files[0].name}|{stamp}|{bool(found)}")
        if failures >= 2:
            status("Brak połączenia z danymi zagranicznymi (internet albo zapora) — analizuję dalej bez brakujących okolic.")
        return out

    def _worker(self):
        cancelled = self.cancel_event

        def online_request(service, func, deadline, budget=ONLINE_REQUEST_BUDGET):
            return self.network_wait.call(service, cancelled, func,
                                          deadline=min(deadline, time.monotonic() + budget))

        try:
            photos = (
                list(self.selected_photo_paths)
                if self.selected_photo_paths is not None
                else sorted(p for p in PHOTO_FOLDER.iterdir()
                            if p.is_file() and p.suffix.lower() in EXTENSIONS)
            )
            if self.selected_photo_paths is not None:
                journal = load_rename_journal(PHOTO_FOLDER)
                renamed_paths = {item["original"]: PHOTO_FOLDER / item["target"]
                                 for item in _completed_rename_items(PHOTO_FOLDER, journal)}
                photos = [path if path.is_file() else renamed_paths.get(path.name, path) for path in photos]
                missing = sum(not path.is_file() for path in photos)
                if missing:
                    self.events.put(("log", f"Pominięto brakujące pliki: {missing}."))
                photos = list(dict.fromkeys(path for path in photos if path.is_file()))
            if not photos:
                raise RuntimeError("Nie znaleziono zdjęć JPG/JPEG")
            self.events.put(("log", f"Znaleziono {len(photos)} zdjęć. Odczytuję EXIF — bez połączeń internetowych."))
            photo_data, groups, camera_signatures = [], {}, set()
            for i, path in enumerate(photos, 1):
                if self.cancel_event.is_set():
                    break
                try:
                    dt, gps, camera = read_photo(path)
                except Exception as exc:
                    log_error(f"EXIF {path.name}: {exc}")
                    dt, gps, camera = None, None, {"make": "", "model": "", "serial": "", "artist": ""}
                photo_data.append((path, dt, gps, camera))
                signature = camera_signature(camera)
                if signature:
                    camera_signatures.add(signature)
                if gps:
                    groups.setdefault(coord_key(*gps), gps)
                if i % 25 == 0 or i == len(photos):
                    self.events.put(("log", f"Odczyt EXIF: {i}/{len(photos)} zdjęć"))
                    self.events.put(("progress", i, len(photos), "Odczyt danych EXIF"))
            if self.cancel_event.is_set():
                self.events.put(("finished", "Przerwano podczas odczytu EXIF"))
                return
            self._tracks_from_folder(photo_data)

            cache_path = DATA_FOLDER / "adresy_cache_v8.json"
            cache = load_json(cache_path, {})
            old_caches = [load_json(path, {}) for path in (CACHE_V7, CACHE_V6, CACHE_V5, CACHE_V4,
                                                          CACHE_V3, CACHE_V2, LEGACY_CACHE)]
            requested = self._active_search_radius
            competition = min(200, max(50, requested + 8))
            prg_radius = max(requested, competition, VIEW_POOL_M)
            overpass_radius = next(value for value in SEARCH_RADIUS_OPTIONS if value >= competition)
            region_paths = {}
            region_keys = {}
            boundary_error = False
            inland = set()
            if groups:
                try:
                    regions = Regions(PRG_BOUNDARIES)
                    region_keys = {key: regions.near(*point, prg_radius) for key, point in groups.items()}
                    inland = {key for key, point in groups.items() if regions.near(*point, 0)}
                except (OSError, ValueError, KeyError) as exc:
                    self.events.put(("log", f"Granice PRG niedostępne: {exc}"))
                    boundary_error = True

            def prg_status(message):
                if not cancelled.is_set():
                    self.events.put(("status", message))
                    self.events.put(("stage", message))  # 18.1: pasek mówi, na co program czeka
                    self.events.put(("log", message))

            requested_regions = sorted(set().union(*region_keys.values()))
            missing_regions = []
            for code in requested_regions:
                if not self._wait_if_paused():
                    break
                try:
                    folder = data_directory()
                    existing = folder / f"prg-{code}.sqlite"
                    if existing.is_file():
                        region_paths[code] = existing
                    else:
                        region_paths[code] = self.network_wait.call(
                            "PRG", cancelled,
                            lambda region=code: ensure_region(folder, region, prg_status, cancelled.is_set))
                except WaitCancelled:
                    break
                except (OSError, ValueError, sqlite3.Error, ImportError, ET.ParseError, BadZipFile) as exc:
                    if not self.cancel_event.is_set():
                        missing_regions.append(REGION_NAMES[code])
                        prg_status(f"Nie udało się przygotować PRG · {REGION_NAMES[code]}: {exc}")
            if cancelled.is_set():
                message = "Przebieg zatrzymany przed zakończeniem przygotowania PRG."
                if RESULTS_FILE.is_file():
                    message += " Zachowano wcześniejszy raport."
                self.events.put(("finished", message, "done"))
                return
            foreign = self._foreign_areas({key: point for key, point in groups.items() if key not in inland},
                                          prg_radius, prg_status)
            region_versions = {code: f"{code}:{path.stat().st_mtime_ns}" for code, path in region_paths.items()}
            seed_version = str(PRG_PATH.stat().st_mtime_ns) if PRG_PATH.is_file() else ""
            results = {}
            previous_sources = {}
            errors = queries = osm_checked = online_checked = online_deferred = 0
            attempts_by_service = collections.Counter()
            started_online = self._active_online_lookup
            count = len(groups)
            dirty = False

            def record(candidates, radius, *, covered, version="", place=""):
                return {"status": "ok_candidates" if candidates else "ok_empty",
                        "checked_radius_m": radius, "coverage_known": covered, "truncated": False,
                        "source_version": version, "fetched_at": datetime.now().isoformat(timespec="seconds"),
                        "candidates": candidates, "place_name": place}

            def evaluate_location(key, gps, sources, *, skipped="", osm_error=False):
                osm_candidates = sources.get("overpass", {}).get("candidates", [])
                evaluation_sources = dict(sources)
                nominatim = sources.get("nominatim", {})
                place = nominatim.get("place_name")
                if place and osm_candidates:
                    evaluation_sources["overpass"] = {**sources["overpass"], "candidates": [
                        item if item["city"] else {**item, "city": place, "geometry": "hint"}
                        for item in osm_candidates
                    ]}
                old_key = f"{gps[0]:.5f},{gps[1]:.5f}"
                if not any(value.get("candidates") for value in evaluation_sources.values()):
                    for old_cache in old_caches:
                        old = old_cache.get(old_key)
                        if not isinstance(old, dict):
                            continue
                        hints = list(old.get("candidates") or [])
                        parts = old.get("parts") or ()
                        if complete(parts) and old.get("distance_m") not in ("", None):
                            hints.append(dict(zip(("city", "street", "number"), parts),
                                              distance_m=old["distance_m"], geometry="hint"))
                        if hints:
                            evaluation_sources["legacy"] = {"status": "legacy_unknown_radius",
                                "candidates": [{**item, "geometry": "hint"} for item in hints]}
                            break
                result = evaluate(evaluation_sources, requested, online=started_online, osm_error=osm_error)
                cached_candidates = previous_sources[key]
                result["cached"] = any(
                    address_key((item["city"], item["street"], item["number"])) in cached_candidates
                    for item in result["candidates"]
                )
                result["prg"] = any(item["distance_m"] <= requested
                                    for item in sources.get("prg", {}).get("candidates", []))
                # 12.0: zapas punktów adresowych do 60 m — dla kierunku zdjęcia (budynek dalej, ale w kadrze).
                pool = {}
                for provider in ("prg", "overpass"):
                    for item in evaluation_sources.get(provider, {}).get("candidates", []):
                        if item.get("lat") is None or item.get("geometry") != "point" or item["distance_m"] > VIEW_POOL_M:
                            continue
                        pool_key = address_key((item["city"], item["street"], item["number"]))
                        if pool_key not in pool or item["distance_m"] < pool[pool_key]["distance_m"]:
                            pool[pool_key] = {**item, "provider": provider}
                result["pool"] = sorted(pool.values(), key=lambda item: item["distance_m"])
                distance = result.get("distance_m")
                required = (max(distance + 8, 1.5 * distance) if distance <= NUMBER_LIMIT_M else distance + 8
                            ) if isinstance(distance, (int, float)) else competition
                result["coverage_source"] = " + ".join(label for provider, label in
                    (("prg", "Rejestr adresów" if key in foreign else "Pełny PRG"), ("overpass", "Overpass"))
                    if covers(evaluation_sources.get(provider, {}), required)) or "Brak potwierdzenia"
                result["online_skipped"] = skipped
                return result

            local_start = time.monotonic()
            if started_online:
                for service, until in self._online_retry_at.items():
                    if until > local_start:
                        self.events.put(("log", f"{service}: aktywna przerwa na początku analizy. Pozostało {math.ceil(until - local_start)} s."))
            for index, (key, gps) in enumerate(groups.items(), 1):
                if not self._wait_if_paused():
                    break
                sources = {name: value for name, value in cache.get(key, {}).items() if isinstance(value, dict)}
                previous_sources[key] = {
                    address_key((item.get("city"), item.get("street"), item.get("number")))
                    for value in sources.values() for item in value.get("candidates", [])
                    if isinstance(item, dict)
                    and isinstance(item.get("distance_m"), (int, float))
                    and 0 <= item["distance_m"] <= requested
                }
                codes = sorted(region_keys.get(key, ()))
                versions = [region_versions[code] for code in codes if code in region_versions]
                databases = [region_paths[code] for code in codes if code in region_paths]
                if seed_version and ("28" in codes and "28" not in region_paths or boundary_error):
                    versions.append("28-seed:" + seed_version)
                    databases.append(PRG_PATH)
                abroad_files, abroad_version = foreign.get(key, ((), ""))  # 19.0: rejestr adresów innego kraju
                databases.extend(abroad_files)
                if abroad_version:
                    versions.append(abroad_version)
                prg_version = "coverage-v1|" + "|".join(versions) if versions else ""
                covered = (key in inland and bool(codes) and all(code in region_paths for code in codes)
                           or bool(abroad_version))
                previous_prg = sources.get("prg", {})
                if prg_version and (previous_prg.get("source_version") != prg_version
                                    or (previous_prg.get("checked_radius_m") or 0) < prg_radius
                                    or previous_prg.get("coverage_known") != covered):
                    try:
                        candidates = [candidate for database in databases
                                      for candidate in prg_candidates(database, *gps, radius_m=prg_radius)]
                        sources["prg"] = record(candidates, prg_radius, covered=covered, version=prg_version)
                    except (OSError, sqlite3.Error) as exc:
                        sources.pop("prg", None)
                        dirty = True
                        self.events.put(("log", f"Nie można odczytać PRG: {exc}"))
                    else:
                        dirty = True
                if not prg_version and sources.pop("prg", None) is not None:
                    dirty = True
                cache[key] = sources
                results[key] = evaluate_location(key, gps, sources)
                self.events.put(("progress", index, count, "Sprawdzone lokalizacje lokalne"))

            decisions = persisted_decisions(PHOTO_FOLDER, photo_data)
            self._write_report(photo_data, results, decisions)
            self._refresh_counts_from_report(PHOTO_FOLDER, emit=True)
            self.events.put(("log", f"Etap lokalny: {time.monotonic() - local_start:.2f} s."))
            online_start = time.monotonic()
            deadline = online_start + ONLINE_BUDGET_SECONDS
            if started_online and not self.cancel_event.is_set():
                self.events.put(("local_ready",))
                for key, gps in groups.items():
                    if not self._wait_if_paused():
                        break
                    sources = cache[key]
                    previous = results[key]
                    skipped = ""
                    osm_error = False
                    queries_before = queries
                    errors_before = errors
                    cached_osm = sources.get("overpass", {})
                    reason = previous.get("review_reason", "")
                    # A near tie or unsuitable geometry needs a human decision.
                    # At a wider radius, refresh prior OSM coverage when insufficient.
                    needs_osm = ((cached_osm.get("checked_radius_m") or 0) < overpass_radius
                                 and (bool(cached_osm) or not previous["candidates"]
                                      or reason in {"Ulica bez potwierdzonego zasięgu konkurencji",
                                                    "Niepełny zasięg sprawdzenia numeru",
                                                    "Tylko PRG — brak potwierdzonego pokrycia obszaru"}))
                    if needs_osm:
                        if time.monotonic() < self._online_retry_at.get("Overpass", 0):
                            skipped = "Przerwa Overpass"
                        elif time.monotonic() >= deadline:
                            skipped = "Budżet czasu online"
                        else:
                            queries += 1
                            attempts_by_service["Overpass"] += 1
                            try:
                                area_budget = (35 if overpass_area().needs_fetch(*gps, overpass_radius)
                                               else ONLINE_REQUEST_BUDGET)
                                candidates = online_request("Overpass",
                                    lambda point=gps: overpass_candidates(*point, radius_m=overpass_radius), deadline,
                                    area_budget)
                                sources["overpass"] = record(candidates, overpass_radius, covered=True)
                            except WaitCancelled:
                                break
                            except Exception as exc:
                                errors += 1
                                osm_error = True
                                self._pause_online_after_error("Overpass", exc)
                                log_error(f"Overpass {key}: {exc}")
                                self.events.put(("log", f"Overpass: {exc}"))
                            else:
                                self._online_failures["Overpass"] = 0
                                dirty = True

                    osm_candidates = sources.get("overpass", {}).get("candidates", [])
                    needs_hint = ("nominatim" not in sources
                                  and (any(not item["city"] for item in osm_candidates)
                                       or (self._active_place_fallback and not previous["candidates"]
                                           and not osm_candidates)))
                    if needs_hint:
                        if time.monotonic() < self._online_retry_at.get("Nominatim", 0):
                            skipped = skipped or "Przerwa Nominatim"
                        elif time.monotonic() >= deadline:
                            skipped = skipped or "Budżet czasu online"
                        elif self._wait_for_nominatim():
                            if time.monotonic() >= deadline:
                                skipped = skipped or "Budżet czasu online"
                            else:
                                queries += 1
                                attempts_by_service["Nominatim"] += 1
                                try:
                                    value = online_request("Nominatim",
                                        lambda point=gps: reverse_lookup(*point, radius_m=200), deadline)
                                    parts = value.get("parts", ())
                                    hints = []
                                    if complete(parts):
                                        hints.append(dict(zip(("city", "street", "number"), parts),
                                                          distance_m=value.get("distance_m"), geometry="hint"))
                                    sources["nominatim"] = record(hints, 0, covered=False,
                                                                  place=value.get("place_name", ""))
                                    sources["nominatim"]["truncated"] = True
                                except WaitCancelled:
                                    results[key] = evaluate_location(key, gps, sources)
                                    break
                                except Exception as exc:
                                    errors += 1
                                    self._pause_online_after_error("Nominatim", exc)
                                    log_error(f"Nominatim {key}: {exc}")
                                else:
                                    self._online_failures["Nominatim"] = 0
                                    dirty = True
                    results[key] = evaluate_location(key, gps, sources, skipped=skipped, osm_error=osm_error)
                    if skipped or errors > errors_before:
                        online_deferred += 1
                    elif queries > queries_before or cached_osm or sources.get("nominatim"):
                        online_checked += 1
                    osm_checked += int((sources.get("overpass", {}).get("checked_radius_m") or 0) >= overpass_radius)
                    self.events.put(("coverage", osm_checked, count, queries))
                self._write_report(photo_data, results, decisions)
            if dirty:
                save_json(cache_path, cache)

            self.correlation_context = (Path(PHOTO_FOLDER), photo_data, results, decisions)
            remaining = self._refresh_counts_from_report(PHOTO_FOLDER, emit=True)
            self.events.put(("stats", errors))
            if started_online:
                services = (f"Overpass: {attempts_by_service['Overpass']}, "
                            f"Nominatim: {attempts_by_service['Nominatim']}")
                self.events.put(("log", f"Etap online: {time.monotonic() - online_start:.2f} s · "
                                        f"próby HTTP: {queries} ({services})."))
            skipped_online = any(result["online_skipped"] for result in results.values())
            if self.cancel_event.is_set():
                final_msg = "Przebieg zatrzymany — zapisano dostępne wyniki."
            elif skipped_online or errors:
                attempts = f"Próby HTTP: {queries}." if queries else "Bez nowych zapytań online."
                final_msg = ("Przebieg zakończony — część sprawdzeń online odłożono lub zakończyła się błędem. "
                             f"{attempts} Otwórz podgląd albo ponów wyszukiwanie później.")
            else:
                final_msg = "Analiza zakończona — otwórz podgląd i zatwierdź propozycje."
                if started_online and remaining and requested < max(SEARCH_RADIUS_OPTIONS):
                    final_msg += " Możesz też zwiększyć promień i wyszukać ponownie."
            if started_online:
                final_msg += (f" Lokalizacje online: sprawdzone {online_checked}, odłożone lub z błędem {online_deferred}."
                              f" Łącznie lokalizacji GPS: {count}.")
            if missing_regions:
                final_msg += " Brak paczek PRG: " + ", ".join(missing_regions) + "."
            self.events.put(("finished", final_msg, "done"))
        except Exception as exc:
            log_error(f"BŁĄD GŁÓWNY: {exc}")
            self.events.put(("fatal", str(exc)))

    def _country_for(self, gps):
        """12.0: nazwa kraju do nazwy pliku albo "" (kraj tylko poza Polską, chyba że włączono „Kraj”)."""
        if not gps:
            return ""
        if getattr(self, "_country_regions", None) is None:
            try:
                self._country_regions = Regions(PRG_BOUNDARIES) if PRG_BOUNDARIES.is_file() else False
            except Exception:
                self._country_regions = False
        country = country_at(gps[0], gps[1], COUNTRIES_PATH, self._country_regions or None)
        always = getattr(self, "_active_include_country", self.name_model.country)
        return country if country and (always or country != HOME_COUNTRY) else ""

    def _fid_for(self, address, for_name=True):
        """14.0: fid budynku z listy (tylko gdy adres jest na wczytanej liście; do nazwy — gdy pole „fid” włączone)."""
        model = getattr(self, "_active_name_model", None) or self.name_model
        project = getattr(self, "project", None)
        if (for_name and not model.fid) or project is None or not address or not address[-1]:
            return ""
        entry = project.objects.match(*address)
        if not entry:
            return ""
        entry_id = str(entry.get("id") or "")
        return "" if entry_id == f"W{entry.get('row')}" else entry_id  # „W12” = numer wiersza, nie fid

    def _preview_address_filename(self, path, dt, camera, address, gps=None, note="", note_in_name=True):
        model = getattr(self, "_active_name_model", None) or self.name_model
        place = [part for part in (proper_polish_name(address[0]), proper_polish_name(address[1]),
                                   filename_part(address[2])) if part]
        when = [dt.strftime("%Y-%m-%d"), dt.strftime("%H-%M")] if dt else ["Brak_daty", "00-00"]
        parts = model.compose(date=when[0], time=when[1], place=place, country=self._country_for(gps),
                              fid=self._fid_for(tuple(place)) if len(place) == 3 else "",
                              note=note_filename_part(note), note_in_name=note_in_name, camera=camera_filename_label(camera))
        return " - ".join(parts + ["001"]) + path.suffix.lower()

    def _update_camera_stats(self, rows, frozen):
        """12.1: statystyki aparatów w katalogu programu (każde zdjęcie liczone raz)."""
        stats = CameraStats()
        for row in rows:
            camera, source, decision, gps = row["camera"], row["source"], row["decision"], row["gps"]
            distance = None
            if decision.get("confirmed") and gps and decision.get("applied"):
                wanted = address_key(decision["applied"])
                for item in (*source.get("candidates", []), *source.get("pool", [])):
                    if (item.get("lat") is not None and item.get("provider") not in ("SĄSIEDNIE", "GPX")
                            and address_key((item.get("city"), item.get("street"), item.get("number"))) == wanted):
                        distance = round(haversine(gps[0], gps[1], item["lat"], item["lon"]), 1)
                        break
            stats.record(photo_key(row["dt"], camera, gps), camera=row["camera_label"] or "Nieznany aparat",
                         when=row["dt"], has_gps=bool(gps), has_direction=camera.get("direction_deg") is not None,
                         fix_age_s=camera.get("gps_fix_age_s"), frozen=row["path"] in frozen,
                         accuracy_m=camera.get("gps_error_m"), certain=source.get("shadow_kind") == "full",
                         confirmed_distance_m=distance)
        stats.save()

    # ------------------------------------------------------------------ 15.1: zmiana kolejności w nazwach
    def show_reorder(self):
        folder = PHOTO_FOLDER.parent if PHOTO_FOLDER.name.casefold() == DATA_FOLDER_NAME.casefold() else PHOTO_FOLDER
        dialog = ReorderDialog(self.root, folder if folder.is_dir() else None, "date_place",
                               apply=self._reorder_apply, undo=self._reorder_undo,
                               undo_count=self._reorder_undo_count, choose_folder=self._reorder_choose_folder)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.exec()

    def _reorder_choose_folder(self, parent, current):
        start = str(current) if current else str(_default_photo_folder())
        chosen = QFileDialog.getExistingDirectory(parent, "Wybierz folder ze zdjęciami", start,
                                                  options=FILE_DIALOG_OPTIONS)
        if not chosen:
            return None
        chosen = Path(chosen)
        return chosen.parent if chosen.name.casefold() == DATA_FOLDER_NAME.casefold() else chosen

    @staticmethod
    def _reorder_undo_count(folder):
        try:
            return len(_latest_undoable_items(Path(folder), load_rename_journal(Path(folder)))[1])
        except (OSError, RuntimeError):
            return 0

    def _reorder_apply(self, folder, pairs):
        folder = Path(folder)
        rows = [{"_original": old, "_target": new} for old, new in pairs]
        note = ""
        try:
            transaction = execute_rename_transaction(folder, rows, kind="reorder")
        except RenameSkipped as exc:  # 18.1: zmienione nazwy i tak trzeba przenieść do QGIS i Excela
            transaction = exc.transaction
            note = f" Pominięte, bo otwarte w innym programie: {len(exc.skipped)}."
        names = {item["original"]: item["target"] for item in transaction["items"] if item.get("status") == "RENAMED"}
        self.add_log(f"Zmieniono kolejność w nazwach: {len(names)} {quantity_pl(len(names))} ({folder.name}).")
        return f"Zmieniono kolejność: {len(names)} {quantity_pl(len(names))}." + note + self._after_names_changed(folder, names, True)

    def _reorder_undo(self, folder):
        folder = Path(folder)
        result = undo_last_rename_transaction(folder)
        names = {item["original"]: item["target"] for item in result.get("items", []) if item.get("status") == "RENAMED"}
        self.add_log(f"Cofnięto ostatnią zmianę nazw: {len(names)} {quantity_pl(len(names))} ({folder.name}).")
        return (f"Cofnięto: {len(names)} {quantity_pl(len(names))}."
                + self._after_names_changed(folder, names, result.get("kind") == "reorder"))

    def _after_names_changed(self, folder, names, renamed):
        """15.1: po zmianie kolejności (albo jej cofnięciu) — nowe nazwy w pliku QGIS, w postępie listy i w Excelu."""
        from name_order import rename_geopackage
        notes = []
        try:
            fixed = rename_geopackage(folder / DATA_FOLDER_NAME / GEOPACKAGE_NAME, names)
            if fixed:
                notes.append(f"QGIS ✔ {fixed}")
        except Exception as exc:
            log_error(f"Plik QGIS po zmianie kolejności: {exc}")
            notes.append("QGIS: zamknij projekt w QGIS i zapisz plik ponownie")
        if self.project is not None:
            try:
                if self.project.mark_renamed(names, renamed=renamed):
                    self.project.save()
                    notes.append(self.save_documentation_excel())
            except (OSError, ValueError, KeyError) as exc:
                log_error(f"Postęp listy po zmianie kolejności: {exc}")
        if folder == PHOTO_FOLDER:
            self._refresh_counts_from_report(folder)
        notes = [note for note in notes if note]
        return (" " + " · ".join(notes)) if notes else ""

    def show_camera_stats(self):
        stats = CameraStats()
        rows = stats.summary()
        dialog = QDialog(self.root)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle("Statystyki aparatów")
        dialog.resize(1100, 360)
        layout = QVBoxLayout(dialog)
        info = QLabel("Zbiorcze dane ze wszystkich analiz (każde zdjęcie liczone raz). "
                      "„Odległość od zatwierdzonego adresu” to najlepsza miara celności GPS telefonu — "
                      "liczona dla zdjęć, których adres zatwierdziłeś.")
        info.setWordWrap(True)
        layout.addWidget(info)
        table = QTableWidget(len(rows), len(STATS_COLUMNS))
        # 12.5: krótkie nagłówki w dwóch wierszach, wyśrodkowane; pełna nazwa w podpowiedzi po najechaniu.
        for c, (key, title) in enumerate(STATS_COLUMNS):
            head = QTableWidgetItem(STATS_SHORT_TITLES.get(key, title))
            head.setToolTip(title)
            head.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setHorizontalHeaderItem(c, head)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setWordWrap(False)
        for r, row in enumerate(rows):
            for c, (key, _) in enumerate(STATS_COLUMNS):
                value = row[key]
                item = QTableWidgetItem("" if value is None else str(value))
                if key != "aparat":
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(r, c, item)
        header = table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setMinimumSectionSize(72)
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(table, 1)
        if not rows:
            layout.addWidget(QLabel("Brak danych — statystyki powstają podczas analizy zdjęć."))
        actions = QHBoxLayout()
        layout.addLayout(actions)
        button(actions, "Otwórz folder statystyk",
               lambda: (stats.root.mkdir(parents=True, exist_ok=True),
                        QDesktopServices.openUrl(QUrl.fromLocalFile(str(stats.root)))))
        actions.addStretch()
        from qt_help import help_button
        actions.addWidget(help_button(dialog, "Statystyki aparatów"))
        button(actions, "Zamknij", dialog.close)
        dialog.show()

    # --- 12.1: trasa GPX ---------------------------------------------------------------------------
    def _load_saved_track(self):
        """12.4: kilka plików GPX; „gpx_choice” — wybrany plik albo pusto = wszystkie trasy."""
        saved = load_json(USER_SETTINGS_FILE, {})
        paths = saved.get("gpx_paths") or ([saved["gpx_path"]] if saved.get("gpx_path") else [])
        self.track_paths = [path for path in paths if Path(path).is_file()]
        folder = saved.get("gpx_folder") or ""
        self.track_folder = folder if folder and Path(folder).is_dir() else ""
        self.track_choice = saved.get("gpx_choice", "") if saved.get("gpx_choice", "") in self.track_paths else ""
        self.plan_paths = [path for path in saved.get("plan_paths") or [] if Path(path).is_file()]  # 15.0
        # 15.2: kolekcje tras (okno „Wybierz trasy…”) i kolory śladów
        self.track_styles = saved.get("track_styles") or {}
        self.track_collections = saved.get("track_collections") or []
        self.track_collection = int(saved.get("track_collection") or 0)
        return self._build_track()

    def plan_data(self):
        """15.0: wczytane plany tras (GPX bez czasu / KML) dla mapy trasy."""
        out = []
        for path in getattr(self, "plan_paths", []):
            try:
                out.append(read_plan(path))
            except (OSError, ValueError, ET.ParseError) as exc:
                log_error(f"Plan trasy {path}: {exc}")
        return out

    def _build_track(self):
        paths = [self.track_choice] if self.track_choice else list(self.track_paths)
        if not paths:
            return None
        try:
            return Track.from_files(paths)
        except (OSError, ValueError, ET.ParseError) as exc:
            log_error(f"Nie można wczytać trasy GPX: {exc}")
            return None

    def _save_tracks(self):
        _save_user_setting("gpx_paths", list(self.track_paths))
        _save_user_setting("gpx_path", "")
        _save_user_setting("gpx_choice", self.track_choice)

    def _refresh_track_controls(self):
        """14.0: kafelek „Trasy” — opis wczytanych tras, wybór trasy (gdy kilka) i × odłącz."""
        combo = getattr(self, "track_combo", None)
        if combo is None:
            return
        paths = getattr(self, "track_paths", [])
        folder = getattr(self, "track_folder", "")
        with QSignalBlocker(combo):
            combo.clear()
            if len(paths) > 1:
                combo.addItem(f"Wszystkie trasy ({len(paths)})", "")
            for path in paths:
                combo.addItem(Path(path).name, path)
            index = combo.findData(self.track_choice) if self.track_choice else 0
            combo.setCurrentIndex(max(0, index))
        combo.setVisible(len(paths) > 1)
        track = getattr(self, "track", None)
        tile = self.track_tile
        if track is not None:
            tile.set_info(f"<b>{_html_escape(track.name)}</b>", _html_escape(track.stats_text()
                                                                             .replace("Trasy: ", "").replace("Trasa: ", "")))
        elif folder:
            tile.set_info(f"Folder z trasami: <b>{_html_escape(Path(folder).name)}</b>",
                          "Przy analizie program weźmie trasy z dni zdjęć.")
        elif getattr(self, "plan_paths", []):
            tile.set_info("Plan trasy: <b>" + _html_escape(", ".join(Path(p).stem for p in self.plan_paths)) + "</b>",
                          "Widoczny na mapie trasy (zielona kropkowana linia).")
        else:
            tile.set_info("Brak tras (opcjonalnie).", "GPX, FIT lub TCX z zegarka/telefonu, plan KML albo folder z trasami.")
        tip = ("Plik GPX, FIT lub TCX z zapisem trasy (np. Strava, Garmin, OsmAnd, zegarek); można dodać kilka plików.\n"
               "KML albo GPX bez czasu (np. trasa narysowana w Google My Maps) — „plan trasy” na mapie trasy.\n"
               "Zdjęcia bez GPS lub z zamrożonym GPS dostaną podpowiedź pozycji z trasy.\n"
               "„Wybierz trasy…” — kolekcje tras (np. eksport ze Stravy), wybór tras i kolor śladu.")
        if folder:
            tip += f"\n\nFolder z trasami: {folder}"
        tile.info.setToolTip(track.summary() + "\n\n" + tip if track else tip)
        self.track_btn.setToolTip(tip)
        self.track_drop_btn.setVisible(bool(paths or folder or getattr(self, "plan_paths", [])))

    def _on_track_combo(self, index):
        self.track_choice = self.track_combo.itemData(index) or ""
        self.track = self._build_track()
        self._save_tracks()
        self._refresh_track_controls()
        if self.track is not None:
            self.events.put(("log", f"Trasa GPX: {self.track.summary()}. Uruchom analizę ponownie, aby jej użyć."))

    def choose_track_folder(self):
        """12.6: folder z trasami (np. eksport ze Stravy lub zegarka) — przy analizie program sam wybiera
        pliki GPX z dni, w których zrobiono zdjęcia."""
        folder = QFileDialog.getExistingDirectory(self.root, "Wybierz folder z trasami GPX",
                                                  self.track_folder or "", options=FILE_DIALOG_OPTIONS)
        if not folder:
            return
        self.track_folder = str(Path(folder))
        _save_user_setting("gpx_folder", self.track_folder)
        self._refresh_track_controls()
        count = sum(1 for pattern in ("*", "*/*") for path in Path(folder).glob(pattern)
                    if path.suffix.casefold() in TRACK_SUFFIXES)
        self.events.put(("log", f"Folder z trasami: {self.track_folder} ({count} plików GPX). Przy analizie "
                                "program sam weźmie trasy z dni, w których zrobiono zdjęcia."))

    def _tracks_from_folder(self, photo_data):
        """12.6: przed dopasowaniem adresów — trasy z folderu tras pasujące do dat zdjęć."""
        dates = {dt.date() for _path, dt, _gps, _camera in photo_data if dt}
        self.photo_days = dates  # 15.2: filtr „tylko z dni zdjęć” w oknie „Wybierz trasy…”
        self.photo_lons = [gps[1] for _path, _dt, gps, _camera in photo_data if gps]  # 15.2: strefa PL-2000
        folder = getattr(self, "track_folder", "")
        linked = self._tracks_from_accounts(dates)  # 16.1: trasy z połączonych kont
        if not folder and not linked:
            return
        found = (folder_tracks(folder, dates) if folder else []) + linked
        known = {str(Path(path)).casefold() for path in self.track_paths}
        fresh = [path for path in found if str(Path(path)).casefold() not in known]
        if not found:
            self.track = self._build_track()  # bez tras z poprzedniej analizy
            self.events.put(("log", "Folder z trasami: brak plików GPX z dni zdjęć."))
            return
        paths = ([self.track_choice] if self.track_choice else list(self.track_paths)) + fresh
        try:
            self.track = Track.from_files(paths)
        except (OSError, ValueError, ET.ParseError) as exc:
            log_error(f"Folder z trasami: {exc}")
            return
        self.events.put(("log", f"Folder z trasami: {len(found)} plików GPX z dni zdjęć · {self.track.summary()}."))

    def _tracks_from_accounts(self, dates):
        """16.1: przy analizie — nowe trasy z dni zdjęć z kont połączonych w „Połącz konto”
        (z zaznaczonym „pobieraj przy analizie”). Zwraca pliki tras z tych dni (także pobrane wcześniej)."""
        if not dates:
            return []
        import track_accounts
        found = []
        for service, account in track_accounts.load_accounts().items():
            if not account.get("auto", True) or (service == "Polar" and not account.get("token")):
                continue
            try:
                folder, added, _skipped = track_accounts.download(service, account, min(dates), max(dates),
                                                                  account.get("folder") or None)
            except track_accounts.AccountError as exc:
                self.events.put(("log", f"{service}: {exc}"))
                continue
            except Exception as exc:  # brak sieci, błąd serwisu — analiza idzie dalej bez tras z konta
                log_error(f"Trasy z konta {service}: {exc}")
                continue
            days = {f"{day:%Y-%m-%d}" for day in dates}
            found += [str(path) for path in Path(folder).glob("*.gpx") if path.name.split(" - ")[1:2]
                      and path.name.split(" - ")[1] in days]
            if added:
                self.events.put(("log", f"{service}: pobrano {len(added)} nowych tras."))
        return found

    # ------------------------------------------------------------------ 15.2: kolekcje tras i kolory śladów
    def _collections(self):
        """Kolekcje z ustawień; za pierwszym razem z dawnego folderu tras i wczytanych plików."""
        collections = [dict(item) for item in getattr(self, "track_collections", []) or []
                       if item.get("folder") and Path(item["folder"]).is_dir() or item.get("files")]
        folders = {(item.get("folder") or "").casefold() for item in collections}
        folder = getattr(self, "track_folder", "")
        if folder and folder.casefold() not in folders:
            collections.insert(0, {"name": Path(folder).name or folder, "folder": folder, "files": []})
        loose = [path for path in self.track_paths
                 if not any(path in item.get("files", []) or (item.get("folder") and Path(path).is_relative_to(
                     item["folder"])) for item in collections)]
        if loose:
            files = next((item for item in collections if not item.get("folder")), None)
            if files is None:
                files = {"name": "Wczytane pliki", "folder": "", "files": []}
                collections.append(files)
            files["files"] = list(dict.fromkeys([*files["files"], *loose]))
        return collections

    def show_tracks(self):
        """15.2: okno „Wybierz trasy do wczytania” (kolekcje, ✔ trasy, kolor śladu)."""
        collections = self._collections()
        if not collections:
            folder = QFileDialog.getExistingDirectory(self.root, "Wybierz folder z trasami (np. eksport ze Stravy)",
                                                      "", options=FILE_DIALOG_OPTIONS)
            if not folder:
                return
            collections = [{"name": Path(folder).name or folder, "folder": str(Path(folder)), "files": []}]
        current = min(getattr(self, "track_collection", 0), len(collections) - 1)
        folder = getattr(self, "track_folder", "")
        if folder:
            current = next((i for i, item in enumerate(collections)
                            if (item.get("folder") or "").casefold() == folder.casefold()), current)
        track = getattr(self, "track", None)
        selected = getattr(track, "files", None) or list(self.track_paths)
        dialog = TracksDialog(self.root, collections, current, selected, getattr(self, "track_styles", {}),
                              getattr(self, "photo_days", set()), bool(folder))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        self.track_collections = values["collections"]
        self.track_collection = max(0, values["current"])
        self.track_styles = {path: {"color": style["color"], "dash": bool(style.get("dash"))}
                             for path, style in values["styles"].items() if path in set(
                                 [*values["selected"], *self.track_styles, *selected])}
        _save_user_setting("track_collections", self.track_collections)
        _save_user_setting("track_collection", self.track_collection)
        _save_user_setting("track_styles", self.track_styles)
        chosen = self.track_collections[self.track_collection] if self.track_collections else {}
        self.track_folder = chosen.get("folder", "") if values["auto"] else ""
        _save_user_setting("gpx_folder", self.track_folder)
        self.track_paths = [] if values["auto"] else list(values["selected"])
        self.track_choice = ""
        if values["auto"] and values["selected"]:
            self.track = Track.from_files(values["selected"])  # do następnej analizy — zaznaczone teraz
        else:
            self.track = self._build_track()
        self._save_tracks()
        self._refresh_track_controls()
        if self.track is not None:
            self.events.put(("log", f"Trasy: {self.track.summary()}. Uruchom analizę ponownie, aby użyć ich przy "
                                    "zdjęciach bez GPS; kolory widać na mapie trasy."))
        elif self.track_folder:
            self.events.put(("log", f"Kolekcja tras: {self.track_folder} — przy analizie program weźmie trasy z dni "
                                    "zdjęć."))

    def track_layers(self, for_qgis=False):
        """15.2: ślady do rysowania (mapa trasy) i do warstwy „trasy” w QGIS — każdy plik osobno, z kolorem."""
        track = getattr(self, "track", None)
        if track is None:
            return []
        parts = getattr(track, "parts", None) or [((getattr(track, "files", None) or [track.name])[0], track)]
        styles = default_styles([path for path, _ in parts], getattr(self, "track_styles", {}))
        out = []
        for path, part in parts:
            points = [(lat, lon) for _t, lat, lon in part.thinned()]
            if len(points) < 2:
                continue
            style = styles.get(str(path), {"color": "#2b2f36", "dash": False})
            start, end = part.points[0][0], part.points[-1][0]
            item = {"name": part.name, "color": style["color"], "dash": style["dash"], "points": points,
                    # 16.0: postoje (podpowiedź budynków) i dziury w śladzie — na mapie trasy i w QGIS
                    "stops": [dict(stop, start=f"{stop['start']:%Y-%m-%d %H:%M:%S}",
                                   end=f"{stop['end']:%Y-%m-%d %H:%M:%S}") for stop in part.stops()],
                    "gaps": [dict(gap, start=f"{gap['start']:%Y-%m-%d %H:%M:%S}",
                                  end=f"{gap['end']:%Y-%m-%d %H:%M:%S}") for gap in part.gaps()]}
            if for_qgis:
                item.update(nazwa=part.name, plik=str(path), zrodlo=track_source(path) if Path(path).is_file() else "",
                            data=f"{start:%Y-%m-%d}", od=f"{start:%H:%M}", do=f"{end:%H:%M}",
                            dystans_km=round(part.length_m() / 1000, 2), kolor=style["color"],
                            linia="przerywana" if style["dash"] else "ciągła",
                            czas_od=f"{start:%Y-%m-%dT%H:%M:%S}", czas_do=f"{end:%Y-%m-%dT%H:%M:%S}")  # 16.0
            out.append(item)
        return out

    def choose_track(self):
        """12.4: „Wczytaj…” dodaje pliki GPX do wczytanych (można zaznaczyć kilka naraz)."""
        paths, _ = QFileDialog.getOpenFileNames(self.root, "Wybierz trasę GPX (można kilka plików)", "",
                                                "Trasa GPX, FIT, TCX albo plan KML (*.gpx *.fit *.tcx *.kml);;"
                                                "Wszystkie pliki (*)", options=FILE_DIALOG_OPTIONS)
        if not paths:
            return
        # 15.0: KML i GPX bez czasu to „plan trasy” (np. plan na jutro) — rysowany na mapie trasy, nie do korelacji.
        plans = [path for path in paths if is_plan(path)]
        paths = [path for path in paths if path not in plans]
        if plans:
            try:
                for path in plans:
                    read_plan(path)
            except (OSError, ValueError, ET.ParseError) as exc:
                QMessageBox.warning(self.root, "Plan trasy", f"Nie udało się wczytać planu.\n\n{exc}")
                return
            known = {str(Path(path)).casefold() for path in self.plan_paths}
            self.plan_paths += [path for path in plans if str(Path(path)).casefold() not in known]
            _save_user_setting("plan_paths", list(self.plan_paths))
            self._refresh_track_controls()
            self.events.put(("log", f"Wczytano plan trasy: {', '.join(Path(p).name for p in plans)} — "
                                    "widać go na mapie trasy (zielona kropkowana linia)."))
        if not paths:
            return
        try:
            Track.from_files(paths)
        except (OSError, ValueError, ET.ParseError) as exc:
            QMessageBox.warning(self.root, "Trasa GPX", f"Nie udało się wczytać trasy.\n\n{exc}")
            return
        known = {str(Path(path)).casefold() for path in self.track_paths}
        self.track_paths += [path for path in paths if str(Path(path)).casefold() not in known]
        self.track_choice = ""
        self.track = self._build_track()
        self._save_tracks()
        self._refresh_track_controls()
        self.events.put(("log", f"Wczytano trasę GPX: {self.track.summary()}. Uruchom analizę ponownie, "
                                "aby użyć jej przy zdjęciach bez GPS lub z zamrożonym GPS."))

    def detach_track(self):
        """12.4: odłącza wybraną trasę albo — gdy wybrane „Wszystkie trasy” — wszystkie."""
        if not self.track_paths and getattr(self, "plan_paths", []) and not getattr(self, "track_folder", ""):
            if QMessageBox.question(self.root, "Plan trasy", "Odłączyć plan trasy?") == QMessageBox.StandardButton.Yes:
                self.plan_paths = []
                _save_user_setting("plan_paths", [])
                self._refresh_track_controls()
            return
        if not self.track_paths and getattr(self, "track_folder", ""):
            if QMessageBox.question(self.root, "Trasa GPX", f"Odłączyć folder z trasami?\n{self.track_folder}") \
                    == QMessageBox.StandardButton.Yes:
                self.track_folder = ""
                _save_user_setting("gpx_folder", "")
                self._refresh_track_controls()
                self.events.put(("log", "Odłączono folder z trasami."))
            return
        if not self.track_paths:
            return
        if self.track_choice:
            question, remove = f"Odłączyć trasę {Path(self.track_choice).name}?", [self.track_choice]
        else:
            many = len(self.track_paths) > 1
            question = (f"Odłączyć wszystkie trasy ({len(self.track_paths)})?" if many
                        else f"Odłączyć trasę {Path(self.track_paths[0]).name}?")
            remove = list(self.track_paths)
        if QMessageBox.question(self.root, "Trasa GPX", question) != QMessageBox.StandardButton.Yes:
            return
        self.track_paths = [path for path in self.track_paths if path not in remove]
        self.track_choice = ""
        self.track = self._build_track()
        self._save_tracks()
        self._refresh_track_controls()
        self.events.put(("log", "Odłączono trasę GPX." if len(remove) == 1 else f"Odłączono trasy GPX ({len(remove)})."))

    def _update_project(self, project, rows):
        """Zapisuje udokumentowane obiekty projektu i raport kontroli kompletności."""
        objects = project.objects
        session = {}
        renamed = set()
        for folder in {row["path"].parent for row in rows}:
            try:
                renamed |= completed_renames(folder)
            except (OSError, RuntimeError, ValueError):
                pass
        for row in rows:
            # 18.1: liczą się także zatwierdzone zdjęcia bez GPS (wnętrza) i obiekty bez numeru (szafka, słup…).
            if not row["gps"] and not row["decision"].get("confirmed"):
                continue
            entry = (objects.match(row["city"], row["street"], row["number"])
                     if row["is_complete"] or not row["number"] else None)
            if row["decision"].get("confirmed") and entry:
                key = photo_key(row["dt"], row["camera"], row["gps"])
                # 12.3: nazwa pliku i informacja, czy nazwa została już zmieniona (✔) czy czeka na zapis (◐).
                project.record(key, entry["id"], objects.label(entry), row["date"],
                               file=row["path"].name, renamed=row["path"].name in renamed,
                               note=(f"{row['note_kind']}: " if row.get("note_kind") and row.get("note") else "")
                               + row.get("note", ""))
            target = entry or (objects.match(*row["source"].get("shadow_parts", ("", "", "")))
                               if row["source"].get("shadow_kind") == "full" else None)
            if target is None and row["list_info"].get("recommended_id"):
                target = next((e for e in objects.entries if e["id"] == row["list_info"]["recommended_id"]), None)
            if target:
                session.setdefault(target["id"], 0)
                session[target["id"]] += 1
        project.save()
        project.session = session
        documented = project.documented()
        states = project.states(session)
        points = [row["gps"] for row in rows if row["gps"]]
        missed = []
        report = DATA_FOLDER / "kontrola_kompletnosci.csv"
        with report.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["ID obiektu", "Miejscowość", "Ulica", "Numer", "Lokale", "Stan",
                        "Zdjęcia w tej analizie", "Zdjęcia zatwierdzone w projekcie", "Najbliższe zdjęcie (m)"])
            for entry in objects.entries:
                nearest = ""
                if entry["lat"] is not None and points:
                    nearest = round(min(haversine(lat, lon, entry["lat"], entry["lon"]) for lat, lon in points))
                state = states[entry["id"]]["state"]
                if state == DONE:
                    status = "Udokumentowany"
                elif state == PENDING:
                    status = "Zdjęcia czekają na zapis"
                elif nearest != "" and nearest <= 50:
                    status = "Pominięty? (był w pobliżu wyprawy)"
                    missed.append(objects.label(entry))
                else:
                    status = "Jeszcze nieodwiedzony"
                w.writerow([entry["id"], entry["city"], entry["street"], entry["number"], entry.get("units") or "",
                            status, session.get(entry["id"], 0), documented.get(entry["id"], 0), nearest])
        text = (f"Projekt {objects.name}: udokumentowano {len(documented)} z {len(objects.entries)} obiektów; "
                f"w tej analizie {len(session)}.")
        if missed:
            text += f" Możliwe pominięcia w okolicy wyprawy ({len(missed)}): " + ", ".join(missed[:8])
            text += "…" if len(missed) > 8 else ""
        self.events.put(("log", text.rstrip(".…") + f". Raport: {report.name}"))

    def _write_report(self, photo_data, results, decisions=None):
        decisions = decisions or {}
        # 12.3: przy kilku wczytanych listach — lista według miejscowości ze zdjęć (tryb „Automatycznie”).
        photo_cities = collections.Counter()
        for _path, _dt, gps, _camera in photo_data:
            found = results.get(coord_key(*gps), {}) if gps else {}
            city = (found.get("parts") or ("",))[0] or (found.get("shadow_parts") or ("",))[0]
            if city:
                photo_cities[city] += 1
        if photo_cities:
            self._auto_select_project(photo_cities)
        # Stałe identyfikatory aparatów: numer seryjny, a gdy go brak — producent + model.
        signatures = sorted({camera_signature(cam) for _, _, _, cam in photo_data if camera_signature(cam)})
        # Mapa jest trwała: ten sam aparat zachowuje identyfikator w kolejnych analizach.
        camera_map = load_json(CAMERA_MAP_FILE, {})
        next_id = 1
        for value in camera_map.values():
            match = re.fullmatch(r"APARAT(\d+)", str(value))
            if match:
                next_id = max(next_id, int(match.group(1)) + 1)
        for sig in signatures:
            key = camera_signature_key(sig)
            if key not in camera_map:
                camera_map[key] = f"APARAT{next_id:02d}"
                next_id += 1
        save_json(CAMERA_MAP_FILE, camera_map)
        camera_ids = {sig: camera_map[camera_signature_key(sig)] for sig in signatures}
        rows = []
        # 12.0: zamrożony GPS — identyczna pozycja na zdjęciach robionych przez kilka minut.
        frozen_items = [(path, dt, gps, camera_signature(camera)) for path, dt, gps, camera in photo_data]
        frozen = frozen_gps(frozen_items)
        if frozen:
            self.events.put(("log", f"Pozycja GPS zamrożona na {len(frozen)} zdjęciach — adresy do sprawdzenia."))
        # 12.1: trasa GPX — pozycja w chwili zdjęcia dla zdjęć bez GPS albo z zamrożonym GPS.
        track = getattr(self, "track", None)
        known_points = {}
        if track is not None:
            for value in results.values():
                for item in (*value.get("candidates", []), *value.get("pool", [])):
                    if item.get("lat") is not None and item.get("number"):
                        known_points.setdefault(address_key((item["city"], item["street"], item["number"])), item)
        gpx_used = 0
        gpx_offset = 0
        gpx_conflicts = gpx_stale = 0
        if track is not None:
            # 12.5: różnica zegarów zegarka i telefonu — z dobrych zdjęć (GPS świeży, niezamrożony).
            samples = [(dt, gps[0], gps[1]) for path, dt, gps, camera in photo_data
                       if gps and dt and path not in frozen
                       and (camera.get("gps_fix_age_s") is None or camera.get("gps_fix_age_s") <= GPX_STALE_S)]
            try:
                found = track.clock_offset(samples)
            except (TypeError, ValueError):
                found = None
            if found is not None:
                gpx_offset = found[0]
                if gpx_offset:
                    self.events.put(("log", f"Trasa GPX: zegar zegarka przesunięty o {gpx_offset:+d} s względem "
                                            f"aparatu — wyrównano (zgodność z GPS telefonu: mediana {found[1]:.0f} m, "
                                            f"{found[2]} zdjęć)."))

        def gpx_hint(position, moment, distance_limit=40):
            near = min(((haversine(position[0], position[1], item["lat"], item["lon"]), item)
                        for item in known_points.values()), default=None, key=lambda pair: pair[0])
            if near is None or near[0] > distance_limit:
                return None
            hint = dict(near[1])
            hint.update(provider="GPX", gpx_czas=f"{moment:%H:%M}", distance_m=near[0])
            return hint

        for path, dt, gps, camera in photo_data:
            result = dict(results.get(coord_key(*gps), {})) if gps else {"parts": ("", "", ""), "source": "Brak GPS", "confidence": "BRAK", "status": "BRAK_GPS", "candidates": []}
            result.setdefault("parts", ("", "", ""))
            source = dict(result)
            gps_error = camera.get("gps_error_m")
            search_radius = getattr(self, "_active_search_radius", OVERPASS_RADIUS_M)
            if gps_error and source.get("shadow_kind") in {"full", "street"}:
                if gps_error > min(30, search_radius):
                    source.update(shadow_kind="review", shadow_parts=("", "", ""), street_confidence="BRAK",
                                  review_reason="Błąd GPS EXIF większy od zakresu oceny ulicy")
                elif source["shadow_kind"] == "full" and gps_error > min(NUMBER_LIMIT_M, search_radius):
                    city_hint, street_hint, _ = source["shadow_parts"]
                    source.update(shadow_kind="street" if street_hint else "review",
                                  shadow_parts=(city_hint, street_hint, ""),
                                  review_reason="Błąd GPS EXIF większy od limitu numeru")
            if gps and path in frozen:
                start, end, count = frozen[path]
                reason = (f"Pozycja GPS zamrożona — ta sama pozycja na {count} zdjęciach "
                          f"{start:%H:%M}–{end:%H:%M}; adres niepewny")
                # 12.0: podpowiedzi z sąsiednich zdjęć — tuż przed wejściem i tuż po wyjściu (ten sam aparat,
                # do 15 min, do 500 m). Ten sam adres z obu stron daje jedną, mocną podpowiedź.
                hints = []
                for side, finder in (("przed", neighbour_before), ("po", neighbour_after)):
                    neighbour = finder(frozen_items, frozen, path)
                    if neighbour is None:
                        continue
                    _, n_dt, n_gps, _ = next(item for item in frozen_items if item[0] == neighbour)
                    near = sorted(results.get(coord_key(*n_gps), {}).get("candidates", []),
                                  key=lambda c: float(c.get("distance_m", 1e9)))
                    if (not near or near[0].get("lat") is None
                            or haversine(gps[0], gps[1], near[0]["lat"], near[0]["lon"]) > 500):
                        continue
                    hint = dict(near[0])
                    hint.update(provider="SĄSIEDNIE", sasiednie=side, sasiednie_czas=f"{n_dt:%H:%M}",
                                distance_m=haversine(gps[0], gps[1], hint["lat"], hint["lon"]))
                    key = address_key((hint["city"], hint["street"], hint["number"]))
                    same = next((h for h in hints if address_key((h["city"], h["street"], h["number"])) == key), None)
                    if same is not None:
                        same["sasiednie"] = "przed i po"
                        same["sasiednie_czas"] = f"{same['sasiednie_czas']} i {n_dt:%H:%M}"
                    else:
                        hints.append(hint)
                if hints:
                    keys = {address_key((h["city"], h["street"], h["number"])) for h in hints}
                    others = [c for c in source.get("candidates", [])
                              if address_key((c.get("city"), c.get("street"), c.get("number"))) not in keys]
                    result["candidates"] = source["candidates"] = [*hints, *others]
                    described = []
                    for h in hints:
                        label = {"przed": "z poprzedniego zdjęcia", "po": "z następnego zdjęcia",
                                 "przed i po": "ze zdjęć przed i po"}[h["sasiednie"]]
                        described.append(f"{label} ({h['sasiednie_czas']}): {h['street']} {h['number']}".rstrip())
                    reason += " · podpowiedź " + "; ".join(described)
                source.update(shadow_kind="review", shadow_parts=("", "", ""), street_confidence="BRAK",
                              review_reason=reason)
            gpx_position = track.position_shifted(dt, gpx_offset) if track is not None and dt else None
            if gpx_position is not None and (not gps or path in frozen):
                hint = gpx_hint(gpx_position, dt)
                if hint is not None:
                    key = address_key((hint["city"], hint["street"], hint["number"]))
                    others = [c for c in source.get("candidates", [])
                              if address_key((c.get("city"), c.get("street"), c.get("number"))) != key]
                    result["candidates"] = source["candidates"] = [hint, *others]
                    note = f"pozycja z trasy GPX ({dt:%H:%M}): {hint['street']} {hint['number']} · {hint['distance_m']:.0f} m".strip()
                    source["review_reason"] = (source.get("review_reason") + " · " + note
                                               if source.get("review_reason") else note)
                    gpx_used += 1
            elif gpx_position is not None and gps:
                # 12.5: zdjęcie z GPS telefonu — porównanie z trasą z zegarka.
                apart = haversine(gps[0], gps[1], gpx_position[0], gpx_position[1])
                age = camera.get("gps_fix_age_s")
                stale = age is not None and age > GPX_STALE_S
                if stale or apart > GPX_CONFLICT_M:
                    hint = gpx_hint(gpx_position, dt)
                    if stale:
                        note = (f"telefon zapisał pozycję sprzed {age:.0f} s — podpowiedź z trasy GPX ({dt:%H:%M})"
                                + (f": {hint['street']} {hint['number']}".rstrip() if hint else ""))
                        gpx_stale += 1
                    else:
                        note = (f"telefon i zegarek różnią się o {apart:.0f} m ({dt:%H:%M})"
                                + (f" · z trasy GPX: {hint['street']} {hint['number']}".rstrip() if hint else ""))
                        gpx_conflicts += 1
                    if hint is not None:
                        key = address_key((hint["city"], hint["street"], hint["number"]))
                        others = [c for c in source.get("candidates", [])
                                  if address_key((c.get("city"), c.get("street"), c.get("number"))) != key]
                        # Stara pozycja telefonu → zegarek pierwszy; rozbieżność → zegarek jako druga propozycja.
                        ordered = [hint, *others] if stale else [*others[:1], hint, *others[1:]]
                        result["candidates"] = source["candidates"] = ordered
                    shadow = source.get("shadow_parts") or ("", "", "")
                    agrees = hint is not None and address_key((hint["city"], hint["street"], hint["number"])) == \
                        address_key(tuple(shadow))
                    conflict = apart > GPX_CONFLICT_M or (stale and hint is not None and not agrees)
                    if source.get("shadow_kind") in {"full", "street"} and conflict:
                        # Reguła ostrożności: niezgodność źródeł tylko obniża pewność (do sprawdzenia).
                        source.update(shadow_kind="review", shadow_parts=("", "", ""), street_confidence="BRAK")
                    source["review_reason"] = (source.get("review_reason") + " · " + note
                                               if source.get("review_reason") else note)
            # 12.0: kierunek zdjęcia może tylko obniżyć pewność (reguła ostrożności).
            direction_info = (apply_direction(source, camera, gps, min(NUMBER_LIMIT_M, search_radius), address_key)
                              if gps else {"direction": None, "in_view": "", "agreement": "BRAK DANYCH"})
            if gps and direction_info.get("direction") is not None:
                flagged = direction_candidates(source, gps, direction_info["direction"], address_key, VIEW_POOL_M)
                result["candidates"] = source["candidates"] = flagged
                if (source.get("review_reason") == "Brak propozycji w promieniu wyszukiwania"
                        and any(item.get("poza_promieniem") for item in flagged)):
                    source["review_reason"] = (f"Brak adresu w promieniu {search_radius} m — pokazano budynki "
                                               f"w kierunku zdjęcia do {VIEW_POOL_M} m")
            if (gps and not source.get("candidates") and source.get("pool")
                    and source.get("review_reason") == "Brak propozycji w promieniu wyszukiwania"):
                # 12.0: bez kierunku też pokazujemy najbliższe adresy do 60 m (punkt adresowy bywa
                # przy wejściu lub w środku budynku, dalej niż ściana, przy której stoi fotograf).
                nearest = [{**item, "poza_promieniem": True} for item in source["pool"][:6]]
                result["candidates"] = source["candidates"] = nearest
                source["review_reason"] = (f"Brak adresu w promieniu {search_radius} m — pokazano najbliższe "
                                           f"adresy do {VIEW_POOL_M} m")
            list_info = {"on_list": "", "recommended": "", "recommended_id": ""}
            project = getattr(self, "project", None)
            if project is not None and gps:
                list_info, flagged = apply_object_list(source, project.objects, gps,
                                                       true_direction(camera, gps), address_key)
                result["candidates"] = source["candidates"] = flagged
            decision = decisions.get(path, {})
            if decision.get("applied"):
                result.update(parts=decision["applied"],
                              source="Potwierdzenie użytkownika" if decision.get("confirmed") else "Korelacja",
                              confidence="WYSOKA", distance_m="", candidates=[])
            # Kompletność adresu i pewność dopasowania są raportowane osobno.
            is_complete, normalized_status = classify_address(result) if gps else (False, "BRAK_GPS")
            if decision.get("confirmed"):
                is_complete = bool(result["parts"][0] and result["parts"][2])
                normalized_status = ("ADRES_POTWIERDZONY" if is_complete else
                                     "ULICA_POTWIERDZONA" if result["parts"][1] else "OBSZAR_POTWIERDZONY")
            result["status"] = normalized_status
            parts = result.get("parts", ("", "", ""))
            city, street, number = (list(parts) + ["", "", ""])[:3]
            place_only = bool(not decision.get("confirmed") and not is_complete and getattr(self, "_active_place_fallback", False)
                              and result.get("place_name"))
            if place_only:
                city, street, number = result["place_name"], "", ""
            date_text = dt.strftime("%Y-%m-%d") if dt else "Brak_daty"
            time_text = dt.strftime("%H-%M") if dt else "00-00"
            sig = camera_signature(camera)
            camera_id = camera_ids.get(sig, "APARAT_NIEZNANY")
            camera_label = camera_filename_label(camera)
            rows.append({"dt": dt, "path": path, "date": date_text, "time": time_text,
                         "gps": gps, "city": city, "street": street, "number": number,
                         "result": result, "camera": camera, "camera_id": camera_id,
                         "camera_label": camera_label, "source": source, "decision": decision, "place_only": place_only, "is_complete": is_complete,
                         "direction_info": direction_info, "list_info": list_info})
        camera_rows = collections.defaultdict(list)
        for row in rows:
            if row["dt"] and row["camera_id"] != "APARAT_NIEZNANY":
                camera_rows[row["camera_id"]].append(row)
        for sequence in camera_rows.values():
            sequence.sort(key=lambda row: (row["dt"], row["path"].name.casefold()))
            for before, middle, after in zip(sequence, sequence[1:], sequence[2:]):
                span = (after["dt"] - before["dt"]).total_seconds()
                if span > 120 or any(row["source"].get("shadow_kind") != "full"
                                    for row in (before, middle, after)):
                    continue
                a, b, c = (address_key(row["source"]["shadow_parts"]) for row in (before, middle, after))
                middle["gps_jump"] = a == c and a != b
        model = getattr(self, "_active_name_model", None) or self.name_model
        naming_order = model.order
        if naming_order == "date_place":
            rows.sort(key=lambda r: (r["dt"] is None, r["dt"] or datetime.max,
                                     r["city"].casefold(), r["street"].casefold(),
                                     r["number"].casefold(), r["path"].name.casefold()))
        else:
            rows.sort(key=lambda r: (r["city"].casefold(), r["street"].casefold(),
                                     r["number"].casefold(), r["dt"] is None,
                                     r["dt"] or datetime.max, r["path"].name.casefold()))
        counters = {}
        # 12.4: notatki zdjęć (opcjonalnie w nazwie pliku, zawsze w postępie listy i w Excelu).
        photo_notes = {}
        for folder in {row["path"].parent for row in rows}:
            photo_notes.update(load_photo_notes(folder, [row["path"] for row in rows if row["path"].parent == folder]))
        for row in rows:
            note = photo_notes.get(row["path"])
            row["note"] = note["text"] if note else ""
            row["note_kind"] = note.get("kind", "") if note else ""  # 16.0: rodzaj — w Excelu przed notatką
            city_name = proper_polish_name(row["city"]) or "Lokalizacja nieustalona"
            street_name = proper_polish_name(row["street"])
            number_name = filename_part(row["number"])
            if number_name:
                location_parts = [part for part in (city_name, street_name, number_name) if part]
            elif street_name and row["decision"].get("confirmed"):
                location_parts = [city_name, street_name]
            else:
                location_parts = [city_name] if row["place_only"] or row["decision"].get("confirmed") else [city_name, "BN"]
            # 14.0: nazwa składana z listy pól (NameModel): kraj, miejsce, fid, notatka, aparat, data.
            fid = self._fid_for((city_name, street_name, number_name)) if number_name else ""
            name_parts = model.compose(date=row["date"], time=row["time"], place=location_parts,
                                       country=self._country_for(row["gps"]), fid=fid,
                                       note=note_filename_part(note["text"]) if note else "", note_in_name=bool(note and note["name"]),
                                       camera=row["camera_label"])
            row["fid"] = fid
            counter_key = (("address", *address_key((city_name, street_name, number_name)))
                           if row["decision"].get("confirmed") else tuple(part.casefold() for part in name_parts))
            counters[counter_key] = counters.get(counter_key, 0) + 1
            row["proposed"] = " - ".join(name_parts + [f"{counters[counter_key]:03d}"]) + row["path"].suffix.lower()
            row["address_complete"] = row["is_complete"]
            self.events.put(("name_pair", row["path"].name, row["proposed"]))
        pending_report = RESULTS_FILE.with_suffix(".csv.tmp")
        with pending_report.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Oryginalna nazwa", "Proponowana nazwa", "Data", "Godzina", "GPS",
                        "Miasto", "Ulica", "Numer budynku", "Adres kompletny", "Klasyfikacja adresu", "Źródło",
                        "Odległość m", "Pewność dopasowania", "Kandydaci",
                        "ID aparatu", "Producent aparatu", "Model aparatu", "Numer seryjny",
                        "Autor EXIF", "Uwagi", "Grupa korelacji", "Decyzja korelacji", "Weryfikacja korelacji",
                        "Adres źródłowy", "Źródło adresu pierwotnego", "Status źródłowy", "Pewność źródłowa", "Nazwa miejsca bez adresu", "Kandydaci adresowi JSON",
                        "Tryb cienia", "Proponowana miejscowość", "Proponowana ulica", "Proponowany numer",
                        "Pewność ulicy", "Powód oceny", "Zweryfikowano", "Dokładność GPS EXIF (m)", "Propozycja PRG",
                        "Online pominięte", "Trafienie z cache", "Źródło pokrycia", "Podejrzany skok GPS",
                        "Kierunek zdjęcia (°)", "Adres w kierunku zdjęcia", "Zgodność kierunku",
                        "Nachylenie (°)", "Wiek pozycji GPS (s)", "Pozycja GPS nieaktualna",
                        "Obiekt z listy", "Zalecany wybór"])
            for row in rows:
                result, cam = row["result"], row["camera"]
                gps_text = f"{row['gps'][0]:.6f},{row['gps'][1]:.6f}" if row["gps"] else ""
                candidates = " | ".join(f"{c['city']}, {c['street']} {c['number']} — {_metres(c['distance_m'])} m"
                                        for c in result.get("candidates", []))
                notes = []
                if not row["address_complete"]: notes.append("BRAK KOMPLETNEGO ADRESU")
                if row["camera_id"] == "APARAT_NIEZNANY": notes.append("BRAK DANYCH APARATU")
                if not row["dt"]: notes.append("BRAK DATY EXIF")
                shadow = row["source"]
                report_time = row["dt"].strftime("%H-%M-%S") if row["dt"] else row["time"]
                w.writerow([row["path"].name, row["proposed"], row["date"], report_time, gps_text,
                            row["city"], row["street"], row["number"], "TAK" if row["address_complete"] else "NIE",
                            result.get("status", ""), result.get("source", ""), _metres(result.get("distance_m", "")),
                            result.get("confidence", "BRAK"), candidates,
                            row["camera_id"], cam.get("make", ""), cam.get("model", ""),
                            cam.get("serial", ""), cam.get("artist", ""), "; ".join(notes),
                            row["decision"].get("group", ""),
                            ("Ręczne przypisanie" if row["decision"].get("manual") else
                             "Potwierdzenie sesji" if row["decision"].get("confirmed") else
                             "Adres ujednolicony" if row["decision"].get("applied") else ""),
                            "" if row["decision"].get("confirmed") else shadow.get("review_reason", ""), ", ".join(shadow.get("shadow_parts", ())),
                            row["source"].get("source", ""), row["source"].get("status", ""),
                            row["source"].get("confidence", ""), row["city"] if row["place_only"] else "",
                            json.dumps(result.get("candidates", []), ensure_ascii=False) if result.get("candidates") else "",
                            shadow.get("shadow_kind", "review"), *shadow.get("shadow_parts", ("", "", "")),
                            shadow.get("street_confidence", "BRAK"), shadow.get("review_reason", ""),
                            "TAK" if row["decision"].get("confirmed") else "NIE",
                            cam.get("gps_error_m") or "", "TAK" if shadow.get("prg") else "",
                            shadow.get("online_skipped", ""), "TAK" if shadow.get("cached") else "",
                            shadow.get("coverage_source", "Brak potwierdzenia"), "TAK" if row.get("gps_jump") else "",
                            *direction_columns(row, cam),
                            row["list_info"].get("on_list", ""), row["list_info"].get("recommended", "")])
        pending_report.replace(RESULTS_FILE)
        project = getattr(self, "project", None)
        if project is not None:
            try:
                self._update_project(project, rows)
            except Exception as exc:
                log_error(f"Kontrola kompletności: {exc}")
        if track is not None and gpx_used:
            self.events.put(("log", f"Trasa GPX: podpowiedź pozycji dla {gpx_used} zdjęć bez GPS lub z zamrożonym GPS."))
        if track is not None and (gpx_conflicts or gpx_stale):
            self.events.put(("log", f"Trasa GPX: {gpx_stale} zdjęć ze starą pozycją telefonu (podpowiedź z zegarka), "
                                    f"{gpx_conflicts} zdjęć, gdzie telefon i zegarek różnią się o ponad "
                                    f"{GPX_CONFLICT_M} m — do sprawdzenia."))
        try:
            self._update_camera_stats(rows, frozen)
        except Exception as exc:
            log_error(f"Statystyki aparatów: {exc}")
        # Osobny raport: dokładnie jeden wiersz na każdą unikalną lokalizację GPS.
        location_counts = {}
        for _, _, gps, _ in photo_data:
            if gps:
                key = coord_key(*gps)
                location_counts[key] = location_counts.get(key, 0) + 1
        with LOCATION_AUDIT_FILE.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["GPS", "Liczba zdjęć", "Miasto", "Ulica", "Numer budynku", "Adres kompletny",
                        "Źródło", "Pewność", "Status", "Odległość m", "Kandydaci", "Błąd"])
            for key in sorted(location_counts):
                result = results.get(key, {})
                parts = list(result.get("shadow_parts", ("", "", "")))
                city, street, number = (parts + ["", "", ""])[:3]
                candidates = " | ".join(f"{c['city']}, {c['street']} {c['number']} — {_metres(c['distance_m'])} m" for c in result.get("candidates", []))
                is_complete = result.get("shadow_kind") == "full"
                normalized_status = result.get("review_reason") or "Pełny adres — tryb cienia"
                w.writerow([key, location_counts[key], city, street, number,
                            "TAK" if is_complete else "NIE",
                            result.get("source", "BRAK WYNIKU"), result.get("confidence", "BRAK"),
                            normalized_status, _metres(result.get("distance_m", "")),
                            candidates, result.get("error", "")])

    def _poll(self):
        try:
            for _ in range(100):
                item = self.events.get_nowait()
                kind = item[0]
                if kind == "log":
                    self.add_log(item[1])
                elif kind == "status":
                    if self.pause_event.is_set() and not self.cancel_event.is_set():
                        self.status_var.set(item[1])
                elif kind == "progress":
                    done, total, label = item[1:]
                    self.progress.setMaximum(max(total, 1))
                    self.progress.setValue(done)
                    self.count_var.set(f"{done} / {total} — {label}")
                    percent = int(100 * done / total) if total else 0
                    self.stage_label.setText(f"{percent}% · {label} · {done} z {total}")
                elif kind == "stage":
                    self.stage_label.setText(item[1])
                elif kind == "coverage":
                    done, total, queries = item[1:]
                    self.hard_progress.setMaximum(max(total, 1))
                    self.hard_progress.setValue(done)
                    self.hard_progress_label.set(f"Zasięg OSM: {done} / {total} lokalizacji · zapytania: {queries}")
                    self.hard_row.show()
                elif kind == "stats":
                    self.error_var.set(f"Błędy usług: {item[1]}")
                elif kind == "objects_refresh":
                    self._refresh_objects_label()
                elif kind == "update":
                    self._show_update(item[1])
                elif kind == "prg_update":
                    self._show_prg_update(item[1], item[2])
                elif kind == "summary":
                    self._set_summary(item[1])
                elif kind == "local_ready" and not self.cancel_event.is_set():
                    set_button(self.approve_btn, enabled=True)
                    self.approve_btn.show()
                    self.status_var.set("Propozycje lokalne są gotowe. Trwa uzupełnianie online.")
                elif kind == "finished":
                    if getattr(self, "project", None) is not None:
                        self._refresh_objects_label()
                    tone = item[2] if len(item) > 2 else "partial"
                    self._set_idle(item[1], tone)
                    self.add_log(item[1])
                    # 14.0: po analizie okno „Sprawdź i zmień nazwy” otwiera się samo (opcja w Ustawieniach).
                    resume = getattr(self, "_resume_review", False)
                    self._resume_review = False
                    if ((self.name_model.auto_review or resume) and tone != "error" and RESULTS_FILE.exists()
                            and not self.cancel_event.is_set()):
                        QTimer.singleShot(300, self.open_rename_review)
                elif kind == "fatal":
                    self._set_idle("Analiza zakończona błędem — sprawdź komunikaty programu.", "error")
                    self.add_log(f"BŁĄD PROGRAMU: {item[1]}")
        except queue.Empty:
            pass
        except Exception as exc:
            self.add_log(f"Błąd aktualizacji widoku: {exc}")
        finally:
            QTimer.singleShot(150, self.root, self._poll)

    def _save_work_state(self):
        """14.0: stan pracy w jednym pliku projektu (JSON) — pod „Kontynuuj ostatnią pracę” w 14.1."""
        try:
            save_work_state(
                PHOTO_FOLDER / DATA_FOLDER_NAME, app_version=APP_VERSION, photo_folder=str(PHOTO_FOLDER),
                selected_photos=[p.name for p in self.selected_photo_paths] if self.selected_photo_paths else [],
                tracks=list(getattr(self, "track_paths", [])), track_folder=getattr(self, "track_folder", ""),
                object_list=str(self.project.folder) if self.project is not None else "",
                name=self.name_model.to_settings(), search_radius=int(self.search_radius_var.get()),
                counts=getattr(self, "_last_counts", {}))
        except OSError as exc:
            log_error(f"Zapis stanu pracy: {exc}")
        self._remember_recent_work()

    RECENT_LIMIT = 10  # Rafał 2026-12-13: widać tyle, ile zmieści ekran (co najmniej 3), reszta po przewinięciu

    def _remember_recent_work(self):
        """14.0: lista „Ostatnie prace” na ekranie głównym (do 10 folderów, najnowszy pierwszy)."""
        if not RESULTS_FILE.exists():
            return
        counts = getattr(self, "_last_counts", {}) or {}
        entry = {"folder": str(PHOTO_FOLDER), "saved_at": datetime.now().isoformat(timespec="minutes"),
                 "photos": counts.get("photos"), "renamed": counts.get("renamed"),
                 "review": counts.get("review_photos"),
                 "list": self.project.objects.name if self.project is not None else ""}
        recent = [item for item in load_json(USER_SETTINGS_FILE, {}).get("recent_works", [])
                  if isinstance(item, dict) and str(item.get("folder", "")).casefold() != entry["folder"].casefold()]
        _save_user_setting("recent_works", [entry, *recent][:self.RECENT_LIMIT])
        self._refresh_recent_works()

    def _recent_works(self):
        items = load_json(USER_SETTINGS_FILE, {}).get("recent_works", [])
        return [item for item in items if isinstance(item, dict) and item.get("folder")]

    def _forget_work(self, folder):
        """19.01: usuwa wpis z „Ostatnich prac”; zdjęcia i dane pracy na dysku zostają."""
        _save_user_setting("recent_works", [item for item in self._recent_works() if str(item["folder"]) != str(folder)])
        self._refresh_recent_works()

    def _refresh_recent_works(self):
        panel = getattr(self, "recent_panel", None)
        if panel is None:
            return
        panel.set_items(self._recent_works(), current=str(PHOTO_FOLDER), busy=self.running)

    def save_review_state(self, **values):
        """14.0: okno Sprawdź zapisuje wybory ✎, pominięte i ostatnią grupę — „Kontynuuj” je przywraca."""
        try:
            save_work_state(PHOTO_FOLDER / DATA_FOLDER_NAME, review=values)
        except OSError as exc:
            log_error(f"Zapis stanu okna Sprawdź: {exc}")

    def load_review_state(self):
        return load_work_state(PHOTO_FOLDER / DATA_FOLDER_NAME).get("review") or {}

    def continue_work(self, folder):
        """14.0: „Kontynuuj” — wczytuje folder, listę, trasy i ustawienia zapisane przy ostatniej pracy,
        uruchamia analizę (z cache — szybko) i otwiera okno Sprawdź na grupie, przy której skończono."""
        if self.running:
            return
        folder = Path(folder)
        if not folder.is_dir():
            QMessageBox.information(self.root, "Kontynuuj pracę",
                                    f"Nie ma już folderu:\n{folder}\n\nMógł zostać przeniesiony albo usunięty.")
            self._forget_work(folder)
            return
        state = load_work_state(folder / DATA_FOLDER_NAME)
        review = self._active_rename_review()
        if review is not None:
            review.close()
        self._set_photo_folder(folder)
        selected = [folder / name for name in state.get("selected_photos") or [] if (folder / name).is_file()]
        self.selected_photo_paths = sorted(selected, key=lambda p: p.name.casefold()) or None
        tracks = [path for path in state.get("tracks") or [] if Path(path).is_file()]
        if tracks or state.get("tracks") == []:
            self.track_paths = tracks
            self.track_choice = ""
            self._save_tracks()
        track_folder = state.get("track_folder") or ""
        if track_folder and Path(track_folder).is_dir():
            self.track_folder = track_folder
            _save_user_setting("gpx_folder", track_folder)
        self.track = self._build_track()
        self._refresh_track_controls()
        object_list = state.get("object_list") or ""
        if object_list and Path(object_list).exists() and (
                self.project is None or str(self.project.folder) != object_list):
            self._switch_project(object_list, "kontynuacja pracy")
        if isinstance(state.get("name"), dict):
            self.name_model = NameModel.from_settings(state["name"])
            for key, value in self.name_model.to_settings().items():
                _save_user_setting(key, value)
            self._refresh_naming_buttons()
        if state.get("search_radius"):
            try:
                self.set_search_radius(int(state["search_radius"]))
            except (TypeError, ValueError):
                pass
        self._refresh_param_bar()
        self._refresh_photo_tile()
        self.add_log(f"Kontynuacja pracy: {folder}")
        self._resume_review = True
        self.start()

    def apply_launch(self, options):
        """18.1: start z innego programu — tryb Teren, podany folder i lista, bez pytań. Zapisuje „pracuje”."""
        self.launch = options
        self._launch_wrong_folder = None
        self.wants_welcome = False
        self.set_mode("terrain", save=False)
        problems = []
        if options.folder:
            if Path(options.folder).is_dir():
                self._set_photo_folder(options.folder)
                self.selected_photo_paths = None
                self._last_counts = {}
                self._refresh_counts_from_report(PHOTO_FOLDER)
                self.add_log(f"Folder zdjęć podany przy uruchomieniu: {PHOTO_FOLDER}")
            else:
                problems.append(f"Nie znaleziono folderu zdjęć: {options.folder}")
                self._launch_wrong_folder = PHOTO_FOLDER  # został poprzedni folder — to nie jest wynik tego zlecenia
        if options.objects:
            try:
                project = Project.from_objects(ObjectList.from_table(options.objects))
            except Exception as exc:
                problems.append(f"Nie udało się wczytać listy {options.objects}: {exc}")
            else:
                self.project = project
                _save_user_setting("active_project", str(project.folder))
                self.add_log("Lista podana przy uruchomieniu: " + project.objects.summary())
        self._refresh_objects_label()
        self._refresh_photo_tile()
        for problem in problems:
            log_error(problem)
            self.add_log(problem)
        if problems:
            self.status_var.set(problems[0])
        self._launch_problems = problems
        self._write_launch_result(launch.RUNNING)

    def finish_launch(self):
        """18.1: po zamknięciu okna — świeży plik dla QGIS i stan „zakonczono” w pliku wyniku."""
        if not self.launch.result:
            return
        if RESULTS_FILE.exists() and self._launch_wrong_folder != PHOTO_FOLDER:
            try:
                WorkbenchBackend(self).save_geopackage()
            except Exception as exc:
                log_error(f"GeoPackage przy zamknięciu: {exc}")
                self._launch_problems.append(f"Nie zapisano pliku dla QGIS: {exc}")
        self._write_launch_result(launch.FINISHED)

    def _write_launch_result(self, state):
        if not self.launch.result:
            return
        path = DATA_FOLDER / GEOPACKAGE_NAME
        wrong = self._launch_wrong_folder == PHOTO_FOLDER
        try:
            launch.write_result(self.launch.result, state, wersja=APP_VERSION, folder="" if wrong else str(PHOTO_FOLDER),
                                geopackage=str(path) if path.is_file() and not wrong else "", problemy=self._launch_problems)
        except OSError as exc:
            log_error(f"Plik wyniku: {exc}")

    def _set_idle(self, message, tone="done"):
        self.running = False
        self.status_var.set(message)
        self._set_status_tone(tone)
        set_button(self.start_btn, enabled=True, text="Szukaj ponownie" if self.correlation_context else "Uruchom analizę")
        set_button(self.pause_btn, enabled=False, text="Wstrzymaj")
        set_button(self.stop_btn, enabled=False)
        self.pause_btn.hide()
        self.stop_btn.hide()
        has_results = RESULTS_FILE.exists()
        set_button(self.approve_btn, enabled=has_results)
        self.approve_btn.setVisible(has_results)
        set_button(self.report_btn, enabled=has_results and LOCATION_AUDIT_FILE.exists())
        if tone == "done":
            stopped = self.cancel_event.is_set()
            self.stage_label.setText("Analiza zatrzymana" if stopped else "100% · Analiza zakończona")
            if stopped:
                self._set_status_tone("partial")
        elif tone == "error":
            self.stage_label.setText("Analiza przerwana błędem")
        self._refresh_photo_tile()
        self._save_work_state()
        set_button(self.clear_cache_btn, enabled=True)
        set_button(self.select_photos_btn, enabled=True)
        review = self._active_rename_review()
        if review is not None:
            try:
                review._refresh()
            except (OSError, RuntimeError, ValueError) as exc:
                self.add_log(f"Nie można odświeżyć otwartego podglądu: {exc}")


ERROR_LOG_FILE = USER_CONFIG_DIR / "bledy.log"


def install_error_catcher(controller):
    """12.7: nieprzewidziany błąd nie znika po cichu (program z .exe nie ma konsoli) — trafia do pliku
    bledy.log w folderze ustawień i do krótkiego komunikatu w oknie (pasek okna „Sprawdź” albo dziennik)."""
    import traceback
    previous = sys.excepthook
    shown = {"at": 0.0}

    def catcher(kind, value, trace):
        if issubclass(kind, KeyboardInterrupt):
            previous(kind, value, trace)
            return
        text = "".join(traceback.format_exception(kind, value, trace))
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with ERROR_LOG_FILE.open("a", encoding="utf-8") as stream:
                stream.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} · GPS Renamer {APP_VERSION} ===\n{text}")
        except OSError:
            pass
        short = f"⚠ Błąd programu: {kind.__name__}: {value}"[:220]
        try:
            review = controller._active_rename_review()
            if review is not None and review.isVisible():
                review.message.setText(f"{short} — szczegóły: {ERROR_LOG_FILE}")
                review.message.setStyleSheet("color: #a40e26;")
                QTimer.singleShot(15000, lambda: isValid(review.message) and review.message.setStyleSheet(""))
            controller.add_log(f"{short} · zapisano w {ERROR_LOG_FILE}")
            if time.monotonic() - shown["at"] > 60:
                shown["at"] = time.monotonic()
                controller.status_var.set(short)
        except Exception:  # noqa: BLE001 — łapacz błędów sam nie może się wywrócić
            pass

    sys.excepthook = catcher

    def thread_catcher(args):
        """14.0: błąd w wątku analizy — tylko zapis do bledy.log i komunikat przez kolejkę zdarzeń
        (widżetów Qt nie wolno dotykać spoza głównego wątku)."""
        if args.exc_type is SystemExit:
            return
        text = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        try:
            USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            with ERROR_LOG_FILE.open("a", encoding="utf-8") as stream:
                stream.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} · GPS Renamer {APP_VERSION} · wątek "
                             f"{getattr(args.thread, 'name', '?')} ===\n{text}")
        except OSError:
            pass
        controller.events.put(("log", f"⚠ Błąd w tle: {args.exc_type.__name__}: {args.exc_value} · zapisano w "
                                      f"{ERROR_LOG_FILE}"[:300]))

    threading.excepthook = thread_catcher


def main():
    if len(sys.argv) in (4, 5) and sys.argv[1] == "--qt-review":
        try:
            from qt_address_review import main as review_main
        except ImportError:
            return 2
        return review_main(Path(sys.argv[2]), Path(sys.argv[3]),
                           Path(sys.argv[4]) if len(sys.argv) == 5 else None)
    application = QApplication(sys.argv)
    configure_application(application)
    splash = None
    if "--bez-powitania" not in sys.argv:  # 17.0: ekran powitalny (autor, licencja, współtwórcy)
        from qt_about import show_splash
        splash = show_splash(APP_VERSION)
        application.processEvents()
    started = time.monotonic()
    root = QWidget()
    controller = GPSRenamerApp(root)
    install_error_catcher(controller)
    options = launch.parse(sys.argv[1:])
    if options:
        controller.apply_launch(options)
    if splash is not None:
        while time.monotonic() - started < 1.2:
            application.processEvents()
            time.sleep(0.03)
        splash.finish(root)
        splash.close()
    root.show()
    if getattr(controller, "wants_welcome", False):  # kreator nad głównym oknem, nigdy pod ekranem powitalnym
        QTimer.singleShot(300, controller.trips_page.run_welcome)
    code = application.exec()
    controller.finish_launch()
    return code


if __name__ == "__main__":
    sys.exit(main())
