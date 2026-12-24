# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.3: wyszukiwanie adresów do ręcznego wpisywania — podpowiedzi ulic i numerów oraz „adres w tym miejscu”.

Źródła: wczytana lista obiektów (najpierw, z ✔ i ID) i lokalne bazy PRG (bez internetu).
"""

import math
import sqlite3
from contextlib import closing
from pathlib import Path

from object_list import fold, number_variants, streets_match

NEARBY_RADIUS_M = 3000


def _distance(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin(math.radians(lat2 - lat1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1, math.sqrt(a)))


def prg_databases(folders):
    """Wszystkie lokalne bazy PRG (pliki prg-*.sqlite) z podanych folderów."""
    out = []
    for folder in folders:
        folder = Path(folder)
        if folder.is_file():
            out.append(folder)
        elif folder.is_dir():
            out.extend(sorted(folder.glob("prg-*.sqlite")))
    return out


def _spelling(database):
    """19.0: miejscowości z rejestrów zagranicznych w pisowni z ustawień (Kaunas albo Kowno)."""
    if Path(database).name.startswith("prg-"):
        return lambda city: city
    try:
        from foreign_data import is_foreign_file, respeller
    except ImportError:  # moduł dla innych programów nie zawiera danych zagranicznych
        return lambda city: city
    return respeller(database) if is_foreign_file(database) else lambda city: city


def prg_near(databases, lat, lon, radius_m=NEARBY_RADIUS_M):
    """Adresy PRG w promieniu (szybko — z indeksu lat/lon): [(miasto, ulica, numer, lat, lon, metry)]."""
    dlat = radius_m / 110000
    dlon = dlat / max(0.01, abs(math.cos(math.radians(lat))))
    out = []
    for database in databases:
        try:
            uri = Path(database).resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as db:
                rows = db.execute("SELECT city, street, number, lat, lon FROM addresses "
                                  "WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
                                  (lat - dlat, lat + dlat, lon - dlon, lon + dlon)).fetchall()
        except (OSError, sqlite3.Error):
            continue
        fix = _spelling(database)
        for city, street, number, a, b in rows:
            city = fix(city)
            meters = _distance(lat, lon, a, b)
            if meters <= radius_m:
                out.append((city, street, number, a, b, meters))
    return out


class AddressLookup:
    """Podpowiedzi dla pól Miejscowość / Ulica / Numer w okolicy zdjęcia."""

    def __init__(self, databases, objects=None):
        self.databases = list(databases)
        self.objects = objects
        self._cache = {}

    def _near(self, lat, lon):
        key = (round(lat, 3), round(lon, 3))
        if key not in self._cache:
            if len(self._cache) > 20:
                self._cache.clear()
            self._cache[key] = prg_near(self.databases, lat, lon)
        return self._cache[key]

    def _list_entries(self, city):
        if self.objects is None:
            return []
        return [entry for entry in self.objects.entries
                if not city or not entry["city"] or fold(entry["city"]) == fold(city)]

    def streets(self, city, gps=None):
        """Ulice: najpierw z listy obiektów (✔), potem z PRG w okolicy zdjęcia (najbliższe pierwsze)."""
        out, seen = [], set()
        for entry in self._list_entries(city):
            if entry["street"] and fold(entry["street"]) not in seen:
                seen.add(fold(entry["street"]))
                out.append((entry["street"], True))
        if gps:
            best = {}
            for c, street, _n, _a, _b, meters in self._near(*gps):
                if street and (not city or fold(c) == fold(city)):
                    best[street] = min(meters, best.get(street, meters))
            for street in sorted(best, key=best.get):
                if fold(street) not in seen and not any(streets_match(street, s) for s, on in out if on):
                    seen.add(fold(street))
                    out.append((street, False))
        return out

    def numbers(self, city, street, gps=None):
        """Numery ulicy: [(numer, metry albo None, ID z listy albo "")], numery z listy pierwsze."""
        out, seen = [], set()
        distances = {}
        if gps:
            for c, s, number, _a, _b, meters in self._near(*gps):
                if (not city or fold(c) == fold(city)) and streets_match(s, street):
                    distances[number.upper()] = min(meters, distances.get(number.upper(), meters))
        for entry in self._list_entries(city):
            if streets_match(entry["street"], street) and entry["number"] not in seen:
                seen.add(entry["number"])
                meters = distances.get(entry["number"])
                if meters is None and gps and entry["lat"] is not None:
                    meters = _distance(gps[0], gps[1], entry["lat"], entry["lon"])
                out.append((entry["number"], meters, entry["id"]))
        for number in sorted(distances, key=distances.get):
            if number not in seen and not (number_variants(number) & seen):
                seen.add(number)
                out.append((number, distances[number], ""))
        return out

    def at_point(self, lat, lon, radius_m=60):
        """„Adres w tym miejscu”: najbliższy budynek z listy (do 25 m) albo najbliższy punkt PRG.
        Zwraca (miasto, ulica, numer, metry, ID z listy albo "") albo None."""
        if self.objects is not None:
            near = self.objects.near(lat, lon, 25)
            if near:
                meters, entry = near[0]
                return entry["city"], entry["street"], entry["number"], meters, entry["id"]
        found = prg_near(self.databases, lat, lon, radius_m)
        if not found:
            return None
        city, street, number, _a, _b, meters = min(found, key=lambda item: item[5])
        entry = self.objects.match(city, street, number) if self.objects is not None else None
        return city, street, number, meters, entry["id"] if entry else ""
