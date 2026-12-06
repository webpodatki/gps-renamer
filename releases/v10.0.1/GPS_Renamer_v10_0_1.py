# GPS RENAMER v10.0.1 — korelacja adresów i grupowa weryfikacja zdjęć
# Szybki przebieg Nominatim + osobny etap trudnych adresów Overpass.
# Interfejs Tkinter: postęp, komunikaty, pauza, wznowienie i zatrzymanie. EXIF aparatu i unikalne nazwy propozycji.

import csv
import collections
import json
import math
import os
import queue
import subprocess
import sys
import tempfile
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

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
OVERPASS_URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
USER_AGENT = f"GPS_Renamer/10.0.1 ({EMAIL})"
NOMINATIM_DELAY = 1.1
SERVICE_FAILURE_LIMIT = 3
SERVICE_COOLDOWN = 60.0
HTTP_TIMEOUT = 10
OVERPASS_RADIUS_M = 15  # domyślny promień wyszukiwania
SEARCH_RADIUS_OPTIONS = (15, 30, 50, 100, 200)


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


def reverse_lookup(lat, lon, radius_m=OVERPASS_RADIUS_M):
    params = urllib.parse.urlencode({"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 18, "addressdetails": 1})
    obj = http_json(NOMINATIM_URL + "?" + params)
    address = obj.get("address") or {}
    place = next((str(address[key]).strip() for key in ("city", "town", "village", "hamlet", "isolated_dwelling")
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


def correlate_addresses(photo_data, results, radius=15, seconds=120, checkpoint=lambda: True):
    """Return per-photo decisions without changing the source results."""
    def address(point):
        return tuple(str(part).strip() for part in results.get(coord_key(*point), {}).get("parts", ()))

    def normalized(parts):
        return tuple(" ".join(unicodedata.normalize("NFC", x).casefold().split()) for x in parts)

    ordered = sorted(
        ((path, dt, gps, camera_signature(camera)) for path, dt, gps, camera in photo_data
         if dt and gps and camera_signature(camera)),
        key=lambda row: (row[3], row[1], str(row[0]).casefold(), str(row[0])),
    )
    decisions = {}
    groups = []
    active = []
    previous_camera = None
    for path, dt, gps, camera in ordered:
        if not checkpoint():
            return {}
        if camera != previous_camera:
            active = []
            previous_camera = camera
        active = [g for g in active if (dt - g[0][1]).total_seconds() <= seconds]
        eligible = [g for g in active if all(haversine(*gps, *row[2]) <= radius for row in g)]
        if len(eligible) > 1:
            decisions[path] = {"reason": "Zdjęcie pasuje do kilku grup"}
            continue
        if eligible:
            eligible[0].append((path, dt, gps))
        else:
            group = [(path, dt, gps)]
            active.append(group)
            groups.append(group)

    for index, group in enumerate(groups, 1):
        if not checkpoint():
            return {}
        if len(group) < 2:
            continue
        strong = {}
        sources = {}
        for path, _, gps in group:
            key = coord_key(*gps)
            result = results.get(key, {})
            parts = address(gps)
            sources[key] = (result, parts)
            distance = result.get("distance_m")
            if (complete(parts) and result.get("confidence") == "WYSOKA"
                    and isinstance(distance, (int, float)) and 0 <= distance <= radius):
                strong.setdefault(normalized(parts), {})[key] = parts
        winner = next(iter(strong.values())) if len(strong) == 1 else {}
        chosen = next(iter(winner.values())) if len(winner) >= 2 else ()
        distinct = {normalized(parts) for _, parts in sources.values() if complete(parts)}
        if chosen:
            for result, parts in sources.values():
                for candidate in result.get("candidates", []):
                    alternate = tuple(str(candidate.get(field) or (chosen[0] if field == "city" else ""))
                                      for field in ("city", "street", "number"))
                    distance = candidate.get("distance_m")
                    if (complete(alternate) and normalized(alternate) != normalized(chosen)
                            and isinstance(distance, (int, float)) and distance <= radius):
                        chosen = ()
                        break
                if not chosen:
                    break
        conflict = len(strong) > 1 or (not chosen and len(distinct) > 1)
        for path, _, gps in group:
            current = address(gps)
            result = results.get(coord_key(*gps), {})
            same = chosen and normalized(current) == normalized(chosen)
            decision = {"group": f"K{index}"}
            compatible = chosen and all(
                not value or value == normalized(chosen)[i]
                for i, value in enumerate(normalized(current[:3]))
            )
            weak_complete = complete(current) and result.get("confidence") in {"NISKA", "ŚREDNIA"}
            if chosen and not same and (compatible or weak_complete):
                decision["applied"] = chosen
            elif conflict or (not same and (len(distinct) > 1 or not complete(current))):
                decision["reason"] = "Adres grupy wymaga weryfikacji"
            decisions[path] = decision

    # A short run at one GPS key, bracketed by two nearby positions of the same camera.
    runs = []
    for row in ordered:
        if not checkpoint():
            return {}
        if (runs and row[3] == runs[-1][-1][3]
                and coord_key(*row[2]) == coord_key(*runs[-1][-1][2])
                and (row[1] - runs[-1][0][1]).total_seconds() <= seconds):
            runs[-1].append(row)
        else:
            runs.append([row])
    for index in range(1, len(runs) - 1):
        if not checkpoint():
            return {}
        before, run, after = runs[index - 1:index + 2]
        left, first, last, right = before[-1], run[0], run[-1], after[0]
        if not left[3] == first[3] == right[3]:
            continue
        if ((first[1] - left[1]).total_seconds() > seconds
                or (right[1] - last[1]).total_seconds() > seconds
                or (right[1] - left[1]).total_seconds() > 2 * seconds):
            continue
        if (haversine(*left[2], *right[2]) > min(30, 2 * radius)
                or min(haversine(*left[2], *first[2]), haversine(*last[2], *right[2])) < max(100, 4 * radius)):
            continue
        anchors = [parts for parts in (address(left[2]), address(right[2])) if complete(parts)]
        proposal = anchors[0] if anchors and len({normalized(parts) for parts in anchors}) == 1 else ()
        for path, _, _, _ in run:
            decisions[path] = {"group": f"S{index}", "reason": "Podejrzany skok GPS i powrót",
                               "proposal": proposal, "jump": True}
    return decisions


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
            if service_refused(exc) or isinstance(exc, urllib.error.HTTPError) and exc.headers and exc.headers.get("Retry-After"):
                raise
    raise last_error or RuntimeError("Brak odpowiedzi Overpass")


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
            ("Zdjęcia w grupach", sum(bool(row.get("Grupa korelacji")) for row in photos), "Grupy korelacji i serie do weryfikacji."),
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
        title = ttk.Frame(self.window, style="Title.TFrame", padding=(15, 5))
        title.pack(fill="x")
        ttk.Label(title, text="GPS Renamer · Podgląd i zmiana nazw", style="Title.TLabel").pack(anchor="w")
        ttk.Separator(self.window).pack(fill="x")
        outer = ttk.Frame(self.window, padding=(15, 9))
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=f"Folder zdjęć · {self.folder.name}", wraplength=1100).pack(anchor="w")
        ttk.Label(
            outer,
            text="Wybierz zdjęcia do korekty adresu. Dwuklik w proponowaną nazwę pozwala ją edytować.",
            wraplength=1100,
        ).pack(anchor="w", pady=(4, 8))
        columns = ("ok", "original", "confidence", "target", "gps", "reason")
        table_frame = ttk.Frame(outer)
        table_frame.pack(fill="both", expand=True)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="extended", height=5)
        headings = {
            "ok": "Zatwierdź", "original": "Oryginalna nazwa",
            "target": "Proponowana nazwa",
            "confidence": "Pewność", "gps": "Kandydaci",
            "reason": "Uwagi",
        }
        widths = {"ok": 76, "original": 190, "target": 325, "confidence": 92, "gps": 110, "reason": 200}
        for col in columns:
            self.tree.heading(col, text=headings[col])
            self.tree.column(col, width=widths[col], minwidth=60, stretch=(col in {"original", "target", "reason"}))
        yscroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        xscroll = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll.grid(row=1, column=0, sticky="ew")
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
        address_controls = ttk.Frame(outer, style="Address.TFrame", padding=(9, 6))
        address_controls.pack(fill="x", pady=(6, 2))
        ttk.Label(address_controls, text="Adres zdjęć", style="Address.TLabel").pack(side="left", padx=(0, 8))
        ttk.Button(address_controls, text="Przypisz adres zaznaczonym…",
                   style="Centered.TButton", image=self.app.toolbar_icons["photos"], compound="left",
                   command=self._assign_selected_address).pack(side="left")
        ttk.Button(address_controls, text="Potwierdź adres sesji…",
                   style="Centered.TButton", image=self.app.toolbar_icons["approve"], compound="left",
                   command=self._confirm_session).pack(side="left", padx=6)

        self.series_btn = ttk.Button(address_controls, text="Serie adresów…", style="Primary.TButton",
                                     command=self._open_address_series)
        self.series_btn.pack(side="left", padx=6)

        controls = ttk.Frame(outer)
        controls.pack(fill="x", pady=(5, 0))
        for column in range(7):
            controls.grid_columnconfigure(column, weight=1, uniform="review_toolbar_buttons")

        def add_toolbar_button(column, text, icon_name, command):
            button = ttk.Button(controls, text=text, style="Centered.TButton",
                                image=self.app.toolbar_icons[icon_name], compound="left", command=command)
            button.grid(row=0, column=column, sticky="ew", padx=2)
            return button

        add_toolbar_button(0, "Zaznacz\nbezpieczne", "approve", self._select_safe)
        add_toolbar_button(1, "Odznacz\nwszystko", "deselect", self._deselect_all)
        add_toolbar_button(2, "Odśwież\nkontrolę", "refresh", self._refresh)
        self.rename_btn = add_toolbar_button(
            3, "Zatwierdź i\nzmień nazwy", "approve", self._execute
        )
        self.rename_btn.configure(style="Primary.TButton")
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

    def _address_context(self):
        context = getattr(self.app, "correlation_context", None)
        if (self.app.running or self.pending_action or self.rename_completed
                or not context or context[0] != self.folder or self.folder != PHOTO_FOLDER):
            self.inline_message.set("Korekta adresów dostępna po analizie zdjęć w bieżącym uruchomieniu.")
            return
        return context

    def _open_address_series(self):
        context = self._address_context()
        if not context:
            return
        temporary = tempfile.TemporaryDirectory(prefix="gps-renamer-review-")
        report = Path(temporary.name) / "wyniki_analizy_v7.csv"
        destination = Path(temporary.name) / "decyzje.json"
        launcher = [sys.executable]
        if not getattr(sys, "frozen", False):
            launcher.append(str(Path(__file__).resolve()))
        try:
            shutil.copyfile(RESULTS_FILE, report)
            process = subprocess.Popen([*launcher, "--qt-review", str(report), str(destination)],
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as exc:
            temporary.cleanup()
            self.inline_message.set(f"Nie można otworzyć weryfikacji serii: {exc}")
            return
        self.series_btn.state(["disabled"])

        def poll():
            status = process.poll()
            if status is None:
                self.app.root.after(150, poll)
                return
            try:
                if not self.window.winfo_exists():
                    return
                self.series_btn.state(["!disabled"])
                if status:
                    self.inline_message.set("Okno serii jest niedostępne. Sprawdź instalację PySide6.")
                elif destination.exists() and self._address_context() is context:
                    decisions = json.loads(destination.read_text(encoding="utf-8"))
                    self._apply_series_decisions(context, decisions)
            except (OSError, ValueError) as exc:
                self.inline_message.set(f"Nie można zastosować decyzji: {exc}")
            finally:
                temporary.cleanup()

        self.app.root.after(150, poll)

    def _apply_series_decisions(self, context, decisions):
        folder, photos, results, existing = context
        paths = {path.name: path for path, _, gps, _ in photos if gps and path.is_file()}
        if not isinstance(decisions, dict) or not decisions:
            raise ValueError("Brak decyzji dla zdjęć.")
        updated = dict(existing)
        for name, parts in decisions.items():
            if (name not in paths or not isinstance(parts, list) or len(parts) != 3
                    or any(not isinstance(part, str) or not part.strip() for part in parts)):
                raise ValueError("Decyzja dotyczy nieznanego zdjęcia lub niepełnego adresu.")
            path = paths[name]
            updated[path] = {**updated.get(path, {}), "applied": tuple(parts), "confirmed": True,
                             "manual": True, "reason": ""}
        self.app._write_report(photos, results, updated)
        self.app.correlation_context = (folder, photos, results, updated)
        self._refresh()
        self.inline_message.set(f"Zastosowano decyzje serii dla {len(decisions)} zdjęć. Sprawdź propozycje nazw.")

    def _assign_selected_address(self):
        context = self._address_context()
        if not context:
            return
        selected = {self.rows[int(iid)]["_original"] for iid in self.tree.selection()}
        _, photos, _, decisions = context
        members = {path: decisions.get(path, {}) for path, _, gps, _ in photos
                   if gps and path.name in selected and path.is_file()}
        if not selected or len(members) != len(selected):
            self.inline_message.set("Zaznacz istniejące zdjęcia z GPS, którym chcesz przypisać wspólny adres.")
            return
        names = "\n".join(sorted(selected)[:5])
        if len(selected) > 5:
            names += f"\n… i {len(selected) - 5} kolejnych"
        address = self._ask_address("Adres zaznaczonych zdjęć",
                                    f"Wybrano {len(selected)} zdjęć.\n{names}\n\n"
                                    "Podaj miejscowość, ulicę i numer oddzielone przecinkami.")
        if address:
            self._apply_address(context, members, address, manual=True)

    def _ask_address(self, title, prompt):
        entered = simpledialog.askstring(title, prompt, parent=self.window)
        if entered is None:
            return
        address = tuple(part.strip() for part in entered.split(","))
        if len(address) != 3 or not complete(address):
            self.inline_message.set("Wymagane są miejscowość, ulica i numer.")
            return
        return address

    def _confirm_session(self):
        context = self._address_context()
        if not context:
            return
        row = self._row_for_iid(self.tree.focus())
        group = row.get("Grupa korelacji") if row else None
        folder, photos, results, decisions = context
        members = {path: value for path, value in decisions.items()
                   if value.get("jump") and value.get("reason") and value.get("group") == group}
        if not members:
            self.inline_message.set("Wybierz wiersz z oznaczeniem podejrzanego skoku GPS.")
            return
        proposal = next(iter(members.values())).get("proposal", ())
        if proposal:
            if not messagebox.askyesno("Adres sesji", f"Przypisać adres {', '.join(proposal)} do {len(members)} zdjęć?",
                                       parent=self.window):
                return
        else:
            proposal = self._ask_address("Adres sesji", "Podaj miejscowość, ulicę i numer oddzielone przecinkami.")
            if not proposal:
                return
        self._apply_address(context, members, proposal)

    def _apply_address(self, context, members, address, manual=False):
        if self._address_context() is not context:
            return
        folder, photos, results, decisions = context
        updated = {**decisions, **{path: {**value, "applied": address, "confirmed": True,
                                        "manual": manual, "reason": ""}
                                 for path, value in members.items()}}
        try:
            self.app._write_report(photos, results, updated)
        except OSError as exc:
            self.inline_message.set(f"Nie udało się zapisać raportu: {exc}")
            return
        self.app.correlation_context = (folder, photos, results, updated)
        self._refresh()
        self.inline_message.set(f"Potwierdzono adres dla {len(members)} zdjęć. Sprawdź propozycje nazw.")

    def _refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        if not RESULTS_FILE.exists():
            self.inline_message.set("Brak danych analizy. Najpierw uruchom analizę zdjęć.")
            self.app.add_log("Nie można otworzyć podglądu: brak pliku wyników analizy.")
            return
        rows = _csv_rows(RESULTS_FILE)
        rows.sort(key=lambda row: (row.get("Data", ""), row.get("Godzina", ""),
                                   row.get("Oryginalna nazwa", "").casefold()))
        self.rows = build_rename_preview(self.folder, rows)
        for index, row in enumerate(self.rows):
            self.tree.insert("", "end", iid=str(index), values=(
                "☑" if row["_approved"] else "☐",
                row["_original"], "Sprawdź" if row.get("Weryfikacja korelacji") else row["_confidence"], row["_target"],
                (f"{len(row['_candidates'].split(' | '))} kand." if row.get("_candidates") else "—"),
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
            row["_original"], "Sprawdź" if row.get("Weryfikacja korelacji") else row["_confidence"], row["_target"],
            (f"{len(row['_candidates'].split(' | '))} kand." if row.get("_candidates") else "—"),
            row["_reason"]
        ))

    def _edit_target(self, event):
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if iid and col == "#5":
            row = self._row_for_iid(iid)
            if row and row.get("_candidates"):
                messagebox.showinfo("Kandydaci adresowi", row["_candidates"].replace(" | ", "\n"),
                                    parent=self.window)
            return
        if not iid or col != "#4":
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
        _icon_png_b64 = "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"
        self._window_icon = tk.PhotoImage(data=_icon_png_b64)
        self.root.iconphoto(True, self._window_icon)
        self.root.title("GPS Renamer 10.0.1 — analiza i weryfikacja adresów")
        self.root.geometry("930x680")
        self.root.minsize(900, 600)
        self.events = queue.Queue()
        self.worker = None
        self.pause_event = threading.Event()
        self.pause_event.set()
        self.cancel_event = threading.Event()
        self.running = False
        self._next_nominatim_at = 0.0
        self._online_retry_at = 0.0
        self.correlation_context = None
        self.total = 0
        self.done = 0
        self.selected_photo_paths = None
        self.active_photo_folder = Path(PHOTO_FOLDER)
        startup_migration_notes = _configure_photo_paths(PHOTO_FOLDER)
        self._build_ui()
        if startup_migration_notes:
            self.add_log("Uporządkowano istniejące pliki robocze w folderze GPS_Renamer_Dane.")
        self.add_log(f"Dane robocze programu: {DATA_FOLDER}")
        self.root.after(150, self._poll)

    def _configure_interface_style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        surface, paper, ink = "#F4F4F4", "#FFFFFF", "#212529"
        line, blue, selected = "#D1D4D7", "#27639B", "#E3EEF9"
        self.root.configure(background=surface)
        style.configure(".", font=("Segoe UI", 10), background=surface, foreground=ink)
        style.configure("TSeparator", background=line)
        style.configure("TCheckbutton", padding=(0, 3))
        style.configure("Title.TFrame", background=paper)
        style.configure("Title.TLabel", background=paper, font=("Segoe UI", 10, "bold"), padding=(0, 4))
        style.configure("Address.TFrame", background=selected)
        style.configure("Address.TLabel", background=selected, font=("Segoe UI", 10, "bold"))
        style.configure("Treeview", background=paper, fieldbackground=paper, foreground=ink, rowheight=32,
                        bordercolor=line, lightcolor=line, darkcolor=line, relief="flat")
        style.configure("Treeview.Heading", background=surface, foreground=ink, padding=(7, 5))
        style.map("Treeview", background=[("selected", selected)], foreground=[("selected", ink)])
        for name, background, border in (
            ("Centered.TButton", paper, line), ("Radius.TButton", paper, line),
            ("RadiusSelected.TButton", selected, blue), ("Primary.TButton", selected, blue),
        ):
            style.configure(name, background=background, bordercolor=border, lightcolor=background,
                            darkcolor=background, padding=(9, 4), anchor="center", relief="solid", borderwidth=1)
            style.map(name, background=[("disabled", surface), ("pressed", selected), ("active", "#EDF4FA")],
                      foreground=[("disabled", "#747B82")], bordercolor=[("focus", blue)])

    def _build_ui(self):
        self._configure_interface_style()
        title = ttk.Frame(self.root, style="Title.TFrame", padding=(15, 5))
        title.pack(fill="x")
        ttk.Label(title, text="GPS Renamer · Analiza zdjęć", style="Title.TLabel").pack(anchor="w")
        ttk.Separator(self.root).pack(fill="x")
        outer = ttk.Frame(self.root, padding=(15, 9))
        outer.pack(fill="both", expand=True)

        self.status_var = tk.StringVar(value="Gotowy do rozpoczęcia")
        self.folder_var = tk.StringVar(value=f"Folder zdjęć · {PHOTO_FOLDER.name}")
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 8))
        header.columnconfigure(0, weight=1, uniform="header")
        header.columnconfigure(1, weight=2, uniform="header")
        folder_label = ttk.Label(header, textvariable=self.folder_var, width=1)
        folder_label.grid(row=0, column=0, sticky="ew")
        status_label = ttk.Label(header, textvariable=self.status_var, width=1, anchor="center",
                                 justify="center", font=("Segoe UI", 10, "bold"))
        status_label.grid(row=0, column=1, sticky="ew", padx=12)
        for label in (folder_label, status_label):
            label.bind("<Configure>", lambda event: event.widget.configure(wraplength=event.width))

        # Ustawienia nazewnictwa i promienia wyszukiwania.
        self.naming_order = tk.StringVar(value="place_date")
        self.include_camera = tk.BooleanVar(value=True)
        self.camera_name_btn = ttk.Checkbutton(header, text="Dodaj nazwę aparatu do nazwy pliku",
                                               variable=self.include_camera, command=self._refresh_naming_buttons)
        self.camera_name_btn.grid(row=0, column=2, sticky="e")
        self.search_radius_var = tk.StringVar(value=str(OVERPASS_RADIUS_M))
        self.place_fallback = tk.BooleanVar(value=True)
        self.naming_example = tk.StringVar()
        self.network_note = tk.StringVar(value="Offline · zapisane lokalnie adresy")
        # Geokodowanie online jest domyślnie wyłączone. Użytkownik może je
        # świadomie włączyć; bez zgody analiza korzysta wyłącznie z lokalnego cache.
        self.online_lookup_var = tk.BooleanVar(value=False)
        self.correlation_enabled = tk.BooleanVar(value=True)
        self.correlation_radius = tk.StringVar(value="15")
        self.correlation_seconds = tk.StringVar(value="120")

        naming_controls = ttk.Frame(outer)
        naming_controls.pack(fill="x", pady=(3, 5))
        naming_controls.columnconfigure((0, 1), weight=1, uniform="naming")
        ttk.Label(naming_controls, text="Kolejność w nazwie pliku",
                  font=("Segoe UI", 9, "bold")).grid(row=0, column=0, sticky="w")
        self.place_date_btn = ttk.Button(naming_controls, style="Centered.TButton",
                                         command=lambda: self.set_naming_order("place_date"))
        self.date_place_btn = ttk.Button(naming_controls, style="Centered.TButton",
                                         command=lambda: self.set_naming_order("date_place"))
        self.place_date_btn.grid(row=1, column=0, sticky="ew", padx=(0, 3))
        self.date_place_btn.grid(row=1, column=1, sticky="ew", padx=(3, 0))
        ttk.Label(naming_controls, textvariable=self.naming_example).grid(row=2, column=0, columnspan=2, sticky="w")
        self._refresh_naming_buttons()

        ttk.Separator(outer).pack(fill="x", pady=4)
        search = ttk.Frame(outer)
        search.pack(fill="x")
        ttk.Label(search, text="Wyszukiwanie adresów", font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Label(search, textvariable=self.network_note).pack(side="left", padx=8)
        self.online_lookup_btn = ttk.Checkbutton(search, text="Geokodowanie online",
                                                 variable=self.online_lookup_var,
                                                 command=self._confirm_online_lookup)
        self.online_lookup_btn.pack(side="right")
        radii = ttk.Frame(outer)
        radii.pack(fill="x", pady=(2, 0))
        self.radius_buttons = {}
        for col, radius in enumerate(SEARCH_RADIUS_OPTIONS):
            radii.columnconfigure(col, weight=1, uniform="search_radius")
            button = ttk.Button(radii, command=lambda value=radius: self.set_search_radius(value))
            button.grid(row=0, column=col, sticky="ew", padx=(0, 4))
            self.radius_buttons[radius] = button
        ttk.Checkbutton(radii, text="Gdy brak adresu, użyj nazwy miejsca",
                        variable=self.place_fallback).grid(row=0, column=len(SEARCH_RADIUS_OPTIONS), sticky="e")
        self._refresh_radius_buttons()

        ttk.Separator(outer).pack(fill="x", pady=4)
        correlation = ttk.Frame(outer)
        correlation.pack(fill="x")
        ttk.Checkbutton(correlation, text="Ujednolicaj adresy bliskich zdjęć",
                        variable=self.correlation_enabled).pack(side="left")
        ttk.Label(correlation, text="Wspólny adres dla bliskich zdjęć. Wątpliwe wyniki do sprawdzenia.").pack(
            side="left", padx=8)
        limits = ttk.Frame(outer)
        limits.pack(fill="x")
        ttk.Label(limits, text="Maks. odległość między zdjęciami (m)").pack(side="left")
        ttk.Spinbox(limits, from_=5, to=50, width=4,
                    textvariable=self.correlation_radius).pack(side="left", padx=(4, 12))
        ttk.Label(limits, text="Maks. odstęp czasu (s)").pack(side="left")
        ttk.Entry(limits, width=5, textvariable=self.correlation_seconds).pack(side="left", padx=4)

        self.progress_panel = ttk.Frame(outer)
        self.progress = ttk.Progressbar(self.progress_panel, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(6, 2))
        self.count_var = tk.StringVar(value="0 / 0")
        ttk.Label(self.progress_panel, textvariable=self.count_var).pack(anchor="e")

        # Osobny pasek dla trudnych adresów — pokazuje postęp drugiej fazy.
        self.hard_progress_label = tk.StringVar(value="Trudne adresy: pasek obejmuje wyłącznie trudne lokalizacje")
        ttk.Label(self.progress_panel, textvariable=self.hard_progress_label,
                  font=("Segoe UI", 9)).pack(anchor="w", pady=(5, 0))
        self.hard_progress = ttk.Progressbar(self.progress_panel, mode="determinate", maximum=1, value=0)
        self.hard_progress.pack(fill="x", pady=(2, 2))

        self.current_file_var = tk.StringVar(value="Aktualna nazwa → oczekiwanie na rozpoczęcie")
        ttk.Label(self.progress_panel, textvariable=self.current_file_var, font=("Segoe UI", 9),
                  anchor="w", wraplength=850).pack(fill="x", pady=(4, 0))
        self.final_name_var = tk.StringVar(value="Proponowana nazwa końcowa → zostanie wyliczona po analizie")
        ttk.Label(self.progress_panel, textvariable=self.final_name_var, font=("Segoe UI", 9),
                  anchor="w", wraplength=850).pack(fill="x", pady=(1, 4))

        # Pasek narzędzi: dwie grupy zapewniające stałą kolejność przycisków.
        self.toolbar = ttk.Frame(outer)
        toolbar = self.toolbar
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

        button_style = {"width": 15, "style": "Centered.TButton"}
        self.select_photos_btn = ttk.Button(
            header, text="Wybierz zdjęcia", image=self.toolbar_icons["photos"], compound="left",
            command=self.choose_photos, style="Centered.TButton",
        )
        self.select_photos_btn.grid(row=0, column=3, sticky="e", padx=(12, 0))

        self.place_date_btn.configure(image=self.naming_icons["document"], compound="left")
        self.date_place_btn.configure(image=self.naming_icons["document"], compound="left")

        self.start_btn = ttk.Button(toolbar_left, text="Start", image=self.toolbar_icons["start"],
                                    compound="left", command=self.start, width=15, style="Primary.TButton")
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
            toolbar_left, text="Podgląd nazw",
            image=self.toolbar_icons["approve"], compound="left",
            command=self.open_rename_review,
            state="disabled", **button_style
        )
        self.approve_btn.pack(side="left", padx=3)

        # Po prawej: najpierw folder zdjęć, następnie raport wykonania.
        self.folder_btn = ttk.Button(
            toolbar_right, text="Otwórz folder",
            image=self.toolbar_icons["folder"], compound="left",
            command=self.open_folder, **button_style
        )
        self.folder_btn.pack(side="left", padx=3)

        self.report_btn = ttk.Button(
            toolbar_right, text="Raport",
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
            ("complete", "Adresy budynków"),
            ("places", "Nazwy miejsc bez adresu"),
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
        log_body = ttk.Frame(log_frame)
        log_body.pack(fill="both", expand=True)
        self.log = tk.Text(log_body, width=38, height=8, wrap="word", state="disabled",
                           font=("Segoe UI", 9), relief="flat", background="#FFFFFF", foreground="#212529")
        scroll = ttk.Scrollbar(log_body, command=self.log.yview)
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
            text="Najpierw miejsce", style="Primary.TButton" if selected == "place_date" else "Centered.TButton"
        )
        self.date_place_btn.configure(
            text="Najpierw data", style="Primary.TButton" if selected == "date_place" else "Centered.TButton"
        )

        place = "Flisa 13 – OnePlus 12" if self.include_camera.get() else "Flisa 13"
        example = f"{place} – 2026-08-21 – 001.jpg" if selected == "place_date" else f"2026-08-21 – {place} – 001.jpg"
        self.naming_example.set(f"Przykład: {example}")

    def _confirm_online_lookup(self):
        """Wymaga świadomego potwierdzenia przed wysłaniem współrzędnych GPS."""
        self.network_note.set("Offline · zapisane lokalnie adresy")
        if not self.online_lookup_var.get():
            self.add_log("Geokodowanie online wyłączone — współrzędne GPS nie będą wysyłane.")
            return
        accepted = messagebox.askyesno(
            "Geokodowanie online — przekazywanie lokalizacji",
            "Po włączeniu tej opcji program będzie wysyłał współrzędne GPS zdjęć "
            "do usług Nominatim i Overpass w celu ustalenia adresów. "
            "Usługi te są zewnętrzne i podlegają własnym zasadom prywatności. "
            "Pliki zdjęć nie są wysyłane. Czy włączyć geokodowanie online?",
            parent=self.root
        )
        self.online_lookup_var.set(bool(accepted))
        if accepted:
            self.network_note.set("Online · wyszukiwanie po zgodzie")
            self.add_log("Użytkownik świadomie włączył geokodowanie online.")
        else:
            self.add_log("Geokodowanie online pozostaje wyłączone.")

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
        self.folder_var.set(f"Folder zdjęć · {PHOTO_FOLDER.name}")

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
        self.folder_var.set(f"Folder zdjęć · {PHOTO_FOLDER.name}")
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
        self._active_correlation = None
        if self.correlation_enabled.get():
            try:
                radius, seconds = int(self.correlation_radius.get()), int(self.correlation_seconds.get())
                if not 5 <= radius <= 50 or seconds < 1:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Korelacja adresów", "Podaj odległość 5–50 m i dodatni czas w sekundach.")
                return
            self._active_correlation = radius, seconds
        self._previous_analysis = self.correlation_context
        self.correlation_context = None
        self._active_place_fallback = bool(self.place_fallback.get())
        self.running = True
        self.progress_panel.pack(before=self.toolbar, fill="x", pady=(4, 0))
        self._active_naming_order = self.naming_order.get()
        self._active_include_camera = self.include_camera.get()
        self._active_search_radius = int(self.search_radius_var.get())
        self._active_online_lookup = bool(self.online_lookup_var.get())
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

    def _wait_for_nominatim(self):
        while self._wait_if_paused():
            remaining = self._next_nominatim_at - time.monotonic()
            if remaining <= 0:
                self._next_nominatim_at = time.monotonic() + NOMINATIM_DELAY
                return True
            if self.cancel_event.wait(min(remaining, 0.1)):
                break
        return False

    def _pause_online_after_error(self, error, failures):
        retry_after = isinstance(error, urllib.error.HTTPError) and error.headers and error.headers.get("Retry-After")
        if not (service_refused(error) or retry_after or failures >= SERVICE_FAILURE_LIMIT):
            return False
        self._online_retry_at = time.monotonic() + service_retry_delay(error)
        self.events.put(("log", "Wstrzymano geokodowanie online po błędzie usługi. Zapisuję dotychczasowe adresy i odczytuję cache."))
        return True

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
            "places": sum(bool(result.get("place_name")) and not complete(result.get("parts", ()))
                          for result in results.values()) if self._active_place_fallback else 0,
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
            previous = self._previous_analysis
            same_photos = previous and previous[0] == PHOTO_FOLDER and previous[1] == photo_data
            previous_results = previous[2] if same_photos else {}
            results, unresolved = {}, []
            cache_hits = 0
            service_errors = 0
            failures = 0
            network_paused = self._active_online_lookup and time.monotonic() < self._online_retry_at
            if network_paused:
                self.events.put(("log", "Geokodowanie online nadal wstrzymane. Użyję zapisanych lokalnie adresów."))
            cached_total = sum(len(c) for c in caches if isinstance(c, dict))
            if cached_total:
                self.events.put(("log", f"Wykryto zapisane wyniki ({cached_total} wpisów cache). Poprawne wyniki zostaną wykorzystane ponownie, a nieudane lokalizacje ponownie sprawdzone."))
            camera_count = len(camera_signatures)
            keys = list(groups.items())
            self._emit_live_summary(photo_data, groups, results, camera_count, service_errors)
            self.events.put(("log", f"Unikalne lokalizacje GPS: {len(keys)}."))
            if self._active_online_lookup:
                self.events.put(("log", "Geokodowanie online aktywne — współrzędne GPS będą wysyłane do Nominatim i Overpass."))
            else:
                self.events.put(("log", "TRYB OFFLINE — bez połączeń geokodujących. Użyję wyłącznie zapisanych lokalnie wyników cache."))

            # FAZA 1: cache i Nominatim. Trudne adresy są tylko odkładane, nie blokują etapu.
            for i, (key, gps) in enumerate(keys, 1):
                if not self._wait_if_paused():
                    break
                cached = safe_cached_result(previous_results.get(key), self._active_search_radius)
                for source_cache in caches:
                    if cached:
                        break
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
                elif not self._active_online_lookup or network_paused:
                    source = "Geokodowanie online wstrzymane" if network_paused else "Tryb offline — brak lokalnego cache"
                    status = "ONLINE_WSTRZYMANE" if network_paused else "OFFLINE_BRAK_CACHE"
                    results[key] = {"parts": ("", "", ""), "source": source, "confidence": "BRAK",
                                    "status": status, "candidates": []}
                    for source_cache in caches:
                        entry = source_cache.get(key)
                        if isinstance(entry, dict) and entry.get("place_name"):
                            results[key]["place_name"] = entry["place_name"]
                            break
                    unresolved.append((key, gps, results[key]))
                    if not network_paused:
                        self.events.put(("log", f"Tryb offline: brak zapisanego adresu dla {key}; nie wysyłam GPS."))
                else:
                    if not self._wait_for_nominatim():
                        break
                    self.events.put(("status", f"Szybki etap: sprawdzanie GPS {i}/{len(keys)} — {key}"))
                    try:
                        result = reverse_lookup(*gps, radius_m=getattr(self, "_active_search_radius", OVERPASS_RADIUS_M))
                        failures = 0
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
                        failures += 1
                        results[key] = {"parts": ("", "", ""), "source": "Błąd Nominatim", "confidence": "BRAK",
                                        "status": "BŁĄD_NOMINATIM", "candidates": []}
                        unresolved.append((key, gps, results[key]))
                        log_error(f"Nominatim {key}: {exc}")
                        self.events.put(("log", f"Błąd geokodowania Nominatim: {exc}"))
                        network_paused = self._pause_online_after_error(exc, failures)
                save_json(PROGRESS_FILE, {"version": 7, "updated": datetime.now().isoformat(timespec="seconds"),
                          "phase": "szybki_etap", "unique_gps_processed": i, "unique_gps_total": len(keys),
                          "unresolved": [x[0] for x in unresolved]})
                easy_resolved = max(0, i - len(unresolved))
                self.events.put(("progress", easy_resolved, max(len(keys), 1),
                                 "Wykryte łatwe adresy"))
                self.events.put(("stats", cache_hits, len(unresolved), service_errors))
                self._emit_live_summary(photo_data, groups, results, camera_count, service_errors)

            if self.cancel_event.is_set():
                self._write_report(photo_data, results)
                self.events.put(("finished", "Zatrzymano po szybkim etapie. Dotychczasowy raport zapisany."))
                return

            # FAZA 2: trudne adresy; tylko po świadomym włączeniu geokodowania online.
            selected_radius = getattr(self, "_active_search_radius", OVERPASS_RADIUS_M)
            self.events.put(("log", f"Promień wyszukiwania adresów: {selected_radius} m."))
            total_unresolved = len(unresolved)
            self.events.put(("log", f"Szybki etap zakończony. Adresy do doprecyzowania: {total_unresolved}."))
            easy_resolved_total = max(0, len(keys) - total_unresolved)
            self.events.put(("progress", easy_resolved_total, max(len(keys), 1),
                             "Lokalizacje rozpoznane — zakończony etap łatwy"))
            self.events.put(("hard_progress", 0, total_unresolved))
            errors = service_errors
            failures = 0
            for j, (key, gps, base) in enumerate(unresolved, 1):
                if not self._active_online_lookup or network_paused:
                    break
                if not self._wait_if_paused():
                    break
                self.events.put(("status", f"Doprecyzowanie trudnych adresów: {j}/{total_unresolved} — {key}"))
                try:
                    candidates = overpass_candidates(*gps, radius_m=selected_radius)
                    failures = 0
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
                                  "candidates": candidates[:15], "place_name": base.get("place_name", "")}
                        results[key] = result
                        self.events.put(("log", f"Kandydat dla {key}: {first['city']}, {first['street']} {first['number']} ({first['distance_m']} m; {confidence})"))
                    else:
                        results[key] = {**base, "status": "BRAK_KANDYDATÓW", "candidates": []}
                        self.events.put(("log", f"Nie znaleziono kandydata dla {key}"))
                except Exception as exc:
                    errors += 1
                    failures += 1
                    network_paused = self._pause_online_after_error(exc, failures)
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

            decisions = {}
            if self._active_correlation and not self.cancel_event.is_set():
                self.events.put(("status", "Korelacja adresów zdjęć…"))
                radius, seconds = self._active_correlation
                decisions = correlate_addresses(photo_data, results, radius, seconds, self._wait_if_paused)
            if same_photos:
                decisions.update({path: decision for path, decision in previous[3].items()
                                  if decision.get("confirmed")})
            if self.cancel_event.is_set():
                decisions = {}
            self._write_report(photo_data, results, decisions)
            if not self.cancel_event.is_set():
                self.correlation_context = (Path(PHOTO_FOLDER), photo_data, results, decisions)
                new_addresses = sum(complete(result.get("parts", ()))
                                    and not complete(previous_results.get(key, {}).get("parts", ()))
                                    for key, result in results.items())
                self.events.put(("log", f"Przebieg {selected_radius} m — nowe adresy budynków: {new_addresses}."))
            if self._active_correlation:
                count = sum(bool(value.get("applied")) for value in decisions.values())
                review = sum(bool(value.get("reason")) for value in decisions.values())
                self.events.put(("log", f"Korelacja adresów — zmieniono {count}; do weryfikacji {review}."))
            self._emit_live_summary(photo_data, groups, results, camera_count, errors)
            if not self._active_online_lookup:
                self.events.put(("log", "Tryb offline zakończony. Nie wykonano żadnych zapytań do Nominatim ani Overpass."))
            if self.cancel_event.is_set():
                final_msg = "Analiza zatrzymana; raport częściowy zapisany"
            elif network_paused:
                final_msg = "Geokodowanie wstrzymane — dotychczasowe wyniki zapisane"
            else:
                final_msg = "Analiza zakończona — raport v7 zapisany"
            self.events.put(("log", f"Raport zdjęć: {RESULTS_FILE.name}; kontrola lokalizacji: {LOCATION_AUDIT_FILE.name}; mapa aparatów: {CAMERA_MAP_FILE.name}"))
            self.events.put(("finished", final_msg))
        except Exception as exc:
            log_error(f"BŁĄD GŁÓWNY: {exc}")
            self.events.put(("fatal", str(exc)))

    def _write_report(self, photo_data, results, decisions=None):
        decisions = decisions or {}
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
            source = dict(result)
            decision = decisions.get(path, {})
            if decision.get("applied"):
                result.update(parts=decision["applied"],
                              source="Potwierdzenie użytkownika" if decision.get("confirmed") else "Korelacja",
                              confidence="WYSOKA", distance_m="", candidates=[])
            # Kompletność adresu i pewność dopasowania są raportowane osobno.
            is_complete, normalized_status = classify_address(result) if gps else (False, "BRAK_GPS")
            result["status"] = normalized_status
            parts = result.get("parts", ("", "", ""))
            city, street, number = (list(parts) + ["", "", ""])[:3]
            place_only = bool(not is_complete and getattr(self, "_active_place_fallback", False)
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
                         "camera_label": camera_label, "source": source, "decision": decision, "place_only": place_only})
        naming_order = getattr(self, "_active_naming_order", "place_date")
        include_camera = getattr(self, "_active_include_camera", True)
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
            if street_name and number_name:
                location_parts = [city_name, street_name, number_name]
            else:
                location_parts = [city_name] if row["place_only"] else [city_name, "BN"]
            camera_parts = [row["camera_label"]] if include_camera else []
            if naming_order == "date_place":
                name_parts = [row["date"], row["time"], *location_parts, *camera_parts]
            else:
                name_parts = [*location_parts, *camera_parts, row["date"], row["time"]]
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
                        "Autor EXIF", "Uwagi", "Grupa korelacji", "Decyzja korelacji", "Weryfikacja korelacji",
                        "Adres źródłowy", "Źródło adresu pierwotnego", "Status źródłowy", "Pewność źródłowa", "Nazwa miejsca bez adresu"])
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
                            cam.get("serial", ""), cam.get("artist", ""), "; ".join(notes),
                            row["decision"].get("group", ""),
                            ("Ręczne przypisanie" if row["decision"].get("manual") else
                             "Potwierdzenie sesji" if row["decision"].get("confirmed") else
                             "Adres ujednolicony" if row["decision"].get("applied") else ""),
                            row["decision"].get("reason", ""), ", ".join(row["source"].get("parts", ())),
                            row["source"].get("source", ""), row["source"].get("status", ""),
                            row["source"].get("confidence", ""), row["city"] if row["place_only"] else ""])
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
        self.progress_panel.pack_forget()
        self.status_var.set(message)
        self.start_btn.configure(state="normal", text="Szukaj ponownie" if self.correlation_context else "Start")
        self.pause_btn.configure(state="disabled", text="Ⅱ  Wstrzymaj")
        self.stop_btn.configure(state="disabled")
        self.approve_btn.configure(state="normal" if RESULTS_FILE.exists() else "disabled")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--qt-review":
        try:
            from qt_address_review import main as review_main
        except ImportError:
            return 2
        return review_main(Path(sys.argv[2]), Path(sys.argv[3]))
    root = tk.Tk()
    GPSRenamerApp(root)
    root.mainloop()


if __name__ == "__main__":
    sys.exit(main())
