"""19.01: pobieranie nowej wersji i odświeżanie województw PRG (bez internetu — lokalny serwer)."""
import hashlib
import json
import sqlite3
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from zipfile import ZipFile

import pytest

import prg_regions as prg
import update_check as uc

SETUP = b"MZ" + b"instalator" * 200000
GML = """<?xml version="1.0"?><gml:FeatureCollection xmlns:gml="http://www.opengis.net/gml/3.2"
 xmlns:a="https://geoportal.gov.pl/schemas/prgad/1.0" xmlns:x="http://www.w3.org/1999/xlink">
<gml:featureMember><a:AD_Miejscowosc gml:id="m1"><a:nazwa>Elbląg</a:nazwa></a:AD_Miejscowosc></gml:featureMember>
<gml:featureMember><a:AD_UlicaPlac gml:id="u1"><a:nazwaPelna>Nowa</a:nazwaPelna></a:AD_UlicaPlac></gml:featureMember>
<gml:featureMember><a:AD_PunktAdresowy gml:id="p1"><a:georeferencja><gml:Point srsName="urn:ogc:def:crs:EPSG::2180">
<gml:pos>700000 530000</gml:pos></gml:Point></a:georeferencja><a:miejscowosc x:href="#m1"/><a:ulica2 x:href="#u1"/>
<a:numerPorzadkowy>7</a:numerPorzadkowy></a:AD_PunktAdresowy></gml:featureMember></gml:FeatureCollection>"""


@pytest.fixture
def server(tmp_path, monkeypatch):
    archive = tmp_path / "paczka.zip"
    with ZipFile(archive, "w") as file:
        file.writestr("a.gml", GML)
    state = {"modified": "Tue, 01 Dec 2026 10:00:00 GMT", "package": archive.read_bytes(), "setup": SETUP}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = state["setup"] if self.path.endswith(".exe") else state["package"]
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            if state["modified"]:
                self.send_header("Last-Modified", state["modified"])
            self.end_headers()
            if self.command == "GET":
                self.wfile.write(body)
        do_HEAD = do_GET

        def log_message(self, *_):
            pass
    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    state["url"] = f"http://127.0.0.1:{http.server_port}"
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(prg, "PACKAGE_URL", state["url"] + "/{}.zip")
    yield state
    http.shutdown()


def release(server, sha=None):
    return uc.Release("19.02", "", "", server["url"] + "/GPS_Renamer_19.02_Setup.exe", len(SETUP),
                      sha or hashlib.sha256(SETUP).hexdigest())


def test_version_order():
    order = ["19.0", "19.01", "19.02", "19.1", "19.2", "19.10", "20.0"]
    assert sorted(order, key=uc.version_tuple) == order
    assert uc.is_newer("19.01", "19.0") and not uc.is_newer("19.01", "19.1")


def test_only_own_setup_with_checksum_is_accepted():
    asset = {"name": "GPS_Renamer_19.02_Setup.exe", "size": 5, "digest": "sha256:" + "a" * 64,
             "browser_download_url": uc.DOWNLOAD_PREFIX + "v19.02/GPS_Renamer_19.02_Setup.exe"}
    assert uc._setup_asset({"assets": [asset]}, "19.02") == (asset["browser_download_url"], 5, "a" * 64)
    for change in ({"digest": None}, {"browser_download_url": "https://example.com/x.exe"}, {"name": "inny.exe"}):
        assert uc._setup_asset({"assets": [{**asset, **change}]}, "19.02") == ("", 0, "")


def test_download_checks_sum_and_cleans_up(server, tmp_path):
    folder = tmp_path / "Aktualizacje"
    path = uc.download_setup(release(server), folder, "test")
    assert path.read_bytes() == SETUP
    uc.remove_old_setups(folder, "19.01")
    assert path.exists()  # nowsza od zainstalowanej zostaje
    uc.remove_old_setups(folder, "19.02")
    assert not path.exists()
    with pytest.raises(ValueError):
        uc.download_setup(release(server, "0" * 64), folder, "test")
    with pytest.raises(uc.Cancelled):
        uc.download_setup(release(server), folder, "test", cancelled=lambda: True)
    assert not list(folder.iterdir())


def test_changed_setup_is_not_started(server, tmp_path):
    path = uc.download_setup(release(server), tmp_path / "a", "test")
    path.write_bytes(b"podmieniony")
    with pytest.raises(ValueError):
        uc.run_setup(path, release(server))


def test_region_refresh(server, tmp_path):
    folder = tmp_path / "PRG"
    path = prg.ensure_region(folder, "28", lambda _t: None)
    assert prg.is_newer_package(prg.local_info(path), prg.remote_info("28")) is False
    server["modified"] = "Thu, 24 Dec 2026 10:00:00 GMT"
    assert prg.is_newer_package(prg.local_info(path), prg.remote_info("28")) is True
    before = path.read_bytes()
    with pytest.raises(InterruptedError):
        prg.ensure_region(folder, "28", lambda _t: None, lambda: True, refresh=True)
    assert path.read_bytes() == before and list(folder.iterdir()) == [path]
    prg.ensure_region(folder, "28", lambda _t: None, refresh=True)
    assert prg.is_newer_package(prg.local_info(path), prg.remote_info("28")) is False
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT city, street, number FROM addresses").fetchall() == [("Elbląg", "Nowa", "7")]


def test_region_from_before_19_01_and_server_without_dates(server, tmp_path):
    path = tmp_path / "prg-28.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE addresses(lat REAL, lon REAL, city TEXT, street TEXT, number TEXT)")
    db.close()
    server["modified"] = "Thu, 01 Jan 2099 10:00:00 GMT"
    assert prg.is_newer_package(prg.local_info(path), prg.remote_info("28")) is True
    server["modified"] = ""
    assert prg.is_newer_package(prg.local_info(path), prg.remote_info("28")) is None


def test_monthly():
    today = date(2026, 12, 25)
    assert prg.check_due("", today) and prg.check_due("2026-11-25", today) and not prg.check_due("2026-12-01", today)


def test_windows(server, tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    import time
    from PySide6.QtWidgets import QApplication
    from qt_prg import PrgDialog
    from qt_update import UpdateDialog
    app = QApplication.instance() or QApplication([])

    def wait(condition):
        end = time.monotonic() + 10
        while not condition() and time.monotonic() < end:
            app.processEvents()
            time.sleep(.01)
        assert condition()
    monkeypatch.setattr(uc, "installed_by_setup", lambda: True)
    monkeypatch.setattr(uc, "update_folder", lambda: tmp_path / "u")
    started, closed, reason = [], [], ["Trwa analiza"]
    monkeypatch.setattr(uc, "run_setup", lambda path, _r: started.append(path) or True)
    dialog = UpdateDialog(None, release(server), "19.01", "test", lambda: reason[0], lambda: closed.append(1), None)
    dialog.action.click()
    wait(lambda: dialog.setup is not None)
    dialog.action.click()
    assert not started and dialog.status.text() == "Trwa analiza"
    reason[0] = ""
    dialog.action.click()
    assert started and closed

    folder, saved = tmp_path / "PRG", {}
    prg.ensure_region(folder, "28", lambda _t: None)
    server["modified"] = "Thu, 24 Dec 2026 10:00:00 GMT"
    window = PrgDialog(None, folder, dict, saved.__setitem__)
    window.check_now()
    wait(lambda: window.cancel_event is None)
    assert window.table.item(0, 2).text() == "są nowsze dane" and saved["prg_check_date"]
    window.all.click()
    wait(lambda: window.cancel_event is None)
    assert window.table.item(0, 2).text() == "✔ aktualne" and "Odświeżono" in window.summary.text()


def test_whole_country_is_not_a_place():
    from terrain import parse_areas
    tags = [{"name": "Polska (ląd)", "boundary": "land_area", "admin_level": "2"}, {"name": "Elbląg", "boundary": "administrative"},
            {"name": "Bażantarnia", "leisure": "park"}, {"name": "Wysoczyzna Elbląska", "boundary": "protected_area"}]
    assert parse_areas({"elements": [{"tags": item} for item in tags]}) == ["Bażantarnia", "Wysoczyzna Elbląska"]


def test_recent_work_can_be_forgotten(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget
    app = QApplication.instance() or QApplication([])
    import GPS_Renamer as G
    photos = tmp_path / "nowe"
    photos.mkdir()
    (photos / "a.jpg").write_bytes(b"x")
    monkeypatch.setattr(G, "USER_CONFIG_DIR", tmp_path)
    monkeypatch.setattr(G, "USER_SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(G.GPSRenamerApp, "_start_update_check", lambda self: None)
    monkeypatch.setattr(G, "PHOTO_FOLDER", G.PHOTO_FOLDER)
    G._save_user_setting("recent_works", [{"folder": "/a"}, {"folder": "/b"}])
    root = QWidget()
    window = G.GPSRenamerApp(root)
    [button for button in window.recent_panel.findChildren(QPushButton) if button.text() == "✕"][0].click()
    assert [item["folder"] for item in window._recent_works()] == ["/b"]
    window._last_counts = {"photos": 21, "gps": 21}
    window._set_photo_folder(photos)
    window._refresh_photo_tile()
    assert "z GPS" not in window.photo_tile.info.text() + window.photo_tile.info.toolTip()
    app.processEvents()
