# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Deterministic address evaluation (GPS Renamer; rules introduced in 10.0.3)."""

import math
import re
import unicodedata


def address_key(parts):
    normalized = [unicodedata.normalize("NFC", str(part or "")).casefold() for part in parts]
    normalized[1] = re.sub(r"^ul\.?\s+", "", normalized[1].strip())
    return tuple(" ".join(part.split()) for part in normalized)


def covers(record, radius):
    return (record.get("status") in {"ok_empty", "ok_candidates"}
            and not record.get("truncated")
            and (record.get("checked_radius_m") or 0) >= radius
            and record.get("coverage_known", False))


NUMBER_LIMIT_M = 18


def evaluate(sources, radius, *, online=False, osm_error=False, number_limit=NUMBER_LIMIT_M):
    ranked = {}
    source_choices = {"prg": [], "osm": []}
    for source, record in sources.items():
        family = "osm" if source in {"overpass", "nominatim"} else source
        for candidate in record.get("candidates", ()):
            try:
                meters = float(candidate["distance_m"])
            except (TypeError, ValueError, KeyError):
                continue
            parts = tuple(str(candidate.get(field) or "").strip() for field in ("city", "street", "number"))
            if not parts[0] or not parts[2] or not math.isfinite(meters) or meters < 0:
                continue
            key = address_key(parts)
            geometry = candidate.get("geometry", "point")
            if family in source_choices and geometry == "point":
                source_choices[family].append((meters, key))
            entry = (meters, key, parts, source, geometry, candidate)
            # Use point distances when both a point and a building centre represent one address.
            if key not in ranked or (geometry != "point", meters, source) < (
                    ranked[key][4] != "point", ranked[key][0], ranked[key][3]):
                ranked[key] = entry

    ordered = sorted(ranked.values(), key=lambda item: (item[0], item[1]))
    candidates = [{**item[5], "provider": item[3]} for item in ordered if item[0] <= radius]
    place = sources.get("nominatim", {}).get("place_name", "")
    result = {"parts": ("", "", ""), "shadow_parts": ("", "", ""), "confidence": "BRAK",
              "shadow_kind": "review", "street_confidence": "BRAK", "source": "",
              "distance_m": "", "candidates": candidates, "place_name": place}
    if not candidates:
        result["review_reason"] = "Brak propozycji w promieniu wyszukiwania"
        return result
    lead = ordered[0]
    d1, key, parts, source, geometry, _ = lead
    result.update(source=source, distance_m=d1)

    if source == "legacy" or geometry != "point":
        result["review_reason"] = "Najbliższy kandydat bez porównywalnego punktu adresowego"
        return result
    street_competitor = next((entry for entry in ordered if entry[1][:2] != key[:2]), None)
    if street_competitor and street_competitor[0] < d1 + 8:
        result["review_reason"] = "Konkurencyjna ulica w odległości różniącej się o mniej niż 8 m"
        return result
    if d1 > min(30, radius) or not any(covers(record, d1 + 8) for record in sources.values()):
        result["review_reason"] = "Ulica bez potwierdzonego zasięgu konkurencji"
        return result
    if parts[1]:
        result.update(shadow_parts=(*parts[:2], ""), shadow_kind="street", street_confidence="WYSOKA")
    result["review_reason"] = "Numer wymaga potwierdzenia"
    if d1 > min(radius, number_limit):
        return result
    coverage = max(d1 + 8, 1.5 * d1)
    if not any(covers(record, coverage) for record in sources.values()):
        result["review_reason"] = "Niepełny zasięg sprawdzenia numeru"
        return result
    runner = next((entry for entry in ordered[1:] if entry[1][:2] == key[:2]), None)
    if runner and runner[0] < coverage:
        result["review_reason"] = "Mała przewaga nad konkurencyjnym numerem"
        return result
    prg = sorted(source_choices["prg"])
    osm = sorted(source_choices["osm"])
    if prg and osm and prg[0][1] != osm[0][1] and max(prg[0][0], osm[0][0]) <= d1 + 8:
        result["review_reason"] = "Bliski konflikt PRG–OSM"
        return result
    prg_support = any(choice[1] == key and choice[0] <= min(radius, number_limit) for choice in prg)
    osm_support = any(choice[1] == key and choice[0] <= min(radius, number_limit) for choice in osm)
    if not prg_support:
        result["review_reason"] = "Numer tylko z OSM — do potwierdzenia"
    elif not covers(sources.get("prg", {}), coverage) and not osm_support:
        result["review_reason"] = "Tylko PRG — brak potwierdzonego pokrycia obszaru"
    else:
        result.update(shadow_parts=parts, shadow_kind="full", review_reason="",
                      source=("PRG + OSM" if osm_support else
                              "Tylko PRG — OSM niedostępne" if online and osm_error else "Tylko PRG"))
    return result
