# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy reguły kierunku zdjęcia (GPS Renamer 12.0). Uruchomienie: python tests/test_photo_direction.py"""
import math
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from address_engine import address_key  # noqa: E402
from photo_direction import (apply_direction, direction_candidates, gps_fix_age_seconds,  # noqa: E402
                             parse_pose, true_direction)

GPS = (54.15921, 19.403868)
CAMERA = {"direction_deg": 75.83, "direction_ref": "M"}  # Open Camera, OnePlus 12


def candidate(street, number, bearing, distance):
    dlat = distance * math.cos(math.radians(bearing)) / 111320
    dlon = distance * math.sin(math.radians(bearing)) / (111320 * math.cos(math.radians(GPS[0])))
    return {"city": "Braniewo", "street": street, "number": number, "distance_m": distance,
            "lat": GPS[0] + dlat, "lon": GPS[1] + dlon, "geometry": "point"}


class DirectionTests(unittest.TestCase):
    def test_magnetic_declination_added(self):
        self.assertAlmostEqual(true_direction(CAMERA, GPS), 82.5, delta=0.5)

    def test_building_behind_with_rival_in_view_goes_to_review(self):
        source = {"shadow_kind": "full", "shadow_parts": ("Braniewo", "Elbląska", "16"),
                  "candidates": [candidate("Elbląska", "16", 262, 10), candidate("Elbląska", "17", 80, 14)]}
        info = apply_direction(source, CAMERA, GPS, 18, address_key)
        self.assertEqual(source["shadow_kind"], "street")
        self.assertEqual(source["shadow_parts"], ("Braniewo", "Elbląska", ""))
        self.assertIn("Elbląska 17", source["review_reason"])
        self.assertEqual(info["in_view"], "Elbląska 17")

    def test_proposed_in_view_is_kept(self):
        source = {"shadow_kind": "full", "shadow_parts": ("Braniewo", "Elbląska", "17"),
                  "candidates": [candidate("Elbląska", "17", 90, 9), candidate("Elbląska", "16", 262, 20)]}
        self.assertEqual(apply_direction(source, CAMERA, GPS, 18, address_key)["agreement"], "TAK")
        self.assertEqual(source["shadow_kind"], "full")

    def test_rival_beyond_number_limit_does_not_downgrade(self):
        # Np. zdjęcie słupka lub mufy: aparat nie musi patrzeć na żaden budynek.
        source = {"shadow_kind": "full", "shadow_parts": ("Braniewo", "Elbląska", "16"),
                  "candidates": [candidate("Elbląska", "16", 262, 10), candidate("Elbląska", "17", 80, 30)]}
        self.assertEqual(apply_direction(source, CAMERA, GPS, 18, address_key)["agreement"], "NIE")
        self.assertEqual(source["shadow_kind"], "full")

    def test_without_direction_nothing_changes(self):
        source = {"shadow_kind": "full", "candidates": []}
        self.assertEqual(apply_direction(source, {}, GPS, 18, address_key)["agreement"], "BRAK DANYCH")

    def test_pose_and_fix_age(self):
        self.assertAlmostEqual(parse_pose(b"ASCII\x00\x00\x00Yaw:75.8,Pitch:5.5,Roll:-4.4")["pitch"], 5.5)
        self.assertEqual(gps_fix_age_seconds(datetime(2026, 12, 7, 5, 43, 49), "2026:12:07", [4, 43, 8]), 41)
        self.assertEqual(gps_fix_age_seconds(datetime(2026, 12, 7, 5, 53, 2), "2026:12:07", [4, 53, 2]), 0)

    def test_building_in_view_beyond_radius_is_added(self):
        near = [candidate("Barona", "16", 165, 18), candidate("Barona", "12", 228, 20)]
        source = {"candidates": near, "pool": near + [candidate("Rechniewskiego", "8", 318, 35)]}
        out = direction_candidates(source, GPS, 319, address_key)
        self.assertEqual([item["kierunek"] for item in out[:2]], ["behind", "behind"])
        self.assertEqual(out[2]["number"], "8")
        self.assertTrue(out[2]["poza_promieniem"])
        self.assertNotIn("kierunek", near[0])  # dane źródłowe bez zmian


if __name__ == "__main__":
    unittest.main()


def test_frozen_gps_and_neighbour():
    from datetime import datetime, timedelta
    from photo_direction import frozen_gps, neighbour_before
    t = datetime(2026, 11, 26, 10, 15)
    items = [("out", t - timedelta(minutes=2), (54.3780, 19.8150), "S"),
             ("a", t, (54.375164, 19.822567), "S"),
             ("b", t + timedelta(minutes=8), (54.375164, 19.822567), "S"),
             ("c", t + timedelta(seconds=30), (54.3790, 19.8160), "S"),
             ("d", t + timedelta(seconds=31), (54.3790, 19.8160), "S")]   # seria w 1 s — nie zamrożona
    frozen = frozen_gps(items)
    assert set(frozen) == {"a", "b"}
    assert frozen["a"][2] == 2
    assert neighbour_before(items, frozen, "b") == "out"
    from photo_direction import neighbour_after
    later = items + [("next", t + timedelta(minutes=10), (54.3781, 19.8151), "S"),
                     ("late", t + timedelta(minutes=40), (54.3782, 19.8152), "S")]
    assert neighbour_after(later, frozen_gps(later), "a") == "next"
