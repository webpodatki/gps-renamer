# SPDX-License-Identifier: GPL-3.0-or-later
import io
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from overpass_area import OverpassArea, cells_for, status_wait_seconds  # noqa: E402

ELEMENTS = {"elements": [
    {"type": "node", "id": 1, "lat": 54.3801, "lon": 19.8201, "tags": {"addr:housenumber": "12", "addr:street": "700-lecia"}},
    {"type": "way", "id": 2, "center": {"lat": 54.3803, "lon": 19.8204}, "tags": {"addr:housenumber": "10", "addr:street": "700-lecia", "building": "yes"}},
    {"type": "way", "id": 3, "tags": {"building": "yes"}},
]}


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def make_opener(script):
    calls = []

    def opener(request, timeout=0):
        calls.append(request.full_url)
        step = script.pop(0)
        if isinstance(step, Exception):
            raise step
        return Response(step.encode())
    return opener, calls


def http_error(code):
    return urllib.error.HTTPError("x", code, "err", {}, None)


def test_one_query_serves_many_points(tmp_path):
    opener, calls = make_opener([json.dumps(ELEMENTS)] * 4)
    area = OverpassArea(tmp_path, "test", opener=opener)
    cells = len(cells_for(54.3802, 19.8202, 25))
    first = area.elements_for(54.3802, 19.8202, 25)
    area.elements_for(54.3804, 19.8203, 25)
    assert len(calls) == cells
    assert {e["tags"]["addr:housenumber"] for e in first} == {"12", "10"}
    assert "building" not in first[1]["tags"]
    again = OverpassArea(tmp_path, "test", opener=make_opener([])[0])
    assert not again.needs_fetch(54.3802, 19.8202, 25)


def test_502_switches_to_backup_server(tmp_path):
    opener, calls = make_opener([http_error(502), json.dumps(ELEMENTS)])
    area = OverpassArea(tmp_path, "test", endpoints=("https://a/api/interpreter", "https://b/api/interpreter"),
                        opener=opener)
    area._fetch((5438, 1321))
    assert calls == ["https://a/api/interpreter", "https://b/api/interpreter"]


def test_429_waits_by_status(tmp_path):
    slept = []
    opener, calls = make_opener([http_error(429), "Slot available after: 2026-12-07T10:00:05Z, in 4 seconds.",
                                 json.dumps(ELEMENTS)])
    area = OverpassArea(tmp_path, "test", endpoints=("https://a/api/interpreter",), opener=opener,
                        sleep=slept.append)
    area._fetch((5438, 1321))
    assert slept == [5]
    assert calls[1] == "https://a/api/status"


def test_status_parsing():
    assert status_wait_seconds("Rate limit: 2\n2 slots available now.") == 0
    assert status_wait_seconds("Slot available after: x, in 12 seconds.\nSlot available after: y, in 30 seconds.") == 12
    assert status_wait_seconds("garbage") is None


def test_406_and_html_are_reported(tmp_path):
    import pytest
    opener, calls = make_opener([http_error(406), "<html>rate_limited</html>"])
    area = OverpassArea(tmp_path, "test", endpoints=("https://a/api/interpreter", "https://b/api/interpreter"),
                        opener=opener)
    with pytest.raises(ValueError) as info:
        area._fetch((5438, 1321))
    assert calls == ["https://a/api/interpreter", "https://b/api/interpreter"]
    assert "rate_limited" in str(info.value) and "b:" in str(info.value)
    assert area.recently_failed(54.3802, 19.8202, 25) is False  # _fetch sam nie zapisuje porażki


def test_failed_cell_is_skipped(tmp_path):
    import pytest
    opener, _ = make_opener([http_error(502), http_error(502)] * 4)
    area = OverpassArea(tmp_path, "test", endpoints=("https://a/api/interpreter",), opener=opener)
    with pytest.raises(Exception):
        area.elements_for(54.3802, 19.8202, 25)
    assert area.recently_failed(54.3802, 19.8202, 25)
    assert not area.needs_fetch(54.3802, 19.8202, 25)
