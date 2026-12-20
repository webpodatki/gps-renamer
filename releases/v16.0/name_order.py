# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.1: „Zmień kolejność w nazwach” — przestawia pola w nazwach nadanych już przez GPS Renamer
(np. „miejsce … data – godzina – licznik” → „data – godzina – miejsce … – licznik”) bez ponownej analizy.

Nazwa GPS Renamera ma stały układ: części rozdzielone „ - ”, data RRRR-MM-DD (albo „Brak_daty”)
i godzina GG-MM obok siebie (na początku albo przed licznikiem), na końcu licznik 001.
Wystarczy więc sam układ nazwy — działa także dla starszych wersji programu. Moduł bez Qt."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

ORDER_TITLES = {"place_date": "Od miejsca", "date_place": "Od daty", "fid_place": "fid na początku"}
EXTENSIONS = {".jpg", ".jpeg"}
SEP = " - "
_DATE = re.compile(r"(\d{4}-\d{2}-\d{2}|Brak_daty)")
_TIME = re.compile(r"\d{2}-\d{2}")
_COUNTER = re.compile(r"\d{3,}")


def _is_fid(part):
    return part.casefold().startswith("fid ")


def parse_name(name):
    """Rozkłada nazwę na {date, time, place (lista części), counter, suffix, order} albo None,
    gdy nazwa nie wygląda na nadaną przez GPS Renamer."""
    path = Path(name)
    if path.suffix.lower() not in EXTENSIONS:
        return None
    parts = path.stem.split(SEP)
    if len(parts) < 4 or not _COUNTER.fullmatch(parts[-1]):
        return None
    counter, body = parts[-1], parts[:-1]
    if _DATE.fullmatch(body[0]) and _TIME.fullmatch(body[1]):
        date, time, place, order = body[0], body[1], body[2:], "date_place"
    elif _DATE.fullmatch(body[-2]) and _TIME.fullmatch(body[-1]):
        date, time, place = body[-2], body[-1], body[:-2]
        order = "fid_place" if place and _is_fid(place[0]) else "place_date"
    else:
        return None
    if not place or any(not part.strip() for part in place):
        return None
    return {"date": date, "time": time, "place": place, "counter": counter, "suffix": path.suffix, "order": order}


def reorder_name(name, order):
    """Nowa nazwa w podanej kolejności (ORDER_TITLES) albo None, gdy nazwy nie da się rozpoznać.
    Zwraca tę samą nazwę, gdy już jest w tej kolejności."""
    info = parse_name(name)
    if info is None or order not in ORDER_TITLES:
        return None
    place = list(info["place"])
    fids = [part for part in place if _is_fid(part)]
    fid = fids[0] if fids else ""
    if fid and info["order"] == "fid_place" and order != "fid_place":
        # fid wraca za adres: przed aparatem (ostatnia część), gdy części jest więcej niż miejscowość i ulica
        place.remove(fid)
        place.insert(len(place) - 1 if len(place) >= 3 else len(place), fid)
    elif fid and order == "fid_place":
        place.remove(fid)
        place.insert(0, fid)
    body = [info["date"], info["time"], *place] if order == "date_place" else [*place, info["date"], info["time"]]
    return SEP.join(body + [info["counter"]]) + info["suffix"]


def plan(folder, order):
    """Lista (obecna nazwa, nowa nazwa albo "", powód) dla zdjęć JPG w folderze, posortowana po nazwie.
    Nowa nazwa jest pusta, gdy zdjęcia się nie zmienia — powód mówi dlaczego."""
    folder = Path(folder)
    files = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS),
                   key=lambda p: p.name.casefold())
    names = {p.name.casefold() for p in files}
    out, targets = [], set()
    for path in files:
        target = reorder_name(path.name, order)
        if target is None:
            out.append((path.name, "", "nazwa nie pochodzi z GPS Renamera"))
        elif target == path.name:
            out.append((path.name, "", "już w tej kolejności"))
        elif target.casefold() in targets or (target.casefold() in names and target.casefold() != path.name.casefold()):
            out.append((path.name, "", "taka nazwa już istnieje"))
        else:
            targets.add(target.casefold())
            out.append((path.name, target, ""))
    return out


def rename_geopackage(path, names):
    """Poprawia nazwy i ścieżki zdjęć w warstwie „zdjecia” pliku QGIS; names = {stara: nowa}.
    Zwraca liczbę poprawionych wierszy (0, gdy pliku nie ma)."""
    path = Path(path)
    if not path.is_file() or not names:
        return 0
    changed = 0
    with closing(sqlite3.connect(path, timeout=5)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='zdjecia'").fetchone():
            return 0
        rows = db.execute("SELECT rowid, nazwa, sciezka FROM zdjecia").fetchall()
        for rowid, name, full in rows:
            target = names.get(name)
            if not target:
                continue
            full = str(full or "")
            if full.endswith(name):
                full = full[:-len(name)] + target
            db.execute("UPDATE zdjecia SET nazwa = ?, sciezka = ? WHERE rowid = ?", (target, full, rowid))
            changed += 1
        db.commit()
    return changed
