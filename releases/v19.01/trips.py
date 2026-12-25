# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: tryb Wycieczki — rdzeń bez Qt (lista wycieczek, zdjęcia z folderów, ustawianie zdjęć na trasie,
przesuwanie po trasie, ulubione, nazwy plików „Data - Miejscowość - Miejsce - 001”, cofanie zmian nazw,
eksport KML/GPX i opis wycieczki do Intervals.icu).

Wycieczka to słownik zapisany w pliku %APPDATA%\\GPS_Renamer\\wycieczki.json:
    id, name, start, end (ISO), km, lines [[(lat, lon), …]], tracks [ścieżki plików tras], source, kind,
    from_photos (wycieczka ze zdjęć, bez śladu), photos [ścieżki], favorites [ścieżki], offsets {aparat: s},
    photo_offsets {ścieżka: s}, renamed [[stara, nowa], …] (do „Cofnij”), place (miejsce do nazwy wycieczki).
"""
import hashlib
import json
import math
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

PHOTO_SUFFIXES = (".jpg", ".jpeg")
CLOUD_ONLY = 0x00400000 | 0x00040000 | 0x00001000  # RECALL_ON_DATA_ACCESS, RECALL_ON_OPEN, OFFLINE (Windows)
MARGIN = timedelta(hours=2)          # zdjęcia z czasu wycieczki ±2 h
SEP = " - "
DAYS = ("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz.")
MONTHS = ("sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru")


def config_dir():
    appdata = os.environ.get("APPDATA")
    return (Path(appdata) if appdata else Path.home() / "AppData" / "Roaming") / "GPS_Renamer"


def _distance(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin(math.radians(lat2 - lat1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1, math.sqrt(a)))


def _iso(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S") if moment else ""


def _dt(text):
    try:
        return datetime.fromisoformat(text) if text else None
    except (TypeError, ValueError):
        return None


def fold(text):
    import unicodedata
    text = unicodedata.normalize("NFKD", str(text or "").replace("ł", "l").replace("Ł", "L"))
    return "".join(c for c in text if not unicodedata.combining(c)).casefold().strip()


def _clean(value):
    return re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|]+', "-", str(value or ""))).strip(" .-")


def day_text(moment):
    """„niedz. 14 sie 2026”."""
    return f"{DAYS[moment.weekday()]} {moment.day} {MONTHS[moment.month - 1]} {moment.year}" if moment else ""


# --------------------------------------------------------------------------- zdjęcia
def _ratio(value):
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        try:
            return value[0] / value[1]
        except (TypeError, IndexError, ZeroDivisionError):
            return None


def _dms(values, ref):
    try:
        degrees = sum(_ratio(part) / factor for part, factor in zip(values, (1, 60, 3600)))
    except TypeError:
        return None
    return -degrees if str(ref).upper() in ("S", "W") else degrees


def camera_name(make, model):
    """„Canon EOS R6”, „Pixel 8” — bez powtórzonej marki."""
    make, model = " ".join(str(make or "").split()), " ".join(str(model or "").split())
    if not model:
        return make
    return model if not make or fold(model).startswith(fold(make.split()[0])) else f"{make.split()[0]} {model}"


def read_photo_meta(path):
    """{time, lat, lon, camera} z EXIF (Pillow). Brak danych → None / ""."""
    from PIL import Image
    out = {"time": None, "lat": None, "lon": None, "camera": ""}
    with Image.open(path) as image:
        exif = image.getexif()
        if not exif:
            return out
        sub = exif.get_ifd(0x8769) or {}
        gps = exif.get_ifd(0x8825) or {}
        stamp = sub.get(36867) or exif.get(306)
        out["camera"] = camera_name(exif.get(271), exif.get(272))
    if stamp:
        try:
            out["time"] = datetime.strptime(str(stamp).strip()[:19], "%Y:%m:%d %H:%M:%S")
        except ValueError:
            pass
    if 2 in gps and 4 in gps:
        lat, lon = _dms(gps[2], gps.get(1, "N")), _dms(gps[4], gps.get(3, "E"))
        if lat is not None and lon is not None and (abs(lat) > 1e-6 or abs(lon) > 1e-6):
            out["lat"], out["lon"] = lat, lon
    return out


class PhotoIndex:
    """17.0: spis zdjęć z folderów wskazanych w ustawieniach (data, GPS, aparat). Plik podręczny JSON:
    ścieżka → dane; ponownie czytane są tylko pliki nowe albo zmienione (rozmiar, data zmiany)."""

    def __init__(self, path=None):
        self.path = Path(path) if path else config_dir() / "indeks_zdjec.json"
        self.data = {}
        self.skipped = 0  # HEIC/HEIF (iPhone) — 17.0 czyta tylko JPG
        self.cloud = 0  # pliki tylko w chmurze (OneDrive „na żądanie”) — pomijane
        self._scanning, self._moved = False, []
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    @staticmethod
    def _stamp(stat):
        return f"{stat.st_size}:{int(stat.st_mtime)}"

    def scan(self, folders, progress=None, cancelled=lambda: False):
        """Przegląda foldery (z podfolderami). Zwraca liczbę nowych/zmienionych zdjęć.
        Pracuje na kopii spisu (okno może w tym czasie czytać self.data) i podmienia go na końcu."""
        self._scanning, self._moved = True, []
        try:
            data, changed = self._scan(dict(self.data), folders, progress, cancelled)
        finally:
            self._scanning = False
        moved = [(new, data.pop(old, None)) for old, new in self._moved]  # zmiany nazw w trakcie przeglądu
        for new, item in moved:
            if item:
                data[new] = item
        self.data = data
        return changed

    def _scan(self, data, folders, progress, cancelled):
        changed, seen, skipped, cloud = 0, set(), 0, 0
        roots = [Path(folder) for folder in folders if folder and Path(folder).is_dir()]
        for root in roots:
            for folder, _dirs, files in os.walk(root):
                for name in files:
                    if cancelled():
                        self.skipped, self.cloud = skipped, cloud
                        return data, changed
                    suffix = Path(name).suffix.casefold()
                    if suffix not in PHOTO_SUFFIXES:
                        skipped += suffix in (".heic", ".heif")
                        continue
                    path = os.path.join(folder, name)
                    seen.add(path)
                    try:
                        stat = os.stat(path)
                    except OSError:
                        continue
                    if getattr(stat, "st_file_attributes", 0) & CLOUD_ONLY:
                        cloud += 1  # OneDrive/Dysk Google „tylko w chmurze” — czytanie pobrałoby plik z internetu
                        continue  # (wpis sprzed wysłania do chmury zostaje w spisie)
                    stamp = self._stamp(stat)
                    entry = data.get(path)
                    if entry and entry.get("stamp") == stamp:
                        continue
                    try:
                        meta = read_photo_meta(path)
                    except Exception:
                        meta = {"time": None, "lat": None, "lon": None, "camera": ""}
                    data[path] = {"stamp": stamp, "time": _iso(meta["time"]), "lat": meta["lat"],
                                       "lon": meta["lon"], "camera": meta["camera"]}
                    changed += 1
                    if progress and changed % 50 == 0:
                        progress(changed)
        for path in [p for p in data if p not in seen and any(_inside(p, root) for root in roots)]:
            del data[path]
        self.skipped, self.cloud = skipped, cloud
        return data, changed

    def entry(self, path):
        item = self.data.get(str(path))
        return dict(item, path=str(path)) if item else None

    def between(self, start, end, margin=MARGIN):
        low, high = start - margin, end + margin
        out = []
        for path, item in self.data.items():
            when = _dt(item.get("time"))
            if when and low <= when <= high:
                out.append(dict(item, path=path))
        out.sort(key=lambda item: item["time"])
        return out

    def gps_days(self):
        """{„2026-08-14”: [zdjęcia z GPS z tego dnia]} — do „wycieczek ze zdjęć”."""
        days = {}
        for path, item in self.data.items():
            if item.get("time") and item.get("lat") is not None:
                days.setdefault(item["time"][:10], []).append(dict(item, path=path))
        for items in days.values():
            items.sort(key=lambda item: item["time"])
        return days

    def forget(self, path):
        self.data.pop(str(path), None)

    def rename_many(self, pairs):
        """Kilka zmian naraz (także zamiana A ↔ B): najpierw zdejmujemy wszystkie stare wpisy, potem wstawiamy."""
        items = [(str(new), self.data.pop(str(old), None)) for old, new in pairs]
        if self._scanning:
            self._moved.extend((str(old), str(new)) for old, new in pairs)
        for new, item in items:
            if item:
                try:
                    item["stamp"] = self._stamp(os.stat(new))
                except OSError:
                    pass
                self.data[new] = item

    def rename(self, old, new):
        if self._scanning:
            self._moved.append((str(old), str(new)))
        item = self.data.pop(str(old), None)
        if item:
            try:
                item["stamp"] = self._stamp(os.stat(new))
            except OSError:
                pass
            self.data[str(new)] = item

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass


def _inside(path, root):
    try:
        Path(path).relative_to(root)
        return True
    except ValueError:
        return False


def photo_entry(path, index=None):
    """Dane zdjęcia z indeksu albo prosto z pliku."""
    item = index.entry(path) if index else None
    if item:
        return item
    try:
        meta = read_photo_meta(path)
    except Exception:
        meta = {"time": None, "lat": None, "lon": None, "camera": ""}
    return {"path": str(path), "time": _iso(meta["time"]), "lat": meta["lat"], "lon": meta["lon"],
            "camera": meta["camera"]}


# --------------------------------------------------------------------------- wycieczki
def trip_id(seed):
    return hashlib.sha1(str(seed).encode("utf-8")).hexdigest()[:12]


def _empty(**values):
    trip = {"id": "", "name": "", "start": "", "end": "", "km": 0.0, "lines": [], "tracks": [], "source": "",
            "kind": "", "from_photos": False, "photos": [], "favorites": [], "offsets": {}, "photo_offsets": {},
            "renamed": [], "place": "", "named": False}
    trip.update(values)
    return trip


def line_km(line):
    return sum(_distance(a[0], a[1], b[0], b[1]) for a, b in zip(line, line[1:])) / 1000


def trip_from_tracks(paths):
    """Wycieczka z jednego albo kilku plików tras (GPX, FIT, TCX) — np. dwa treningi jednego dnia."""
    from gpx_track import Track, track_source
    from qt_history import describe
    paths = [str(p) for p in paths]
    tracks = [Track.from_file(path) for path in paths]
    lines = [[(round(lat, 5), round(lon, 5)) for _t, lat, lon in track.thinned(15)] for track in tracks]
    start = min(track.points[0][0] for track in tracks)
    end = max(track.points[-1][0] for track in tracks)
    kind, name = describe(paths[0])
    return _empty(id=trip_id("|".join(sorted(paths))), title=name, start=_iso(start), end=_iso(end),
                  km=round(sum(track.length_m() for track in tracks) / 1000, 2), lines=lines, tracks=paths,
                  source=track_source(paths[0]), kind=kind)


def trip_from_photos(entries):
    """17.0: „wycieczka ze zdjęć” (bez zegarka) — kolejność zdjęć z GPS z jednego dnia jako linia przerywana."""
    entries = sorted((e for e in entries if e.get("time")), key=lambda e: e["time"])
    if not entries:
        raise ValueError("Brak zdjęć z datą.")
    line = [(round(e["lat"], 5), round(e["lon"], 5)) for e in entries if e.get("lat") is not None]
    return _empty(id=trip_id("zdjecia|" + entries[0]["time"][:10]),
                  start=entries[0]["time"], end=entries[-1]["time"], km=round(line_km(line), 2),
                  lines=[line] if line else [], source="zdjęcia", kind="zdjęcia", from_photos=True,
                  photos=[e["path"] for e in entries])


def merge_trips(trips, camera_of=None):
    """17.0: wycieczka wielodniowa — kilka tras/dni w jedną. camera_of(ścieżka) → aparat: wtedy poprawka zegara
    z jednego dnia nie przechodzi na inne dni (różnica trafia do poprawek pojedynczych zdjęć)."""
    trips = sorted(trips, key=lambda t: t["start"])
    first = trips[0]
    merged = _empty(id=trip_id("+".join(t["id"] for t in trips)), title=first.get("title", ""),
                    start=first["start"], end=max(t["end"] for t in trips), source=first["source"],
                    kind=first["kind"], from_photos=all(t.get("from_photos") for t in trips),
                    place=first.get("place", ""))
    for trip in trips:
        merged["km"] = round(merged["km"] + float(trip.get("km") or 0), 2)
        merged["lines"] += trip.get("lines") or []
        for key in ("tracks", "photos", "favorites"):
            merged[key] += [p for p in trip.get(key) or [] if p not in merged[key]]
        merged["photo_offsets"].update(trip.get("photo_offsets") or {})
        merged["renamed"] += trip.get("renamed") or []
        merged.setdefault("renamed_ratings", {}).update(trip.get("renamed_ratings") or {})
    for trip in trips:
        for camera, seconds in (trip.get("offsets") or {}).items():
            merged["offsets"].setdefault(camera, seconds)
    if camera_of:
        for trip in trips:
            own = trip.get("offsets") or {}
            for path in trip.get("photos") or []:
                camera = camera_of(path) or ""
                delta = own.get(camera, 0) - merged["offsets"].get(camera, 0)
                if delta:
                    merged["photo_offsets"][path] = merged["photo_offsets"].get(path, 0) + delta
                    if not merged["photo_offsets"][path]:
                        del merged["photo_offsets"][path]
    return merged


def days(trip):
    start, end = _dt(trip["start"]), _dt(trip["end"])
    return (end.date() - start.date()).days + 1 if start and end else 1


def auto_name(trip, place=""):
    """„14.08.2026 · Wetlina” (wielodniowa: „14–16.08.2026 · Wetlina”)."""
    start, end = _dt(trip["start"]), _dt(trip["end"])
    if not start:
        return trip.get("title") or "Wycieczka"
    when = f"{start:%d.%m.%Y}"
    if end and end.date() != start.date():
        when = (f"{start:%d}–{end:%d.%m.%Y}" if (start.year, start.month) == (end.year, end.month)
                else f"{start:%d.%m}–{end:%d.%m.%Y}")
    what = place or trip.get("place") or trip.get("title") or ""
    return f"{when} · {what}" if what else when


def display_name(trip):
    return trip.get("name") or auto_name(trip)


class TripStore:
    """Lista wycieczek (plik JSON)."""

    def __init__(self, path=None):
        self.path = Path(path) if path else config_dir() / "wycieczki.json"
        self.trips = []
        self.damaged = ""  # uszkodzony plik odłożony obok (nie nadpisujemy go pustą listą)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.trips = [_empty(**trip) for trip in data.get("trips", []) if isinstance(trip, dict)]
        except FileNotFoundError:
            self.trips = []
        except (OSError, ValueError, AttributeError, TypeError):
            self.trips = []
            if self.path.is_file():
                spare = self.path.with_name(f"{self.path.stem}_uszkodzony_{datetime.now():%Y-%m-%d_%H-%M-%S}.json")
                try:
                    os.replace(self.path, spare)
                    self.damaged = str(spare)
                except OSError:
                    self.damaged = str(self.path)
        self.sort()

    def sort(self):
        self.trips.sort(key=lambda trip: trip.get("start") or "", reverse=True)

    def get(self, ident):
        return next((trip for trip in self.trips if trip["id"] == ident), None)

    def known_tracks(self):
        return {fold(path) for trip in self.trips for path in trip.get("tracks", [])}

    def add(self, trip):
        """Dodaje wycieczkę; ta sama (te same trasy) — zostaje stara. Zwraca wycieczkę z listy."""
        old = self.get(trip["id"])
        if old:
            return old
        self.trips.append(trip)
        self.sort()
        return trip

    def remove(self, ident):
        self.trips = [trip for trip in self.trips if trip["id"] != ident]

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"version": 1, "trips": self.trips}, ensure_ascii=False, indent=1),
                                 encoding="utf-8")
            if self.path.is_file():  # kopia poprzedniej wersji listy
                shutil.copy2(self.path, self.path.with_suffix(".bak"))
            os.replace(temporary, self.path)
        except OSError:
            pass


def load_track(trip):
    """Jedna wspólna trasa wycieczki (Track) albo None (wycieczka ze zdjęć / brak plików)."""
    from gpx_track import Track
    paths = [p for p in trip.get("tracks", []) if Path(p).is_file()]
    if not paths:
        return None
    try:
        return Track.from_files(paths)
    except Exception:
        return None


def add_photos(trip, entries):
    """Dokłada zdjęcia do wycieczki (bez powtórzeń). Zwraca liczbę nowych."""
    known = {fold(p) for p in trip["photos"]}
    new = [e["path"] for e in entries if fold(e["path"]) not in known]
    trip["photos"] += new
    return len(new)


# --------------------------------------------------------------------------- zdjęcia na trasie
def corrected_time(trip, entry):
    when = _dt(entry.get("time"))
    if when is None:
        return None
    shift = (trip.get("offsets") or {}).get(entry.get("camera") or "", 0)
    shift += (trip.get("photo_offsets") or {}).get(entry["path"], 0)
    return when + timedelta(seconds=shift)


def zone_shift(track, home=None):
    """19.0: ile sekund dodać do godziny z aparatu ustawionego na czas miejsca wycieczki, żeby pasowała do trasy
    (trasa jest w czasie komputera). 0 — ta sama strefa. home — przesunięcie komputera od UTC w godzinach (testy)."""
    from time_zones import home_offset_hours, offset_hours
    if track is None or not track.points:
        return 0
    when, lat, lon = track.points[0]
    if home is None:
        home = home_offset_hours(when)
    return round((home - offset_hours(lat, lon, when)) * 3600)


def photos_for_trip(index, trip, shift, track=None):
    """Zdjęcia z czasu wycieczki ±2 h: wg czasu komputera i (w innej strefie) wg czasu miejsca wycieczki.
    Zdjęcie z GPS pasujące tylko do czasu komputera musi leżeć do ok. 2 km od trasy (telefon ma czas miejscowy)."""
    start, end = _dt(trip["start"]), _dt(trip["end"])
    entries = index.between(start, end)
    if shift:
        if track and track.points:
            places = [(lat, lon, math.cos(math.radians(lat))) for _when, lat, lon in track.points[::20]]
            entries = [e for e in entries if e.get("lat") is None or any(
                ((e["lat"] - lat) * 111.2) ** 2 + ((e["lon"] - lon) * 111.2 * c) ** 2 < 4 for lat, lon, c in places)]
        known = {entry["path"] for entry in entries}
        delta = timedelta(seconds=shift)
        entries += [e for e in index.between(start - delta, end - delta) if e["path"] not in known]
        entries.sort(key=lambda entry: entry["time"])
    return entries


def drop_outside(trip, entries):
    """Po pytaniu o zegar: usuwa z wycieczki dopiero dodane zdjęcia bez GPS spoza jej czasu (±2 h). Zwraca ich liczbę."""
    start, end = _dt(trip["start"]) - MARGIN, _dt(trip["end"]) + MARGIN
    out = {e["path"] for e in entries if e.get("lat") is None and not start <= corrected_time(trip, e) <= end}
    trip["photos"] = [path for path in trip["photos"] if path not in out]
    return len(out)


def cameras_to_ask(trip, entries, track, shift):
    """Aparaty, o których zegar trzeba zapytać: mają zdjęcia bez GPS i żadnej poprawki zegara.
    [(aparat, liczba zdjęć bez GPS, czy bardziej pasuje czas miejsca wycieczki)]."""
    if not shift:
        return []
    start, end = track.points[0][0], track.points[-1][0]
    groups = {}
    for entry in entries:
        when, camera = _dt(entry.get("time")), entry.get("camera") or ""
        if when is not None and entry.get("lat") is None and camera not in (trip.get("offsets") or {}):
            groups.setdefault(camera, []).append(when)

    def inside(times, seconds):
        return sum(start <= when + timedelta(seconds=seconds) <= end for when in times)
    return [(camera, len(times), inside(times, shift) > inside(times, 0)) for camera, times in groups.items()]


def place_photos(trip, entries, track=None):
    """Pozycja każdego zdjęcia: GPS z pliku albo z trasy (wg godziny z poprawką zegara).
    Zdjęcie przesunięte ręcznie po trasie bierze pozycję z trasy. Zwraca listę posortowaną wg czasu:
    {path, time, lat, lon, source („gps”/„trasa”/""), uncertain, camera}."""
    gaps = track.gaps() if track else []
    manual = trip.get("photo_offsets") or {}
    out = []
    for entry in entries:
        when = corrected_time(trip, entry)
        item = {"path": entry["path"], "time": when, "lat": None, "lon": None, "source": "", "uncertain": False,
                "camera": entry.get("camera") or ""}
        if entry.get("lat") is not None and entry["path"] not in manual:
            item.update(lat=entry["lat"], lon=entry["lon"], source="gps")
        elif track is not None and when is not None:
            position = track.position_at(when)
            if position is None and entry["path"] in manual:
                position = nearest_point(track, when)
            if position:
                item.update(lat=position[0], lon=position[1], source="trasa")
                item["uncertain"] = any(gap["start"] <= when <= gap["end"] for gap in gaps)
        if item["lat"] is None:
            item["uncertain"] = True
        out.append(item)
    out.sort(key=lambda item: (item["time"] is None, item["time"] or datetime.min, item["path"]))
    return out


def nearest_point(track, when):
    from bisect import bisect_left
    index = min(max(bisect_left(track.times, when), 0), len(track.points) - 1)
    return track.points[index][1], track.points[index][2]


def snap_to_track(track, lat, lon, around=None):
    """17.0: punkt trasy najbliższy miejscu upuszczenia zdjęcia → (czas, lat, lon). Gdy trasa przechodzi tamtędy
    kilka razy, wygrywa przejście najbliższe w czasie dotychczasowej godzinie zdjęcia (around)."""
    best = None
    for when, plat, plon in track.points:
        meters = _distance(lat, lon, plat, plon)
        score = meters + (abs((when - around).total_seconds()) / 60 * 2 if around else 0)
        if best is None or score < best[0]:
            best = (score, meters, when, plat, plon)
    if best is None:
        return None
    # z tych samych okolic (do 30 m od najlepszego) — najbliższy fizycznie punkt
    return best[2], best[3], best[4]


def drag_offset(trip, entry, track, lat, lon):
    """Ile sekund trzeba dodać do godziny zdjęcia, aby trafiło w punkt trasy najbliższy (lat, lon).
    Zwraca (sekundy dla tego zdjęcia, (lat, lon) punktu na trasie) albo (None, None)."""
    base = _dt(entry.get("time"))
    if base is None or track is None:
        return None, None
    camera = (trip.get("offsets") or {}).get(entry.get("camera") or "", 0)
    current = corrected_time(trip, entry)
    hit = snap_to_track(track, lat, lon, around=current)
    if hit is None:
        return None, None
    seconds = int(round((hit[0] - base).total_seconds())) - camera
    return seconds, (hit[1], hit[2])


def shift_text(seconds):
    sign = "+" if seconds >= 0 else "−"
    seconds = abs(int(seconds))
    hours, minutes = divmod(round(seconds / 60), 60)
    if hours:
        return f"{sign}{hours} h {minutes:02d} min"
    return f"{sign}{minutes} min" if minutes else f"{sign}{seconds} s"


def apply_to_camera(trip, path, camera, camera_paths=()):
    """„Przesuń wszystkie z tego aparatu” — poprawka jednego zdjęcia staje się poprawką zegara aparatu.
    camera_paths — zdjęcia tego samego aparatu: ich ręczne poprawki zmniejszamy o tyle samo, żeby zostały na miejscu
    (zdjęć z innych aparatów nie ruszamy)."""
    seconds = trip["photo_offsets"].get(path, 0)
    trip["photo_offsets"][path] = 0  # wpis zostaje: zdjęcie dalej bierze pozycję z trasy, nie z GPS w pliku
    trip["offsets"][camera] = trip["offsets"].get(camera, 0) + seconds
    same = set(camera_paths)
    for other in [p for p in trip["photo_offsets"] if p in same and p != path]:
        trip["photo_offsets"][other] -= seconds  # zero też zostaje (ręcznie ustawione na trasie)
    return seconds


def toggle_favorite(trip, path):
    if path in trip["favorites"]:
        trip["favorites"].remove(path)
        return False
    trip["favorites"].append(path)
    return True


def cover(trip, limit=5):
    """Okładka: ulubione (najpierw), a gdy ich brak — pierwsze zdjęcia."""
    favorites = [p for p in trip.get("favorites", []) if p in trip.get("photos", [])]
    return (favorites or trip.get("photos", []))[:limit]


# --------------------------------------------------------------------------- nazwy plików
def file_stem(when, town, spot, camera=""):
    parts = [f"{when:%Y-%m-%d}" if when else "Brak_daty", _clean(town)]
    if spot and fold(spot) != fold(town):
        parts.append(_clean(spot))
    if camera:
        parts.append(_clean(camera))
    return SEP.join(part for part in parts if part)


def _path_key(path):
    """Klucz ścieżki jak w Windows: wielkość liter bez znaczenia, ale „Łąka” ≠ „Laka”."""
    return os.path.normpath(str(path)).casefold()


class RenameError(OSError):
    """Zmiana nazw przerwana; wszystkie pliki wróciły do nazw sprzed próby."""


RAW_SUFFIXES = (".dng", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".orf", ".rw2", ".raf", ".pef", ".srw", ".x3f")


def companions(path, listing=None):
    """Pliki z parą: RAW o tej samej nazwie i opisy .xmp (IMG_1.CR3, IMG_1.xmp, IMG_1.jpg.xmp). Zwraca [(plik, końcówka)]
    — końcówka to to, co zostaje po nowej nazwie (np. „.cr3”, „.xmp”, „.jpg.xmp”)."""
    path = Path(path)
    names = listing if listing is not None else _listing(path.parent)
    stem, out = path.stem.casefold(), []
    for name in names.get(stem, []):
        other = path.with_name(name)
        if _path_key(other) == _path_key(path):
            continue
        rest = name[len(path.stem):]
        if rest.casefold() in RAW_SUFFIXES + (".xmp",) or rest.casefold() == path.suffix.casefold() + ".xmp":
            out.append((other, rest.lower()))
    return out


def _listing(folder):
    """{nazwa bez końcówki (małymi): [nazwy plików]} — „IMG_1.jpg.xmp” trafia pod „img_1”."""
    names = {}
    try:
        for name in os.listdir(folder):
            for key in {name.split(".", 1)[0].casefold(), name.rsplit(".", 1)[0].casefold()}:
                names.setdefault(key, []).append(name)
    except OSError:
        pass
    return names


def rename_plan(placed, places, with_camera=False):
    """Plan zmiany nazw: [{old, new, missing, companion}]; places — ścieżka → (miejscowość, miejsce).
    Licznik 001, 002… biegnie osobno dla każdej nazwy; zajęte nazwy (inne pliki w folderze) są pomijane.
    Pliki z parą (RAW, .xmp) dostają tę samą nową nazwę co zdjęcie."""
    listings = {}
    pairs = []
    for item in placed:
        old = Path(item["path"])
        if old.parent not in listings:
            listings[old.parent] = _listing(old.parent)
        pairs.append((item, old, companions(old, listings[old.parent])))
    sources = {_path_key(item["path"]) for item in placed}
    sources |= {_path_key(other) for _i, _o, extra in pairs for other, _rest in extra}
    counters, taken, plan = {}, set(), []
    for item, old, extra in pairs:
        town, spot = places.get(item["path"], ("", ""))
        if not town:  # w górach i w lesie: samo miejsce (np. szczyt)
            town, spot = spot, ""
        if not town:  # nic nie znaleziono — zdjęcie (i jego para) zostaje ze starą nazwą
            plan.append({"old": str(old), "new": str(old), "missing": True, "companion": False})
            taken.add(_path_key(old))
            continue
        stem = file_stem(item["time"], town, spot, item.get("camera") if with_camera else "")
        while True:
            counters[(old.parent, stem)] = counters.get((old.parent, stem), 0) + 1
            base = f"{stem}{SEP}{counters[(old.parent, stem)]:03d}"
            new = old.with_name(base + old.suffix.lower())
            targets = [new] + [old.with_name(base + rest) for _other, rest in extra]
            keys = [_path_key(target) for target in targets]
            if any(key in taken for key in keys):
                continue
            if any(target.exists() and key not in sources for target, key in zip(targets, keys)):
                continue
            break
        taken.update(keys)
        plan.append({"old": str(old), "new": str(new), "missing": False, "companion": False})
        for (other, _rest), target in zip(extra, targets[1:]):
            plan.append({"old": str(other), "new": str(target), "missing": False, "companion": True})
    return plan


def plan_summary(plan):
    photos = [step for step in plan if not step.get("companion")]
    changes = [step for step in photos if step["old"] != step["new"]]
    missing = sum(1 for step in photos if step["missing"])
    return {"changes": len(changes), "same": len(photos) - len(changes) - missing,
            "missing": missing,
            "companions": sum(1 for step in plan if step.get("companion") and step["old"] != step["new"])}


def _move(source, target):
    """Zmiana nazwy, która nigdy nie nadpisuje istniejącego pliku (Windows: os.rename sam odmawia)."""
    if os.name != "nt" and os.path.lexists(target) and _path_key(source) != _path_key(target):
        raise FileExistsError(f"Plik już istnieje: {target}")
    os.rename(source, target)


def _free_name(path, mark):
    path = Path(path)
    for number in range(1, 1000):
        candidate = path.with_name(f"{path.stem}{mark}{'' if number == 1 else f' {number}'}{path.suffix}")
        if not candidate.exists():
            return candidate
    raise FileExistsError(f"Brak wolnej nazwy dla {path}")


def journal_path():
    """Dziennik z wersji próbnej (jeden plik) — nadal czytany przy naprawie."""
    return config_dir() / "zmiana_nazw_w_toku.json"


def journal_dir():
    """Osobny dziennik dla każdej zmiany nazw — zaległy dziennik (np. odłączony dysk) nie blokuje innych folderów."""
    return config_dir() / "zmiana_nazw_dzienniki"


def _journals():
    found = [journal_path()] if journal_path().is_file() else []
    folder = journal_dir()
    if folder.is_dir():
        found += sorted(folder.glob("*.json"))
    return found


def _read_journal(path):
    """Wiersze dziennika; nieczytelny (np. ucięty przy wyłączeniu, zanim ruszył pierwszy plik) odkładamy na bok."""
    try:
        rows = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(rows, list) and all(isinstance(r, list) and len(r) == 3 for r in rows):
            return rows
    except OSError:
        return None
    except ValueError:
        pass
    try:
        os.replace(path, Path(path).with_suffix(".uszkodzony"))
    except OSError:
        pass
    return []


def _write_journal(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(rows, handle, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)  # dziennik zawsze cały albo wcale


def recover_journal(path=None):
    """Po nagłym wyłączeniu komputera w trakcie zmiany nazw: wszystkie pliki wracają do nazw sprzed próby.
    Bez path — wszystkie zaległe dzienniki. Zwraca liczbę przywróconych plików."""
    if path is None:
        return sum(recover_journal(one) for one in _journals())
    path = Path(path)
    rows = _read_journal(path)
    if rows is None:
        return 0
    restored, left = 0, []
    for row in rows:
        old, middle, new = row
        if not Path(old).parent.is_dir():
            left.append(row)  # karta / dysk USB / sieć odłączone — poczekamy, aż wrócą
            continue
        for current in (middle, new):
            if not Path(current).is_file():
                continue
            target = Path(old)
            if target.exists():
                if current == new:
                    break  # plik ma już nową nazwę, a pod starą jest inny plik — zostaje jak jest
                target = _free_name(target, " (odzyskane)")  # nazwa robocza nie może zostać
            try:
                _move(current, target)
                restored += 1
            except OSError:
                left.append(row)  # spróbujemy przy następnym starcie
            break
    if left:
        _write_journal(path, left)
    else:
        _drop(path)
    return restored


def pending_folders():
    """Foldery z niedokończoną zmianą nazw (po naprawie)."""
    folders = set()
    for path in _journals():
        for row in _read_journal(path) or []:
            folders.add(_path_key(Path(row[0]).parent))
    return folders


def apply_plan(plan, journal=None):
    """Zmienia nazwy w dwóch krokach (przez nazwy tymczasowe), więc zamiana nazw w kółko też działa.
    Nigdy nie nadpisuje cudzego pliku. Gdy coś się nie uda (plik zajęty, brak miejsca), wszystko wraca
    do nazw sprzed próby i leci RenameError. Zwraca [[stara, nowa]] wykonanych zmian (do cofnięcia)."""
    steps = [step for step in plan if step["old"] != step["new"] and Path(step["old"]).is_file()]
    temporary, done = [], []
    if not steps:
        return done
    import uuid
    run = uuid.uuid4().hex[:10]  # losowa nazwa robocza — nie trafi na plik z poprzedniej próby
    recover_journal()  # najpierw zaległe zmiany nazw
    busy = pending_folders() & {_path_key(Path(step["old"]).parent) for step in steps}
    if busy:
        rows = [row for path in _journals() for row in _read_journal(path) or []
                if _path_key(Path(row[0]).parent) in busy]
        raise RenameError("Poprzednia zmiana nazw w tym folderze nie jest dokończona (pliki zajęte):\n"
                          + "\n".join(Path(row[0]).name for row in rows[:10])
                          + "\nZamknij programy, które ich używają, i spróbuj jeszcze raz.")
    journal = Path(journal) if journal else journal_dir() / f"{run}.json"
    middles = [Path(step["old"]).with_name(f".gpsr_{run}_{number}{Path(step['old']).suffix}")
               for number, step in enumerate(steps)]
    _write_journal(journal, [[step["old"], str(middle), step["new"]] for step, middle in zip(steps, middles)])

    def roll_back():
        """True, gdy wszystkie pliki wróciły do starych nazw."""
        ok = True
        for old, new in reversed(done):
            try:
                _move(new, old)
            except OSError:
                ok = False
        finished = {_path_key(old) for old, _new in done}
        for step, middle in reversed(temporary):
            if _path_key(step["old"]) not in finished and middle.exists():
                try:
                    _move(middle, step["old"])
                except OSError:
                    ok = False
        return ok

    try:
        for step, middle in zip(steps, middles):
            _move(step["old"], middle)
            temporary.append((step, middle))
        for step, middle in temporary:
            _move(middle, step["new"])  # nasze pliki mają już nazwy robocze, więc zajęty cel = plik spoza planu
            done.append([step["old"], step["new"]])
    except OSError as exc:
        if roll_back():
            _drop(journal)
            raise RenameError(f"{exc}\nNic nie zostało zmienione — nazwy wróciły do poprzednich.") from exc
        raise RenameError(f"{exc}\nNie wszystkie pliki udało się od razu przywrócić (plik zajęty). Program dokończy "
                          "to przy następnym uruchomieniu — zamknij inne programy, które używają tych zdjęć.") from exc
    _drop(journal)
    return done


def _drop(path):
    try:
        Path(path).unlink()
    except OSError:
        pass


def record_renames(trip, done):
    """Historia do „Cofnij nazwy”: zawsze [[pierwotna, obecna]], także po kilku zatwierdzeniach."""
    history = [list(pair) for pair in trip.get("renamed") or []]
    where = {_path_key(current): pair for pair in history for current in [pair[1]]}
    for old, new in done:
        pair = where.pop(_path_key(old), None)
        if pair:
            pair[1] = new
        else:
            pair = [old, new]
            history.append(pair)
        where[_path_key(new)] = pair
    trip["renamed"] = [pair for pair in history if pair[0] != pair[1]]
    return trip["renamed"]


def original_of(trip, path):
    for original, current in trip.get("renamed") or []:
        if _path_key(current) == _path_key(path):
            return original
    return path


def undo(done):
    """Cofa zmiany nazw z apply_plan. Zwraca [[obecna, przywrócona]]."""
    gone = [new for _old, new in done if not Path(new).is_file()]
    if gone:  # nie cofamy połowy — historia zostaje, użytkownik widzi, czego brakuje
        raise RenameError("Nie znaleziono plików (przeniesione albo usunięte poza programem):\n"
                          + "\n".join(Path(p).name for p in gone[:10]) + ("\n…" if len(gone) > 10 else ""))
    reverse = [{"old": new, "new": old, "missing": False} for old, new in done]
    return apply_plan(reverse)


def remap(trip, pairs):
    """Po zmianie nazw: nowe ścieżki w zdjęciach, ulubionych i poprawkach wycieczki."""
    mapping = {old: new for old, new in pairs}
    trip["photos"] = [mapping.get(p, p) for p in trip["photos"]]
    trip["favorites"] = [mapping.get(p, p) for p in trip["favorites"]]
    trip["photo_offsets"] = {mapping.get(p, p): s for p, s in trip["photo_offsets"].items()}


# --------------------------------------------------------------------------- eksport i opis
def _gpx_time(moment):
    """GPX wymaga UTC: czas lokalny (bez strefy) → „2026-08-14T07:00:00Z”."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def export_gpx(trip, placed, path, track=None):
    """Trasa (wszystkie punkty) + pinezki zdjęć (nazwa, czas, ścieżka) w jednym pliku GPX."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<gpx version="1.1" creator="GPS Renamer" xmlns="http://www.topografix.com/GPX/1/1">',
           f"<metadata><name>{escape(display_name(trip))}</name></metadata>"]
    for item in placed:
        if item["lat"] is None:
            continue
        when = f"<time>{_gpx_time(item['time'])}</time>" if item["time"] else ""
        out.append(f'<wpt lat="{item["lat"]:.6f}" lon="{item["lon"]:.6f}">{when}'
                   f"<name>{escape(Path(item['path']).stem)}</name>"
                   f"<link href=\"{escape(Path(item['path']).as_uri())}\"/><sym>Photo</sym></wpt>")
    out.append(f"<trk><name>{escape(display_name(trip))}</name>")
    parts = getattr(track, "parts", None) or ([("", track)] if track else [])
    if parts:
        for _file, part in parts:
            out.append("<trkseg>" + "".join(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"><time>{_gpx_time(when)}'
                                            f"</time></trkpt>" for when, lat, lon in part.points) + "</trkseg>")
    else:
        for line in trip.get("lines", []):
            out.append("<trkseg>" + "".join(f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"/>' for lat, lon in line)
                       + "</trkseg>")
    out += ["</trk>", "</gpx>"]
    Path(path).write_text("\n".join(out), encoding="utf-8")
    return path


def export_kml(trip, placed, path, places=None):
    """Plik KML (Google Earth, Mapy Google „Moje mapy”): trasa + pinezki zdjęć z miniaturą i opisem."""
    places = places or {}
    style = ('<Style id="trasa"><LineStyle><color>ff5a7a2f</color><width>4</width></LineStyle></Style>'
             '<Style id="zdjecie"><IconStyle><scale>0.8</scale><Icon><href>'
             'http://maps.google.com/mapfiles/kml/shapes/camera.png</href></Icon></IconStyle></Style>'
             '<Style id="ulubione"><IconStyle><scale>1.1</scale><Icon><href>'
             'http://maps.google.com/mapfiles/kml/paddle/ylw-stars.png</href></Icon></IconStyle></Style>')
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
           f"<name>{escape(display_name(trip))}</name>", style]
    for line in trip.get("lines", []):
        coords = " ".join(f"{lon:.6f},{lat:.6f}" for lat, lon in line)
        out.append(f"<Placemark><name>Trasa</name><styleUrl>#trasa</styleUrl><LineString><tessellate>1</tessellate>"
                   f"<coordinates>{coords}</coordinates></LineString></Placemark>")
    favorites = set(trip.get("favorites", []))
    out.append("<Folder><name>Zdjęcia</name>")
    for item in placed:
        if item["lat"] is None:
            continue
        town, spot = places.get(item["path"], ("", ""))
        where = ", ".join(part for part in (town, spot) if part)
        when = f"{item['time']:%Y-%m-%d %H:%M}" if item["time"] else ""
        uri = Path(item["path"]).as_uri()
        description = (f'<![CDATA[<img src="{uri}" width="320"/><br/>{escape(where)}<br/>{when}]]>')
        stamp = f"<TimeStamp><when>{item['time']:%Y-%m-%dT%H:%M:%S}</when></TimeStamp>" if item["time"] else ""
        out.append(f"<Placemark><name>{escape(Path(item['path']).stem)}</name>{stamp}"
                   f"<description>{description}</description>"
                   f"<styleUrl>#{'ulubione' if item['path'] in favorites else 'zdjecie'}</styleUrl>"
                   f"<Point><coordinates>{item['lon']:.6f},{item['lat']:.6f}</coordinates></Point></Placemark>")
    out += ["</Folder>", "</Document></kml>"]
    Path(path).write_text("\n".join(out), encoding="utf-8")
    return path


def trip_description(trip, placed, places=None):
    """17.0: krótki opis wycieczki (do Intervals.icu): zdjęcia, ulubione, miejsca po kolei."""
    places = places or {}
    names = []
    for item in placed:
        town, spot = places.get(item["path"], ("", ""))
        for name in (town, spot):
            if name and name not in names:
                names.append(name)
    favorites = [p for p in trip.get("favorites", []) if p in trip.get("photos", [])]
    lines = [f"Wycieczka: {display_name(trip)}", f"Zdjęć: {len(placed)}" + (f" (ulubione: {len(favorites)})"
                                                                           if favorites else "")]
    if names:
        lines.append("Miejsca: " + " → ".join(names[:25]))
    if favorites:
        lines.append("Ulubione: " + ", ".join(Path(p).stem for p in favorites[:5]))
    return "\n".join(lines)[:3000]


def stats(trip, track=None):
    """{km, hours, stops, photos, favorites} do paska pod mapą."""
    start, end = _dt(trip["start"]), _dt(trip["end"])
    return {"km": float(trip.get("km") or 0),
            "hours": (end - start).total_seconds() / 3600 if start and end else 0,
            "stops": len(track.stops()) if track else 0, "photos": len(trip.get("photos", [])),
            "favorites": len([p for p in trip.get("favorites", []) if p in trip.get("photos", [])])}


def thumbnail(path, folder=None, size=(168, 120)):
    """Miniatura zdjęcia w pamięci podręcznej (plik JPG) — tworzona raz; zwraca ścieżkę albo None."""
    folder = Path(folder) if folder else config_dir() / "miniatury"
    try:
        stat = os.stat(path)
    except OSError:
        return None
    key = hashlib.sha1(f"{path}|{stat.st_size}|{int(stat.st_mtime)}|{size}".encode("utf-8")).hexdigest()[:20]
    target = folder / f"{key}.jpg"
    if target.is_file():
        return target
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as image:
            image.draft("RGB", (size[0] * 2, size[1] * 2))
            image = ImageOps.exif_transpose(image).convert("RGB")
            image = ImageOps.fit(image, size)
            folder.mkdir(parents=True, exist_ok=True)
            image.save(target, "JPEG", quality=82)
        return target
    except Exception:
        return None
