# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Lista obiektów (budynków) do udokumentowania — GPS Renamer (od wersji 12.0).

Wczytuje tabelę Excel/CSV, sam rozpoznaje potrzebne kolumny, a nadmiarowe pomija.
Lista NIE zawęża konkurencji w silniku adresów: służy do oznaczeń, porządkowania propozycji,
„★ Zalecanego wyboru” i kontroli kompletności projektu prowadzonego przez wiele dni.
"""

import csv
import hashlib
import json
import math
import os
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

# ---------------------------------------------------------------- normalizacja

_STREET_PREFIX = re.compile(r"^(ul|ulica|al|aleja|aleje|pl|plac|os|osiedle|rondo)\.?\s+")
_TITLE = re.compile(r"\b(gen|marsz|ks|kard|bp|św|sw|kpt|mjr|płk|plk|por|ppłk|dr|prof|im|bł|bl)\.?\s+")


def fold(text):
    """Małe litery, bez polskich znaków i nadmiarowych spacji — tylko do porównań."""
    text = unicodedata.normalize("NFKD", str(text or "")).casefold().replace("ł", "l")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.split())


def street_key(street):
    text = fold(street)
    text = _STREET_PREFIX.sub("", text)
    text = _TITLE.sub("", text)
    text = re.sub(r"[.,\"']", " ", text)
    return " ".join(text.split())


def streets_match(a, b):
    """„Mickiewicza” pasuje do „Adama Mickiewicza”, „Al. Wojska Polskiego” do „Wojska Polskiego”."""
    a, b = street_key(a), street_key(b)
    if not a or not b:
        return a == b
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    return long.endswith(" " + short) and len(short) >= 4


def number_text(value):
    """Numer jako tekst. Naprawia numery zamienione przez Excela na daty (np. „12-14” → 2014-12-01)."""
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        if value.day == 1:
            return f"{value.month}-{value.year % 100}"
        return f"{value.day}-{value.month}"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\s+", "", str(value)).upper()


def number_variants(number):
    """„12-14” → {12-14, 12, 14}; „54A-B” → {54A-B, 54A, 54B}; „7/9” → {7/9, 7, 9}."""
    number = number_text(number)
    out = {number} if number else set()
    match = re.fullmatch(r"(\d+)([A-Z]?)[-/](\d+)([A-Z]?)", number)
    if match:
        out |= {match[1] + match[2], match[3] + match[4]}
    match = re.fullmatch(r"(\d+)([A-Z])-([A-Z])", number)
    if match:
        out |= {match[1] + match[2], match[1] + match[3]}
    return out


# ---------------------------------------------------------------- wczytywanie tabeli

def _read_csv(path):
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    return list(csv.reader(text.splitlines(), delimiter=delimiter))


DOCUMENTATION_SHEET = "Dokumentacja zdjęciowa"


def _read_xlsx(path):
    from openpyxl import load_workbook
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        best = []
        for sheet in book.worksheets:
            if sheet.title == DOCUMENTATION_SHEET:  # 12.3: zakładka programu nie jest listą obiektów
                continue
            rows = [list(row) for row in sheet.iter_rows(values_only=True)]
            if len(rows) > len(best):
                best = rows
        return best
    finally:
        book.close()


def read_table(path):
    """Zwraca (nagłówki, wiersze). Pierwszy niepusty wiersz to nagłówki."""
    suffix = Path(path).suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        rows = _read_xlsx(path)
    elif suffix in {".csv", ".txt", ".tsv"}:
        rows = _read_csv(path)
    elif suffix == ".gpkg":  # 15.0: warstwa z QGIS (GeoPackage) — punkty albo obrysy
        from geopackage import read_table as read_gpkg
        headers, rows = read_gpkg(path)
        return headers, [list(row) for row in rows]
    else:
        raise ValueError("Obsługiwane są pliki Excel (.xlsx), CSV i GeoPackage (.gpkg). "
                         "Listę w PDF zapisz najpierw jako Excel.")
    rows = [row for row in rows if any(cell not in (None, "") for cell in row)]
    if len(rows) < 2:
        raise ValueError("Tabela nie zawiera danych.")
    width = max(len(row) for row in rows)
    rows = [list(row) + [None] * (width - len(row)) for row in rows]
    return [str(cell or "").strip() for cell in rows[0]], rows[1:]


# ---------------------------------------------------------------- rozpoznawanie kolumn

SYNONYMS = {
    "id": ["fid obiektu", "id obiektu", "idobiektu", "oznaczenie", "id budynku", "nr obiektu", "id", "fid"],
    "city": ["miejscowosc", "miasto", "msc", "nazwa miejscowosci", "miejscowość", "city", "town"],
    "street": ["ulica", "ul", "nazwa ulicy", "street"],
    "number": ["nr", "numer", "nr budynku", "numer budynku", "numer porzadkowy", "numerporzadkowy",
               "nr porz", "nr domu", "housenumber", "number"],
    "simc": ["idmiejscowosciteryt", "simc", "teryt simc", "kod simc", "sym"],
    "ulic": ["idulicyteryt", "ulic", "teryt ulic", "kod ulic", "sym ul"],
    "lat": ["sz geograficzna", "szerokosc geograficzna", "szerokosc", "lat", "latitude", "y wgs84"],
    "lon": ["dl geograficzna", "dlugosc geograficzna", "dlugosc", "lon", "lng", "longitude", "x wgs84"],
    "geometry": ["wkt geom", "wkt", "geometry", "geom", "the geom"],
    "units": ["hp", "liczba lokali", "lokale", "lokali"],
    "address": ["adres", "address", "adres pelny", "pelny adres"],
    # 15.0: typ obiektu — budynek, słup, szafka, studnia… (obiekty terenowe nie mają numeru budynku)
    "type": ["typ", "typ obiektu", "rodzaj", "rodzaj obiektu", "type", "kind", "kategoria"],
    # 18.1: identyfikator obiektu w programie, który przygotował listę — przenoszony bez zmian do wyników
    "ref": ["obiekt ref"],
}
# 15.0: typy obiektów — nazwa w programie i w nazwie pliku, znak na mapie. Inne wartości zostają jak są.
OBJECT_TYPES = {
    "budynek": ("budynek", "⌂"), "bud": ("budynek", "⌂"), "building": ("budynek", "⌂"),
    "slup": ("słup", "│"), "słup": ("słup", "│"), "pole": ("słup", "│"),
    "szafka": ("szafka", "▣"), "szafa": ("szafka", "▣"), "cabinet": ("szafka", "▣"),
    "studnia": ("studnia", "◎"), "studzienka": ("studnia", "◎"), "manhole": ("studnia", "◎"),
    "maszt": ("maszt", "▲"), "stacja": ("stacja", "■"), "zlacze": ("złącze", "▪"), "złącze": ("złącze", "▪"),
}


def object_type(value):
    """Typ obiektu po ludzku („słup”), "" — budynek albo brak kolumny."""
    text = " ".join(str(value or "").split())
    if not text:
        return ""
    known = OBJECT_TYPES.get(fold(text))
    name = known[0] if known else text.casefold()
    return "" if name == "budynek" else name


def type_symbol(kind):
    return next((symbol for name, symbol in OBJECT_TYPES.values() if name == kind), "◆") if kind else "⌂"
LABELS = {"id": "ID obiektu", "city": "Miejscowość", "street": "Ulica", "number": "Numer",
          "simc": "Kod TERYT miejscowości", "ulic": "Kod TERYT ulicy", "lat": "Szerokość",
          "lon": "Długość", "geometry": "Obrys (WKT)", "units": "Liczba lokali (HP)",
          "address": "Adres w jednej kolumnie", "type": "Typ obiektu", "ref": "Identyfikator zewnętrzny"}


def _header_key(text):
    return " ".join(re.sub(r"[_\-./]+", " ", fold(text)).split())


def _numeric(value):
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def detect_columns(headers, rows):
    """Zwraca {rola: indeks kolumny}. Najpierw po nagłówkach, potem po zawartości."""
    keys = [_header_key(h) for h in headers]
    found = {}
    for role, names in SYNONYMS.items():
        for name in names:
            if name in keys and keys.index(name) not in found.values():
                found[role] = keys.index(name)
                break
    sample = rows[:300]

    def share(index, test):
        values = [row[index] for row in sample if row[index] not in (None, "")]
        return (sum(1 for value in values if test(value)) / len(values)) if values else 0

    free = [i for i in range(len(headers)) if i not in found.values()]
    if "number" not in found and "address" not in found:
        for i in free:
            if share(i, lambda v: re.fullmatch(r"\d{1,4}[A-Za-z]?([-/]\d{1,4}[A-Za-z]?)?", number_text(v))) > 0.8:
                found["number"] = i
                break
    if "lat" not in found or "lon" not in found:
        for i in free:
            if "lat" not in found and share(i, lambda v: (_numeric(v) or 0) and 49 <= _numeric(v) <= 55) > 0.9:
                found["lat"] = i
            elif "lon" not in found and share(i, lambda v: (_numeric(v) or 0) and 14 <= _numeric(v) <= 24.2) > 0.9:
                found["lon"] = i
    if "address" not in found and "street" not in found:
        for i in free:
            if share(i, lambda v: re.search(r"\D+\s+\d+[A-Za-z]?\s*$", str(v))) > 0.8:
                found["address"] = i
                break
    return found


def terrain_label(kind, object_id):
    """„słup S-123” — etykieta obiektu terenowego (w nazwie pliku zamiast ulicy i numeru)."""
    object_id = str(object_id or "").strip()
    if object_id and fold(object_id).startswith(fold(kind)):
        return object_id
    return " ".join(part for part in (kind, object_id) if part)


def describe_mapping(headers, mapping):
    return ", ".join(f"{LABELS[role]} = „{headers[index]}”" for role, index in mapping.items())


def _split_address(text, default_city=""):
    text = " ".join(str(text or "").split())
    city = default_city
    if "," in text:
        first, rest = text.split(",", 1)
        city, text = first.strip(), rest.strip()
    match = re.fullmatch(r"(.*?)\s*(\d+[A-Za-z]?(?:[-/]\d+[A-Za-z]?)?)", text)
    if not match:
        return city, text, ""
    return city, match[1].strip(), match[2]


# ---------------------------------------------------------------- lista obiektów

def _haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin(math.radians(lat2 - lat1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1, math.sqrt(a)))


class ObjectList:
    def __init__(self, entries, name="", source="", mapping_text="", skipped=0):
        self.entries = entries
        self.name = name
        self.source = source
        self.mapping_text = mapping_text
        self.skipped = skipped
        self._by_number = {}
        for entry in entries:
            for variant in entry["variants"]:
                self._by_number.setdefault(variant, []).append(entry)

    # -- budowa
    @classmethod
    def from_table(cls, path, name=None, default_city=""):
        headers, rows = read_table(path)
        mapping = detect_columns(headers, rows)
        terrain_ok = "lat" in mapping and "lon" in mapping and ("type" in mapping or "id" in mapping)
        if "number" not in mapping and "address" not in mapping and not terrain_ok:
            raise ValueError("Nie rozpoznano kolumny z numerem budynku ani z pełnym adresem "
                             "(obiekty terenowe: potrzebne ID lub typ oraz współrzędne).")
        entries, skipped = [], 0
        for index, row in enumerate(rows, 2):
            def get(role):
                return row[mapping[role]] if role in mapping else None
            if "address" in mapping and "number" not in mapping:
                city, street, number = _split_address(get("address"), default_city)
            else:
                city = str(get("city") or default_city or "").strip()
                street = str(get("street") or "").strip()
                number = number_text(get("number"))
            lat, lon = _numeric(get("lat")), _numeric(get("lon"))
            if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
                lat = lon = None
            object_id = str(get("id") or "").strip()
            kind = object_type(get("type"))
            if not number:
                # 15.0: obiekt terenowy (słup, szafka…) — bez numeru budynku, ze współrzędnymi i ID.
                # Lista budynków z pustym numerem — jak dotąd pomijamy; obiekt terenowy wymaga typu
                # albo listy bez kolumn adresu (sama warstwa punktów).
                pure_terrain = "number" not in mapping and "address" not in mapping
                if lat is None or not (kind or (pure_terrain and object_id)):
                    skipped += 1
                    continue
                kind = kind or "obiekt"
                street = terrain_label(kind, object_id or f"W{index}")
            units = _numeric(get("units"))
            entries.append({
                "id": object_id or f"W{index}", "city": city, "street": street, "number": number,
                "variants": sorted(number_variants(number)), "lat": lat, "lon": lon,
                "units": int(units) if units is not None and units.is_integer() else units,
                "simc": str(get("simc") or ""), "ulic": str(get("ulic") or ""), "row": index,
                "type": kind, "ref": str(get("ref") or ""),
            })
        if not entries:
            raise ValueError("Nie znaleziono żadnego adresu z numerem ani obiektu terenowego ze współrzędnymi.")
        return cls(entries, name or Path(path).stem, str(path), describe_mapping(headers, mapping), skipped)

    @classmethod
    def from_json(cls, data):
        return cls(data["entries"], data.get("name", ""), data.get("source", ""),
                   data.get("mapping_text", ""), data.get("skipped", 0))

    def to_json(self):
        return {"version": 1, "name": self.name, "source": self.source, "mapping_text": self.mapping_text,
                "skipped": self.skipped, "entries": self.entries}

    # -- wyszukiwanie
    def match(self, city, street, number):
        """Zwraca obiekt z listy o tym adresie albo None.
        15.0: obiekt terenowy (bez numeru) — po etykiecie „słup S-123” w polu ulicy albo miejscowości."""
        if not number:
            label = fold(street or city or "")
            for entry in self.entries:
                if entry.get("type") and not entry["number"] and label and fold(entry["street"]) == label:
                    return entry
            return None
        for variant in number_variants(number):
            for entry in self._by_number.get(variant, ()):
                if entry["city"] and city and fold(entry["city"]) != fold(city):
                    continue
                if streets_match(entry["street"], street):
                    return entry
        return None

    def near(self, lat, lon, radius_m):
        out = []
        for entry in self.entries:
            if entry["lat"] is None:
                continue
            meters = _haversine(lat, lon, entry["lat"], entry["lon"])
            if meters <= radius_m:
                out.append((meters, entry))
        return sorted(out, key=lambda item: item[0])

    def label(self, entry):
        return " ".join(part for part in (entry["street"], entry["number"]) if part) or entry["city"]

    def summary(self):
        located = sum(1 for entry in self.entries if entry["lat"] is not None)
        text = f"Lista „{self.name}”: {len(self.entries)} adresów"
        if located:
            text += f", {located} ze współrzędnymi"
        if self.skipped:
            word = "wiersz" if self.skipped == 1 else ("wiersze" if self.skipped % 10 in (2, 3, 4)
                                                      and self.skipped % 100 not in (12, 13, 14) else "wierszy")
            text += f", pominięto {self.skipped} {word} bez numeru"
        return text + "."


# ---------------------------------------------------------------- projekt (wiele dni)

def projects_root():
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "GPS_Renamer" / "Projekty"


def saved_projects(root=None):
    """12.3: wszystkie wczytane wcześniej listy (projekty) — [(folder, nazwa, miejscowości {fold: liczba})]."""
    root = Path(root) if root else projects_root()
    out = []
    if not root.is_dir():
        return out
    for folder in sorted(root.iterdir(), key=lambda item: item.name.casefold()):
        path = folder / "lista.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        cities = {}
        for entry in data.get("entries", []):
            key = fold(entry.get("city", ""))
            if key:
                cities[key] = cities.get(key, 0) + 1
        out.append((folder, data.get("name") or folder.name, cities))
    return out


def best_project_for_cities(projects, photo_cities):
    """12.3: lista, której miejscowości najlepiej pasują do miejscowości ze zdjęć.
    projects — wynik saved_projects(); photo_cities — {miejscowość: liczba zdjęć}. Zwraca folder albo None."""
    wanted = {}
    for city, count in photo_cities.items():
        key = fold(city)
        if key:
            wanted[key] = wanted.get(key, 0) + count
    best, best_score = None, 0
    for folder, _name, cities in projects:
        score = sum(count for city, count in wanted.items() if city in cities)
        if score > best_score:
            best, best_score = folder, score
    return best


def safe_name(name):
    cleaned = re.sub(r"[^\w\- ]+", "_", str(name), flags=re.UNICODE).strip() or "Projekt"
    return cleaned[:60]


def photo_key(capture_time, camera, gps):
    """Identyfikator zdjęcia niezależny od nazwy pliku (nazwa zmienia się po zmianie nazwy)."""
    text = "|".join([
        capture_time.isoformat() if capture_time else "",
        fold(camera.get("make", "")), fold(camera.get("model", "")), str(camera.get("serial", "")),
        f"{gps[0]:.6f},{gps[1]:.6f}" if gps else "",
    ])
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:20]


class Project:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.objects = ObjectList.from_json(json.loads((self.folder / "lista.json").read_text(encoding="utf-8")))
        try:
            self.progress = json.loads((self.folder / "postep.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.progress = {}

    @classmethod
    def create(cls, table_path, name=None):
        return cls.from_objects(ObjectList.from_table(table_path, name))

    @classmethod
    def from_objects(cls, objects, root=None):
        """Zapisuje listę jako projekt. 12.3: przy ponownym wczytaniu tej samej listy postęp zostaje —
        identyfikatory obiektów są przenoszone według wiersza tabeli (np. gdy ID zmienia się z „W5” na „fid”)."""
        folder = (Path(root) if root else projects_root()) / safe_name(objects.name)
        folder.mkdir(parents=True, exist_ok=True)
        old_ids = {}
        try:
            old = json.loads((folder / "lista.json").read_text(encoding="utf-8"))
            old_ids = {entry["id"]: entry.get("row") for entry in old.get("entries", [])}
        except (OSError, ValueError, KeyError):
            pass
        (folder / "lista.json").write_text(json.dumps(objects.to_json(), ensure_ascii=False), encoding="utf-8")
        project = cls(folder)
        by_row = {entry.get("row"): entry["id"] for entry in objects.entries}
        current = {entry["id"] for entry in objects.entries}
        external = any(entry.get("ref") for entry in objects.entries)
        changed = False
        for item in project.progress.values():
            if item.get("id") in current or external:
                continue  # 18.1: obiekt jest na nowej liście albo lista ma stałe ID — wiersz nic nie znaczy
            new_id = by_row.get(old_ids.get(item.get("id")))
            if new_id is not None and new_id != item.get("id"):
                item["id"] = new_id
                changed = True
        if changed:
            project.save()
        return project

    def record(self, key, entry_id, address, when, file="", renamed=False, note=None):
        """12.3: zapamiętuje też nazwę pliku i to, czy nazwa została już zmieniona (stan ✔).
        12.4: oraz notatkę zdjęcia (note=None — bez zmiany notatki)."""
        previous = self.progress.get(key) or {}
        self.progress[key] = {"id": entry_id, "address": address, "date": when,
                              "file": file or previous.get("file", ""),
                              "renamed": bool(renamed)}
        note = previous.get("note", "") if note is None else note
        if note:
            self.progress[key]["note"] = note

    def mark_renamed(self, names, renamed=True):
        """12.3: names = {stara nazwa: nowa nazwa} po zmianie nazw (renamed=True) albo po jej cofnięciu
        (renamed=False). Zwraca liczbę oznaczonych zdjęć."""
        changed = 0
        for item in self.progress.values():
            target = names.get(item.get("file", ""))
            if target is not None:
                item.update(file=target, renamed=renamed)
                changed += 1
        return changed

    def save(self):
        tmp = self.folder / "postep.json.tmp"
        tmp.write_text(json.dumps(self.progress, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.folder / "postep.json")

    def documented(self):
        counts = {}
        for item in self.progress.values():
            counts[item["id"]] = counts.get(item["id"], 0) + 1
        return counts

    def states(self, session=None):
        """12.3: wspólny stan każdego obiektu z listy — ten sam na mapie trasy, w Excelu i w raporcie.

        Zwraca {id: {"state": DONE/PENDING/MISSING, "photos": liczba, "dates": [daty], "notes": [notatki]}}.
        Zdjęcia zapisane przed 12.3 (bez informacji o zmianie nazwy) liczą się jako udokumentowane.
        """
        session = session or {}
        out = {entry["id"]: {"state": MISSING, "photos": 0, "dates": [], "notes": []} for entry in self.objects.entries}
        for item in self.progress.values():
            info = out.get(item.get("id"))
            if info is None:
                continue
            info["photos"] += 1
            if item.get("date") and item["date"] not in info["dates"]:
                info["dates"].append(item["date"])
            if item.get("note") and item["note"] not in info["notes"]:
                info["notes"].append(item["note"])
            if item.get("renamed", True):
                info["state"] = DONE
            elif info["state"] != DONE:
                info["state"] = PENDING
        for entry_id, count in session.items():
            info = out.get(entry_id)
            if info is not None and info["state"] == MISSING and count:
                info["state"] = PENDING
        for info in out.values():
            info["dates"].sort()
        return out


# ---------------------------------------------------------------- 12.3: wspólne stany obiektów

DONE, PENDING, MISSING = "done", "pending", "missing"
STATE_LABELS = {DONE: "✔ Udokumentowany", PENDING: "◐ Zdjęcia czekają na zapis", MISSING: "✖ Brak zdjęcia"}
STATE_DESCRIPTIONS = {
    DONE: "zdjęcia mają już zmienione nazwy",
    PENDING: "zdjęcia dopasowane do budynku, ale nazwy nie zostały jeszcze zmienione",
    MISSING: "brak zdjęcia tego budynku",
}


# ---------------------------------------------------------------- reguły listy dla jednego zdjęcia

STAR_RADIUS_M = 60
STAR_GAP_M = 8


TERRAIN_RADIUS_M = 40  # 15.0: obiekt terenowy z listy do tej odległości od zdjęcia trafia do propozycji


def apply_object_list(source, objects, gps, direction, key_function):
    """Oznacza kandydatów, wskazuje „★ Zalecany wybór” i może tylko OBNIŻYĆ pewność.

    Zwraca (info, nowa_lista_kandydatów). Lista kandydatów jest nową listą nowych słowników,
    żeby nie zmieniać wyników współdzielonych przez zdjęcia z tym samym punktem GPS.
    """
    from photo_direction import angle_difference, bearing, view_tolerance, BEHIND_ANGLE

    def state(lat, lon, meters):
        if direction is None or lat is None or lon is None:
            return ""
        diff = angle_difference(bearing(gps[0], gps[1], lat, lon), direction)
        return "view" if diff <= view_tolerance(meters) else ("behind" if diff > BEHIND_ANGLE else "side")

    candidates = []
    for item in source.get("candidates", []):
        entry = objects.match(item.get("city"), item.get("street"), item.get("number"))
        flagged = dict(item, lista=entry["id"] if entry else "",
                       kierunek=state(item.get("lat"), item.get("lon"), float(item.get("distance_m") or 0)))
        candidates.append(flagged)
    # 15.0: obiekty terenowe z listy (słupy, szafki…) w pobliżu zdjęcia — zawsze jako propozycje,
    # także bez kierunku i bez adresu w okolicy (las, pole). Miejscowość: z listy albo z najbliższego adresu.
    if gps:
        nearby_city = next((item.get("city") for item in sorted(
            candidates, key=lambda item: float(item.get("distance_m") or 0)) if item.get("city")), "")
        for meters, entry in objects.near(gps[0], gps[1], TERRAIN_RADIUS_M):
            if not entry.get("type") or entry["number"] or any(item.get("lista") == entry["id"] for item in candidates):
                continue
            city = entry["city"] or nearby_city
            candidates.append({"city": city or entry["street"], "street": entry["street"] if city else "",
                               "number": "", "distance_m": round(meters, 1), "lat": entry["lat"],
                               "lon": entry["lon"], "geometry": "point", "provider": "LISTA",
                               "lista": entry["id"], "typ": entry["type"],
                               "kierunek": state(entry["lat"], entry["lon"], meters)})
    info = {"on_list": "", "recommended": "", "recommended_id": ""}
    full = source.get("shadow_kind") == "full"
    if full:
        parts = source.get("shadow_parts", ("", "", ""))
        entry = objects.match(*parts)
        info["on_list"] = entry["id"] if entry else "NIE"
    lead = min(candidates, key=lambda item: float(item.get("distance_m") or 0)) if candidates else None

    # „★ Zalecany wybór”: obiekt z listy, na który był skierowany aparat (oba sygnały zgodne).
    star = None
    if direction is not None and gps:
        seen = [(meters, entry) for meters, entry in objects.near(gps[0], gps[1], STAR_RADIUS_M)
                if state(entry["lat"], entry["lon"], meters) == "view"]
        if seen and (len(seen) == 1 or seen[1][0] - seen[0][0] >= STAR_GAP_M):
            star = seen[0]
    if star:
        meters, entry = star
        info["recommended"] = objects.label(entry)
        info["recommended_id"] = entry["id"]
        same = next((item for item in candidates if item["lista"] == entry["id"]), None)
        if same is None:
            same = {"city": entry["city"], "street": entry["street"], "number": entry["number"],
                    "distance_m": round(meters, 1), "lat": entry["lat"], "lon": entry["lon"],
                    "geometry": "point", "provider": "LISTA", "lista": entry["id"], "kierunek": "view"}
            candidates.append(same)
        same["zalecany"] = True
        proposed_is_star = full and objects.match(*source["shadow_parts"]) is entry
        if not proposed_is_star and lead is not None and lead is not same:
            where = {"behind": "jest za aparatem", "side": "jest poza kierunkiem zdjęcia"}.get(
                lead.get("kierunek"), "nie leży w kierunku zdjęcia")
            off = "" if lead.get("lista") else " i spoza listy"
            reason = (f"★ Zalecany wybór: {objects.label(entry)} — na liście i w kierunku zdjęcia; "
                      f"najbliższy adres {' '.join(p for p in (lead.get('street'), lead.get('number')) if p)} "
                      f"{where}{off}")
            if full:
                city, street, _ = source["shadow_parts"]
                source.update(shadow_kind="review", shadow_parts=("", "", ""), street_confidence="BRAK")
            source["review_reason"] = reason
            return info, candidates

    # Reguła listy: pewny adres spoza listy obiektów trafia do sprawdzenia.
    if full and info["on_list"] == "NIE":
        city, street, _ = source["shadow_parts"]
        source.update(shadow_kind="street" if street else "review",
                      shadow_parts=(city, street, "") if street else ("", "", ""),
                      review_reason="Adres spoza listy obiektów")
    return info, candidates
