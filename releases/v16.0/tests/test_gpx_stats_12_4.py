# SPDX-License-Identifier: GPL-3.0-or-later
"""12.4: statystyka trasy pod blokiem „Trasa z zegarka lub telefonu (GPX)”."""
import sys
from datetime import timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gpx_track import Track  # noqa: E402

GPX = """<?xml version="1.0"?><gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>
<trkpt lat="{a}" lon="19.8200"><time>2026-11-26T{t1}Z</time></trkpt>
<trkpt lat="{b}" lon="19.8200"><time>2026-11-26T{t2}Z</time></trkpt>
</trkseg></trk></gpx>"""


def _utc(moment):
    return moment.astimezone(timezone.utc).replace(tzinfo=None)


def test_stats_text_counts_each_file_separately(tmp_path):
    first = tmp_path / "zegarek.gpx"
    first.write_text(GPX.format(a="54.3800", b="54.3890", t1="08:05:00", t2="09:00:00"), encoding="utf-8")
    second = tmp_path / "telefon.gpx"
    second.write_text(GPX.format(a="54.5000", b="54.5090", t1="12:00:00", t2="13:40:00"), encoding="utf-8")
    one = Track.from_files([first], to_local=_utc)
    both = Track.from_files([first, second], to_local=_utc)
    # skok między plikami (ok. 13 km) nie jest liczony do długości
    assert abs(both.length_m() - 2 * one.length_m()) < 1
    assert one.stats_text() == "Trasa: 1 plik · 1,0 km · 08:05–09:00"
    assert both.stats_text() == "Trasy: 2 pliki · 2,0 km · 08:05–13:40"


def test_plural_words(tmp_path):
    paths = []
    for index in range(5):
        path = tmp_path / f"t{index}.gpx"
        path.write_text(GPX.format(a="54.3800", b="54.3800", t1="08:00:00", t2="08:10:00"), encoding="utf-8")
        paths.append(path)
    assert Track.from_files(paths, to_local=_utc).stats_text().startswith("Trasy: 5 plików · 0,0 km")
