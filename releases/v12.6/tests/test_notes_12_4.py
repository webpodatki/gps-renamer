# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy 12.4: notatka zdjęć w postępie listy i w zakładce „Dokumentacja zdjęciowa”.
Uruchomienie: python tests/test_notes_12_4.py"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from object_list import DOCUMENTATION_SHEET  # noqa: E402
import excel_status  # noqa: E402
from test_documentation_12_3 import make_project, make_xlsx  # noqa: E402


class NoteTest(unittest.TestCase):
    def setUp(self):
        self.path = make_xlsx(tempfile.mkdtemp())
        self.project = make_project(self.path)

    def test_record_keeps_note_when_not_given(self):
        self.project.record("a", "101", "Gdańska 1", "2026-12-10", file="IMG_1.jpg", note="Szafka Vectra")
        self.project.record("a", "101", "Gdańska 1", "2026-12-10", file="IMG_1.jpg", renamed=True)
        self.assertEqual(self.project.progress["a"]["note"], "Szafka Vectra")
        self.project.record("a", "101", "Gdańska 1", "2026-12-10", file="IMG_1.jpg", note="")
        self.assertNotIn("note", self.project.progress["a"])

    def test_notes_per_object_without_repeats(self):
        for key in ("a", "b"):
            self.project.record(key, "101", "Gdańska 1", "2026-12-10", file=f"{key}.jpg", note="Szafka Vectra")
        self.project.record("c", "101", "Gdańska 1", "2026-12-10", file="c.jpg", note="Klatka zamknięta")
        self.assertEqual(self.project.states()["101"]["notes"], ["Szafka Vectra", "Klatka zamknięta"])

    def test_note_column_in_excel_and_user_remarks_kept(self):
        self.project.record("a", "101", "Gdańska 1", "2026-12-10", file="a.jpg", renamed=True, note="Szafka Vectra")
        excel_status.write_documentation(self.project)
        from openpyxl import load_workbook
        book = load_workbook(self.path)
        doc = book[DOCUMENTATION_SHEET]
        self.assertEqual([doc.cell(3, c).value for c in (9, 10)], ["Notatka", "Uwagi"])
        self.assertEqual(doc["I4"].value, "Szafka Vectra")
        doc["J4"] = "wrócić w piątek"
        book.save(self.path)
        excel_status.write_documentation(self.project)
        doc = load_workbook(self.path)[DOCUMENTATION_SHEET]
        self.assertEqual(doc["J4"].value, "wrócić w piątek")


if __name__ == "__main__":
    unittest.main()
