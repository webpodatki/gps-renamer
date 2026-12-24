# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""18.1: uruchamianie z innego programu (np. z QGIS-a) z gotowym folderem i listą obiektów.

    GPS_Renamer.exe --folder "D:\\Zdjęcia\\2026-12-22" --lista "D:\\lista.gpkg" --wynik "D:\\wynik.json"

Wszystkie parametry są opcjonalne i niezależne. Plik wyniku (JSON) program zapisuje dwa razy:
po uruchomieniu ze stanem „pracuje” i po zamknięciu okna ze stanem „zakonczono”. Moduł bez Qt."""
import argparse
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RUNNING, FINISHED = "pracuje", "zakonczono"
FORMAT = 1


@dataclass
class Launch:
    folder: str = ""
    objects: str = ""
    result: str = ""

    def __bool__(self):
        return bool(self.folder or self.objects or self.result)


def parse(argv):
    """Parametry uruchomienia; nieznane (np. własne parametry Qt) są pomijane, błąd składni = brak parametrów."""
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False, exit_on_error=False)
    parser.add_argument("--folder", default="")
    parser.add_argument("--lista", dest="objects", default="")
    parser.add_argument("--wynik", dest="result", default="")
    try:
        known, _ = parser.parse_known_args(list(argv))
    except argparse.ArgumentError:
        return Launch()
    return Launch(known.folder, known.objects, known.result)


def write_result(path, state, **values):
    """Zapis atomowy — czytający nigdy nie zobaczy połowy pliku."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"format": FORMAT, "stan": state, "czas": datetime.now().isoformat(timespec="seconds"), **values}
    handle, temporary = tempfile.mkstemp(prefix=".wynik_", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=1)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return data
