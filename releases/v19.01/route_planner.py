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
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from xml.sax.saxutils import escape

import quick_net
from time_zones import near_country, noon, offset_hours, zone_name

USER_AGENT = "GPS_Renamer/19.01 (+https://github.com/webpodatki/gps-renamer)"
MAPY_URL = "https://api.mapy.com/v1"
ORS_URL = "https://api.heigit.org/openrouteservice/v2/directions"  # nowy adres (api.openrouteservice.org wyłączony w 2026)
METEO_URL = "https://api.open-meteo.com/v1/forecast"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
# Serwer Overpass FOSSGIS (Niemcy); przy błędzie ponawiamy po chwili. Publiczne serwery zapasowe w XII 2026 nie
# działały (kumi, private.coffee, osm.jp), a serwerom spoza UE nie przekazujemy trasy i adresu IP użytkownika.
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass-api.de/api/interpreter")

# Sposoby podróży jak w Mapy.com: (napis, typ Mapy.com, profil openrouteservice, km/h, m podejścia na godzinę)
MODES = {
    "foot_hiking": {"label": "Pieszo", "mapy": "foot_hiking", "ors": "foot-hiking", "speed": 4.0, "climb": 300,
                    "hint": "Pieszo turystycznie — szlaki i ścieżki"},
    "foot_fast": {"label": "Szybki marsz", "mapy": "foot_fast", "ors": "foot-walking", "speed": 5.0, "climb": 400,
                  "hint": "Pieszo najkrócej — chodniki i drogi"},
    "bike_mountain": {"label": "Rower górski", "mapy": "bike_mountain", "ors": "cycling-mountain", "speed": 14.0,
                      "climb": 700, "hint": "Rower górski — szerokie opony: las, piach, ścieżki"},
    # 19.0: Mapy.com ma tylko dwa rodzaje roweru, więc trasa jak dla górskiego; openrouteservice — zwykły rower
    "bike_cross": {"label": "Cross / gravel", "mapy": "bike_mountain", "ors": "cycling-regular", "speed": 18.0,
                   "climb": 800, "hint": "Rower crossowy lub gravel — drogi rowerowe, szutry i asfalt",
                   "kind": "rowerem crossowym / gravelem"},
    "bike_road": {"label": "Rower szosowy", "mapy": "bike_road", "ors": "cycling-road", "speed": 22.0, "climb": 900,
                  "hint": "Rower szosowy — wąskie opony: gładki asfalt"},
    # 19.0: czas samochodem podaje serwis tras; prędkość niżej tylko dla prostych linii i wczytanych śladów
    "car": {"label": "Samochód", "mapy": "car_fast", "ors": "driving-car", "speed": 60.0, "climb": 1e9,
            "hint": "Samochód — najszybsza trasa (czas nie liczy korków)", "kind": "samochodem"},
}
ENGINES = {"mapy": "Mapy.com", "ors": "openrouteservice"}

# Nawierzchnie openrouteservice (extra_info=surface) → nasze grupy
SURFACE_GROUPS = {"asfalt": (1, 3, 4, 6, 7, 14), "kostka": (5, 18), "szuter": (8, 9, 10),
                  "gruntowa": (2, 11, 12, 15, 16, 17, 13)}
SURFACE_LABELS = {"asfalt": "asfalt / beton", "kostka": "kostka / bruk", "szuter": "szuter",
                  "gruntowa": "droga gruntowa / ścieżka", "nieznana": "nieznana", "prosta": "prosta linia"}
SURFACE_COLORS = {"asfalt": "#5b6770", "kostka": "#8e7cc3", "szuter": "#b5894e", "gruntowa": "#7fae6a",
                  "nieznana": "#c9ced2", "prosta": "#e0a100"}

# Ciekawe miejsca przy trasie (OpenStreetMap): (filtr Overpass, rodzaj, znaczek, grupa, promień m, ważność)
# grupa "zobacz" = warte odwiedzenia (szukane do 1 km od trasy), "usługi" = przydatne po drodze (300 m)
POI_KINDS = (
    ('["tourism"="viewpoint"]', "punkt widokowy", "👁", "zobacz", 1000, 8),
    ('["man_made"="tower"]["tower:type"="observation"]', "wieża widokowa", "🗼", "zobacz", 1000, 8),
    ('["tourism"~"alpine_hut|wilderness_hut"]', "schronisko / chatka", "🏠", "usługi", 300, 0),
    ('["amenity"="shelter"]', "wiata", "⛺", "usługi", 300, 0),
    ('["leisure"="picnic_table"]', "stół piknikowy", "🪑", "usługi", 300, 0),
    ('["tourism"="picnic_site"]', "miejsce piknikowe", "🧺", "usługi", 300, 0),
    ('["amenity"="parking"]', "parking", "🅿", "usługi", 300, 0),
    ('["amenity"="drinking_water"]', "woda pitna", "💧", "usługi", 300, 0),
    ('["natural"="spring"]', "źródło", "💧", "zobacz", 300, 3),
    ('["natural"="peak"]', "szczyt", "⛰", "zobacz", 300, 5),
    ('["amenity"="toilets"]', "toaleta", "🚻", "usługi", 300, 0),
    ('["tourism"="attraction"]', "atrakcja", "★", "zobacz", 1000, 7),
    ('["tourism"="museum"]', "muzeum", "🏛", "zobacz", 1000, 9),
    ('["historic"~"castle|manor|palace|fort"]', "zamek / pałac / dwór", "🏰", "zobacz", 1000, 10),
    ('["historic"~"city_gate|tower|city_walls"]', "brama / wieża / mury", "🏯", "zobacz", 1000, 7),
    ('["historic"~"ruins|archaeological_site"]', "ruiny", "🏚", "zobacz", 1000, 7),
    ('["historic"~"church|monastery|chapel"]', "zabytkowy kościół", "⛪", "zobacz", 1000, 8),
    ('["building"~"church|chapel|cathedral"]["heritage"]', "zabytkowy kościół", "⛪", "zobacz", 1000, 8),
    ('["railway"="station"]["heritage"]', "zabytkowa stacja kolejowa", "🚉", "zobacz", 1000, 7),
    ('["railway"="station"]["historic"]', "zabytkowa stacja kolejowa", "🚉", "zobacz", 1000, 7),
    ('["historic"~"monument|memorial|wayside_shrine|wayside_cross|building|mill|windmill"]', "zabytek", "🏛",
     "zobacz", 1000, 4),
    ('["heritage"]["building"]', "zabytek architektury", "🏛", "zobacz", 1000, 6),
    ('["denotation"="natural_monument"]', "pomnik przyrody", "🌳", "zobacz", 1000, 6),
    ('["amenity"~"restaurant|cafe|pub|fast_food"]', "jedzenie", "🍴", "usługi", 300, 0),
    ('["shop"~"supermarket|convenience"]', "sklep", "🛒", "usługi", 300, 0),
)
PLACE_RANKS = {"city": 4, "town": 3, "village": 2, "hamlet": 1}
PLACE_LABELS = {"city": "miasto", "town": "miasto", "village": "wieś", "hamlet": "osada"}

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


FERRY_SPEED = 12  # km/h — mały prom; samo płynięcie, bez czekania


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
    before = plan["points"][where - 1] if 0 < where < len(plan["points"]) else {}
    point = add_point(plan, lat, lon, index=where, straight_line=before.get("link") and before.get("straight"))
    if before.get("link"):  # załamanie skrótu: obie części dalej kreską
        point["link"] = before["link"]
    return where


def insert_between(plan, lat, lon):
    """Nowy punkt po drodze: start i meta zostają, punkt trafia między dwa sąsiednie punkty tam,
    gdzie najmniej wydłuża trasę. Zwraca indeks wstawionego punktu."""
    points = plan["points"]
    if len(points) < 2:
        add_point(plan, lat, lon)
        return len(points) - 1
    best, where = math.inf, len(points) - 1
    for number, (a, b) in enumerate(zip(points, points[1:])):
        if a.get("link"):  # własnego skrótu ani promu nie dzielimy
            continue
        cost = (distance(a["lat"], a["lon"], lat, lon) + distance(lat, lon, b["lat"], b["lon"])
                - distance(a["lat"], a["lon"], b["lat"], b["lon"]))
        if cost < best:
            best, where = cost, number + 1
    straight = points[where - 1].get("straight", False)
    add_point(plan, lat, lon, index=where, straight_line=straight)
    return where


def add_link(plan, start, end, kind="path"):
    """Łącznik, którego serwis tras nie zna: „path” (własny skrót: ścieżka, kładka) albo „ferry” (prom). Dwa końce
    połączone kreską, dojazd z obu stron po drogach. Trafia między te dwa punkty trasy, gdzie najmniej ją wydłuża;
    kolejność końców wynika z kierunku trasy. Zwraca indeks pierwszego końca."""
    points = plan["points"]
    best, where, banks = math.inf, None, (start, end)
    for number, (a, b) in enumerate(zip(points, points[1:])):
        if a.get("link"):
            continue
        for first, second in ((start, end), (end, start)):
            cost = (distance(a["lat"], a["lon"], *first) + distance(*second, b["lat"], b["lon"])
                    - distance(a["lat"], a["lon"], b["lat"], b["lon"]))
            if cost < best:
                best, where, banks = cost, number + 1, (first, second)
    if where is None:
        return None
    add_point(plan, *banks[0], index=where, straight_line=True)
    add_point(plan, *banks[1], index=where + 1, straight_line=points[where - 1].get("straight", False))
    points[where]["link"] = kind
    _reset_segments(plan)
    return where


def detour(plan, number):
    """O ile metrów odcinek po drogach nadkłada, gdy objazd jest podejrzanie duży (np. brak promu w mapie); inaczej 0."""
    segment, a, b = plan["segments"][number], plan["points"][number], plan["points"][number + 1]
    if segment.get("engine") not in ("mapy", "ors"):
        return 0
    direct, metres = distance(a["lat"], a["lon"], b["lat"], b["lon"]), segment.get("m") or 0
    return metres - direct if metres > 3 * direct and metres - direct > 5000 else 0


def move_in_list(plan, index, step):
    """Przesuń punkt w górę (-1) albo w dół (+1) listy."""
    target = index + step
    points = plan["points"]
    if 0 <= index < len(points) and 0 <= target < len(points):
        points[index], points[target] = points[target], points[index]
        _reset_segments(plan)
        return target
    return index


def move_point(plan, index, lat, lon):
    plan["points"][index].update(lat=round(lat, 6), lon=round(lon, 6))
    _reset_segments(plan)


def remove_point(plan, index):
    removed = plan["points"].pop(index)
    if index and plan["points"][index - 1].get("link") and not removed.get("link"):
        plan["points"][index - 1].update(straight=False, link="")  # koniec skrótu usunięty — dalej po drogach
    _reset_segments(plan)


def reverse(plan):
    points = plan["points"]
    flags = [(p["straight"], p.get("link", "")) for p in points[:-1]]
    points.reverse()
    for point, flag in zip(points, list(reversed(flags)) + [(False, "")]):
        point["straight"], point["link"] = flag
    plan["segments"] = [dict(s, points=[list(p) for p in reversed(s.get("points") or [])],
                             surfaces=list(reversed(s.get("surfaces") or [])))
                        for s in reversed(plan["segments"])]
    for segment, a, b in zip(plan["segments"], points, points[1:]):
        segment["key"] = _key(a, b, plan["mode"], a.get("straight"))


def back_to_start(plan):
    if len(plan["points"]) >= 2:
        first = plan["points"][0]
        add_point(plan, first["lat"], first["lon"], name=first.get("name") or "Start")


def set_straight(plan, index, value=True, link=""):
    """Odcinek od punktu `index` do następnego prostą linią (ręcznie, skrótem, promem) albo po drogach."""
    plan["points"][index].update(straight=bool(value), link=link if value else "")
    _reset_segments(plan)


def _key(a, b, mode, straight_line):
    if straight_line and a.get("link") == "ferry":  # osobny klucz: prom nie ma wysokości
        straight_line, mode = False, "ferry"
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


def point_label(point, number, count):
    """Nazwa punktu dla ludzi — nigdy współrzędne: nazwa (wpisana albo znaleziona), inaczej Start / Meta / Punkt N."""
    if point.get("name"):
        return point["name"]
    if number == 0:
        return "Start"
    return "Meta" if number == count - 1 else f"Punkt {number}"


def auto_name(town, spot):
    """Nazwa z rejestru nazw: „Bażantarnia, Elbląg”, „Elbląg” albo sama nazwa miejsca."""
    town, spot = (town or "").strip(), (spot or "").strip()
    if spot and town and town.lower() not in spot.lower():
        return f"{spot}, {town}"
    return spot or town


def remember_segment(plan, segment):
    """Wynik z wątku liczącego: do pamięci odcinków po kluczu (start>meta|sposób)."""
    if segment.get("points"):
        plan.setdefault("cache", {})[segment["key"]] = dict(segment)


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
        with quick_net.urlopen(request, timeout=timeout, context=context) as response:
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


def mapy_route(a, b, mode, key, fetch=_fetch, info=None):
    """Geometria odcinka; do słownika `info` dopisuje czas przejazdu podany przez serwis (sekundy)."""
    params = {"start": f"{a['lon']},{a['lat']}", "end": f"{b['lon']},{b['lat']}", "routeType": MODES[mode]["mapy"],
              "format": "geojson", "lang": "pl", "apikey": key}
    data = json.loads(fetch(f"{MAPY_URL}/routing/route?{urllib.parse.urlencode(params)}"))
    geometry = data.get("geometry") or {}
    coords = (geometry.get("geometry") or geometry).get("coordinates") or []
    if len(coords) < 2:
        raise PlanError("Mapy.com nie zwróciło trasy dla tego odcinka.")
    if info is not None and data.get("duration"):
        info["sec"] = round(data["duration"])
    return [[c[1], c[0], None] for c in coords]


SEA_NOISE_M = -12  # najniższe lądy w Europie leżą ok. 7 m pod poziomem morza


def mapy_elevation(points, key, fetch=_fetch):
    """Uzupełnia wysokości (co najwyżej 256 punktów na zapytanie; brakujące — interpolacja)."""
    chosen = sample(points, 256)
    positions = ";".join(f"{points[i][1]:.6f},{points[i][0]:.6f}" for i in chosen)
    data = json.loads(fetch(f"{MAPY_URL}/elevation?" + urllib.parse.urlencode({"positions": positions,
                                                                                    "apikey": key})))
    values = [item.get("elevation") for item in data.get("items", [])]
    known = {i: v for i, v in zip(chosen, values) if v is not None and v > -1000}
    if known and -250 < min(known.values()) < SEA_NOISE_M:  # nad wodą serwis podaje ok. −200 m na przemian z 0
        known = {i: v for i, v in known.items() if v >= SEA_NOISE_M}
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


def ors_route(a, b, mode, key, fetch=_fetch, steps=None, info=None):
    """openrouteservice: geometria z wysokościami + nawierzchnie [(metry, grupa)].
    Gdy podano listę `steps`, dopisuje do niej skręty [{m od początku odcinka, text}] (po polsku)."""
    body = json.dumps({"coordinates": [[a["lon"], a["lat"]], [b["lon"], b["lat"]]], "elevation": True,
                       "extra_info": ["surface"], "instructions": steps is not None, "language": "pl"}).encode()
    data = json.loads(fetch(f"{ORS_URL}/{MODES[mode]['ors']}/geojson", data=body,
                            headers={"Authorization": key, "Content-Type": "application/json"}))
    features = data.get("features") or []
    if not features:
        raise PlanError("openrouteservice nie zwróciło trasy dla tego odcinka.")
    duration = ((features[0].get("properties") or {}).get("summary") or {}).get("duration")
    if info is not None and duration:
        info["sec"] = round(duration)
    coords = features[0]["geometry"]["coordinates"]
    points = [[c[1], c[0], round(c[2], 1) if len(c) > 2 else None] for c in coords]
    surfaces = []
    for start, end, code in (features[0].get("properties", {}).get("extras", {}).get("surface", {})
                             .get("values") or []):
        part = points[start:end + 1]
        surfaces.append([round(line_m(part)), surface_group(code)])
    if steps is not None:
        cumulative = _along(points)
        for part in features[0].get("properties", {}).get("segments") or []:
            for step in part.get("steps") or []:
                if step.get("type") in (10, 11) or not step.get("instruction"):  # 10 meta, 11 start
                    continue
                first = (step.get("way_points") or [0])[0]
                steps.append({"m": round(cumulative[min(first, len(cumulative) - 1)]), "text": step["instruction"]})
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
    segment, timing = plan["segments"][number], {}
    if a.get("straight"):
        geometry = straight((a["lat"], a["lon"]), (b["lat"], b["lon"]))
        surfaces, used = [[round(line_m(geometry)), "prosta"]], "line"
        mapy_key = keys.get("mapy")
        if mapy_key and a.get("link") != "ferry":  # woda nie ma podejść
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
                    geometry = mapy_route(a, b, plan["mode"], keys["mapy"], fetch, timing)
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
                    steps = []
                    geometry, surfaces = ors_route(a, b, plan["mode"], keys["ors"], fetch, steps, timing)
                break
            except PlanError as error:
                last_error = error
        else:
            raise last_error
    segment.update(points=geometry, engine=used, surfaces=surfaces, m=round(line_m(geometry)),
                   steps=steps if used == "ors" else [], sec=timing.get("sec"))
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


def ferry_km(plan):
    """Łączna długość odcinków promem."""
    return sum(s.get("m") or 0 for s, p in zip(plan.get("segments") or [], plan["points"])
               if p.get("link") == "ferry" and s.get("engine") == "line") / 1000


def travel_hours(plan, km, up, down):
    """Czas całej trasy: samochodem wg serwisu tras (sekundy przy odcinkach), inaczej wg długości i podejść.
    Prom liczony osobno, bez czekania na prom."""
    ferry = ferry_km(plan)
    if plan["mode"] != "car":
        return walking_hours(max(0, km - ferry), up, down, plan["mode"]) + ferry / FERRY_SPEED
    return ferry / FERRY_SPEED + sum(
        s["sec"] / 3600 if s.get("sec") else (s.get("m") or 0) / 1000 / MODES["car"]["speed"]
        for s, p in zip(plan.get("segments") or [], plan["points"]) if s.get("points") and p.get("link") != "ferry")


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
    return {"km": round(km, 2), "up": up, "down": down, "hours": travel_hours(plan, km, up, down),
            "ferry_h": ferry_km(plan) / FERRY_SPEED,
            "max": round(max(elevations)) if elevations else None, "min": round(min(elevations)) if elevations else None,
            "grade": grade, "grade_km": grade_km,
            "surfaces": {g: round(100 * m / total) for g, m in sorted(surfaces.items(), key=lambda x: -x[1])},
            "straight_km": round(sum(s.get("m") or 0 for s in plan["segments"] if s.get("engine") == "line") / 1000, 2),
            "engines": sorted({ENGINES.get(s.get("engine"), "") for s in plan["segments"] if s.get("engine") in ENGINES})}


def km_text(value, sign=""):
    return f"{value:{sign}.1f} km".replace(".", ",")


def hours_text(hours):
    minutes = round(hours * 60)
    return f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"


# --------------------------------------------------------------------------- słońce (bez internetu)
def sun_times(day, lat, lon):
    """Wschód i zachód słońca (czas miejscowy, w Polsce CET/CEST) wg wzorów NOAA; None w dzień/noc polarną."""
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
    offset = offset_hours(lat, lon, noon(day))
    out = []
    for sign in (1, -1):
        minutes = 720 - 4 * (lon + sign * ha) - eqtime + offset * 60
        out.append(datetime.combine(day, datetime.min.time()) + timedelta(minutes=minutes))
    return out[0], out[1]


def in_poland(lat, lon):
    try:
        return near_country(round(lat, 4), round(lon, 4)) in ("PL", "")
    except Exception:
        return True


def is_loop(plan):
    points = plan["points"]
    return len(points) > 1 and distance(points[0]["lat"], points[0]["lon"],
                                        points[-1]["lat"], points[-1]["lon"]) < 300


def arrival_word(plan):
    return "powrót" if is_loop(plan) else "na mecie"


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
    if plan["mode"] == "car":  # po zmroku też da się wrócić
        return {"day": day, "start": start, "back": back, "sunrise": sunrise, "sunset": sunset, "warning": "",
                "latest_start": None}
    word = "Powrót" if is_loop(plan) else "Na mecie"
    if sunset and back > sunset:
        warning = f"{word} po zachodzie słońca ({sunset:%H:%M}) — wyjdź wcześniej albo weź latarkę."
    elif sunset and back > sunset - timedelta(minutes=45):
        warning = f"{word} tuż przed zachodem słońca ({sunset:%H:%M}) — mało zapasu."
    if sunrise and start < sunrise:
        warning = (warning + " " if warning else "") + f"Wyjście przed wschodem słońca ({sunrise:%H:%M})."
    latest = sunset - timedelta(hours=summ["hours"]) if sunset else None
    return {"day": day, "start": start, "back": back, "sunrise": sunrise, "sunset": sunset, "warning": warning,
            "latest_start": latest}


# --------------------------------------------------------------------------- pogoda (Open-Meteo, bez klucza)
def weather_url(lat, lon, day):
    params = {"latitude": f"{lat:.4f}", "longitude": f"{lon:.4f}", "timezone": zone_name(lat, lon),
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
        parts.append(f"opady w ciągu dnia {info['rain_prob']:.0f}% ({info.get('rain') or 0:.1f} mm)".replace(".", ","))
    if info.get("wind") is not None:
        parts.append(f"wiatr {info['wind']:.0f} km/h, porywy {info.get('gusts') or 0:.0f}")
    return " · ".join(parts)


# --------------------------------------------------------------------------- pogoda wzdłuż trasy (na mapie)
WIND_COLORS = {"twarz": "#d64545", "bok": "#e0a100", "plecy": "#2f9e44"}
WIND_LABELS = {"twarz": "wiatr w twarz", "bok": "wiatr z boku", "plecy": "wiatr w plecy"}


def bearing(lat1, lon1, lat2, lon2):
    """Kierunek marszu w stopniach (0 = północ, 90 = wschód)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def wind_relation(wind_from, heading):
    """Wiatr wiejący Z kierunku `wind_from` przy marszu NA `heading`: twarz / bok / plecy."""
    diff = abs((wind_from - heading + 180) % 360 - 180)
    return "twarz" if diff <= 60 else ("plecy" if diff >= 120 else "bok")


def weather_samples(plan, summ=None, count=None):
    """Punkty co kilka km z godziną przejścia: [{lat, lon, km, time, heading, i}] (i = indeks punktu trasy)."""
    summ = summ or summary(plan)
    points = all_points(plan)
    info = day_plan(plan, summ)
    if len(points) < 2 or not info or summ["km"] <= 0:
        return []
    count = count or max(3, min(12, round(summ["km"] / 3) + 1))
    cumulative = _along(points)
    total = cumulative[-1] or 1
    out, j = [], 0
    for n in range(count):
        target = total * n / (count - 1)
        while j < len(points) - 1 and cumulative[j] < target:
            j += 1
        a, b = points[max(0, j - 3)], points[min(len(points) - 1, j + 3)]
        out.append({"lat": points[j][0], "lon": points[j][1], "km": round(cumulative[j] / 1000, 1),
                    "time": info["start"] + timedelta(hours=summ["hours"] * cumulative[j] / total),
                    "heading": bearing(a[0], a[1], b[0], b[1]), "i": j})
    return out


def route_weather(plan, summ=None, fetch=_fetch, count=None):
    """Prognoza w punktach trasy na godzinę przejścia (Open-Meteo, jedno zapytanie dla wszystkich punktów).
    Zwraca {"points": [...], "lines": [{p, c}] (kolor wiatru), "share": {twarz/bok/plecy: %}}."""
    samples = weather_samples(plan, summ, count)
    if not samples:
        return {"points": [], "lines": [], "share": {}}
    day = samples[0]["time"].date()
    if (day - date.today()).days > 15:
        raise PlanError("Prognoza pogody jest dostępna najwyżej 16 dni naprzód.")
    if day < date.today():
        raise PlanError("Ten dzień już minął — prognoza jest tylko na dziś i kolejne dni.")
    last = samples[-1]["time"].date()
    params = {"latitude": ",".join(f"{s['lat']:.4f}" for s in samples),
              "longitude": ",".join(f"{s['lon']:.4f}" for s in samples),
              "timezone": zone_name(samples[0]["lat"], samples[0]["lon"]),
              "start_date": day.isoformat(), "end_date": max(day, last).isoformat(),
              "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code,wind_speed_10m,"
                        "wind_direction_10m,wind_gusts_10m"}
    url = f"{METEO_URL}?{urllib.parse.urlencode(params)}"
    try:
        data = json.loads(fetch(url))
    except PlanError:  # chwilowe 503 — jedno ponowienie po chwili
        time.sleep(2.5 if fetch is _fetch else 0)
        data = json.loads(fetch(url))
    return parse_route_weather(data if isinstance(data, list) else [data], samples, all_points(plan))


def parse_route_weather(items, samples, points):
    out = []
    first = samples[0]["time"] if samples else None
    span = (samples[-1]["time"] - first).total_seconds() / 3600 if samples else 0
    hourly_all = []
    for sample_point, item in zip(samples, items):
        hourly = item.get("hourly") or {}
        hourly_all.append({"f": round((sample_point["time"] - first).total_seconds() / 3600 / span, 3) if span else 0,
                           "heading": round(sample_point["heading"]), "time": hourly.get("time") or [],
                           "prob": hourly.get("precipitation_probability") or [],
                           "rain": hourly.get("precipitation") or [], "temp": hourly.get("temperature_2m") or [],
                           "wind": hourly.get("wind_speed_10m") or [], "dir": hourly.get("wind_direction_10m") or []})
    for sample_point, item in zip(samples, items):
        hourly = item.get("hourly") or {}
        stamps = hourly.get("time") or []
        wanted = sample_point["time"].replace(minute=0, second=0, microsecond=0)
        if sample_point["time"].minute >= 30:
            wanted += timedelta(hours=1)
        index = next((i for i, t in enumerate(stamps) if datetime.fromisoformat(t) == wanted), None)
        if index is None:
            continue

        def value(name):
            values = hourly.get(name) or []
            return values[index] if index < len(values) else None
        text, icon = WEATHER_CODES.get(value("weather_code"), ("", ""))
        wind_from = value("wind_direction_10m")
        relation = wind_relation(wind_from, sample_point["heading"]) if wind_from is not None and \
            (value("wind_speed_10m") or 0) >= 5 else "bok"
        out.append({"lat": sample_point["lat"], "lon": sample_point["lon"], "km": sample_point["km"],
                    "time": sample_point["time"].strftime("%H:%M"), "i": sample_point["i"],
                    "temp": value("temperature_2m"), "rain_prob": value("precipitation_probability"),
                    "rain": value("precipitation"), "wind": value("wind_speed_10m"), "gusts": value("wind_gusts_10m"),
                    "dir": wind_from, "rel": relation, "text": text, "icon": icon})
    lines, share = [], {}
    for n, point in enumerate(out):
        a = (out[n - 1]["i"] + point["i"]) // 2 if n else 0
        b = (point["i"] + out[n + 1]["i"]) // 2 if n + 1 < len(out) else len(points) - 1
        part = [[p[0], p[1]] for p in points[a:b + 1]]
        if len(part) > 1:
            lines.append({"p": part, "c": WIND_COLORS[point["rel"]]})
            share[point["rel"]] = share.get(point["rel"], 0) + line_m(part)
    total = sum(share.values()) or 1
    return {"points": out, "lines": lines, "share": {k: round(100 * v / total) for k, v in share.items()},
            "hourly": hourly_all, "hours": round(span, 2)}


def _trip_score(hourly, start, hours, reverse=False, sunrise=None, sunset=None, wind_weight=1.0):
    """Ocena wyjścia o godzinie `start` (mniej = lepiej) i jej składniki: deszcz, wiatr w twarz na końcu, zmrok."""
    rain = head_late = head_early = cold = 0.0
    for sample_point in hourly:
        f = 1 - sample_point["f"] if reverse else sample_point["f"]
        heading = (sample_point["heading"] + 180) % 360 if reverse else sample_point["heading"]
        moment = start + timedelta(hours=hours * f)
        stamp = moment.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1 if moment.minute >= 30 else 0)
        key = stamp.strftime("%Y-%m-%dT%H:%M")
        if key not in sample_point["time"]:
            return None
        i = sample_point["time"].index(key)

        def val(name, default=0.0):
            values = sample_point[name]
            return values[i] if i < len(values) and values[i] is not None else default
        rain += val("prob") / 100 * 2 + val("rain") * 3
        wind, wind_from = val("wind"), val("dir", None)
        if wind_from is not None and wind >= 10 and wind_relation(wind_from, heading) == "twarz":
            if f >= 0.66:
                head_late += wind / 10 * wind_weight
            elif f >= 0.33:
                head_early += wind / 10 * wind_weight
            else:
                head_early += wind / 40 * wind_weight
        if val("temp", 10) < 0 or val("temp", 10) > 29:
            cold += 0.5
    count = max(1, len(hourly))
    dark = 0.0
    end = start + timedelta(hours=hours)
    if sunset and end > sunset:
        dark += 4 + (end - sunset).total_seconds() / 3600 * 3
    if sunrise and start < sunrise:
        dark += 2
    score = (rain + head_late * 1.5 + head_early * 0.5 + cold) / count + dark
    return {"score": score, "rain": rain / count, "head_late": head_late / count, "dark": dark}


def best_start(plan, result, summ=None, loop=None, now=None):
    """Kiedy najlepiej wyjść i w którą stronę iść pętlę: {"start", "reverse", "better", "reasons"} albo None.
    Dla dzisiejszego dnia bierze tylko godziny od teraz; nigdy nie obiecuje powrotu przed zmrokiem po zachodzie."""
    moment = now or datetime.now()
    if not result or not result.get("hourly") or plan.get("mode") == "car":
        return None
    summ = summ or summary(plan)
    info = day_plan(plan, summ)
    if not info:
        return None
    hours, day = summ["hours"], info["start"].date()
    points = plan["points"]
    if loop is None:
        loop = len(points) > 1 and distance(points[0]["lat"], points[0]["lon"], points[-1]["lat"],
                                             points[-1]["lon"]) < 300
    sunrise, sunset = info.get("sunrise"), info.get("sunset")
    weight = 1.0 if plan.get("mode", "").startswith("bike") else 0.4  # pieszo wiatr mniej przeszkadza
    current = _trip_score(result["hourly"], info["start"], hours, False, sunrise, sunset, weight)
    if current is None:
        return None
    base = info["start"]
    past = day == moment.date() and base < moment
    best = (math.inf, base, False, None) if past else (current["score"], base, False, current)
    for hour in sorted(range(5, 21), key=lambda h: abs(h - base.hour)):  # najpierw godziny bliskie wybranej
        for back in ((False, True) if loop else (False,)):
            start = base if hour == base.hour else datetime.combine(day, datetime.min.time()).replace(hour=hour)
            if (start != base or past) and start < moment + timedelta(minutes=10):
                continue  # godzina już minęła
            score = _trip_score(result["hourly"], start, hours, back, sunrise, sunset, weight)
            if score and score["score"] < best[0] - 0.05:
                best = (score["score"], start, back, score)
    _s, start, back, chosen = best
    if chosen is None:  # dziś nie zostało już żadne wyjście
        return {"start": base, "reverse": False, "better": False, "reasons": [], "dark": True, "sunset": sunset,
                "past": True}
    if back and chosen["head_late"] >= current["head_late"] - 0.1:
        # odwrócenie nie pomaga na wiatr — zostaje dotychczasowy kierunek (inne powody dotyczą godziny)
        same = _trip_score(result["hourly"], start, hours, False, sunrise, sunset, weight)
        if same:
            back, chosen = False, same
    if chosen["dark"] > 0:  # żaden wariant nie kończy się za dnia — nie obiecujemy powrotu przed zmrokiem
        return {"start": info["start"], "reverse": False, "better": False, "reasons": [], "dark": True,
                "sunset": sunset, "past": past}
    if start == info["start"] and not back:
        return {"start": start, "reverse": False, "better": False, "reasons": [], "past": past}
    reasons = []
    if chosen["rain"] < current["rain"] - 0.1:
        reasons.append("mniej deszczu")
    if chosen["head_late"] < current["head_late"] - 0.1 and not back:
        reasons.append("mniej wiatru w twarz pod koniec")
    if chosen["dark"] == 0 and current["dark"] > 0:
        reasons.append("powrót przed zmrokiem")
    if ((not reasons and not back) or current["score"] - chosen["score"] < 0.3) and not past \
            and current["dark"] == 0:  # różnica mała — wszystko jedno
        return {"start": info["start"], "reverse": False, "better": False, "reasons": []}
    if past and start != info["start"]:
        reasons.insert(0, "wybrana godzina już minęła")
    return {"start": start, "reverse": back, "better": True, "reasons": reasons,
            "bike": plan.get("mode", "").startswith("bike")}


def best_start_text(advice, current=None):
    if not advice:
        return ""
    if advice.get("dark"):
        sunset = f" (zachód {advice['sunset']:%H:%M})" if advice.get("sunset") else ""
        text = f"🌙 Tego dnia nie zdążysz przed zmrokiem{sunset}. Weź oświetlenie albo wybierz inny dzień"
        return ("⏰ Wybrana godzina już minęła. " if advice.get("past") else "") + text + "."
    if advice.get("past"):
        return "⏰ Wybrana godzina już minęła — ustaw późniejszą."
    if not advice["better"]:
        return "👍 Godzina wyjścia i kierunek są dobre — lepszej pory na ten dzień nie widać."
    parts = []
    if current is None or advice["start"] != current:
        parts.append(f"wyjdź o {advice['start']:%H:%M}")
    if advice["reverse"]:
        verb = "przejedź" if advice.get("bike") else "przejdź"
        parts.append(f"{verb} pętlę w drugą stronę (⇄ Odwróć): pod wiatr na początku, z wiatrem na powrót, "
                     "gdy jesteś już zmęczony")
    text = "💡 Lepiej: " + ", ".join(parts)
    if advice["reasons"]:
        text += " — " + ", ".join(advice["reasons"])
    return text + "."


def route_weather_text(result, mode=""):
    if not result or not result.get("points"):
        return ""
    temps = [p["temp"] for p in result["points"] if p["temp"] is not None]
    rain = max((p["rain_prob"] or 0) for p in result["points"])
    winds = [p["wind"] for p in result["points"] if p["wind"] is not None]
    parts = []
    if temps:
        parts.append(f"na trasie {min(temps):.0f}…{max(temps):.0f} °C")
    parts.append(f"opady w czasie wycieczki do {rain:.0f}%")
    if winds:
        parts.append(f"wiatr do {max(winds):.0f} km/h")
    share = (result.get("share") or {}) if mode != "car" else {}
    if share.get("twarz"):
        parts.append(f"w twarz {share['twarz']}% trasy")
    if share.get("plecy"):
        parts.append(f"w plecy {share['plecy']}%")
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
    params = {"q": query, "format": "jsonv2", "limit": "8", "accept-language": "pl"}
    # 19.0: cały świat, ale najpierw miejsca z okolicy trasy, a bez punktów na mapie — z Polski
    west, south, east, north = ((near[1] - 1.5, near[0] - 1, near[1] + 1.5, near[0] + 1) if near
                                else (14.1, 49.0, 24.2, 54.9))
    params["viewbox"] = f"{west:.3f},{north:.3f},{east:.3f},{south:.3f}"
    data = json.loads(fetch(f"{NOMINATIM_URL}?{urllib.parse.urlencode(params)}"))
    out = []
    for item in data or []:
        name = item.get("name") or item.get("display_name", "").split(",")[0]
        parts = item.get("display_name", "").split(", ")
        label = ", ".join(parts[1:4] + ([parts[-1]] if len(parts) > 4 and parts[-1] != "Polska" else []))
        out.append({"name": name, "label": label, "lat": float(item["lat"]), "lon": float(item["lon"])})
    return out


# --------------------------------------------------------------------------- ciekawe miejsca przy trasie
_FILTER = re.compile(r'\["([^"]+)"(?:([=~])"([^"]*)")?\]')
_EXPLORED = {}  # pamięć wyników OpenStreetMap w tej sesji (ta sama trasa = bez ponownego pytania serwera)


def _matches(filter_text, tags):
    for key, op, value in _FILTER.findall(filter_text):
        have = tags.get(key)
        if have is None or (op == "=" and have != value) or (op == "~" and not re.fullmatch(value, have)):
            return False
    return True


# --------------------------------------------------------------------------- nazwa klikniętego punktu (OSM)
# Nominatim /reverse (OpenStreetMap, bez klucza, ok. 1 s): najpierw obiekt w punkcie (pomnik przyrody, zabytek,
# kościół, park…), potem nazwa okolicy (osiedle, przysiółek, uroczysko). Zasady serwisu: najwyżej 1 zapytanie/s.
NOMINATIM_REVERSE = "https://nominatim.openstreetmap.org/reverse"
NAME_CATEGORIES = ("natural", "historic", "tourism", "leisure", "place", "landuse", "waterway")
AREA_TYPES = ("suburb", "quarter", "neighbourhood", "hamlet", "isolated_dwelling", "locality", "village", "town",
              "city", "farm", "allotments", "island", "forest", "wood", "nature_reserve", "park")
SKIP_NAMES = ("centrum", "śródmieście", "stare miasto")
_last_reverse = [0.0]


def reverse_url(lat, lon, layer, zoom):
    params = {"lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "format": "jsonv2", "zoom": str(zoom), "layer": layer,
              "accept-language": "pl"}
    return f"{NOMINATIM_REVERSE}?{urllib.parse.urlencode(params)}"


def parse_reverse_poi(item, lat, lon, meters=150):
    """Obiekt w punkcie: pomnik przyrody, zabytek, kościół, park, punkt widokowy… ("" gdy nic sensownego)."""
    name = (item or {}).get("name") or ""
    category, kind = item.get("category", "") if item else "", item.get("type", "") if item else ""
    if not name or "error" in (item or {}):
        return ""
    if not (category in NAME_CATEGORIES or (category == "amenity" and kind == "place_of_worship")
            or (category == "building" and kind in ("church", "chapel", "cathedral"))):
        return ""
    try:
        if distance(lat, lon, float(item["lat"]), float(item["lon"])) > meters:
            return ""
    except (KeyError, TypeError, ValueError):
        pass
    if category == "natural" and kind == "tree" and "pomnik" not in name.lower() and not name.lower().startswith(
            ("dąb", "lipa", "buk", "sosna", "jesion", "wiąz", "klon", "cis", "modrzew")):
        return f"pomnik przyrody {name}"
    return name


def parse_reverse_area(item, town=""):
    """Nazwa okolicy: osiedle, przysiółek, uroczysko, park ("" dla „Centrum” i nazwy samej miejscowości)."""
    name = (item or {}).get("name") or ""
    if not name or "error" in (item or {}):
        return ""
    if item.get("category") == "boundary" or name.lower() in SKIP_NAMES or name == town:
        return ""
    return name if item.get("addresstype") in AREA_TYPES or item.get("type") in AREA_TYPES else ""


def _reverse(lat, lon, layer, zoom, fetch):
    wait = 1.05 - (time.monotonic() - _last_reverse[0])
    if wait > 0 and fetch is _fetch:
        time.sleep(wait)
    _last_reverse[0] = time.monotonic()
    try:
        return json.loads(fetch(reverse_url(lat, lon, layer, zoom), timeout=6))
    except (PlanError, ValueError):
        return {}


def _town_of(item):
    address = (item or {}).get("address") or {}
    return address.get("city") or address.get("town") or address.get("village") or ""


def point_place(lat, lon, town="", fetch=_fetch):
    """(miejscowość, miejsce) z OpenStreetMap (Nominatim): obiekt w punkcie, a gdy brak — okolica.
    Miejscowość z adresu Nominatim (np. „Elbląg” dla Bażantarni), a gdy jej brak — podana `town`."""
    item = _reverse(lat, lon, "natural,poi,manmade", 18, fetch)
    found = parse_reverse_poi(item, lat, lon)
    if found:
        return _town_of(item) or town, found
    item = _reverse(lat, lon, "address", 14, fetch)
    better = _town_of(item) or town
    return better, parse_reverse_area(item, better)


def point_name(lat, lon, town="", fetch=_fetch):
    return point_place(lat, lon, town, fetch)[1]


def poi_query(points, meters=300, places=True):
    """Jedno zapytanie Overpass: miejsca warte zobaczenia (do 1 km), usługi (300 m) i miejscowości (1,5 km)."""
    chosen = [points[i] for i in sample(points, 120)]
    polyline = ",".join(f"{p[0]:.5f},{p[1]:.5f}" for p in chosen)
    body = "".join(f"nwr{tags}(around:{meters if group == 'usługi' else max(meters, radius)},{polyline});"
                   for tags, _n, _i, group, radius, _w in POI_KINDS)
    if places:
        body += f'node["place"~"city|town|village|hamlet"]["name"](around:1500,{polyline});'
        # kolej: stacje przy trasie (1 km — można skończyć wcześniej) i dojazd do startu oraz mety (3 km)
        train = '["railway"~"^(station|halt)$"]["name"]["station"!~"subway|light_rail|tram|funicular|monorail"]'
        body += f"node{train}(around:1000,{polyline});"
        for p in (points[0], points[-1]):
            body += f"node{train}(around:3000,{p[0]:.5f},{p[1]:.5f});"
    return f"[out:json][timeout:50];({body});out center tags 1500;"


def _along(points):
    cumulative, total = [0.0], 0.0
    for a, b in zip(points, points[1:]):
        total += distance(a[0], a[1], b[0], b[1])
        cumulative.append(total)
    return cumulative


def _locate(lat, lon, points, cumulative):
    best, at = math.inf, 0
    for index, point in enumerate(points):
        d = distance(lat, lon, point[0], point[1])
        if d < best:
            best, at = d, index
    best = min(best, distance_to_line(lat, lon, points[max(0, at - 1):at + 2]))
    return best, round(cumulative[at] / 1000, 1)


def relocate(items, points, limit):
    """Miejsca z kilometrem i odległością policzonymi dla podanej trasy; dalsze niż limit (m) odpadają."""
    if not points:
        return []
    cumulative, out = _along(points), []
    for item in items:
        off, km = _locate(item["lat"], item["lon"], points, cumulative)
        if off <= limit:
            out.append({**item, "off": round(off), "km": km})
    return out


def parse_poi(data, points, meters=300, places=None, stations=None):
    """[{name, kind, icon, group, rank, lat, lon, km, off}] wzdłuż trasy, bez dubli.
    Gdy podano listę `places`, dopisuje do niej miejscowości [{name, place, rank, label, lat, lon, km, off}],
    a do `stations` stacje kolejowe [{name, lat, lon, km, off, start, end}] (metry do startu i mety)."""
    cumulative = _along(points)
    out, seen, train_seen = [], set(), set()
    for element in data.get("elements") or []:
        lat = element.get("lat", (element.get("center") or {}).get("lat"))
        lon = element.get("lon", (element.get("center") or {}).get("lon"))
        if lat is None:
            continue
        tags = element.get("tags") or {}
        if stations is not None and tags.get("railway") in ("station", "halt") and tags.get("name") \
                and tags.get("station") not in ("subway", "light_rail", "tram", "funicular", "monorail") \
                and tags.get("disused") != "yes" and tags.get("abandoned") != "yes" and tags.get("usage") != "tourism":
            mark = _plain(tags["name"])
            if mark not in train_seen:
                train_seen.add(mark)
                off, km = _locate(lat, lon, points, cumulative)
                stations.append({"name": tags["name"], "lat": lat, "lon": lon, "km": km, "off": round(off),
                                 "start": round(distance(lat, lon, points[0][0], points[0][1])),
                                 "end": round(distance(lat, lon, points[-1][0], points[-1][1])),
                                 "halt": tags.get("railway") == "halt"})
            if not tags.get("heritage") and not tags.get("historic"):
                continue
        if tags.get("place") in PLACE_RANKS and tags.get("name"):
            if places is not None:
                off, km = _locate(lat, lon, points, cumulative)
                if off <= 1600:
                    places.append({"name": tags["name"], "place": tags["place"], "rank": PLACE_RANKS[tags["place"]],
                                   "label": PLACE_LABELS[tags["place"]], "lat": lat, "lon": lon, "km": km,
                                   "off": round(off)})
            continue
        found = _poi_kind(tags)
        if not found:
            continue
        kind, icon, group, radius, rank = found
        off, km = _locate(lat, lon, points, cumulative)
        if off > (meters if group == "usługi" else max(meters, radius)) * 1.5:
            continue
        if group == "zobacz" and not tags.get("name") and kind in GENERIC_KINDS:
            continue  # bezimienny „zabytek” czy „atrakcja” tylko zaśmieca listę
        name = tags.get("name") or kind
        mark = (_plain(name), round(lat, 2), round(lon, 2))
        if mark in seen:
            continue  # dublety (np. „Mikolaj”/„Mikołaj Kopernik”, budynek i punkt tego samego zabytku)
        seen.add(mark)
        out.append({"name": name, "kind": kind, "icon": icon, "group": group,
                    "rank": rank + (2 if tags.get("name") else 0) + (2 if tags.get("heritage") else 0)
                    + (1 if tags.get("wikipedia") or tags.get("wikidata") else 0),
                    "lat": lat, "lon": lon, "km": km, "off": round(off)})
    return sorted(out, key=lambda p: (p["km"], p["off"]))


GENERIC_KINDS = ("zabytek", "atrakcja", "zabytek architektury", "brama / wieża / mury", "ruiny")
_PLAIN = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def _plain(text):
    return " ".join(text.translate(_PLAIN).lower().split())


def _poi_kind(tags):
    """(rodzaj, znaczek, grupa, promień, ważność) najważniejszego pasującego rodzaju albo None."""
    best = None
    for filter_text, kind, icon, group, radius, rank in POI_KINDS:
        if _matches(filter_text, tags) and (best is None or rank > best[4]):
            best = (kind, icon, group, radius, rank)
    return best


def explore(plan, meters=300, fetch=_fetch):
    """Ciekawe miejsca i miejscowości przy trasie — jedno zapytanie, kilka serwerów, pamięć wyników."""
    points = all_points(plan)
    if len(points) < 2:
        return {"pois": [], "places": [], "stations": []}
    key = (plan.get("mode"), meters, tuple((round(p[0], 4), round(p[1], 4)) for p in
                                          (points[i] for i in sample(points, 60))))
    if fetch is _fetch and key in _EXPLORED:
        return _EXPLORED[key]
    data = urllib.parse.urlencode({"data": poi_query(points, meters)}).encode()
    for url in OVERPASS_URLS:
        try:
            raw = json.loads(fetch(url, data=data, timeout=70))
        except (PlanError, ValueError):  # ValueError: serwer odesłał stronę HTML z błędem zamiast danych
            if url != OVERPASS_URLS[-1]:
                time.sleep(0 if fetch is not _fetch else 8)  # przeciążony serwer: ponowienie po chwili
            continue
        if not raw.get("elements") and "error" in str(raw.get("remark", "")).lower():
            continue  # przeciążony serwer odsyła pustą odpowiedź z uwagą o błędzie
        places, stations = [], []
        result = {"pois": parse_poi(raw, points, meters, places, stations), "places": places,
                  "stations": sorted(stations, key=lambda s: s["km"])}
        if fetch is _fetch:
            if len(_EXPLORED) > 12:
                _EXPLORED.clear()
            _EXPLORED[key] = result
        return result
    raise PlanError("Serwis ciekawych miejsc (OpenStreetMap) jest przeciążony — spróbuj za chwilę.")


def points_of_interest(plan, meters=300, fetch=_fetch):
    return explore(plan, meters, fetch)["pois"]


def train_access(stations, loop=False):
    """Dojazd koleją: najbliższa stacja przy starcie i przy mecie oraz stacje po drodze (do 1 km od trasy)."""
    if not stations:
        return {"start": None, "end": None, "along": []}
    start = min(stations, key=lambda s: s["start"])
    end = min(stations, key=lambda s: s["end"])
    along = [s for s in stations if s["off"] <= 1000 and s is not start and s is not end]
    return {"start": start if start["start"] <= 3000 else None,
            "end": end if end["end"] <= 3000 and not loop else None, "along": along}


def _metres(m):
    return f"{m} m" if m < 1000 else f"{m / 1000:.1f} km".replace(".", ",")


def train_text(stations, loop=False):
    info = train_access(stations, loop)
    parts = []
    if info["start"]:
        parts.append(f"🚆 start: stacja {info['start']['name']} ({_metres(info['start']['start'])})")
    if info["end"]:
        parts.append(f"meta: stacja {info['end']['name']} ({_metres(info['end']['end'])})")
    if info["along"]:
        parts.append("po drodze: " + ", ".join(f"{s['name']} (km {s['km']:.1f})" for s in info["along"][:4]))
    if not parts:
        return ""
    return " · ".join(parts) + " — sprawdź w rozkładzie, czy kursują tam pociągi"


# Wydatek energii: MET (Compendium of Physical Activities) × masa ciała × godziny; dla przykładu kobieta 65 kg,
# mężczyzna 80 kg. Baton czekoladowy ok. 50 g = ok. 250 kcal. Woda: ok. 0,5 l na godzinę, w upale więcej.
MET = {"foot_hiking": 6.0, "foot_fast": 4.8, "bike_mountain": 8.5, "bike_cross": 8.0, "bike_road": 8.0}
BAR_KCAL = 250


WATER_JOKES = (
    "💧 Woda waży kilogram na litr — i znacznie mniej niż żal, że jej nie wziąłeś.",
    "💧 Bidon zostawiony w domu nie nawadnia. Sprawdzone przez pokolenia.",
    "💧 Wielbłąd dałby radę bez picia. Ty raczej nie.",
    "💧 Kawa na stacji benzynowej się nie liczy. Weź wodę.",
)
HOT_JOKE = "💧 Upał, a cienia na trasie jak na lekarstwo. Weź wodę. Potem weź jeszcze jedną."


def energy(summ, mode):
    """Szacunkowy wydatek energii (kcal) dla przykładowej kobiety 65 kg i mężczyzny 80 kg."""
    hours, up = max(0, (summ.get("hours") or 0) - (summ.get("ferry_h") or 0)), summ.get("up") or 0
    out = {}
    for who, weight in (("woman", 65), ("man", 80)):
        kcal = MET.get(mode, 6.0) * weight * hours + weight * up / 100  # + ok. 1 kcal/kg na 100 m podejścia
        out[who] = int(round(kcal / 50) * 50)
    out["bars"] = (round(out["woman"] / BAR_KCAL * 2) / 2, round(out["man"] / BAR_KCAL * 2) / 2)
    return out


def _bars(n):
    text = f"{n:.1f}".replace(".0", "").replace(".", ",")
    return f"{text} " + ("batonik" if n == 1 else "batoniki" if n in (2, 3, 4) else "batonika" if n % 1 else
                         "batoników")


def energy_text(summ, mode, temp_max=None):
    if not summ or not summ.get("hours") or mode == "car":
        return ""
    e = energy(summ, mode)
    joke = HOT_JOKE if (temp_max or 0) >= 27 else WATER_JOKES[int(summ.get("km") or 0) % len(WATER_JOKES)]
    bars = _bars(e["bars"][0]) if e["bars"][0] == e["bars"][1] else f"{_bars(e['bars'][0])} / {_bars(e['bars'][1])}"
    return (f"🔥 Spalisz ok. {e['woman']} kcal (kobieta) / {e['man']} kcal (mężczyzna) — to {bars} 🍫, "
            f"legalnie (szacunkowo)\n{joke}")


def mapy_link(plan):
    """Link do tej trasy w Mapy.com (przeglądarka albo aplikacja w telefonie; do 15 punktów pośrednich)."""
    points = plan.get("points") or []
    if len(points) < 2:
        return ""
    middle = points[1:-1]
    if len(middle) > 15:
        middle = [middle[i] for i in sample(middle, 15)]
    params = {"mapset": "outdoor", "start": f"{points[0]['lon']:.6f},{points[0]['lat']:.6f}",
              "end": f"{points[-1]['lon']:.6f},{points[-1]['lat']:.6f}",
              "routeType": MODES[plan.get("mode", "foot_hiking")]["mapy"]}
    if middle:
        params["waypoints"] = ";".join(f"{p['lon']:.6f},{p['lat']:.6f}" for p in middle)
    return "https://mapy.com/fnc/v1/route?" + urllib.parse.urlencode(params, safe=",;")


# --------------------------------------------------------------------------- przebieg trasy (dwa poziomy)
def climbs(prof, minimum=None, mode="foot_hiking"):
    """Większe podjazdy/podejścia: [{km_from, km_to, up, grade}] (zjazdy do 15 m nie przerywają)."""
    if mode == "car":
        return []
    minimum = minimum or (40 if mode.startswith("foot") else 50)
    out, low, high, low_km, high_km = [], None, None, 0.0, 0.0
    for km, elevation in prof:
        if low is None:
            low, high, low_km, high_km = elevation, elevation, km, km
            continue
        if elevation > high:
            high, high_km = elevation, km
        elif high - elevation > 15:
            if high - low >= minimum:
                out.append(_climb(low_km, high_km, high - low))
            low, high, low_km, high_km = elevation, elevation, km, km
        if elevation < low:
            low, high, low_km, high_km = elevation, elevation, km, km
    if low is not None and high - low >= minimum:
        out.append(_climb(low_km, high_km, high - low))
    return out


def _climb(km_from, km_to, up):
    run = max(0.05, km_to - km_from) * 1000
    return {"km_from": round(km_from, 1), "km_to": round(km_to, 1), "up": round(up), "grade": round(up / run * 100)}


def turn_steps(plan):
    """Skręty (tylko odcinki wyznaczone przez openrouteservice): [{km, text}]."""
    out, offset = [], 0.0
    for segment in plan.get("segments") or []:
        for step in segment.get("steps") or []:
            out.append({"km": round((offset + step["m"]) / 1000, 2), "text": step["text"]})
        offset += segment.get("m") or 0
    return out


def itinerary(plan, places=(), pois=(), summ=None):
    """Przebieg trasy dwustopniowo: [{km, time, name, what, main, sights, details}].
    main=True — główne punkty (start, meta, Twoje punkty, miasta, a przy długich lukach większe wsie);
    details — mniejsze miejscowości, podjazdy i skręty na odcinku do następnego głównego punktu;
    sights — miejsca warte zobaczenia przy danym punkcie (od najciekawszych)."""
    summ = summ or summary(plan)
    if not plan["points"] or summ["km"] <= 0:
        return []
    info = day_plan(plan, summ)
    total_km, hours = summ["km"], summ["hours"]

    def at(km):
        return info["start"] + timedelta(hours=hours * min(1.0, km / total_km)) if info else None

    # Twoje punkty: kilometr wzdłuż trasy
    stops, km = [], 0.0
    count = len(plan["points"])
    near = sorted(places, key=lambda p: p["off"])
    for number, point in enumerate(plan["points"]):
        what = "start" if number == 0 else ("meta" if number == count - 1 else "punkt")
        name = point.get("name") or ""
        if not name:
            reach = 800 if what == "punkt" else 2500
            close = [p for p in near if distance(p["lat"], p["lon"], point["lat"], point["lon"]) < reach]
            name = max(close, key=lambda p: (p["rank"], -p["off"]))["name"] if close else \
                {"start": "Start", "meta": "Meta"}.get(what, f"Punkt {number}")
        stops.append({"km": round(km, 1), "name": name, "what": what, "main": True, "rank": 9})
        if number < len(plan["segments"]):
            km += (plan["segments"][number].get("m") or 0) / 1000
    if count > 1 and plan["points"][0]["lat"] == plan["points"][-1]["lat"] \
            and plan["points"][0]["lon"] == plan["points"][-1]["lon"]:
        stops[-1]["name"] = stops[0]["name"]
    taken = {s["name"] for s in stops}
    best = {}
    for place in places:
        if place["name"] in taken:
            continue
        if place["name"] not in best or place["off"] < best[place["name"]]["off"]:
            best[place["name"]] = place
    for place in best.values():
        if place["rank"] >= 2 and place["off"] > 900:
            continue  # wieś z boku trasy nie jest „po drodze”
        if place["rank"] == 1 and place["off"] > 400:
            continue
        stops.append({"km": place["km"], "name": place["name"], "what": place["label"], "main": place["rank"] >= 3,
                      "rank": place["rank"], "lat": place["lat"], "lon": place["lon"]})
    stops.sort(key=lambda s: (s["km"], -s["rank"]))
    # długie luki między głównymi punktami wypełnia największa wieś w pobliżu środka luki
    limit = max(8.0, total_km / 7)
    for _round in range(30):
        mains = [s for s in stops if s["main"]]
        changed = False
        for a, b in zip(mains, mains[1:]):
            if b["km"] - a["km"] <= limit:
                continue
            middle = (a["km"] + b["km"]) / 2
            inside = [s for s in stops if not s["main"] and a["km"] + 2 < s["km"] < b["km"] - 2 and s["rank"] >= 2]
            if inside:
                min(inside, key=lambda s: abs(s["km"] - middle) - s["rank"] * 2)["main"] = True
                changed = True
                break
        if not changed:
            break
    # miejsca warte zobaczenia przypisane do najbliższego punktu (najpierw miejscowości w promieniu 2 km)
    for stop in stops:
        stop["sights"], stop["details"] = [], []
    sights = sorted((p for p in pois if p.get("group", "zobacz") == "zobacz"), key=lambda p: -p.get("rank", 0))
    for poi in sights:
        located = [s for s in stops if s.get("lat") is not None
                   and distance(s["lat"], s["lon"], poi["lat"], poi["lon"]) < 2000]
        target = min(located or stops, key=lambda s: abs(s["km"] - poi["km"]))
        target["sights"].append(poi)
    # szczegóły: mniejsze miejscowości, podjazdy i skręty trafiają pod poprzedni główny punkt
    extras = [{"km": s["km"], "text": f"{s['name']} ({s['what']})", "kind": "miejscowość", "sights": s["sights"]}
              for s in stops if not s["main"]]
    extras += [{"km": c["km_from"], "text": f"{'podejście' if plan['mode'].startswith('foot') else 'podjazd'} "
                f"km {c['km_from']:.1f}–{c['km_to']:.1f}: +{c['up']} m, średnio {c['grade']}%",
                "kind": "podjazd", "sights": []} for c in climbs(profile(plan), mode=plan["mode"])]
    extras += [{"km": t["km"], "text": t["text"], "kind": "skręt", "sights": []} for t in turn_steps(plan)]
    mains = [s for s in stops if s["main"]]
    for extra in sorted(extras, key=lambda e: e["km"]):
        owner = mains[0]
        for stop in mains:
            if stop["km"] <= extra["km"]:
                owner = stop
        extra["time"] = at(extra["km"])
        owner["details"].append(extra)
    for stop in mains:
        stop["time"] = at(stop["km"])
        stop.pop("rank", None)
        pool = stop["sights"] + [p for extra in stop["details"] for p in extra["sights"]]
        stop["top"] = sorted(pool, key=lambda p: -p.get("rank", 0))[:3]  # poziom 1: najwyżej 3 najciekawsze
    return mains


def itinerary_text(stops, details=False):
    """Zwykły tekst przebiegu (do schowka / testów)."""
    lines = []
    for stop in stops:
        when = f"{stop['time']:%H:%M} · " if stop.get("time") else ""
        lines.append(f"{km_text(stop['km'])} · {when}{stop['name']}" + (f" ({stop['what']})" if stop["what"] in
                                                                        ("start", "meta") else ""))
        for poi in (stop["sights"] if details else stop["top"]):
            lines.append(f"   {poi['icon']} {poi['name']}" + (f" — {poi['kind']}" if poi["name"] != poi["kind"] else "")
                         + f", {poi['off']} m od trasy")
        if details:
            for extra in stop["details"]:
                lines.append(f"   · {km_text(extra['km'])} {extra['text']}")
                for poi in extra["sights"]:
                    lines.append(f"      {poi['icon']} {poi['name']}" + (f" — {poi['kind']}" if poi["name"] !=
                                 poi["kind"] else "") + f", {poi['off']} m od trasy")
    return "\n".join(lines)


# --------------------------------------------------------------------------- GPX
def to_gpx(plan, name="", with_waypoints=True):
    """GPX 1.1 z trasą jako śladem (<trk>) — tak czytają go zegarki Garmin, Polar, Suunto, Coros."""
    title = escape(name or plan.get("name") or "Planowana wycieczka")
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<gpx version="1.1" creator="GPS Renamer 19.01" xmlns="http://www.topografix.com/GPX/1/1">',
           f"<metadata><name>{title}</name></metadata>"]
    if with_waypoints:
        for number, point in enumerate(plan["points"]):
            label = point_label(point, number, len(plan["points"]))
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
                  source="Plan", kind="Planowana " + (MODES[plan["mode"]].get("kind") or MODES[plan["mode"]]["label"].lower()), planned=True, plan=plan)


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
    text = (f"Plan {km_text(result['plan_km'])} · przebyto {km_text(result['walked_km'])} ({km_text(diff, '+')}) · "
            f"zgodność z planem {result['covered']}%")
    if result["detours"]:
        text += f" · zboczenia: {result['detours']} (najdalej {result['max_off']} m)"
    return text


def save_plan(plan, path):
    from pathlib import Path
    Path(path).write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
