# SPDX-License-Identifier: GPL-3.0-or-later
"""15.3: projekt QGIS z podkładami (.qgz) i import archiwum tras (Strava / Google Takeout)."""
import gzip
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
    assert len(unchecked) == 4  # orto HR, działki, wody, lasy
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
