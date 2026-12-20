# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""18.0: planowanie wycieczek (jak w Mapy.com) — logika bez Qt.

Plan = start, punkty pośrednie i meta; odcinek między dwoma punktami wyznacza silnik tras
(Mapy.com REST API albo openrouteservice; każdy użytkownik wpisuje własny darmowy klucz)
albo jest rysowany ręcznie prostą linią. Do tego: wysokości i profil, nawierzchnie, czas przejścia,
wschód/zachód słońca i godzina powrotu, pogoda (Open-Meteo), ciekawe miejsca przy trasie (Overpass),
szukanie miejsca po nazwie, zapis/odczyt GPX i porównanie planu z przejściem."""
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from xml.sax.saxutils import escape

USER_AGENT = "GPS_Renamer/18.0 (+https://github.com/webpodatki/gps-renamer)"
MAPY_URL = "https://api.mapy.com/v1"
ORS_URL = "https://api.heigit.org/openrouteservice/v2/directions"  # nowy adres (api.openrouteservice.org wyłączony w 2026)
METEO_URL = "https://api.open-meteo.com/v1/forecast"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter")

# Sposoby podróży jak w Mapy.com: (napis, typ Mapy.com, profil openrouteservice, km/h, m podejścia na godzinę)
MODES = {
    "foot_hiking": {"label": "Pieszo", "mapy": "foot_hiking", "ors": "foot-hiking", "speed": 4.0, "climb": 300,
                    "hint": "Pieszo turystycznie — szlaki i ścieżki"},
    "foot_fast": {"label": "Szybki marsz", "mapy": "foot_fast", "ors": "foot-walking", "speed": 5.0, "climb": 400,
                  "hint": "Pieszo najkrócej — chodniki i drogi"},
    "bike_mountain": {"label": "Rower górski", "mapy": "bike_mountain", "ors": "cycling-mountain", "speed": 14.0,
                      "climb": 700, "hint": "Rower górski — drogi leśne i ścieżki rowerowe"},
    "bike_road": {"label": "Rower szosowy", "mapy": "bike_road", "ors": "cycling-road", "speed": 22.0, "climb": 900,
                  "hint": "Rower szosowy — asfalt i drogi rowerowe"},
}
ENGINES = {"mapy": "Mapy.com", "ors": "openrouteservice"}

# Nawierzchnie openrouteservice (extra_info=surface) → nasze grupy
SURFACE_GROUPS = {"asfalt": (1, 3, 4, 6, 7, 14), "kostka": (5, 18), "szuter": (8, 9, 10),
                  "gruntowa": (2, 11, 12, 15, 16, 17, 13)}
SURFACE_LABELS = {"asfalt": "asfalt / beton", "kostka": "kostka / bruk", "szuter": "szuter",
                  "gruntowa": "droga gruntowa / ścieżka", "nieznana": "nieznana", "prosta": "prosta linia"}
SURFACE_COLORS = {"asfalt": "#5b6770", "kostka": "#8e7cc3", "szuter": "#b5894e", "gruntowa": "#7fae6a",
                  "nieznana": "#c9ced2", "prosta": "#e0a100"}

# Ciekawe miejsca przy trasie (OpenStreetMap)
POI_KINDS = (
    ('["tourism"="viewpoint"]', "punkt widokowy", "👁"),
    ('["man_made"="tower"]["tower:type"="observation"]', "wieża widokowa", "🗼"),
    ('["tourism"~"alpine_hut|wilderness_hut"]', "schronisko / chatka", "🏠"),
    ('["amenity"="shelter"]', "wiata", "⛺"),
    ('["leisure"="picnic_table"]', "stół piknikowy", "🪑"),
    ('["tourism"="picnic_site"]', "miejsce piknikowe", "🧺"),
    ('["amenity"="parking"]', "parking", "🅿"),
    ('["amenity"="drinking_water"]', "woda pitna", "💧"),
    ('["natural"="spring"]', "źródło", "💧"),
    ('["natural"="peak"]', "szczyt", "⛰"),
    ('["amenity"="toilets"]', "toaleta", "🚻"),
    ('["tourism"="attraction"]', "atrakcja", "★"),
    ('["historic"~"castle|ruins|monument|memorial|wayside_shrine|church"]', "zabytek", "🏛"),
    ('["amenity"~"restaurant|cafe|pub|fast_food"]', "jedzenie", "🍴"),
    ('["shop"~"supermarket|convenience"]', "sklep", "🛒"),
)

# Kody pogody WMO (Open-Meteo) → opis i znaczek
WEATHER_CODES = {0: ("bezchmurnie", "☀"), 1: ("prawie bezchmurnie", "🌤"), 2: ("częściowe zachmurzenie", "⛅"),
                 3: ("pochmurno", "☁"), 45: ("mgła", "🌫"), 48: ("mgła szronowa", "🌫"),
                 51: ("lekka mżawka", "🌦"), 53: ("mżawka", "🌦"), 55: ("gęsta mżawka", "🌧"),
                 56: ("marznąca mżawka", "🌧"), 57: ("marznąca mżawka", "🌧"),
                 61: ("słaby deszcz", "🌦"), 63: ("deszcz", "🌧"), 65: ("ulewa", "🌧"),
                 66: ("marznący deszcz", "🌧"), 67: ("marznący deszcz", "🌧"),
                 71: ("słaby śnieg", "🌨"), 73: ("śnieg", "🌨"), 75: ("intensywny śnieg", "❄"), 77: ("śnieg ziarnisty", "🌨"),
                 80: ("przelotny deszcz", "🌦"), 81: ("przelotne opady", "🌧"), 82: ("gwałtowne ulewy", "⛈"),
                 85: ("przelotny śnieg", "🌨"), 86: ("śnieżyce", "❄"), 95: ("burza", "⛈"), 96: ("burza z gradem", "⛈"),
                 99: ("burza z gradem", "⛈")}


class PlanError(Exception):
    """Błąd planowania z komunikatem dla użytkownika."""


# --------------------------------------------------------------------------- geometria
def distance(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin(math.radians(lat2 - lat1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1, math.sqrt(a)))


def line_m(points):
    return sum(distance(a[0], a[1], b[0], b[1]) for a, b in zip(points, points[1:]))


def straight(a, b, step_m=50):
    """Prosta linia z punktami co ok. 50 m (żeby profil wysokości miał z czego liczyć)."""
    count = max(1, int(distance(a[0], a[1], b[0], b[1]) // step_m))
    return [[a[0] + (b[0] - a[0]) * i / count, a[1] + (b[1] - a[1]) * i / count, None] for i in range(count + 1)]


def sample(points, limit):
    """Najwyżej `limit` punktów rozłożonych równo (pierwszy i ostatni zawsze)."""
    if len(points) <= limit:
        return list(range(len(points)))
    return sorted({round(i * (len(points) - 1) / (limit - 1)) for i in range(limit)})


def _off_line(lat, lon, a, b):
    """Odległość (m) punktu od odcinka a–b (płasko, wystarcza na krótkie odcinki)."""
    k = math.cos(math.radians(lat)) * 111320
    ax, ay, bx, by = (a[1] - lon) * k, (a[0] - lat) * 110540, (b[1] - lon) * k, (b[0] - lat) * 110540
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx, ay + t * dy)


def distance_to_line(lat, lon, points):
    if len(points) == 1:
        return distance(lat, lon, points[0][0], points[0][1])
    return min((_off_line(lat, lon, a, b) for a, b in zip(points, points[1:])), default=math.inf)


# --------------------------------------------------------------------------- plan
def new_plan(mode="foot_hiking"):
    return {"version": 1, "id": "", "name": "", "mode": mode, "points": [], "segments": [], "day": "",
            "start_time": "09:00", "source_gpx": ""}


def add_point(plan, lat, lon, name="", index=None, straight_line=False):
    point = {"lat": round(lat, 6), "lon": round(lon, 6), "name": name, "straight": bool(straight_line)}
    points = plan["points"]
    if index is None or index >= len(points):
        points.append(point)
    else:
        points.insert(max(0, index), point)
    _reset_segments(plan)
    return point


def insert_on_route(plan, lat, lon):
    """Punkt pośredni z przeciągnięcia linii: wstawiany między punkty odcinka najbliższego miejscu kliknięcia."""
    segments = plan.get("segments") or []
    best, where = math.inf, len(plan["points"]) - 1
    for number, segment in enumerate(segments):
        geometry = segment.get("points") or []
        if len(geometry) >= 2:
            off = distance_to_line(lat, lon, geometry)
            if off < best:
                best, where = off, number + 1
    add_point(plan, lat, lon, index=where)
    return where


def move_point(plan, index, lat, lon):
    plan["points"][index].update(lat=round(lat, 6), lon=round(lon, 6))
    _reset_segments(plan)


def remove_point(plan, index):
    del plan["points"][index]
    _reset_segments(plan)


def reverse(plan):
    points = plan["points"]
    flags = [p["straight"] for p in points[:-1]]
    points.reverse()
    for point, flag in zip(points, list(reversed(flags)) + [False]):
        point["straight"] = flag
    plan["segments"] = [dict(s, points=[list(p) for p in reversed(s.get("points") or [])],
                             surfaces=list(reversed(s.get("surfaces") or [])))
                        for s in reversed(plan["segments"])]
    for segment, a, b in zip(plan["segments"], points, points[1:]):
        segment["key"] = _key(a, b, plan["mode"], a.get("straight"))


def back_to_start(plan):
    if len(plan["points"]) >= 2:
        first = plan["points"][0]
        add_point(plan, first["lat"], first["lon"], name=first.get("name") or "Start")


def set_straight(plan, index, value=True):
    """Odcinek od punktu `index` do następnego prostą linią (ręcznie) albo po drogach."""
    plan["points"][index]["straight"] = bool(value)
    _reset_segments(plan)


def _key(a, b, mode, straight_line):
    return f"{a['lat']:.6f},{a['lon']:.6f}>{b['lat']:.6f},{b['lon']:.6f}|{'line' if straight_line else mode}"


def _reset_segments(plan):
    """Po zmianie liczby punktów odcinki układamy od nowa — gotowe przeliczenia zostają w pamięci (key)."""
    cache = plan.setdefault("cache", {})
    for segment in plan.get("segments") or []:
        if segment.get("points"):
            cache.pop(segment["key"], None)
            cache[segment["key"]] = segment
    for key in list(cache)[:-40]:  # pamięć ostatnich 40 odcinków (cofanie zmian bez nowych zapytań)
        del cache[key]
    old = dict(cache)
    fixed = {s["key"].split("|")[0]: s for s in plan.get("segments") or [] if s.get("engine") == "gpx"}
    plan["segments"] = []
    for a, b in zip(plan["points"], plan["points"][1:]):
        key = _key(a, b, plan["mode"], a.get("straight"))
        segment = old.get(key) or (None if a.get("straight") else fixed.get(key.split("|")[0]))
        if segment is not None:
            segment["key"] = key
        plan["segments"].append(segment or {"key": key, "points": [], "engine": "", "surfaces": []})


def pending(plan):
    """Numery odcinków do wyznaczenia (bez geometrii)."""
    _reset_segments(plan)
    return [n for n, s in enumerate(plan["segments"]) if not s.get("points")]


def all_points(plan):
    """Cała trasa: [[lat, lon, ele|None], …] bez powtórzeń na łączeniach odcinków."""
    out = []
    for segment in plan.get("segments") or []:
        geometry = segment.get("points") or []
        out += geometry[1:] if out and geometry else geometry
    return out


def lines(plan):
    return [[(p[0], p[1]) for p in segment.get("points") or []] for segment in plan.get("segments") or []]


# --------------------------------------------------------------------------- sieć
def _fetch(url, data=None, headers=None, timeout=25, method=None):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})},
                                     method=method)
    context = None
    try:
        import ssl

        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        body = error.read()[:600].decode("utf-8", "replace")
        if error.code in (401, 403):
            raise PlanError("Serwis odrzucił klucz API — sprawdź go w oknie „Klucze serwisów tras”.") from error
        if error.code == 429:
            raise PlanError("Wyczerpany limit zapytań serwisu na dziś/minutę — spróbuj za chwilę.") from error
        message = _error_text(body)
        raise PlanError(message or f"Serwis zwrócił błąd {error.code}.") from error
    except OSError as error:
        raise PlanError(f"Brak połączenia z serwisem: {error}") from error


def _error_text(body):
    try:
        data = json.loads(body)
    except ValueError:
        return ""
    detail = data.get("detail") if isinstance(data, dict) else None
    if isinstance(detail, list) and detail:
        code = detail[0].get("errorCode") if isinstance(detail[0], dict) else None
        if code in (7, 9):
            return "Do tego punktu nie da się dojść/dojechać wybranym sposobem — przesuń punkt albo użyj prostej linii."
        return str(detail[0].get("msg", "")) if isinstance(detail[0], dict) else ""
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        if error.get("code") in (2010, 2009):
            return "Punkt jest za daleko od drogi lub ścieżki — przesuń go albo użyj prostej linii."
        return str(error.get("message", ""))
    return ""


def mapy_route(a, b, mode, key, fetch=_fetch):
    params = {"start": f"{a['lon']},{a['lat']}", "end": f"{b['lon']},{b['lat']}", "routeType": MODES[mode]["mapy"],
              "format": "geojson", "lang": "pl", "apikey": key}
    data = json.loads(fetch(f"{MAPY_URL}/routing/route?{urllib.parse.urlencode(params)}"))
    geometry = data.get("geometry") or {}
    coords = (geometry.get("geometry") or geometry).get("coordinates") or []
    if len(coords) < 2:
        raise PlanError("Mapy.com nie zwróciło trasy dla tego odcinka.")
    return [[c[1], c[0], None] for c in coords]


def mapy_elevation(points, key, fetch=_fetch):
    """Uzupełnia wysokości (co najwyżej 256 punktów na zapytanie; brakujące — interpolacja)."""
    chosen = sample(points, 256)
    positions = ";".join(f"{points[i][1]:.6f},{points[i][0]:.6f}" for i in chosen)
    data = json.loads(fetch(f"{MAPY_URL}/elevation?" + urllib.parse.urlencode({"positions": positions,
                                                                                    "apikey": key})))
    values = [item.get("elevation") for item in data.get("items", [])]
    known = {i: v for i, v in zip(chosen, values) if v is not None and v > -1000}
    _fill(points, known)


def _fill(points, known):
    """Wysokości w punktach bez pomiaru — liniowo między znanymi."""
    if not known:
        return
    marks = sorted(known)
    for index, point in enumerate(points):
        if index in known:
            point[2] = round(known[index], 1)
            continue
        before = max((m for m in marks if m < index), default=None)
        after = min((m for m in marks if m > index), default=None)
        if before is None or after is None:
            point[2] = round(known[before if after is None else after], 1)
        else:
            share = (index - before) / (after - before)
            point[2] = round(known[before] + (known[after] - known[before]) * share, 1)


def ors_route(a, b, mode, key, fetch=_fetch):
    """openrouteservice: geometria z wysokościami + nawierzchnie [(metry, grupa)]."""
    body = json.dumps({"coordinates": [[a["lon"], a["lat"]], [b["lon"], b["lat"]]], "elevation": True,
                       "extra_info": ["surface"], "instructions": False, "language": "pl"}).encode()
    data = json.loads(fetch(f"{ORS_URL}/{MODES[mode]['ors']}/geojson", data=body,
                            headers={"Authorization": key, "Content-Type": "application/json"}))
    features = data.get("features") or []
    if not features:
        raise PlanError("openrouteservice nie zwróciło trasy dla tego odcinka.")
    coords = features[0]["geometry"]["coordinates"]
    points = [[c[1], c[0], round(c[2], 1) if len(c) > 2 else None] for c in coords]
    surfaces = []
    for start, end, code in (features[0].get("properties", {}).get("extras", {}).get("surface", {})
                             .get("values") or []):
        part = points[start:end + 1]
        surfaces.append([round(line_m(part)), surface_group(code)])
    return points, surfaces


def surface_group(code):
    for group, codes in SURFACE_GROUPS.items():
        if code in codes:
            return group
    return "nieznana"


def route_segment(plan, number, keys, engine="mapy", fetch=_fetch):
    """Wyznacza odcinek `number` (prosta linia — bez sieci). keys = {"mapy": …, "ors": …}."""
    if len(plan["segments"]) != max(0, len(plan["points"]) - 1):
        _reset_segments(plan)
    a, b = plan["points"][number], plan["points"][number + 1]
    segment = plan["segments"][number]
    if a.get("straight"):
        geometry = straight((a["lat"], a["lon"]), (b["lat"], b["lon"]))
        surfaces, used = [[round(line_m(geometry)), "prosta"]], "line"
        mapy_key = keys.get("mapy")
        if mapy_key:
            try:
                mapy_elevation(geometry, mapy_key, fetch)
            except PlanError:
                pass
    else:
        order = [engine] + [e for e in ENGINES if e != engine]
        order = [e for e in order if keys.get(e)]
        if not order:
            raise PlanError("Brak klucza do serwisu tras. Wpisz darmowy klucz Mapy.com albo openrouteservice "
                            "(przycisk „Klucze serwisów tras”). Bez klucza możesz rysować prostą linią.")
        last_error = None
        for used in order:
            try:
                if used == "mapy":
                    geometry = mapy_route(a, b, plan["mode"], keys["mapy"], fetch)
                    surfaces = []
                    try:
                        mapy_elevation(geometry, keys["mapy"], fetch)
                    except PlanError:
                        pass
                    if keys.get("ors"):  # nawierzchnie z openrouteservice (Mapy.com ich nie podaje)
                        try:
                            ors_points, ors_surfaces = ors_route(a, b, plan["mode"], keys["ors"], fetch)
                            scale = line_m(geometry) / max(1.0, line_m(ors_points))
                            surfaces = [[round(m * scale), g] for m, g in ors_surfaces]
                        except PlanError:
                            surfaces = []
                else:
                    geometry, surfaces = ors_route(a, b, plan["mode"], keys["ors"], fetch)
                break
            except PlanError as error:
                last_error = error
        else:
            raise last_error
    segment.update(points=geometry, engine=used, surfaces=surfaces, m=round(line_m(geometry)))
    return segment


# --------------------------------------------------------------------------- podsumowanie
def climb(elevations, threshold=3.0):
    """Suma podejść i zejść z progiem (pomija drobne „szumy” wysokości)."""
    up = down = 0.0
    values = [e for e in elevations if e is not None]
    if not values:
        return 0, 0
    base = values[0]
    for value in values[1:]:
        diff = value - base
        if abs(diff) >= threshold:
            up, down = (up + diff, down) if diff > 0 else (up, down - diff)
            base = value
    return round(up), round(down)


def walking_hours(km, up, down, mode):
    """Czas przejścia/przejazdu. Pieszo wg reguły DIN 33466 (większy czas + połowa mniejszego)."""
    spec = MODES.get(mode, MODES["foot_hiking"])
    flat = km / spec["speed"]
    climb_h = up / spec["climb"] + (down / 500 if mode.startswith("foot") else 0)
    if mode.startswith("foot"):
        return max(flat, climb_h) + min(flat, climb_h) / 2
    return flat + up / spec["climb"]


def profile(plan):
    """[(km od startu, wysokość)] — do wykresu."""
    out, total, previous = [], 0.0, None
    for point in all_points(plan):
        if previous:
            total += distance(previous[0], previous[1], point[0], point[1])
        previous = point
        if point[2] is not None:
            out.append((round(total / 1000, 3), point[2]))
    return out


def max_grade(prof, window_km=0.2):
    """Najbardziej strome miejsce (%) i jego kilometr, liczone na odcinku ok. 200 m."""
    best, where, j = 0.0, None, 0
    for i in range(len(prof)):
        while j < len(prof) and prof[j][0] - prof[i][0] < window_km:
            j += 1
        if j >= len(prof):
            break
        run = (prof[j][0] - prof[i][0]) * 1000
        grade = abs(prof[j][1] - prof[i][1]) / run * 100 if run else 0
        if grade > best:
            best, where = grade, prof[i][0]
    return round(best), where


def summary(plan):
    points = all_points(plan)
    km = line_m(points) / 1000
    up, down = climb([p[2] for p in points])
    prof = profile(plan)
    surfaces = {}
    for segment in plan.get("segments") or []:
        known = sum(m for m, _g in segment.get("surfaces") or [])
        for m, group in segment.get("surfaces") or []:
            surfaces[group] = surfaces.get(group, 0) + m
        missing = (segment.get("m") or 0) - known
        if segment.get("points") and missing > 20:
            surfaces["nieznana"] = surfaces.get("nieznana", 0) + missing
    total = sum(surfaces.values()) or 1
    grade, grade_km = max_grade(prof)
    elevations = [e for _k, e in prof]
    return {"km": round(km, 2), "up": up, "down": down, "hours": walking_hours(km, up, down, plan["mode"]),
            "max": round(max(elevations)) if elevations else None, "min": round(min(elevations)) if elevations else None,
            "grade": grade, "grade_km": grade_km,
            "surfaces": {g: round(100 * m / total) for g, m in sorted(surfaces.items(), key=lambda x: -x[1])},
            "straight_km": round(sum(s.get("m") or 0 for s in plan["segments"] if s.get("engine") == "line") / 1000, 2),
            "engines": sorted({ENGINES.get(s.get("engine"), "") for s in plan["segments"] if s.get("engine") in ENGINES})}


def hours_text(hours):
    minutes = round(hours * 60)
    return f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"


# --------------------------------------------------------------------------- słońce (bez internetu)
def sun_times(day, lat, lon):
    """Wschód i zachód słońca (czas lokalny Polski, CET/CEST) wg wzorów NOAA; None w dzień/noc polarną."""
    n = day.timetuple().tm_yday
    gamma = 2 * math.pi / 365 * (n - 1)
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
                       - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma))
    decl = (0.006918 - 0.399912 * math.cos(gamma) + 0.070257 * math.sin(gamma) - 0.006758 * math.cos(2 * gamma)
            + 0.000907 * math.sin(2 * gamma) - 0.002697 * math.cos(3 * gamma) + 0.00148 * math.sin(3 * gamma))
    cos_ha = (math.cos(math.radians(90.833)) / (math.cos(math.radians(lat)) * math.cos(decl))
              - math.tan(math.radians(lat)) * math.tan(decl))
    if not -1 <= cos_ha <= 1:
        return None, None
    ha = math.degrees(math.acos(cos_ha))
    offset = _poland_offset(day)
    out = []
    for sign in (1, -1):
        minutes = 720 - 4 * (lon + sign * ha) - eqtime + offset * 60
        out.append(datetime.combine(day, datetime.min.time()) + timedelta(minutes=minutes))
    return out[0], out[1]


def _poland_offset(day):
    """Strefa czasowa Polski: +2 h od ostatniej niedzieli marca do ostatniej niedzieli października."""
    def last_sunday(month):
        d = date(day.year, month, 31)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    return 2 if last_sunday(3) <= day < last_sunday(10) else 1


def day_plan(plan, summ=None, now=None):
    """Godzina wyjścia, powrotu, wschód/zachód i ostrzeżenie, gdy powrót po zmroku."""
    summ = summ or summary(plan)
    points = plan["points"]
    if not points:
        return {}
    try:
        day = date.fromisoformat(plan.get("day") or "")
    except ValueError:
        day = (now or datetime.now()).date()
    try:
        hh, mm = (int(v) for v in (plan.get("start_time") or "09:00").split(":"))
    except ValueError:
        hh, mm = 9, 0
    start = datetime.combine(day, datetime.min.time()).replace(hour=hh, minute=mm)
    back = start + timedelta(hours=summ["hours"])
    sunrise, sunset = sun_times(day, points[0]["lat"], points[0]["lon"])
    warning = ""
    if sunset and back > sunset:
        warning = f"Powrót po zachodzie słońca ({sunset:%H:%M}) — wyjdź wcześniej albo weź latarkę."
    elif sunset and back > sunset - timedelta(minutes=45):
        warning = f"Powrót tuż przed zachodem słońca ({sunset:%H:%M}) — mało zapasu."
    if sunrise and start < sunrise:
        warning = (warning + " " if warning else "") + f"Wyjście przed wschodem słońca ({sunrise:%H:%M})."
    latest = sunset - timedelta(hours=summ["hours"]) if sunset else None
    return {"day": day, "start": start, "back": back, "sunrise": sunrise, "sunset": sunset, "warning": warning,
            "latest_start": latest}


# --------------------------------------------------------------------------- pogoda (Open-Meteo, bez klucza)
def weather_url(lat, lon, day):
    params = {"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "timezone": "Europe/Warsaw",
              "start_date": day.isoformat(), "end_date": day.isoformat(),
              "hourly": "temperature_2m,apparent_temperature,precipitation_probability,precipitation,weather_code,"
                        "wind_speed_10m,wind_gusts_10m",
              "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,"
                       "precipitation_probability_max,wind_speed_10m_max,wind_gusts_10m_max,sunrise,sunset,uv_index_max"}
    return f"{METEO_URL}?{urllib.parse.urlencode(params)}"


def weather(lat, lon, day, start=None, end=None, fetch=_fetch):
    """Prognoza na dzień wycieczki (do 16 dni naprzód) + godziny marszu. Zwraca słownik albo rzuca PlanError."""
    if (day - date.today()).days > 15:
        raise PlanError("Prognoza pogody jest dostępna najwyżej 16 dni naprzód.")
    if day < date.today():
        raise PlanError("Ten dzień już minął — prognoza jest tylko na dziś i kolejne dni.")
    return parse_weather(json.loads(fetch(weather_url(lat, lon, day))), start, end)


def parse_weather(data, start=None, end=None):
    daily = data.get("daily") or {}

    def first(name):
        values = daily.get(name) or [None]
        return values[0]
    code = first("weather_code")
    text, icon = WEATHER_CODES.get(code, ("", ""))
    hourly = data.get("hourly") or {}
    hours = []
    for i, stamp in enumerate(hourly.get("time") or []):
        moment = datetime.fromisoformat(stamp)
        if start and end and not (start - timedelta(hours=1) <= moment <= end + timedelta(hours=1)):
            continue

        def value(name):
            values = hourly.get(name) or []
            return values[i] if i < len(values) else None
        h_text, h_icon = WEATHER_CODES.get(value("weather_code"), ("", ""))
        hours.append({"time": moment, "temp": value("temperature_2m"), "feels": value("apparent_temperature"),
                      "rain_prob": value("precipitation_probability"), "rain": value("precipitation"),
                      "wind": value("wind_speed_10m"), "gusts": value("wind_gusts_10m"), "text": h_text,
                      "icon": h_icon})
    advice = []
    gusts = first("wind_gusts_10m_max") or 0
    if (first("precipitation_probability_max") or 0) >= 60:
        advice.append("weź kurtkę przeciwdeszczową")
    if gusts >= 60:
        advice.append("silny wiatr — uwaga w lesie i na otwartym terenie")
    if code in (95, 96, 99):
        advice.append("możliwe burze — unikaj szczytów i otwartych przestrzeni")
    if (first("temperature_2m_max") or 0) >= 28:
        advice.append("upał — zabierz dużo wody")
    if (first("temperature_2m_min") if first("temperature_2m_min") is not None else 10) <= 0:
        advice.append("mróz — ciepłe ubranie, uwaga na oblodzenie")
    if (first("uv_index_max") or 0) >= 6:
        advice.append("wysokie UV — krem i czapka")
    return {"code": code, "text": text, "icon": icon, "tmax": first("temperature_2m_max"),
            "tmin": first("temperature_2m_min"), "rain": first("precipitation_sum"),
            "rain_prob": first("precipitation_probability_max"), "wind": first("wind_speed_10m_max"), "gusts": gusts,
            "uv": first("uv_index_max"), "sunrise": first("sunrise"), "sunset": first("sunset"), "hours": hours,
            "advice": advice}


def weather_text(info):
    if not info:
        return ""
    parts = [f"{info['icon']} {info['text']}".strip()]
    if info.get("tmin") is not None and info.get("tmax") is not None:
        parts.append(f"{info['tmin']:.0f}…{info['tmax']:.0f} °C")
    if info.get("rain_prob") is not None:
        parts.append(f"opady {info['rain_prob']:.0f}% ({info.get('rain') or 0:.1f} mm)")
    if info.get("wind") is not None:
        parts.append(f"wiatr {info['wind']:.0f} km/h, porywy {info.get('gusts') or 0:.0f}")
    return " · ".join(parts)


# --------------------------------------------------------------------------- szukanie miejsca po nazwie
def geocode(query, keys=None, fetch=_fetch, near=None):
    """[{name, label, lat, lon}] — Mapy.com (z kluczem) albo OpenStreetMap Nominatim (bez klucza)."""
    query = (query or "").strip()
    if not query:
        return []
    key = (keys or {}).get("mapy")
    if key:
        params = {"query": query, "lang": "pl", "limit": "8", "apikey": key}
        if near:
            params["preferNear"] = f"{near[1]},{near[0]}"
        data = json.loads(fetch(f"{MAPY_URL}/geocode?{urllib.parse.urlencode(params)}"))
        out = []
        for item in data.get("items") or []:
            position = item.get("position") or {}
            if "lat" in position:
                out.append({"name": item.get("name", ""), "label": item.get("location") or item.get("label", ""),
                            "lat": position["lat"], "lon": position["lon"]})
        return out
    params = {"q": query, "format": "jsonv2", "limit": "8", "countrycodes": "pl", "accept-language": "pl"}
    data = json.loads(fetch(f"{NOMINATIM_URL}?{urllib.parse.urlencode(params)}"))
    out = []
    for item in data or []:
        name = item.get("name") or item.get("display_name", "").split(",")[0]
        label = ", ".join(item.get("display_name", "").split(", ")[1:4])
        out.append({"name": name, "label": label, "lat": float(item["lat"]), "lon": float(item["lon"])})
    return out


# --------------------------------------------------------------------------- ciekawe miejsca przy trasie
def poi_query(points, meters=300):
    chosen = [points[i] for i in sample(points, 120)]
    polyline = ",".join(f"{p[0]:.5f},{p[1]:.5f}" for p in chosen)
    body = "".join(f"nwr{tags}(around:{meters},{polyline});" for tags, _n, _i in POI_KINDS)
    return f"[out:json][timeout:40];({body});out center 400;"


def parse_poi(data, points, meters=300):
    """[{name, kind, icon, lat, lon, km, off}] posortowane wzdłuż trasy, bez dubli."""
    cumulative, total = [0.0], 0.0
    for a, b in zip(points, points[1:]):
        total += distance(a[0], a[1], b[0], b[1])
        cumulative.append(total)
    out, seen = [], set()
    for element in data.get("elements") or []:
        lat = element.get("lat", (element.get("center") or {}).get("lat"))
        lon = element.get("lon", (element.get("center") or {}).get("lon"))
        if lat is None:
            continue
        tags = element.get("tags") or {}
        kind, icon = _poi_kind(tags)
        if not kind:
            continue
        best, at = math.inf, 0
        for index, point in enumerate(points):
            d = distance(lat, lon, point[0], point[1])
            if d < best:
                best, at = d, index
        best = min(best, distance_to_line(lat, lon, points[max(0, at - 1):at + 2]))
        if best > meters * 1.5:
            continue
        name = tags.get("name") or kind
        mark = (name, kind, round(lat, 3), round(lon, 3))
        if mark in seen:
            continue
        seen.add(mark)
        out.append({"name": name, "kind": kind, "icon": icon, "lat": lat, "lon": lon,
                    "km": round(cumulative[at] / 1000, 1), "off": round(best)})
    return sorted(out, key=lambda p: (p["km"], p["off"]))


def _poi_kind(tags):
    checks = ((tags.get("tourism") == "viewpoint", 0), (tags.get("man_made") == "tower"
              and tags.get("tower:type") == "observation", 1), (tags.get("tourism") in ("alpine_hut", "wilderness_hut"), 2),
              (tags.get("amenity") == "shelter", 3), (tags.get("leisure") == "picnic_table", 4),
              (tags.get("tourism") == "picnic_site", 5), (tags.get("amenity") == "parking", 6),
              (tags.get("amenity") == "drinking_water", 7), (tags.get("natural") == "spring", 8),
              (tags.get("natural") == "peak", 9), (tags.get("amenity") == "toilets", 10),
              (tags.get("tourism") == "attraction", 11),
              (tags.get("historic") in ("castle", "ruins", "monument", "memorial", "wayside_shrine", "church"), 12),
              (tags.get("amenity") in ("restaurant", "cafe", "pub", "fast_food"), 13),
              (tags.get("shop") in ("supermarket", "convenience"), 14))
    for ok, index in checks:
        if ok:
            return POI_KINDS[index][1], POI_KINDS[index][2]
    return "", ""


def points_of_interest(plan, meters=300, fetch=_fetch):
    points = all_points(plan)
    if len(points) < 2:
        return []
    data = urllib.parse.urlencode({"data": poi_query(points, meters)}).encode()
    for url in OVERPASS_URLS:
        try:
            return parse_poi(json.loads(fetch(url, data=data, timeout=60)), points, meters)
        except (PlanError, ValueError):  # ValueError: serwer odesłał stronę HTML z błędem zamiast danych
            continue
    raise PlanError("Serwis ciekawych miejsc (OpenStreetMap) jest przeciążony — spróbuj za chwilę.")


# --------------------------------------------------------------------------- GPX
def to_gpx(plan, name="", with_waypoints=True):
    """GPX 1.1 z trasą jako śladem (<trk>) — tak czytają go zegarki Garmin, Polar, Suunto, Coros."""
    title = escape(name or plan.get("name") or "Planowana wycieczka")
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<gpx version="1.1" creator="GPS Renamer 18.0" xmlns="http://www.topografix.com/GPX/1/1">',
           f"<metadata><name>{title}</name></metadata>"]
    if with_waypoints:
        for number, point in enumerate(plan["points"]):
            label = point.get("name") or ("Start" if number == 0 else "Meta" if number == len(plan["points"]) - 1
                                          else f"Punkt {number}")
            out.append(f'<wpt lat="{point["lat"]:.6f}" lon="{point["lon"]:.6f}"><name>{escape(label)}</name></wpt>')
    out.append(f"<trk><name>{title}</name><type>{escape(MODES[plan['mode']]['label'])}</type><trkseg>")
    for lat, lon, ele in all_points(plan):
        tail = f"<ele>{ele:.1f}</ele>" if ele is not None else ""
        out.append(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}">{tail}</trkpt>')
    out.append("</trkseg></trk></gpx>")
    return "\n".join(out) + "\n"


def from_gpx(text, mode="foot_hiking", name=""):
    """Plan z gotowego śladu GPX (trk/rte): jeden „gotowy” odcinek, punkty start/meta + nazwane wpt.
    Ślad można potem poprawiać — przesunięcie punktu wyznacza odcinek od nowa."""
    pattern = r'<(trkpt|rtept)\s+([^>]*?)/?>(.*?)(?=<(?:trkpt|rtept|/trkseg|/rte|/trk)\b)'
    coords = []
    for _tag, attrs, inner in re.findall(pattern, text, re.S):
        lat = re.search(r'lat="([-0-9.]+)"', attrs)
        lon = re.search(r'lon="([-0-9.]+)"', attrs)
        ele = re.search(r"<ele>([-0-9.]+)</ele>", inner)
        if lat and lon:
            coords.append([float(lat.group(1)), float(lon.group(1)), float(ele.group(1)) if ele else None])
    if len(coords) < 2:
        raise PlanError("W pliku GPX nie ma śladu (trk) ani trasy (rte).")
    thinned = _thin(coords, 5)
    title = re.search(r"<name>([^<]+)</name>", text)
    plan = new_plan(mode)
    plan["name"] = name or (title.group(1).strip() if title else "")
    for point in (thinned[0], thinned[-1]):
        add_point(plan, point[0], point[1])
    plan["points"][0]["name"], plan["points"][-1]["name"] = "Start", "Meta"
    segment = plan["segments"][0]
    segment.update(points=thinned, engine="gpx", surfaces=[], m=round(line_m(thinned)))
    plan["points"][0]["fixed"] = True
    return plan


def _thin(points, meters):
    out = [points[0]]
    for point in points[1:-1]:
        if distance(out[-1][0], out[-1][1], point[0], point[1]) >= meters:
            out.append(point)
    out.append(points[-1])
    return out


def split_fixed(plan, lat, lon):
    """Wczytany ślad GPX: punkt wstawiony na śladzie dzieli go na dwa gotowe odcinki (bez nowego wyznaczania)."""
    for number, segment in enumerate(plan["segments"]):
        if segment.get("engine") != "gpx":
            continue
        geometry = segment["points"]
        best = min(range(len(geometry)), key=lambda i: distance(lat, lon, geometry[i][0], geometry[i][1]))
        if distance(lat, lon, geometry[best][0], geometry[best][1]) > 80 or best in (0, len(geometry) - 1):
            continue
        first, second = geometry[:best + 1], geometry[best:]
        point = {"lat": round(geometry[best][0], 6), "lon": round(geometry[best][1], 6), "name": "",
                 "straight": False, "fixed": True}
        plan["points"].insert(number + 1, point)
        a, b = plan["points"][number], plan["points"][number + 2]
        plan["segments"][number:number + 1] = [
            {"key": _key(a, point, plan["mode"], False), "points": first, "engine": "gpx", "surfaces": [],
             "m": round(line_m(first))},
            {"key": _key(point, b, plan["mode"], False), "points": second, "engine": "gpx", "surfaces": [],
             "m": round(line_m(second))}]
        return number + 1
    return None


# --------------------------------------------------------------------------- lista wycieczek i porównanie
def to_trip(plan, ident=""):
    """Planowana wycieczka na liście „Moje wycieczki” (rodzaj „Planowana”)."""
    from trips import _empty, _iso, trip_id
    summ = summary(plan)
    info = day_plan(plan, summ)
    ident = ident or plan.get("id") or trip_id("plan|" + json.dumps(plan["points"]) + datetime.now().isoformat())
    plan["id"] = ident
    plan = {k: v for k, v in plan.items() if k != "cache"}
    title = plan.get("name") or " – ".join(p.get("name") for p in (plan["points"][0], plan["points"][-1])
                                            if p.get("name")) or "Planowana wycieczka"
    return _empty(id=ident, name=plan.get("name") or "", title=title, start=_iso(info["start"]),
                  end=_iso(info["back"]), km=summ["km"], lines=[[(round(a, 5), round(b, 5)) for a, b, _e in
                                                                 _thin(all_points(plan), 15)]],
                  source="Plan", kind="Planowana " + MODES[plan["mode"]]["label"].lower(), planned=True, plan=plan)


def compare(plan_points, walked_lines, tolerance=60):
    """Plan kontra przejście: ile planu przebyto, gdzie zboczono, różnica długości."""
    walked = [p for line in walked_lines for p in line]
    if len(plan_points) < 2 or len(walked) < 2:
        return {}
    plan_m = line_m(plan_points)
    walked_m = sum(line_m(line) for line in walked_lines)
    checked = [plan_points[i] for i in sample(plan_points, 400)]
    near = [distance_to_line(p[0], p[1], walked) <= tolerance for p in checked]
    walked_check = [walked[i] for i in sample(walked, 400)]
    offs = [distance_to_line(p[0], p[1], plan_points) for p in walked_check]
    detours = 0
    inside = False
    for off in offs:
        if off > tolerance * 2 and not inside:
            detours, inside = detours + 1, True
        elif off <= tolerance:
            inside = False
    return {"plan_km": round(plan_m / 1000, 2), "walked_km": round(walked_m / 1000, 2),
            "covered": round(100 * sum(near) / len(near)), "max_off": round(max(offs)) if offs else 0,
            "detours": detours}


def compare_text(result):
    if not result:
        return ""
    diff = result["walked_km"] - result["plan_km"]
    text = (f"Plan {result['plan_km']:.1f} km · przebyto {result['walked_km']:.1f} km ({diff:+.1f} km) · "
            f"zgodność z planem {result['covered']}%")
    if result["detours"]:
        text += f" · zboczenia: {result['detours']} (najdalej {result['max_off']} m)"
    return text


def save_plan(plan, path):
    from pathlib import Path
    Path(path).write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
