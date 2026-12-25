# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.0: propozycje „terenowe” dla zdjęć daleko od adresów (las, pole, łąka).

Trzy źródła, wszystkie darmowe:
1. Działka ewidencyjna — usługa ULDK GUGiK (gmina, obręb, numer działki; cała Polska).
2. Oddział leśny — Bank Danych o Lasach (OGC API Features; lasy państwowe).
3. Obszar — nazwa lasu/parku/jeziora z OpenStreetMap (Overpass) oraz najbliższy adres PRG (offline).

Moduł nie zależy od Qt: zapytania idą przez urllib (w osobnym wątku), wyniki to zwykłe krotki
(miejscowość, „ulica”, „numer”) — takie same jak adresy, więc działają w nazwie pliku, w Excelu i w GeoPackage.
"""
import json
import math
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

import quick_net

ULDK_URL = "https://uldk.gugik.gov.pl/"
BDL_URL = "https://ogcapi.bdl.lasy.gov.pl/collections/{}/items"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
TIMEOUT_S = 12
# Kody RDLP w adresie leśnym (pierwsze dwie cyfry) → kolekcja wydzieleń w BDL.
RDLP = {"01": "Bialystok", "02": "Katowice", "03": "Krakow", "04": "Krosno", "05": "Lublin", "06": "Lodz",
        "07": "Olsztyn", "08": "Pila", "09": "Poznan", "10": "Szczecin", "11": "Szczecinek", "12": "Torun",
        "13": "Wroclaw", "14": "Zielona_Gora", "15": "Gdansk", "16": "Radom", "17": "Warszawa"}
KIND_TITLES = {"parcel": "Działka", "forest": "Las", "area": "Obszar", "near": "Obszar"}
KIND_COLORS = {"parcel": "#8a6d3b", "forest": "#2f7d3c", "area": "#5b7fa8", "near": "#5b7fa8"}
# Obszary OSM, które warto podać jako nazwę miejsca (las, park, jezioro, rezerwat…).
TOO_WIDE_BOUNDARIES = ("administrative", "land_area", "maritime")
AREA_KEYS = ("landuse", "natural", "leisure", "boundary", "place", "water")


# --------------------------------------------------------------------------- pomocnicze
def to_pl1992(lat, lon):
    """Współrzędne EPSG:2180 (x = wschód, y = północ)."""
    try:
        from pyproj import Transformer
        return Transformer.from_crs(4326, 2180, always_xy=True).transform(lon, lat)
    except Exception:  # bez pyproj — wzór Gaussa-Krügera z app_core
        from app_core import _pl1992
        return _pl1992(lat, lon)


def _get(url, data=None, user_agent="GPS_Renamer"):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": user_agent})
    with quick_net.urlopen(request, timeout=TIMEOUT_S) as response:
        return response.read().decode("utf-8", "replace")


def point_in_geometry(lat, lon, geometry):
    """Czy punkt leży w Polygon/MultiPolygon GeoJSON (współrzędne lon, lat)."""
    if not isinstance(geometry, dict):
        return False
    kind, coords = geometry.get("type"), geometry.get("coordinates") or []
    polygons = [coords] if kind == "Polygon" else coords if kind == "MultiPolygon" else []
    for polygon in polygons:
        inside = False
        for ring in polygon:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
                if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                    inside = not inside
        if inside:
            return True
    return False


def _bbox(lat, lon, meters=5):
    dlat = meters / 110000
    dlon = dlat / max(0.01, math.cos(math.radians(lat)))
    return f"{lon - dlon:.7f},{lat - dlat:.7f},{lon + dlon:.7f},{lat + dlat:.7f}"


# --------------------------------------------------------------------------- 1. działka (ULDK)
def uldk_url(lat, lon):
    x, y = to_pl1992(lat, lon)
    query = urllib.parse.urlencode({"request": "GetParcelByXY", "xy": f"{x:.2f},{y:.2f}",
                                    "result": "id,voivodeship,county,commune,region,parcel"}, safe=",")
    return f"{ULDK_URL}?{query}"


def parse_uldk(text):
    """Odpowiedź ULDK: 1. wiersz — status (0 = jest), 2. — pola rozdzielone „|”.
    Zwraca słownik albo None (brak działki / błąd)."""
    lines = [line.strip() for line in str(text or "").strip().splitlines() if line.strip()]
    if not lines:
        return None
    if re.fullmatch(r"-?\d+", lines[0]):
        if int(lines[0]) < 0 or len(lines) < 2:
            return None
        lines = lines[1:]
    values = lines[0].split("|")
    if len(values) < 6:
        return None
    keys = ("id", "voivodeship", "county", "commune", "region", "parcel")
    return {key: value.strip() for key, value in zip(keys, values)}


def _obreb_number(parcel):
    """Numer obrębu z identyfikatora działki, np. 286101_1.0012.45/3 → „12”."""
    match = re.match(r"^\d+_\d\.(\d{4})\.", parcel.get("id", ""))
    return str(int(match.group(1))) if match else ""


def parcel_candidate(parcel):
    """Działka jako adres: (miejscowość, „obr. N”, „dz. 45/3”).
    Obręb wiejski nazywa się jak wieś — wtedy miejscowość = obręb, bez numeru obrębu."""
    if not parcel or not parcel.get("parcel"):
        return None
    region = parcel.get("region", "")
    commune = re.sub(r"\s*\(.*\)$", "", parcel.get("commune", "")).strip()
    named = region and not re.search(r"\d", region)
    place = region if named else (commune or region)
    street = "" if named else (f"obr. {_obreb_number(parcel) or region}".strip() if (region or parcel.get('id')) else "")
    hint = " · ".join(part for part in (f"gm. {commune}" if commune else "", parcel.get("county", ""),
                                         parcel.get("id", "")) if part)
    return (place, street, f"dz. {parcel['parcel']}"), hint


# --------------------------------------------------------------------------- 2. oddział leśny (BDL)
def bdl_url(collection, lat, lon):
    return BDL_URL.format(collection) + "?" + urllib.parse.urlencode(
        {"f": "json", "bbox": _bbox(lat, lon), "limit": 20}, safe=",")


def split_forest_address(address):
    """Adres leśny „15-01-2-09-93C   -n   -00” → (rdlp, nadl., obręb, leśn., oddział, wydzielenie)."""
    parts = [part.strip() for part in str(address or "").split("-")]
    parts += [""] * (7 - len(parts))
    return tuple(parts[:6])


def parse_forest_range(data, lat, lon):
    """Leśnictwo zawierające punkt: {"name", "address", "rdlp"} albo None."""
    for feature in (data or {}).get("features", []):
        if point_in_geometry(lat, lon, feature.get("geometry")):
            props = feature.get("properties", {})
            address = props.get("adress_forest") or props.get("adr_for") or ""
            return {"name": str(props.get("forest_range_name") or "").strip(), "address": address,
                    "rdlp": split_forest_address(address)[0]}
    return None


def parse_subarea(data, lat, lon):
    """Wydzielenie zawierające punkt: {"division", "subarea", "district"} albo None."""
    for feature in (data or {}).get("features", []):
        if point_in_geometry(lat, lon, feature.get("geometry")):
            props = feature.get("properties", {})
            parts = split_forest_address(props.get("adr_for"))
            district = ""
            match = re.match(r"BDL_\d+_\d+_(.+?)_\d{4}$", str(props.get("nazwa") or ""))
            if match:
                district = match.group(1).replace("_", " ").title()
            return {"division": parts[4], "subarea": parts[5], "district": district,
                    "address": " ".join(str(props.get("adr_for") or "").split())}
    return None


def forest_candidate(forest, subarea, place):
    """Oddział leśny jako adres: (miejscowość, „leśn. Nazwa”, „oddz. 93C”)."""
    if not forest or not subarea:  # leśnictwa pokrywają cały kraj; las = tylko wydzielenie
        return None
    division = (subarea or {}).get("division", "")
    district = (subarea or {}).get("district", "")
    place = place or (f"Nadl. {district}" if district else "")
    street = f"leśn. {forest['name']}" if forest.get("name") else ""
    number = f"oddz. {division}" if division else ""
    if not (street or number):
        return None
    hint = " · ".join(part for part in (f"Nadl. {district}" if district else "",
                                         f"wydz. {subarea['subarea']}" if subarea and subarea.get("subarea") else "")
                      if part)
    return (place, street, number), hint


# --------------------------------------------------------------------------- 3. obszar (OSM) i najbliższy adres
def area_query(lat, lon):
    keys = "|".join(AREA_KEYS)
    return (f"[out:json][timeout:15];is_in({lat:.6f},{lon:.6f})->.a;"
            f"(way(pivot.a)[name][~\"^({keys})$\"~\".\"];rel(pivot.a)[name][~\"^({keys})$\"~\".\"];)->.b;"
            f".b out tags;")


def parse_areas(data):
    """Nazwy obszarów OSM zawierających punkt — najmniejsze (najbardziej szczegółowe) pierwsze."""
    names = []
    for element in (data or {}).get("elements", []):
        tags = element.get("tags", {})
        name = str(tags.get("name") or "").strip()
        if not name or tags.get("boundary") in TOO_WIDE_BOUNDARIES or tags.get("place") in ("country", "state"):
            continue  # gminy i miasta i tak są w działce / miejscowości; 19.01: „Polska (ląd)” to boundary=land_area
        if name not in names:
            names.append(name)
    return names


def area_candidates(names, place):
    out = []
    for name in names[:2]:
        out.append(((place or name, name if place and name != place else "", ""), "nazwa z mapy OSM"))
    return out


def nearest_address(databases, lat, lon, radius_m=3000):
    """Najbliższy punkt adresowy PRG (offline): ((miasto, ulica, numer), metry) albo None."""
    from address_lookup import prg_near
    rows = prg_near(databases, lat, lon, radius_m)
    if not rows:
        return None
    city, street, number, _a, _b, meters = min(rows, key=lambda row: row[5])
    return (city or "", street or "", number or ""), meters


def format_distance(meters):
    return f"{meters:.0f} m" if meters < 1000 else f"{meters / 1000:.1f} km".replace(".", ",")


# --------------------------------------------------------------------------- dane do osobnych kolumn
# 15.0 (Rafał 2026-12-18): identyfikator działki i dane lasu w osobnych kolumnach (GeoPackage) —
# przydają się w projektowaniu sieci; zapamiętywane w pliku „teren.json” w folderze danych zdjęć.
INFO_FIELDS = ("dzialka_id", "dzialka_nr", "obreb", "gmina", "las_adres", "nadlesnictwo", "lesnictwo",
               "oddzial", "obszar")


def info_key(lat, lon):
    return f"{lat:.4f},{lon:.4f}"


def parcel_info(parcel):
    if not parcel:
        return {}
    return {"dzialka_id": parcel.get("id", ""), "dzialka_nr": parcel.get("parcel", ""),
            "obreb": parcel.get("region", ""), "gmina": parcel.get("commune", "")}


def forest_info(forest, subarea):
    if not forest or not subarea:
        return {}
    out = {"lesnictwo": forest.get("name", ""), "las_adres": forest.get("address", "")}
    if subarea:
        out.update(nadlesnictwo=subarea.get("district", ""), oddzial=" ".join(
            part for part in (subarea.get("division", ""), subarea.get("subarea", "")) if part))
        out["las_adres"] = subarea.get("address") or out["las_adres"]
    return out


def lookup_info(lat, lon, fetch=_get):
    """Same kolumny (działka + las) dla punktu — bez Overpass; do uzupełniania wszystkich zdjęć przed QGIS."""
    info = {}
    info.update(parcel_info(parse_uldk(fetch(uldk_url(lat, lon)))))
    forest = parse_forest_range(json.loads(fetch(bdl_url("lesnictwa", lat, lon))), lat, lon)
    subarea = None
    if forest and forest["rdlp"] in RDLP:
        subarea = parse_subarea(json.loads(fetch(bdl_url(f"RDLP_{RDLP[forest['rdlp']]}_wydzielenia", lat, lon))),
                                lat, lon)
    info.update(forest_info(forest, subarea))
    return info


class InfoCache:
    """Plik JSON {„lat,lon”: {kolumny}} — wyniki działek i lasów dla punktów zdjęć (bez ponownych zapytań)."""

    def __init__(self, path):
        self.path = Path(path)
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def get(self, lat, lon):
        return self.data.get(info_key(lat, lon))

    def put(self, lat, lon, info):
        self.data[info_key(lat, lon)] = {key: info.get(key, "") for key in INFO_FIELDS}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=0), encoding="utf-8")
        os.replace(temporary, self.path)


# --------------------------------------------------------------------------- całość
def lookup(lat, lon, databases=(), fetch=_get, user_agent="GPS_Renamer", info=None):
    """Wszystkie propozycje terenowe dla punktu: [(kind, parts, hint), …] oraz lista błędów źródeł.
    fetch(url, data=None) — podmieniane w testach. info (słownik) — wypełniany kolumnami INFO_FIELDS."""
    info = {} if info is None else info
    out, errors = [], []
    near = None
    try:
        near = nearest_address(databases, lat, lon) if databases else None
    except Exception:
        near = None
    place = near[0][0] if near else ""
    parcel = None
    try:
        parcel = parse_uldk(fetch(uldk_url(lat, lon)))
        info.update(parcel_info(parcel))
        candidate = parcel_candidate(parcel)
        if candidate:
            out.append(("parcel", *candidate))
            place = place or candidate[0][0]
    except Exception as exc:  # brak sieci, przekroczony czas, zmiana formatu
        errors.append(f"działki GUGiK: {exc}")
    try:
        forest = parse_forest_range(json.loads(fetch(bdl_url("lesnictwa", lat, lon))), lat, lon)
        subarea = None
        if forest and forest["rdlp"] in RDLP:
            collection = f"RDLP_{RDLP[forest['rdlp']]}_wydzielenia"
            subarea = parse_subarea(json.loads(fetch(bdl_url(collection, lat, lon))), lat, lon)
        info.update(forest_info(forest, subarea))
        candidate = forest_candidate(forest, subarea, place)
        if candidate:
            out.append(("forest", *candidate))
    except Exception as exc:
        errors.append(f"Bank Danych o Lasach: {exc}")
    try:
        body = urllib.parse.urlencode({"data": area_query(lat, lon)}).encode("utf-8")
        names = parse_areas(json.loads(fetch(OVERPASS_URL, body)))
        if names:
            info["obszar"] = names[0]
        for parts, hint in area_candidates(names, place):
            out.append(("area", parts, hint))
    except Exception as exc:
        errors.append(f"OpenStreetMap: {exc}")
    if near:
        out.append(("near", near[0], f"najbliższy adres · {format_distance(near[1])}"))
    seen, unique = set(), []
    for kind, parts, hint in out:
        if parts not in seen:
            seen.add(parts)
            unique.append((kind, parts, hint))
    return unique, errors
