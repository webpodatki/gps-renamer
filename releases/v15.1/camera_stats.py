# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""12.1: statystyki aparatów — jak dobrze poszczególne telefony zapisują pozycję i kierunek.

Dane są w katalogu programu (%LOCALAPPDATA%\\GPS_Renamer\\Statystyki), nie w folderze zdjęć,
żeby nie zginęły przy sprzątaniu zdjęć. Każde zdjęcie liczy się raz (klucz niezależny od nazwy
pliku), a kolejne analizy uzupełniają i poprawiają jego wpis."""
import csv
import json
import os
import statistics
from datetime import datetime
from pathlib import Path

COLUMNS = (
    ("aparat", "Aparat"), ("zdjecia", "Zdjęcia"), ("z_gps", "Z GPS %"), ("z_kierunkiem", "Z kierunkiem %"),
    ("wiek_gps_s", "Wiek pozycji GPS — mediana (s)"), ("nieaktualne", "Pozycja starsza niż 15 s %"),
    ("zamrozone", "Zamrożony GPS %"), ("dokladnosc_m", "Dokładność wg telefonu — mediana (m)"),
    ("celnosc_m", "Odległość od zatwierdzonego adresu — mediana (m)"), ("celnosc_n", "Zatwierdzone z pomiarem"),
    ("pewne", "Rozpoznane pewnie %"), ("ostatnio", "Ostatnie zdjęcie"),
)

# 12.5: krótkie, dwuwierszowe nagłówki do okna „Statystyki aparatów” (pełne nazwy zostają w CSV i w podpowiedzi).
SHORT_TITLES = {
    "aparat": "Aparat", "zdjecia": "Zdjęcia", "z_gps": "Z GPS\n%", "z_kierunkiem": "Z kierunkiem\n%",
    "wiek_gps_s": "Wiek pozycji\nGPS (s)", "nieaktualne": "Pozycja\n> 15 s %", "zamrozone": "Zamrożony\nGPS %",
    "dokladnosc_m": "Dokładność\ntelefonu (m)", "celnosc_m": "Odl. od\nadresu (m)", "celnosc_n": "Z pomiarem\nadresu",
    "pewne": "Pewne\n%", "ostatnio": "Ostatnie\nzdjęcie",
}


def stats_root():
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / "AppData" / "Local"
    return root / "GPS_Renamer" / "Statystyki"


def _percent(part, whole):
    return round(100 * part / whole) if whole else ""


def _median(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 1) if values else ""


class CameraStats:
    def __init__(self, root=None):
        self.root = Path(root) if root else stats_root()
        self.path = self.root / "zdjecia.json"
        try:
            self.records = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.records = {}

    def record(self, key, *, camera, when, has_gps, has_direction, fix_age_s, frozen, accuracy_m,
               certain, confirmed_distance_m):
        old = self.records.get(key, {})
        self.records[key] = {
            "camera": camera, "when": when.isoformat(timespec="seconds") if isinstance(when, datetime) else "",
            "gps": bool(has_gps), "direction": bool(has_direction), "fix_age": fix_age_s,
            "frozen": bool(frozen), "accuracy": accuracy_m, "certain": bool(certain),
            # odległość od zatwierdzonego adresu zostaje z poprzedniej analizy, jeśli teraz jej brak
            "distance": confirmed_distance_m if confirmed_distance_m is not None else old.get("distance"),
        }

    def save(self):
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.records, ensure_ascii=False, indent=0), encoding="utf-8")
        temporary.replace(self.path)
        self.write_csv()

    def summary(self):
        cameras = {}
        for item in self.records.values():
            cameras.setdefault(item.get("camera") or "Nieznany aparat", []).append(item)
        rows = []
        for camera, items in sorted(cameras.items(), key=lambda pair: -len(pair[1])):
            total = len(items)
            with_gps = [i for i in items if i["gps"]]
            ages = [i["fix_age"] for i in with_gps if isinstance(i.get("fix_age"), (int, float))]
            distances = [i["distance"] for i in with_gps if isinstance(i.get("distance"), (int, float))]
            rows.append({
                "aparat": camera, "zdjecia": total, "z_gps": _percent(len(with_gps), total),
                "z_kierunkiem": _percent(sum(i["direction"] for i in items), total),
                "wiek_gps_s": _median(ages), "nieaktualne": _percent(sum(a > 15 for a in ages), len(ages)),
                "zamrozone": _percent(sum(i["frozen"] for i in with_gps), len(with_gps)),
                "dokladnosc_m": _median([i.get("accuracy") for i in with_gps
                                         if isinstance(i.get("accuracy"), (int, float))]),
                "celnosc_m": _median(distances), "celnosc_n": len(distances),
                "pewne": _percent(sum(i["certain"] for i in with_gps), len(with_gps)),
                "ostatnio": max((i.get("when") or "" for i in items), default="")[:10],
            })
        return rows

    def write_csv(self):
        path = self.root / "statystyki_aparatow.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, delimiter=";")
            writer.writerow([title for _, title in COLUMNS])
            for row in self.summary():
                writer.writerow([row[key] for key, _ in COLUMNS])
        return path
