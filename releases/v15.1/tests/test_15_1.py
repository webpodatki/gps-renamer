# SPDX-License-Identifier: GPL-3.0-or-later
"""15.1: „Zmień kolejność w nazwach” — rozpoznanie nazw, dziennik zmian, cofanie, plik QGIS."""
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from name_order import parse_name, plan, rename_geopackage, reorder_name  # noqa: E402

FOREST = "Polska - Elbląg - leśn. Dębica - oddz. 341 - OnePlus 12 - 2026-12-13 - 13-31 - 001.jpg"
PARCEL = "Polska - Elbląg - obr. 7 - dz. 1-2 - CPH2581 (OP595DL1) OnePlus - 2026-12-13 - 12-12 - 001.jpg"
FID = "Braniewo - 700-lecia - 39 - fid 4127 - Canon - 2026-11-26 - 10-00 - 002.jpg"


class NameOrderTests(unittest.TestCase):
    def test_date_first(self):
        self.assertEqual(reorder_name(FOREST, "date_place"),
                         "2026-12-13 - 13-31 - Polska - Elbląg - leśn. Dębica - oddz. 341 - OnePlus 12 - 001.jpg")
        self.assertEqual(reorder_name(PARCEL, "date_place"),
                         "2026-12-13 - 12-12 - Polska - Elbląg - obr. 7 - dz. 1-2 - CPH2581 (OP595DL1) OnePlus - 001.jpg")

    def test_round_trip_all_orders(self):
        for name in (FOREST, PARCEL, FID):
            for order in ("date_place", "fid_place", "place_date"):
                self.assertEqual(reorder_name(reorder_name(name, order), "place_date"), name)

    def test_fid_first(self):
        self.assertEqual(reorder_name(FID, "fid_place"),
                         "fid 4127 - Braniewo - 700-lecia - 39 - Canon - 2026-11-26 - 10-00 - 002.jpg")
        self.assertEqual(parse_name(reorder_name(FID, "fid_place"))["order"], "fid_place")

    def test_unknown_names(self):
        for name in ("IMG_20261213_124406_NR.jpg", "Elbląg - 2026-12-13 - 001.jpg", "a - b - c - 001.png",
                     "Elbląg - Ogarna - 2026-12-13 - 13-31.jpg"):
            self.assertIsNone(reorder_name(name, "date_place"))
        self.assertEqual(reorder_name("Elbląg - Brak_daty - 00-00 - 001.JPG", "date_place"),
                         "Brak_daty - 00-00 - Elbląg - 001.JPG")

    def test_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in (FOREST, PARCEL, "IMG_1.jpg", reorder_name(FID, "date_place")):
                (folder / name).write_bytes(b"x")
            rows = {old: (new, why) for old, new, why in plan(folder, "date_place")}
            self.assertTrue(rows[FOREST][0].startswith("2026-12-13 - 13-31 - Polska"))
            self.assertEqual(rows["IMG_1.jpg"], ("", "nazwa nie pochodzi z GPS Renamera"))
            self.assertEqual(rows[reorder_name(FID, "date_place")][1], "już w tej kolejności")

    def test_geopackage_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.gpkg"
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE zdjecia (nazwa TEXT, sciezka TEXT)")
                db.execute("INSERT INTO zdjecia VALUES (?, ?)", (FOREST, "D:\\zdj\\" + FOREST))
                db.commit()
            new = reorder_name(FOREST, "date_place")
            self.assertEqual(rename_geopackage(path, {FOREST: new}), 1)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT nazwa, sciezka FROM zdjecia").fetchone(), (new, "D:\\zdj\\" + new))


class JournalChainTests(unittest.TestCase):
    def test_second_rename_keeps_first_as_completed_and_undo(self):
        import GPS_Renamer as app
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "IMG_1.jpg").write_bytes(b"zdjecie")
            app.execute_rename_transaction(folder, [{"_original": "IMG_1.jpg", "_target": FOREST}])
            new = reorder_name(FOREST, "date_place")
            app.execute_rename_transaction(folder, [{"_original": FOREST, "_target": new}], kind="reorder")
            self.assertTrue((folder / new).is_file())
            done = app.completed_renames(folder)
            self.assertIn("IMG_1.jpg", done)
            self.assertIn(new, done)
            undo = app.undo_last_rename_transaction(folder)
            self.assertEqual(undo["kind"], "reorder")
            self.assertTrue((folder / FOREST).is_file())
            self.assertIn("IMG_1.jpg", app.completed_renames(folder))
            app.undo_last_rename_transaction(folder)
            self.assertTrue((folder / "IMG_1.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
