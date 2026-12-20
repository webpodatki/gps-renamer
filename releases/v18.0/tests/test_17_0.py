import os
import pytest
# SPDX-License-Identifier: GPL-3.0-or-later
"""17.0: tryb Wycieczki — rdzeń (wycieczki, zdjęcia na trasie, przesuwanie, nazwy, cofanie, ulubione w XMP,
eksport KML/GPX, opis do Intervals, nazwy miejsc z PRNG) i tryby Wycieczki/Teren."""
import io
import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import piexif  # noqa: E402
from PIL import Image  # noqa: E402

import modes  # noqa: E402
import photo_xmp  # noqa: E402
import place_names  # noqa: E402
import trips  # noqa: E402


def _gpx(path, start=datetime(2026, 8, 14, 9, 0), steps=60, lat=49.140, lon=22.400):
    points = "".join(f'<trkpt lat="{lat + i * 0.0005:.5f}" lon="{lon + i * 0.0005:.5f}">'
                     f"<time>{(start + timedelta(minutes=i)).astimezone().isoformat()}</time></trkpt>" for i in range(steps))
    # czas lokalny ze strefą komputera — test działa w każdej strefie (także w Polsce)
    path.write_text(f'<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>{points}'
                    "</trkseg></trk></gpx>", encoding="utf-8")
    return path


def _jpg(path, when, lat=None, lon=None, model="Pixel 8", xmp=None):
    exif = {"0th": {piexif.ImageIFD.Make: b"Google", piexif.ImageIFD.Model: model.encode()},
            "Exif": {piexif.ExifIFD.DateTimeOriginal: when.strftime("%Y:%m:%d %H:%M:%S").encode()}, "GPS": {}}
    if lat is not None:
        def dms(value):
            degrees = int(value)
            minutes = int((value - degrees) * 60)
            seconds = round(((value - degrees) * 60 - minutes) * 60 * 1000)
            return ((degrees, 1), (minutes, 1), (seconds, 1000))
        exif["GPS"] = {piexif.GPSIFD.GPSLatitudeRef: b"N", piexif.GPSIFD.GPSLatitude: dms(lat),
                       piexif.GPSIFD.GPSLongitudeRef: b"E", piexif.GPSIFD.GPSLongitude: dms(lon)}
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (90, 140, 90)).save(buffer, "JPEG", exif=piexif.dump(exif))
    data = buffer.getvalue()
    if xmp:
        from photo_note_write import XMP_HEADER, _segment, _segments
        segments, image = _segments(data)
        segments.insert(1, (0xE1, XMP_HEADER + xmp.encode()))
        data = b"\xff\xd8" + b"".join(_segment(m, p) for m, p in segments) + image
    path.write_bytes(data)
    return path


def test_photo_index_and_trip_photos(tmp_path):
    folder = tmp_path / "zdjecia"
    (folder / "telefon").mkdir(parents=True)
    _jpg(folder / "telefon" / "a.jpg", datetime(2026, 8, 14, 9, 10), 49.143, 22.403)
    _jpg(folder / "b.jpg", datetime(2026, 8, 14, 10, 15), model="EOS R6")
    _jpg(folder / "c.jpg", datetime(2026, 8, 20, 12, 0))
    index = trips.PhotoIndex(tmp_path / "indeks.json")
    assert index.scan([folder]) == 3
    assert index.scan([folder]) == 0  # bez zmian — nic nie czyta ponownie
    found = index.between(datetime(2026, 8, 14, 9, 0), datetime(2026, 8, 14, 10, 0))
    assert [Path(e["path"]).name for e in found] == ["a.jpg", "b.jpg"]  # ±2 h
    assert found[0]["camera"] == "Google Pixel 8" and found[1]["camera"] == "Google EOS R6"
    assert list(index.gps_days()) == ["2026-08-14"]
    (folder / "c.jpg").unlink()
    index.scan([folder])
    assert len(index.data) == 2


def test_trip_from_track_photos_on_route_drag_and_camera_clock(tmp_path):
    track_path = _gpx(tmp_path / "Strava - 2026-08-14 - Ride - Połonina Wetlińska (1).gpx")
    trip = trips.trip_from_tracks([track_path])
    assert trip["title"] == "Połonina Wetlińska" and trip["kind"] == "rower" and trip["km"] > 3
    assert trips.auto_name(trip, "Wetlina") == "14.08.2026 · Wetlina"
    track = trips.load_track(trip)
    photo = _jpg(tmp_path / "IMG_1.jpg", datetime(2026, 8, 14, 9, 10), model="EOS R6")
    phone = _jpg(tmp_path / "PXL_2.jpg", datetime(2026, 8, 14, 9, 20), 49.15, 22.41)
    late = _jpg(tmp_path / "IMG_3.jpg", datetime(2026, 8, 14, 13, 0), model="EOS R6")
    entries = [trips.photo_entry(p) for p in (photo, phone, late)]
    trips.add_photos(trip, entries)
    placed = trips.place_photos(trip, entries, track)
    by_name = {Path(item["path"]).name: item for item in placed}
    assert by_name["IMG_1.jpg"]["source"] == "trasa"
    assert abs(by_name["IMG_1.jpg"]["lat"] - 49.145) < 1e-6
    assert by_name["PXL_2.jpg"]["source"] == "gps"
    assert by_name["IMG_3.jpg"]["uncertain"] and by_name["IMG_3.jpg"]["lat"] is None  # poza trasą
    # przeciągnięcie zdjęcia na punkt trasy z 9:14 → +4 min dla tego zdjęcia
    seconds, point = trips.drag_offset(trip, entries[0], track, 49.1470, 22.4070)
    assert seconds == 240 and point == (49.147, 22.407)
    trip["photo_offsets"][entries[0]["path"]] = seconds
    assert trips.shift_text(seconds) == "+4 min"
    # „Przesuń wszystkie z tego aparatu” — poprawka zegara aparatu EOS R6
    trip["photo_offsets"][entries[1]["path"]] = 60  # ręczna poprawka zdjęcia z telefonu (inny aparat)
    trip["photo_offsets"][entries[2]["path"]] = 300  # i drugiego zdjęcia z EOS R6
    trips.apply_to_camera(trip, entries[0]["path"], entries[0]["camera"], [entries[0]["path"], entries[2]["path"]])
    assert trip["offsets"] == {"Google EOS R6": 240}
    assert trip["photo_offsets"] == {entries[0]["path"]: 0, entries[1]["path"]: 60,  # telefon bez zmian
                                     entries[2]["path"]: 60}  # przesunięte zostaje na trasie (wpis 0)
    del trip["photo_offsets"][entries[1]["path"]], trip["photo_offsets"][entries[2]["path"]]
    placed = trips.place_photos(trip, entries, track)
    assert abs([i for i in placed if i["path"] == entries[0]["path"]][0]["lat"] - 49.147) < 1e-6


def test_photo_trip_merge_and_favorites(tmp_path):
    day1 = [trips.photo_entry(_jpg(tmp_path / f"d1_{i}.jpg", datetime(2026, 8, 14, 9 + i), 49.1 + i / 100, 22.4))
            for i in range(3)]
    day2 = [trips.photo_entry(_jpg(tmp_path / "d2.jpg", datetime(2026, 8, 15, 11), 49.2, 22.5))]
    first, second = trips.trip_from_photos(day1), trips.trip_from_photos(day2)
    assert first["from_photos"] and len(first["lines"][0]) == 3 and first["km"] > 2
    merged = trips.merge_trips([second, first])
    assert merged["start"].startswith("2026-08-14") and merged["end"].startswith("2026-08-15")
    assert trips.days(merged) == 2 and len(merged["photos"]) == 4
    assert trips.auto_name(merged, "Wetlina") == "14–15.08.2026 · Wetlina"
    assert trips.cover(merged) == merged["photos"][:5]
    assert trips.toggle_favorite(merged, merged["photos"][2]) is True
    assert trips.cover(merged) == [merged["photos"][2]]
    store = trips.TripStore(tmp_path / "w.json")
    store.add(merged)
    store.add(dict(merged))  # ta sama wycieczka — bez duplikatu
    store.save()
    again = trips.TripStore(tmp_path / "w.json")
    assert len(again.trips) == 1 and again.trips[0]["favorites"] == [merged["photos"][2]]


def test_rename_plan_preview_apply_and_undo(tmp_path):
    a = _jpg(tmp_path / "IMG_1.jpg", datetime(2026, 8, 14, 9, 10))
    b = _jpg(tmp_path / "IMG_2.jpg", datetime(2026, 8, 14, 9, 20))
    c = _jpg(tmp_path / "IMG_3.jpg", datetime(2026, 8, 14, 9, 30))
    (tmp_path / "2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg").write_bytes(b"inny plik")
    entries = [trips.photo_entry(p) for p in (a, b, c)]
    trip = trips._empty(photos=[e["path"] for e in entries], favorites=[str(a)])
    placed = trips.place_photos(trip, entries)
    places = {str(a): ("Wetlina", "Połonina Wetlińska"), str(b): ("Wetlina", "Wetlina"), str(c): ("", "")}
    plan = trips.rename_plan(placed, places)
    names = [Path(step["new"]).name for step in plan]
    assert names == ["2026-08-14 - Wetlina - Połonina Wetlińska - 002.jpg",  # 001 zajęte przez inny plik
                     "2026-08-14 - Wetlina - 001.jpg",                      # bez „Wetlina - Wetlina”
                     "IMG_3.jpg"]                                           # bez miejsca: stara nazwa
    assert trips.plan_summary(plan) == {"changes": 2, "same": 0, "missing": 1, "companions": 0}
    with_camera = trips.rename_plan(placed, places, with_camera=True)
    assert Path(with_camera[1]["new"]).name == "2026-08-14 - Wetlina - Google Pixel 8 - 001.jpg"
    done = trips.apply_plan(plan)
    trips.remap(trip, done)
    assert all(Path(p).exists() for p in trip["photos"]) and trip["favorites"] == [plan[0]["new"]]
    back = trips.undo(done)
    trips.remap(trip, back)
    assert sorted(Path(p).name for p in trip["photos"]) == ["IMG_1.jpg", "IMG_2.jpg", "IMG_3.jpg"]


def test_rename_never_overwrites_and_rolls_back(tmp_path, monkeypatch):
    a = _jpg(tmp_path / "IMG_1.jpg", datetime(2026, 8, 14, 9, 10))
    b = _jpg(tmp_path / "IMG_2.jpg", datetime(2026, 8, 14, 9, 20))
    outsider = tmp_path / "2026-08-14 - Łąka - 001.jpg"
    outsider.write_bytes(b"cudze")
    laka = tmp_path / "2026-08-14 - Laka - 001.jpg"
    a.rename(laka)  # zdjęcie z wycieczki ma nazwę bez polskich liter
    entries = [trips.photo_entry(p) for p in (laka, b)]
    placed = trips.place_photos(trips._empty(photos=[e["path"] for e in entries]), entries)
    plan = trips.rename_plan(placed, {str(laka): ("Łąka", ""), str(b): ("Łąka", "")})
    assert str(outsider) not in [step["new"] for step in plan]  # „Łąka” ≠ „Laka”: cudzy plik nie jest nasz
    real = os.rename
    calls = {"n": 0}

    def flaky(src, dst):
        calls["n"] += 1
        if calls["n"] == 4:  # druga zmiana z nazwy tymczasowej na docelową: plik zajęty
            raise PermissionError("plik zajęty")
        return real(src, dst)

    monkeypatch.setattr(trips.os, "rename", flaky)
    with pytest.raises(trips.RenameError):
        trips.apply_plan(plan)
    monkeypatch.setattr(trips.os, "rename", real)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([laka.name, b.name, outsider.name])
    assert outsider.read_bytes() == b"cudze"


def test_rating_and_original_name_in_xmp_keep_existing_packet(tmp_path):
    motion = ('<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?><x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
              'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
              'xmlns:GCamera="http://ns.google.com/photos/1.0/camera/" GCamera:MotionPhoto="1"/></rdf:RDF>'
              '</x:xmpmeta><?xpacket end="w"?>')
    path = _jpg(tmp_path / "PXL_1.jpg", datetime(2026, 8, 14, 9), xmp=motion)
    before = path.stat().st_mtime_ns
    assert photo_xmp.write_tags(path, rating=5, original="PXL_1.jpg")
    assert photo_xmp.read_tags(path) == {"rating": 5, "original": "PXL_1.jpg"}
    assert path.stat().st_mtime_ns == before
    data = path.read_bytes()
    assert b'GCamera:MotionPhoto="1"' in data
    assert piexif.load(data)["0th"][piexif.ImageIFD.Rating] == 5
    assert not photo_xmp.write_tags(path, rating=5, original="inna.jpg")  # pierwsza nazwa zostaje
    assert photo_xmp.write_tags(path, rating=0)
    assert photo_xmp.read_tags(path) == {"rating": None, "original": "PXL_1.jpg"}
    ET.fromstring(data[data.find(b"<x:xmpmeta"):data.find(b"</x:xmpmeta>") + 12])  # poprawny XML
    plain = _jpg(tmp_path / "IMG_2.jpg", datetime(2026, 8, 14, 9))
    assert photo_xmp.write_tags(plain, original="IMG_2.jpg")
    assert photo_xmp.read_tags(plain)["original"] == "IMG_2.jpg"
    Image.open(plain).load()  # plik nadal otwiera się jako JPG


def test_export_kml_gpx_and_description(tmp_path):
    track_path = _gpx(tmp_path / "Intervals - 2026-08-14 - Ride - Wetlina (i123).gpx")
    trip = trips.trip_from_tracks([track_path])
    photo = _jpg(tmp_path / "IMG_1.jpg", datetime(2026, 8, 14, 9, 10))
    entries = [trips.photo_entry(photo)]
    trips.add_photos(trip, entries)
    trip["favorites"] = [str(photo)]
    track = trips.load_track(trip)
    placed = trips.place_photos(trip, entries, track)
    places = {str(photo): ("Wetlina", "Połonina Wetlińska")}
    kml = ET.parse(trips.export_kml(trip, placed, tmp_path / "w.kml", places)).getroot()
    ns = {"k": "http://www.opengis.net/kml/2.2"}
    assert len(kml.findall(".//k:LineString", ns)) == 1 and len(kml.findall(".//k:Point", ns)) == 1
    gpx = ET.parse(trips.export_gpx(trip, placed, tmp_path / "w.gpx", track)).getroot()
    ns = {"g": "http://www.topografix.com/GPX/1/1"}
    assert len(gpx.findall(".//g:wpt", ns)) == 1 and len(gpx.findall(".//g:trkpt", ns)) == 60
    text = trips.trip_description(trip, placed, places)
    assert "Zdjęć: 1 (ulubione: 1)" in text and "Wetlina → Połonina Wetlińska" in text
    from track_accounts import activity_id
    assert activity_id(trip["tracks"][0]) == "i123"
    assert trips.thumbnail(str(photo), tmp_path / "min").is_file()


PRNG_SAMPLE = """<wfs:FeatureCollection xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:gml="http://www.opengis.net/gml/3.2"
xmlns:ms="http://mapserver.gis.umn.edu/mapserver">
<wfs:member><ms:X><gml:boundedBy><gml:Envelope srsName="urn:ogc:def:crs:EPSG::4326"><gml:lowerCorner>49.10 22.40</gml:lowerCorner>
<gml:upperCorner>49.20 22.60</gml:upperCorner></gml:Envelope></gml:boundedBy><ms:msGeometry><gml:Point><gml:pos>49.17 22.55</gml:pos></gml:Point></ms:msGeometry>
<ms:NAZWAGLOWNA>Połonina Wetlińska</ms:NAZWAGLOWNA><ms:RODZAJOBIEKTU>pasmo górskie</ms:RODZAJOBIEKTU></ms:X></wfs:member>
<wfs:member><ms:X><ms:msGeometry><gml:Point><gml:pos>49.1505 22.5405</gml:pos></gml:Point></ms:msGeometry>
<ms:NAZWAGLOWNA>Roh</ms:NAZWAGLOWNA><ms:RODZAJOBIEKTU>góra, szczyt</ms:RODZAJOBIEKTU></ms:X></wfs:member>
<wfs:member><ms:X><ms:msGeometry><gml:Point><gml:pos>49.1502 22.5401</gml:pos></gml:Point></ms:msGeometry>
<ms:NAZWAGLOWNA>Łan</ms:NAZWAGLOWNA><ms:RODZAJOBIEKTU>łąka</ms:RODZAJOBIEKTU></ms:X></wfs:member>
<wfs:member><ms:X><ms:msGeometry><gml:Point><gml:pos>49.16 22.44</gml:pos></gml:Point></ms:msGeometry>
<ms:NAZWAGLOWNA>Bieszczady</ms:NAZWAGLOWNA><ms:RODZAJOBIEKTU>region naturalny</ms:RODZAJOBIEKTU></ms:X></wfs:member>
</wfs:FeatureCollection>"""
TOWNS = PRNG_SAMPLE.replace("Roh", "Wetlina").replace("góra, szczyt", "wieś").replace("Łan", "Stare Sioło") \
    .replace("łąka", "część wsi")


def test_place_names_prng_then_cache(tmp_path):
    calls = []

    def fetch(url, data=None):
        calls.append(url)
        return TOWNS.encode() if "M1_" in url else PRNG_SAMPLE.encode()
    finder = place_names.PlaceFinder(tmp_path / "miejsca.json", fetch=fetch)
    assert finder.place(49.150, 22.540) == ("Wetlina", "Roh")  # szczyt przed łąką; region pominięty
    finder.save()
    again = place_names.PlaceFinder(tmp_path / "miejsca.json", fetch=lambda *a: 1 / 0)
    assert again.place(49.1502, 22.5402) == ("Wetlina", "Roh")  # z pamięci podręcznej, bez internetu
    offline = place_names.PlaceFinder(None, fetch=lambda *a: 1 / 0)
    assert offline.place(50.0, 20.0) == ("", "")
    assert "Połonina" in place_names.best_spot(place_names.parse_prng(PRNG_SAMPLE.replace("Roh", "x").replace(
        "góra, szczyt", "region").replace("Łan", "y")), 49.15, 22.54)


def test_modes_new_install_trips_upgrade_terrain_and_template_kept(tmp_path):
    assert modes.initial_mode({}) == "trips"
    assert modes.initial_mode({"name_order": "date_place", "last_photo_folder": "D:/x"}) == "terrain"
    assert modes.initial_mode({"app_mode": "trips", "name_order": "date_place"}) == "trips"
    settings = {"name_order": "date_place", "name_camera": False}
    switched = modes.switch(settings, "trips")
    assert switched["app_mode"] == "trips" and switched["name_order"] == "date_place"
    back = modes.switch(switched, "terrain")
    assert back["name_camera"] is False and back["app_mode"] == "terrain"
    assert modes.MODES["trips"]["accent"] != modes.MODES["terrain"]["accent"]
    json.dumps(modes.MODES)


def test_mode_switch_in_window_keeps_terrain_template(tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    import GPS_Renamer as G
    from PySide6.QtWidgets import QApplication, QWidget
    settings_file = tmp_path / "GPS_Renamer" / "settings.json"
    settings_file.parent.mkdir()
    settings_file.write_text(json.dumps({"name_order": "date_place", "name_camera": False}), encoding="utf-8")
    monkeypatch.setattr(G, "USER_SETTINGS_FILE", settings_file)
    monkeypatch.setattr(G, "USER_CONFIG_DIR", settings_file.parent)
    app = QApplication.instance() or QApplication([])
    root = QWidget()
    controller = G.GPSRenamerApp(root)
    assert controller.app_mode == "terrain"  # aktualizacja z 16.x zostaje w trybie Teren
    assert controller.mode_stack.currentWidget() is controller.terrain_page
    controller.set_mode("trips")
    assert controller.mode_stack.currentWidget() is controller.trips_page
    assert not controller.start_btn.isVisibleTo(root)  # kontrolki Terenu schowane
    controller.set_mode("terrain")
    saved = json.loads(settings_file.read_text(encoding="utf-8"))
    assert saved["app_mode"] == "terrain" and saved["name_order"] == "date_place" and saved["name_camera"] is False
    assert not getattr(controller, "wants_welcome", False)
    controller.trips_page.shutdown()
    root.close()
    # nowa instalacja: kreator czeka na main() (po ekranie powitalnym), nie startuje sam z zegara
    settings_file.write_text("{}", encoding="utf-8")
    called = []
    monkeypatch.setattr(G.QTimer, "singleShot", lambda *a: called.append(a))
    fresh_root = QWidget()
    fresh = G.GPSRenamerApp(fresh_root)
    assert fresh.app_mode == "trips" and fresh.wants_welcome
    assert not any(getattr(a[-1], "__name__", "") == "run_welcome" for a in called)
    fresh.trips_page.shutdown()
    fresh_root.close()
    app.processEvents()


def test_welcome_wizard_steps(tmp_path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from qt_welcome import WelcomeWizard
    wizard = WelcomeWizard(None, [str(tmp_path)])
    assert wizard.trips_choice.isChecked() and not wizard.back.isVisible()
    wizard._next()
    wizard._next()
    wizard.source_buttons["photos"].setChecked(True)
    wizard._next()  # 18.0: krok 3 — klucz Mapy.com (niewymagany, puste pole = nic nie zapisuje)
    assert wizard.next.text() == "Zaczynamy →"
    wizard._next()
    assert wizard.result() == 1 and wizard.mode == "trips" and wizard.source == "photos"
    assert wizard.folders() == [str(tmp_path)]
    other = WelcomeWizard(None)
    other.terrain_choice.setChecked(True)
    other._next()
    other._next()  # Teren: jedna strona z krótką instrukcją
    assert other.mode == "terrain" and other.source == ""


@pytest.fixture
def appdata(tmp_path, monkeypatch):
    folder = tmp_path / "appdata"
    folder.mkdir()
    monkeypatch.setenv("APPDATA", str(folder))
    return folder


def test_raw_pair_history_journal_and_store_backup(tmp_path, appdata):
    photos = tmp_path / "foto"
    photos.mkdir()
    a = _jpg(photos / "IMG_1.jpg", datetime(2026, 8, 14, 9, 10))
    (photos / "IMG_1.CR3").write_bytes(b"raw")
    (photos / "IMG_1.xmp").write_bytes(b"<x/>")
    entry = trips.photo_entry(a)
    trip = trips._empty(photos=[str(a)])
    placed = trips.place_photos(trip, [entry])
    plan = trips.rename_plan(placed, {str(a): ("Wetlina", "")})
    assert sorted(Path(step["new"]).name for step in plan) == [
        "2026-08-14 - Wetlina - 001.cr3", "2026-08-14 - Wetlina - 001.jpg", "2026-08-14 - Wetlina - 001.xmp"]
    assert trips.plan_summary(plan)["companions"] == 2
    done = trips.apply_plan(plan)
    trips.remap(trip, done)
    trips.record_renames(trip, done)
    assert not trips.journal_path().exists() and not list(trips.journal_dir().glob("*.json"))
    # druga zmiana nazw (np. inne miejsce) — „Cofnij” i tak wraca do pierwotnych nazw
    entry = trips.photo_entry(trip["photos"][0])
    plan = trips.rename_plan(trips.place_photos(trip, [entry]), {trip["photos"][0]: ("Cisna", "")})
    done = trips.apply_plan(plan)
    trips.remap(trip, done)
    trips.record_renames(trip, done)
    assert trips.original_of(trip, trip["photos"][0]) == str(a)
    back = trips.undo(trip["renamed"])
    assert sorted(p.name for p in photos.iterdir()) == ["IMG_1.CR3", "IMG_1.jpg", "IMG_1.xmp"]
    assert len(back) == 3
    # nagłe wyłączenie w połowie: dziennik zostaje, przy starcie wszystko wraca
    middle = photos / ".gpsr_1_0.jpg"
    os.replace(a, middle)
    trips.journal_path().write_text(json.dumps([[str(a), str(middle), str(photos / "x.jpg")]]), encoding="utf-8")
    assert trips.recover_journal() == 1 and a.exists() and not trips.journal_path().exists()
    # uszkodzona lista wycieczek nie jest nadpisywana pustą
    store_file = appdata / "GPS_Renamer" / "wycieczki.json"
    store_file.write_text("{zepsute", encoding="utf-8")
    store = trips.TripStore()
    assert store.trips == [] and "uszkodzony" in store.damaged and Path(store.damaged).read_text() == "{zepsute"
    store.add(trip)
    store.save()
    store.save()
    assert (appdata / "GPS_Renamer" / "wycieczki.bak").exists()


def test_gpx_utc_shift_text_merge_offsets_and_place_misses(tmp_path):
    from datetime import timezone
    when = datetime(2026, 8, 14, 9, 0)
    placed = [{"path": str(tmp_path / "a.jpg"), "time": when, "lat": 49.1, "lon": 22.4}]
    text = Path(trips.export_gpx(trips._empty(), placed, tmp_path / "t.gpx")).read_text(encoding="utf-8")
    assert when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") in text
    assert trips.shift_text(3599) == "+1 h 00 min" and trips.shift_text(7170) == "+2 h 00 min"
    day1 = trips._empty(id="a", start="2026-08-14T09:00:00", end="2026-08-14T12:00:00", photos=["p1", "q1"],
                        offsets={"Pixel": 3600}, renamed=[["o1", "p1"]])
    day2 = trips._empty(id="b", start="2026-08-15T09:00:00", end="2026-08-15T12:00:00", photos=["p2"])
    merged = trips.merge_trips([day1, day2], camera_of=lambda path: "Pixel" if path.startswith("p") else "Sony")
    assert merged["offsets"] == {"Pixel": 3600} and merged["photo_offsets"] == {"p2": -3600}
    assert merged["renamed"] == [["o1", "p1"]]
    first = trips.trip_from_photos([{"path": "/a/IMG_1.jpg", "time": "2026-08-14T09:00:00", "lat": 1, "lon": 1}])
    again = trips.trip_from_photos([{"path": "/a/2026-08-14 - X - 001.jpg", "time": "2026-08-14T09:00:00",
                                     "lat": 1, "lon": 1}])
    assert first["id"] == again["id"]
    calls = []
    finder = place_names.PlaceFinder(fetch=lambda url, data=None: calls.append(url) or b"<x/>")
    finder.cache[finder._key("o", 49.1, 22.4)] = "\x002020-01-01"  # stary pusty wynik — pytamy znowu
    finder.spot(49.1, 22.4)
    assert calls
    calls.clear()
    finder.spot(49.1, 22.4)  # świeży pusty wynik — bez pytania
    assert not calls


def test_journal_kept_when_files_locked_and_xmp_too_big(tmp_path, appdata, monkeypatch):
    photos = tmp_path / "f"
    photos.mkdir()
    a = _jpg(photos / "A.jpg", datetime(2026, 8, 14, 9))
    middle = photos / ".gpsr_1_0.jpg"
    os.replace(a, middle)
    trips.journal_path().parent.mkdir(parents=True, exist_ok=True)
    trips.journal_path().write_text(json.dumps([[str(a), str(middle), str(photos / "x.jpg")]]), encoding="utf-8")
    real = os.rename
    monkeypatch.setattr(trips.os, "rename", lambda *_: (_ for _ in ()).throw(PermissionError("zajęty")))
    assert trips.recover_journal() == 0 and trips.journal_path().exists()  # dziennik zostaje do następnego razu
    monkeypatch.setattr(trips.os, "rename", real)
    assert trips.recover_journal() == 1 and a.exists() and not trips.journal_path().exists()
    big = _jpg(photos / "B.jpg", datetime(2026, 8, 14, 9), xmp='<?xpacket begin=""?><x:xmpmeta xmlns:x="adobe:ns:meta/">'
               '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="">'
               + "<!--" + "x" * 65150 + "-->" + '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>')
    before = big.read_bytes()
    with pytest.raises(photo_xmp.XmpSkipped):
        photo_xmp.write_tags(big, rating=5, original="B.jpg")
    assert big.read_bytes() == before


def test_cloud_only_files_are_skipped(tmp_path, monkeypatch):
    a = _jpg(tmp_path / "A.jpg", datetime(2026, 8, 14, 9))
    _jpg(tmp_path / "B.jpg", datetime(2026, 8, 14, 10))
    real_stat = os.stat

    class Cloud:
        def __init__(self, st):
            self._st = st
            self.st_file_attributes = 0x00400000

        def __getattr__(self, name):
            return getattr(self._st, name)
    monkeypatch.setattr(trips.os, "stat", lambda p, *a, **k: Cloud(real_stat(p)) if str(p).endswith("B.jpg")
                        else real_stat(p, *a, **k))
    index = trips.PhotoIndex(tmp_path / "i.json")
    assert index.scan([tmp_path]) == 1 and index.cloud == 1 and list(index.data) == [str(a)]


def test_swap_names_keeps_index_and_temp_never_overwrites(tmp_path, appdata):
    a = _jpg(tmp_path / "A.jpg", datetime(2026, 8, 14, 9))
    b = _jpg(tmp_path / "B.jpg", datetime(2026, 8, 14, 11))
    index = trips.PhotoIndex(tmp_path / "i.json")
    index.scan([tmp_path])
    times = {Path(p).name: e["time"] for p, e in index.data.items()}
    plan = [{"old": str(a), "new": str(b), "missing": False}, {"old": str(b), "new": str(a), "missing": False}]
    done = trips.apply_plan(plan)
    index.rename_many(done)
    assert {Path(p).name: e["time"] for p, e in index.data.items()} == {"A.jpg": times["B.jpg"], "B.jpg": times["A.jpg"]}
    (tmp_path / "C.jpg").write_bytes(b"inny")
    with pytest.raises(trips.RenameError):
        trips.undo([[str(tmp_path / "X.jpg"), str(tmp_path / "zniknal.jpg")]])
    with pytest.raises(trips.RenameError):  # cel zajęty przez cudzy plik — nic się nie zmienia
        trips.apply_plan([{"old": str(a), "new": str(tmp_path / "C.jpg"), "missing": False}])
    assert (tmp_path / "C.jpg").read_bytes() == b"inny" and a.exists()


def test_xmp_other_prefix_is_left_alone(tmp_path):
    other = ('<?xpacket begin=""?><x:xmpmeta xmlns:x="adobe:ns:meta/"><r:RDF '
             'xmlns:r="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><r:Description r:about="" '
             'xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="3"/></r:RDF></x:xmpmeta><?xpacket end="w"?>')
    path = _jpg(tmp_path / "A.jpg", datetime(2026, 8, 14, 9), xmp=other)
    before = path.read_bytes()
    with pytest.raises(photo_xmp.XmpSkipped):
        photo_xmp.write_tags(path, rating=5)
    assert path.read_bytes() == before


def test_unfinished_journal_blocks_next_rename_and_occupied_old_name(tmp_path, appdata, monkeypatch):
    a = _jpg(tmp_path / "A.jpg", datetime(2026, 8, 14, 9))
    b = _jpg(tmp_path / "B.jpg", datetime(2026, 8, 14, 10))
    middle = tmp_path / ".gpsr_x_0.jpg"
    os.replace(a, middle)
    journal = trips.journal_path()
    journal.parent.mkdir(parents=True, exist_ok=True)
    journal.write_text(json.dumps([[str(a), str(middle), str(tmp_path / "N.jpg")]]), encoding="utf-8")
    real = os.rename
    monkeypatch.setattr(trips.os, "rename", lambda *_: (_ for _ in ()).throw(PermissionError("zajęty")))
    with pytest.raises(trips.RenameError):  # inna zmiana nazw nie nadpisze niedokończonego dziennika
        trips.apply_plan([{"old": str(b), "new": str(tmp_path / "C.jpg"), "missing": False}])
    monkeypatch.setattr(trips.os, "rename", real)
    assert journal.exists() and middle.exists() and b.exists()
    a.write_bytes(b"nowy plik pod stara nazwa")
    assert trips.recover_journal() == 1 and not journal.exists() and not middle.exists()
    assert (tmp_path / "A (odzyskane).jpg").exists() and a.read_bytes() == b"nowy plik pod stara nazwa"


def test_journal_waits_for_unplugged_disk_and_survives_truncation(tmp_path, appdata):
    card = tmp_path / "karta" / "DCIM"
    trips.journal_dir().mkdir(parents=True)
    pending = trips.journal_dir() / "x.json"
    pending.write_text(json.dumps([[str(card / "A.jpg"), str(card / ".gpsr_x_0.jpg"), str(card / "N.jpg")]]),
                       encoding="utf-8")
    broken = trips.journal_dir() / "y.json"
    broken.write_text('[["C:/a.jpg", "C:/', encoding="utf-8")  # ucięty przy wyłączeniu
    assert trips.recover_journal() == 0
    assert pending.exists() and not broken.exists() and broken.with_suffix(".uszkodzony").exists()
    other = tmp_path / "dysk"
    other.mkdir()
    b = _jpg(other / "B.jpg", datetime(2026, 8, 14, 10))
    done = trips.apply_plan([{"old": str(b), "new": str(other / "C.jpg"), "missing": False}])  # inny folder: działa
    assert done and (other / "C.jpg").exists() and pending.exists()
    card.mkdir(parents=True)  # karta znowu w czytniku
    (card / ".gpsr_x_0.jpg").write_bytes(b"zdjecie")
    assert trips.recover_journal() == 1 and (card / "A.jpg").read_bytes() == b"zdjecie" and not pending.exists()


def test_real_fetch_retries_busy_server(monkeypatch):
    import urllib.error
    calls = []

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            return b"ok"

    def fake_urlopen(request, timeout=None, context=None):
        calls.append(request.full_url)
        if len(calls) == 1:
            raise urllib.error.HTTPError(request.full_url, 503, "busy", {}, None)
        return Answer()
    monkeypatch.setattr(place_names.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr("time.sleep", lambda _s: None)
    assert place_names._fetch("https://example.invalid/x") == b"ok" and len(calls) == 2
