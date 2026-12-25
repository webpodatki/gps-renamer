# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""15.0: buduje „GPS_Renamer_<wersja>_modul.zip” — pakiet gps_renamer_core (bez okien Qt) do innych programów,
np. wtyczek QGIS. Użycie: python make_module.py [folder_wyjściowy]"""
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "19.01"
MODULES = ("app_core", "address_engine", "address_lookup", "object_list", "excel_status", "gpx_track",
           "photo_direction", "photo_info", "terrain", "geopackage", "countries", "photo_id", "quick_net")
INIT = '''"""GPS Renamer {v} — moduł bez okien (gps_renamer_core). Opis funkcji: help(gps_renamer_core.core)."""
from .core import *  # noqa: F401,F403
from .core import __version__  # noqa: F401
'''
README = """# GPS Renamer {v} — moduł `gps_renamer_core`

Część GPS Renamera bez okien (bez PySide6) — do użycia w innych programach, np. we wtyczce QGIS.

1. Rozpakuj folder `gps_renamer_core` obok swojego kodu (albo do folderu wtyczki).
2. `import gps_renamer_core as grc`
3. Funkcje: `read_photos`, `load_objects` (Excel, CSV, GeoPackage), `match_photos`, `file_name`,
   `terrain_info` (działka GUGiK, oddział leśny BDL), `write_geopackage` (układ do wyboru: EPSG:2180, PL-2000 2176–2179 albo inny kod EPSG).

Wymagane: Python 3.10+, Pillow, pyproj (w QGIS są zwykle na miejscu); openpyxl tylko do list w Excelu.
Licencja: GNU GPL v3 (plik LICENSE).
"""


def build(target):
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"GPS_Renamer_{VERSION}_modul.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("gps_renamer_core/__init__.py", INIT.format(v=VERSION))
        archive.write(HERE / "gps_renamer_core.py", "gps_renamer_core/core.py")
        for name in MODULES:
            archive.write(HERE / f"{name}.py", f"gps_renamer_core/{name}.py")
        archive.write(HERE / "countries.json.gz", "gps_renamer_core/countries.json.gz")
        archive.write(HERE / "LICENSE", "gps_renamer_core/LICENSE")
        archive.writestr("gps_renamer_core/README.md", README.format(v=VERSION))
    return path


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else HERE / "dist"))
