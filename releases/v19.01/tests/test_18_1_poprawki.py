# SPDX-License-Identifier: GPL-3.0-or-later
"""18.1: poprawki po pełnym teście w Windows (raport 2026-12-22)."""
import os
import socket
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")

import GPS_Renamer as G  # noqa: E402
import place_names  # noqa: E402
import quick_net  # noqa: E402
import route_planner as rp  # noqa: E402


def _files(folder, count):
    rows = []
    for number in range(count):
        (folder / f"{number}.jpg").write_bytes(bytes([number + 1]) * 60)
        rows.append({"_original": f"{number}.jpg", "_target": f"Nowa {number}.jpg"})
    return rows


def _lock(monkeypatch, locked):
    real = G._rename_with_retry
    tried = []

    def rename(source, destination):
        tried.append(source.name)
        if locked is None or source.name in locked:
            raise G.PhotoLocked(f"Plik jest zablokowany: {source.name}")
        real(source, destination)
    monkeypatch.setattr(G, "_rename_with_retry", rename)
    return tried


def test_locked_photo_is_skipped_and_rest_renamed(tmp_path, monkeypatch):
    rows = _files(tmp_path, 10)
    with monkeypatch.context() as patch:
        _lock(patch, {"4.jpg"})
        with pytest.raises(G.RenameSkipped) as caught:
            G.execute_rename_transaction(tmp_path, rows)
    assert caught.value.skipped == ["4.jpg"] and "Zmieniono 9 z 10" in str(caught.value)
    names = {p.name for p in tmp_path.glob("*.jpg")}
    assert "4.jpg" in names and sum(name.startswith("Nowa") for name in names) == 9
    G.execute_rename_transaction(tmp_path, [rows[4]])  # po zamknięciu programu — druga próba
    G.undo_last_rename_transaction(tmp_path)
    G.undo_last_rename_transaction(tmp_path)
    assert {p.name for p in tmp_path.glob("*.jpg")} == {f"{n}.jpg" for n in range(10)}


def test_whole_folder_locked_stops_early(tmp_path, monkeypatch):
    rows = _files(tmp_path, 12)
    tried = _lock(monkeypatch, None)
    with pytest.raises(G.RenameInterrupted):
        G.execute_rename_transaction(tmp_path, rows)
    assert len(tried) == G.MAX_LOCKED


def test_note_slash_becomes_space():
    assert G.note_filename_part("uszkodzona/zamek") == "uszkodzona zamek"


def test_connection_skips_dead_server_and_remembers(monkeypatch):
    server = socket.create_server(("127.0.0.1", 0))
    good = server.getsockname()
    with socket.socket() as spare:
        spare.bind(("127.0.0.1", 0))
        dead = spare.getsockname()  # port zamknięty po wyjściu z bloku
    entry = (socket.AF_INET, socket.SOCK_STREAM, 6, "")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(*entry, dead), (*entry, good)])
    monkeypatch.setattr(quick_net, "_working", {})
    accepted = threading.Thread(target=lambda: [server.accept() for _ in range(2)], daemon=True)
    accepted.start()
    address = ("mapy.test", 443)
    with quick_net.connect(address, 20) as sock:
        assert sock.getpeername() == good and sock.gettimeout() == 20
    assert quick_net._working[address] == good
    quick_net.connect(address, 20).close()
    server.close()


def test_place_names_give_up_on_dead_osm():
    asked = []

    def fetch(url, data=None):
        if "overpass" in url:
            asked.append(url)
            raise OSError("brak odpowiedzi")
        return b"<empty/>"
    finder = place_names.PlaceFinder(fetch=fetch)
    finder._prng = lambda *a: []
    for number in range(8):
        finder.spot(54.1 + number / 10, 19.4)
    assert len(asked) == place_names.OSM_GIVE_UP * len(place_names.OVERPASS_URLS)


def test_maps_do_not_need_library_from_internet():
    import qgis_project
    import qt_planner
    import qt_trips
    import view_map
    from web_map import leaflet_head
    head = leaflet_head()
    assert 'version="1.9.4"' in head and "url(images/" not in head and "tileerror" in head
    page = view_map.build_html([])
    assert "cdnjs" not in page + qt_trips.MAP_HTML + qt_planner.PLAN_HTML and head in page
    assert "LEAFLET" in qt_trips.MAP_HTML and "LEAFLET" in qt_planner.PLAN_HTML
    assert "A07_Punkty_adresowe,A08_Ulice" in page and "prg-adresy" not in page
    assert "A07_Punkty_adresowe" in str(qgis_project.__dict__)


def test_straight_line_has_no_fake_heights():
    from qt_planner import plan_html
    plan = rp.new_plan("foot_hiking") | {"day": "2026-06-15"}
    plan["points"] = [{"lat": 54.18, "lon": 19.45, "name": "A"}, {"lat": 54.20, "lon": 19.45, "name": "B"}]
    plan["segments"] = [{"points": [(54.18, 19.45, None), (54.20, 19.45, None)], "m": 2224, "engine": "line"}]
    page = plan_html(plan, "Próba")
    assert "brak danych o wysokości" in page and "↑ 0 m" not in page
    assert "na mecie ok." in page and "2,2 km" in page and "{" not in page.split("</style>")[-1] and "<br>czas" in page
    plan["points"].append(dict(plan["points"][0]))
    assert rp.arrival_word(plan) == "powrót"


@pytest.fixture
def window(tmp_path):
    from PySide6.QtWidgets import QApplication, QWidget
    import qt_workbench
    from qt_address_review import Photo
    QApplication.instance() or QApplication([])
    offered = ("Elbląg", "Królewiecka", "166F")
    photos = [Photo(f"A{i}.jpg", f"2026-12-10 10:0{i}:00", (54.18, 19.45), None, alternatives=((offered, 10.0, "PRG"),))
              for i in range(2)]
    rows = {p.name: {"_original": p.name, "_target": p.name, "_safe": False, "_reason": "", "Miasto": "", "Ulica": "",
                     "Numer budynku": "", "Powód oceny": "Brak propozycji w promieniu wyszukiwania"} for p in photos}
    saved = {}

    class Backend:
        folder = tmp_path
        note_file_message = ""

        def read(self):
            return {k: dict(v) for k, v in rows.items()}, photos

        def editable(self):
            return True

        def preview(self, name, parts, note=""):
            return " - ".join(part for part in parts if part) + " - 001.jpg"

        def save(self, choices):
            saved.update(choices)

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
    opened = qt_workbench.Workbench(App(), Backend())
    opened.saved = saved
    yield opened
    opened.close()


def test_typed_address_survives_note_kind(window):
    for field, text in zip(window.fields, ("Tolkmicko", "Portowa", "7")):
        field.setText(text)
    refreshed = []
    real = window._refresh
    window._refresh = lambda: (refreshed.append(1), real())
    window.note_edit.setText("pęknięte drzwi")
    window.note_kind_clicked("Usterka", True)
    assert refreshed
    assert window.parts() == ("Tolkmicko", "Portowa", "7")


def test_number_hint_and_question(window):
    assert "Kliknij propozycję" in window.reason.text() and "Brak propozycji" not in window.reason.text()
    asked = []
    window.ask = lambda title, text: asked.append(text)  # odpowiedź „Nie”
    window.fill_fields(("Elbląg", "Królewiecka", ""))
    window.confirm_group()
    assert "166F" in asked[0] and not window.saved
    window.ask = lambda title, text: True
    window.confirm_group()
    assert set(window.saved.values()) == {("Elbląg", "Królewiecka", "")}


def test_preview_numbers_photos_in_group(window):
    window.assign(("Elbląg", "Królewiecka", "166F"))
    from PySide6.QtWidgets import QLabel
    names = [label.text() for frame, _ in window.photo_rows.values() for label in frame.findChildren(QLabel)
             if label.objectName() == "nearestAddress"]
    assert [name[-7:] for name in names] == ["001.jpg", "002.jpg"], names


def test_places_follow_changed_route():
    old = [{"name": "Tolkmicko", "lat": 54.32, "lon": 19.52, "km": 9.9, "off": 5},
           {"name": "Daleko", "lat": 55.0, "lon": 21.0, "km": 1.0, "off": 5}]
    found = rp.relocate(old, [[54.32, 19.52, None], [54.30, 19.49, None]], 1600)
    assert [(p["name"], p["km"], p["off"]) for p in found] == [("Tolkmicko", 0.0, 0)]


def test_long_button_text_is_wrapped(window):
    from PySide6.QtWidgets import QPushButton
    import qt_workbench
    control = QPushButton("Dociągnij punkty adresowe GUGiK (online, 100 m)")
    qt_workbench.FitText(control, []).fit(120)
    widths = [control.fontMetrics().horizontalAdvance(line) for line in control.text().split("\n")]
    assert len(widths) > 1 and max(widths) <= 120 and control.minimumHeight() > 30
