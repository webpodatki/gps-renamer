# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy 12.3: stany budynków, zakładka „Dokumentacja zdjęciowa”, mapa trasy, sprawdzanie wersji.
Uruchomienie: python tests/test_documentation_12_3.py"""
import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from object_list import DOCUMENTATION_SHEET, DONE, MISSING, PENDING, ObjectList, Project, read_table  # noqa: E402
import excel_status  # noqa: E402
from update_check import due, is_newer, version_tuple  # noqa: E402
from view_map import build_html, build_route_html, photo_color  # noqa: E402


def make_xlsx(folder):
    from openpyxl import Workbook
    book = Workbook()
    sheet = book.active
    sheet.title = "Arkusz1"
    sheet.append(["fid", "wojewodztwo", "miasto", "ulica", "nr", "wkt_geom"])
    sheet.append([101, "warmińsko-mazurskie", "Braniewo", "Gdańska", "1", "POLYGON((0 0,1 0,1 1,0 0))"])
    sheet.append([102, "warmińsko-mazurskie", "Braniewo", "Gdańska", "3", "POLYGON((0 0,1 0,1 1,0 0))"])
    sheet.append([103, "warmińsko-mazurskie", "Braniewo", "Królewiecka", "5", "POLYGON((0 0,1 0,1 1,0 0))"])
    path = Path(folder) / "Braniewo_lista.xlsx"
    book.save(path)
    return path


def make_project(table_path):
    folder = Path(tempfile.mkdtemp())
    objects = ObjectList.from_table(table_path)
    (folder / "lista.json").write_text(json.dumps(objects.to_json(), ensure_ascii=False), encoding="utf-8")
    return Project(folder)


class StatesTest(unittest.TestCase):
    def setUp(self):
        self.project = make_project(make_xlsx(tempfile.mkdtemp()))

    def test_fid_is_object_id(self):
        self.assertEqual([e["id"] for e in self.project.objects.entries], ["101", "102", "103"])

    def test_states(self):
        self.project.record("a", "101", "Gdańska 1", "2026-12-10", file="IMG_1.jpg", renamed=True)
        self.project.record("b", "102", "Gdańska 3", "2026-12-10", file="IMG_2.jpg", renamed=False)
        states = self.project.states()
        self.assertEqual(states["101"]["state"], DONE)
        self.assertEqual(states["102"]["state"], PENDING)
        self.assertEqual(states["103"]["state"], MISSING)
        # Dopasowane w tej analizie, ale jeszcze niezatwierdzone → też ◐.
        self.assertEqual(self.project.states({"103": 2})["103"]["state"], PENDING)

    def test_rename_and_undo(self):
        self.project.record("b", "102", "Gdańska 3", "2026-12-10", file="IMG_2.jpg")
        self.assertEqual(self.project.mark_renamed({"IMG_2.jpg": "Braniewo - Gdańska 3.jpg"}), 1)
        self.assertEqual(self.project.states()["102"]["state"], DONE)
        self.project.mark_renamed({"Braniewo - Gdańska 3.jpg": "IMG_2.jpg"}, renamed=False)
        self.assertEqual(self.project.states()["102"]["state"], PENDING)

    def test_progress_before_12_2_counts_as_documented(self):
        self.project.progress["old"] = {"id": "103", "address": "Królewiecka 5", "date": "2026-12-01"}
        self.assertEqual(self.project.states()["103"]["state"], DONE)


class ExcelTest(unittest.TestCase):
    def setUp(self):
        self.path = make_xlsx(tempfile.mkdtemp())
        self.project = make_project(self.path)
        self.project.record("a", "101", "Gdańska 1", "2026-12-10", file="IMG_1.jpg", renamed=True)
        self.project.record("b", "101", "Gdańska 1", "2026-12-10", file="IMG_3.jpg", renamed=True)

    def sheet(self):
        from openpyxl import load_workbook
        return load_workbook(self.path)

    def test_sheet_written_and_first_sheet_untouched(self):
        target, backup, counts = excel_status.write_documentation(self.project, now=datetime(2026, 12, 10, 18, 5))
        self.assertEqual(target, self.path)
        self.assertTrue(backup.is_file())
        self.assertEqual(counts, {DONE: 1, PENDING: 0, MISSING: 2})
        book = self.sheet()
        self.assertEqual(book.sheetnames, ["Arkusz1", DOCUMENTATION_SHEET])
        first = [list(r) for r in book["Arkusz1"].iter_rows(values_only=True)]
        self.assertEqual(first[0], ["fid", "wojewodztwo", "miasto", "ulica", "nr", "wkt_geom"])
        self.assertEqual(first[1][0], 101)
        doc = book[DOCUMENTATION_SHEET]
        self.assertEqual(doc["A1"].value, "Stan na: 2026-12-10, godz. 18:05")
        self.assertEqual(doc.auto_filter.ref, "A3:J6")
        row = [c.value for c in doc[4]]
        self.assertEqual(row[:8], [101, "warmińsko-mazurskie", "Braniewo", "Gdańska", "1", "✔ Udokumentowany",
                                   "2026-12-10", 2])
        self.assertEqual(doc["F5"].value, "✖ Brak zdjęcia")

    def test_notes_are_kept(self):
        excel_status.write_documentation(self.project)
        book = self.sheet()
        book[DOCUMENTATION_SHEET]["J5"] = "Klatka zamknięta, wrócić w piątek"
        book.save(self.path)
        self.project.record("c", "102", "Gdańska 3", "2026-12-11", file="IMG_9.jpg", renamed=False)
        excel_status.write_documentation(self.project)
        doc = self.sheet()[DOCUMENTATION_SHEET]
        self.assertEqual(doc["J5"].value, "Klatka zamknięta, wrócić w piątek")
        self.assertEqual(doc["F5"].value, "◐ Zdjęcia czekają na zapis")

    def test_own_sheet_is_not_read_as_list(self):
        excel_status.write_documentation(self.project)
        headers, rows = read_table(self.path)
        self.assertEqual(headers[0], "fid")
        self.assertEqual(len(rows), 3)

    def test_open_file_gives_clear_message(self):
        (self.path.parent / ("~$" + self.path.name)).write_text("x")
        with self.assertRaises(excel_status.ExcelBusy) as ctx:
            excel_status.write_documentation(self.project)
        self.assertIn("Zamknij", str(ctx.exception))

    def test_csv_list_gets_separate_file(self):
        folder = Path(tempfile.mkdtemp())
        csv_path = folder / "lista.csv"
        csv_path.write_text("fid;miasto;ulica;nr\n7;Braniewo;Gdańska;1\n", encoding="utf-8")
        project = make_project(csv_path)
        target, backup, _ = excel_status.write_documentation(project)
        self.assertEqual(target.name, "lista_dokumentacja.xlsx")
        self.assertIsNone(backup)
        self.assertTrue(csv_path.read_text(encoding="utf-8").startswith("fid;"))


class MapsTest(unittest.TestCase):
    def test_route_map_has_states_and_switch(self):
        page = build_route_html({}, [], [
            {"lat": 54.38, "lon": 19.82, "label": "Gdańska 1", "id": "101", "state": DONE, "near": True,
             "photos": 2, "dates": ["2026-12-10"]},
            {"lat": 54.39, "lon": 19.83, "label": "Gdańska 3", "id": "102", "state": MISSING, "near": False,
             "photos": 0, "dates": []}])
        self.assertIn("wszystkie z listy", page)
        self.assertIn("przy trasie", page)
        self.assertIn('"state": "done"', page)

    def test_photo_colour_fixed_by_position(self):
        self.assertEqual(photo_color(0), photo_color(10))
        page = build_html([{"name": "a.jpg", "lat": 54.3, "lon": 19.8, "color": photo_color(3)}])
        self.assertIn('"color": "%s"' % photo_color(3), page)


class UpdateCheckTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(version_tuple("v12.10"), (12, 10))
        self.assertTrue(is_newer("12.3", "12.2"))
        self.assertTrue(is_newer("v14.0", "12.2"))
        self.assertFalse(is_newer("12.2", "12.2"))
        self.assertFalse(is_newer("", "12.2"))

    def test_once_a_day(self):
        self.assertTrue(due("", date(2026, 12, 10)))
        self.assertFalse(due("2026-12-10", date(2026, 12, 10)))
        self.assertTrue(due("2026-12-09", date(2026, 12, 10)))

    def test_no_internet_is_quiet(self):
        import update_check
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertIsNone(update_check.latest_release("test"))


def make_prg(folder, rows):
    import sqlite3
    path = Path(folder) / "prg-28.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE addresses(lat REAL, lon REAL, city TEXT, street TEXT, number TEXT)")
        db.executemany("INSERT INTO addresses VALUES (?,?,?,?,?)", rows)
    return path


class AddressLookupTest(unittest.TestCase):
    def setUp(self):
        from address_lookup import AddressLookup, prg_databases
        folder = tempfile.mkdtemp()
        make_prg(folder, [(53.73400, 20.48600, "Olsztyn", "Jerzego Bukowskiego", "2"),
                          (53.73420, 20.48640, "Olsztyn", "Jerzego Bukowskiego", "4"),
                          (53.73300, 20.48500, "Olsztyn", "Jarocka", "78F")])
        csv_path = Path(tempfile.mkdtemp()) / "olsztyn.csv"
        csv_path.write_text("fid;miasto;ulica;nr;lat;lon\n1234;Olsztyn;Bukowskiego;2;53.73401;20.48601\n",
                            encoding="utf-8")
        self.objects = ObjectList.from_table(csv_path)
        self.lookup = AddressLookup(prg_databases([folder]), self.objects)
        self.gps = (53.7336, 20.4857)

    def test_streets_list_first(self):
        streets = self.lookup.streets("Olsztyn", self.gps)
        self.assertEqual(streets[0], ("Bukowskiego", True))
        self.assertIn(("Jarocka", False), streets)
        self.assertNotIn(("Jerzego Bukowskiego", False), streets)  # ta sama ulica co z listy

    def test_numbers_with_list_id(self):
        numbers = self.lookup.numbers("Olsztyn", "Bukowskiego", self.gps)
        self.assertEqual(numbers[0][0], "2")
        self.assertEqual(numbers[0][2], "1234")
        self.assertEqual([n for n, _m, _i in numbers], ["2", "4"])

    def test_at_point(self):
        found = self.lookup.at_point(53.73402, 20.48603)
        self.assertEqual(found[:3], ("Olsztyn", "Bukowskiego", "2"))
        self.assertEqual(found[4], "1234")
        prg = self.lookup.at_point(53.73301, 20.48502)
        self.assertEqual(prg[:3], ("Olsztyn", "Jarocka", "78F"))


class ManyListsTest(unittest.TestCase):
    def test_best_list_by_city_and_progress_kept(self):
        from object_list import best_project_for_cities, saved_projects
        root = Path(tempfile.mkdtemp())
        folder = Path(tempfile.mkdtemp())
        braniewo = folder / "Braniewo.csv"
        braniewo.write_text("miasto;ulica;nr\nBraniewo;Gdańska;1\nBraniewo;Gdańska;3\n", encoding="utf-8")
        olsztyn = folder / "Olsztyn.csv"
        olsztyn.write_text("miasto;ulica;nr\nOlsztyn;Bukowskiego;2\n", encoding="utf-8")
        first = Project.from_objects(ObjectList.from_table(braniewo), root)
        Project.from_objects(ObjectList.from_table(olsztyn), root)
        projects = saved_projects(root)
        self.assertEqual(len(projects), 2)
        self.assertEqual(best_project_for_cities(projects, {"Olsztyn": 5, "Braniewo": 1}).name, "Olsztyn")
        # Ponowne wczytanie listy z kolumną fid: postęp przechodzi na nowe ID według wiersza.
        first.record("k", "W3", "Gdańska 3", "2026-12-10", file="a.jpg", renamed=True)
        first.save()
        braniewo.write_text("fid;miasto;ulica;nr\n11;Braniewo;Gdańska;1\n13;Braniewo;Gdańska;3\n", encoding="utf-8")
        again = Project.from_objects(ObjectList.from_table(braniewo), root)
        self.assertEqual(again.progress["k"]["id"], "13")
        self.assertEqual(again.states()["13"]["state"], DONE)


class MapBridgeTest(unittest.TestCase):
    def test_only_with_key(self):
        import urllib.error
        import urllib.request
        from map_bridge import MapBridge
        bridge = MapBridge()
        url = bridge.start()
        try:
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(url.replace(bridge.token, "zly") + "&lat=1&lon=2", timeout=5)
            urllib.request.urlopen(url + "&lat=53.7&lon=20.4&id=1234", timeout=5).read()
            self.assertEqual(bridge.take(), (53.7, 20.4, "1234"))
        finally:
            bridge.stop()

    def test_page_and_answer(self):
        import json
        import urllib.request
        from map_bridge import MapBridge
        bridge = MapBridge()
        url = bridge.start()
        try:
            page = bridge.serve_page("<html>mapa</html>")
            self.assertIn("mapa", urllib.request.urlopen(page, timeout=5).read().decode())
            seq = json.loads(urllib.request.urlopen(url + "&json=1&lat=53.7&lon=20.4", timeout=5).read())["n"]
            self.assertEqual(bridge.take(), (53.7, 20.4, ""))
            self.assertEqual(bridge.last_seq, seq)
            stan = url.replace("/wybierz", "/stan") + f"&n={seq}"
            self.assertEqual(json.loads(urllib.request.urlopen(stan, timeout=5).read())["text"], "")
            bridge.report(seq, "✔ Wpisano")
            self.assertEqual(json.loads(urllib.request.urlopen(stan, timeout=5).read())["text"], "✔ Wpisano")
        finally:
            bridge.stop()


if __name__ == "__main__":
    unittest.main()
