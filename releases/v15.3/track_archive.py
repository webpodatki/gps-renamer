"""15.3: import archiwum tras — eksport konta ze Stravy, Google Takeout (Fit) albo Garmin Connect, bez API.
Garmin: eksport konta ma pliki aktywności w ZIP-ach wewnątrz ZIP-a (UploadedFiles_….zip) — też są czytane.

Z archiwum ZIP brane są tylko pliki tras (.gpx, .tcx, .fit, także spakowane .gz). Trafiają do folderu obok
archiwum (nazwa archiwum bez .zip), który staje się kolekcją tras. Strava: nazwy z activities.csv
(data - rodzaj - nazwa aktywności). Ponowny import tego samego archiwum dopisuje tylko nowe pliki.
"""
import csv
import gzip
import io
import re
import zipfile
from datetime import datetime
from pathlib import Path

SUFFIXES = (".gpx", ".tcx", ".fit")
_DATE_FORMATS = ("%b %d, %Y, %I:%M:%S %p", "%d %b %Y, %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d.%m.%Y, %H:%M:%S")


def _track_suffix(name):
    """(rozszerzenie trasy, spakowany gzip?) albo (None, False)."""
    lower = name.casefold()
    packed = lower.endswith(".gz")
    if packed:
        lower = lower[:-3]
    for suffix in SUFFIXES:
        if lower.endswith(suffix):
            return suffix, packed
    return None, False


def _safe(text, limit=80):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", str(text or "")).strip(" .")
    return re.sub(r"\s+", " ", text)[:limit].strip(" .")


def _parse_date(text):
    text = (text or "").strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def strava_names(archive):
    """{ścieżka w archiwum: „RRRR-MM-DD - Rodzaj - Nazwa”} z activities.csv eksportu Stravy."""
    member = next((name for name in archive.namelist() if name.casefold().endswith("activities.csv")), None)
    if member is None:
        return {}
    text = archive.read(member).decode("utf-8-sig", "replace")
    out = {}
    for row in csv.DictReader(io.StringIO(text)):
        filename = (row.get("Filename") or row.get("Nazwa pliku") or "").strip()
        if not filename:
            continue
        when = _parse_date(row.get("Activity Date") or row.get("Data aktywności") or "")
        parts = [when.strftime("%Y-%m-%d") if when else "",
                 _safe(row.get("Activity Type") or row.get("Rodzaj aktywności"), 30),
                 _safe(row.get("Activity Name") or row.get("Nazwa aktywności"), 60)]
        label = " - ".join(part for part in parts if part)
        if label:
            out[filename.replace("\\", "/").casefold()] = label
    return out


def _members(archive, depth=0):
    """(info, odczyt, info) dla plików archiwum, także z ZIP-ów w środku (eksport Garmina) — do 2 poziomów."""
    for info in archive.infolist():
        if info.is_dir():
            continue
        if info.filename.casefold().endswith(".zip") and depth < 2:
            try:
                with zipfile.ZipFile(io.BytesIO(archive.read(info))) as inner:
                    yield from list(_members(inner, depth + 1))
            except zipfile.BadZipFile:
                pass
            continue
        if depth:  # ZIP w środku jest zamykany po przejściu — czytamy od razu (tylko pliki tras)
            if _track_suffix(info.filename)[0]:
                data = archive.read(info)
                yield info, (lambda d=data: d), info
            continue
        yield info, (lambda a=archive, i=info: a.read(i)), info


def import_archive(zip_path, target=None):
    """Wyjmuje trasy z archiwum. Zwraca (folder kolekcji, nowe pliki, pominięte — już były)."""
    zip_path = Path(zip_path)
    target = Path(target) if target else zip_path.with_suffix("")
    source = "Strava" if "strava" in zip_path.name.casefold() else ""
    added, skipped = [], 0
    with zipfile.ZipFile(zip_path) as archive:
        names = strava_names(archive)
        listing = [name.casefold() for name in archive.namelist()]
        if names:
            source = "Strava"
        elif any("/fit/" in name or name.startswith("fit/") for name in listing):
            source = source or "Google Fit"
        elif any("di_connect" in name or "garmin" in name for name in listing):
            source = source or "Garmin"
        target.mkdir(parents=True, exist_ok=True)
        used = set()
        for _info, data_fn, info in _members(archive):
            suffix, packed = _track_suffix(info.filename)
            if suffix is None:
                continue
            original = Path(info.filename).name
            stem = original[:-3] if packed else original
            stem = stem[: -len(suffix)]
            label = names.get(info.filename.replace("\\", "/").casefold())
            base = _safe(f"{label} ({stem})" if label else stem) or "trasa"
            if source and source.casefold() not in base.casefold():
                base = f"{source} - {base}"
            name = base + suffix
            counter = 2
            while name.casefold() in used:
                name, counter = f"{base} ({counter}){suffix}", counter + 1
            used.add(name.casefold())
            out = target / name
            if out.exists():
                skipped += 1
                continue
            data = data_fn()
            if packed:
                data = gzip.decompress(data)
            if suffix == ".tcx":
                data = data.lstrip()  # eksport Stravy bywa z odstępem przed <?xml — parser XML go nie przyjmuje
            out.write_bytes(data)
            added.append(str(out))
    return str(target), added, skipped
