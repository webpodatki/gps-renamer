# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Paczki wojewódzkie GUGiK i indeks lokalny GPS Renamera."""
from contextlib import closing
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
import gzip
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
from zipfile import ZipFile

REGION_NAMES = dict(zip(
    ("02", "04", "06", "08", "10", "12", "14", "16", "18", "20", "22", "24", "26", "28", "30", "32"),
    ("dolnośląskie", "kujawsko-pomorskie", "lubelskie", "lubuskie", "łódzkie", "małopolskie",
     "mazowieckie", "opolskie", "podkarpackie", "podlaskie", "pomorskie", "śląskie",
     "świętokrzyskie", "warmińsko-mazurskie", "wielkopolskie", "zachodniopomorskie"),
))
PACKAGE_URL = "https://opendata.geoportal.gov.pl/prg/adresy/{}_Punkty_Adresowe.zip"
A = "{https://geoportal.gov.pl/schemas/prgad/1.0}"
G = "{http://www.opengis.net/gml/3.2}"
HREF = "{http://www.w3.org/1999/xlink}href"
STRIP = .05
CHECK_DAYS = 30  # 19.01: co tyle dni program sprawdza, czy GUGiK ma nowsze paczki
USER_AGENT = "GPS_Renamer/19.01"


def data_directory():
    public = os.environ.get("PROGRAMDATA")
    if public:
        installed = Path(public) / "GPS Renamer" / "PRG"
        if installed.is_dir():
            return installed
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GPS Renamer" / "PRG"


class Regions:
    def __init__(self, path):
        with gzip.open(path, "rt", encoding="utf-8") as file:
            shapes = json.load(file)
        if set(shapes) != set(REGION_NAMES):
            raise ValueError("Brak kompletu granic województw.")
        self.strips = {}
        for code, polygons in shapes.items():
            for polygon in polygons:
                for ring in polygon:
                    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
                        edge = (code, x1, y1, x2, y2)
                        for strip in range(math.floor(min(y1, y2) / STRIP), math.floor(max(y1, y2) / STRIP) + 1):
                            self.strips.setdefault(strip, []).append(edge)

    def near(self, lat, lon, radius):
        y_margin = radius / 110000
        x_scale = 110000 * max(.01, math.cos(math.radians(lat)))
        x_margin = radius / x_scale
        strip = math.floor(lat / STRIP)
        inside, nearby = set(), set()
        for code, x1, y1, x2, y2 in self.strips.get(strip, ()):
            if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                inside.symmetric_difference_update((code,))
        edges = set()
        for index in range(math.floor((lat-y_margin)/STRIP), math.floor((lat+y_margin)/STRIP) + 1):
            edges.update(self.strips.get(index, ()))
        for code, x1, y1, x2, y2 in edges:
            if (code in nearby or not min(x1, x2)-x_margin <= lon <= max(x1, x2)+x_margin
                    or not min(y1,y2)-y_margin <= lat <= max(y1,y2)+y_margin):
                continue
            ax, ay = (x1-lon)*x_scale, (y1-lat)*110000
            dx, dy = (x2-x1)*x_scale, (y2-y1)*110000
            length = dx*dx + dy*dy
            t = max(0, min(1, -(ax*dx+ay*dy)/length)) if length else 0
            if math.hypot(ax+t*dx, ay+t*dy) <= radius:
                nearby.add(code)
        return inside | nearby


def _member_features(stream):
    parser = ET.iterparse(stream, events=("start", "end"))
    _, root = next(parser)
    for event, elem in parser:
        if event == "end" and elem.tag == G + "featureMember":
            if len(elem):
                yield elem[0]
            root.remove(elem)


def import_package(archive, target, cancelled=lambda: False):
    from pyproj import Transformer
    transform = Transformer.from_crs(2180, 4326, always_xy=True)
    with ZipFile(archive) as zip_file, closing(sqlite3.connect(target)) as db:
        db.execute("PRAGMA journal_mode=OFF")
        db.execute("PRAGMA temp_store=FILE")
        db.executescript("""
            CREATE TABLE names(id TEXT PRIMARY KEY, name TEXT) WITHOUT ROWID;
            CREATE TABLE points(lat REAL, lon REAL, city TEXT, street TEXT, number TEXT);
            CREATE TABLE addresses(lat REAL, lon REAL, city TEXT, street TEXT, number TEXT);
        """)
        batches = {"names": [], "points": []}

        def flush():
            db.executemany("INSERT OR REPLACE INTO names VALUES (?,?)", batches["names"])
            db.executemany("INSERT INTO points VALUES (?,?,?,?,?)", batches["points"])
            for batch in batches.values():
                batch.clear()

        for member in zip_file.infolist():
            if not member.filename.lower().endswith(".gml"):
                continue
            with zip_file.open(member) as stream:
                for i, element in enumerate(_member_features(stream)):
                    if i % 4096 == 0:
                        if cancelled():
                            raise InterruptedError("Przerwano import PRG.")
                        flush()
                    tag = element.tag
                    ident = element.get(G + "id")
                    if tag in (A + "AD_Miejscowosc", A + "AD_UlicaPlac") and ident:
                        field = "nazwa" if tag == A + "AD_Miejscowosc" else "nazwaPelna"
                        name = (element.findtext(A + field) or "").strip()
                        if name:
                            batches["names"].append((ident, name))
                    elif tag == A + "AD_PunktAdresowy":
                        point = element.find(A + "georeferencja/" + G + "Point")
                        place = element.find(A + "miejscowosc")
                        number = (element.findtext(A + "numerPorzadkowy") or "").strip()
                        if point is None or place is None or not number:
                            continue
                        north, east = map(float, (point.findtext(G + "pos") or "").split())
                        if not point.get("srsName", "").endswith(":2180"):
                            raise ValueError("Nieznany układ współrzędnych paczki PRG.")
                        lon, lat = transform.transform(east, north)
                        street = element.find(A + "ulica2")
                        if 48 < lat < 56 and 13 < lon < 25:
                            batches["points"].append((lat, lon, place.get(HREF,"").lstrip("#"),
                                                       street.get(HREF,"").lstrip("#") if street is not None else "", number))
        flush()
        db.execute("""INSERT INTO addresses
                   SELECT p.lat,p.lon,c.name,COALESCE(s.name,''),p.number
                   FROM points p JOIN names c ON c.id=p.city LEFT JOIN names s ON s.id=p.street
                   WHERE p.street='' OR s.id IS NOT NULL""")
        count = db.execute("SELECT COUNT(*) FROM addresses").fetchone()[0]
        if not count:
            raise ValueError("Paczka nie zawiera rozpoznanych adresów PRG.")
        db.executescript("DROP TABLE points; DROP TABLE names; CREATE INDEX addresses_lat_lon ON addresses(lat,lon);")
        db.execute("VACUUM")
        db.commit()
        return count


def _package_info(headers):
    """Data (UTC) i rozmiar paczki z nagłówków serwera; brak nagłówka = puste."""
    try:
        modified = parsedate_to_datetime(headers.get("Last-Modified") or "").astimezone(timezone.utc)
    except (TypeError, ValueError):
        modified = None
    return {"modified": modified.isoformat(timespec="seconds") if modified else "",
            "size": str(headers.get("Content-Length") or "")}


def remote_info(code, timeout=15):
    """19.01: data i rozmiar paczki na serwerze GUGiK, bez pobierania samej paczki."""
    request = Request(PACKAGE_URL.format(code), method="HEAD", headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        return _package_info(response.headers)


def local_info(path):
    """Co wiadomo o bazie na dysku: „downloaded” zawsze, „modified” i „size” paczki — w bazach od 19.01."""
    info = {"modified": "", "size": "",
            "downloaded": datetime.fromtimestamp(Path(path).stat().st_mtime, timezone.utc).isoformat(timespec="seconds")}
    try:
        with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
            info.update(db.execute("SELECT key, value FROM info"))
    except sqlite3.Error:
        pass  # baza sprzed 19.01
    return info


def is_newer_package(local, remote):
    """True / False; None = serwer nie podał nic, co da się porównać."""
    if remote["modified"]:
        return datetime.fromisoformat(remote["modified"]) > datetime.fromisoformat(local["modified"] or local["downloaded"])
    if remote["size"] and local["size"]:
        return remote["size"] != local["size"]
    return None


def downloaded_regions(folder):
    """{kod: ścieżka} województw pobranych na dysk."""
    return {code: path for code in REGION_NAMES if (path := Path(folder) / f"prg-{code}.sqlite").is_file()}


def check_due(last_check, today=None):
    try:
        return ((today or date.today()) - date.fromisoformat(str(last_check or ""))).days >= CHECK_DAYS
    except ValueError:
        return True


def ensure_region(folder, code, notify, cancelled=lambda: False, refresh=False):
    """Baza województwa; brakującą pobiera. refresh=True pobiera od nowa, a stara działa do chwili podmiany."""
    db_path = folder / f"prg-{code}.sqlite"
    if db_path.is_file() and not refresh:
        return db_path
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"prg-{code}-", dir=folder) as temp:
        archive, database = Path(temp) / "prg.zip", Path(temp) / "prg.sqlite"
        name = REGION_NAMES[code]
        notify(f"Pobieram paczkę PRG · {name}.")
        request = Request(PACKAGE_URL.format(code), headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=30) as response, archive.open("wb") as file:
            info = _package_info(response.headers)
            total = int(info["size"] or 0)
            written = 0
            while chunk := response.read(1024*1024):
                if cancelled():
                    raise InterruptedError("Przerwano pobieranie PRG.")
                file.write(chunk)
                written += len(chunk)
                if written // (16*1024*1024) != (written-len(chunk)) // (16*1024*1024):
                    size = f" / {total/(1024*1024):.0f} MB" if total else " MB"
                    notify(f"PRG {name} · {written/(1024*1024):.0f}{size}")
            if total and total != written:
                raise OSError("Paczka PRG została pobrana częściowo.")
        notify(f"Importuję PRG · {name}.")
        count = import_package(archive, database, cancelled)
        if cancelled():
            raise InterruptedError("Przerwano import PRG.")
        info["downloaded"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(sqlite3.connect(database)) as db, db:
            db.execute("CREATE TABLE info(key TEXT PRIMARY KEY, value TEXT)")
            db.executemany("INSERT INTO info VALUES (?,?)", info.items())
        os.replace(database, db_path)
        notify(f"PRG · {name} · {count} adresów.")
    return db_path
