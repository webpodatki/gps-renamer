# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Kierunek zdjęcia, nachylenie i świeżość pozycji GPS (GPS Renamer 12).

Moduł nie zmienia zdjęć. Działa tylko na danych odczytanych z EXIF i na współrzędnych
kandydatów adresowych (PRG/Overpass mają pola ``lat`` i ``lon``).
"""

import math
import re
from datetime import datetime, timedelta

# Kierunek z kompasu telefonu (GPSImgDirectionRef = "M") jest magnetyczny.
# Deklinacja w Polsce rośnie z zachodu na wschód: ok. 5,5° (Szczecin) do 7,5° (Białystok).
# Przybliżenie liniowe — błąd kilku dziesiątych stopnia jest pomijalny wobec błędu kompasu (10–20°).
def magnetic_declination_pl(lon):
    return 5.5 + (lon - 14.5) * 0.235


def true_direction(camera, gps):
    """Kierunek zdjęcia względem północy geograficznej albo None."""
    value = camera.get("direction_deg")
    if value is None or not gps:
        return None
    if str(camera.get("direction_ref", "T")).upper().startswith("M"):
        value += magnetic_declination_pl(gps[1])
    return value % 360


def bearing(lat1, lon1, lat2, lon2):
    """Namiar (0–360°, 0 = północ) z punktu 1 do punktu 2."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(x, y)) % 360


def angle_difference(a, b):
    return abs((a - b + 540) % 360 - 180)


def view_tolerance(distance_m):
    """Bliski budynek zajmuje szeroki kąt w kadrze, dlatego tolerancja rośnie przy małej odległości."""
    return max(35.0, math.degrees(math.atan2(8.0, max(distance_m, 0.5))))


BEHIND_ANGLE = 90.0


def classify_candidates(gps, direction, candidates):
    """Zwraca listę (kandydat, odległość, różnica kątowa, stan) dla kandydatów ze współrzędnymi.

    stan: "view" – w kierunku zdjęcia, "side" – poza kierunkiem, "behind" – za aparatem.
    """
    output = []
    for candidate in candidates:
        try:
            lat, lon = float(candidate["lat"]), float(candidate["lon"])
            meters = float(candidate["distance_m"])
        except (KeyError, TypeError, ValueError):
            continue
        diff = angle_difference(bearing(gps[0], gps[1], lat, lon), direction)
        state = ("view" if diff <= view_tolerance(meters) else
                 "behind" if diff > BEHIND_ANGLE else "side")
        output.append((candidate, meters, diff, state))
    return output


def candidate_label(candidate):
    street = str(candidate.get("street") or "").strip()
    number = str(candidate.get("number") or "").strip()
    return " ".join(part for part in (street, number) if part) or str(candidate.get("city") or "")


def same_address(candidate, parts, key_function):
    return key_function((candidate.get("city"), candidate.get("street"), candidate.get("number"))) == \
        key_function(parts)


def apply_direction(source, camera, gps, number_limit, key_function):
    """Ocena kierunku dla jednego zdjęcia.

    Zwraca słownik z polami do raportu. Może jedynie obniżyć pewność propozycji w ``source``
    (reguła ostrożności): pełny adres przechodzi do weryfikacji, gdy aparat jest skierowany na inny
    budynek w granicy limitu numeru, a proponowany adres nie leży w kierunku zdjęcia.
    """
    info = {"direction": None, "in_view": "", "agreement": "BRAK DANYCH"}
    direction = true_direction(camera, gps)
    if direction is None:
        return info
    info["direction"] = direction
    rows = classify_candidates(gps, direction, source.get("candidates", []))
    if not rows:
        return info
    in_view = sorted((row for row in rows if row[3] == "view"), key=lambda row: row[1])
    if in_view:
        info["in_view"] = candidate_label(in_view[0][0])
    if source.get("shadow_kind") != "full":
        info["agreement"] = "TAK" if in_view else "NIE"
        return info
    parts = source.get("shadow_parts", ("", "", ""))
    proposed = next((row for row in rows if same_address(row[0], parts, key_function)), None)
    if proposed is None:
        return info
    if proposed[3] == "view":
        info["agreement"] = "TAK"
        return info
    info["agreement"] = "NIE"
    rival = next((row for row in in_view if row[1] <= number_limit
                  and not same_address(row[0], parts, key_function)), None)
    if rival is not None:
        city, street, _ = parts
        side = "za aparatem" if proposed[3] == "behind" else "poza kierunkiem zdjęcia"
        source.update(shadow_kind="street" if street else "review",
                      shadow_parts=(city, street, "") if street else ("", "", ""),
                      review_reason=(f"Aparat skierowany na {candidate_label(rival[0])}; "
                                     f"proponowany adres jest {side}"))
        info["agreement"] = "NIE — do weryfikacji"
    return info


_POSE = re.compile(r"(Yaw|Pitch|Roll)\s*:\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE)


def parse_pose(text):
    """Odczyt komentarza Open Camera, np. 'Yaw:75.8,Pitch:5.5,Roll:-4.4'."""
    if isinstance(text, bytes):
        text = text.decode("ascii", "ignore")
    return {name.casefold(): float(value) for name, value in _POSE.findall(str(text or ""))}


def gps_fix_age_seconds(photo_time, gps_date, gps_time):
    """Ile sekund przed zdjęciem zmierzono pozycję GPS.

    Czas GPS jest w UTC, a czas zdjęcia lokalny. Bez znanej strefy porównujemy minuty i sekundy
    (strefy czasowe w Polsce różnią się o pełne godziny), więc wynik jest wiarygodny do ±30 min.
    """
    if photo_time is None or not gps_time:
        return None
    try:
        h, m, s = (float(value) for value in gps_time)
        base = datetime.strptime(str(gps_date), "%Y:%m:%d") if gps_date else photo_time.replace(
            hour=0, minute=0, second=0, microsecond=0)
        fix = base + timedelta(hours=h, minutes=m, seconds=s)
    except (TypeError, ValueError):
        return None
    diff = (photo_time - fix).total_seconds()
    diff = (diff + 1800) % 3600 - 1800
    return round(diff)


def direction_candidates(source, gps, direction, key_function, max_m=60):
    """Nowa lista kandydatów z polem „kierunek” (view/side/behind).

    Dokłada adresy spoza promienia propozycji (do ``max_m``), jeśli aparat był na nie skierowany,
    żeby można je było wybrać ręcznie. Nie zmienia pewności i nie zmienia danych źródłowych.
    """
    out, seen = [], set()
    for item in source.get("candidates", []):
        flagged = dict(item)
        try:
            meters = float(item.get("distance_m") or 0)
            diff = angle_difference(bearing(gps[0], gps[1], float(item["lat"]), float(item["lon"])), direction)
            flagged["kierunek"] = "view" if diff <= view_tolerance(meters) else ("behind" if diff > BEHIND_ANGLE else "side")
        except (KeyError, TypeError, ValueError):
            pass
        out.append(flagged)
        seen.add(key_function((item.get("city"), item.get("street"), item.get("number"))))
    for item in source.get("pool", []):
        key = key_function((item.get("city"), item.get("street"), item.get("number")))
        if key in seen or float(item.get("distance_m") or 0) > max_m:
            continue
        rows = classify_candidates(gps, direction, [item])
        if rows and rows[0][3] == "view":
            out.append(dict(item, kierunek="view", poza_promieniem=True))
            seen.add(key)
    return out


# --- 12.0: zamrożona pozycja GPS -------------------------------------------------------------
FROZEN_MIN_SPAN_S = 120
NEIGHBOUR_WINDOW_S = 15 * 60


def frozen_gps(items):
    """items: lista (klucz, czas: datetime|None, gps: (lat, lon)|None, aparat: str).
    Zwraca {klucz: (początek, koniec, liczba)} dla zdjęć z identyczną pozycją przy odstępie ≥ 2 min.
    Prawdziwy pomiar GPS zawsze trochę „drży”, więc identyczne współrzędne przez kilka minut
    oznaczają, że telefon wpisywał ostatnią zapamiętaną pozycję (np. w budynku)."""
    same = {}
    for key, when, gps, camera in items:
        if gps and when:
            same.setdefault((camera, round(gps[0], 7), round(gps[1], 7)), []).append((when, key))
    frozen = {}
    for entries in same.values():
        if len(entries) < 2:
            continue
        entries.sort()
        start, end = entries[0][0], entries[-1][0]
        if (end - start).total_seconds() >= FROZEN_MIN_SPAN_S:
            for _, key in entries:
                frozen[key] = (start, end, len(entries))
    return frozen


def neighbour_before(items, frozen, key):
    """Ostatnie zdjęcie tego samego aparatu z „żywą” pozycją, zrobione do 15 min przed zamrożeniem."""
    info = {k: (when, gps, camera) for k, when, gps, camera in items}
    when0, gps0, camera0 = info[key]
    start = frozen[key][0]
    best = None
    for other, (when, gps, camera) in info.items():
        if (other in frozen or not gps or not when or camera != camera0
                or not (0 < (start - when).total_seconds() <= NEIGHBOUR_WINDOW_S)):
            continue
        if best is None or when > info[best][0]:
            best = other
    return best


def neighbour_after(items, frozen, key):
    """Pierwsze zdjęcie tego samego aparatu z „żywą” pozycją, zrobione do 15 min po zamrożeniu."""
    info = {k: (when, gps, camera) for k, when, gps, camera in items}
    _, _, camera0 = info[key]
    end = frozen[key][1]
    best = None
    for other, (when, gps, camera) in info.items():
        if (other in frozen or not gps or not when or camera != camera0
                or not (0 < (when - end).total_seconds() <= NEIGHBOUR_WINDOW_S)):
            continue
        if best is None or when < info[best][0]:
            best = other
    return best
