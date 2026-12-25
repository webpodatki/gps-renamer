"""16.1: pobieranie tras z kont w serwisach z darmowym łączem (Intervals.icu, Polar Flow).

Intervals.icu: klucz API i numer zawodnika z intervals.icu/settings (Developer Settings). Zbiera treningi
z wielu zegarków (Garmin, Polar, Suunto, Coros, Wahoo, Huawei, Zepp/Amazfit…). Aktywności, które trafiły
tam ze Stravy, nie są dostępne (zastrzeżenie Stravy) — pomijamy je.

Polar Flow (AccessLink v3): każdy użytkownik zakłada darmowego klienta na admin.polaraccesslink.com
z adresem zwrotnym REDIRECT_URL. Polar udostępnia treningi z ostatnich 30 dni, wgrane po połączeniu konta.

Trasy zapisywane są jako GPX w folderze serwisu: „Intervals - RRRR-MM-DD - Rodzaj - Nazwa (id).gpx”
(ten sam wzór co import archiwów, więc Historia wycieczek rozpoznaje rodzaj). Pobrane wcześniej pliki
są pomijane. Klucze trzymane w %APPDATA%\\GPS_Renamer\\konta.json, na Windows zaszyfrowane DPAPI.
"""
import base64
import json
import os
import re
import secrets
import ssl
import sys
import webbrowser
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

USER_AGENT = "GPS_Renamer/19.01"
INTERVALS_URL = "https://intervals.icu/api/v1"
POLAR_AUTH_URL = "https://flow.polar.com/oauth2/authorization"
POLAR_TOKEN_URL = "https://polarremote.com/v2/oauth2/token"
POLAR_API_URL = "https://www.polaraccesslink.com/v3"
REDIRECT_PORT = 5000
REDIRECT_URL = f"http://localhost:{REDIRECT_PORT}/oauth2_callback"
SERVICES = ("Intervals", "Polar")


class AccountError(Exception):
    """Błąd do pokazania użytkownikowi (po polsku)."""


def _config_dir():
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "GPS_Renamer"


def default_folder(service):
    return Path.home() / "Documents" / "GPS Renamer - trasy" / service


# --- przechowywanie kluczy -------------------------------------------------------------------------------

def _protect(text):
    data = text.encode("utf-8")
    if sys.platform == "win32":
        try:
            return "dpapi:" + base64.b64encode(_dpapi(data, True)).decode("ascii")
        except OSError:
            pass
    return "plain:" + base64.b64encode(data).decode("ascii")


def _unprotect(value):
    kind, _, payload = str(value or "").partition(":")
    raw = base64.b64decode(payload or b"")
    if kind == "dpapi":
        raw = _dpapi(raw, False)
    return raw.decode("utf-8")


def _dpapi(data, encrypt):
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    buffer = ctypes.create_string_buffer(data, len(data))
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    target = Blob()
    crypt32 = ctypes.windll.crypt32
    call = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    if not call(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target)):
        raise OSError("DPAPI")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(target.pbData)


def load_accounts():
    try:
        stored = json.loads((_config_dir() / "konta.json").read_text(encoding="utf-8"))
        return {name: json.loads(_unprotect(value)) for name, value in stored.items()}
    except (OSError, ValueError, UnicodeError, TypeError):
        return {}


def save_account(service, data):
    accounts = load_accounts()
    if data:
        accounts[service] = data
    else:
        accounts.pop(service, None)
    folder = _config_dir()
    folder.mkdir(parents=True, exist_ok=True)
    stored = {name: _protect(json.dumps(value)) for name, value in accounts.items()}
    (folder / "konta.json").write_text(json.dumps(stored, indent=2), encoding="utf-8")


# --- HTTP ------------------------------------------------------------------------------------------------

def _context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _request(url, headers=None, data=None, method=None, timeout=60):
    headers = {"User-Agent": USER_AGENT, **(headers or {})}
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout, context=_context()) as response:
            return response.status, response.read()
    except HTTPError as error:
        return error.code, error.read()
    except OSError as error:
        raise AccountError(f"Brak połączenia z serwisem: {error}") from error


def _safe(text, limit=60):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", str(text or "")).strip(" .")
    return re.sub(r"\s+", " ", text)[:limit].strip(" .")


def file_name(service, when, kind, name, item_id):
    parts = [service, when[:10], _safe(kind, 30) or "Aktywność", _safe(name) or "Trasa"]
    return " - ".join(parts) + f" ({_safe(item_id, 40)}).gpx"


def _existing_ids(folder):
    found = set()
    for path in Path(folder).glob("*.gpx"):
        match = re.search(r"\(([^()]+)\)$", path.stem)
        if match:
            found.add(match.group(1))
    return found


# --- Intervals.icu ---------------------------------------------------------------------------------------

def _intervals_headers(api_key):
    token = base64.b64encode(f"API_KEY:{api_key}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


def intervals_list(athlete_id, api_key, oldest, newest):
    """Lista aktywności z GPS: [{id, when, kind, name, km}] (bez tych ze Stravy)."""
    athlete = _safe(athlete_id, 20) or "0"
    query = urlencode({"oldest": f"{oldest:%Y-%m-%d}", "newest": f"{newest:%Y-%m-%d}T23:59:59"})
    status, body = _request(f"{INTERVALS_URL}/athlete/{athlete}/activities?{query}", _intervals_headers(api_key))
    if status in (401, 403):
        raise AccountError("Intervals.icu nie przyjął klucza. Sprawdź klucz API i numer zawodnika.")
    if status != 200:
        raise AccountError(f"Intervals.icu odpowiedział błędem {status}.")
    out = []
    for item in json.loads(body or b"[]"):
        if item.get("source") == "STRAVA":
            continue
        streams = item.get("stream_types")
        if streams is not None and "latlng" not in streams:
            continue
        out.append({"id": str(item.get("id")), "when": str(item.get("start_date_local") or ""),
                    "kind": item.get("type") or "", "name": item.get("name") or "",
                    "km": round((item.get("distance") or 0) / 1000, 2)})
    return out


def intervals_gpx(api_key, activity_id):
    status, body = _request(f"{INTERVALS_URL}/activity/{_safe(activity_id, 40)}/gpx-file",
                            _intervals_headers(api_key))
    if status != 200 or b"<trkpt" not in body:
        return None
    return body


MARK_START, MARK_END = "— GPS Renamer —", "— koniec —"


def merge_description(old, block):
    """Wstawia (albo podmienia) blok GPS Renamera w opisie aktywności; reszta opisu zostaje."""
    old = str(old or "")
    start, end = old.find(MARK_START), old.find(MARK_END)
    if start >= 0 and end > start:
        old = (old[:start] + old[end + len(MARK_END):]).strip()
    return (old + "\n\n" if old else "") + f"{MARK_START}\n{block.strip()}\n{MARK_END}"


def intervals_describe(api_key, activity_id, block):
    """16.1: dopisuje do opisu aktywności w Intervals.icu adresy i notatki ze zdjęć."""
    url = f"{INTERVALS_URL}/activity/{_safe(activity_id, 40)}"
    status, body = _request(url, _intervals_headers(api_key))
    if status in (401, 403):
        raise AccountError("Intervals.icu nie przyjął klucza.")
    if status != 200:
        raise AccountError(f"Nie znaleziono aktywności w Intervals.icu (błąd {status}).")
    text = merge_description(json.loads(body).get("description"), block)
    status, _body = _request(url, {**_intervals_headers(api_key), "Content-Type": "application/json"},
                             json.dumps({"description": text}).encode(), "PUT")
    if status != 200:
        raise AccountError(f"Intervals.icu nie zapisał opisu (błąd {status}).")
    return text


def activity_id(path):
    """Numer aktywności z nazwy pliku pobranego z konta: „Intervals - … (i123).gpx” → „i123”."""
    match = re.search(r"\(([^()]+)\)$", Path(path).stem)
    return match.group(1) if match else ""


def describe_photos(photos, start, end, margin_min=10):
    """Tekst opisu: liczba zdjęć, miejsca (miejscowość, ulica, numery) i notatki z czasu aktywności."""
    from geopackage import photo_time
    low = (datetime.fromisoformat(start) - timedelta(minutes=margin_min)).isoformat()
    high = (datetime.fromisoformat(end) + timedelta(minutes=margin_min)).isoformat()
    chosen = [item for item in photos if (photo_time(item) or "") and low <= photo_time(item) <= high]
    if not chosen:
        return ""
    places = {}
    for item in chosen:
        if item.get("ulica") or item.get("miejscowosc"):
            key = (item.get("miejscowosc") or "", item.get("ulica") or "")
            places.setdefault(key, [])
            if item.get("numer") and item["numer"] not in places[key]:
                places[key].append(item["numer"])
    lines = [f"Zdjęć: {len(chosen)}"]
    for (city, street), numbers in list(places.items())[:30]:
        lines.append("• " + ", ".join(part for part in (city, street) if part)
                     + (f" {', '.join(numbers[:15])}" if numbers else ""))
    notes = [item for item in chosen if item.get("notatka")]
    kinds = {}
    for item in notes:
        kinds[item.get("rodzaj") or "Notatka"] = kinds.get(item.get("rodzaj") or "Notatka", 0) + 1
    if notes:
        lines.append("Notatki: " + ", ".join(f"{kind} {count}" for kind, count in kinds.items()))
        for item in notes[:20]:
            where = " ".join(part for part in (item.get("ulica"), item.get("numer")) if part)
            lines.append(f"– {item.get('rodzaj') or 'Notatka'}: {item['notatka']}" + (f" ({where})" if where else ""))
    return "\n".join(lines)[:3000]


# --- Polar AccessLink ------------------------------------------------------------------------------------

def polar_authorize(client_id, client_secret, timeout=300):
    """Logowanie w przeglądarce → {token, user_id}. Rejestruje użytkownika w AccessLink (raz)."""
    state = secrets.token_urlsafe(16)
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = parse_qs(urlparse(self.path).query)
            if query.get("state", [""])[0] == state:
                result["code"] = query.get("code", [""])[0]
                result["error"] = query.get("error", [""])[0]
            text = ("Połączono z Polar Flow. Możesz zamknąć tę kartę i wrócić do GPS Renamera."
                    if result.get("code") else "Nie udało się połączyć z Polar Flow.")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<html><body style='font-family:sans-serif'><p>{text}</p></body></html>".encode())

        def log_message(self, *args):
            pass

    try:
        server = HTTPServer(("127.0.0.1", REDIRECT_PORT), Handler)
    except OSError as error:
        raise AccountError(f"Port {REDIRECT_PORT} jest zajęty przez inny program.") from error
    server.timeout = 1
    params = urlencode({"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT_URL,
                        "state": state})
    webbrowser.open(f"{POLAR_AUTH_URL}?{params}")
    deadline = datetime.now() + timedelta(seconds=timeout)
    try:
        while "code" not in result and datetime.now() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if not result.get("code"):
        raise AccountError("Logowanie do Polar Flow nie zostało dokończone.")
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode("ascii")
    data = urlencode({"grant_type": "authorization_code", "code": result["code"],
                      "redirect_uri": REDIRECT_URL}).encode()
    status, body = _request(POLAR_TOKEN_URL, {"Authorization": f"Basic {basic}", "Accept": "application/json",
                                              "Content-Type": "application/x-www-form-urlencoded"}, data, "POST")
    if status != 200:
        raise AccountError("Polar nie wydał klucza dostępu. Sprawdź numer i hasło klienta (client id/secret).")
    token_data = json.loads(body)
    token, user_id = token_data["access_token"], str(token_data.get("x_user_id", ""))
    status, _body = _request(f"{POLAR_API_URL}/users", {"Authorization": f"Bearer {token}",
                                                         "Content-Type": "application/json",
                                                         "Accept": "application/json"},
                             json.dumps({"member-id": f"gpsrenamer-{user_id}"}).encode(), "POST")
    if status not in (200, 201, 409):  # 409 = konto już połączone
        raise AccountError(f"Polar nie zarejestrował konta (błąd {status}). Zaakceptuj zgody w Polar Flow.")
    return {"token": token, "user_id": user_id}


def _polar_headers(token, accept="application/json"):
    return {"Authorization": f"Bearer {token}", "Accept": accept}


def polar_list(token, oldest, newest):
    status, body = _request(f"{POLAR_API_URL}/exercises", _polar_headers(token))
    if status == 401:
        raise AccountError("Połączenie z Polar wygasło. Kliknij „Połącz” jeszcze raz.")
    if status == 204:
        return []
    if status != 200:
        raise AccountError(f"Polar odpowiedział błędem {status}.")
    out = []
    for item in json.loads(body or b"[]"):
        when = str(item.get("start_time") or "")
        if not item.get("has_route") or not (f"{oldest:%Y-%m-%d}" <= when[:10] <= f"{newest:%Y-%m-%d}"):
            continue
        kind = item.get("detailed_sport_info") or item.get("sport") or ""
        out.append({"id": str(item.get("id")), "when": when, "kind": kind.replace("_", " ").title(),
                    "name": item.get("device") or "Polar", "km": round((item.get("distance") or 0) / 1000, 2)})
    return out


def polar_gpx(token, exercise_id):
    status, body = _request(f"{POLAR_API_URL}/exercises/{_safe(exercise_id, 40)}/gpx",
                            _polar_headers(token, "application/gpx+xml"))
    if status != 200 or b"<trkpt" not in body:
        return None
    return body


# --- wspólne pobieranie ----------------------------------------------------------------------------------

def download(service, account, oldest, newest, folder=None, progress=None):
    """Pobiera nowe trasy do folderu serwisu. → (folder, nowe pliki, pominięte)."""
    folder = Path(folder or default_folder(service))
    folder.mkdir(parents=True, exist_ok=True)
    if service == "Intervals":
        items = intervals_list(account["athlete_id"], account["api_key"], oldest, newest)
        fetch = lambda item: intervals_gpx(account["api_key"], item["id"])
    elif service == "Polar":
        items = polar_list(account["token"], oldest, newest)
        fetch = lambda item: polar_gpx(account["token"], item["id"])
    else:
        raise AccountError(f"Nieznany serwis: {service}")
    have = _existing_ids(folder)
    added, skipped = [], 0
    for number, item in enumerate(items, 1):
        if progress:
            progress(number, len(items))
        if item["id"] in have:
            skipped += 1
            continue
        body = fetch(item)
        if not body:
            continue
        target = folder / file_name(service, item["when"], item["kind"], item["name"], item["id"])
        target.write_bytes(body)
        added.append(str(target))
    return str(folder), added, skipped


def today_range(days=30):
    end = date.today()
    return end - timedelta(days=days), end
