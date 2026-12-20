# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Testy 12.7: podświetlanie zamiast ptaszków, przypisywanie adresu (✎), „Zatwierdź grupę”, „Pomiń”,
klik w klin na mapie, zwijana legenda trasy.
Uruchomienie: python tests/test_12_7.py"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from view_map import build_html, build_route_html  # noqa: E402

try:
    from PySide6.QtWidgets import QApplication, QWidget
    import qt_workbench
    from qt_address_review import Photo
except ImportError:  # bez Qt (np. serwer bez bibliotek graficznych) — testy okna pomijamy
    QApplication = None

ADDRESS = ("Braniewo", "700-lecia", "39")
OTHER = ("Braniewo", "700-lecia", "33")


class MapHtmlTest(unittest.TestCase):
    def test_compact_map_reports_cone_click(self):
        page = build_html([{"name": "A.jpg", "lat": 54.38, "lon": 19.82, "direction": 30}], compact=True)
        self.assertIn("window.gpsFocus", page)
        self.assertIn("'gps-pick|'", page)
        self.assertIn("toBounds(80)", page)  # min. 40 m od środka

    def test_route_legend_sections(self):
        page = build_route_html({"OnePlus": [("2026-12-10 10:00:00", 54.38, 19.82, "A.jpg", False)]},
                                buildings=[{"lat": 54.381, "lon": 19.821, "label": "B 1", "id": "1",
                                            "state": "missing", "near": True}])
        self.assertIn("sec('route'", page)
        self.assertIn("sec('build'", page)
        self.assertIn("'gps-legend|'", page)


@unittest.skipIf(QApplication is None, "brak Qt")
class WorkbenchFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    review_state = {}

    def setUp(self):
        self.saved = {}
        self.review_state = dict(type(self).review_state)
        from PySide6.QtCore import QSettings
        settings = QSettings("GPS Renamer", "Sprawdz")
        settings.remove("camera_filter")
        settings.remove("sort_mode")
        folder = Path(tempfile.mkdtemp())
        names = [f"IMG_{i}.jpg" for i in range(4)]
        alternatives = ((ADDRESS, 20.0, "PRG"), (OTHER, 25.0, "PRG"))
        photos = [Photo(n, f"2026-12-10 10:0{i}:00", (54.38 + i * 1e-4, 19.82), ADDRESS, alternatives=alternatives,
                        locality="Braniewo") for i, n in enumerate(names)]
        rows = {p.name: {"_original": p.name, "_target": p.name, "_safe": True, "_reason": "", "Miasto": "Braniewo",
                         "Ulica": "700-lecia", "Numer budynku": "", "Powód oceny": "",
                         "ID aparatu": "samsung" if p.name == names[3] else "oneplus"} for p in photos}
        test = self

        class Backend:
            def __init__(self):
                self.folder = folder

            def read(self):
                current = [p if p.name not in test.saved else Photo(p.name, p.capture_time, p.gps, test.saved[p.name],
                                                                     confirmed=True) for p in photos]
                out = {}
                for p in current:
                    row = dict(rows[p.name])
                    if p.confirmed:
                        row.update({"_target": "nowa " + p.name, "Numer budynku": p.address[2]})
                    out[p.name] = row
                return out, current

            def save(self, choices, replace=False):
                test.saved.update(choices)

            def editable(self):
                return True

            def preview(self, name, parts, note=""):
                return f"{parts[1]} {parts[2]} {name}"

            def decisions(self):
                return dict(test.saved)

            def restore(self, decisions):
                test.saved.clear()
                test.saved.update(decisions)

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

            def load_review_state(self):
                return dict(test.review_state)

            def save_review_state(self, **values):
                test.review_state = values

            def __getattr__(self, name):
                return None

        self.names = names
        self.window = qt_workbench.Workbench(App(), Backend())

    def tearDown(self):
        self.window.close()

    def test_no_checkboxes_and_whole_group_without_highlight(self):
        w = self.window
        self.assertFalse(any(control is not None for _frame, control in w.photo_rows.values()))
        self.assertEqual(len(w.edit_targets()), 4)
        self.assertIn("całej grupy", w.target_info.text())

    def test_assign_split_and_confirm_group(self):
        w = self.window
        w.highlighted = {self.names[0], self.names[1]}
        w.refresh_highlights()
        w.choose_candidate(ADDRESS)
        w.highlighted = {self.names[2]}
        w.choose_candidate(OTHER)
        self.assertEqual(w.nearest_drafts[self.names[0]], ADDRESS)
        self.assertEqual(w.nearest_drafts[self.names[2]], OTHER)
        self.assertEqual(self.saved, {})  # ✎ — jeszcze nic nie zapisano
        self.assertTrue(w.confirm_btn.isEnabled())
        w.confirm_group()
        self.assertEqual(set(self.saved), set(self.names[:3]))  # bez adresu zostaje w grupie
        self.assertEqual(self.saved[self.names[2]], OTHER)
        self.assertEqual(sum(len(g.members) for g in w.groups.values() if g.phase == "ready"), 3)

    def test_highlight_released_after_assign(self):
        # 14.0: po kliknięciu propozycji podświetlenie znika, a kolejny klik nie nadpisuje już przypisanych zdjęć.
        w = self.window
        w.highlighted = {self.names[0], self.names[1]}
        w.refresh_highlights()
        w.choose_candidate(ADDRESS)
        self.assertEqual(w.highlighted, set())
        w.choose_candidate(OTHER)
        self.assertEqual(w.nearest_drafts[self.names[0]], ADDRESS)
        self.assertEqual(w.nearest_drafts[self.names[1]], ADDRESS)
        self.assertEqual(w.nearest_drafts[self.names[2]], OTHER)
        self.assertEqual(w.nearest_drafts[self.names[3]], OTHER)

    def test_camera_filter_hides_other_cameras(self):
        # 14.0 (Rafał 2026-12-13): przy filtrze „OnePlus” w grupie nie ma zdjęć z Samsunga.
        w = self.window
        w.sort_mode = "time"
        w.set_camera_filter("oneplus")
        shown = [p.name for g in w.groups.values() if w.camera_matches(g) for p in g.members]
        self.assertEqual(sorted(shown), sorted(self.names[:3]))
        w.set_camera_filter("")
        self.assertEqual(sum(len(g.members) for g in w.groups.values()), 4)
        self.assertEqual(len(w.groups), 1)

    def test_drafts_saved_and_restored(self):
        # 14.0: „Kontynuuj” — wybory ✎ i ostatnia grupa wracają po ponownym otwarciu okna Sprawdź.
        w = self.window
        w.highlighted = {self.names[1]}
        w.choose_candidate(OTHER)
        self.assertEqual(self.review_state["drafts"], {self.names[1]: list(OTHER)})
        w.close()
        self.window = qt_workbench.Workbench(w.app, w.backend)
        self.assertEqual(self.window.nearest_drafts.get(self.names[1]), OTHER)
        self.assertIn("Przywrócono", self.window.message.text())

    def test_certain_respects_camera_filter(self):
        w = self.window
        w.sort_mode = "time"
        w.set_camera_filter("samsung")
        self.assertTrue(all(w.camera_matches(g) is False or
                            all(w.photo_camera(p) == "samsung" for p in g.members) for g in w.groups.values()))
        self.assertEqual([p.name for g in w.groups.values() if w.camera_matches(g) for p in g.members],
                         [self.names[3]])

    def test_skip_and_undo(self):
        w = self.window
        w.skip_photos(self.names[3])
        self.assertIn(self.names[3], w.skipped)
        w.undo()
        self.assertNotIn(self.names[3], w.skipped)

    def test_cone_click_highlights(self):
        w = self.window
        w.map_title(f"gps-pick|0|1|{self.names[2]}")
        self.assertEqual(w.highlighted, {self.names[2]})
        w.map_title(f"gps-pick|1|2|{self.names[3]}")
        self.assertEqual(w.highlighted, {self.names[2], self.names[3]})
        w.clear_highlight()
        self.assertEqual(w.highlighted, set())


if __name__ == "__main__":
    unittest.main()
