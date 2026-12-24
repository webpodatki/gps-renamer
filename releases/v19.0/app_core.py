# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""14.0: wspólny rdzeń programu — jedna paleta stanów, model nazwy pliku jako lista pól,
podział zdjęć na bloki trasy, plik stanu pracy i adres Geoportalu.

Moduł nie zależy od Qt, dzięki czemu te same reguły działają w oknie głównym, w oknie
„Sprawdź i zmień nazwy”, w Excelu i w testach."""
import json
import math
import os
import re
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------------------- paleta stanów
# Te same kolory na liście grup, na mapie, w legendach i w Excelu. Zieleń wyłącznie dla zatwierdzonych.
STATE_COLORS = {
    "none": "#8c959f",      # szary — bez adresu
    "decision": "#bf8700",  # bursztyn — wymaga decyzji
    "draft": "#1f6feb",     # niebieski — wybrany adres (✎) / najlepsza propozycja
    "ready": "#1a7f37",     # zielony — zatwierdzony (✔)
    "done": "#8250df",      # fiolet — zapisany, nazwa zmieniona (●)
    "skip": "#c9cdd1",      # jasnoszary — pominięty
}
STATE_LABELS = {"none": "bez adresu", "decision": "wymaga decyzji", "draft": "wybrany", "ready": "zatwierdzony",
                "done": "zapisane", "skip": "pominięte"}
# Jasne tła tych samych stanów (Excel, zaznaczenia).
STATE_FILLS = {"none": "F2F4F6", "decision": "FFF4D6", "draft": "E2EFFD", "ready": "E6F4EA", "done": "F1EAFE",
               "skip": "F4F5F6"}

# --------------------------------------------------------------------------- model nazwy
NAME_FIELDS = ("country", "place", "fid", "note", "camera", "date")
FIELD_TITLES = {"country": "Kraj", "place": "Miejsce", "fid": "fid budynku", "note": "Notatka",
                "camera": "Aparat", "date": "Data"}
NOTE_LIMIT = 40
# 15.0: kolejności pól i gotowe szablony nazw (ustawienia „Nazwa” — lista „Szablon”).
ORDERS = ("place_date", "date_place", "fid_place")
NAME_TEMPLATES = {
    "Standard": {"order": "place_date", "country": False, "camera": True, "fid": True, "note": False},
    "Od daty": {"order": "date_place", "country": False, "camera": True, "fid": True, "note": False},
    "Inwentaryzacja (fid na początku)": {"order": "fid_place", "country": False, "camera": False, "fid": True,
                                         "note": True},
    "Krótka": {"order": "place_date", "country": False, "camera": False, "fid": False, "note": False},
}


def _clean(value):
    return re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|]+', "-", str(value or ""))).strip(" .-")


def fid_text(entry_id):
    """„fid 4127” — identyfikator budynku z listy do nazwy pliku ("" gdy brak)."""
    value = _clean(entry_id)
    if not value:
        return ""
    if re.fullmatch(r"\d+(\.0+)?", value):
        value = value.split(".")[0]
    return value if value.casefold().startswith("fid") else f"fid {value}"


def note_text(note):
    """Notatka w nazwie pliku: bez znaków niedozwolonych w Windows, najwyżej 40 znaków."""
    value = _clean(note).replace(" - ", " ")
    if len(value) > NOTE_LIMIT:
        value = value[:NOTE_LIMIT - 1].rstrip(" .-") + "…"
    return value


@dataclass
class NameModel:
    """Nazwa pliku jako uporządkowana lista pól. Dziś: kolejność „od miejsca” albo „od daty” i cztery
    pola włączane osobno; ten sam silnik obsłuży w przyszłości kreator nazw (dowolna kolejność)."""
    order: str = "place_date"
    country: bool = False
    camera: bool = True
    fid: bool = True
    note: bool = False
    auto_review: bool = True
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_settings(cls, data):
        data = data if isinstance(data, dict) else {}
        model = cls()
        order = data.get("name_order", model.order)
        model.order = order if order in ORDERS else model.order
        for key in ("country", "camera", "fid", "note"):
            value = data.get(f"name_{key}")
            if isinstance(value, bool):
                setattr(model, key, value)
        if isinstance(data.get("auto_review"), bool):
            model.auto_review = data["auto_review"]
        return model

    def to_settings(self):
        return {"name_order": self.order, "name_country": self.country, "name_camera": self.camera,
                "name_fid": self.fid, "name_note": self.note, "auto_review": self.auto_review}

    def fields(self):
        """Kolejność pól w nazwie (bez wyłączonych)."""
        place = [name for name in ("country", "place", "fid", "note", "camera") if name == "place"
                 or getattr(self, name)]
        return ["date", *place] if self.order == "date_place" else [*place, "date"]

    def compose(self, *, date, time, place, country="", fid="", note="", note_in_name=False, camera=""):
        """Lista części nazwy (bez licznika i rozszerzenia).
        place — części adresu (miejscowość, ulica, numer); country — kraj, gdy ma być w nazwie
        (o tym, czy kraj w ogóle się pojawia, decyduje wywołujący: poza Polską zawsze);
        note_in_name — notatka zaznaczona „do nazwy pliku” trafia do nazwy także przy wyłączonym polu."""
        place_parts = ([country] if country else []) + [p for p in place if p]
        if self.fid and fid:
            place_parts.append(fid_text(fid))
        if note and (self.note or note_in_name) and note_text(note):
            place_parts.append(note_text(note))  # notatka zawsze za adresem (i fid), przed aparatem
        if self.camera and camera:
            place_parts.append(camera)
        if self.order == "fid_place" and self.fid and fid and fid_text(fid) in place_parts:
            # 15.0: szablon „Inwentaryzacja” — fid obiektu na początku nazwy (sortowanie po obiekcie).
            place_parts.remove(fid_text(fid))
            place_parts.insert(0, fid_text(fid))
        parts = [date, time, *place_parts] if self.order == "date_place" else [*place_parts, date, time]
        return [part for part in parts if part]

    def template(self):
        """15.0: nazwa szablonu pasującego do ustawień albo „Własny”."""
        for name, values in NAME_TEMPLATES.items():
            if all(getattr(self, key) == value for key, value in values.items()):
                return name
        return "Własny"

    def apply_template(self, name):
        for key, value in NAME_TEMPLATES.get(name, {}).items():
            setattr(self, key, value)

    def example(self, with_fid=True):
        parts = self.compose(date="2026-11-26", time="10-15", place=["Gdańsk", "Ogarna", "128"],
                             country="Polska" if self.country else "", fid="4127" if with_fid else "",
                             note="szafka" if self.note else "", camera="Canon EOS R6")
        return " - ".join(parts + ["001.jpg"])


# --------------------------------------------------------------------------- bloki trasy
JUMP_M = 300  # skok między kolejnymi zdjęciami, od którego zaczyna się nowy blok


def distance_m(lat1, lon1, lat2, lon2):
    rad = math.radians
    a = (math.sin(rad(lat2 - lat1) / 2) ** 2
         + math.cos(rad(lat1)) * math.cos(rad(lat2)) * math.sin(rad(lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(min(1.0, math.sqrt(a)))


def split_blocks(points, jump_m=JUMP_M):
    """Dzieli zdjęcia (posortowane po czasie) na bloki: skok ≥ jump_m między kolejnymi zdjęciami
    z GPS = nowy blok (bez linii łączącej na mapie). points: [(klucz, (lat, lon) | None), …].
    Zwraca listę bloków: {"keys": [...], "km": długość w km, "jump": skok przed blokiem w m}."""
    blocks = []
    last = None
    for key, gps in points:
        if gps and last and distance_m(*last, *gps) >= jump_m:
            jump = distance_m(*last, *gps)
            blocks.append({"keys": [], "km": 0.0, "jump": jump})
        if not blocks:
            blocks.append({"keys": [], "km": 0.0, "jump": 0.0})
        block = blocks[-1]
        if gps and last and block["keys"] and distance_m(*last, *gps) < jump_m:
            block["km"] += distance_m(*last, *gps) / 1000
        block["keys"].append(key)
        if gps:
            last = gps
    return blocks


def format_km(km):
    return f"{km:.1f} km".replace(".", ",")


# --------------------------------------------------------------------------- stan pracy (plik projektu)
STATE_FILE_NAME = "praca_gps_renamer.json"
STATE_VERSION = 1


def save_work_state(folder, **values):
    """Zapisuje stan pracy (folder zdjęć, trasa, lista, ustawienia nazwy, liczniki) do jednego pliku JSON
    w folderze danych programu. Zapis atomowy: najpierw plik tymczasowy, potem podmiana.
    Z tego pliku korzysta „Kontynuuj” na liście „Ostatnie prace” (14.0)."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / STATE_FILE_NAME
    data = load_work_state(folder)
    data.update({k: v for k, v in values.items() if v is not None})
    data["version"] = STATE_VERSION
    data["saved_at"] = datetime.now().isoformat(timespec="seconds")
    handle, temporary = tempfile.mkstemp(prefix=".praca_", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=1, default=str)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path


def load_work_state(folder):
    try:
        data = json.loads((Path(folder) / STATE_FILE_NAME).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


# --------------------------------------------------------------------------- Geoportal
def geoportal_url(lat, lon, half_m=60):
    """Adres mapy mapy.geoportal.gov.pl wycentrowanej na zdjęciu (bbox w układzie EPSG:2180)."""
    try:
        from pyproj import Transformer
        x, y = Transformer.from_crs(4326, 2180, always_xy=True).transform(lon, lat)
    except Exception:  # bez pyproj — przybliżenie odwzorowania PL-1992 (dokładność kilku metrów wystarcza)
        x, y = _pl1992(lat, lon)
    return (f"https://mapy.geoportal.gov.pl/imap/Imgp_2.html?gpmap=gp0"
            f"&bbox={x - half_m:.0f},{y - half_m:.0f},{x + half_m:.0f},{y + half_m:.0f}")


def mapy_url(lat, lon):
    """19.0: miejsce zdjęcia na Mapy.com (otwierane w przeglądarce, bez klucza)."""
    return f"https://mapy.com/fnc/v1/showmap?mapset=outdoor&center={lon:.6f},{lat:.6f}&zoom=18&marker=true"


def _pl1992(lat, lon):
    """Odwzorowanie Gaussa-Krügera PL-1992 (EPSG:2180) bez bibliotek zewnętrznych."""
    a, f = 6378137.0, 1 / 298.257222101
    e2 = 2 * f - f * f
    k0, lon0 = 0.9993, math.radians(19.0)
    phi, lam = math.radians(lat), math.radians(lon)
    n = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    t = math.tan(phi) ** 2
    c = e2 / (1 - e2) * math.cos(phi) ** 2
    big_a = (lam - lon0) * math.cos(phi)
    m = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * phi
             - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * phi)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * phi)
             - (35 * e2 ** 3 / 3072) * math.sin(6 * phi))
    ep2 = e2 / (1 - e2)
    northing = k0 * (m + n * math.tan(phi) * (big_a ** 2 / 2 + (5 - t + 9 * c + 4 * c * c) * big_a ** 4 / 24
                                              + (61 - 58 * t + t * t + 600 * c - 330 * ep2) * big_a ** 6 / 720))
    easting = k0 * n * (big_a + (1 - t + c) * big_a ** 3 / 6
                        + (5 - 18 * t + t * t + 72 * c - 58 * ep2) * big_a ** 5 / 120)
    return easting + 500000.0, northing - 5300000.0


# 16.0: rodzaje notatek (pastylki w oknie Sprawdź, kolory na liście, w QGIS i w raporcie PDF)
NOTE_KINDS = ("Usterka", "Uwaga", "Do zrobienia", "Informacja")
NOTE_COLORS = {"Usterka": "#e03131", "Uwaga": "#f59f00", "Do zrobienia": "#1c7ed6", "Informacja": "#868e96"}
