# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.1: trasa GPX (z telefonu lub zegarka) — pozycja w chwili zrobienia zdjęcia.

Czas w GPX jest w UTC, a czas w EXIF zdjęcia jest lokalny. Punkty trasy zamieniamy na czas
lokalny komputera (z uwzględnieniem czasu letniego dla danej daty)."""
import math
import xml.etree.ElementTree as ET
from bisect import bisect_left
from datetime import datetime, timezone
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
        root = ET.parse(path).getroot()
        points = []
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

    def thinned(self, step_m=5):
        """Punkty trasy co ok. 5 m — do rysowania i do szukania pominiętych budynków."""
        out = []
        for point in self.points:
            if not out or _distance(out[-1][1], out[-1][2], point[1], point[2]) >= step_m:
                out.append(point)
        return out
