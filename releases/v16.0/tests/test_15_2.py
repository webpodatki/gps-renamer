# SPDX-License-Identifier: GPL-3.0-or-later
"""15.2: układ EPSG pliku dla QGIS (PL-1992 / PL-2000 / inny), warstwa „trasy”, kolory śladów, kolekcje tras."""
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import geopackage  # noqa: E402
import gpx_track  # noqa: E402
from view_map import build_route_html  # noqa: E402

GPX = """<?xml version="1.0"?><gpx creator="{creator}" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>
<trkpt lat="54.160" lon="19.400"><time>2026-12-13T09:00:00Z</time></trkpt>
<trkpt lat="54.161" lon="19.401"><time>2026-12-13T09:01:00Z</time></trkpt>
<trkpt lat="54.163" lon="19.404"><time>2026-12-13T09:03:00Z</time></trkpt></trkseg></trk></gpx>"""


def _gpx(folder, name, creator="StravaGPX"):
    path = folder / name
    path.write_text(GPX.format(creator=creator), encoding="utf-8")
    return path


def test_pl2000_zone_and_resolve():
    assert [geopackage.pl2000_zone(lon) for lon in (14.5, 19.4, 21.0, 23.9)] == [2176, 2177, 2178, 2179]
    code, note = geopackage.resolve_srs("2000", [19.4, 19.3, 20.1])
    assert code == 2177 and "2 strefach" in note
    assert geopackage.resolve_srs("2180")[0] == 2180
    assert geopackage.resolve_srs("EPSG:2178")[0] == 2178
    assert geopackage.resolve_srs("2000", [])[0] == 2180


def test_write_pl2000_with_tracks(tmp_path):
    track = {"points": [(54.16, 19.40), (54.17, 19.41)], "nazwa": "Spacer", "kolor": "#d9480f", "linia": "ciągła"}
    path = geopackage.write(tmp_path / "a.gpkg", [{"lat": 54.16, "lon": 19.40, "nazwa": "a.jpg"}], [],
                            srs=2177, tracks=[track])
    with closing(sqlite3.connect(path)) as db:
        assert {row[0] for row in db.execute("SELECT srs_id FROM gpkg_contents")} == {2177}
        assert db.execute("SELECT geometry_type_name FROM gpkg_geometry_columns WHERE table_name='trasy'"
                          ).fetchone()[0] == "LINESTRING"
        assert db.execute("SELECT kolor FROM trasy").fetchone()[0] == "#d9480f"
        assert db.execute("SELECT COUNT(*) FROM layer_styles WHERE f_table_name='trasy'").fetchone()[0] == 1
        x = db.execute("SELECT min_x FROM gpkg_contents WHERE table_name='zdjecia'").fetchone()[0]
    assert 6_400_000 < x < 6_600_000  # strefa 6: easting 6 500 000 ± …
    headers, rows = geopackage.read_table(path, "zdjecia")
    assert abs(rows[0][-2] - 54.16) < 1e-6 and abs(rows[0][-1] - 19.40) < 1e-6


def test_write_other_epsg(tmp_path):
    path = geopackage.write(tmp_path / "b.gpkg", [{"lat": 54.16, "lon": 19.40, "nazwa": "a.jpg"}], srs=4326)
    _headers, rows = geopackage.read_table(path, "zdjecia")
    assert rows[0][-2:] == [54.16, 19.40]
    assert geopackage.check_epsg("2179") and not geopackage.check_epsg("abc")


def test_sources_and_default_colors(tmp_path):
    strava = _gpx(tmp_path, "strava.gpx")
    other = _gpx(tmp_path, "inna.gpx", "Moja aplikacja")
    second = _gpx(tmp_path, "strava2.gpx")
    assert gpx_track.track_source(strava) == "Strava" and gpx_track.track_source(other) == "GPX"
    styles = gpx_track.default_styles([str(strava), str(second), str(other)],
                                      {str(other): {"color": "#5f3dc4", "dash": True}})
    assert styles[str(strava)]["color"] == gpx_track.SOURCE_COLORS["Strava"]
    assert styles[str(second)]["color"] != styles[str(strava)]["color"]
    assert styles[str(other)] == {"color": "#5f3dc4", "dash": True}
    assert gpx_track.track_files(tmp_path) == sorted(str(p) for p in (other, strava, second))


def test_track_parts_and_route_colors(tmp_path):
    a, b = _gpx(tmp_path, "a.gpx"), _gpx(tmp_path, "b.gpx", "Garmin Connect")
    track = gpx_track.Track.from_files([a, b])
    assert [Path(p).name for p, _ in track.parts] == ["a.gpx", "b.gpx"]
    page = build_route_html({}, [{"name": "a", "color": "#c2255c", "dash": False,
                                  "points": [(54.16, 19.40), (54.17, 19.41)]}])
    assert "#c2255c" in page
    legacy = build_route_html({}, [("2026-12-13 10:00:00", 54.16, 19.40), ("2026-12-13 10:01:00", 54.17, 19.41)])
    assert "#2b2f36" in legacy


def test_tracks_dialog(tmp_path):
    from PySide6.QtWidgets import QApplication
    from qt_home import SettingsDialog, TracksDialog
    from app_core import NameModel
    app = QApplication.instance() or QApplication([])
    a, b = _gpx(tmp_path, "a.gpx"), _gpx(tmp_path, "b.gpx", "Garmin")
    dialog = TracksDialog(None, [{"name": "Strava", "folder": str(tmp_path), "files": []}], 0, [str(a)], {},
                          set(), False)
    assert dialog.table.rowCount() == 2
    values = dialog.values()
    assert values["selected"] == [str(a)] and set(values["styles"]) == {str(a), str(b)}
    settings = SettingsDialog(None, NameModel(), 50, [25, 50], False, "", qgis_epsg="2178")
    assert settings.epsg_value() == "2178"
    settings.epsg_edit.setText("4326")
    assert settings.epsg_value() == "4326"
    dialog.close()
    settings.close()
    app.processEvents()
