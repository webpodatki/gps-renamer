# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.1: trasa GPX (z telefonu lub zegarka) — pozycja w chwili zrobienia zdjęcia.

Czas w GPX jest w UTC, a czas w EXIF zdjęcia jest lokalny. Punkty trasy zamieniamy na czas
lokalny komputera (z uwzględnieniem czasu letniego dla danej daty)."""
import math
import xml.etree.ElementTree as ET
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from pathlib import Path

MAX_GAP_S = 120          # punkty trasy dalej niż 2 min od zdjęcia nie są używane
MAX_SPEED_MPS = 15
STILL_M = 15             # punkty przed i po zdjęciu bliżej niż 15 m — postój
MAX_STILL_S = 30 * 60    # postój uwzględniamy do 30 min       # przeskok szybszy niż ok. 54 km/h między punktami — przerwa w nagraniu


def _parse_time(text):
    text = (text or "").strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment


def _distance(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


class Track:
    def __init__(self, points, name=""):
        # points: lista (czas lokalny bez strefy, lat, lon) posortowana według czasu
        self.points = sorted(points)
        self.times = [p[0] for p in self.points]
        self.name = name

    @classmethod
    def from_file(cls, path, to_local=None):
        path = Path(path)
        if path.suffix.casefold() == ".fit":  # 14.0: trasa z zegarka w formacie FIT (Garmin, Coros, Suunto…)
            points = [(to_local(when) if to_local else when.astimezone().replace(tzinfo=None), lat, lon)
                      for when, lat, lon in read_fit_points(path)]
            if not points:
                raise ValueError("Plik FIT nie zawiera punktów trasy z czasem i pozycją.")
            return cls(points, path.stem)
        root = ET.parse(path).getroot()
        points = []
        if path.suffix.casefold() == ".tcx":  # 15.0: Garmin Training Center (TCX) — Trackpoint/Time/Position
            for element in root.iter():
                if element.tag.rsplit("}", 1)[-1] != "Trackpoint":
                    continue
                values = {child.tag.rsplit("}", 1)[-1]: child for child in element.iter()}
                try:
                    when = _parse_time(values["Time"].text)
                    lat, lon = float(values["LatitudeDegrees"].text), float(values["LongitudeDegrees"].text)
                except (KeyError, TypeError, ValueError):
                    continue
                if when is not None:
                    points.append((to_local(when) if to_local else when.astimezone().replace(tzinfo=None), lat, lon))
            if not points:
                raise ValueError("Plik TCX nie zawiera punktów trasy z czasem i pozycją.")
            return cls(points, path.stem)
        for element in root.iter():
            tag = element.tag.rsplit("}", 1)[-1]
            if tag not in ("trkpt", "rtept", "wpt"):
                continue
            when = None
            for child in element:
                if child.tag.rsplit("}", 1)[-1] == "time":
                    when = _parse_time(child.text)
            try:
                lat, lon = float(element.get("lat")), float(element.get("lon"))
            except (TypeError, ValueError):
                continue
            if when is None:
                continue
            local = to_local(when) if to_local else when.astimezone().replace(tzinfo=None)
            points.append((local, lat, lon))
        if not points:
            raise ValueError("Plik GPX nie zawiera punktów trasy z czasem.")
        return cls(points, path.stem)

    @classmethod
    def from_files(cls, paths, to_local=None):
        """12.1: kilka plików GPX naraz (np. dwa treningi w jednym dniu) — jedna wspólna trasa."""
        points, names, tracks = [], [], []
        for path in paths:
            track = cls.from_file(path, to_local)
            tracks.append(track)
            points.extend(track.points)
            names.append(track.name)
        merged = cls(points, names[0] if len(names) == 1 else f"{len(names)} pliki GPX")
        merged.files = [str(path) for path in paths]
        merged.parts = list(zip(merged.files, tracks))  # 15.2: każdy plik osobno (kolor śladu na mapie, warstwa QGIS)
        merged._length = sum(track.length_m() for track in tracks)
        return merged

    def summary(self):
        start, end = self.points[0][0], self.points[-1][0]
        span = f"{start:%Y-%m-%d %H:%M}–{end:%H:%M}" if start.date() == end.date() else \
            f"{start:%Y-%m-%d %H:%M} – {end:%Y-%m-%d %H:%M}"
        return f"{self.name}: {len(self.points)} punktów, {span}"

    def length_m(self):
        """12.4: długość trasy w metrach (przy kilku plikach — suma długości każdego pliku)."""
        if getattr(self, "_length", None) is None:
            self._length = sum(_distance(a[1], a[2], b[1], b[2]) for a, b in zip(self.points, self.points[1:]))
        return self._length

    def stats_text(self):
        """12.4: krótka statystyka pod blokiem trasy, np. „Trasy: 2 pliki · 14,2 km · 08:05–13:40”."""
        count = len(getattr(self, "files", None) or [1])
        if count == 1:
            head = "Trasa: 1 plik"
        else:
            last = count % 10
            word = "pliki" if 2 <= last <= 4 and not 12 <= count % 100 <= 14 else "plików"
            head = f"Trasy: {count} {word}"
        km = f"{self.length_m() / 1000:.1f}".replace(".", ",")
        start, end = self.points[0][0], self.points[-1][0]
        span = f"{start:%H:%M}–{end:%H:%M}" if start.date() == end.date() else \
            f"{start:%d.%m %H:%M} – {end:%d.%m %H:%M}"
        return f"{head} · {km} km · {span}"

    def position_at(self, moment):
        """Pozycja (lat, lon) w chwili zdjęcia albo None, gdy trasa nie obejmuje tej chwili."""
        if moment is None or not self.points:
            return None
        index = bisect_left(self.times, moment)
        before = self.points[index - 1] if index > 0 else None
        after = self.points[index] if index < len(self.points) else None
        if after and after[0] == moment:
            return after[1], after[2]
        if before and after:
            span = (after[0] - before[0]).total_seconds()
            gap = max((moment - before[0]).total_seconds(), (after[0] - moment).total_seconds())
            still = _distance(before[1], before[2], after[1], after[2]) <= STILL_M and span <= MAX_STILL_S
            # Na postoju (np. w budynku) aplikacje zapisują punkty rzadko — wtedy długa przerwa nie szkodzi.
            if span <= 0 or (gap > MAX_GAP_S and not still):
                return None
            if _distance(before[1], before[2], after[1], after[2]) / span > MAX_SPEED_MPS:
                return None
            share = (moment - before[0]).total_seconds() / span
            return (before[1] + (after[1] - before[1]) * share, before[2] + (after[2] - before[2]) * share)
        nearest = before or after
        if nearest and abs((moment - nearest[0]).total_seconds()) <= MAX_GAP_S / 4:
            return nearest[1], nearest[2]
        return None

    def stops(self, min_s=120, radius_m=25):
        """16.0: postoje — co najmniej min_s sekund w promieniu radius_m (zwykle budynek, słup, szafka).
        [{"start", "end", "lat", "lon", "minutes"}]."""
        out, index = [], 0
        points = self.points
        while index < len(points):
            first = points[index]
            last = index
            while last + 1 < len(points) and _distance(first[1], first[2], points[last + 1][1],
                                                         points[last + 1][2]) <= radius_m:
                last += 1
            span = (points[last][0] - first[0]).total_seconds()
            if span >= min_s:
                members = points[index:last + 1]
                out.append({"start": first[0], "end": points[last][0], "minutes": round(span / 60),
                            "lat": sum(p[1] for p in members) / len(members),
                            "lon": sum(p[2] for p in members) / len(members)})
                index = last + 1
            else:
                index += 1
        return out

    def gaps(self, min_s=180, min_m=50):
        """16.0: dziury w śladzie — brak punktów dłużej niż min_s, a pozycja przeskoczyła o ponad min_m
        (np. aplikacja zatrzymana albo brak GPS). [{"start", "end", "from", "to", "m"}]."""
        out = []
        for a, b in zip(self.points, self.points[1:]):
            span = (b[0] - a[0]).total_seconds()
            jump = _distance(a[1], a[2], b[1], b[2])
            if span >= min_s and jump >= min_m:
                out.append({"start": a[0], "end": b[0], "from": (a[1], a[2]), "to": (b[1], b[2]), "m": round(jump)})
        return out

    def position_shifted(self, moment, offset_s=0):
        """12.5: pozycja z trasy z poprawką zegara zegarka (offset_s — o ile zegarek spieszy się względem aparatu)."""
        if moment is None:
            return None
        return self.position_at(moment + timedelta(seconds=offset_s) if offset_s else moment)

    def clock_offset(self, samples, limit_s=180, step_s=5, min_samples=8):
        """12.5: różnica zegarów zegarka i telefonu. samples: [(czas zdjęcia, lat, lon)] — zdjęcia z dobrym GPS.
        Szuka przesunięcia (co step_s, do ±limit_s), przy którym pozycje z trasy najlepiej pokrywają się
        z pozycjami telefonu. Zwraca (przesunięcie s, mediana odległości m, liczba zdjęć) albo None,
        gdy danych jest za mało albo poprawa jest niewyraźna (wtedy zostaje 0)."""
        def median_distance(offset):
            distances = []
            for moment, lat, lon in samples:
                position = self.position_shifted(moment, offset)
                if position is not None:
                    distances.append(_distance(lat, lon, position[0], position[1]))
            if len(distances) < min_samples:
                return None, len(distances)
            distances.sort()
            return distances[len(distances) // 2], len(distances)

        base, count = median_distance(0)
        if base is None:
            return None
        best = (base, 0, count)
        for offset in range(-limit_s, limit_s + 1, step_s):
            if offset == 0:
                continue
            value, used = median_distance(offset)
            if value is not None and used >= max(min_samples, count // 2) and value < best[0]:
                best = (value, offset, used)
        # Przesunięcie przyjmujemy tylko, gdy wyraźnie poprawia zgodność (o 25% i co najmniej 3 m).
        if best[1] and best[0] <= base * 0.75 and base - best[0] >= 3:
            return best[1], best[0], best[2]
        return 0, base, count

    def thinned(self, step_m=5):
        """Punkty trasy co ok. 5 m — do rysowania i do szukania pominiętych budynków."""
        out = []
        for point in self.points:
            if not out or _distance(out[-1][1], out[-1][2], point[1], point[2]) >= step_m:
                out.append(point)
        return out


_TRKPT_TIME = None


FIT_EPOCH = datetime(1989, 12, 31, tzinfo=timezone.utc)
_FIT_INVALID = 0x7FFFFFFF


def read_fit_points(path, limit=None):
    """14.0: punkty trasy (czas UTC, lat, lon) z pliku FIT — komunikaty „record” (nr 20):
    pole 253 = czas, 0/1 = szerokość/długość w „semicircles”. Bez bibliotek zewnętrznych.
    limit — przerwij po tylu punktach (np. 1 = tylko czas początku trasy)."""
    data = Path(path).read_bytes()
    try:
        return _fit_points(data, limit)
    except (IndexError, __import__("struct").error) as exc:
        raise ValueError(f"Uszkodzony plik FIT: {exc}") from exc


def _fit_points(data, limit):
    import struct
    if len(data) < 14 or data[8:12] != b".FIT":
        raise ValueError("To nie jest plik FIT.")
    header = data[0]
    end = min(len(data), header + struct.unpack_from("<I", data, 4)[0])
    pos, definitions, points, last_time = header, {}, [], None
    scale = 180.0 / 2 ** 31
    while pos < end:
        record = data[pos]
        pos += 1
        if record & 0x80:  # skrócony nagłówek z przesunięciem czasu
            local, offset = (record >> 5) & 0x03, record & 0x1F
            if last_time is not None:
                last_time = last_time + ((offset - last_time) & 0x1F)
            definition = definitions.get(local)
            compressed_time = last_time
        elif record & 0x40:  # definicja komunikatu
            local = record & 0x0F
            endian = "<" if data[pos + 1] == 0 else ">"
            number, count = struct.unpack_from(endian + "H", data, pos + 2)[0], data[pos + 4]
            pos += 5
            fields = [(data[pos + 3 * i], data[pos + 3 * i + 1]) for i in range(count)]
            pos += 3 * count
            developer = 0
            if record & 0x20:
                dev_count = data[pos]
                pos += 1
                developer = sum(data[pos + 3 * i + 1] for i in range(dev_count))
                pos += 3 * dev_count
            definitions[local] = (number, endian, fields, developer)
            continue
        else:
            definition = definitions.get(record & 0x0F)
            compressed_time = None
        if definition is None:
            raise ValueError("Uszkodzony plik FIT (brak definicji komunikatu).")
        number, endian, fields, developer = definition
        values = {}
        for field, size in fields:
            if field in (253, 0, 1) and size == 4:
                values[field] = struct.unpack_from(endian + ("I" if field == 253 else "i"), data, pos)[0]
            pos += size
        pos += developer
        if 253 in values and values[253] != 0xFFFFFFFF:
            last_time = values[253]
        if number != 20:
            continue
        moment = values.get(253, compressed_time)
        lat, lon = values.get(0, _FIT_INVALID), values.get(1, _FIT_INVALID)
        if moment is None or _FIT_INVALID in (lat, lon) or -_FIT_INVALID - 1 in (lat, lon):
            continue
        points.append((FIT_EPOCH + timedelta(seconds=moment), lat * scale, lon * scale))
        if limit and len(points) >= limit:
            break
    return points


def first_time(path, limit=262144):
    """12.6: czas pierwszego punktu trasy (bez wczytywania całego pliku) albo None."""
    global _TRKPT_TIME
    if str(path).casefold().endswith(".fit"):
        try:
            points = read_fit_points(path, limit=1)
        except (OSError, ValueError, IndexError):
            return None
        return points[0][0] if points else None
    import re
    if str(path).casefold().endswith(".tcx"):
        try:
            track = Track.from_file(path)
        except (OSError, ValueError, ET.ParseError):
            return None
        return track.points[0][0].astimezone() if track.points else None
    if _TRKPT_TIME is None:
        _TRKPT_TIME = re.compile(rb"<(?:\w+:)?trkpt\b[^>]*>.*?<(?:\w+:)?time>([^<]+)</", re.S)
    try:
        with open(path, "rb") as stream:
            head = stream.read(limit)
    except OSError:
        return None
    match = _TRKPT_TIME.search(head)
    return _parse_time(match.group(1).decode("ascii", "ignore")) if match else None


def folder_tracks(folder, dates, margin_days=1):
    """12.6: pliki GPX z folderu tras, których dzień (czas lokalny) wypada w dniu zdjęć (± margines).
    Folder i jego podfoldery (jeden poziom)."""
    folder = Path(folder)
    if not folder.is_dir() or not dates:
        return []
    wanted = set()
    for day in dates:
        for shift in range(-margin_days, margin_days + 1):
            wanted.add(day + timedelta(days=shift))
    found = []
    candidates = [path for pattern in ("*", "*/*") for path in folder.glob(pattern)
                  if path.suffix.casefold() in TRACK_SUFFIXES]  # 14.0: także FIT, 15.0: TCX
    for path in sorted(set(candidates)):
        moment = first_time(path)
        if moment is not None and moment.astimezone().date() in wanted:
            found.append(str(path))
    return found


# --------------------------------------------------------------------------- 15.0: plan trasy
TRACK_SUFFIXES = (".gpx", ".fit", ".tcx")
PLAN_SUFFIXES = (".gpx", ".kml")


def read_plan(path):
    """15.0: „plan na jutro” — linie trasy i punkty z GPX (także bez czasu) albo KML (Google Earth, My Maps).
    Zwraca {"lines": [[(lat, lon), …], …], "points": [(lat, lon, nazwa), …], "name": nazwa pliku}."""
    path = Path(path)
    root = ET.parse(path).getroot()
    lines, points = [], []

    def tag(element):
        return element.tag.rsplit("}", 1)[-1]
    if path.suffix.casefold() == ".kml":
        for placemark in root.iter():
            if tag(placemark) != "Placemark":
                continue
            name = next((child.text or "" for child in placemark if tag(child) == "name"), "")
            for element in placemark.iter():
                if tag(element) != "coordinates" or not element.text:
                    continue
                coords = []
                for chunk in element.text.split():
                    values = chunk.split(",")
                    try:
                        coords.append((float(values[1]), float(values[0])))
                    except (IndexError, ValueError):
                        continue
                if len(coords) == 1:
                    points.append((*coords[0], name.strip()))
                elif coords:
                    lines.append(coords)
    else:
        for element in root.iter():
            kind = tag(element)
            if kind in ("trkseg", "rte"):
                coords = []
                for point in element:
                    if tag(point) in ("trkpt", "rtept"):
                        try:
                            coords.append((float(point.get("lat")), float(point.get("lon"))))
                        except (TypeError, ValueError):
                            continue
                if coords:
                    lines.append(coords)
            elif kind == "wpt":
                try:
                    name = next((child.text or "" for child in element if tag(child) == "name"), "")
                    points.append((float(element.get("lat")), float(element.get("lon")), name.strip()))
                except (TypeError, ValueError):
                    continue
    if not lines and not points:
        raise ValueError("Plik nie zawiera trasy ani punktów.")
    return {"lines": lines, "points": points, "name": path.stem}


def is_plan(path):
    """KML zawsze; GPX bez czasu w punktach (narysowany w aplikacji/na mapie) — to plan, nie zapis trasy."""
    path = Path(path)
    if path.suffix.casefold() == ".kml":
        return True
    if path.suffix.casefold() != ".gpx":
        return False
    try:
        Track.from_file(path)
    except ValueError:
        return True
    except (OSError, ET.ParseError):
        return False
    return False


# --------------------------------------------------------------------------- 15.2: kolory śladów i źródła tras
TRACK_PALETTE = ["#d9480f", "#e8590c", "#f59f00", "#2b8a3e", "#1c7ed6", "#5f3dc4",
                 "#c2255c", "#0c8599", "#2b2f36", "#868e96", "#74c0fc", "#ffd43b"]
SOURCE_COLORS = {"Strava": "#e8590c", "Garmin": "#1c7ed6", "zegarek": "#1c7ed6", "Coros": "#0c8599",
                 "Suunto": "#0c8599", "Polar": "#c2255c", "OsmAnd": "#2b8a3e", "Komoot": "#2b8a3e",
                 "Intervals": "#5f3dc4"}
_FALLBACK = ["#2b8a3e", "#5f3dc4", "#c2255c", "#0c8599", "#f59f00", "#1c7ed6", "#e8590c", "#2b2f36",
             "#74c0fc", "#d9480f", "#ffd43b", "#868e96"]  # kolejne trasy: kolory wyraźnie różne od siebie
_CREATORS = (("strava", "Strava"), ("garmin", "Garmin"), ("coros", "Coros"), ("suunto", "Suunto"),
             ("polar", "Polar"), ("osmand", "OsmAnd"), ("komoot", "Komoot"))


def track_source(path):
    """15.2: źródło trasy do listy tras i koloru domyślnego, np. „Strava”, „zegarek”, „Garmin”, „GPX”."""
    path = Path(path)
    suffix = path.suffix.casefold()
    if path.name.startswith(("Intervals - ", "Polar - ")):  # 16.1: pobrane z konta
        return path.name.split(" - ", 1)[0]
    if suffix == ".fit":
        return "zegarek"
    try:
        with open(path, "rb") as handle:
            head = handle.read(4096).decode("utf-8", "ignore").casefold()
    except OSError:
        head = ""
    for key, name in _CREATORS:
        if key in head:
            return name
    return "Garmin" if suffix == ".tcx" else "GPX"


def default_styles(paths, saved=None):
    """15.2: {ścieżka: {"color": "#rrggbb", "dash": bool}} — zapisane kolory, a dla nowych tras kolor wg źródła
    (Strava pomarańczowa, zegarek niebieski…); kolejne trasy z tego samego źródła dostają następne kolory palety."""
    saved = saved or {}
    out, used = {}, set()
    for path in paths:
        style = saved.get(str(path))
        if style and style.get("color"):
            out[str(path)] = {"color": style["color"], "dash": bool(style.get("dash"))}
            used.add(style["color"])
    for path in paths:
        if str(path) in out:
            continue
        color = SOURCE_COLORS.get(track_source(path))
        if color is None or color in used:
            color = next((c for c in _FALLBACK if c not in used), TRACK_PALETTE[len(used) % len(TRACK_PALETTE)])
        used.add(color)
        out[str(path)] = {"color": color, "dash": False}
    return out


def track_files(folder):
    """15.2: wszystkie pliki tras z folderu kolekcji (folder i jeden poziom podfolderów)."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted({str(path) for pattern in ("*", "*/*") for path in folder.glob(pattern)
                   if path.suffix.casefold() in TRACK_SUFFIXES})
