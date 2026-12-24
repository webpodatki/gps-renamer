# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.0: Overpass „po obszarach”.

Zamiast pytać serwer osobno o każdą lokalizację, program pobiera raz wszystkie adresy OSM
z kafelka ok. 1,1 × 1 km i dalej liczy lokalnie. Kafelki zostają na dysku (domyślnie 30 dni).
Przy błędach 502/503/504 używany jest zapasowy serwer, a przy 429 program sprawdza
/api/status i czeka tyle, ile każe serwer (jeśli to krótko)."""
import json
import math
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import quick_net

ENDPOINTS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass-api.de/api/interpreter",  # ponowienie (zapasowe serwery publiczne przestały działać)
)
CELL_LAT = 0.01      # ok. 1,1 km
CELL_LON = 0.015     # ok. 1 km na szerokości Polski
MARGIN_M = 210       # zapas na największy promień wyszukiwania (200 m)
AREA_TIMEOUT_S = 30
MAX_STATUS_WAIT_S = 20
MAX_AGE_S = 30 * 24 * 3600
REFERER = "https://github.com/webpodatki/gps-renamer"
FAILED_RETRY_S = 600   # po nieudanym pobraniu kafelka przez 10 min używamy zapytań punktowych
KEEP_TAGS = ("addr:housenumber", "addr:street", "addr:city", "addr:town", "addr:village", "addr:place")


def cell_of(lat, lon):
    return int(math.floor(lat / CELL_LAT)), int(math.floor(lon / CELL_LON))


def cells_for(lat, lon, radius_m):
    lat_margin = radius_m / 110000
    lon_margin = lat_margin / max(0.01, abs(math.cos(math.radians(lat))))
    south, west = cell_of(lat - lat_margin, lon - lon_margin)
    north, east = cell_of(lat + lat_margin, lon + lon_margin)
    return [(i, j) for i in range(south, north + 1) for j in range(west, east + 1)]


def cell_bbox(cell):
    i, j = cell
    lat_margin = MARGIN_M / 110000
    south, north = i * CELL_LAT, (i + 1) * CELL_LAT
    lon_margin = lat_margin / max(0.01, abs(math.cos(math.radians((south + north) / 2))))
    west, east = j * CELL_LON, (j + 1) * CELL_LON
    return (round(south - lat_margin, 6), round(west - lon_margin, 6),
            round(north + lat_margin, 6), round(east + lon_margin, 6))


def status_wait_seconds(text):
    """Z odpowiedzi /api/status: 0 gdy jest wolne miejsce, liczba sekund do zwolnienia albo None."""
    if re.search(r"\b[1-9]\d* slots? available now", text):
        return 0
    waits = [int(value) for value in re.findall(r"in (\d+) seconds", text)]
    return min(waits) if waits else None


class OverpassArea:
    def __init__(self, cache_dir, user_agent, endpoints=ENDPOINTS, opener=None, sleep=time.sleep):
        self.cache_dir = Path(cache_dir)
        self.user_agent = user_agent
        self.endpoints = tuple(endpoints)
        self.opener = opener or quick_net.urlopen
        self.sleep = sleep
        self.memory = {}
        self.locks = {}
        self.guard = threading.Lock()
        self.queries = 0
        self.failed = {}

    # --- pamięć podręczna -------------------------------------------------
    def _path(self, cell):
        return self.cache_dir / f"osm_{cell[0]}_{cell[1]}.json"

    def cached(self, cell):
        if cell in self.memory:
            return self.memory[cell]
        path = self._path(cell)
        try:
            if time.time() - path.stat().st_mtime <= MAX_AGE_S:
                elements = json.loads(path.read_text(encoding="utf-8"))
                self.memory[cell] = elements
                return elements
        except (OSError, ValueError):
            pass
        return None

    def recently_failed(self, lat, lon, radius_m):
        now = time.monotonic()
        return any(now - self.failed.get(cell, -1e9) < FAILED_RETRY_S for cell in cells_for(lat, lon, radius_m))

    def needs_fetch(self, lat, lon, radius_m):
        if self.recently_failed(lat, lon, radius_m):
            return False
        return any(self.cached(cell) is None for cell in cells_for(lat, lon, radius_m))

    def _store(self, cell, elements):
        self.memory[cell] = elements
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            temporary = self._path(cell).with_suffix(".tmp")
            temporary.write_text(json.dumps(elements, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self._path(cell))
        except OSError:
            pass

    # --- sieć ---------------------------------------------------------------
    def headers(self):
        # 12.0: Overpass odrzuca (406) zapytania bez opisowego User-Agent i bez Referer.
        return {"User-Agent": self.user_agent, "Referer": REFERER, "Accept": "*/*"}

    def _post(self, endpoint, query):
        data = urllib.parse.urlencode({"data": query}).encode()
        request = urllib.request.Request(endpoint, data=data, headers={
            **self.headers(), "Content-Type": "application/x-www-form-urlencoded"})
        with self.opener(request, timeout=AREA_TIMEOUT_S) as response:
            raw = response.read()
            status = getattr(response, "status", 200)
            content_type = response.headers.get("Content-Type", "") if getattr(response, "headers", None) else ""
        try:
            obj = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError):
            # 12.0: diagnostyka — co naprawdę przysłał serwer.
            snippet = " ".join(raw[:200].decode("utf-8", "replace").split())[:90]
            host = urllib.parse.urlsplit(endpoint).hostname
            raise ValueError(f"{host}: HTTP {status}, {content_type or 'brak typu'}: "
                             f"{snippet or 'pusta odpowiedź'}") from None
        if not isinstance(obj, dict) or not isinstance(obj.get("elements"), list):
            raise ValueError("Niepełna odpowiedź Overpass")
        if obj.get("remark") and "runtime error" in str(obj["remark"]).lower():
            raise ValueError(str(obj["remark"]))
        return obj["elements"]

    def _status_wait(self, endpoint):
        url = endpoint.rsplit("/", 1)[0] + "/status"
        request = urllib.request.Request(url, headers=self.headers())
        try:
            with self.opener(request, timeout=5) as response:
                return status_wait_seconds(response.read().decode("utf-8", "replace"))
        except Exception:
            return None

    def _fetch(self, cell):
        south, west, north, east = cell_bbox(cell)
        query = (f"[out:json][timeout:{AREA_TIMEOUT_S - 5}][bbox:{south},{west},{north},{east}];"
                 f'nwr["addr:housenumber"];out center tags;')
        last_error = None
        for endpoint in self.endpoints:
            for attempt in range(2):
                try:
                    self.queries += 1
                    return self._post(endpoint, query)
                except urllib.error.HTTPError as error:
                    last_error = error
                    if error.code == 429 and attempt == 0:
                        wait = self._status_wait(endpoint)
                        if wait is not None and wait <= MAX_STATUS_WAIT_S:
                            self.sleep(wait + 1)
                            continue
                    if error.code in (406, 429, 502, 503, 504):
                        break  # następny serwer
                    raise
                except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
                    last_error = error
                    break
        if isinstance(last_error, urllib.error.HTTPError):
            host = urllib.parse.urlsplit(last_error.url or "").hostname or "Overpass"
            raise RuntimeError(f"{host}: HTTP {last_error.code} {last_error.reason}") from last_error
        raise last_error or RuntimeError("Overpass niedostępny")

    @staticmethod
    def _slim(elements):
        slim = []
        for element in elements:
            tags = {key: value for key, value in (element.get("tags") or {}).items() if key in KEEP_TAGS}
            if not tags.get("addr:housenumber"):
                continue
            item = {"type": element.get("type"), "id": element.get("id"), "tags": tags}
            if "lat" in element and "lon" in element:
                item["lat"], item["lon"] = element["lat"], element["lon"]
            if element.get("center"):
                item["center"] = element["center"]
            slim.append(item)
        return slim

    def elements_for(self, lat, lon, radius_m):
        """Elementy OSM z adresem dla punktu i promienia; brakujące kafelki są pobierane."""
        found, seen = [], set()
        for cell in cells_for(lat, lon, radius_m):
            elements = self.cached(cell)
            if elements is None:
                with self.guard:
                    lock = self.locks.setdefault(cell, threading.Lock())
                with lock:
                    elements = self.cached(cell)
                    if elements is None:
                        try:
                            elements = self._slim(self._fetch(cell))
                        except Exception:
                            self.failed[cell] = time.monotonic()
                            raise
                        self.failed.pop(cell, None)
                        self._store(cell, elements)
            for element in elements:
                key = (element.get("type"), element.get("id"))
                if key not in seen:
                    seen.add(key)
                    found.append(element)
        return found
