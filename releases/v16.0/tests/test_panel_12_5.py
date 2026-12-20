# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy 12.5: informacje o pliku (EXIF), aplikacja aparatu, wiersze tabeli dokumentacji, warstwy mapy.
Uruchomienie: python tests/test_panel_12_5.py"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image  # noqa: E402

import excel_status  # noqa: E402
from camera_stats import COLUMNS, SHORT_TITLES  # noqa: E402
from object_list import DONE, MISSING, PENDING  # noqa: E402
from photo_info import as_text, read_info, software  # noqa: E402
from test_documentation_12_3 import make_project, make_xlsx  # noqa: E402
from view_map import build_html, build_route_html, split_walk  # noqa: E402


def make_photo(folder, software_name="Open Camera", gps=True):
    image = Image.new("RGB", (40, 30), "white")
    exif = Image.Exif()
    exif[0x010F] = "OnePlus"
    exif[0x0110] = "CPH2581"
    if software_name:
        exif[0x0131] = software_name
    detail = exif.get_ifd(0x8769)
    detail[0x9003] = "2026:12:10 10:15:12"
    detail[0x829A] = 0.005
    detail[0x829D] = 1.8
    if gps:
        location = exif.get_ifd(0x8825)
        location[1], location[2] = "N", (54.0, 22.0, 30.5)
        location[3], location[4] = "E", (19.0, 49.0, 1.2)
        location[16], location[17] = "T", 42.0
    path = Path(folder) / "IMG_1.jpg"
    image.save(path, exif=exif)
    return path


class PhotoInfoTest(unittest.TestCase):
    def test_sections(self):
        path = make_photo(tempfile.mkdtemp())
        sections = dict(read_info(path))
        self.assertIn(("Aplikacja", "Open Camera"), sections["Aparat"])
        self.assertIn(("Czas naświetlania", "1/200 s"), sections["Parametry zdjęcia"])
        self.assertIn(("Przysłona", "f/1.8"), sections["Parametry zdjęcia"])
        self.assertIn(("Kierunek zdjęcia", "42° (geograficzny)"), sections["Lokalizacja"])
        self.assertIn("54.375139, 19.817000", dict(sections["Lokalizacja"])["Współrzędne"])
        self.assertIn("[Aparat]", as_text(read_info(path)))

    def test_software_and_no_gps(self):
        path = make_photo(tempfile.mkdtemp(), software_name="", gps=False)
        self.assertEqual(software(path), "")
        self.assertEqual(dict(read_info(path))["Lokalizacja"], [("GPS", "brak danych GPS w zdjęciu")])
        self.assertEqual(software(make_photo(tempfile.mkdtemp())), "Open Camera")

    def test_broken_file(self):
        path = Path(tempfile.mkdtemp()) / "zly.jpg"
        path.write_bytes(b"to nie jest zdjecie")
        sections = dict(read_info(path))
        self.assertIn("Błąd", sections)


class DocumentationRowsTest(unittest.TestCase):
    def test_rows_match_excel(self):
        project = make_project(make_xlsx(tempfile.mkdtemp()))
        project.record("a", "101", "Gdańska 1", "2026-12-10", file="IMG_1.jpg", renamed=True)
        lines, counts = excel_status.documentation_rows(project)
        self.assertEqual(counts, {DONE: 1, PENDING: 0, MISSING: 2})
        self.assertEqual(lines[0][0], DONE)
        self.assertEqual(lines[0][1][0], 101)
        self.assertEqual(len(lines[0][1]), len(excel_status.HEADERS))
        self.assertFalse(excel_status.documentation_busy(project))


class WalkTest(unittest.TestCase):
    def test_drive_breaks_route(self):
        items = [("2026-12-10 11:00:00", 54.3800, 19.8200), ("2026-12-10 11:01:00", 54.3803, 19.8202),
                 # 1,3 km w 4 minuty (ok. 20 km/h) — przejazd samochodem
                 ("2026-12-10 11:05:00", 54.3920, 19.8250), ("2026-12-10 11:06:00", 54.3922, 19.8252)]
        segments, drives = split_walk(items)
        self.assertEqual(len(segments), 2)
        self.assertEqual(len(drives), 1)
        self.assertEqual(drives[0]["min"], 4)
        self.assertGreater(drives[0]["m"], 1200)

    def test_walk_and_gps_jitter_stay(self):
        # 200 m w 2 minuty = 6 km/h (marsz); 30 m w 5 s = szum GPS, za krótko na przejazd
        items = [("2026-12-10 11:00:00", 54.3800, 19.8200), ("2026-12-10 11:02:00", 54.3818, 19.8200),
                 ("2026-12-10 11:02:05", 54.38207, 19.8200)]
        segments, drives = split_walk(items)
        self.assertEqual((len(segments), len(drives)), (1, 0))

    def test_route_html(self):
        page = build_route_html({"OnePlus": [("2026-12-10 11:00:00", 54.38, 19.82, "a.jpg", False),
                                             ("2026-12-10 11:05:00", 54.392, 19.825, "b.jpg", False)]})
        self.assertIn('"drives": [{', page)
        self.assertIn("km pieszo", page)

    def test_days_split(self):
        import json, re
        cam = [("2026-12-08 10:00:00", 54.38, 19.82, "a.jpg", False), ("2026-12-08 10:02:00", 54.3818, 19.82, "b.jpg", False),
               ("2026-12-10 11:00:00", 54.10, 19.40, "c.jpg", False), ("2026-12-10 11:02:00", 54.1018, 19.40, "d.jpg", False)]
        page = build_route_html({"OnePlus": cam})
        data = json.loads(re.search(r"const route = (\{.*?\});\n", page, re.S).group(1))
        self.assertEqual(data["days"], ["2026-12-08", "2026-12-10"])
        self.assertEqual([r["day"] for r in data["routes"]], ["2026-12-08", "2026-12-10"])
        self.assertTrue(all(not r["drives"] for r in data["routes"]))

    def test_long_pause_no_line(self):
        items = [("2026-12-10 09:00:00", 54.38, 19.82), ("2026-12-10 09:01:00", 54.3803, 19.82),
                 ("2026-12-10 14:00:00", 54.3806, 19.82), ("2026-12-10 14:01:00", 54.3809, 19.82)]
        segments, drives = split_walk(items)
        self.assertEqual((len(segments), len(drives)), (2, 0))


class ClockOffsetTest(unittest.TestCase):
    def test_watch_offset_found(self):
        from datetime import datetime, timedelta
        from gpx_track import Track
        start = datetime(2026, 12, 10, 11, 0, 0)
        # marsz na północ ok. 1,5 m/s; zegarek spieszy się o 30 s względem telefonu
        track = Track([(start + timedelta(seconds=i * 5 + 30), 54.38 + i * 5 * 1.5 / 111_000, 19.82) for i in range(400)])
        samples = [(start + timedelta(seconds=60 * k), 54.38 + 60 * k * 1.5 / 111_000, 19.82) for k in range(1, 25)]
        offset, median, count = track.clock_offset(samples)
        self.assertEqual(offset, 30)
        self.assertLess(median, 3)
        self.assertGreaterEqual(count, 8)

    def test_no_offset_when_clocks_agree(self):
        from datetime import datetime, timedelta
        from gpx_track import Track
        start = datetime(2026, 12, 10, 11, 0, 0)
        track = Track([(start + timedelta(seconds=i * 5), 54.38 + i * 5 * 1.5 / 111_000, 19.82) for i in range(400)])
        samples = [(start + timedelta(seconds=60 * k), 54.38 + 60 * k * 1.5 / 111_000, 19.82) for k in range(1, 25)]
        self.assertEqual(track.clock_offset(samples)[0], 0)
        self.assertIsNone(track.clock_offset(samples[:3]))


class MapAndStatsTest(unittest.TestCase):
    def test_layers(self):
        page = build_html([{"name": "a.jpg", "lat": 54.37, "lon": 19.81, "direction": 42}], compact=True)
        for text in ("tile.openstreetmap.org", "TOPO/MapServer", "numery_dzialek", "Mapa ulic (Esri)", '"compact": true'):
            self.assertIn(text, page)
        self.assertIn("streets = L.tileLayer", page)
        self.assertIn("}).addTo(map);\nconst osm", page)  # domyślny podkład: mapa ulic Esri

    def test_short_titles(self):
        self.assertEqual({key for key, _ in COLUMNS}, set(SHORT_TITLES))


if __name__ == "__main__":
    unittest.main()
