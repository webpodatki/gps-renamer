# SPDX-License-Identifier: GPL-3.0-or-later
"""15.3: projekt QGIS z podkładami (.qgz) i import archiwum tras (Strava / Google Takeout)."""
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
