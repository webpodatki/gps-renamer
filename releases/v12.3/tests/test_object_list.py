# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy listy obiektów (GPS Renamer 12.0). Uruchomienie: python tests/test_object_list.py"""
import math
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from address_engine import address_key  # noqa: E402
from object_list import ObjectList, apply_object_list, number_text, number_variants  # noqa: E402

GPS = (54.3780, 19.8180)


def offset(bearing, distance):
    dlat = distance * math.cos(math.radians(bearing)) / 111320
    dlon = distance * math.sin(math.radians(bearing)) / (111320 * math.cos(math.radians(GPS[0])))
    return GPS[0] + dlat, GPS[1] + dlon


def table(rows):
    path = Path(tempfile.mkdtemp()) / "lista.csv"
    path.write_text("Miejscowość;Ulica;Nr;Szerokość;Długość;HP\n" + "\n".join(rows), encoding="utf-8")
    return path


def candidate(street, number, bearing, distance):
    lat, lon = offset(bearing, distance)
    return {"city": "Braniewo", "street": street, "number": number, "distance_m": distance,
            "lat": lat, "lon": lon, "geometry": "point", "provider": "prg"}


class ListTests(unittest.TestCase):
    def test_excel_date_and_ranges(self):
        self.assertEqual(number_text(datetime(2014, 12, 1)), "12-14")
        self.assertEqual(number_variants("12-14"), {"12-14", "12", "14"})
        self.assertEqual(number_variants("54A-B"), {"54A-B", "54A", "54B"})

    def test_detection_and_fuzzy_street(self):
        lat, lon = offset(80, 48)
        objects = ObjectList.from_table(table([f"Braniewo;Adama Mickiewicza;5;{lat};{lon};10",
                                               "Braniewo;Al. Wojska Polskiego;2;;;4"]))
        self.assertIn("Numer", objects.mapping_text)
        self.assertIsNotNone(objects.match("Braniewo", "Mickiewicza", "5"))
        self.assertIsNotNone(objects.match("Braniewo", "Wojska Polskiego", "2"))
        self.assertIsNone(objects.match("Braniewo", "Mickiewicza", "7"))

    def test_star_overrides_nearest_behind_and_off_list(self):
        lat, lon = offset(80, 48)
        objects = ObjectList.from_table(table([f"Braniewo;Elbląska;17;{lat};{lon};10"]))
        original = [candidate("Elbląska", "16", 262, 15)]
        source = {"shadow_kind": "full", "shadow_parts": ("Braniewo", "Elbląska", "16"), "candidates": original}
        info, flagged = apply_object_list(source, objects, GPS, 82.0, address_key)
        self.assertEqual(info["recommended"], "Elbląska 17")
        self.assertEqual(source["shadow_kind"], "review")
        self.assertIn("★ Zalecany wybór: Elbląska 17", source["review_reason"])
        star = next(item for item in flagged if item.get("zalecany"))
        self.assertEqual(star["provider"], "LISTA")
        self.assertNotIn("lista", original[0])  # dane współdzielone nie są zmieniane

    def test_off_list_full_address_goes_to_review(self):
        objects = ObjectList.from_table(table(["Braniewo;Elbląska;20;;;5"]))
        source = {"shadow_kind": "full", "shadow_parts": ("Braniewo", "Elbląska", "16"),
                  "candidates": [candidate("Elbląska", "16", 0, 8)]}
        info, _ = apply_object_list(source, objects, GPS, None, address_key)
        self.assertEqual(info["on_list"], "NIE")
        self.assertEqual(source["shadow_kind"], "street")
        self.assertEqual(source["review_reason"], "Adres spoza listy obiektów")

    def test_on_list_full_address_is_kept(self):
        lat, lon = offset(0, 8)
        objects = ObjectList.from_table(table([f"Braniewo;Elbląska;16;{lat};{lon};5"]))
        source = {"shadow_kind": "full", "shadow_parts": ("Braniewo", "Elbląska", "16"),
                  "candidates": [candidate("Elbląska", "16", 0, 8)]}
        info, flagged = apply_object_list(source, objects, GPS, 5.0, address_key)
        self.assertEqual(source["shadow_kind"], "full")
        self.assertTrue(flagged[0].get("zalecany"))


if __name__ == "__main__":
    unittest.main()
