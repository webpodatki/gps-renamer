# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""19.0: adresy i nazwy miejsc poza Polską — na dysku, bez serwerów OpenStreetMap. Moduł bez Qt.

Źródło: Overture Maps (publiczny zbiór na serwerach Amazona, bez klucza). Adresy pochodzą z rejestrów państwowych
(np. Registrų centras, Kartverket, ČÚZK), a nazwy ulic, jezior i szczytów z OpenStreetMap — ale pobierane stamtąd,
więc działają także wtedy, gdy serwery OSM nie odpowiadają.

Zbiór to duże pliki Parquet ułożone według położenia. Program czyta tylko potrzebne fragmenty:
- okolicę zdjęcia (sama, ułamek MB) → „Okolice zdjęć.sqlite”,
- cały kraj na życzenie użytkownika → „LT Litwa - adresy.sqlite”, „LT Litwa - nazwy.sqlite”.
Plik z adresami ma widok `addresses(lat, lon, city, street, number)`, taki sam jak bazy PRG.
"""
import http.client
import json
import math
import os
import re
import shutil
import sqlite3
import struct
import threading
import urllib.error
import urllib.parse
import urllib.request
import zlib
from array import array
from bisect import bisect_right
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from pathlib import Path

import quick_net
from countries import _inside, _load, country_at, default_borders_path

BASE_URL = "https://overturemaps-us-west-2.s3.amazonaws.com"
USER_AGENT = "GPS_Renamer/19.01 (+https://github.com/webpodatki/gps-renamer)"
THEMES = {"address": "addresses", "segment": "transportation", "water": "base", "land": "base", "land_use": "base",
          "division": "divisions"}
COLUMNS = {"address": ("street", "number", "unit", "postal_city", "address_levels", "country", "geometry"),
           "street_shape": ("geometry",),
           "street": ("names.primary", "subtype", "bbox"),  # całe kraje: bez kształtów, 10× mniej pobierania
           "water": ("names.primary", "names.common", "class", "bbox"),
           "land": ("names.primary", "names.common", "class", "bbox"),
           "water_shape": ("geometry",),
           "land_use": ("names.primary", "names.common", "class", "bbox"),  # parki — tylko w okolicy zdjęcia
           "land_use_shape": ("geometry",),
           "division": ("names.primary", "names.common", "class", "subtype", "country", "bbox")}
TAIL = 24 * 1024          # końcówka pliku Parquet: zasięg pliku i długość spisu treści
RELEASE_DAYS = 14         # co tyle dni program sprawdza, czy jest nowsze wydanie zbioru
AREA_FILE = "Okolice zdjęć.sqlite"
INDEX_FOLDER = "Spis zbioru"
AREA_M = {"adresy": 1200, "miejscowosci": 12000, "nazwy": 1500, "drogi": 700}
AREA_TYPES = {"adresy": ("address",), "miejscowosci": ("division",), "nazwy": ("water", "land", "land_use"),
              "drogi": ("street",)}
WARN_MB = 500             # od tylu MB na dysku dodatkowe ostrzeżenie
PARALLEL = 8
_LOCK = threading.RLock()
_RECENT_LOCK = threading.Lock()
RECENT_BYTES = 96 * 1024 * 1024
_SHARED = {}
_SPELLING = "local"

# Europa (bez Polski, Rosji i Białorusi): kod → (nazwa, adresy pobieranie MB, adresy dysk MB, nazwy pobieranie MB,
# nazwy dysk MB). Zero adresów = kraj nie ma bazy adresów w zbiorze: tylko nazwy ulic i miejsc.
# Wielkości z wydania 2026-12-16; dokładne pobieranie program liczy przed pobraniem ze spisu zbioru.
COUNTRIES = {
    "AL": ("Albania", 0, 0, 21, 5),
    "AD": ("Andora", 0, 0, 6, 1),
    "AT": ("Austria", 64, 81, 120, 27),
    "BE": ("Belgia", 89, 120, 72, 16),
    "BA": ("Bośnia i Hercegowina", 0, 0, 31, 7),
    "BG": ("Bułgaria", 0, 0, 39, 9),
    "HR": ("Chorwacja", 44, 54, 53, 12),
    "CY": ("Cypr", 0, 0, 7, 2),
    "ME": ("Czarnogóra", 0, 0, 14, 3),
    "CZ": ("Czechy", 72, 97, 98, 22),
    "DK": ("Dania", 59, 83, 70, 15),
    "EE": ("Estonia", 43, 53, 30, 7),
    "FI": ("Finlandia", 74, 120, 110, 25),
    "FR": ("Francja", 480, 830, 470, 100),
    "GR": ("Grecja", 0, 0, 63, 14),
    "ES": ("Hiszpania", 300, 420, 240, 54),
    "NL": ("Holandia", 180, 320, 120, 27),
    "IE": ("Irlandia", 0, 0, 61, 8),
    "IS": ("Islandia", 3, 4, 9, 2),
    "XK": ("Kosowo", 0, 0, 13, 3),
    "LI": ("Liechtenstein", 2, 1, 7, 2),
    "LT": ("Litwa", 35, 37, 46, 7),
    "LU": ("Luksemburg", 8, 6, 15, 3),
    "LV": ("Łotwa", 27, 18, 35, 8),
    "MK": ("Macedonia Północna", 0, 0, 16, 3),
    "MT": ("Malta", 0, 0, 5, 1),
    "MD": ("Mołdawia", 0, 0, 28, 6),
    "MC": ("Monako", 0, 0, 6, 1),
    "DE": ("Niemcy", 380, 620, 530, 120),
    "NO": ("Norwegia", 75, 83, 150, 34),
    "PT": ("Portugalia", 84, 103, 70, 15),
    "RO": ("Rumunia", 0, 0, 62, 14),
    "SM": ("San Marino", 0, 0, 7, 1),
    "RS": ("Serbia", 57, 86, 37, 8),
    "SK": ("Słowacja", 45, 54, 54, 12),
    "SI": ("Słowenia", 22, 18, 46, 6),
    "CH": ("Szwajcaria", 78, 110, 94, 21),
    "SE": ("Szwecja", 0, 0, 130, 32),
    "UA": ("Ukraina", 0, 0, 130, 30),
    "HU": ("Węgry", 0, 0, 60, 13),
    "GB": ("Wielka Brytania", 0, 0, 260, 58),
    "IT": ("Włochy", 410, 860, 260, 58),
    "FO": ("Wyspy Owcze", 3, 1, 7, 2),
}
NOTES = {"DE": "adresy bez Bawarii"}


class Cancelled(Exception):
    """Użytkownik przerwał pobieranie."""


# ---------------------------------------------------------------------------------------------- pobieranie
def _context():
    try:
        import ssl

        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


_IDLE = []  # otwarte połączenia z serwerem zbioru, gotowe do ponownego użycia
_IDLE_LOCK = threading.Lock()
_BUSY = threading.BoundedSemaphore(24)  # najwyżej tyle połączeń naraz


def _keep_alive(url, headers, timeout, length):
    """Zapytanie przez już otwarte połączenie: setki małych fragmentów bez nawiązywania połączenia za każdym razem.
    None = inna odpowiedź niż zwykle albo ustawiony serwer pośredniczący — wtedy zapytanie idzie zwykłą drogą."""
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or urllib.request.getproxies().get("https"):
        return None
    with _BUSY:
        with _IDLE_LOCK:
            connection = _IDLE.pop() if _IDLE else None
        for fresh in ((False, True) if connection is not None else (True,)):
            if fresh:
                connection = quick_net._Connection(parts.netloc, timeout=timeout, context=_shared_context())
            try:
                connection.request("GET", parts.path + (f"?{parts.query}" if parts.query else ""), headers=headers)
                response = connection.getresponse()
                data = response.read()
                if response.status != (200 if length is None else 206) or length is not None and len(data) != length:
                    connection.close()
                    return None
            except (OSError, http.client.HTTPException) as exc:
                connection.close()
                if fresh:
                    raise exc if isinstance(exc, OSError) else OSError(str(exc)) from exc
                continue  # serwer zamknął stare połączenie — otwieramy nowe
            if response.will_close:
                connection.close()
            else:
                with _IDLE_LOCK:
                    _IDLE.append(connection)
            return data
    return None


_CONTEXTS = []


def _shared_context():
    if not _CONTEXTS:
        _CONTEXTS.append(_context())
    return _CONTEXTS[0]


_REACHED = []  # czy serwer odpowiedział choć raz od uruchomienia programu


def http_get(url, start=None, end=None, timeout=30):
    """Bajty adresu albo jego fragmentu [start, end). Dopóki serwer nie odpowiedział ani razu (brak internetu, zapora
    czekająca na zgodę), czeka krótko i nie ponawia po przekroczeniu czasu."""
    first = not _REACHED
    try:
        data = _http_get(url, start, end, min(timeout, 12) if first else timeout, first)
    except urllib.error.HTTPError:
        _REACHED[:] = [True]
        raise
    _REACHED[:] = [True]
    return data


def _http_get(url, start, end, timeout, first):
    headers = {"User-Agent": USER_AGENT}
    if start is not None:
        headers["Range"] = f"bytes={start}-{end - 1}"
    error, attempts = None, range(3)
    try:
        if (data := _keep_alive(url, headers, timeout, None if start is None else end - start)) is not None:
            return data
    except OSError as exc:
        if first and isinstance(exc, TimeoutError):
            raise
        error, attempts = exc, range(1, 3)
        threading.Event().wait(0.6)
    for attempt in attempts:
        try:
            with quick_net.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout,
                                   context=_context()) as response:
                data = response.read()
                if start is not None and (response.status != 206 or len(data) != end - start):
                    raise OSError("Serwer oddał inny fragment pliku niż zamówiony.")
                return data
        except urllib.error.HTTPError as exc:
            if exc.code < 500 and exc.code != 429:
                raise
            error = exc
        except OSError as exc:
            if first and isinstance(getattr(exc, "reason", exc), TimeoutError):
                raise
            error = exc
        if attempt < 2:
            threading.Event().wait(0.6 * (attempt + 1))
    raise error


class _Pieces:
    """Plik „z kawałków”: pyarrow czyta go jak zwykły plik, a w pamięci są tylko pobrane fragmenty."""

    def __init__(self, size, pieces, fetch):
        self.size_, self.fetch, self.position, self.closed = size, fetch, 0, False
        self.pieces = sorted(pieces.items())
        self.starts = [start for start, _data in self.pieces]

    def seek(self, offset, whence=0):
        self.position = offset + (0 if whence == 0 else self.position if whence == 1 else self.size_)
        return self.position

    def tell(self):
        return self.position

    def read(self, count=-1):
        if count is None or count < 0:
            count = self.size_ - self.position
        begin, end = self.position, min(self.size_, self.position + count)
        self.position = end
        if end <= begin:
            return b""
        index = bisect_right(self.starts, begin) - 1
        if index >= 0:
            start, data = self.pieces[index]
            if end <= start + len(data):
                return data[begin - start:end - start]
        return self.fetch(begin, end)

    def readable(self):
        return True

    def seekable(self):
        return True

    def writable(self):
        return False

    def flush(self):
        pass

    def close(self):
        self.closed = True


class Catalog:
    """Spis zbioru: wydanie, pliki, ich zasięgi i spisy treści. Zapisany na dysku, więc pobiera się raz na wydanie."""

    def __init__(self, folder, get=http_get):
        self.folder = Path(folder) / INDEX_FOLDER
        self.get = get
        self.state = {}
        self.metadata = {}
        self.boxes = {}
        self.locks = {}
        self.recent = OrderedDict()  # ostatnio pobrane fragmenty: kolejne zdjęcia z tej samej wycieczki ich nie powtarzają
        try:
            self.state = json.loads((self.folder / "spis.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    def _save(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        temp = self.folder / "spis.json.tmp"
        temp.write_text(json.dumps(self.state, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, self.folder / "spis.json")

    def _list(self, prefix, delimiter=""):
        query = {"list-type": "2", "prefix": prefix}
        if delimiter:
            query["delimiter"] = delimiter
        return self.get(f"{BASE_URL}/?{urllib.parse.urlencode(query)}").decode("utf-8")

    def release(self, refresh=False):
        """Najnowsze wydanie, np. „2026-12-16.0”. Bez internetu — ostatnio znane."""
        known = self.state.get("release", "")
        try:
            fresh = (datetime.now() - datetime.fromisoformat(self.state["checked"])).days < RELEASE_DAYS
        except (KeyError, ValueError, TypeError):
            fresh = False
        if known and fresh and not refresh:
            return known
        try:
            found = re.findall(r"<Prefix>release/(\d{4}-\d\d-\d\d\.\d+)/</Prefix>", self._list("release/", "/"))
        except OSError:
            if known and not refresh:
                return known
            raise
        if not found:
            raise OSError("Zbiór Overture Maps nie podał listy wydań.")
        newest = max(found)
        if newest != known:
            self.state = {"release": newest, "files": {}}
            self.metadata.clear()
            self.boxes.clear()
            for old in self.folder.glob("*.spis"):
                try:
                    old.unlink()
                except OSError:
                    pass
        self.state["checked"] = datetime.now().isoformat(timespec="seconds")
        self._save()
        return newest

    def files(self, kind):
        """[(klucz, rozmiar, długość spisu treści, (lon1, lat1, lon2, lat2))] plików danego rodzaju."""
        kind = {"street": "segment", "street_shape": "segment", "water_shape": "water",
                "land_use_shape": "land_use"}.get(kind, kind)
        with _LOCK:
            release = self.release()
            lock = self.locks.setdefault(kind, threading.Lock())
        with lock:  # różne rodzaje danych pobierają swój spis równocześnie
            known = self.state.setdefault("files", {}).get(kind)
            if known:
                return known
            text = self._list(f"release/{release}/theme={THEMES[kind]}/type={kind}/")
            found = re.findall(r"<Key>([^<]+\.parquet)</Key>.*?<Size>(\d+)</Size>", text, re.S)
            if not found:
                raise OSError("Zbiór Overture Maps nie podał listy plików.")

            def describe(item):
                key, size = item[0], int(item[1])
                tail = self.get(f"{BASE_URL}/{urllib.parse.quote(key)}", max(0, size - TAIL), size)
                if tail[-4:] != b"PAR1":
                    raise OSError("Nieznany format pliku zbioru.")
                length = struct.unpack("<I", tail[-8:-4])[0]
                # zasięg pliku jest zapisany w opisie „geo”; bez niego bierzemy cały świat (wolniej, ale dobrze)
                match = re.search(rb'"bbox": ?\[([-\d., eE+]+)\]', tail)
                box = [float(v) for v in match.group(1).split(b",")] if match else [-180, -90, 180, 90]
                return [key, size, length, box]
            with ThreadPoolExecutor(PARALLEL * 2) as pool:
                rows = list(pool.map(describe, found))
            with _LOCK:
                self.state.setdefault("files", {})[kind] = rows
                self._save()
            return rows

    def footer(self, row):
        """Spis treści pliku (pyarrow FileMetaData) — z dysku albo pobrany."""
        import pyarrow.parquet as pq
        key, size, length, _box = row
        if key in self.metadata:
            return self.metadata[key]
        path = self.folder / (re.sub(r"[^\w-]+", "_", key.split("theme=")[-1])[-90:] + ".spis")
        try:
            data = zlib.decompress(path.read_bytes())  # spis dobrze się pakuje — zajmuje kilka razy mniej
        except (OSError, zlib.error):
            data = b""
        if len(data) != length + 8:
            data = self.get(f"{BASE_URL}/{urllib.parse.quote(key)}", size - length - 8, size)
            self.folder.mkdir(parents=True, exist_ok=True)
            path.write_bytes(zlib.compress(data, 6))
        begin = size - length - 8

        def padded(start, end):  # czytnik zagląda też tuż przed spis treści (gdy spis jest krótki) — tam są zera
            return (b"\0" * max(0, begin - start) + data[max(0, start - begin):])[:end - start]
        meta = pq.read_metadata(_file(_Pieces(size, {begin: data}, padded)))
        self.metadata[key] = meta
        return meta

    def parts(self, kind, box, country=""):
        """Fragmenty (row groups) przecinające prostokąt: [(plik, numer, zasięg, początek, koniec bajtów)]."""
        rows = [row for row in self.files(kind) if _meets(row[3], box)]
        with ThreadPoolExecutor(PARALLEL) as pool:
            metas = list(pool.map(self.footer, rows))
        out = []
        for row, meta in zip(rows, metas):
            key = (kind, row[0])
            if key not in self.boxes:
                self.boxes[key] = _describe(meta, kind)
            for number, area, nation, spans in self.boxes[key]:
                if _meets(area, box) and not (country and nation and not nation[0] <= country <= nation[1]):
                    out.append((row, number, area, spans))
        return out

    def read_near(self, part, kind, box):
        """Okolica zdjęcia: wiersze przecinające prostokąt, z kształtem. Kształty to większość pobierania,
        więc najpierw czytamy same nazwy i zasięgi, a kształty tylko wtedy, gdy coś tu jest."""
        import pyarrow as pa
        table = self.read(part, kind)
        near = []
        for index, (names, area) in enumerate(zip(table["names"].to_pylist(), table["bbox"].to_pylist())):
            if (names or {}).get("primary") and area and _meets(
                    (area["xmin"], area["ymin"], area["xmax"], area["ymax"]), box):
                near.append(index)
        if kind in ("water", "land_use"):
            kinds = table["class"].to_pylist()
            near = [index for index in near if kinds[index] in (PARKS if kind == "land_use" else PLACE_KINDS)]
        table = table.take(pa.array(near, pa.int64()))
        shape = {"street": "street_shape", "water": "water_shape", "land_use": "land_use_shape"}.get(kind)
        if not near or not shape:
            return table
        row, number = part[0], part[1]
        key = (shape, row[0])
        if key not in self.boxes:
            self.boxes[key] = _describe(self.footer(row), shape)
        shapes = self.read((row, number, part[2], self.boxes[key][number][3]), shape)
        return table.append_column("geometry", shapes["geometry"].take(pa.array(near, pa.int64())))

    def _bytes(self, url, start, end):
        key = (url, start, end)
        with _RECENT_LOCK:
            if key in self.recent:
                self.recent.move_to_end(key)
                return self.recent[key]
        data = self.get(url, start, end)
        if len(data) <= RECENT_BYTES // 4:
            with _RECENT_LOCK:
                self.recent[key] = data
                while sum(map(len, self.recent.values())) > RECENT_BYTES:
                    self.recent.popitem(last=False)
        return data

    def read(self, part, kind):
        """Tabela pyarrow z jednego fragmentu — pobierane są tylko potrzebne kolumny."""
        import pyarrow.parquet as pq
        row, number, _area, spans = part
        url = f"{BASE_URL}/{urllib.parse.quote(row[0])}"
        pieces = {start: self._bytes(url, start, end) for start, end in spans}
        source = _Pieces(row[1], pieces, lambda begin, end: self.get(url, begin, end))
        return pq.ParquetFile(_file(source), metadata=self.footer(row)).read_row_group(
            number, columns=list(COLUMNS[kind]))


def _file(pieces):
    import pyarrow as pa
    return pa.PythonFile(pieces, mode="r")


def _meets(a, b):
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def _describe(meta, kind):
    paths = [meta.schema.column(i).path for i in range(meta.num_columns)]
    wanted = [i for i, path in enumerate(paths)
              if any(path == name or path.startswith(name + ".") for name in COLUMNS[kind])]
    corner = [paths.index(f"bbox.{name}") for name in ("xmin", "ymin", "xmax", "ymax")]
    nation = paths.index("country") if "country" in paths else None
    out = []
    for number in range(meta.num_row_groups):
        group = meta.row_group(number)
        stats = [group.column(i).statistics for i in corner]
        area = ((stats[0].min, stats[1].min, stats[2].max, stats[3].max)
                if all(s is not None and s.has_min_max for s in stats) else (-180, -90, 180, 90))
        named = group.column(nation).statistics if nation is not None else None
        spans = []
        for i in wanted:
            column = group.column(i)
            start = column.dictionary_page_offset or column.data_page_offset
            start = min(start, column.data_page_offset)
            end = start + column.total_compressed_size
            if spans and 0 <= start - spans[-1][1] < 65536:
                spans[-1][1] = end
            else:
                spans.append([start, end])
        out.append((number, area, (named.min, named.max) if named is not None and named.has_min_max else None,
                    [tuple(span) for span in spans]))
    return out


# ---------------------------------------------------------------------------------------------- nazwy i numery
_SMALL = {"de", "del", "della", "dello", "dei", "degli", "delle", "la", "las", "los", "el", "di", "da", "do", "dos",
          "das", "e", "y", "i", "al", "of", "the", "en", "van", "der", "den"}


def nice_case(text):
    """Rejestry Włoch, Hiszpanii czy Norwegii piszą WIELKIMI LITERAMI — zamieniamy na zwykły zapis."""
    text = " ".join(str(text or "").split())
    if not text or text != text.upper() or not any(ch.isalpha() for ch in text):
        return text
    words = []
    for index, word in enumerate(text.lower().split(" ")):
        if index and word in _SMALL:
            words.append(word)
        else:
            words.append(re.sub(r"(^|[-/(’'.])(\w)", lambda m: m.group(1) + m.group(2).upper(), word))
    return " ".join(words)


def house_number(number, unit, country):
    """Numer domu tak, jak pisze się go w danym kraju (Czechy 2082/26, Niemcy 70B). Numery mieszkań pomijamy."""
    number, unit = str(number or "").strip(), str(unit or "").strip()
    if unit and country == "CZ" and number:
        return f"{number}/{unit}"
    if unit and country in ("DE", "NL") and re.fullmatch(r"[A-Za-z]", unit):
        return number + unit
    return number


def raw_city(levels, postal, country):
    levels = [value for value in levels if value]
    if country == "NO" and postal:
        return postal
    if country == "SK" and len(levels) > 1:
        return levels[1]
    if country == "AT" and levels:
        return levels[0]
    return levels[-1] if levels else postal or ""


_LT_ENDINGS = ("iaus", "aus", "ies", "ių", "io", "os", "ės", "ų", "o", "s")


class Localities:
    """Miejscowości z okolicy: właściwa nazwa („Kaunas” zamiast „Kauno m.”) i nazwa polska („Kowno”)."""

    def __init__(self, rows=()):
        self.cells, self.memory = {}, {}
        for lat, lon, name, polish, kind in rows:
            self.cells.setdefault((math.floor(lat * 5), math.floor(lon * 5)), []).append(
                (lat, lon, name, polish, kind))

    def around(self, lat, lon, reach=1):
        row, column = math.floor(lat * 5), math.floor(lon * 5)
        return [item for a in range(row - reach, row + reach + 1) for b in range(column - reach, column + reach + 1)
                for item in self.cells.get((a, b), ())]

    def name(self, raw, lat, lon, country):
        raw = " ".join(str(raw or "").split())
        if not raw:
            return ""
        key = (raw, math.floor(lat * 5), math.floor(lon * 5))
        if key in self.memory:
            return self.memory[key]
        text, stem = raw.split(",")[0], ""
        if country == "LT" and re.search(r"\s\w+\.$", raw):
            text = raw.rsplit(" ", 1)[0]
            ending = next((e for e in _LT_ENDINGS if text.endswith(e) and len(text) - len(e) >= 3), "")
            stem = text[:len(text) - len(ending)].casefold() if ending else ""
        elif country == "EE":
            text = re.sub(r"\s(linn|küla|alevik|alev|vald)$", "", raw)
        best = None
        for a, b, name, _polish, _kind in self.around(lat, lon):
            folded = name.casefold()
            if folded == text.casefold() or stem and folded.startswith(stem) and len(folded) <= len(stem) + 4:
                score = distance(lat, lon, a, b)
                if best is None or score < best[0]:
                    best = (score, name)
        value = best[1] if best else (raw if stem else nice_case(text))
        self.memory[key] = value
        return value


def distance(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin(math.radians(lat2 - lat1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1, math.sqrt(a)))


def set_spelling(value):
    """Pisownia miejscowości: „local” (Kaunas), „pl” (Kowno), „both” (Kaunas (Kowno))."""
    global _SPELLING
    _SPELLING = value if value in ("local", "pl", "both") else "local"


def spelling():
    return _SPELLING


def spell(name, polish):
    if not polish or polish == name or _SPELLING == "local":
        return name
    return polish if _SPELLING == "pl" else f"{name} ({polish})"


# ---------------------------------------------------------------------------------------------- geometria
def _wkb_point(blob):
    order = "<" if blob[0] == 1 else ">"
    lon, lat = struct.unpack_from(order + "dd", blob, 5)
    return round(lat, 6), round(lon, 6)


def _wkb_line(blob):
    """[(lat, lon)] linii WKB; inne geometrie → []."""
    order = "<" if blob[0] == 1 else ">"
    kind, count = struct.unpack_from(order + "II", blob, 1)
    if kind % 1000 != 2:
        return []
    values = struct.unpack_from(f"{order}{2 * count}d", blob, 9)
    return list(zip(values[1::2], values[0::2]))


def _wkb_rings(blob):
    """Linie i pierścienie wielokątów WKB: [(czy wielokąt, [(lat, lon)…])]."""
    out = []

    def read(at):
        order = "<" if blob[at] == 1 else ">"
        kind = struct.unpack_from(order + "I", blob, at + 1)[0] % 1000
        at += 5
        if kind == 1:
            return at + 16
        count = struct.unpack_from(order + "I", blob, at)[0]
        at += 4
        if kind in (2, 3):
            for _ in range(1 if kind == 2 else count):
                size = count
                if kind == 3:
                    size = struct.unpack_from(order + "I", blob, at)[0]
                    at += 4
                values = struct.unpack_from(f"{order}{2 * size}d", blob, at)
                at += 16 * size
                out.append((kind == 3, list(zip(values[1::2], values[0::2]))))
            return at
        for _ in range(count):
            at = read(at)
        return at
    try:
        read(0)
    except (struct.error, IndexError):
        return []
    return out


def _contains(rings, lat, lon):
    inside = False
    for closed, ring in rings:
        if closed:
            for (y1, x1), (y2, x2) in zip(ring, ring[1:]):
                if (y1 > lat) != (y2 > lat) and lon < x1 + (lat - y1) * (x2 - x1) / (y2 - y1):
                    inside = not inside
    return inside


def _pack_line(points):
    """Kształt ulicy jako liczby całkowite (0,00001° ≈ 1 m) względem pierwszego punktu."""
    lat0, lon0 = points[0]
    values = array("h")
    for lat, lon in points[1:]:
        values.append(max(-32768, min(32767, round((lat - lat0) * 1e5))))
        values.append(max(-32768, min(32767, round((lon - lon0) * 1e5))))
    if struct.pack("=H", 1) != struct.pack("<H", 1):
        values.byteswap()
    return values.tobytes()


def _unpack_line(lat0, lon0, blob):
    values = array("h")
    values.frombytes(blob)
    if struct.pack("=H", 1) != struct.pack("<H", 1):
        values.byteswap()
    return [(lat0, lon0)] + [(lat0 + a / 1e5, lon0 + b / 1e5) for a, b in zip(values[0::2], values[1::2])]


def _thin(points, limit=4.0):
    """Upraszcza linię (Douglas–Peucker, 4 m), żeby kształty ulic zajmowały mało miejsca."""
    if len(points) < 3:
        return points
    scale = math.cos(math.radians(points[0][0]))
    keep, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        worst, index = limit, 0
        for i in range(first + 1, last):
            off = _to_segment(points[i], points[first], points[last], scale)
            if off > worst:
                worst, index = off, i
        if index:
            keep.add(index)
            stack += [(first, index), (index, last)]
    return [points[i] for i in sorted(keep)]


def _to_segment(p, a, b, scale):
    ax, ay = (a[1] - p[1]) * 111320 * scale, (a[0] - p[0]) * 111320
    dx, dy = (b[1] - a[1]) * 111320 * scale, (b[0] - a[0]) * 111320
    length = dx * dx + dy * dy
    t = max(0, min(1, -(ax * dx + ay * dy) / length)) if length else 0
    return math.hypot(ax + t * dx, ay + t * dy)


def _pieces_of(points, limit=0.01):
    """Długa droga dzielona na odcinki do ok. 1 km — szukanie po pierwszym punkcie zostaje proste."""
    out, current = [], [points[0]]
    for before, point in zip(points, points[1:]):
        steps = max(1, math.ceil(max(abs(point[0] - before[0]), abs(point[1] - before[1])) / limit))
        for step in range(1, steps + 1):
            here = (before[0] + (point[0] - before[0]) * step / steps, before[1] + (point[1] - before[1]) * step / steps)
            if max(abs(here[0] - current[0][0]), abs(here[1] - current[0][1])) > limit and len(current) > 1:
                out.append(current)
                current = [current[-1]]
            current.append(here)
    out.append(current)
    return out


# ---------------------------------------------------------------------------------------------- pliki na dysku
_SCHEMA = """
CREATE TABLE IF NOT EXISTS info(key TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS miejscowosci(lat REAL, lon REAL, name TEXT, pl TEXT, kind TEXT,
    PRIMARY KEY(lat, lon, name)) WITHOUT ROWID;
"""
_SCHEMA_ADDRESSES = """
CREATE TABLE IF NOT EXISTS ulice(id INTEGER PRIMARY KEY, street TEXT, city TEXT, UNIQUE(street, city));
CREATE TABLE IF NOT EXISTS punkty(lat REAL, lon REAL, s INTEGER, number TEXT, PRIMARY KEY(lat, lon, s, number)) WITHOUT ROWID;
CREATE VIEW IF NOT EXISTS addresses AS SELECT p.lat AS lat, p.lon AS lon, u.city AS city, u.street AS street,
    p.number AS number FROM punkty p CROSS JOIN ulice u ON u.id = p.s;
"""
_SCHEMA_NAMES = """
CREATE TABLE IF NOT EXISTS nazwy(id INTEGER PRIMARY KEY, name TEXT, pl TEXT, UNIQUE(name, pl));
CREATE TABLE IF NOT EXISTS miejsca(lat REAL, lon REAL, n INTEGER, kind TEXT, PRIMARY KEY(lat, lon, n, kind)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS duze(lat1 REAL, lon1 REAL, lat2 REAL, lon2 REAL, n INTEGER, kind TEXT,
    PRIMARY KEY(lat1, lon1, lat2, lon2, n, kind)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS brzegi(lat REAL, lon REAL, n INTEGER, kind TEXT, shape BLOB,
    PRIMARY KEY(lat, lon, n, shape)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS ulice_kraju(lat1 INTEGER, lon1 INTEGER, lat2 INTEGER, lon2 INTEGER, n INTEGER,
    PRIMARY KEY(lat1, lon1, lat2, lon2, n)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS drogi(lat REAL, lon REAL, n INTEGER, shape BLOB, PRIMARY KEY(lat, lon, n, shape)) WITHOUT ROWID;
"""
_SCHEMA_AREAS = """
CREATE TABLE IF NOT EXISTS obszary(kind TEXT, lat1 REAL, lon1 REAL, lat2 REAL, lon2 REAL, release TEXT, day TEXT);
"""

# rodzaje obiektów z mapy: (pierwszeństwo, największa odległość w metrach)
PARKS = {"park", "zoo", "theme_park"}
PLACE_KINDS = {
    "park": (0, 90), "zoo": (0, 90), "theme_park": (0, 90),
    "peak": (0, 400), "volcano": (0, 1500), "saddle": (0, 400), "waterfall": (0, 300), "lake": (0, 800),
    "reservoir": (0, 800), "lagoon": (1, 800), "fjord": (1, 1500), "glacier": (0, 1500), "cave_entrance": (1, 250),
    "beach": (1, 400), "cape": (1, 400), "island": (2, 0), "islet": (1, 300), "cliff": (2, 300), "bay": (2, 800),
    "hill": (1, 500), "valley": (2, 800), "ridge": (2, 800), "wood": (3, 100), "forest": (3, 100), "strait": (3, 800),
    "river": (4, 200), "canal": (4, 150), "hot_spring": (1, 250), "geyser": (0, 300), "spring": (4, 100),
    "pond": (4, 150), "water": (4, 150), "stream": (5, 80), "dune": (2, 300), "wetland": (4, 200),
}
KIND_NAMES = {
    "park": "park", "zoo": "zoo", "theme_park": "park rozrywki",
    "peak": "szczyt", "volcano": "wulkan", "saddle": "przełęcz", "waterfall": "wodospad", "lake": "jezioro",
    "reservoir": "zbiornik wodny", "lagoon": "laguna", "fjord": "fiord", "glacier": "lodowiec",
    "cave_entrance": "jaskinia", "beach": "plaża", "cape": "przylądek", "island": "wyspa", "islet": "wysepka",
    "cliff": "klif", "bay": "zatoka", "hill": "wzgórze", "valley": "dolina", "ridge": "grzbiet", "wood": "las",
    "forest": "las", "strait": "cieśnina", "river": "rzeka", "canal": "kanał", "hot_spring": "gorące źródło",
    "geyser": "gejzer", "spring": "źródło", "pond": "staw", "water": "woda", "stream": "potok", "dune": "wydma",
    "wetland": "mokradło",
}
TOWN_KINDS = {"city": 6000, "town": 2500, "village": 800, "hamlet": 0}  # przewaga w metrach większej miejscowości


def default_folder():
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "GPS Renamer" / "Dane zagraniczne"


def size_mb(count):
    return round(count / 1e6, 1) if count < 9.95e6 else round(count / 1e6)


def _in_box(lat, lon, box):
    return box[0] <= lon <= box[2] and box[1] <= lat <= box[3]


def _box_around(lat, lon, meters):
    dlat = meters / 111000
    dlon = dlat / max(0.05, math.cos(math.radians(lat)))
    return lon - dlon, lat - dlat, lon + dlon, lat + dlat


def _gap(lat, lon, lat1, lon1, lat2, lon2):
    """Odległość punktu od prostokąta (0 = w środku)."""
    return distance(lat, lon, min(max(lat, lat1), lat2), min(max(lon, lon1), lon2))


class _Writer:
    """Zapis wierszy zbioru do SQLite (wspólny dla okolic i całych krajów)."""

    def __init__(self, db):
        self.db = db
        self.ids = {}

    def _id(self, table, a, b):
        key = (table, a, b)
        if key not in self.ids:
            columns = "street, city" if table == "ulice" else "name, pl"
            left, right = columns.split(", ")
            self.db.execute(f"INSERT OR IGNORE INTO {table}({columns}) VALUES (?, ?)", (a, b))
            self.ids[key] = self.db.execute(f"SELECT id FROM {table} WHERE {left} = ? AND {right} = ?",
                                            (a, b)).fetchone()[0]
        return self.ids[key]

    def addresses(self, table, places, keep, country=""):
        rows = []
        columns = [table[name].to_pylist() for name in COLUMNS["address"]]
        for street, number, unit, postal, levels, nation, blob in zip(*columns):
            if country and nation != country or not blob:
                continue
            lat, lon = _wkb_point(blob)
            if not keep(lat, lon):
                continue
            number = house_number(number, unit, nation)
            if not number:
                continue
            city = places.name(raw_city([v["value"] for v in levels or ()], postal, nation), lat, lon, nation)
            rows.append((lat, lon, self._id("ulice", nice_case(street), city), number))
        self.db.executemany("INSERT OR IGNORE INTO punkty VALUES (?,?,?,?)", rows)
        return len(rows)

    def places(self, table, kind, keep, around=None):
        """around — prostokąt okolicy zdjęcia: duże jeziora i zatoki zapisujemy wtedy z prawdziwą linią brzegu.
        Dla całego kraju kształtów nie ma, więc bardzo duże obiekty pomijamy (sam prostokąt by kłamał)."""
        small, big, towns, shores = [], [], [], []
        data = table.to_pylist()
        for row in data:
            names, box = row.get("names") or {}, row.get("bbox")
            name = " ".join(str(names.get("primary") or "").split())
            what = row.get("class") or ""
            if not name or not box:
                continue
            south, north, west, east = box["ymin"], box["ymax"], box["xmin"], box["xmax"]
            lat, lon = round((south + north) / 2, 6), round((west + east) / 2, 6)
            common = names.get("common") or ()
            polish = dict(common).get("pl") or ""
            if kind == "division":
                if what in TOWN_KINDS and row.get("subtype") == "locality" and keep(lat, lon):
                    towns.append((lat, lon, name, polish if polish != name else "", what))
                continue
            if what not in PLACE_KINDS:
                continue
            if kind == "land_use":
                cells = self._park_cells(row, around)
                if cells or keep(lat, lon):
                    ident = self._id("nazwy", name, polish if polish != name else "")
                    small += [(a, b, ident, what) for a, b in cells or [(lat, lon)]]
                continue
            large = north - south > 0.004 or east - west > 0.006
            if not (keep(lat, lon) or large and keep(None, (west, south, east, north))):
                continue
            if large and around is None and (north - south > 0.05 or east - west > 0.08):
                continue
            pieces, inside = [], False
            if large and around is not None:
                rings = _wkb_rings(row.get("geometry") or b"")
                west_, south_, east_, north_ = around
                inside = _contains(rings, (south_ + north_) / 2, (west_ + east_) / 2)
                if north - south < 5:  # linia brzegu tylko w okolicy zdjęcia (kontynenty i oceany odpadają)
                    for _closed, ring in rings:
                        current = []
                        for before, point in zip(ring, ring[1:]):
                            if _meets((min(before[1], point[1]), min(before[0], point[0]), max(before[1], point[1]),
                                       max(before[0], point[0])), around):
                                current = current or [before]
                                current.append(point)
                            elif current:
                                pieces.append(current)
                                current = []
                        if current:
                            pieces.append(current)
                if not pieces and not inside:
                    continue
            ident = self._id("nazwy", name, polish if polish != name else "")
            if pieces and what != "island":
                for line in pieces:
                    for piece in _pieces_of(line):
                        piece = _thin(piece)
                        a, b = round(piece[0][0], 5), round(piece[0][1], 5)
                        shores.append((a, b, ident, what, _pack_line([(a, b), *piece[1:]])))
            elif large and around is not None:
                if inside:  # zdjęcie na wyspie albo na środku jeziora
                    big.append((round(around[1], 5), round(around[0], 5), round(around[3], 5), round(around[2], 5), ident, what))
            elif large:
                big.append((round(south, 5), round(west, 5), round(north, 5), round(east, 5), ident, what))
            else:
                small.append((lat, lon, ident, what))
        self.db.executemany("INSERT OR REPLACE INTO miejscowosci VALUES (?,?,?,?,?)", towns)
        if kind == "division":
            return len(towns)
        self.db.executemany("INSERT OR IGNORE INTO miejsca VALUES (?,?,?,?)", small)
        self.db.executemany("INSERT OR IGNORE INTO duze VALUES (?,?,?,?,?,?)", big)
        self.db.executemany("INSERT OR IGNORE INTO brzegi VALUES (?,?,?,?,?)", shores)
        return len(small) + len(big) + len(shores)

    @staticmethod
    def _park_cells(row, around):
        """Punkty co ok. 110 m wewnątrz parku (w okolicy zdjęcia) — wystarczą, by wiedzieć, że zdjęcie jest w parku."""
        rings = _wkb_rings(row.get("geometry") or b"")
        box, out = row["bbox"], []
        south, north = max(box["ymin"], around[1]), min(box["ymax"], around[3])
        west, east = max(box["xmin"], around[0]), min(box["xmax"], around[2])
        for y in range(math.ceil(south * 1000), math.floor(north * 1000) + 1):
            for x in range(math.ceil(west * 500), math.floor(east * 500) + 1):
                if _contains(rings, y / 1000, x / 500):
                    out.append((y / 1000, x / 500))
        return out

    def streets(self, table, keep):
        """Ulice całego kraju: nazwa i prostokąt odcinka (po 0,0001°, ok. 10 m) — bez dokładnego kształtu."""
        rows = set()
        columns = (table["names"].to_pylist(), table["subtype"].to_pylist(), table["bbox"].to_pylist())
        for names, subtype, box in zip(*columns):
            name = " ".join(str((names or {}).get("primary") or "").split())
            if not name or subtype != "road" or not box or box["ymax"] - box["ymin"] > 0.03 or box["xmax"] - box["xmin"] > 0.05:
                continue
            if keep((box["ymin"] + box["ymax"]) / 2, (box["xmin"] + box["xmax"]) / 2):
                rows.add((round(box["ymin"] * 1e4), round(box["xmin"] * 1e4), round(box["ymax"] * 1e4),
                          round(box["xmax"] * 1e4), self._id("nazwy", name, "")))
        self.db.executemany("INSERT OR IGNORE INTO ulice_kraju VALUES (?,?,?,?,?)", rows)
        return len(rows)

    def roads(self, table, keep):
        rows = []
        for item in table.to_pylist():
            name = " ".join(str((item.get("names") or {}).get("primary") or "").split())
            if not name or item.get("subtype") != "road" or not item.get("geometry"):
                continue
            line = _wkb_line(item["geometry"])
            if len(line) < 2:
                continue
            ident = None
            for piece in _pieces_of(line):
                if not (keep(*piece[0]) or keep(*piece[-1])):
                    continue
                if ident is None:
                    ident = self._id("nazwy", name, "")
                piece = _thin(piece)
                lat, lon = round(piece[0][0], 5), round(piece[0][1], 5)
                rows.append((lat, lon, ident, _pack_line([(lat, lon), *piece[1:]])))
        self.db.executemany("INSERT OR IGNORE INTO drogi VALUES (?,?,?,?)", rows)
        return len(rows)


class _Shape:
    """Kraj jako kratki 0,1° (z zapasem przy granicy) — szybkie „czy to w tym kraju”."""

    def __init__(self, country):
        self.rings = [(box, ring) for _name, iso, box, ring, _area in _load(default_borders_path())
                      if iso == country and box[0] > -32 and box[1] > 27 and box[2] < 46]
        if not self.rings:
            raise ValueError("Nieznany kraj.")
        self.cells = {}
        self.box = (min(b[0] for b, _ in self.rings) - 0.1, min(b[1] for b, _ in self.rings) - 0.1,
                    max(b[2] for b, _ in self.rings) + 0.1, max(b[3] for b, _ in self.rings) + 0.1)
        self.edges = set()
        for _box, ring in self.rings:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
                steps = max(1, math.ceil(max(abs(x2 - x1), abs(y2 - y1)) / 0.05))
                for step in range(steps + 1):
                    column, row = (math.floor((x1 + (x2 - x1) * step / steps) * 10),
                                   math.floor((y1 + (y2 - y1) * step / steps) * 10))
                    self.edges.add((row, column))

    def cell(self, row, column):
        key = (row, column)
        if key not in self.cells:
            lat, lon = (row + .5) / 10, (column + .5) / 10
            self.cells[key] = key in self.edges or any(
                box[0] <= lon <= box[2] and box[1] <= lat <= box[3] and _inside(lon, lat, ring)
                for box, ring in self.rings)
        return self.cells[key]

    def __call__(self, lat, lon):
        if lat is None:
            return self.meets(lon)
        return self.cell(math.floor(lat * 10), math.floor(lon * 10))

    def meets(self, area):
        """Czy prostokąt zahacza o kraj (duże prostokąty: tylko porównanie zasięgów)."""
        if not _meets(area, self.box):
            return False
        rows = range(math.floor(area[1] * 10), math.floor(area[3] * 10) + 1)
        columns = range(math.floor(area[0] * 10), math.floor(area[2] * 10) + 1)
        if len(rows) * len(columns) > 4000:
            return True
        return any(self.cell(a, b) for a in rows for b in columns)


class ForeignData:
    """Dane zagraniczne w jednym katalogu użytkownika."""

    def __init__(self, folder=None, get=http_get, online=True):
        self.folder = Path(folder) if folder else default_folder()
        self.online = online
        self.catalog = Catalog(self.folder, get)
        self.seen = set()  # kraje, z których są zdjęcia w tej sesji — na górze listy w oknie „Dane zagraniczne”

    # ------------------------------------------------------------------ co jest na dysku
    @staticmethod
    def file_name(country, what):
        return f"{country} {COUNTRIES.get(country, (country,))[0]} - {what}.sqlite"

    def path(self, country, what):
        return self.folder / self.file_name(country, what)

    def downloaded(self):
        """[(kod, „adresy”/„nazwy”, bajty na dysku, data)] pobranych krajów."""
        out = []
        for path in sorted(self.folder.glob("?? * - *.sqlite")):
            match = re.fullmatch(r"([A-Z]{2}) .+ - (adresy|nazwy)\.sqlite", path.name)
            if match:
                info = path.stat()
                out.append((match.group(1), match.group(2), info.st_size, datetime.fromtimestamp(info.st_mtime)))
        return out

    def used(self):
        """(cały katalog, okolice zdjęć, spis zbioru) w bajtach."""
        def weigh(paths):
            total = 0
            for path in paths:
                try:
                    total += path.stat().st_size if path.is_file() else 0
                except OSError:
                    pass
            return total
        index = weigh(self.folder.glob(f"{INDEX_FOLDER}/*"))
        area = weigh([self.folder / AREA_FILE])
        return weigh(self.folder.glob("*")) + index, area, index

    def free(self):
        """Wolne miejsce na dysku z katalogiem (bajty)."""
        path = self.folder
        while not path.exists() and path.parent != path:
            path = path.parent
        return shutil.disk_usage(path).free

    def remove(self, country, what):
        self.path(country, what).unlink(missing_ok=True)

    def clear_areas(self):
        (self.folder / AREA_FILE).unlink(missing_ok=True)

    def databases(self, what="adresy"):
        """Pliki z danymi: pobrane kraje, a na końcu okolice zdjęć."""
        files = sorted(self.folder.glob(f"?? * - {what}.sqlite"))
        area = self.folder / AREA_FILE
        return files + ([area] if area.is_file() else [])

    def write_readme(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / "CZYTAJ - co tu jest.txt").write_text(
            "Katalog programu GPS Renamer: adresy i nazwy miejsc poza Polską.\n\n"
            "• „LT Litwa - adresy.sqlite” – wszystkie adresy kraju (numery domów), pobrane przyciskiem w programie.\n"
            "• „LT Litwa - nazwy.sqlite” – nazwy ulic, miejscowości, jezior i szczytów.\n"
            f"• „{AREA_FILE}” – małe fragmenty wokół Twoich zdjęć, pobierane same.\n"
            f"• „{INDEX_FOLDER}” – spis, dzięki któremu program pobiera tylko potrzebne fragmenty.\n\n"
            "Każdy plik można usunąć (najlepiej w programie: Ustawienia › Zagranica). Program pobierze go w razie "
            "potrzeby jeszcze raz.\n\n"
            "Źródło: Overture Maps Foundation, overturemaps.org. Adresy: rejestry państwowe poszczególnych krajów "
            "(wykaz i licencje: docs.overturemaps.org/attribution).\n"
            "Nazwy ulic, wód i terenu: © współtwórcy OpenStreetMap, licencja ODbL.\n", encoding="utf-8")

    # ------------------------------------------------------------------ okolica zdjęcia
    def _areas(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        if not (self.folder / AREA_FILE).exists():
            self.write_readme()
        db = sqlite3.connect(self.folder / AREA_FILE, timeout=30)
        db.executescript(_SCHEMA + _SCHEMA_ADDRESSES + _SCHEMA_NAMES + _SCHEMA_AREAS)
        return db

    @staticmethod
    def _covered(db, kind, lat, lon, meters):
        box = _box_around(lat, lon, meters)
        return db.execute("SELECT 1 FROM obszary WHERE kind=? AND lat1<=? AND lat2>=? AND lon1<=? AND lon2>=? LIMIT 1",
                          (kind, box[1], box[3], box[0], box[2])).fetchone() is not None

    def has_area(self, kind, lat, lon, meters=250):
        path = self.folder / AREA_FILE
        if not path.is_file():
            return False
        try:
            with closing(sqlite3.connect(path, timeout=30)) as db:
                return self._covered(db, kind, lat, lon, meters)
        except sqlite3.Error:
            return False

    def ensure_area(self, kind, lat, lon, country="", cancelled=lambda: False):
        """Dociąga okolicę punktu, jeśli jej nie ma. True = dane są na dysku (także „tu nic nie ma”)."""
        if country:
            self.seen.add(country)
        what = "adresy" if kind == "adresy" else "nazwy"
        if country and kind not in ("drogi", "nazwy") and self.path(country, what).is_file():
            return True  # kształty ulic i brzegów są tylko w okolicy zdjęcia — tę pobieramy także przy całym kraju
        need = 5000 if kind == "miejscowosci" else 250
        if self.has_area(kind, lat, lon, need):
            return True
        if not self.online:
            return False
        try:
            return self._fetch_area(kind, lat, lon, cancelled)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            self.catalog.release(refresh=True)  # wydanie wycofane — bierzemy nowsze
            return self._fetch_area(kind, lat, lon, cancelled)

    def warm(self, kinds, lat, lon, cancelled=lambda: False):
        """Pobiera naraz wszystko, czego potrzebują podane rodzaje okolic (zostaje w pamięci podręcznej) — dzięki temu
        pierwsza analiza nie czeka po kolei na każdy spis i każdy fragment."""
        kinds = [kind for kind in kinds if not self.has_area(kind, lat, lon, 5000 if kind == "miejscowosci" else 250)]
        if not kinds or not self.online:
            return
        self.catalog.release()
        pairs = [(name, _box_around(lat, lon, AREA_M[kind])) for kind in kinds for name in AREA_TYPES[kind]]

        def one(pair):
            name, box = pair
            for part in self.catalog.parts(name, box):
                if cancelled():
                    return
                (self.catalog.read(part, name) if name in ("address", "division")
                 else self.catalog.read_near(part, name, box))
        with ThreadPoolExecutor(len(pairs)) as pool:
            list(pool.map(one, pairs))

    def _fetch_area(self, kind, lat, lon, cancelled):
        with _LOCK:
            if self.has_area(kind, lat, lon, 5000 if kind == "miejscowosci" else 250):
                return True
            if kind == "adresy":
                self._fetch_area("miejscowosci", lat, lon, cancelled)
            box = _box_around(lat, lon, AREA_M[kind])
            types = AREA_TYPES[kind]
            jobs = [(name, part) for name in types for part in self.catalog.parts(name, box)]
            with ThreadPoolExecutor(PARALLEL) as pool:
                tables = list(pool.map(lambda job: None if cancelled() else (
                    self.catalog.read(job[1], job[0]) if job[0] in ("address", "division")
                    else self.catalog.read_near(job[1], job[0], box)), jobs))
            if cancelled():
                return False

            def keep(a, b):
                return _meets(b, box) if a is None else _in_box(a, b, box)
            with closing(self._areas()) as db, db:
                writer = _Writer(db)
                places = None
                for (name, _part), table in zip(jobs, tables):
                    if name == "address":
                        places = places or Localities(_towns(db, lat, lon, 30000))
                        writer.addresses(table, places, keep)
                    elif name == "street":
                        writer.roads(table, keep)
                    else:
                        writer.places(table, name, keep, box if name in ("water", "land_use") else None)
                db.execute("INSERT INTO obszary VALUES (?,?,?,?,?,?,?)", (
                    kind, box[1], box[0], box[3], box[2], self.catalog.state.get("release", ""),
                    datetime.now().strftime("%Y-%m-%d")))
            return True

    # ------------------------------------------------------------------ cały kraj
    def plan(self, country, what):
        """(fragmenty, bajty do pobrania) dla kraju; pobiera tylko spis zbioru."""
        shape = _Shape(country)
        jobs = []
        for kind in (("division", "address") if what == "adresy" else ("division", "water", "land", "street")):
            for part in self.catalog.parts(kind, shape.box, country if kind in ("address", "division") else ""):
                if shape.meets(part[2]):
                    jobs.append((kind, part))
        return shape, jobs, sum(end - start for _kind, part in jobs for start, end in part[3])

    def download_country(self, country, what, progress=lambda done, total: None, cancelled=lambda: False, plan=None):
        """Pobiera kraj do jednego pliku; plik pojawia się dopiero, gdy jest kompletny. Zwraca liczbę wpisów."""
        shape, jobs, total = plan or self.plan(country, what)
        self.write_readme()
        target = self.path(country, what)
        temp = target.with_name(target.name + ".pobieranie")
        temp.unlink(missing_ok=True)
        done = count = 0
        try:
            with closing(sqlite3.connect(temp)) as db:
                db.execute("PRAGMA journal_mode=OFF")
                db.execute("PRAGMA synchronous=OFF")
                db.execute("PRAGMA cache_size=-200000")
                db.executescript(_SCHEMA + (_SCHEMA_ADDRESSES if what == "adresy" else _SCHEMA_NAMES))
                writer, places = _Writer(db), None

                def fetch(job):
                    if cancelled():
                        raise Cancelled("Przerwano pobieranie.")
                    return job, self.catalog.read(job[1], job[0])
                progress(0, total)
                with ThreadPoolExecutor(PARALLEL) as pool:
                    for start in range(0, len(jobs), PARALLEL * 2):  # po kilkanaście — mało pamięci
                        for (kind, part), table in pool.map(fetch, jobs[start:start + PARALLEL * 2]):
                            if cancelled():
                                raise Cancelled("Przerwano pobieranie.")
                            if kind == "address":
                                places = places or Localities(db.execute("SELECT lat,lon,name,pl,kind FROM miejscowosci"))
                                count += writer.addresses(table, places, lambda _a, _b: True, country)
                            elif kind == "street":
                                count += writer.streets(table, shape)
                            else:
                                added = writer.places(table, kind, shape)
                                count += added if what == "nazwy" else 0
                            done += sum(end - begin for begin, end in part[3])
                            progress(min(done, total), total)
                if not count:
                    raise ValueError("Zbiór nie ma danych dla tego kraju.")
                db.executemany("INSERT OR REPLACE INTO info VALUES (?,?)", (
                    ("kraj", country), ("rodzaj", what), ("wydanie", self.catalog.state.get("release", "")),
                    ("wpisy", str(count)), ("pobrano", datetime.now().isoformat(timespec="seconds"))))
                db.commit()
                db.execute("VACUUM")
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
        return count

    # ------------------------------------------------------------------ odpowiedzi
    def _open(self, what):
        for path in self.databases(what):
            try:
                with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)) as db:
                    yield db
            except sqlite3.Error:
                continue

    def polish(self, name, lat, lon):
        """Polska nazwa miejscowości w tej okolicy albo ""."""
        for what in ("nazwy", "adresy"):
            for db in self._open(what):
                try:
                    for row in _towns(db, lat, lon, 30000):
                        if row[2] == name and row[3]:
                            return row[3]
                except sqlite3.Error:
                    continue
        return ""

    def town(self, lat, lon):
        """Najbliższa miejscowość z mapy: (nazwa miejscowa, nazwa polska). Większe miasto ma pierwszeństwo."""
        best = None
        for what in ("nazwy", "adresy"):
            for db in self._open(what):
                try:
                    rows = _towns(db, lat, lon, 12000)
                except sqlite3.Error:
                    continue
                for a, b, name, polish, kind in rows:
                    meters = distance(lat, lon, a, b)
                    score = max(0, meters - TOWN_KINDS.get(kind, 0)) + meters / 1000
                    if meters <= 12000 and (best is None or score < best[0]):
                        best = (score, name, polish)
        return (best[1], best[2]) if best else ("", "")

    def streets(self, lat, lon, meters=100):
        """[(ulica, metry)] — najbliższe nazwane ulice i drogi, bez powtórzeń. Gdy nie ma dokładnych kształtów
        z okolicy zdjęcia, odległość jest przybliżona (prostokąty odcinków z pliku całego kraju)."""
        found = {}
        exact = self.has_area("drogi", lat, lon, meters)
        dlat = 0.0102 + meters / 111000
        dlon = 0.0102 + meters / 111000 / max(0.05, math.cos(math.radians(lat)))
        scale = math.cos(math.radians(lat))
        for db in self._open("nazwy"):
            try:
                rows = db.execute("SELECT d.lat, d.lon, d.shape, n.name FROM drogi d CROSS JOIN nazwy n ON n.id=d.n "
                                  "WHERE d.lat BETWEEN ? AND ? AND d.lon BETWEEN ? AND ?",
                                  (lat - dlat, lat + dlat, lon - dlon, lon + dlon)).fetchall()
            except sqlite3.Error:
                continue
            for a, b, shape, name in rows:
                line = _unpack_line(a, b, shape)
                off = min((_to_segment((lat, lon), p, q, scale) for p, q in zip(line, line[1:])), default=math.inf)
                if off <= meters and off < found.get(name, math.inf):
                    found[name] = off
        if not exact:
            y, x = lat * 1e4, lon * 1e4
            dy, dx = meters / 11.1, meters / 11.1 / max(0.05, scale)
            for db in self._open("nazwy"):
                try:
                    rows = db.execute("SELECT u.lat1, u.lon1, u.lat2, u.lon2, n.name FROM ulice_kraju u CROSS JOIN nazwy n "
                                      "ON n.id=u.n WHERE u.lat1 BETWEEN ? AND ? AND u.lat2>=? AND u.lon1<=? AND u.lon2>=?",
                                      (y - dy - 300, y + dy, y - dy, x + dx, x - dx)).fetchall()
                except sqlite3.Error:
                    continue
                for a, b, c, d, name in rows:
                    # odcinek ukośny: im szerszy prostokąt, tym mniej pewne — dodajemy ćwierć krótszego boku
                    spread = min((c - a) * 11.1, (d - b) * 11.1 * scale) / 4
                    off = _gap(lat, lon, a / 1e4, b / 1e4, c / 1e4, d / 1e4) + spread
                    if off <= meters and off < found.get(name, math.inf):
                        found[name] = off
        return sorted(found.items(), key=lambda item: item[1])

    def places(self, lat, lon):
        """[(nazwa, nazwa polska, rodzaj, metry)] — jeziora, szczyty, zatoki… od najważniejszych."""
        found = {}
        dlat = 1500 / 111000
        dlon = dlat / max(0.05, math.cos(math.radians(lat)))
        scale = math.cos(math.radians(lat))
        exact = self.has_area("nazwy", lat, lon)
        for db in self._open("nazwy"):
            path_name = Path(db.execute("PRAGMA database_list").fetchone()[2]).name
            try:
                rows = db.execute("SELECT m.lat, m.lon, m.lat, m.lon, n.name, n.pl, m.kind FROM miejsca m "
                                  "CROSS JOIN nazwy n ON n.id=m.n WHERE m.lat BETWEEN ? AND ? AND m.lon BETWEEN ? AND ?",
                                  (lat - dlat, lat + dlat, lon - dlon, lon + dlon)).fetchall()
                rows += db.execute("SELECT d.lat1, d.lon1, d.lat2, d.lon2, n.name, n.pl, d.kind FROM duze d "
                                   "CROSS JOIN nazwy n ON n.id=d.n WHERE d.lat1<=? AND d.lat2>=? AND d.lon1<=? AND d.lon2>=?",
                                   (lat + dlat, lat - dlat, lon + dlon, lon - dlon)).fetchall()
            except sqlite3.Error:
                continue
            for a, b, c, d, name, polish, kind in rows:
                rank, limit = PLACE_KINDS.get(kind, (9, 0))
                meters = _gap(lat, lon, a, b, c, d)
                if meters > limit:
                    continue
                if exact and (c - a, d - b) != (0, 0) and d - b < 0.08 and path_name != AREA_FILE:
                    continue  # jest dokładna okolica — prostokąty z pliku kraju niepotrzebne
                if not exact and kind in ("river", "stream", "canal") and max(c - a, d - b) > 0.02:
                    continue  # prostokąt długiej rzeki nic nie mówi o miejscu zdjęcia
                # w prostokącie dużego obiektu: mniejszy (jezioro) przed większym (fiord, wyspa)
                score = (rank, meters + (c - a + d - b) * 1000)
                if name not in found or score < found[name][0]:
                    found[name] = (score, polish, kind, meters)
            try:
                rows = db.execute("SELECT b.lat, b.lon, b.shape, n.name, n.pl, b.kind FROM brzegi b CROSS JOIN nazwy n "
                                  "ON n.id=b.n WHERE b.lat BETWEEN ? AND ? AND b.lon BETWEEN ? AND ?",
                                  (lat - dlat - .011, lat + dlat + .011, lon - dlon - .011, lon + dlon + .011)).fetchall()
            except sqlite3.Error:
                continue
            for a, b, shape, name, polish, kind in rows:
                rank, limit = PLACE_KINDS.get(kind, (9, 0))
                line = _unpack_line(a, b, shape)
                meters = min((_to_segment((lat, lon), p, q, scale) for p, q in zip(line, line[1:])), default=math.inf)
                if meters <= limit and (name not in found or (rank, meters) < found[name][0]):
                    found[name] = ((rank, meters), polish, kind, meters)
        return [(name, polish, kind, meters) for name, (_s, polish, kind, meters)
                in sorted(found.items(), key=lambda item: item[1][0])]


def _towns(db, lat, lon, meters):
    dlat = meters / 111000
    dlon = dlat / max(0.05, math.cos(math.radians(lat)))
    return db.execute("SELECT lat, lon, name, pl, kind FROM miejscowosci WHERE lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?",
                      (lat - dlat, lat + dlat, lon - dlon, lon + dlon)).fetchall()


def country_code(lat, lon, borders=None):
    """Kod kraju punktu („LT”) albo "" (morze, brak danych)."""
    name = country_at(lat, lon, borders or default_borders_path())
    if not name:
        return ""
    return next((iso for title, iso, *_rest in _load(borders or default_borders_path()) if title == name), "")


def from_settings(settings):
    """ForeignData według ustawień użytkownika (katalog, automatyczne pobieranie, pisownia) — jeden na katalog."""
    set_spelling(settings.get("foreign_spelling", "local"))
    folder = str(settings.get("foreign_folder") or default_folder())
    if folder not in _SHARED:
        _SHARED[folder] = ForeignData(folder)
    _SHARED[folder].online = bool(settings.get("foreign_auto", True))
    return _SHARED[folder]


def shared():
    """Dane w ostatnio używanym katalogu — dla okien, które nie znają ustawień."""
    return next(reversed(_SHARED.values()), None) or from_settings({})


def abroad(lat, lon):
    """Kod kraju obsługiwanego przez moduł zagraniczny albo "" (Polska, morze, kraj spoza listy)."""
    code = country_code(lat, lon)
    return code if code in COUNTRIES else ""


def respeller(database):
    """Funkcja zamieniająca nazwę miejscowości z pliku na wybraną pisownię (Kaunas → Kowno)."""
    if _SPELLING == "local":
        return lambda name: name
    try:
        with closing(sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True, timeout=30)) as db:
            polish = dict(db.execute("SELECT name, pl FROM miejscowosci WHERE pl <> ''"))
    except sqlite3.Error:
        polish = {}
    return lambda name: spell(name, polish.get(name, ""))


def is_foreign_file(path):
    name = Path(path).name
    return name == AREA_FILE or name.endswith(" - adresy.sqlite")


def suggest(data, lat, lon):
    """Propozycje bez numeru domu: najbliższe ulice i nazwy miejsc — [((miejscowość, nazwa, ""), metry, źródło)]."""
    town = spell(*data.town(lat, lon))
    out = [((town, street, ""), round(meters, 1), "ulica") for street, meters in data.streets(lat, lon)[:3]]
    out += [((town, spell(name, polish), ""), round(meters, 1), KIND_NAMES.get(kind, "miejsce"))
            for name, polish, kind, meters in data.places(lat, lon)[:3]]
    return tuple(out)
