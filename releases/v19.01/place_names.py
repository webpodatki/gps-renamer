# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: „Miejsce” w nazwie pliku w trybie Wycieczki — nazwa szczytu, połoniny, jeziora, przełęczy, uroczyska…

Kolejność źródeł:
1. PRNG — Państwowy Rejestr Nazw Geograficznych (GUGiK, usługa WFS Geoportalu, bez klucza, za darmo),
2. OpenStreetMap (Overpass: szczyty, jeziora, schroniska, punkty widokowe) jako zapas,
3. gdy nic w pobliżu — sama miejscowość.
Miejscowość: najpierw lokalne bazy adresów PRG (bez internetu), potem nazwy miejscowości z PRNG.
Wyniki zapamiętywane w pliku podręcznym (siatka ok. 100 m), więc kolejne wycieczki w tych samych miejscach
nie pytają serwerów ponownie.
"""
import json
from datetime import datetime
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import quick_net

PRNG_URL = "https://mapy.geoportal.gov.pl/wss/service/PZGIK/PRNG/WFS/GeographicalNames"
SPOT_LAYERS = ("ms:O1_UrzedoweNazwyObiektowFizjograficznych", "ms:O2_ZestandaryzowaneNazwyObiektowFizjograficznych",
               "ms:O3_PozostaleNazwyObiektowFizjograficznych")
TOWN_LAYER = "ms:M1_UrzedoweNazwyMiejscowosci"
OSM_GIVE_UP = 2  # 18.1: po tylu zdjęciach z rzędu bez odpowiedzi OSM reszta idzie bez niego (nie czekamy przy każdym)
OVERPASS_URLS = ("https://overpass-api.de/api/interpreter", "https://overpass-api.de/api/interpreter")  # 2. = ponowienie
USER_AGENT = "GPS_Renamer/19.01 (+https://github.com/webpodatki/gps-renamer)"

# Rodzaje obiektów PRNG: (pierwszeństwo — mniejsze lepsze, największa odległość w metrach)
SPOT_KINDS = {
    "szczyt": (0, 700), "góra": (0, 900), "wzgórze": (1, 600), "wzniesienie": (1, 600), "przełęcz": (0, 500),
    "połonina": (0, 1500), "skała": (1, 300), "skały": (1, 300), "jaskinia": (1, 300), "wodospad": (0, 300),
    "jezioro": (0, 800), "staw": (1, 300), "stawy": (1, 400), "zalew": (1, 800), "zbiornik wodny": (1, 800),
    "polana": (1, 400), "uroczysko": (1, 600), "wyspa": (1, 600), "półwysep": (1, 800), "mierzeja": (2, 3000),
    "zatoka": (2, 1500), "plaża": (1, 400), "punkt widokowy": (0, 300), "grzbiet": (2, 1500), "stok": (2, 600),
    "dolina": (2, 1000), "wąwóz": (1, 400), "kocioł": (1, 600), "pasmo górskie": (3, 4000), "las": (3, 1500),
    "bagno": (3, 800), "torfowisko": (3, 800), "łąki": (5, 150), "łąka": (5, 150), "część lasu": (5, 150),
    "rzeka": (4, 200), "potok": (4, 150), "kanał": (4, 200), "źródło": (2, 200), "cyrk lodowcowy": (1, 500),
    "zbocze": (2, 500), "kopiec": (1, 300), "turnia": (1, 300), "grań": (2, 600), "ostaniec": (1, 300),
}
SKIP_KINDS = {"region naturalny", "kraina historyczna", "mezoregion", "makroregion", "region"}
TOWN_KINDS = {"miasto": 0, "wieś": 0, "osada": 1, "kolonia": 2, "przysiółek": 2, "osada leśna": 2,
              "część miasta": 3, "część wsi": 3, "osada wsi": 3, "kolonia wsi": 3, "przysiółek wsi": 3}
TOWN_LIMIT_M = 9000


def _distance(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin(math.radians(lat2 - lat1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1, math.sqrt(a)))


def _fetch(url, data=None, timeout=15):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    context = None
    try:
        import ssl

        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        pass
    import time
    for attempt in range(3):
        try:
            with quick_net.urlopen(request, timeout=timeout, context=context) as response:
                return response.read()
        except urllib.error.HTTPError as exc:  # serwer przeciążony — chwila przerwy i jeszcze raz
            if exc.code not in (429, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def prng_url(layer, lat, lon, meters, count=200):
    dlat = meters / 111000
    dlon = dlat / max(0.05, math.cos(math.radians(lat)))
    params = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": layer, "COUNT": str(count),
              "SRSNAME": "urn:ogc:def:crs:EPSG::4326",
              "BBOX": f"{lat - dlat:.5f},{lon - dlon:.5f},{lat + dlat:.5f},{lon + dlon:.5f},urn:ogc:def:crs:EPSG::4326"}
    return f"{PRNG_URL}?{urllib.parse.urlencode(params)}"


def parse_prng(xml_bytes):
    """[{name, kind, points [(lat, lon)], box (lat1, lon1, lat2, lon2) | None}] z odpowiedzi WFS PRNG."""
    text = xml_bytes.decode("utf-8", "replace") if isinstance(xml_bytes, bytes) else str(xml_bytes)
    out = []
    for member in re.findall(r"<wfs:member>(.*?)</wfs:member>", text, re.S):
        name = re.search(r"<ms:NAZWAGLOWNA>([^<]*)<", member)
        kind = re.search(r"<ms:RODZAJOBIEKTU>([^<]*)<", member)
        if not name or not name.group(1).strip():
            continue
        points = []
        for pos in re.findall(r"<gml:pos>([^<]+)</gml:pos>", member):
            try:
                lat, lon = (float(v) for v in pos.split()[:2])
                points.append((lat, lon))
            except ValueError:
                pass
        for pos_list in re.findall(r"<gml:posList[^>]*>([^<]+)</gml:posList>", member):
            values = [float(v) for v in pos_list.split()]
            points += list(zip(values[0::2], values[1::2]))
        box = None
        low = re.search(r"<gml:lowerCorner>([^<]+)<", member)
        high = re.search(r"<gml:upperCorner>([^<]+)<", member)
        if low and high and "4326" in member[:2000]:
            try:
                (a, b), (c, d) = ([float(v) for v in low.group(1).split()[:2]],
                                  [float(v) for v in high.group(1).split()[:2]])
                box = (a, b, c, d)
            except ValueError:
                box = None
        out.append({"name": " ".join(name.group(1).split()), "kind": (kind.group(1) if kind else "").strip().casefold(),
                    "points": points, "box": box})
    return out


def _nearest(feature, lat, lon):
    return min((_distance(lat, lon, a, b) for a, b in feature["points"]), default=math.inf)


def best_spot(features, lat, lon):
    """Najlepsza nazwa miejsca: najpierw rodzaj (szczyt, przełęcz, jezioro…), potem odległość."""
    best = None
    for feature in features:
        kinds = [part.strip() for part in feature["kind"].split(",") if part.strip()] or [""]
        if any(kind in SKIP_KINDS for kind in kinds):
            continue
        rank, limit = min(SPOT_KINDS.get(kind, (3, 400)) for kind in kinds)
        kind = kinds[0]
        meters = _nearest(feature, lat, lon)
        box = feature.get("box")
        inside = bool(box) and box[0] <= lat <= box[2] and box[1] <= lon <= box[3]
        if meters > limit and not (inside and kind in ("połonina", "pasmo górskie", "jezioro", "las", "mierzeja",
                                                        "zalew", "grzbiet")):
            continue
        score = (rank, min(meters, limit))
        if best is None or score < best[0]:
            best = (score, feature["name"])
    return best[1] if best else ""


def best_town(features, lat, lon):
    best = None
    for feature in features:
        meters = _nearest(feature, lat, lon)
        if meters > TOWN_LIMIT_M or feature["kind"] not in TOWN_KINDS:
            continue
        score = meters + TOWN_KINDS.get(feature["kind"], 2) * 400
        if best is None or score < best[0]:
            best = (score, feature["name"])
    return best[1] if best else ""


def overpass_query(lat, lon, meters=600):
    around = f"(around:{meters},{lat:.6f},{lon:.6f})"
    return ("[out:json][timeout:20];("
            f'node["natural"~"^(peak|saddle|volcano|cave_entrance|waterfall|spring)$"]["name"]{around};'
            f'node["tourism"~"^(viewpoint|alpine_hut|wilderness_hut)$"]["name"]{around};'
            f'way["natural"="water"]["name"]{around};relation["natural"="water"]["name"]{around};'
            ");out center 30;")


OSM_RANK = {"peak": 0, "saddle": 0, "viewpoint": 0, "waterfall": 0, "alpine_hut": 1, "wilderness_hut": 1,
            "volcano": 0, "cave_entrance": 1, "spring": 2, "water": 1}


def parse_overpass(data, lat, lon):
    try:
        elements = json.loads(data).get("elements", [])
    except (ValueError, AttributeError):
        return ""
    best = None
    for element in elements:
        tags = element.get("tags") or {}
        name = tags.get("name:pl") or tags.get("name")
        point = (element.get("lat"), element.get("lon")) if "lat" in element else (
            (element.get("center") or {}).get("lat"), (element.get("center") or {}).get("lon"))
        if not name or point[0] is None:
            continue
        kind = tags.get("natural") or tags.get("tourism") or ""
        score = (OSM_RANK.get(kind, 2), _distance(lat, lon, point[0], point[1]))
        if best is None or score < best[0]:
            best = (score, name)
    return best[1] if best else ""


class PlaceFinder:
    """Miejscowość i miejsce dla punktu. fetch(url, data=None) → bytes (w testach podmieniany).
    databases — lokalne bazy PRG (prg-*.sqlite); online=False — tylko bazy lokalne i pamięć podręczna."""

    def __init__(self, cache_path=None, databases=(), fetch=None, online=True, foreign=None):
        self.cache_path = Path(cache_path) if cache_path else None
        self.databases = list(databases)
        self.fetch = fetch or _fetch
        self.online = online
        self.foreign = foreign  # 19.0: foreign_data.ForeignData — miejscowości i miejsca poza Polską
        self.cache = {}
        self.errors = 0
        self.osm_failures = 0
        if self.cache_path and self.cache_path.is_file():
            try:
                self.cache = json.loads(self.cache_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.cache = {}

    MISS_DAYS = 30  # „nic tu nie ma” pamiętamy miesiąc, potem pytamy znowu

    def _cached(self, key):
        """(jest w pamięci, nazwa). Pusty wynik ma datę i po MISS_DAYS dniach jest pytany ponownie."""
        if key not in self.cache:
            return False, ""
        value = self.cache[key]
        if isinstance(value, str) and value.startswith("\x00"):
            try:
                age = (datetime.now() - datetime.strptime(value[1:], "%Y-%m-%d")).days
            except ValueError:
                age = self.MISS_DAYS
            return (age < self.MISS_DAYS or not self.online), ""
        if value == "":  # stary zapis pustego wyniku (sprzed 17.0 końcowej) — pytamy ponownie
            return not self.online, ""
        return True, value

    def _remember(self, key, name):
        if name:
            self.cache[key] = name
        elif self.online:
            self.cache[key] = "\x00" + datetime.now().strftime("%Y-%m-%d")

    @staticmethod
    def _key(kind, lat, lon):
        return f"{kind}:{lat:.3f},{lon:.3f}"

    def _prng(self, layer, lat, lon, meters):
        try:
            return parse_prng(self.fetch(prng_url(layer, lat, lon, meters, count=300)))
        except Exception:
            self.errors += 1
            return None

    def _abroad(self, lat, lon):
        if self.foreign is None:
            return ""
        import foreign_data
        try:
            return foreign_data.abroad(lat, lon)
        except Exception:
            return ""

    def _foreign_name(self, kind, code, lat, lon):
        """19.0: nazwa miejscowości („m”) albo miejsca („o”) za granicą, w pisowni z ustawień.
        Zwraca (nazwa, czy można zapamiętać brak nazwy)."""
        import foreign_data
        ready = False
        try:
            area = "miejscowosci" if kind == "m" else "nazwy"
            ready = (self.foreign.ensure_area(area, lat, lon, code) if self.online
                     else self.foreign.has_area(area, lat, lon))
        except Exception:
            self.errors += 1
        try:
            if kind == "m":
                return foreign_data.spell(*self.foreign.town(lat, lon)), ready
            found = self.foreign.places(lat, lon)
            return (foreign_data.spell(*found[0][:2]) if found else ""), ready
        except Exception:
            self.errors += 1
            return "", False

    def _foreign_key(self, kind, lat, lon):
        import foreign_data
        return self._key(f"z{foreign_data.spelling()}-{kind}", lat, lon)

    def town(self, lat, lon):
        code = self._abroad(lat, lon)
        if code:
            key = self._foreign_key("m", lat, lon)
            known, cached = self._cached(key)
            if known:
                return cached
            name, ready = self._foreign_name("m", code, lat, lon)
            if name or ready:
                self._remember(key, name)
            return name
        key = self._key("m", lat, lon)
        known, cached = self._cached(key)
        if known:
            return cached
        name = ""
        if self.databases:
            try:
                from address_lookup import prg_near
                near = prg_near(self.databases, lat, lon, 1500)
                if near:
                    name = min(near, key=lambda row: row[5])[0]
            except Exception:
                name = ""
        if not name and self.online:
            for meters in (3000, 8000):  # najpierw blisko, potem szerzej (góry, las)
                features = self._prng(TOWN_LAYER, lat, lon, meters)
                if features is None:
                    return ""
                name = best_town(features, lat, lon)
                if name:
                    break
        self._remember(key, name)
        return name

    def spot(self, lat, lon, osm=True):
        code = self._abroad(lat, lon)
        key = self._foreign_key("o", lat, lon) if code else self._key("o", lat, lon)
        known, cached = self._cached(key)
        if known:
            return cached
        if code:  # rejestr PRNG obejmuje tylko Polskę
            name, ready = self._foreign_name("o", code, lat, lon)
            failed = not ready
        if not code and not self.online:
            return ""
        if not code:
            found = self._prng(",".join(SPOT_LAYERS), lat, lon, 900)  # trzy warstwy w jednym zapytaniu
            features, failed = found or [], found is None
            name = best_spot(features, lat, lon)
        elif not self.online:
            if name:
                self._remember(key, name)
            return name
        if not name and osm and self.osm_failures < OSM_GIVE_UP:
            query = overpass_query(lat, lon).encode("utf-8")
            for url in OVERPASS_URLS:
                try:
                    name = parse_overpass(self.fetch(url, b"data=" + urllib.parse.quote(query).encode()), lat, lon)
                    failed = False
                    self.osm_failures = 0
                    break
                except Exception:
                    self.errors += 1
                    failed = True
            if failed:
                self.osm_failures += 1
        if failed and not name:
            return ""  # nie zapamiętujemy błędu sieci — następnym razem spróbujemy ponownie
        self._remember(key, name)
        return name

    def place(self, lat, lon):
        """(miejscowość, miejsce)."""
        if lat is None or lon is None:
            return "", ""
        return self.town(lat, lon), self.spot(lat, lon)

    def save(self):
        if self.cache_path:
            try:
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass
