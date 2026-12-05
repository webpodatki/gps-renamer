import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path


_test_root = tempfile.TemporaryDirectory(prefix="gps-renamer-tests-")
_test_home = Path(_test_root.name)
(_test_home / "home" / "Desktop").mkdir(parents=True)
(_test_home / "appdata").mkdir()
os.environ["USERPROFILE"] = str(_test_home / "home")
os.environ["APPDATA"] = str(_test_home / "appdata")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from GPS_Renamer_v8_2_4 import (
    build_rename_preview,
    execute_rename_transaction,
    read_photo,
    undo_last_rename_transaction,
)
from gps_renamer_naming import build_proposed_names, format_camera_label
from PIL import Image


class NamingFormatTests(unittest.TestCase):
    def row(self, name, *, dt=None, city="Olsztyn",
            street="Aleja Generała Władysława Sikorskiego",
            number="19", make="OnePlus", model="OnePlus 12"):
        return {
            "path": Path(name),
            "dt": dt or datetime(2026, 9, 3, 12, 30, 45),
            "date": "2026-09-03",
            "city": city,
            "street": street,
            "number": number,
            "camera": {"make": make, "model": model},
        }

    def test_exact_format_preserves_polish_and_camera_brand_case(self):
        names = build_proposed_names([self.row("source.jpg")])
        self.assertEqual(
            names[0]["proposed"],
            "Olsztyn - Aleja Generała Władysława Sikorskiego - 19 - "
            "OnePlus 12 - 2026-09-03 - 001.jpg",
        )

    def test_make_is_not_duplicated_when_model_repeats_it(self):
        self.assertEqual(format_camera_label("OnePlus", "OnePlus OnePlus 12"),
                         "OnePlus 12")
        self.assertEqual(format_camera_label("OnePlus", "OnePlus 12"),
                         "OnePlus 12")

    def test_missing_camera_uses_human_readable_placeholder(self):
        self.assertEqual(format_camera_label("", ""), "Nieznany aparat")
        proposed = build_proposed_names([
            self.row("source.jpg", make="", model="")
        ])[0]["proposed"]
        self.assertIn(" - Nieznany aparat - ", proposed)
        self.assertNotIn("APARAT", proposed)
        self.assertNotIn("CAMERA", proposed)

    def test_address_capitalization_preserves_diacritics(self):
        proposed = build_proposed_names([
            self.row("source.jpg", city="OLSZTYN",
                     street="ALEJA GENERAŁA WŁADYSŁAWA SIKORSKIEGO")
        ])[0]["proposed"]
        self.assertTrue(proposed.startswith(
            "Olsztyn - Aleja Generała Władysława Sikorskiego - "
        ))

    def test_identical_prefixes_get_deterministic_three_digit_counters(self):
        rows = [
            self.row("c.jpg"),
            self.row("a.jpg"),
            self.row("b.jpg"),
        ]
        names = build_proposed_names(rows)
        self.assertEqual(
            [Path(row["proposed"]).name for row in names],
            [
                "Olsztyn - Aleja Generała Władysława Sikorskiego - 19 - "
                "OnePlus 12 - 2026-09-03 - 001.jpg",
                "Olsztyn - Aleja Generała Władysława Sikorskiego - 19 - "
                "OnePlus 12 - 2026-09-03 - 002.jpg",
                "Olsztyn - Aleja Generała Władysława Sikorskiego - 19 - "
                "OnePlus 12 - 2026-09-03 - 003.jpg",
            ],
        )

    def test_camera_and_date_make_distinct_prefixes(self):
        rows = [
            self.row("a.jpg"),
            self.row("b.jpg", make="Apple", model="iPhone 15"),
            self.row("c.jpg", dt=datetime(2026, 9, 4, 12, 30, 45)),
        ]
        names = build_proposed_names(rows)
        proposed = [row["proposed"] for row in names]
        self.assertIn(" - OnePlus 12 - 2026-09-03 - 001.jpg", proposed[0])
        self.assertIn(" - Apple iPhone 15 - 2026-09-03 - 001.jpg", proposed[1])
        self.assertIn(" - OnePlus 12 - 2026-09-04 - 001.jpg", proposed[2])

    def test_exif_make_and_model_are_read_from_photo(self):
        photo = Path(_test_root.name) / "camera-exif.jpg"
        image = Image.new("RGB", (2, 2), "white")
        exif = image.getexif()
        exif[271] = "OnePlus"
        exif[272] = "OnePlus 12"
        exif[36867] = "2026:09:03 12:30:45"
        image.save(photo, exif=exif)
        _, _, camera = read_photo(photo)
        self.assertEqual(camera["make"], "OnePlus")
        self.assertEqual(camera["model"], "OnePlus 12")
        self.assertEqual(format_camera_label(camera["make"], camera["model"]),
                         "OnePlus 12")

    def test_existing_target_remains_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "source.jpg").write_bytes(b"test source")
            (folder / "target.jpg").write_bytes(b"existing target")
            preview = build_rename_preview(folder, [{
                "Oryginalna nazwa": "source.jpg",
                "Proponowana nazwa": "target.jpg",
                "GPS": "53.77,20.48",
                "Pewność dopasowania": "WYSOKA",
                "Adres kompletny": "TAK",
            }])
            self.assertFalse(preview[0]["_approved"])
            self.assertIn("plik docelowy już istnieje", preview[0]["_reason"])

    def test_no_gps_and_uncertain_address_keep_review_safeguards(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "no-gps.jpg").write_bytes(b"photo")
            (folder / "uncertain.jpg").write_bytes(b"photo")
            preview = build_rename_preview(folder, [
                {
                    "Oryginalna nazwa": "no-gps.jpg",
                    "Proponowana nazwa": "unused.jpg",
                    "GPS": "",
                    "Pewność dopasowania": "BRAK",
                },
                {
                    "Oryginalna nazwa": "uncertain.jpg",
                    "Proponowana nazwa": "uncertain-name.jpg",
                    "GPS": "53.77,20.48",
                    "Pewność dopasowania": "ŚREDNIA",
                    "Kandydaci": "Olsztyn, Aleja Generała Sikorskiego 19",
                },
            ])
            self.assertFalse(preview[0]["_approved"])
            self.assertIn("Brak GPS", preview[0]["_reason"])
            self.assertFalse(preview[1]["_approved"])
            self.assertIn("Doprecyzować ręcznie", preview[1]["_reason"])

    def test_temporary_file_can_be_renamed_and_undone(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder / "source.jpg"
            original_bytes = b"temporary test photo bytes"
            source.write_bytes(original_bytes)
            proposed = build_proposed_names([
                self.row("source.jpg")
            ])[0]["proposed"]
            preview = build_rename_preview(folder, [{
                "Oryginalna nazwa": source.name,
                "Proponowana nazwa": proposed,
                "GPS": "53.77,20.48",
                "Pewność dopasowania": "WYSOKA",
                "Adres kompletny": "TAK",
            }])
            self.assertTrue(preview[0]["_approved"])

            transaction = execute_rename_transaction(folder, preview)
            renamed = folder / proposed
            self.assertEqual(transaction["status"], "COMPLETED")
            self.assertEqual(renamed.read_bytes(), original_bytes)

            undo = undo_last_rename_transaction(folder)
            self.assertEqual(undo["status"], "UNDO_COMPLETED")
            self.assertEqual(source.read_bytes(), original_bytes)
            self.assertFalse(renamed.exists())

    def test_original_extension_case_is_preserved(self):
        name = build_proposed_names([self.row("source.JPEG")])[0]["proposed"]
        self.assertTrue(name.endswith(".JPEG"))


if __name__ == "__main__":
    unittest.main()
