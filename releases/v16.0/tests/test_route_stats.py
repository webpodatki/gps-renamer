# SPDX-License-Identifier: GPL-3.0-or-later
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from camera_stats import CameraStats  # noqa: E402
from gpx_track import Track  # noqa: E402

GPX = """<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>
<trkpt lat="54.3800" lon="19.8200"><time>2026-11-26T09:15:00Z</time></trkpt>
<trkpt lat="54.3802" lon="19.8200"><time>2026-11-26T09:15:20Z</time></trkpt>
<trkpt lat="54.3810" lon="19.8200"><time>2026-11-26T09:25:00Z</time></trkpt>
</trkseg></trk></gpx>"""


def to_warsaw(moment):
    return (moment + timedelta(hours=1)).replace(tzinfo=None)   # listopad: UTC+1


def test_gpx_position(tmp_path):
    path = tmp_path / "trasa.gpx"
    path.write_text(GPX, encoding="utf-8")
    track = Track.from_file(path, to_local=to_warsaw)
    lat, lon = track.position_at(datetime(2026, 11, 26, 10, 15, 10))
    assert abs(lat - 54.3801) < 1e-6 and lon == 19.82
    assert track.position_at(datetime(2026, 11, 26, 10, 20, 0)) is None     # przerwa 10 min i ruch 90 m
    assert track.position_at(datetime(2026, 11, 26, 12, 0, 0)) is None
    assert "3 punktów" in track.summary()


def test_camera_stats_counts_each_photo_once(tmp_path):
    stats = CameraStats(tmp_path)
    when = datetime(2026, 11, 26, 10, 0)
    for _ in range(2):
        stats.record("a", camera="OnePlus 12", when=when, has_gps=True, has_direction=True, fix_age_s=0,
                     frozen=False, accuracy_m=5, certain=True, confirmed_distance_m=8.0)
    stats.record("b", camera="samsung Galaxy M35 5G", when=when, has_gps=True, has_direction=False, fix_age_s=40,
                 frozen=True, accuracy_m=None, certain=False, confirmed_distance_m=None)
    stats.record("a", camera="OnePlus 12", when=when, has_gps=True, has_direction=True, fix_age_s=0,
                 frozen=False, accuracy_m=5, certain=True, confirmed_distance_m=None)   # odległość zostaje
    stats.save()
    rows = {row["aparat"]: row for row in CameraStats(tmp_path).summary()}
    assert rows["OnePlus 12"]["zdjecia"] == 1 and rows["OnePlus 12"]["celnosc_m"] == 8.0
    assert rows["samsung Galaxy M35 5G"]["zamrozone"] == 100 and rows["samsung Galaxy M35 5G"]["nieaktualne"] == 100
    assert (tmp_path / "statystyki_aparatow.csv").is_file()


def test_gpx_standing_still_indoors(tmp_path):
    path = tmp_path / "postoj.gpx"
    path.write_text(GPX.replace('lat="54.3810" lon="19.8200"><time>2026-11-26T09:25:00Z',
                                'lat="54.3803" lon="19.8200"><time>2026-11-26T09:25:00Z'), encoding="utf-8")
    track = Track.from_file(path, to_local=to_warsaw)
    assert track.position_at(datetime(2026, 11, 26, 10, 20, 0)) is not None   # 10 min postoju w budynku


def test_gpx_several_files(tmp_path):
    first, second = tmp_path / "rano.gpx", tmp_path / "popoludnie.gpx"
    first.write_text(GPX, encoding="utf-8")
    second.write_text(GPX.replace("2026-11-26T09", "2026-11-26T12"), encoding="utf-8")
    track = Track.from_files([first, second], to_local=to_warsaw)
    assert len(track.points) == 6 and "2 pliki GPX" in track.summary()
    assert track.position_at(datetime(2026, 11, 26, 13, 15, 10)) is not None
