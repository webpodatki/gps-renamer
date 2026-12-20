# SPDX-License-Identifier: GPL-3.0-or-later
"""16.0: projekt QGIS z podkładami (.qgz) i import archiwum tras (Strava / Google Takeout)."""
import gzip
import io
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import geopackage  # noqa: E402
import gpx_track  # noqa: E402
import qgis_project  # noqa: E402
import track_archive  # noqa: E402

GPX = """<?xml version="1.0"?><gpx creator="StravaGPX" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>
<trkpt lat="54.160" lon="19.400"><time>2026-12-13T09:00:00Z</time></trkpt>
<trkpt lat="54.163" lon="19.404"><time>2026-12-13T09:03:00Z</time></trkpt></trkseg></trk></gpx>"""


def _project(path):
    with zipfile.ZipFile(path) as archive:
        return ET.fromstring(archive.read("GPS_Renamer_QGIS.qgs").decode("utf-8").split("\n", 1)[1])


def test_project_layers_and_basemaps(tmp_path):
    track = {"points": [(54.16, 19.40), (54.17, 19.41)], "nazwa": "Spacer", "kolor": "#d9480f", "linia": "ciągła"}
    gpkg = geopackage.write(tmp_path / "GPS_Renamer_QGIS.gpkg", [{"lat": 54.16, "lon": 19.40, "nazwa": "a.jpg"}],
                            [], srs=2177, tracks=[track])
    path = qgis_project.write(gpkg, 2177)
    assert path.name == "GPS_Renamer_QGIS.qgz"
    root = _project(path)
    assert root.find("projectCrs/spatialrefsys/authid").text == "EPSG:2177"
    layers = {node.get("name"): node.get("checked") for node in root.iter("layer-tree-layer")}
    assert layers["Zdjęcia"] == "Qt::Checked" and "Trasy" in layers
    assert layers["OpenStreetMap"] == "Qt::Checked"
    assert layers["Ortofotomapa standardowa (Geoportal, cała Polska)"] == "Qt::Checked"
    unchecked = [name for name, state in layers.items() if state == "Qt::Unchecked"]
    assert len(unchecked) == 7  # orto HR, działki, wody, topo, budynki, adresy, lasy
    sources = [node.text for node in root.iter("datasource")]
    assert "./GPS_Renamer_QGIS.gpkg|layername=zdjecia" in sources
    assert any("StandardResolution" in s and "layers=Raster" in s for s in sources)
    assert any("type=xyz" in s and "%7Bz%7D" in s for s in sources)
    photo = next(m for m in root.iter("maplayer") if m.find("id").text == "gpsr_zdjecia")
    assert photo.find("renderer-v2") is not None and photo.find("mapTip") is not None
    assert root.find("mapcanvas/extent/xmin") is not None


def test_project_not_overwritten(tmp_path):
    gpkg = geopackage.write(tmp_path / "GPS_Renamer_QGIS.gpkg", [{"lat": 54.16, "lon": 19.40}], [])
    path = qgis_project.write(gpkg, 2180)
    path.write_bytes(b"moj projekt")
    assert qgis_project.write(gpkg, 2180) is None and path.read_bytes() == b"moj projekt"
    assert qgis_project.write(gpkg, 2180, force=True) == path
    names = {n.get("name") for n in _project(path).iter("layer-tree-layer")}
    assert "Trasy" not in names  # brak warstwy tras w pliku


def test_strava_archive(tmp_path):
    archive = tmp_path / "export_12345.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("activities.csv", "Activity ID,Activity Date,Activity Name,Activity Type,Filename\n"
                                      "1,\"Dec 13, 2026, 9:00:00 AM\",Bażantarnia,Walk,activities/1.gpx.gz\n")
        zf.writestr("activities/1.gpx.gz", gzip.compress(GPX.encode()))
        zf.writestr("activities/2.tcx", "  " + "<?xml version='1.0'?><x/>")
        zf.writestr("media/a.jpg", b"jpg")
    folder, added, skipped = track_archive.import_archive(archive)
    assert Path(folder) == tmp_path / "export_12345" and len(added) == 2 and skipped == 0
    names = {Path(p).name for p in added}
    assert "Strava - 2026-12-13 - Walk - Bażantarnia (1).gpx" in names
    assert all(Path(p).read_bytes().startswith(b"<?xml") for p in added)
    assert Path(added[0]).read_bytes().startswith(b"<?xml")
    assert len(gpx_track.Track.from_file(next(p for p in added if p.endswith(".gpx"))).points) == 2
    assert len(gpx_track.track_files(folder)) == 2
    assert track_archive.import_archive(archive)[1:] == ([], 2)


def test_google_takeout(tmp_path):
    archive = tmp_path / "takeout-2026.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("Takeout/Fit/Activities/2026-12-13T09_00_00+01_00_WALKING.tcx", "<x/>")
        zf.writestr("Takeout/Fit/All Sessions/a.json", "{}")
    _, added, _ = track_archive.import_archive(archive)
    assert [Path(p).name for p in added] == ["Google Fit - 2026-12-13T09_00_00+01_00_WALKING.tcx"]


def test_photo_time_and_temporal(tmp_path):
    assert geopackage.photo_time({"data": "2026-12-13", "godzina": "12-57"}) == "2026-12-13T12:57:00"
    assert geopackage.photo_time({"data": "2026-12-13", "godzina": "09:05:07"}) == "2026-12-13T09:05:07"
    assert geopackage.photo_time({"data": "", "godzina": "1"}) is None
    gpkg = geopackage.write(tmp_path / "GPS_Renamer_QGIS.gpkg",
                            [{"lat": 54.16, "lon": 19.40, "data": "2026-12-13", "godzina": "12:57"}], [])
    headers, rows = geopackage.read_table(gpkg, "zdjecia")
    assert rows[0][headers.index("czas")] == "2026-12-13T12:57:00"
    assert 'startField="czas"' in geopackage.PHOTO_QML and 'endField="czas_do"' in geopackage.TRACK_QML


def test_walk_check_layer_and_pdf(tmp_path):
    track = {"points": [(54.1600, 19.4000), (54.1605, 19.4000), (54.1610, 19.4000)], "nazwa": "Obchód"}
    objects = [{"lat": 54.1605, "lon": 19.4003, "fid_obiektu": "1", "stan": "brak zdjęcia"},   # ~20 m od śladu
               {"lat": 54.1605, "lon": 19.4100, "fid_obiektu": "2", "stan": "brak zdjęcia"},   # ~650 m
               {"lat": 54.1605, "lon": 19.4001, "fid_obiektu": "3", "stan": "udokumentowany"}]
    checked = geopackage.walk_check(objects, [track])
    assert [o["obchod"] for o in checked] == [geopackage.WALK_NEAR, geopackage.WALK_FAR, geopackage.WALK_DONE]
    assert 15 < checked[0]["odl_trasa_m"] < 30 and checked[1]["odl_trasa_m"] > 500
    assert "obchod" not in geopackage.walk_check(objects, [])[0]
    gpkg = geopackage.write(tmp_path / "GPS_Renamer_QGIS.gpkg", [], objects, tracks=[track])
    headers, rows = geopackage.read_table(gpkg, "kontrola_obchodu")
    assert {r[headers.index("fid_obiektu")] for r in rows} == {"1", "2"}
    import report_pdf
    text = report_pdf.build_html(folder=tmp_path, photos=[], objects=checked)
    assert "Kontrola obchodu" in text and "poza trasą" in text


def test_history_rows(tmp_path):
    import qt_history
    archive = tmp_path / "export_1.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("activities.csv", "Activity ID,Activity Date,Activity Name,Activity Type,Filename\n"
                                      "1,\"Dec 13, 2026, 9:00:00 AM\",Bażantarnia,Walk,activities/1.gpx\n"
                                      "2,\"Nov 2, 2026, 9:00:00 AM\",Do pracy,Ride,activities/2.gpx\n")
        zf.writestr("activities/1.gpx", GPX)
        zf.writestr("activities/2.gpx", GPX.replace("2026-12-13", "2026-11-02"))
    folder, added, _ = track_archive.import_archive(archive)
    assert qt_history.describe(added[0]) == ("spacer", "Bażantarnia")
    assert qt_history.describe("x/2026-12-13T09_00_00+01_00_WALKING.tcx")[0] == "spacer"
    cache = qt_history.HistoryCache(tmp_path / "cache.json")
    for path in added:
        cache.compute(path)
    cache.save()
    rows = qt_history.history_rows(added, qt_history.HistoryCache(tmp_path / "cache.json"))
    assert [r["kind"] for r in rows] == ["spacer", "rower"] and rows[0]["source"] == "Strava"
    count, km, hours = qt_history.totals(rows)
    assert count == 2 and km > 0.5 and abs(hours - 0.1) < 0.01
    assert qt_history._fmt_totals(2, 1.25, 0.1).startswith("2 wycieczki · 1,2")


def test_garmin_nested_zip(tmp_path):
    inner = io.BytesIO()
    with zipfile.ZipFile(inner, "w") as zf:
        zf.writestr("123_ACTIVITY.fit", b"fit")
        zf.writestr("readme.txt", "x")
    archive = tmp_path / "garmin_export.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("DI_CONNECT/DI-Connect-Uploaded-Files/UploadedFiles_0-_Part1.zip", inner.getvalue())
    _, added, _ = track_archive.import_archive(archive)
    assert [Path(p).name for p in added] == ["Garmin - 123_ACTIVITY.fit"]


# ---------------------------------------------------------------- 16.0: moduł Notatka i trasy
def _jpeg(path):
    import piexif
    from PIL import Image
    exif = piexif.dump({"0th": {piexif.ImageIFD.Make: b"Samsung"},
                        "GPS": {piexif.GPSIFD.GPSLatitudeRef: b"N", piexif.GPSIFD.GPSLatitude: ((54, 1), (9, 1), (36, 1))}})
    Image.new("RGB", (80, 60), "red").save(path, exif=exif, quality=90)
    return path


def test_note_written_to_photo_keeps_image_and_gps(tmp_path):
    import piexif
    from photo_note_write import read_note, write_note
    path = _jpeg(tmp_path / "a.jpg")
    before = path.read_bytes()
    places = write_note(path, "Pęknięta obudowa", "Usterka")
    assert places == ["EXIF", "IPTC", "komentarz JPG", "XMP"]
    after = path.read_bytes()
    assert before[before.index(b"\xff\xda"):] == after[after.index(b"\xff\xda"):]  # obraz bez zmian
    meta = read_note(path)
    assert meta["iptc"] == meta["exif"] == meta["xp_comment"] == "Usterka: Pęknięta obudowa"
    assert meta["keywords"] == ["Usterka"] and "Pęknięta" in meta["xmp"]
    assert piexif.load(str(path))["GPS"][2] == ((54, 1), (9, 1), (36, 1))
    write_note(path, "Druga", "Uwaga")
    assert read_note(path)["keywords"] == ["Uwaga"] and read_note(path)["xmp"].count("dc:description") == 2


def test_notes_rekey_keeps_undo_and_notes(tmp_path):
    import GPS_Renamer as app
    path = _jpeg(tmp_path / "a.jpg")
    app.execute_rename_transaction(tmp_path, [{"_original": "a.jpg", "_target": "Nowa.jpg"}])
    new = tmp_path / "Nowa.jpg"
    app.save_photo_notes(tmp_path, [new], "Szafka otwarta", False, "Uwaga")
    written, errors = app.write_notes_to_photos(tmp_path, {new: {"text": "Szafka otwarta", "kind": "Uwaga"}})
    assert (written, errors) == (1, [])
    assert app.load_photo_notes(tmp_path, [new])[new] == {"text": "Szafka otwarta", "name": False, "kind": "Uwaga"}
    app.undo_last_rename_transaction(tmp_path)  # cofanie działa mimo zmienionego pliku
    assert (tmp_path / "a.jpg").exists() and not new.exists()


def test_events_stops_gaps_layers(tmp_path):
    from datetime import datetime, timedelta
    t0 = datetime(2026, 12, 13, 9, 0)
    pts = [(t0 + timedelta(minutes=i), 54.16 + 0.0005 * min(i, 3), 19.40) for i in range(8)]  # postój od min. 3
    pts.append((t0 + timedelta(minutes=20), 54.17, 19.41))  # dziura: 13 min i ~1,3 km
    track = gpx_track.Track(pts, "Obchód")
    stops, gaps = track.stops(), track.gaps()
    assert len(stops) == 1 and stops[0]["minutes"] == 4 and len(gaps) == 1 and gaps[0]["m"] > 1000
    item = {"points": [(p[1], p[2]) for p in pts], "nazwa": "Obchód",
            "stops": [dict(s, start=f"{s['start']:%H:%M}", end=f"{s['end']:%H:%M}") for s in stops],
            "gaps": [dict(g, start=f"{g['start']:%H:%M}", end=f"{g['end']:%H:%M}") for g in gaps]}
    photos = [{"lat": 54.16, "lon": 19.40, "nazwa": "a.jpg", "notatka": "Pęknięta", "rodzaj": "Usterka"}]
    objects = [{"lat": 54.1615, "lon": 19.4001, "fid_obiektu": "7", "stan": "brak zdjęcia"}]
    gpkg = geopackage.write(tmp_path / "GPS_Renamer_QGIS.gpkg", photos, objects, tracks=[item])
    headers, rows = geopackage.read_table(gpkg, "postoje")
    assert rows[0][headers.index("fid_obiektu")] == "7"
    assert {"wydarzenia", "postoje", "dziury_w_sladzie"} <= set(geopackage.feature_tables(gpkg))
    names = {n.get("name") for n in _project(qgis_project.write(gpkg, 2180)).iter("layer-tree-layer")}
    assert {"Wydarzenia (notatki)", "Postoje na trasie", "Dziury w śladzie"} <= names
    from view_map import build_route_html
    html = build_route_html({"A": [("2026-12-13 09:10:00", 54.16, 19.40, "a.jpg", False)]},
                            track=[dict(item, name="Obchód", start="x") | {"gaps": [dict(item["gaps"][0],
                                   start="2026-12-13 09:07:00", end="2026-12-13 09:20:00")]}])
    assert "Dziura w śladzie" in html and '"photos": 1' in html


def test_pdf_events_and_mark(tmp_path):
    import report_pdf
    from qt_mark import marked_path, render
    path = _jpeg(tmp_path / "a.jpg")
    copy = render(path, [{"kind": "arrow", "color": "#e03131", "start": (5, 5), "end": (60, 40)},
                         {"kind": "text", "color": "#ffffff", "start": (5, 40), "text": "pęknięcie"}],
                  marked_path(tmp_path / "Oznaczone", path))
    assert copy.name == "a_oznaczone.jpg" and path.read_bytes() != copy.read_bytes()
    import piexif
    assert piexif.load(str(copy))["GPS"][2] == ((54, 1), (9, 1), (36, 1))
    text = report_pdf.build_html(folder=tmp_path, photos=[{"nazwa": "a.jpg", "notatka": "Pęknięta", "rodzaj": "Usterka",
                                                           "oznaczone": str(copy), "sciezka": str(path)}], objects=[])
    assert "Usterki i uwagi: 1" in text and "a_oznaczone.jpg" in text


# --- 16.1: Połącz konto ---------------------------------------------------------------------------------

def test_accounts_intervals_download(tmp_path, monkeypatch):
    import json as _json
    import track_accounts as ta
    from qt_history import describe
    from gpx_track import track_source
    monkeypatch.setenv("APPDATA", str(tmp_path / "cfg"))
    gpx = (b'<?xml version="1.0"?><gpx><trk><trkseg><trkpt lat="54.1" lon="19.4"><time>2026-12-13T10:00:00Z'
           b'</time></trkpt><trkpt lat="54.11" lon="19.41"><time>2026-12-13T10:10:00Z</time></trkpt>'
           b'</trkseg></trk></gpx>')
    calls = []

    def fake(url, headers=None, data=None, method=None, timeout=60):
        calls.append((url, headers))
        if "/activities?" in url:
            return 200, _json.dumps([
                {"id": "i1", "start_date_local": "2026-12-13T10:00:00", "type": "Walk", "name": "Las",
                 "distance": 1500, "source": "HUAWEI", "stream_types": ["latlng", "time"]},
                {"id": "i2", "start_date_local": "2026-12-12T10:00:00", "type": "Ride", "name": "Ze Stravy",
                 "source": "STRAVA"},
                {"id": "i3", "start_date_local": "2026-12-11T10:00:00", "type": "Workout", "name": "Siłownia",
                 "source": "GARMIN_CONNECT", "stream_types": ["time"]}]).encode()
        return 200, gpx

    monkeypatch.setattr(ta, "_request", fake)
    ta.save_account("Intervals", {"athlete_id": "i42", "api_key": "abc"})
    account = ta.load_accounts()["Intervals"]
    assert account["api_key"] == "abc"
    from datetime import date
    folder, added, skipped = ta.download("Intervals", account, date(2026, 12, 1), date(2026, 12, 20), tmp_path / "iv")
    assert len(added) == 1 and skipped == 0
    name = Path(added[0]).name
    assert name == "Intervals - 2026-12-13 - Walk - Las (i1).gpx"
    assert describe(added[0]) == ("spacer", "Las")
    assert track_source(added[0]) == "Intervals"
    assert calls[0][1]["Authorization"].startswith("Basic ")
    _f, again, skipped = ta.download("Intervals", account, date(2026, 12, 1), date(2026, 12, 20), tmp_path / "iv")
    assert again == [] and skipped == 1
    ta.save_account("Intervals", None)
    assert "Intervals" not in ta.load_accounts()


def test_accounts_polar_list_filters(monkeypatch):
    import json as _json
    import track_accounts as ta
    from datetime import date
    monkeypatch.setattr(ta, "_request", lambda *a, **k: (200, _json.dumps([
        {"id": 1, "start_time": "2026-12-13T09:00:00", "has_route": True, "sport": "WALKING", "distance": 2000},
        {"id": 2, "start_time": "2026-12-13T12:00:00", "has_route": False, "sport": "OTHER"},
        {"id": 3, "start_time": "2026-11-01T09:00:00", "has_route": True, "sport": "CYCLING"}]).encode()))
    items = ta.polar_list("t", date(2026, 12, 1), date(2026, 12, 20))
    assert [item["id"] for item in items] == ["1"] and items[0]["kind"] == "Walking"


def test_intervals_description_block(monkeypatch):
    import json as _json
    import track_accounts as ta
    photos = [{"data": "2026-12-13", "godzina": "10-05", "miejscowosc": "Elbląg", "ulica": "Mickiewicza",
               "numer": "12", "notatka": "pęknięta obudowa", "rodzaj": "Usterka"},
              {"data": "2026-12-13", "godzina": "10:20", "miejscowosc": "Elbląg", "ulica": "Mickiewicza",
               "numer": "14", "notatka": ""},
              {"data": "2026-12-13", "godzina": "15:00", "miejscowosc": "Braniewo", "ulica": "X", "numer": "1"}]
    text = ta.describe_photos(photos, "2026-12-13T10:00:00", "2026-12-13T11:00:00")
    assert "Zdjęć: 2" in text and "Mickiewicza 12, 14" in text and "Usterka: pęknięta obudowa" in text
    assert "Braniewo" not in text
    merged = ta.merge_description("Fajny spacer", "A")
    assert merged.startswith("Fajny spacer") and ta.MARK_START in merged
    again = ta.merge_description(merged, "B")
    assert again.count(ta.MARK_START) == 1 and "\nB\n" in again and "Fajny spacer" in again
    sent = {}

    def fake(url, headers=None, data=None, method=None, timeout=60):
        if method == "PUT":
            sent.update(_json.loads(data))
            return 200, b"{}"
        return 200, _json.dumps({"description": "Stary opis"}).encode()

    monkeypatch.setattr(ta, "_request", fake)
    ta.intervals_describe("k", "i1", text)
    assert sent["description"].startswith("Stary opis") and "Mickiewicza" in sent["description"]
    assert ta.activity_id("C:/x/Intervals - 2026-12-13 - Walk - Las (i77).gpx") == "i77"
