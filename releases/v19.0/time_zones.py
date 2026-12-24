# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""19.0: strefa czasowa miejsca (cały świat, bez internetu) i jej przesunięcie danego dnia.

Kraj wg granic programu (nad wodą i na wybrzeżu: najbliższy), a w krajach z kilkoma strefami — miasto najbliższe
miejscu. Miasta i zmiany czasu: baza IANA z pakietu tzdata (domena publiczna)."""
import functools
import math
import re
from datetime import datetime
from importlib import resources
from zoneinfo import ZoneInfo

RINGS_KM = (1, 3, 6, 12, 25, 50, 100)
# duże miasta w krajach z kilkoma strefami (tabela IANA ma po jednym mieście na strefę)
MORE_CITIES = (
    ("US", "America/New_York", ((25.8, -80.2), (33.7, -84.4), (28.5, -81.4), (35.2, -80.8), (40.4, -80.0))),
    ("US", "America/Chicago", ((32.8, -96.8), (29.8, -95.4), (29.4, -98.5), (30.0, -90.1), (45.0, -93.3),
                               (39.1, -94.6), (35.5, -97.5), (36.2, -86.8), (41.3, -95.9), (33.5, -86.8))),
    ("US", "America/Denver", ((40.8, -111.9), (35.1, -106.6), (31.8, -106.5), (46.6, -112.0), (43.5, -110.8))),
    ("US", "America/Los_Angeles", ((47.6, -122.3), (45.5, -122.7), (36.2, -115.1), (37.8, -122.4), (32.7, -117.2))),
    ("CA", "America/Toronto", ((45.5, -73.6), (46.8, -71.2))),
    ("CA", "America/Edmonton", ((51.0, -114.1), (51.2, -115.6))),
)


@functools.lru_cache(maxsize=1)
def cities():
    """[(kod kraju, lat, lon, nazwa strefy)]."""
    text = (resources.files("tzdata") / "zoneinfo" / "zone.tab").read_text(encoding="utf-8")
    out = []
    for line in text.splitlines():
        if line.startswith("#") or "\t" not in line:
            continue
        code, place, name = line.split("\t")[:3]
        values = []
        for sign, digits in re.findall(r"([+-])(\d+)", place):
            degrees = len(digits) - (2 if len(digits) < 6 else 4)
            value = int(digits[:degrees]) + int(digits[degrees:degrees + 2]) / 60
            values.append(-value if sign == "-" else value)
        out.append((code, values[0], values[1], name))
    out += [(code, lat, lon, name) for code, name, places in MORE_CITIES for lat, lon in places]
    return out


def _km(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 12742 * math.asin(math.sqrt(min(1, h)))


@functools.lru_cache(maxsize=512)
def near_country(lat, lon):
    """Kod kraju miejsca; na wybrzeżu i nad wodą — najbliższego kraju do ok. 100 km, dalej ""."""
    from foreign_data import country_code
    code = country_code(lat, lon)
    if code:
        return code
    for km in RINGS_KM:
        found = []
        for step in range(16):
            angle = step * math.pi / 8
            code = country_code(lat + km / 111.2 * math.cos(angle),
                                lon + km / (111.2 * max(0.05, math.cos(math.radians(lat)))) * math.sin(angle))
            if code:
                found.append(code)
        if found:
            return max(found, key=found.count)
    return ""


@functools.lru_cache(maxsize=512)
def zone_name(lat, lon):
    """Nazwa strefy IANA, np. „Atlantic/Madeira”."""
    code = near_country(lat, lon)
    rows = [row for row in cities() if row[0] == code] or cities()
    return min(rows, key=lambda row: _km(lat, lon, row[1], row[2]))[3]


def offset_hours(lat, lon, when):
    """Przesunięcie od UTC (godziny) w danym miejscu i czasie; `when` bez strefy = czas miejscowy."""
    moment = when.replace(tzinfo=ZoneInfo(zone_name(round(lat, 3), round(lon, 3))))
    return moment.utcoffset().total_seconds() / 3600


def home_offset_hours(when):
    """Przesunięcie od UTC (godziny) zegara tego komputera."""
    return when.astimezone().utcoffset().total_seconds() / 3600


def noon(day):
    return datetime(day.year, day.month, day.day, 12)
