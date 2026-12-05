# GPS RENAMER v9.3.6 — równe przyciski, stopka i czas w nazwie pliku
# Szybki przebieg Nominatim + osobny etap trudnych adresów Overpass.
# Interfejs Tkinter: postęp, komunikaty, pauza, wznowienie i zatrzymanie. EXIF aparatu i unikalne nazwy propozycji.

import csv
import collections
import json
import math
import os
import queue
import time
import uuid
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

from PIL import Image, ImageDraw, ImageTk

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


def _save_last_photo_folder(folder):
    try:
        USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        USER_SETTINGS_FILE.write_text(
            json.dumps({"last_photo_folder": str(Path(folder).resolve())},
                       ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
    except OSError:
        pass


PHOTO_FOLDER = _load_last_photo_folder()
DEFAULT_PHOTO_FOLDER = PHOTO_FOLDER
RENAME_JOURNAL_NAME = "GPS_Renamer_dziennik_zmian.json"
DATA_FOLDER_NAME = "GPS_Renamer_Dane"
EMAIL = "projekty.tkchopin@kotel.net.pl"
EXTENSIONS = {".jpg", ".jpeg"}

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
    RESULTS_FILE = DATA_FOLDER / "wyniki_analizy_v7.csv"
    LOCATION_AUDIT_FILE = DATA_FOLDER / "kontrola_lokalizacji_v7.csv"
    CAMERA_MAP_FILE = DATA_FOLDER / "identyfikatory_aparatow_v7.json"
    PROGRESS_FILE = DATA_FOLDER / "postep_analizy_v7.json"
    ERROR_FILE = DATA_FOLDER / "bledy_analizy_v7.txt"
    CLIENT_REPORT_FILE = PHOTO_FOLDER / "Raport_dla_klienta_GPS_Renamer_v9_0.xlsx"
    return migration_notes


import shutil
_startup_migration_notes = _configure_photo_paths(PHOTO_FOLDER)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
OVERPASS_URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
USER_AGENT = f"GPS_Renamer/9.3.6 ({EMAIL})"
NOMINATIM_DELAY = 1.1  # zgodnie z ograniczeniami publicznego Nominatim
HTTP_TIMEOUT = 10
OVERPASS_RADIUS_M = 50  # domyślny promień wyszukiwania
SEARCH_RADIUS_OPTIONS = (20, 50, 100, 200)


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
    return f"{lat:.5f},{lon:.5f}"


def rational(value):
    if isinstance(value, tuple):
        return float(value[0]) / float(value[1])
    return float(value)


def gps_decimal(values, ref):
    result = rational(values[0]) + rational(values[1]) / 60 + rational(values[2]) / 3600
    if ref in ("S", "W", b"S", b"W"):
        result = -result
    return result


def read_photo(path):
    """Odczytuje datę, GPS i identyfikatory aparatu z EXIF; nie modyfikuje zdjęcia."""
    with Image.open(path) as im:
        exif = im.getexif()
        raw_date = exif.get(36867) or exif.get(306)
        date_value = None
        if raw_date:
            try:
                date_value = datetime.strptime(str(raw_date), "%Y:%m:%d %H:%M:%S")
            except ValueError:
                pass
        gps = None
        try:
            g = exif.get_ifd(34853)
            lat, lon = gps_decimal(g[2], g[1]), gps_decimal(g[4], g[3])
            if -90 <= lat <= 90 and -180 <= lon <= 180:
                gps = (lat, lon)
        except (KeyError, TypeError, IndexError, ValueError, ZeroDivisionError):
            pass
        make = str(exif.get(271) or "").strip()
        model = str(exif.get(272) or "").strip()
        artist = str(exif.get(315) or "").strip()
        serial = ""
        try:
            exif_ifd = exif.get_ifd(34665)
            serial = str(exif_ifd.get(42033) or exif_ifd.get(42037) or "").strip()
        except Exception:
            pass
        camera = {"make": make, "model": model, "serial": serial, "artist": artist}
        return date_value, gps, camera


def http_json(url, data=None):
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "pl"}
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
        raise RuntimeError(f"Odpowiedź nie jest JSON ({content_type})") from exc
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
    return len(parts) >= 3 and all(str(x).strip() for x in parts[:3])


def reverse_lookup(lat, lon, radius_m=50):
    params = urllib.parse.urlencode({"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18, "addressdetails": 1})
    obj = http_json(NOMINATIM_URL + "?" + params)
    try:
        distance = haversine(lat, lon, float(obj.get("lat")), float(obj.get("lon")))
    except (TypeError, ValueError):
        distance = None
    if distance is not None and distance > radius_m:
        parts = ("", "", "")
        return {"parts": parts, "source": "Nominatim — wynik poza promieniem",
                "confidence": "BRAK", "status": "POZA_PROMIENIEM",
                "distance_m": round(distance, 1), "candidates": []}
    parts = address_parts(obj.get("address", {}))
    return {"parts": parts, "source": "Nominatim", "confidence": "WYSOKA" if complete(parts) else "DO_SPRAWDZENIA",
            "status": "ADRES_KOMPLETNY" if complete(parts) else "NIEPEŁNY_WYNIK",
            "distance_m": round(distance, 1) if distance is not None else "", "candidates": []}


def haversine(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(min(1, math.sqrt(a)))


def overpass_candidates(lat, lon, radius_m=None):
    radius_m = int(radius_m or OVERPASS_RADIUS_M)
    if radius_m not in SEARCH_RADIUS_OPTIONS:
        raise ValueError("Nieobsługiwany promień wyszukiwania.")
    q = f"""[out:json][timeout:8];(node(around:{radius_m},{lat},{lon})["addr:housenumber"];way(around:{radius_m},{lat},{lon})["addr:housenumber"];relation(around:{radius_m},{lat},{lon})["addr:housenumber"];);out center;"""
    data = urllib.parse.urlencode({"data": q}).encode()
    last_error = None
    # Każdy endpoint najwyżej raz; nie blokujemy całej analizy długimi retry.
    for endpoint in OVERPASS_URLS:
        try:
            obj = http_json(endpoint, data=data)
            candidates = []
            for el in obj.get("elements", []):
                tags = el.get("tags", {})
                number = tags.get("addr:housenumber", "")
                street = tags.get("addr:street") or tags.get("addr:place") or ""
                city = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village") or ""
                if not number or not street:
                    continue
                if el.get("type") == "node" and "lat" in el and "lon" in el:
                    d = haversine(lat, lon, el["lat"], el["lon"])
                else:
                    center = el.get("center") or {}
                    if not center:
                        continue
                    d = haversine(lat, lon, center.get("lat", lat), center.get("lon", lon))
                if d <= radius_m:
                    candidates.append({"city": city, "street": street, "number": number, "distance_m": round(d, 1)})
            unique = {}
            for c in candidates:
                k = (c["city"].casefold(), c["street"].casefold(), c["number"].casefold())
                if k not in unique or c["distance_m"] < unique[k]["distance_m"]:
                    unique[k] = c
            return sorted(unique.values(), key=lambda x: x["distance_m"])
        except Exception as exc:
            last_error = exc
            log_error(f"Overpass {coord_key(lat, lon)} {endpoint}: {exc}")
    raise RuntimeError(str(last_error or "Brak odpowiedzi Overpass"))


def safe_cached_result(value, radius_m=50):
    if not isinstance(value, dict):
        return None
    parts = value.get("parts")
    distance = value.get("distance_m")
    try:
        within_radius = distance not in ("", None) and float(distance) <= radius_m
    except (TypeError, ValueError):
        within_radius = False
    if complete(parts) and within_radius and not str(value.get("status", "")).startswith("BŁĄD"):
        return value
    return None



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



def filename_part(value):
    """Czyści element nazwy pliku, zachowując polskie znaki i spacje."""
    value = str(value or "").strip()
    value = re.sub(r'[<>:"/\\|?*]', "", value)
    value = re.sub(r"[\x00-\x1f]", "", value)
    return re.sub(r"\s+", " ", value).strip(" .")


def proper_polish_name(value):
    """Ujednolica zapis nazw miejsc i ulic z zachowaniem polskich znaków."""
    value = filename_part(value)
    if not value:
        return ""
    particles = {"i", "z", "ze", "w", "we", "na", "do", "od", "nad", "pod"}
    result = []
    for wi, word in enumerate(value.split()):
        chunks = word.split("-")
        formatted = []
        for chunk in chunks:
            if wi > 0 and chunk.casefold() in particles:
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
        if (not is_complete(row))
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


def _atomic_json_write(path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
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
    """Podgląd: GPS jest wymagany; niepełny adres jest dopuszczalny."""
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
        item["_has_gps"] = bool(gps_text)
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
    return normalized


def execute_rename_transaction(folder, selected_rows):
    """Zmienia nazwy wyłącznie zatwierdzonych pozycji; nigdy nie nadpisuje plików."""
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
    journal["transactions"].append(transaction)
    _atomic_json_write(journal_path, journal)

    try:
        for row in selected_rows:
            original = str(row["_original"])
            target = str(row["_target"])
            source, destination = folder / original, folder / target
            item = {"original": original, "target": target, "status": "PENDING"}
            transaction["items"].append(item)
            _atomic_json_write(journal_path, journal)
            if destination.exists():
                raise FileExistsError(f"Plik docelowy pojawił się w trakcie operacji: {target}")
            # Path.rename na Windows nie nadpisuje istniejącego pliku docelowego.
            source.rename(destination)
            item["status"] = "RENAMED"
            item["renamed_at"] = datetime.now().isoformat(timespec="seconds")
            _atomic_json_write(journal_path, journal)
        transaction["status"] = "COMPLETED"
    except Exception as exc:
        transaction["status"] = "PARTIAL"
        transaction["error"] = str(exc)
        _atomic_json_write(journal_path, journal)
        raise
    _atomic_json_write(journal_path, journal)
    return transaction


def undo_last_rename_transaction(folder):
    """Cofa ostatnią transakcję tylko tam, gdzie odwrócenie jest jednoznacznie bezpieczne."""
    folder = Path(folder)
    journal_path = _rename_journal_path(folder)
    journal = load_rename_journal(folder)
    candidates = [t for t in journal["transactions"] if t.get("status") in {"COMPLETED", "PARTIAL"}]
    if not candidates:
        raise RuntimeError("Brak transakcji, którą można cofnąć.")
    transaction = candidates[-1]
    renamed = []
    for item in transaction.get("items", []):
        if item.get("status") == "RENAMED":
            renamed.append(item)
        elif item.get("status") == "PENDING":
            # Odzyskanie po awarii pomiędzy Path.rename() a aktualizacją dziennika.
            current = folder / item.get("target", "")
            original = folder / item.get("original", "")
            if current.is_file() and not original.exists():
                item["status"] = "RENAMED"
                item["recovered_after_interruption"] = True
                renamed.append(item)
    if not renamed:
        raise RuntimeError("Ostatnia transakcja nie zawiera wykonanych zmian.")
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
        "items": [],
        "undo_of": transaction["id"],
    }
    journal["transactions"].append(undo)
    _atomic_json_write(journal_path, journal)
    try:
        for item in reversed(renamed):
            current = folder / item["target"]
            original = folder / item["original"]
            current.rename(original)
            undo["items"].append({"original": item["target"], "target": item["original"], "status": "RENAMED"})
            _atomic_json_write(journal_path, journal)
        undo["status"] = "UNDO_COMPLETED"
        transaction["status"] = "UNDONE"
    except Exception as exc:
        undo["status"] = "UNDO_PARTIAL"
        undo["error"] = str(exc)
        _atomic_json_write(journal_path, journal)
        raise
    _atomic_json_write(journal_path, journal)
    return undo


class RenameReviewWindow:
    """Podgląd, ręczna edycja i zatwierdzenie nazw przed wykonaniem operacji."""
    def __init__(self, app):
        self.app = app
        self.folder = Path(PHOTO_FOLDER)
        self.window = tk.Toplevel(app.root)
        self.window.title("GPS Renamer — podgląd i zmiana nazw")
        self.window.geometry("1250x720")
        self.window.minsize(1100, 520)
        self.rows = []
        self.tree = None
        self.pending_action = None
        self.rename_completed = False
        self._build()

    def _build(self):
        outer = ttk.Frame(self.window, padding=10)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=f"Folder: {self.folder}", wraplength=1100).pack(anchor="w")
        ttk.Label(
            outer,
            text="GPS jest wymagany. Niepełny adres (np. samo miasto i ulica) jest dozwolony. Niepewne dopasowania oznaczono do ręcznej decyzji. Dwuklik pozwala edytować nazwę. Sam podgląd nie zmienia plików.",
            wraplength=1100,
        ).pack(anchor="w", pady=(4, 8))
        columns = ("ok", "original", "target", "confidence", "gps", "reason")
        self.tree = ttk.Treeview(outer, columns=columns, show="headings", selectmode="extended")
        headings = {
            "ok": "Zatwierdź", "original": "Oryginalna nazwa",
            "target": "Proponowana nazwa (dwuklik — edycja)",
            "confidence": "Pewność", "gps": "Kandydaci GPS / doprecyzowanie",
            "reason": "Uwagi / blokada",
        }
        widths = {"ok": 75, "original": 225, "target": 330, "confidence": 95, "gps": 260, "reason": 300}
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], minwidth=60, stretch=(col in {"target", "reason"}))
        yscroll = ttk.Scrollbar(outer, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(outer, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.pack(fill="both", expand=True, side="top")
        yscroll.pack(side="right", fill="y")
        xscroll.pack(fill="x")
        self.tree.bind("<Double-1>", self._edit_target)
        self.tree.bind("<Button-1>", self._click_checkbox, add="+")
        self.tree.bind("<space>", self._toggle_selected)
        self.inline_message = tk.StringVar(value="Gotowy. Zaznacz zdjęcia do zmiany nazw.")
        self.inline_message_label = ttk.Label(
            outer, textvariable=self.inline_message, anchor="w",
            wraplength=1120, foreground="#444444"
        )
        self.inline_message_label.pack(fill="x", pady=(6, 2))

        self.confirm_frame = ttk.Frame(outer)
        self.confirm_label = ttk.Label(self.confirm_frame, text="")
        self.confirm_label.pack(side="left", fill="x", expand=True)
        self.confirm_yes = ttk.Button(
            self.confirm_frame, text="Tak, wykonaj",
            image=self.app.toolbar_icons["approve"], compound="left",
            command=self._confirm_pending
        )
        self.confirm_no = ttk.Button(
            self.confirm_frame, text="Anuluj",
            command=self._cancel_pending
        )

        # Siedem równych kolumn: każdy przycisk ma identyczną szerokość i wysokość.
        # Tkinter tk.Button zapewnia ten sam wygląd niezależnie od motywu ttk w Windows.
        controls = ttk.Frame(outer)
        controls.pack(fill="x", pady=(8, 0))
        for column in range(7):
            controls.grid_columnconfigure(column, weight=1, uniform="review_toolbar_buttons")
        controls.grid_rowconfigure(0, weight=1, minsize=54)

        review_button_padx = 3
        toolbar_button_style = {
            "width": 18,
            "height": 2,
            "relief": "raised",
            "bd": 1,
            "bg": "#F4F4F4",
            "fg": "#202020",
            "activebackground": "#E7E7E7",
            "activeforeground": "#202020",
            "disabledforeground": "#888888",
            "padx": 5,
            "pady": 4,
            "font": ("Segoe UI", 9),
            "cursor": "hand2",
            "anchor": "center",
            "justify": "center",
            # Taka sama grubość obramowania dla wszystkich przycisków.
            "highlightthickness": 2,
            "highlightbackground": "#C8C8C8",
            "highlightcolor": "#C8C8C8",
        }

        def add_toolbar_button(column, text, icon_name, command, *, approve=False):
            style = dict(toolbar_button_style)
            if approve:
                style.update({
                    "highlightbackground": "#00A651",
                    "highlightcolor": "#00A651",
                })
            button = tk.Button(
                controls, text=text,
                image=self.app.toolbar_icons[icon_name], compound="left",
                command=command, **style
            )
            button.grid(row=0, column=column, sticky="nsew", padx=review_button_padx)
            return button

        add_toolbar_button(0, "Zaznacz\nbezpieczne", "approve", self._select_safe)
        add_toolbar_button(1, "Odznacz\nwszystko", "deselect", self._deselect_all)
        add_toolbar_button(2, "Odśwież\nkontrolę", "refresh", self._refresh)
        self.rename_btn = add_toolbar_button(
            3, "Zatwierdź i\nzmień nazwy", "approve", self._execute, approve=True
        )
        self.open_folder_btn = add_toolbar_button(
            4, "Otwórz folder\nzdjęć", "folder", self._open_photo_folder
        )
        self.open_folder_btn.configure(state="disabled")
        self.open_report_btn = add_toolbar_button(
            5, "Otwórz raport", "excel", self._open_report
        )
        self.open_report_btn.configure(state="disabled")
        add_toolbar_button(6, "Cofnij ostatnią\nzmianę", "undo", self._undo)
        self._refresh()

    def _refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        if not RESULTS_FILE.exists():
            self.inline_message.set("Brak danych analizy. Najpierw uruchom analizę zdjęć.")
            self.app.add_log("Nie można otworzyć podglądu: brak pliku wyników analizy.")
            return
        rows = _csv_rows(RESULTS_FILE)
        self.rows = build_rename_preview(self.folder, rows)
        for index, row in enumerate(self.rows):
            self.tree.insert("", "end", iid=str(index), values=(
                "☑" if row["_approved"] else "☐",
                row["_original"], row["_target"], row["_confidence"],
                row.get("_candidates", "") or ("GPS obecny" if row.get("_has_gps") else "Brak GPS"),
                row["_reason"]
            ))
            # Domyślnie zaznaczamy do wykonania tylko pozycje z GPS i wysoką pewnością.
            if row["_approved"]:
                self.tree.selection_add(str(index))

    def _row_for_iid(self, iid):
        try:
            return self.rows[int(iid)]
        except (ValueError, IndexError):
            return None

    def _click_checkbox(self, event):
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if iid and col == "#1":
            row = self._row_for_iid(iid)
            if row:
                row["_approved"] = not row["_approved"]
                if row["_approved"]:
                    row["_reason"] = "Ręcznie zaakceptowano — sprawdź nazwę i kandydatów"
                else:
                    row["_reason"] = "Ręcznie odznaczono"
                self._update_item(iid, row)
                if row["_approved"]:
                    self.tree.selection_add(iid)
                else:
                    self.tree.selection_remove(iid)
            return "break"

    def _toggle_selected(self, _event=None):
        for iid in self.tree.selection():
            row = self._row_for_iid(iid)
            if not row:
                continue
            row["_approved"] = not row["_approved"]
            if row["_approved"]:
                row["_reason"] = "Ręcznie zaakceptowano — sprawdź nazwę i kandydatów"
            else:
                row["_reason"] = "Ręcznie odznaczono"
            self._update_item(iid, row)
        return "break"

    def _update_item(self, iid, row):
        self.tree.item(iid, values=(
            "☑" if row["_approved"] else "☐",
            row["_original"], row["_target"], row["_confidence"],
            row.get("_candidates", "") or ("GPS obecny" if row.get("_has_gps") else "Brak GPS"),
            row["_reason"]
        ))

    def _edit_target(self, event):
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if not iid or col != "#3":
            return
        row = self._row_for_iid(iid)
        if not row:
            return

        bbox = self.tree.bbox(iid, col)
        if not bbox:
            return
        x, y, width, height = bbox
        editor = ttk.Entry(self.tree)
        editor.insert(0, row["_target"])
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()
        editor.selection_range(0, "end")

        def save_edit(_event=None):
            new_name = editor.get().strip()
            editor.destroy()
            if not new_name:
                self.inline_message.set("Nazwa nie może być pusta. Pozostawiono poprzednią propozycję.")
                return
            row["_target"] = new_name
            row["_approved"] = False
            row["_reason"] = "Nazwa zmieniona ręcznie — zaznacz po sprawdzeniu"
            self._update_item(iid, row)
            self.inline_message.set(f"Zmieniono propozycję dla {row['_original']}. Sprawdź ją i zaznacz do zatwierdzenia.")
            self.app.add_log(f"Ręczna edycja nazwy: {row['_original']} → {new_name}")

        editor.bind("<Return>", save_edit)
        editor.bind("<FocusOut>", save_edit)
        editor.bind("<Escape>", lambda _e: editor.destroy())

    def _select_safe(self):
        for i, row in enumerate(self.rows):
            if row.get("_has_gps") and row["_approved"]:
                self.tree.selection_add(str(i))

    def _deselect_all(self):
        self.tree.selection_remove(self.tree.selection())

    def _undo(self):
        self.pending_action = "undo"
        self.confirm_label.configure(text="Cofnąć ostatnią transakcję zmiany nazw? Pliki muszą pozostać w tym folderze.")
        self.confirm_frame.pack(fill="x", pady=(4, 2), before=self.tree)
        self.confirm_yes.configure(text="Tak, cofnij")
        self.confirm_yes.pack(side="right", padx=3)
        self.confirm_no.pack(side="right", padx=3)
        self.inline_message.set("Potwierdź cofnięcie przyciskami poniżej. Nie otwarto dodatkowego okna.")

    def _cancel_pending(self):
        self.pending_action = None
        self.confirm_frame.pack_forget()
        self.confirm_yes.pack_forget()
        self.confirm_no.pack_forget()
        self.inline_message.set("Operacja anulowana.")

    def _confirm_pending(self):
        action = self.pending_action
        self.pending_action = None
        self.confirm_frame.pack_forget()
        self.confirm_yes.pack_forget()
        self.confirm_no.pack_forget()
        if action == "undo":
            try:
                result = undo_last_rename_transaction(self.folder)
                message = f"Cofnięto transakcję {result['undo_of']}. Nazwy plików zostały przywrócone."
                self.inline_message.set(message)
                self.app.add_log(message)
                self._refresh()
            except Exception as exc:
                self.inline_message.set(f"Nie można cofnąć zmian: {exc}")
                self.app.add_log(f"BŁĄD COFANIA: {exc}")
        elif action == "rename":
            self._perform_rename()

    def _execute(self):
        selected = [self._row_for_iid(iid) for iid in self.tree.selection()]
        selected = [r for r in selected if r]
        if not selected:
            self.inline_message.set("Nie wybrano zdjęć. Zaznacz pozycje, które mają otrzymać nowe nazwy.")
            self.app.add_log("Zatwierdzanie: nie wybrano żadnych zdjęć.")
            return

        errors = []
        targets = set()
        existing = {p.name.casefold(): p.name for p in self.folder.iterdir() if p.is_file()}
        for row in selected:
            original, target = row["_original"], row["_target"]
            if not row.get("_has_gps"):
                errors.append(f"{original}: brak GPS — zmiana nazwy niedozwolona")
                continue
            invalid = validate_target_filename(target)
            if invalid:
                errors.append(f"{original}: {invalid}")
            if target.casefold() in targets:
                errors.append(f"{original}: powtórzona nazwa docelowa {target}")
            targets.add(target.casefold())
            existing_name = existing.get(target.casefold())
            if existing_name and existing_name.casefold() != original.casefold():
                errors.append(f"{original}: plik docelowy już istnieje ({existing_name})")
            if not (self.folder / original).is_file():
                errors.append(f"{original}: nie znaleziono pliku źródłowego")

        if errors:
            message = "Nie można wykonać zmiany nazw:\n" + "\n".join(errors[:20])
            self.inline_message.set(message)
            self.app.add_log(message)
            return

        manual_count = sum(1 for r in selected if r["_confidence"] not in {"WYSOKA", "HIGH"})
        incomplete_count = sum(1 for r in selected if str(r.get("Adres kompletny", "")).strip().upper() != "TAK")
        summary = (
            f"Do zmiany: {len(selected)} zdjęć | ręcznie zaakceptowane niepewne: {manual_count} "
            f"| adres niepełny: {incomplete_count} | pominięte: {len(self.rows) - len(selected)}. "
            "Brak GPS pozostaje bez zmian. Kliknij ponownie „ZATWIERDŹ I ZMIEŃ NAZWY”, aby wykonać operację."
        )
        # Dolny przycisk „ZATWIERDŹ I ZMIEŃ NAZWY” jest jedynym
        # potwierdzeniem operacji. Nie pokazujemy drugiego zestawu
        # przycisków nad tabelą podsumowania.
        self.pending_action = None
        self.confirm_frame.pack_forget()
        self.confirm_yes.pack_forget()
        self.confirm_no.pack_forget()
        self.inline_message.set(summary)
        self.app.add_log(summary)
        self._perform_rename()

    def _perform_rename(self):
        selected = [self._row_for_iid(iid) for iid in self.tree.selection()]
        selected = [r for r in selected if r]
        try:
            result = execute_rename_transaction(self.folder, selected)
            self.app.active_photo_folder = Path(self.folder).resolve()
            message = f"Zmieniono nazwy {len(result['items'])} zdjęć. Dziennik: {RENAME_JOURNAL_NAME}"
            self.inline_message.set(message)
            self.app.add_log(message)
            self.rename_completed = True
            self.open_folder_btn.configure(state="normal")
            self.open_report_btn.configure(state="normal")
            self._refresh()
        except Exception as exc:
            self.inline_message.set(f"Błąd zmiany nazw: {exc}")
            self.app.add_log(f"BŁĄD ZMIANY NAZW: {exc}")
            self._refresh()



    def _open_photo_folder(self):
        import os
        if not self.rename_completed or not self.folder.is_dir():
            self.inline_message.set("Folder zdjęć będzie dostępny po pomyślnej zmianie nazw.")
            return
        try:
            os.startfile(str(self.folder.resolve()))
            self.inline_message.set("Otwarto folder zdjęć w Eksploratorze Windows.")
        except Exception as exc:
            self.inline_message.set(f"Nie udało się otworzyć folderu zdjęć: {exc}")

    def _open_report(self):
        import os
        if not self.rename_completed:
            self.inline_message.set("Raport będzie dostępny po pomyślnej zmianie nazw.")
            return
        try:
            output_path = create_client_excel_report(
                RESULTS_FILE, LOCATION_AUDIT_FILE, CLIENT_REPORT_FILE
            )
            os.startfile(str(output_path.resolve()))
            self.inline_message.set(f"Utworzono i otwarto raport: {output_path.name}")
            self.app.status_var.set(f"Raport zapisany: {output_path.name}")
            self.app.add_log(f"Utworzono i otwarto raport: {output_path}")
        except Exception as exc:
            self.inline_message.set(f"Nie udało się utworzyć lub otworzyć raportu: {exc}")
            self.app.add_log(f"BŁĄD RAPORTU: {exc}")


class GPSRenamerApp:
    def __init__(self, root):
        self.root = root
        # Własna ikona aplikacji — widoczna na pasku tytułu i pasku zadań Windows.
        _icon_png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAIAAAACACAYAAADDPmHLAAAHW0lEQVR4nO2da0zWVRzHv1xE8BIqUMIAbwSOGc0orzNTWipe2qzYak2ztdRe2GVqvkByaffWWk7KuXzjVtPZqk3Q1MkLL9RQt0xMEDNUFC+gyCMP14deNLZnDw/nfznnf3n8fz9vnOPwP4fz/ZzfOf/n/8ADEEIIIYQQQgjxEFF2dzhn475eu/uMNCo2L7ItF8s7YuDyWCmEZRdm8OqxQgTlF2Tw1qNSBGUXYvD2o0KEaBUDYfjOoGLepQVg+M4iO/9SJcRM5+XF82W69ASFWw4Y/h6z24FpAYyEz9DNY0QGMxKYEkBv+KLgW9oDZrp+oEmMH3hH1iuCUQkMCyATPkPXTzgZrJDAkAB6wmfwajErgl4JlNwG9sHw1RNu/lSeqXQLoLX6Gb51mJFA71attAIEw/DVYtV86hLA6Opn+NYQOq8qqoB0BWD49mJUAi00BTDygg/Dtwcj86yVn1QFCLaP4dtL8HzLVAHLDoEkMlAiAFe/M6iYd6EAov2DD3jchSgPUY7cAjyOtAAs/84iO/+sAB6HAngcCuBxKIDHoQAehwJ4HArgcSiAx6EAHocCeBwK4HEogMehAB6HAngcCuBxKIDHoQAehwJ4HArgcWKdHoCb6ejqRu2V2/i7/ibqG+/i2u17uN7UCp+/A/6OLnR292DI4DgMS4jDqIcSkJ2RjJzMFMyYNAbJiUOdHr4uXCfAhu8O4OiZS5Zd/4eSlzFm9IiwX+vtBWqv3sKJvy6jsroe5+tvoScgftOlz98Bn78Djc2tOPfvTQBAdHQUpuZmYNm8fORNGK36R1CK6wRwkrqG23j9k73S1wkEelF59jJ+r76MJTNzsebFmYiPc+dU8wxgIb29wK/HzmFdaTnaO7udHk5YKIANnK5twEe7jjg9jLBQAJs4cuoi/jh3xelh9MOdG5PLyHg4EQX5WXhyYjrGpY7E8CGD0dbehbqrTfitqhbllTWah0UA2H3kT0zNzbBhxPqJSAFEJ3mV5I59BCsK8zFj0ph+Xxs+ZDAmZ6dhcnYaFk6fiLXbyuDzdwqvd6qmAT5/J4YlxFk1ZMNwCwhDatJwfPFWIXasXxo2/FAeGz8axcvnarbr7gng0vVmFUNURkRWAKuIjo5C0Zw8rHx+CuLjBhn63ll54zA+bRT+uSYOuPlem8wQlcMKEMSEtCS8/dJMw+H38XhWqmYbf4e7bgcpgEL07O2JQ+NtGIl+KIBCbtzxabbJSk+yYST6oQCK6AkEcKqmQdgmKz0JKSPc9ZCIAijiUFUdmlrEB7ylT0+yaTT6ici7gFc+/NHU9329ZjGempiueDRAU0sbvtl7XNhmbOpILJw+UXnfsrACSOLzd2JdaTla7rcP2GZQbAw2rXgWsTHum+6IrABuoeV+O9ZuK0fNlVsDtomKAkqWF+DR9GQbR6YfCmCS+sa7WPdtGRpu3RO2e7doFubmT7BpVMahACaoOn8VxTsOwufvELZ7r2gWXpjtvoNfMBTAIL8crcZXu48Jn/7FREdjw6uzUTjNfYe+UCJSALueBgYTCPRi608nsKfijLBdfFwsNr/xnK6HSG4gIgWwm7b2LpTsPIjKs5eF7ZITh+Lz1QuQk5li08jkoQAaNDa3Yn3pfly81iRsl5OZgs9WLXDdK31aUAAB1Zdu4P3v9uNOq1/Y7pnJ47FxeYFr3/krIvJGbBOHTl7Ax7sq0NnVI2y3bP4TeHPxVERJfQy3c7jvpSkX8H1ZFTbtPCwMf1BsDEpeK8DKJfaEn7e9yJLrUoAgOrt68MHOQ9hZdlLYbsSwBGx9ZwnmTcm2ZVx94VshAbeAIE5faMDhk3Wa7e76/Fj15c+m+lgwLQfFy7TfP9hHaOh524twZuUeU32HgxUgAlFZCSiAixEFrUoCCuBStAJWtQ1QABdiV/gABfA8FMBl2Ln6ARfeBn66yrkPpJyWm4njpasd69/u8AFWANfgRPgABfA8FMAFOLX6AQqgHKMv0DgZPkABlGL0oY3T4QMUQBnhHtoYaR+KHeEDFEAJA4Vp1TN8lVAAScysdLesfoACSKMnrODA3RQ+QAGUoFcCt4UPUABlOBGeCiiAQmQkcEogCqAYM0E6WT2kBUiMp0OhGAlUNnzZ+Wd6FhEpZwKhABWbFw34Kw+FWw6oH80DRqgEWv+XQZSHKEclFYDbwMD0hTzQvzKomHcmZwNWrnxZpAQILjusAvYSPN8y27FmaqL9IxRKYA9G5lkrP+nEQu2jBNYSOr+yh3FdaWlZRAnswWj4eqq3ZUlRArVYNZ+6r2q0CgCUQBXh5lHF6gcUVwBKoB4z4RvB8B83mbNxX6+eduXF/X/Dp6Vd+6PVyP/IBG/kzs3UX7eRkaAPytAfUbW0InzApACAfgkAsQhEjJFybzR8QEIAwJgEfVAGbczs8WbCByQFAMxJQNRiNnxAwV2ATOdEHtn5V3KPRgmcQcW8Kw+OW4L1qFxwlq1ciqAeKyqt5aWbIshj5RZr+95NIbThmYoQQgghhBBiHf8BsamKOT4XA3YAAAAASUVORK5CYII="
        self._window_icon = tk.PhotoImage(data=_icon_png_b64)
        self.root.iconphoto(True, self._window_icon)
        self.root.title("GPS Renamer v9.3.6 — analiza adresów i aparatów")
        self.root.geometry("930x680")
        self.root.minsize(880, 560)
        self.events = queue.Queue()
        self.worker = None
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.cancel_event = threading.Event()
        self.running = False
        self.total = 0
        self.done = 0
        self.selected_photo_paths = None
        self.active_photo_folder = Path(PHOTO_FOLDER)
        self._build_ui()
        if _startup_migration_notes:
            self.add_log("Uporządkowano istniejące pliki robocze w folderze GPS_Renamer_Dane.")
        self.add_log(f"Dane robocze programu: {DATA_FOLDER}")
        self.root.after(150, self._poll)

    def _build_ui(self):
        outer = ttk.Frame(self.root, padding=8)
        outer.pack(fill="both", expand=True)

        # Duży napis programu zastępuje komunikat statusowy.
        # Nagłówek ma stałą wysokość na dwie linie tekstu, więc zmiana
        # długości komunikatu nie przesuwa elementów poniżej.
        self.status_var = tk.StringVar(value="Gotowy do rozpoczęcia")
        header = ttk.Frame(outer, height=48)
        header.pack(fill="x", pady=(0, 2))
        header.pack_propagate(False)
        header.columnconfigure(0, weight=1)
        header.rowconfigure(0, weight=1)
        ttk.Label(
            header, textvariable=self.status_var,
            font=("Segoe UI", 10, "bold"), wraplength=650,
            anchor="w", justify="left"
        ).grid(row=0, column=0, rowspan=2, sticky="nsew", pady=(2, 4))

        # Ustawienia nazewnictwa i promienia wyszukiwania.
        self.naming_order = tk.StringVar(value="place_date")
        self.search_radius_var = tk.StringVar(value="50")

        naming_controls = ttk.Frame(outer)
        naming_controls.pack(fill="x", pady=(3, 3))
        # Jedna wspólna siatka czterech równych kolumn dla obu rzędów.
        # Górne przyciski zajmują po dwie kolumny, dolne po jednej.
        for col in range(4):
            naming_controls.columnconfigure(col, weight=1, uniform="naming_radius_grid")

        naming_border_color = "#C9DDF0"  # bardzo jasny błękit
        place_date_border = tk.Frame(
            naming_controls, background=naming_border_color, padx=1, pady=1
        )
        place_date_border.grid(row=0, column=0, columnspan=2, sticky="ew", padx=(0, 3))
        self.place_date_btn = ttk.Button(
            place_date_border, text="Miejsce + data",
            command=lambda: self.set_naming_order("place_date"),
            compound="left", padding=(5, 5), style="NamingGrid.TButton"
        )
        self.place_date_btn.pack(fill="both", expand=True)

        date_place_border = tk.Frame(
            naming_controls, background=naming_border_color, padx=1, pady=1
        )
        date_place_border.grid(row=0, column=2, columnspan=2, sticky="ew", padx=(3, 0))
        self.date_place_btn = ttk.Button(
            date_place_border, text="Data + miejsce",
            command=lambda: self.set_naming_order("date_place"),
            compound="left", padding=(5, 5), style="NamingGrid.TButton"
        )
        self.date_place_btn.pack(fill="both", expand=True)

        radius_title = ttk.Label(
            naming_controls, text="Promień wyszukiwania",
            font=("Segoe UI", 9, "bold"), anchor="w"
        )
        radius_title.grid(row=1, column=0, columnspan=4, sticky="w", pady=(7, 2))

        for col in range(4):
            naming_controls.columnconfigure(col, weight=1, uniform="naming_radius_grid")

        self.radius_buttons = {}
        radius_border_colors = {
            20: "#C9E3D2",    # pastelowa zieleń
            50: "#E8E2B8",    # pastelowa żółć
            100: "#EED5BC",   # pastelowy pomarańcz
            200: "#EBCACA",   # pastelowa czerwień
        }
        for col, radius in enumerate(SEARCH_RADIUS_OPTIONS):
            border = tk.Frame(
                naming_controls, background=radius_border_colors[radius],
                padx=1, pady=1
            )
            border.grid(row=2, column=col, sticky="ew",
                        padx=(0 if col == 0 else 3, 0 if col == 3 else 3))
            button = ttk.Button(
                border, text=f"{radius} m",
                command=lambda value=radius: self.set_search_radius(value),
                padding=(5, 5), style="Radius.TButton"
            )
            button.pack(fill="both", expand=True)
            self.radius_buttons[radius] = button

        self._refresh_naming_buttons()
        self._refresh_radius_buttons()

        self.progress = ttk.Progressbar(outer, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(6, 2))
        self.count_var = tk.StringVar(value="0 / 0")
        ttk.Label(outer, textvariable=self.count_var).pack(anchor="e")

        # Osobny pasek dla trudnych adresów — pokazuje postęp drugiej fazy.
        self.hard_progress_label = tk.StringVar(value="Trudne adresy: pasek obejmuje wyłącznie trudne lokalizacje")
        ttk.Label(outer, textvariable=self.hard_progress_label,
                  font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 0))
        self.hard_progress = ttk.Progressbar(outer, mode="determinate", maximum=1, value=0)
        self.hard_progress.pack(fill="x", pady=(2, 2))

        self.current_file_var = tk.StringVar(value="Aktualna nazwa → oczekiwanie na rozpoczęcie")
        ttk.Label(outer, textvariable=self.current_file_var, font=("Segoe UI", 9),
                  anchor="w", wraplength=850).pack(fill="x", pady=(4, 0))
        self.final_name_var = tk.StringVar(value="Proponowana nazwa końcowa → zostanie wyliczona po analizie")
        ttk.Label(outer, textvariable=self.final_name_var, font=("Segoe UI", 9),
                  anchor="w", wraplength=850).pack(fill="x", pady=(1, 4))

        # Pasek narzędzi: dwie grupy zapewniające stałą kolejność przycisków.
        toolbar = ttk.Frame(outer)
        toolbar.pack(fill="x", pady=(6, 7), expand=False)
        toolbar_left = ttk.Frame(toolbar)
        toolbar_left.pack(side="left", anchor="w")
        toolbar_right = ttk.Frame(toolbar)
        toolbar_right.pack(side="right", anchor="e")

        def make_toolbar_icon(kind, color):
            # Smukłe piktogramy konturowe — bez ciężkich, wypełnionych kół.
            size = 36
            icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            draw = ImageDraw.Draw(icon)
            stroke = 2

            if kind == "start":
                # Delikatny zielony obrys koła i lekki symbol odtwarzania.
                draw.ellipse((4, 4, 31, 31), outline=color, width=stroke)
                draw.polygon([(14, 11), (14, 25), (25, 18)], fill=color)

            elif kind == "pause":
                # Dwie smukłe, zaokrąglone kreski w kolorze bursztynowym.
                draw.rounded_rectangle((11, 9, 15, 27), radius=2, outline=color, width=stroke)
                draw.rounded_rectangle((21, 9, 25, 27), radius=2, outline=color, width=stroke)

            elif kind == "stop":
                # Cienki czerwony kontur kwadratu z zaokrąglonymi narożnikami.
                draw.rounded_rectangle((7, 7, 29, 29), radius=5, outline=color, width=stroke)
                draw.rounded_rectangle((14, 14, 22, 22), radius=1, fill=color)

            elif kind == "approve":
                # Zielony ptaszek zatwierdzenia.
                draw.line([(6, 18), (14, 26), (30, 9)], fill=color, width=3, joint="curve")

            elif kind == "deselect":
                # Czerwony znak odznaczenia.
                draw.line([(8, 8), (28, 28)], fill=color, width=2)
                draw.line([(28, 8), (8, 28)], fill=color, width=2)

            elif kind == "refresh":
                # Niebieska strzałka odświeżania.
                draw.arc((5, 5, 29, 29), start=45, end=315, fill=color, width=2)
                draw.polygon([(25, 7), (31, 8), (28, 14)], fill=color)

            elif kind == "undo":
                # Bursztynowa strzałka cofania.
                draw.line([(8, 12), (8, 7), (3, 12), (8, 17)], fill=color, width=2, joint="curve")
                draw.arc((7, 7, 30, 29), start=190, end=40, fill=color, width=2)

            elif kind == "document":
                # Uniwersalna ikona kartki/pliku, jednakowa dla obu trybów nazw.
                draw.line([(9, 4), (22, 4), (29, 11), (29, 31), (9, 31),
                           (9, 4)], fill=color, width=stroke, joint="curve")
                draw.line([(22, 4), (22, 11), (29, 11)], fill=color, width=stroke)
                draw.line([(14, 17), (24, 17)], fill=color, width=stroke)
                draw.line([(14, 22), (24, 22)], fill=color, width=stroke)
                draw.line([(14, 27), (22, 27)], fill=color, width=stroke)

            elif kind == "photos":
                # Zielony kontur zdjęcia z zaznaczeniem — wybór fotografii.
                draw.rounded_rectangle((4, 6, 28, 26), radius=3,
                                       outline=color, width=stroke)
                draw.ellipse((9, 10, 14, 15), outline=color, width=stroke)
                draw.line([(7, 23), (14, 17), (19, 21), (23, 17), (27, 22)],
                          fill=color, width=stroke, joint="curve")
                draw.line([(25, 4), (25, 10)], fill=color, width=stroke)
                draw.line([(22, 7), (28, 7)], fill=color, width=stroke)

            elif kind == "excel":
                # Zielony kontur dokumentu z charakterystycznym symbolem X.
                draw.line([(12, 5), (24, 5), (30, 11), (30, 31), (12, 31),
                           (12, 5)], fill=color, width=stroke, joint="curve")
                draw.line([(24, 5), (24, 11), (30, 11)], fill=color, width=stroke)
                draw.rounded_rectangle((4, 12, 19, 27), radius=2,
                                       outline=color, width=stroke)
                draw.line([(8, 16), (15, 23)], fill=color, width=stroke)
                draw.line([(15, 16), (8, 23)], fill=color, width=stroke)

            else:
                # Elegancki konturowy folder: niebieski obrys, bez pełnej plamy.
                draw.line([(5, 12), (5, 9), (15, 9), (19, 13), (30, 13),
                           (30, 27), (5, 27), (5, 12)], fill=color, width=stroke, joint="curve")
                draw.line([(6, 15), (29, 15)], fill=color, width=stroke)

            return ImageTk.PhotoImage(icon.resize((24, 24), Image.Resampling.LANCZOS))

        self.toolbar_icons = {
            "start": make_toolbar_icon("start", "#168A50"),
            "pause": make_toolbar_icon("pause", "#C58A18"),
            "stop": make_toolbar_icon("stop", "#C94B4B"),
            "excel": make_toolbar_icon("excel", "#168A50"),
            "folder": make_toolbar_icon("folder", "#347DB8"),
            "photos": make_toolbar_icon("photos", "#168A50"),
            "approve": make_toolbar_icon("approve", "#168A50"),
            "deselect": make_toolbar_icon("deselect", "#C94B4B"),
            "refresh": make_toolbar_icon("refresh", "#347DB8"),
            "undo": make_toolbar_icon("undo", "#C58A18"),
        }
        self.naming_icons = {
            "document": make_toolbar_icon("document", "#347DB8"),
        }

        centered_button_style = ttk.Style()
        centered_button_style.configure("Centered.TButton", anchor="center", justify="center")
        centered_button_style.configure("NamingGrid.TButton", anchor="center", justify="center", padding=(5, 5))
        centered_button_style.configure("Radius.TButton", anchor="center", justify="center", padding=(5, 5))
        centered_button_style.configure(
            "RadiusSelected.TButton", anchor="center", justify="center",
            foreground="#176B45"
        )
        button_style = {"padding": (6, 3), "width": 15, "style": "Centered.TButton"}

        # Zielona, delikatna ramka. Szerokość odpowiada dwóm prawym przyciskom
        # dolnego paska razem; wysokość pozostaje taka sama jak ich wysokość.
        select_border = tk.Frame(header, background="#168A50", padx=1, pady=1)
        select_border.grid(row=0, column=1, rowspan=2, sticky="e", padx=(12, 0), pady=(0, 2))
        self.select_photos_btn = ttk.Button(
            select_border,
            text="Wybierz zdjęcia\ndo zmiany nazw",
            image=self.toolbar_icons["photos"],
            compound="left",
            command=self.choose_photos,
            width=32,
            padding=(6, 3),
            style="Centered.TButton"
        )
        self.select_photos_btn.pack(fill="both", expand=True)

        self.place_date_btn.configure(image=self.naming_icons["document"], compound="left")
        self.date_place_btn.configure(image=self.naming_icons["document"], compound="left")

        self.start_btn = ttk.Button(toolbar_left, text="Start", image=self.toolbar_icons["start"],
                                    compound="left", command=self.start, **button_style)
        self.start_btn.pack(side="left", padx=3)

        self.pause_btn = ttk.Button(toolbar_left, text="Wstrzymaj", image=self.toolbar_icons["pause"],
                                    compound="left", command=self.toggle_pause,
                                    state="disabled", **button_style)
        self.pause_btn.pack(side="left", padx=3)

        self.stop_btn = ttk.Button(toolbar_left, text="Zatrzymaj", image=self.toolbar_icons["stop"],
                                   compound="left", command=self.stop,
                                   state="disabled", **button_style)
        self.stop_btn.pack(side="left", padx=3)

        self.approve_btn = ttk.Button(
            toolbar_left, text="Zatwierdź",
            image=self.toolbar_icons["approve"], compound="left",
            command=self.open_rename_review,
            state="disabled", **button_style
        )
        self.approve_btn.pack(side="left", padx=3)

        # Po prawej: najpierw folder zdjęć, następnie raport wykonania.
        self.folder_btn = ttk.Button(
            toolbar_right, text="Otwórz folder\nzdjęć",
            image=self.toolbar_icons["folder"], compound="left",
            command=self.open_folder, **button_style
        )
        self.folder_btn.pack(side="left", padx=3)

        self.report_btn = ttk.Button(
            toolbar_right, text="Raport\nwykonania",
            image=self.toolbar_icons["excel"], compound="left",
            command=self.generate_client_report, **button_style
        )
        self.report_btn.pack(side="left", padx=3)

        stats = ttk.Frame(outer)
        stats.pack(fill="x", pady=(0, 8))
        self.cache_var = tk.StringVar(value="Z cache: 0")
        self.review_var = tk.StringVar(value="Do doprecyzowania: 0")
        self.error_var = tk.StringVar(value="Błędy usług: 0")
        for var in (self.cache_var, self.review_var, self.error_var):
            ttk.Label(stats, textvariable=var).pack(side="left", padx=(0, 20))

        # Podsumowanie po lewej, log po prawej.
        content = ttk.Frame(outer)
        content.pack(fill="both", expand=True)
        summary = ttk.LabelFrame(content, text="Podsumowanie analizy", padding=5, width=245)
        summary.pack(side="left", fill="y", padx=(0, 10))
        summary.pack_propagate(False)
        self.summary_vars = {}
        summary_fields = [
            ("photos", "Zdjęcia łącznie"),
            ("gps", "Zdjęcia z GPS"),
            ("no_gps", "Zdjęcia bez GPS"),
            ("locations", "Unikalne lokalizacje"),
            ("complete", "Adresy kompletne"),
            ("incomplete", "Lokalizacje niekompletne"),
            ("review_photos", "Zdjęcia do weryfikacji"),
            ("cameras", "Rozpoznane aparaty"),
            ("errors", "Błędy usług"),
        ]
        for key, label in summary_fields:
            line = ttk.Frame(summary)
            line.pack(fill="x", pady=0)
            ttk.Label(line, text=label, wraplength=0, font=("Segoe UI", 9), padding=(0, 0)).pack(side="left", anchor="w")
            var = tk.StringVar(value="—")
            self.summary_vars[key] = var
            ttk.Label(line, textvariable=var, font=("Segoe UI", 10, "bold"), padding=(0, 0)).pack(side="right", padx=(3, 0))

        log_frame = ttk.LabelFrame(content, text="Komunikaty programu", padding=6)
        log_frame.pack(side="left", fill="both", expand=True)
        self.log = tk.Text(log_frame, width=38, height=16, wrap="word", state="disabled", font=("Consolas", 9))
        scroll = ttk.Scrollbar(log_frame, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        # Stała stopka przypięta do dolnej krawędzi głównego okna.
        # Większa i ciemniejsza czcionka zapewnia czytelność przy skalowaniu Windows.
        footer = ttk.Frame(outer, height=24)
        footer.pack(side="bottom", fill="x", pady=(5, 0))
        footer.pack_propagate(False)
        self.footer_label = ttk.Label(
            footer,
            text="Copyright AI & Rafał Kotyła",
            font=("Segoe UI", 9),
            foreground="#555555",
            anchor="e"
        )
        self.footer_label.pack(side="right", fill="y")

    def set_naming_order(self, order):
        if order not in {"place_date", "date_place"}:
            return
        self.naming_order.set(order)
        self._refresh_naming_buttons()
        self.add_log("Kolejność nazwy pliku: " + ("miejsce + data" if order == "place_date" else "data + miejsce"))

    def _refresh_naming_buttons(self):
        selected = self.naming_order.get()
        self.place_date_btn.configure(
            text=("✓  Miejsce + data" if selected == "place_date" else "Miejsce + data")
        )
        self.date_place_btn.configure(
            text=("✓  Data + miejsce" if selected == "date_place" else "Data + miejsce")
        )

    def set_search_radius(self, radius):
        radius = int(radius)
        if radius not in SEARCH_RADIUS_OPTIONS:
            return
        previous = self.search_radius_var.get()
        self.search_radius_var.set(str(radius))
        self._refresh_radius_buttons()
        if previous != str(radius):
            self.add_log(f"Promień wyszukiwania adresu ustawiono na {radius} m.")

    def _refresh_radius_buttons(self):
        selected = int(self.search_radius_var.get())
        for radius, button in self.radius_buttons.items():
            if radius == selected:
                button.configure(text=f"✓  {radius} m", style="RadiusSelected.TButton")
            else:
                button.configure(text=f"{radius} m", style="Radius.TButton")

    def _radius_changed(self, _event=None):
        self.set_search_radius(self.search_radius_var.get())

    def add_log(self, text):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"{stamp}  {text}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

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

    def choose_photos(self):
        """Wybór konkretnych zdjęć; analiza obejmuje wyłącznie wskazane pliki."""
        selected = filedialog.askopenfilenames(
            title="Wybierz zdjęcia do zmiany nazw",
            initialdir=str(PHOTO_FOLDER) if PHOTO_FOLDER.is_dir() else str(_default_photo_folder()),
            filetypes=[("Zdjęcia JPG/JPEG", "*.jpg *.jpeg"), ("Wszystkie pliki", "*.*")]
        )
        if not selected:
            return
        paths = [Path(item) for item in selected]
        folders = {str(path.parent.resolve()).casefold() for path in paths}
        if len(folders) != 1:
            self.add_log("Wybierz zdjęcia z jednego folderu. Nie można mieszać folderów w jednej analizie.")
            self.status_var.set("Wybrane zdjęcia muszą pochodzić z jednego folderu.")
            return
        # Nowy wybór rozpoczyna nową sesję widoku: czyścimy komunikaty,
        # postęp i podsumowanie, ale nie kasujemy żadnych plików wynikowych.
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.count_var.set("0 / 0")
        self.progress.configure(maximum=100, value=0)
        self.hard_progress.configure(maximum=1, value=0)
        self.hard_progress_label.set("Trudne adresy: oczekiwanie na zakończenie etapu łatwego")
        self.current_file_var.set("Aktualna nazwa → oczekiwanie na rozpoczęcie")
        self.final_name_var.set("Proponowana nazwa końcowa → zostanie wyliczona po analizie")
        self.cache_var.set("Z cache: 0")
        self.review_var.set("Do doprecyzowania: 0")
        self.error_var.set("Błędy usług: 0")
        for variable in self.summary_vars.values():
            variable.set("—")
        self.approve_btn.configure(state="disabled")
        # Ustawiamy folder roboczy na katalog wskazanych zdjęć, aby podgląd,
        # raport i bezpieczna zmiana nazw pracowały na właściwych plikach.
        folder = paths[0].parent
        if folder != PHOTO_FOLDER:
            self._set_photo_folder(folder)
        _save_last_photo_folder(folder)
        self.active_photo_folder = Path(folder).resolve()
        self.selected_photo_paths = sorted(paths, key=lambda p: p.name.casefold())
        self.status_var.set(f"Wybrano {len(self.selected_photo_paths)} zdjęć do analizy")
        self.add_log(f"Wybrano {len(self.selected_photo_paths)} zdjęć do zmiany nazw.")

    def _set_photo_folder(self, selected):
        _configure_photo_paths(selected)
        _save_last_photo_folder(PHOTO_FOLDER)
        self.active_photo_folder = PHOTO_FOLDER.resolve()

    def choose_folder(self):
        selected = filedialog.askdirectory(
            title="Wybierz folder ze zdjęciami JPG/JPEG",
            initialdir=str(PHOTO_FOLDER) if PHOTO_FOLDER.is_dir() else str(_default_photo_folder())
        )
        if not selected:
            return
        _configure_photo_paths(selected)
        _save_last_photo_folder(PHOTO_FOLDER)
        self.active_photo_folder = PHOTO_FOLDER.resolve()
        self.selected_photo_paths = None
        self.status_var.set(f"Wybrany folder: {PHOTO_FOLDER}")
        self.add_log(f"Wybrano folder zdjęć: {PHOTO_FOLDER}")
        self.add_log(f"Dane robocze programu: {DATA_FOLDER}")

    def open_rename_review(self):
        if not RESULTS_FILE.exists():
            self.add_log("Brak wyników analizy. Najpierw uruchom analizę zdjęć.")
            self.status_var.set("Brak danych do podglądu.")
            return
        RenameReviewWindow(self)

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
        self.running = True
        self._active_naming_order = self.naming_order.get()
        self._active_search_radius = int(self.search_radius_var.get())
        self.approve_btn.configure(state="disabled")
        self.cancel_event.clear()
        self.pause_event.set()
        self.start_btn.configure(state="disabled")
        self.pause_btn.configure(state="normal", text="Wstrzymaj")
        self.stop_btn.configure(state="normal")
        self.status_var.set("Przygotowanie zdjęć…")
        self.hard_progress.configure(maximum=1, value=0)
        self.hard_progress_label.set("Trudne adresy: oczekiwanie na zakończenie etapu łatwego")
        self.worker = threading.Thread(target=self._worker, daemon=True)
        self.worker.start()

    def toggle_pause(self):
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.pause_btn.configure(text="▶  Wznów")
            self.events.put(("status", "Wstrzymano — bieżące wyniki są zapisane"))
        else:
            self.pause_event.set()
            self.pause_btn.configure(text="Ⅱ  Wstrzymaj")
            self.events.put(("status", "Wznawianie pracy…"))

    def stop(self):
        self.cancel_event.set()
        self.pause_event.set()
        self.status_var.set("Zatrzymywanie — zapisuję dotychczasowe wyniki…")

    def _wait_if_paused(self):
        while not self.pause_event.wait(0.2):
            if self.cancel_event.is_set():
                return False
        return not self.cancel_event.is_set()

    def _emit_live_summary(self, photo_data, groups, results, camera_count, errors):
        gps_count = sum(1 for _, _, gps, _ in photo_data if gps)
        complete_locations = sum(
            1 for key in groups
            if complete((list(results.get(key, {}).get("parts", ())) + ["", "", ""])[:3])
        )
        review_photos = sum(
            1 for _, _, gps, _ in photo_data
            if (not gps) or not complete(
                (list(results.get(coord_key(*gps), {}).get("parts", ())) + ["", "", ""])[:3]
            )
        )
        self.events.put(("summary", {
            "photos": len(photo_data),
            "gps": gps_count,
            "no_gps": len(photo_data) - gps_count,
            "locations": len(groups),
            "complete": complete_locations,
            "incomplete": len(groups) - complete_locations,
            "review_photos": review_photos,
            "cameras": camera_count,
            "errors": errors,
        }))

    def _worker(self):
        try:
            photos = (
                list(self.selected_photo_paths)
                if self.selected_photo_paths is not None
                else sorted(p for p in PHOTO_FOLDER.iterdir()
                            if p.is_file() and p.suffix.lower() in EXTENSIONS)
            )
            if not photos:
                raise RuntimeError("Nie znaleziono zdjęć JPG/JPEG")
            self.events.put(("log", f"Znaleziono {len(photos)} zdjęć. Odczytuję EXIF — bez połączeń internetowych."))
            photo_data, groups, camera_signatures = [], {}, set()
            for i, path in enumerate(photos, 1):
                if self.cancel_event.is_set():
                    break
                self.events.put(("current_file", path.name))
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

            legacy = load_json(LEGACY_CACHE, {})
            caches = [load_json(CACHE_V7, {}), load_json(CACHE_V6, {}), load_json(CACHE_V5, {}), load_json(CACHE_V4, {}), load_json(CACHE_V3, {}), load_json(CACHE_V2, {})]
            cache = caches[0]
            results, unresolved = {}, []
            cache_hits = 0
            service_errors = 0
            cached_total = sum(len(c) for c in caches if isinstance(c, dict))
            if cached_total:
                self.events.put(("log", f"Wykryto zapisane wyniki ({cached_total} wpisów cache). Poprawne wyniki zostaną wykorzystane ponownie, a nieudane lokalizacje ponownie sprawdzone."))
            camera_count = len(camera_signatures)
            keys = list(groups.items())
            self._emit_live_summary(photo_data, groups, results, camera_count, service_errors)
            self.events.put(("log", f"Unikalne lokalizacje GPS: {len(keys)}. Najpierw szybki przebieg adresowy."))

            # FAZA 1: cache i Nominatim. Trudne adresy są tylko odkładane, nie blokują etapu.
            for i, (key, gps) in enumerate(keys, 1):
                if not self._wait_if_paused():
                    break
                cached = None
                for source_cache in caches:
                    cached = safe_cached_result(source_cache.get(key), getattr(self, "_active_search_radius", OVERPASS_RADIUS_M))
                    if cached:
                        break
                if not cached:
                    old = legacy.get(key)
                    if isinstance(old, (list, tuple)) and len(old) >= 3 and complete(old[:3]):
                        cached = {"parts": tuple(str(x) for x in old[:3]), "source": "Stary cache — kompletny adres",
                                  "confidence": "DO_PORÓWNANIA", "status": "STARY_WYNIK_ZACHOWANY", "candidates": []}
                if cached:
                    results[key] = cached
                    cache_hits += 1
                    self.events.put(("log", f"Cache: {key} → {', '.join(cached['parts'])}"))
                else:
                    self.events.put(("status", f"Szybki etap: sprawdzanie GPS {i}/{len(keys)} — {key}"))
                    try:
                        result = reverse_lookup(*gps, radius_m=getattr(self, "_active_search_radius", OVERPASS_RADIUS_M))
                        results[key] = result
                        if complete(result["parts"]):
                            cache[key] = result
                            save_json(CACHE_V7, cache)
                            self.events.put(("log", f"Adres z Nominatim: {key} → {', '.join(result['parts'])}"))
                        else:
                            unresolved.append((key, gps, result))
                            self.events.put(("log", f"Adres niepełny: {key} — odłożono do etapu doprecyzowania"))
                    except Exception as exc:
                        service_errors += 1
                        results[key] = {"parts": ("", "", ""), "source": "Błąd Nominatim", "confidence": "BRAK",
                                        "status": "BŁĄD_NOMINATIM", "candidates": []}
                        unresolved.append((key, gps, results[key]))
                        log_error(f"Nominatim {key}: {exc}")
                        self.events.put(("log", f"Brak odpowiedzi Nominatim dla {key}: {exc}. Wrócę do tego na końcu."))
                save_json(PROGRESS_FILE, {"version": 7, "updated": datetime.now().isoformat(timespec="seconds"),
                          "phase": "szybki_etap", "unique_gps_processed": i, "unique_gps_total": len(keys),
                          "unresolved": [x[0] for x in unresolved]})
                easy_resolved = max(0, i - len(unresolved))
                self.events.put(("progress", easy_resolved, max(len(keys), 1),
                                 "Wykryte łatwe adresy"))
                self.events.put(("stats", cache_hits, len(unresolved), service_errors))
                self._emit_live_summary(photo_data, groups, results, camera_count, service_errors)
                # Publiczny Nominatim: maksymalnie około 1 zapytanie/s.
                if not cached and i < len(keys):
                    for _ in range(11):
                        if self.cancel_event.is_set() or not self.pause_event.wait(0.1):
                            break

            if self.cancel_event.is_set():
                self._write_report(photo_data, results)
                self.events.put(("finished", "Zatrzymano po szybkim etapie. Dotychczasowy raport zapisany."))
                return

            # FAZA 2: trudne adresy; promień wybiera użytkownik.
            selected_radius = getattr(self, "_active_search_radius", OVERPASS_RADIUS_M)
            self.events.put(("log", f"Promień wyszukiwania adresów: {selected_radius} m."))
            total_unresolved = len(unresolved)
            self.events.put(("log", f"Szybki etap zakończony. Adresy do doprecyzowania: {total_unresolved}."))
            easy_resolved_total = max(0, len(keys) - total_unresolved)
            self.events.put(("progress", easy_resolved_total, max(len(keys), 1),
                             "Lokalizacje rozpoznane — zakończony etap łatwy"))
            self.events.put(("hard_progress", 0, total_unresolved))
            errors = service_errors
            for j, (key, gps, base) in enumerate(unresolved, 1):
                if not self._wait_if_paused():
                    break
                self.events.put(("status", f"Doprecyzowanie trudnych adresów: {j}/{total_unresolved} — {key}"))
                try:
                    candidates = overpass_candidates(*gps, radius_m=selected_radius)
                    if candidates:
                        first = candidates[0]
                        gap = candidates[1]["distance_m"] - first["distance_m"] if len(candidates) > 1 else 999
                        confidence = "WYSOKA" if first["distance_m"] <= 12 and gap >= 8 else (
                            "ŚREDNIA" if first["distance_m"] <= 30 and gap >= 4 else "NISKA")
                        base_city = (list(base.get("parts", ())) + ["", "", ""])[0]
                        candidate_city = first.get("city") or base_city
                        result = {"parts": (candidate_city, first["street"], first["number"]),
                                  "source": "Overpass — kandydat budynku/adresu", "confidence": confidence,
                                  "status": "KANDYDAT_DO_WERYFIKACJI", "distance_m": first["distance_m"],
                                  "candidates": candidates[:15]}
                        results[key] = result
                        self.events.put(("log", f"Kandydat dla {key}: {first['city']}, {first['street']} {first['number']} ({first['distance_m']} m; {confidence})"))
                    else:
                        results[key] = {**base, "status": "BRAK_KANDYDATÓW", "candidates": []}
                        self.events.put(("log", f"Nie znaleziono kandydata dla {key}"))
                except Exception as exc:
                    errors += 1
                    results[key] = {**base, "status": "DO_RĘCZNEJ_WERYFIKACJI", "candidates": [], "error": str(exc)}
                    log_error(f"Overpass {key}: {exc}")
                    self.events.put(("log", f"Overpass niedostępny dla {key}; pozostawiam do ręcznej weryfikacji"))
                # Zapisujemy także niepewne wyniki, aby raport i wznowienie nie traciły postępu.
                cache[key] = results[key]
                save_json(CACHE_V7, cache)
                save_json(PROGRESS_FILE, {"version": 7, "updated": datetime.now().isoformat(timespec="seconds"),
                          "phase": "doprecyzowanie", "review_processed": j, "review_total": total_unresolved,
                          "unresolved": [x[0] for x in unresolved[j:]]})
                self.events.put(("progress", easy_resolved_total + j, max(len(keys), 1),
                                 "Lokalizacje rozpoznane — etap łatwy + trudny"))
                self.events.put(("hard_progress", j, total_unresolved))
                self.events.put(("stats", cache_hits, total_unresolved-j, errors))
                self._emit_live_summary(photo_data, groups, results, camera_count, errors)

            self._write_report(photo_data, results)
            self._emit_live_summary(photo_data, groups, results, camera_count, errors)
            final_msg = "Analiza zakończona — raport v7 zapisany" if not self.cancel_event.is_set() else "Analiza zatrzymana; raport częściowy zapisany"
            self.events.put(("log", f"Raport zdjęć: {RESULTS_FILE.name}; kontrola lokalizacji: {LOCATION_AUDIT_FILE.name}; mapa aparatów: {CAMERA_MAP_FILE.name}"))
            self.events.put(("finished", final_msg))
        except Exception as exc:
            log_error(f"BŁĄD GŁÓWNY: {exc}")
            self.events.put(("fatal", str(exc)))

    def _write_report(self, photo_data, results):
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
        for path, dt, gps, camera in photo_data:
            result = dict(results.get(coord_key(*gps), {})) if gps else {"parts": ("", "", ""), "source": "Brak GPS", "confidence": "BRAK", "status": "BRAK_GPS", "candidates": []}
            result.setdefault("parts", ("", "", ""))
            parts_check = (list(result.get("parts", ())) + ["", "", ""])[:3]
            # Kompletność adresu i pewność dopasowania są raportowane osobno.
            is_complete, normalized_status = classify_address(result) if gps else (False, "BRAK_GPS")
            result["status"] = normalized_status
            parts = result.get("parts", ("", "", ""))
            city, street, number = (list(parts) + ["", "", ""])[:3]
            date_text = dt.strftime("%Y-%m-%d") if dt else "Brak_daty"
            time_text = dt.strftime("%H-%M") if dt else "00-00"
            sig = camera_signature(camera)
            camera_id = camera_ids.get(sig, "APARAT_NIEZNANY")
            camera_label = camera_filename_label(camera)
            rows.append({"dt": dt, "path": path, "date": date_text, "time": time_text,
                         "gps": gps, "city": city, "street": street, "number": number,
                         "result": result, "camera": camera, "camera_id": camera_id,
                         "camera_label": camera_label})
        naming_order = getattr(self, "_active_naming_order", "place_date")
        if naming_order == "date_place":
            rows.sort(key=lambda r: (r["dt"] is None, r["dt"] or datetime.max,
                                     r["city"].casefold(), r["street"].casefold(),
                                     r["number"].casefold(), r["path"].name.casefold()))
        else:
            rows.sort(key=lambda r: (r["city"].casefold(), r["street"].casefold(),
                                     r["number"].casefold(), r["dt"] is None,
                                     r["dt"] or datetime.max, r["path"].name.casefold()))
        counters = {}
        for row in rows:
            city_name = proper_polish_name(row["city"]) or "Lokalizacja nieustalona"
            street_name = proper_polish_name(row["street"])
            number_name = filename_part(row["number"])
            location_parts = [city_name, street_name, number_name] if street_name and number_name else [city_name, "BN"]
            camera_name = row["camera_label"]
            if naming_order == "date_place":
                name_parts = [row["date"], row["time"], *location_parts, camera_name]
            else:
                name_parts = [*location_parts, camera_name, row["date"], row["time"]]
            counter_key = tuple(part.casefold() for part in name_parts)
            counters[counter_key] = counters.get(counter_key, 0) + 1
            row["proposed"] = " - ".join(name_parts + [f"{counters[counter_key]:03d}"]) + row["path"].suffix.lower()
            row["address_complete"] = complete((row["city"], row["street"], row["number"]))
            self.events.put(("name_pair", row["path"].name, row["proposed"]))
        with RESULTS_FILE.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Oryginalna nazwa", "Proponowana nazwa", "Data", "Godzina", "GPS",
                        "Miasto", "Ulica", "Numer budynku", "Adres kompletny", "Klasyfikacja adresu", "Źródło",
                        "Odległość m", "Pewność dopasowania", "Kandydaci",
                        "ID aparatu", "Producent aparatu", "Model aparatu", "Numer seryjny",
                        "Autor EXIF", "Uwagi"])
            for row in rows:
                result, cam = row["result"], row["camera"]
                gps_text = f"{row['gps'][0]:.6f},{row['gps'][1]:.6f}" if row["gps"] else ""
                candidates = " | ".join(f"{c['city']}, {c['street']} {c['number']} — {c['distance_m']} m" for c in result.get("candidates", []))
                notes = []
                if not row["address_complete"]: notes.append("BRAK KOMPLETNEGO ADRESU")
                if row["camera_id"] == "APARAT_NIEZNANY": notes.append("BRAK DANYCH APARATU")
                if not row["dt"]: notes.append("BRAK DATY EXIF")
                w.writerow([row["path"].name, row["proposed"], row["date"], row["time"], gps_text,
                            row["city"], row["street"], row["number"], "TAK" if row["address_complete"] else "NIE",
                            result.get("status", ""), result.get("source", ""), result.get("distance_m", ""),
                            result.get("confidence", "BRAK"), candidates,
                            row["camera_id"], cam.get("make", ""), cam.get("model", ""),
                            cam.get("serial", ""), cam.get("artist", ""), "; ".join(notes)])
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
                parts = list(result.get("parts", ("", "", "")))
                city, street, number = (parts + ["", "", ""])[:3]
                candidates = " | ".join(f"{c['city']}, {c['street']} {c['number']} — {c['distance_m']} m" for c in result.get("candidates", []))
                is_complete, normalized_status = classify_address(result)
                w.writerow([key, location_counts[key], city, street, number,
                            "TAK" if is_complete else "NIE",
                            result.get("source", "BRAK WYNIKU"), result.get("confidence", "BRAK"),
                            normalized_status, result.get("distance_m", ""),
                            candidates, result.get("error", "")])

    def _poll(self):
        try:
            while True:
                item = self.events.get_nowait()
                kind = item[0]
                if kind == "log":
                    self.add_log(item[1])
                elif kind == "status":
                    self.status_var.set(item[1])
                elif kind == "progress":
                    done, total, label = item[1:]
                    self.progress.configure(maximum=max(total, 1), value=done)
                    self.count_var.set(f"{done} / {total} — {label}")
                elif kind == "current_file":
                    self.current_file_var.set(f"Aktualna nazwa → {item[1]}")
                elif kind == "name_pair":
                    self.current_file_var.set(f"Aktualna nazwa → {item[1]}")
                    self.final_name_var.set(f"Proponowana nazwa końcowa → {item[2]}")
                elif kind == "hard_progress":
                    done, total = item[1:]
                    self.hard_progress.configure(maximum=max(total, 1), value=done)
                    if total:
                        percent = round(done / total * 100)
                        self.hard_progress_label.set(
                            f"Trudne adresy: {done} / {total} ({percent}%)"
                        )
                    else:
                        self.hard_progress_label.set("Trudne adresy: 0 / 0 (brak trudnych lokalizacji)")
                elif kind == "stats":
                    self.cache_var.set(f"Z cache: {item[1]}")
                    self.review_var.set(f"Do doprecyzowania: {item[2]}")
                    self.error_var.set(f"Błędy usług: {item[3]}")
                elif kind == "summary":
                    for key, value in item[1].items():
                        if key in self.summary_vars:
                            self.summary_vars[key].set(str(value))
                elif kind == "finished":
                    self._set_idle(item[1])
                    self.add_log(item[1])
                elif kind == "fatal":
                    self._set_idle("Wystąpił błąd")
                    self.add_log(f"BŁĄD PROGRAMU: {item[1]}")
        except queue.Empty:
            pass
        self.root.after(150, self._poll)

    def _set_idle(self, message):
        self.running = False
        self.status_var.set(message)
        self.start_btn.configure(state="normal")
        self.pause_btn.configure(state="disabled", text="Ⅱ  Wstrzymaj")
        self.stop_btn.configure(state="disabled")
        self.approve_btn.configure(state="normal" if RESULTS_FILE.exists() else "disabled")


def main():
    root = tk.Tk()
    GPSRenamerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
