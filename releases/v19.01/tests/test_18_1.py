# SPDX-License-Identifier: GPL-3.0-or-later
"""18.1: uruchamianie z innego programu (folder, lista, plik wyniku) i wyniki dla zdjęć z wnętrz (bez GPS)."""
import json
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import piexif
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import geopackage  # noqa: E402
import launch  # noqa: E402
from photo_id import photo_id  # noqa: E402

LAT, LON = 54.18176, 19.45489


def _jpg(path, when, gps=None, color=(90, 120, 90)):
    exif = {"0th": {piexif.ImageIFD.Make: b"OnePlus", piexif.ImageIFD.Model: b"CPH2581",
                    piexif.ImageIFD.DateTime: when.strftime("%Y:%m:%d %H:%M:%S").encode()},
            "Exif": {piexif.ExifIFD.DateTimeOriginal: when.strftime("%Y:%m:%d %H:%M:%S").encode()}, "GPS": {}}
    if gps:
        def dms(value):
            degrees, rest = int(value), (value - int(value)) * 60
            return (degrees, 1), (int(rest), 1), (round((rest - int(rest)) * 60 * 1000), 1000)
        exif["GPS"] = {1: b"N", 2: dms(gps[0]), 3: b"E", 4: dms(gps[1])}
    image = Image.new("RGB", (64, 48), color)
    image.putpixel((5, 5), (255, 0, 0))
    image.save(path, exif=piexif.dump(exif))
    return path


def _list(path):
    geopackage.write(path, [], [
        {"lat": LAT, "lon": LON, "fid_obiektu": "S-12", "typ": "szafka", "miejscowosc": "Elbląg",
         "obiekt_ref": "szafy|7"},
        {"lat": LAT + 0.01, "lon": LON, "fid_obiektu": "4127", "typ": "budynek", "miejscowosc": "Elbląg",
         "ulica": "Ogrodowa", "numer": "5", "obiekt_ref": "budynki|4127"}])
    return path


def test_parse_arguments():
    assert not launch.parse([])
    assert not launch.parse(["--bez-powitania", "-platform", "offscreen"])
    options = launch.parse(["--folder", r"D:\Zdjęcia z ą", "--lista", "x.gpkg", "--wynik", "w.json", "--inne", "1"])
    assert (options.folder, options.objects, options.result) == (r"D:\Zdjęcia z ą", "x.gpkg", "w.json")
    assert not launch.parse(["--folder"])  # brak wartości — zwykłe uruchomienie, bez błędu


def test_photo_id_survives_note_and_rename(tmp_path):
    from photo_note_write import write_note
    path = _jpg(tmp_path / "a.jpg", datetime(2026, 12, 22, 10, 0), (LAT, LON))
    other = _jpg(tmp_path / "b.jpg", datetime(2026, 12, 22, 10, 0), (LAT, LON), (91, 120, 90))
    before = photo_id(path)
    assert len(before) == 20 and before != photo_id(other)
    write_note(path, "Uszkodzone drzwi", "Usterka")
    assert photo_id(path.rename(tmp_path / "c.jpg")) == before
    (tmp_path / "x.jpg").write_bytes(b"to nie jpg")
    assert photo_id(tmp_path / "x.jpg") == "" and photo_id(tmp_path / "brak.jpg") == ""


def test_capture_date_wins_over_edit_date(tmp_path):
    from GPS_Renamer import read_photo
    made, edited = datetime(2026, 8, 14, 9, 10, 11), b"2026:12:20 21:00:00"

    def photo(**fields):
        exif = {"0th": {}, "Exif": {}}
        for tag, value in fields.items():
            where, key = ("0th", piexif.ImageIFD.DateTime) if tag == "edited" else (
                "Exif", getattr(piexif.ExifIFD, tag))
            exif[where][key] = value
        path = tmp_path / "x.jpg"
        Image.new("RGB", (8, 8)).save(path, exif=piexif.dump(exif))
        return read_photo(path)[0]
    stamp = made.strftime("%Y:%m:%d %H:%M:%S").encode()
    assert photo(edited=edited, DateTimeOriginal=stamp) == made
    assert photo(edited=edited, DateTimeOriginal=b"0000:00:00 00:00:00", DateTimeDigitized=stamp) == made
    assert photo(edited=stamp) == made  # tylko DateTime — jak dotąd
    assert photo() is None


def test_launch_analyse_rename_and_result(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    import GPS_Renamer as G
    from PySide6.QtWidgets import QApplication, QWidget
    settings = tmp_path / "roaming" / "GPS_Renamer" / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text(json.dumps({"app_mode": "terrain", "online_lookup": False}), encoding="utf-8")
    monkeypatch.setattr(G, "USER_SETTINGS_FILE", settings)
    monkeypatch.setattr(G, "USER_CONFIG_DIR", settings.parent)
    monkeypatch.setattr(G, "ensure_region", lambda *a, **k: None)

    def no_network(*args, **kwargs):
        raise OSError("test bez internetu")
    monkeypatch.setattr(G, "http_json", no_network)
    photos = tmp_path / "Zdjęcia"
    photos.mkdir()
    _jpg(photos / "IMG_1.jpg", datetime(2026, 12, 22, 10, 0), (LAT, LON))
    _jpg(photos / "IMG_2.jpg", datetime(2026, 12, 22, 10, 5), None, (10, 20, 30))  # piwnica — bez GPS
    ids = {photo_id(photos / "IMG_1.jpg"), photo_id(photos / "IMG_2.jpg")}
    result = tmp_path / "wynik.json"
    app = QApplication.instance() or QApplication([])
    root = QWidget()
    controller = G.GPSRenamerApp(root)
    controller.apply_launch(launch.Launch(str(photos), str(_list(tmp_path / "lista.gpkg")), str(result)))
    data = json.loads(result.read_text(encoding="utf-8"))
    assert data["stan"] == "pracuje" and data["folder"] == str(photos) and data["problemy"] == []
    assert controller.project.objects.entries[0]["ref"] == "szafy|7"
    assert json.loads(settings.read_text(encoding="utf-8"))["app_mode"] == "terrain"
    controller.start()
    end = time.monotonic() + 40
    while controller.running and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert not controller.running
    backend = G.WorkbenchBackend(controller)
    backend.save({"IMG_1.jpg": ("Elbląg", "szafka S-12", ""), "IMG_2.jpg": ("Elbląg", "szafka S-12", "")})
    preview, _ = backend.read()
    rows = [row for row in preview.values() if row["_safe"]]
    assert len(rows) == 2, [row["_reason"] for row in preview.values()]
    backend.rename(rows)
    controller.finish_launch()
    data = json.loads(result.read_text(encoding="utf-8"))
    assert data["stan"] == "zakonczono" and data["wersja"] == G.APP_VERSION and data["problemy"] == []
    db = sqlite3.connect(data["geopackage"])
    found = db.execute("SELECT sciezka_wzgl, stan, fid_obiektu, obiekt_ref, zdjecie_id, polozenie, geom IS NOT NULL "
                       "FROM zdjecia ORDER BY polozenie DESC").fetchall()
    assert [row[1:4] for row in found] == [("zapisane", "S-12", "szafy|7")] * 2
    assert {row[4] for row in found} == ids
    assert [row[5:] for row in found] == [("zdjęcie", 1), ("obiekt", 1)]
    assert all((photos / row[0]).is_file() for row in found)
    assert db.execute("SELECT obiekt_ref, liczba_zdjec FROM obiekty ORDER BY fid").fetchall() == [
        ("szafy|7", 2), ("budynki|4127", 0)]
    db.close()
    root.close()


def test_launch_with_wrong_paths_reports_problems(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import GPS_Renamer as G
    from PySide6.QtWidgets import QApplication, QWidget
    settings = tmp_path / "GPS_Renamer" / "settings.json"
    settings.parent.mkdir()
    monkeypatch.setattr(G, "USER_SETTINGS_FILE", settings)
    monkeypatch.setattr(G, "USER_CONFIG_DIR", settings.parent)
    photos = tmp_path / "foto"
    photos.mkdir()
    settings.write_text(json.dumps({"app_mode": "terrain", "last_photo_folder": str(photos)}), encoding="utf-8")
    G._configure_photo_paths(photos)
    QApplication.instance() or QApplication([])
    root = QWidget()
    controller = G.GPSRenamerApp(root)
    result = tmp_path / "wynik.json"
    controller.apply_launch(launch.Launch(str(tmp_path / "nie_ma"), str(tmp_path / "brak.gpkg"), str(result)))
    data = json.loads(result.read_text(encoding="utf-8"))
    assert len(data["problemy"]) == 2 and "nie_ma" in data["problemy"][0]
    assert data["folder"] == "" and data["geopackage"] == ""  # nie podajemy wyników poprzedniego folderu
    controller.finish_launch()
    data = json.loads(result.read_text(encoding="utf-8"))
    assert data["stan"] == "zakonczono" and data["folder"] == "" and data["geopackage"] == ""
    root.close()


def test_photo_without_position_keeps_row(tmp_path):
    path = geopackage.write(tmp_path / "x.gpkg", [{"nazwa": "a.jpg", "lat": None, "lon": None, "polozenie": "brak"}])
    db = sqlite3.connect(path)
    assert db.execute("SELECT nazwa, geom FROM zdjecia").fetchall() == [("a.jpg", None)]
    db.close()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__]))
