# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy 12.6: zapis nazw ulic, adres orientacyjny za granicą (Nominatim), folder z trasami GPX.
Uruchomienie: python tests/test_12_6.py"""
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from GPS_Renamer import proper_polish_name  # noqa: E402
from gpx_track import first_time, folder_tracks  # noqa: E402
from qt_workbench import rough_candidates  # noqa: E402


def gpx(points_time, meta_time="2020-01-01T00:00:00Z"):
    return (f'<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><metadata><time>{meta_time}</time>'
            f'</metadata><trk><trkseg><trkpt lat="54.38" lon="19.82"><ele>12</ele><time>{points_time}</time>'
            '</trkpt></trkseg></trk></gpx>')


class StreetNameTest(unittest.TestCase):
    def test_mixed_case_kept(self):
        self.assertEqual(proper_polish_name("700-lecia"), "700-lecia")
        self.assertEqual(proper_polish_name("gen. Grota Roweckiego"), "gen. Grota Roweckiego")
        self.assertEqual(proper_polish_name("Bielsko-Biała"), "Bielsko-Biała")

    def test_upper_and_lower_normalized(self):
        self.assertEqual(proper_polish_name("700-LECIA"), "700-lecia")
        self.assertEqual(proper_polish_name("ARMII KRAJOWEJ"), "Armii Krajowej")
        self.assertEqual(proper_polish_name("braniewo"), "Braniewo")


class RoughAddressTest(unittest.TestCase):
    def test_street_and_number(self):
        data = {"lat": "54.8997", "lon": "23.8869",
                "address": {"road": "Jonavos gatvė", "house_number": "3", "city": "Kaunas"}}
        ((parts, meters, provider),) = rough_candidates(data, 54.89945, 23.88654)
        self.assertEqual(parts, ("Kaunas", "Jonavos gatvė", "3"))
        self.assertLess(meters, 60)
        self.assertEqual(provider, "OSM ≈")

    def test_named_place_without_street(self):
        data = {"lat": "59.97", "lon": "10.73", "name": "Sognsvann", "address": {"municipality": "Oslo"}}
        ((parts, meters, _),) = rough_candidates(data, 59.9726, 10.7317)
        self.assertEqual(parts, ("Oslo", "Sognsvann", ""))
        self.assertGreater(meters, 100)

    def test_error_or_empty(self):
        self.assertEqual(rough_candidates({"error": "Unable to geocode"}, 0, 0), ())
        self.assertEqual(rough_candidates({"address": {}}, 0, 0), ())
        self.assertEqual(rough_candidates(None, 0, 0), ())


class TrackFolderTest(unittest.TestCase):
    def test_first_point_time_not_metadata(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "a.gpx").write_text(gpx("2026-12-10T09:00:00Z"), encoding="utf-8")
        self.assertEqual(first_time(folder / "a.gpx").date(), date(2026, 12, 10))

    def test_only_days_of_photos(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "dzis.gpx").write_text(gpx("2026-12-10T09:00:00Z"), encoding="utf-8")
        (folder / "dawno.gpx").write_text(gpx("2026-10-01T09:00:00Z"), encoding="utf-8")
        (folder / "strava").mkdir()
        (folder / "strava" / "wczoraj.gpx").write_text(gpx("2026-12-09T15:00:00Z"), encoding="utf-8")
        (folder / "zepsuty.gpx").write_text("nie GPX", encoding="utf-8")
        found = sorted(Path(path).name for path in folder_tracks(folder, {date(2026, 12, 10)}))
        self.assertEqual(found, ["dzis.gpx", "wczoraj.gpx"])
        self.assertEqual(folder_tracks(folder, set()), [])
        self.assertEqual(folder_tracks(folder / "brak", {date(2026, 12, 10)}), [])


if __name__ == "__main__":
    unittest.main()
