# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy 14.0: model nazwy (pola, fid, notatka), bloki trasy ≥ 300 m, trasy FIT, plik stanu pracy,
adres Geoportalu, przerwana zmiana nazw i jej cofnięcie, zgodne liczniki w oknie Sprawdź.
Uruchomienie: python tests/test_14_0.py"""
import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app_core import (NameModel, fid_text, geoportal_url, load_work_state, note_text, save_work_state,  # noqa: E402
                      split_blocks, _pl1992)
from gpx_track import Track, folder_tracks, read_fit_points  # noqa: E402
from view_map import split_walk  # noqa: E402


def fit_file(path, points):
    """Minimalny plik FIT: definicja komunikatu „record” (20) i punkty (czas, lat, lon)."""
    body = bytearray(bytes([0x40, 0, 0]) + struct.pack("<HB", 20, 3) + bytes([253, 4, 0x86, 0, 4, 0x85, 1, 4, 0x85]))
    for seconds, lat, lon in points:
        body += bytes([0]) + struct.pack("<Iii", seconds, int(lat / 180 * 2 ** 31), int(lon / 180 * 2 ** 31))
    Path(path).write_bytes(struct.pack("<BBHI4s", 12, 16, 100, len(body), b".FIT") + body + b"\0\0")


class NameModelTest(unittest.TestCase):
    def test_default_order_and_fid(self):
        model = NameModel()
        self.assertEqual(model.example(),
                         "Gdańsk - Ogarna - 128 - fid 4127 - Canon EOS R6 - 2026-11-26 - 10-15 - 001.jpg")

    def test_date_first_with_country_and_note(self):
        model = NameModel(order="date_place", country=True, note=True)
        parts = model.compose(date="2026-12-10", time="10-00", place=["Braniewo", "700-lecia", "39"],
                              country="Polska", fid="4127", note="Szafka uszkodzona", camera="OnePlus 12")
        self.assertEqual(parts, ["2026-12-10", "10-00", "Polska", "Braniewo", "700-lecia", "39", "fid 4127",
                                 "Szafka uszkodzona", "OnePlus 12"])

    def test_fields_switched_off(self):
        model = NameModel(camera=False, fid=False)
        parts = model.compose(date="d", time="t", place=["A", "B", "1"], fid="7", note="x", camera="Cam")
        self.assertEqual(parts, ["A", "B", "1", "d", "t"])  # notatka bez „do nazwy pliku” nie wchodzi

    def test_note_marked_for_name_goes_in_even_when_field_off(self):
        parts = NameModel().compose(date="d", time="t", place=["A"], note="krótko", note_in_name=True, camera="C")
        self.assertEqual(parts, ["A", "krótko", "C", "d", "t"])

    def test_settings_roundtrip(self):
        model = NameModel(order="date_place", country=True, camera=False, fid=False, note=True, auto_review=False)
        again = NameModel.from_settings(json.loads(json.dumps(model.to_settings())))
        self.assertEqual(again.to_settings(), model.to_settings())
        self.assertEqual(NameModel.from_settings({"name_order": "zły"}).order, "place_date")

    def test_fid_and_note_text(self):
        self.assertEqual(fid_text("4127.0"), "fid 4127")
        self.assertEqual(fid_text("fid 12"), "fid 12")
        self.assertEqual(fid_text(""), "")
        self.assertLessEqual(len(note_text("a" * 80)), 40)
        self.assertNotIn("/", note_text("szafka/skrzynka"))


class BlocksTest(unittest.TestCase):
    def test_jump_of_300_m_starts_new_block(self):
        points = [("a", (54.3800, 19.82)), ("b", (54.3810, 19.82)),  # ok. 111 m — ten sam blok
                  ("c", (54.3840, 19.82)),                            # ok. 334 m — nowy blok
                  ("d", None), ("e", (54.3841, 19.82))]
        blocks = split_blocks(points)
        self.assertEqual([b["keys"] for b in blocks], [["a", "b"], ["c", "d", "e"]])
        self.assertAlmostEqual(blocks[0]["km"], 0.111, places=2)
        self.assertGreater(blocks[1]["jump"], 300)

    def test_route_map_has_no_long_line(self):
        # przejazd z postojem: 400 m w 10 minut (2,4 km/h) — dawniej linia, od 14.0 przerwa
        items = [("2026-12-10 10:00:00", 54.3800, 19.82), ("2026-12-10 10:01:00", 54.3801, 19.82),
                 ("2026-12-10 10:11:00", 54.3837, 19.82), ("2026-12-10 10:12:00", 54.3838, 19.82)]
        segments, drives = split_walk(items)
        self.assertEqual(len(segments), 2)
        self.assertEqual(drives, [])


class FitTest(unittest.TestCase):
    def test_fit_points_and_track(self):
        folder = Path(tempfile.mkdtemp())
        path = folder / "trening.fit"
        start = 1100000000  # 2024-11-08 11:33:20 UTC
        fit_file(path, [(start, 54.38, 19.82), (start + 60, 54.381, 19.821)])
        points = read_fit_points(path)
        self.assertEqual(len(points), 2)
        self.assertAlmostEqual(points[0][1], 54.38, places=5)
        track = Track.from_file(path)
        self.assertEqual(len(track.points), 2)
        self.assertEqual(folder_tracks(folder, {points[0][0].astimezone().date()}), [str(path)])

    def test_broken_fit(self):
        path = Path(tempfile.mkdtemp()) / "zly.fit"
        path.write_bytes(b"\x0e\x10\x00\x00\xff\x00\x00\x00.FIT\x00\x00\x41")
        with self.assertRaises(ValueError):
            read_fit_points(path)


class StateAndGeoportalTest(unittest.TestCase):
    def test_work_state_is_merged_and_atomic(self):
        folder = Path(tempfile.mkdtemp())
        save_work_state(folder, photo_folder="C:/Zdjęcia", counts={"photos": 3})
        save_work_state(folder, search_radius=35)
        state = load_work_state(folder)
        self.assertEqual(state["photo_folder"], "C:/Zdjęcia")
        self.assertEqual(state["search_radius"], 35)
        self.assertEqual([p.name for p in folder.iterdir()], ["praca_gps_renamer.json"])

    def test_geoportal_url_in_puwg_1992(self):
        url = geoportal_url(54.38, 19.82)
        self.assertTrue(url.startswith("https://mapy.geoportal.gov.pl/imap/Imgp_2.html?"))
        x, y = _pl1992(54.38, 19.82)
        self.assertAlmostEqual(x, 553243, delta=2)
        self.assertAlmostEqual(y, 724303, delta=2)
        self.assertIn(f"bbox={x - 60:.0f},{y - 60:.0f}", url)


class InterruptedRenameTest(unittest.TestCase):
    def test_interruption_keeps_photos_and_can_be_undone(self):
        import GPS_Renamer as app
        folder = Path(tempfile.mkdtemp())
        for name in ("a.jpg", "b.jpg", "c.jpg"):
            (folder / name).write_bytes(name.encode() * 50)
        rows = [{"_original": n, "_target": f"Nowa {n}"} for n in ("a.jpg", "b.jpg", "c.jpg")]
        real = app._rename_with_retry
        calls = {"n": 0}

        def flaky(source, destination):
            calls["n"] += 1
            if calls["n"] == 2:
                raise PermissionError("Plik jest zablokowany")
            real(source, destination)

        with mock.patch.object(app, "_rename_with_retry", flaky):
            with self.assertRaises(app.RenameInterrupted):
                app.execute_rename_transaction(folder, rows)
        names = sorted(p.name for p in folder.iterdir() if p.is_file())
        self.assertIn("Nowa a.jpg", names)
        self.assertIn("b.jpg", names)
        self.assertEqual(len([n for n in names if n.endswith(".jpg")]), 3)  # żadne zdjęcie nie zginęło
        app.undo_last_rename_transaction(folder)
        self.assertEqual(sorted(p.name for p in folder.iterdir() if p.suffix == ".jpg"), ["a.jpg", "b.jpg", "c.jpg"])

    def test_never_overwrites(self):
        import GPS_Renamer as app
        folder = Path(tempfile.mkdtemp())
        (folder / "a.jpg").write_bytes(b"1")
        (folder / "Nowa.jpg").write_bytes(b"2")
        with self.assertRaises(RuntimeError):
            app.execute_rename_transaction(folder, [{"_original": "a.jpg", "_target": "Nowa.jpg"}])
        self.assertEqual((folder / "Nowa.jpg").read_bytes(), b"2")


try:
    from PySide6.QtWidgets import QApplication, QWidget
    import qt_workbench
    from qt_address_review import Photo
except ImportError:  # bez Qt — testy okna pomijamy
    QApplication = None


@unittest.skipIf(QApplication is None, "brak Qt")
class CountersTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def test_header_filters_agree(self):
        folder = Path(tempfile.mkdtemp())
        addr, other = ("Braniewo", "700-lecia", "39"), ("Braniewo", "Gdańska", "1")
        photos = [Photo(f"A{i}.jpg", f"2026-12-10 10:0{i}:00", (54.38, 19.82 + i * 1e-5), addr, confirmed=True)
                  for i in range(3)]
        photos += [Photo(f"B{i}.jpg", f"2026-12-10 11:0{i}:00", (54.39, 19.83), None,
                         alternatives=((other, 10.0, "PRG"),)) for i in range(2)]
        rows = {p.name: {"_original": p.name, "_target": "nowa " + p.name if p.confirmed else p.name,
                         "_safe": True, "_reason": "", "Miasto": "Braniewo", "Ulica": "", "Numer budynku": ""}
                for p in photos}

        class Backend:
            def __init__(self):
                self.folder = folder

            def read(self):
                return {k: dict(v) for k, v in rows.items()}, photos

            def editable(self):
                return True

            def preview(self, name, parts, note=""):
                return name

            def undo_count(self):
                return 0

            def map_bridge(self):
                return None

            def __getattr__(self, name):
                return lambda *a, **k: {}

        class App:
            root = QWidget()
            running = False
            _active_naming_order = None

            def __getattr__(self, name):
                return None

        window = qt_workbench.Workbench(App(), Backend())
        try:
            self.assertIn("1 z 2</b> grup", window.counter.text())
            self.assertIn("3 z 5</b> zdjęć", window.counter.text())
            self.assertEqual(window.chips["done"].text(), "Gotowe 1")
            self.assertEqual(window.chips["review"].text(), "Decyzja 1")
            window.set_phase_filter("done")
            titles = [window.photo_list.item(i).text() for i in range(window.photo_list.count())]
            self.assertTrue(any("Gotowe do zmiany nazwy" in t for t in titles))
            self.assertFalse(any("Wymaga decyzji" in t for t in titles))
            window.set_phase_filter("done")  # drugi klik — wszystko
            self.assertIsNone(window.phase_filter)
        finally:
            window.close()


@unittest.skipIf(QApplication is None, "brak Qt")
class SettingsDialogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def test_dialog_keeps_model_and_returns_changes(self):
        from qt_home import SettingsDialog
        model = NameModel(camera=True, fid=True, country=False)
        dialog = SettingsDialog(None, model, 35, (25, 35, 50), False, "")
        self.assertTrue(dialog.camera.isChecked())
        self.assertTrue(dialog.fid.isChecked())
        self.assertIn("fid 4127", dialog.preview.text())
        dialog.country.setChecked(True)
        dialog.date_first.setChecked(True)
        values = dialog.values()
        self.assertEqual(values["radius"], 35)
        self.assertTrue(values["model"].country)
        self.assertEqual(values["model"].order, "date_place")
        self.assertTrue(model.camera and not model.country)  # oryginał bez zmian do „Zapisz”




class RecentPanelTest(unittest.TestCase):
    def test_items_and_continue_signal(self):
        from PySide6.QtWidgets import QApplication, QPushButton
        QApplication.instance() or QApplication([])
        from qt_home import RecentPanel
        panel = RecentPanel()
        self.assertTrue(panel.isHidden())
        panel.set_items([{"folder": "/tmp/Braniewo", "saved_at": "2026-12-13T08:00", "photos": 48, "renamed": 20}],
                        current="/tmp/Braniewo")
        self.assertFalse(panel.isHidden())
        buttons = panel.findChildren(QPushButton)
        self.assertEqual(buttons[0].text(), "Kontynuuj (bieżąca)")
        got = []
        panel.continue_requested.connect(got.append)
        buttons[0].click()
        self.assertEqual(got, ["/tmp/Braniewo"])


if __name__ == "__main__":
    unittest.main()
