# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Rozpoznawanie kraju ze współrzędnych GPS (GPS Renamer, od wersji 12.0).

Granice państw: Natural Earth 1:50 mln (domena publiczna), uproszczone do ok. 100 m,
z polskimi nazwami. Przy granicy Polski pierwszeństwo mają dokładne granice województw z PRG.
"""

import gzip
import json
from pathlib import Path

HOME_COUNTRY = "Polska"
_DATA = None


def _load(path):
    global _DATA
    if _DATA is None:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            raw = json.load(stream)
        data = []
        for country in raw:
            for ring in country["r"]:
                xs = [point[0] for point in ring]
                ys = [point[1] for point in ring]
                box = (min(xs), min(ys), max(xs), max(ys))
                data.append((country["n"], country["iso"], box, ring,
                             (box[2] - box[0]) * (box[3] - box[1])))
        _DATA = data
    return _DATA


def _inside(lon, lat, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def country_at(lat, lon, borders_path, regions=None):
    """Polska nazwa kraju albo "" gdy nie wiadomo (np. morze)."""
    if regions is not None:
        try:
            if regions.near(lat, lon, 0):
                return HOME_COUNTRY
        except Exception:
            pass
    try:
        data = _load(borders_path)
    except (OSError, ValueError):
        return ""
    best = None
    for name, _iso, box, ring, area in data:
        if box[0] <= lon <= box[2] and box[1] <= lat <= box[3] and _inside(lon, lat, ring):
            if best is None or area < best[1]:
                best = (name, area)
    name = best[0] if best else ""
    # Uproszczona granica może „wyprowadzić” punkt z Polski; dokładne granice PRG mówią, że to już nie Polska.
    if regions is not None and name == HOME_COUNTRY:
        try:
            if not regions.near(lat, lon, 2000):
                return ""
        except Exception:
            pass
    return name


def default_borders_path():
    return Path(__file__).resolve().parent / "countries.json.gz"
