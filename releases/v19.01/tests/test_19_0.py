"""19.0: dane zagraniczne — pobieranie okolicy i kraju ze sztucznego zbioru, pisownia, nazwy miejsc, propozycje."""
import json
import re
import struct
import types
import urllib.parse
from pathlib import Path

import pytest

pa = pytest.importorskip("pyarrow")
import pyarrow.parquet as pq  # noqa: E402

import address_lookup  # noqa: E402
import foreign_data as fd  # noqa: E402
from app_core import mapy_url  # noqa: E402
from place_names import PlaceFinder  # noqa: E402

KAUNAS = (54.8968, 23.8920)


def point(lat, lon):
    return struct.pack("<BIdd", 1, 1, lon, lat)


def line(*points):
    return struct.pack("<BII", 1, 2, len(points)) + b"".join(struct.pack("<dd", lon, lat) for lat, lon in points)


def box(lat1, lon1, lat2, lon2):
    return {"xmin": lon1, "xmax": lon2, "ymin": lat1, "ymax": lat2}


def polygon(lat1, lon1, lat2, lon2):
    ring = ((lat1, lon1), (lat1, lon2), (lat2, lon2), (lat2, lon1), (lat1, lon1))
    return struct.pack("<BIII", 1, 3, 1, len(ring)) + b"".join(struct.pack("<dd", lon, lat) for lat, lon in ring)


def names(primary, polish=""):
    return {"primary": primary, "common": [("pl", polish)] if polish else []}


NAMES = pa.struct([("primary", pa.string()), ("common", pa.map_(pa.string(), pa.string()))])
BOX = pa.struct([(name, pa.float64()) for name in ("xmin", "xmax", "ymin", "ymax")])


def tables():
    lat, lon = KAUNAS
    around = box(lat - .0001, lon - .0001, lat + .0001, lon + .0001)
    address = pa.table({
        "street": ["Vilniaus g."], "number": ["13A"], "unit": [""], "postal_city": [None], "country": ["LT"],
        "address_levels": pa.array([[{"value": "Kauno m."}]], pa.list_(pa.struct([("value", pa.string())]))),
        "geometry": [point(lat + .0001, lon)], "bbox": pa.array([around], BOX)})
    division = pa.table({
        "names": pa.array([names("Kaunas", "Kowno")], NAMES), "class": ["city"], "subtype": ["locality"],
        "country": ["LT"], "bbox": pa.array([box(lat - .1, lon - .1, lat + .1, lon + .1)], BOX)})
    segment = pa.table({
        "names": pa.array([names("Vilniaus g."), names("Tolima g.")], NAMES), "subtype": ["road", "road"],
        "geometry": [line((lat, lon - .001), (lat, lon + .001)), line((lat + .5, lon), (lat + .5, lon + .001))],
        "bbox": pa.array([box(lat, lon - .001, lat, lon + .001), box(lat + .5, lon, lat + .5, lon + .001)], BOX)})
    water = pa.table({
        "names": pa.array([names("Marios", "Zalew")], NAMES), "class": ["lake"],
        "geometry": [line((lat + .003, lon - .02), (lat + .003, lon + .02))],
        "bbox": pa.array([box(lat + .003, lon - .02, lat + .03, lon + .02)], BOX)})
    land = pa.table({
        "names": pa.array([names("Kalnas")], NAMES), "class": ["peak"], "geometry": [point(lat + .003, lon)],
        "bbox": pa.array([box(lat + .003, lon, lat + .003, lon)], BOX)})
    park = (lat + .01, lon, lat + .02, lon + .02)
    use = pa.table({
        "names": pa.array([names("Parkas"), names("Mokykla")], NAMES), "class": ["park", "school"],
        "geometry": [polygon(*park), polygon(*park)], "bbox": pa.array([box(*park), box(*park)], BOX)})
    return {"land_use": use, "address": address, "division": division, "segment": segment, "water": water, "land": land}


class Server:
    """Udaje zbiór Overture: lista wydań, listy plików i zapytania o fragmenty pliku."""

    def __init__(self, folder):
        self.files, self.requests, self.down = {}, 0, False
        for kind, table in tables().items():
            path = folder / f"{kind}.parquet"
            pq.write_table(table, path)
            self.files[f"release/2026-12-16.0/theme={fd.THEMES[kind]}/type={kind}/part-0.parquet"] = path.read_bytes()

    def __call__(self, url, start=None, end=None, timeout=30):
        self.requests += 1
        if self.down:
            raise OSError("brak sieci")
        parts = urllib.parse.urlsplit(url)
        if parts.query:
            prefix = urllib.parse.parse_qs(parts.query)["prefix"][0]
            if prefix == "release/":
                return b"<Prefix>release/2026-12-16.0/</Prefix>"
            return "".join(f"<Contents><Key>{key}</Key><Size>{len(data)}</Size></Contents>"
                           for key, data in self.files.items() if key.startswith(prefix)).encode()
        return self.files[urllib.parse.unquote(parts.path).lstrip("/")][start:end]


@pytest.fixture
def data(tmp_path):
    fd.set_spelling("local")
    server = Server(tmp_path)
    out = fd.ForeignData(tmp_path / "Dane zagraniczne", get=server)
    out.server = server
    yield out
    fd.set_spelling("local")


def test_area_gives_address_and_is_remembered(data):
    assert data.ensure_area("adresy", *KAUNAS, "LT")
    near = address_lookup.prg_near(data.databases("adresy"), *KAUNAS, 50)
    assert [row[:3] for row in near] == [("Kaunas", "Vilniaus g.", "13A")]
    data.server.down = True
    assert data.ensure_area("adresy", *KAUNAS, "LT")  # drugi raz bez internetu


def test_spelling_in_addresses(data):
    data.ensure_area("adresy", *KAUNAS, "LT")
    for value, expected in (("pl", "Kowno"), ("both", "Kaunas (Kowno)")):
        fd.set_spelling(value)
        assert address_lookup.prg_near(data.databases("adresy"), *KAUNAS, 50)[0][0] == expected


def test_streets_and_places_without_house_numbers(data):
    for kind in ("miejscowosci", "drogi", "nazwy"):
        assert data.ensure_area(kind, *KAUNAS, "LT")
    found = fd.suggest(data, *KAUNAS)
    assert found[0][0] == ("Kaunas", "Vilniaus g.", "") and found[0][1] < 2 and found[0][2] == "ulica"
    kinds = {item[0][1]: (item[1], item[2]) for item in found}
    assert kinds["Marios"][1] == "jezioro" and 300 < kinds["Marios"][0] < 370  # do linii brzegu, nie do środka
    assert kinds["Kalnas"][1] == "szczyt" and "Tolima g." not in kinds


def test_whole_country_download_and_removal(data):
    for what in ("adresy", "nazwy"):
        assert data.download_country("LT", what) >= 1
        assert data.path("LT", what).is_file()
    data.server.down = True
    assert address_lookup.prg_near(data.databases("adresy"), *KAUNAS, 50)
    data.remove("LT", "adresy")
    assert not data.path("LT", "adresy").exists() and data.path("LT", "nazwy").is_file()


def test_no_network_raises_and_leaves_no_half_file(data):
    data.server.down = True
    with pytest.raises(OSError):
        data.ensure_area("adresy", *KAUNAS, "LT")
    with pytest.raises(OSError):
        data.download_country("LT", "adresy")
    assert not data.databases("adresy")


def test_trip_names_abroad_skip_polish_register(data, tmp_path):
    asked = []

    def fetch(url, body=None):
        asked.append(url)
        raise OSError("nie powinno pytać")
    finder = PlaceFinder(tmp_path / "nazwy.json", fetch=fetch, foreign=data)
    assert finder.place(*KAUNAS)[0] == "Kaunas"
    assert finder.spot(*KAUNAS) in ("Marios", "Kalnas") and not asked
    fd.set_spelling("pl")
    assert finder.town(*KAUNAS) == "Kowno"  # zmiana pisowni działa mimo pamięci podręcznej


def test_excluded_countries_and_poland():
    assert not {"RU", "BY", "PL"} & set(fd.COUNTRIES)
    assert fd.abroad(54.16, 19.40) == "" and fd.abroad(*KAUNAS) == "LT"


def test_mapy_link_has_longitude_first():
    assert "center=23.892000,54.896800" in mapy_url(*KAUNAS)


def test_polish_map_layers_only_in_poland():
    from view_map import build_html
    flags = [re.search(r"const inPoland = (\w+)", build_html([{"name": "a", "lat": a, "lon": b}])).group(1)
             for a, b in (KAUNAS, (54.16, 19.40))]
    assert flags == ["false", "true"]


def test_version_is_the_same_everywhere():
    from pathlib import Path
    root = Path(fd.__file__).parent
    for name in ("GPS_Renamer.py", "gps_renamer_core.py", "make_module.py", "build.ps1", "installer/Setup.cs",
                 "installer/Uninstall.cs", "README.md", "docs/POMOC.md", "docs/FUNKCJE.md"):
        assert "19.01" in (root / name).read_text(encoding="utf-8-sig"), name


def test_photo_inside_a_park_gets_its_name(data):
    lat, lon = KAUNAS[0] + .0152, KAUNAS[1] + .0111
    assert data.ensure_area("nazwy", lat, lon, "LT")
    assert data.places(lat, lon)[0][0] == "Parkas" and data.places(lat, lon)[0][3] < 90
    assert data.seen == {"LT"}
    assert "Mokykla" not in {item[0] for item in data.places(lat, lon)}


def test_warm_downloads_once(data):
    data.warm(("miejscowosci", "drogi", "nazwy"), *KAUNAS)
    asked = data.server.requests
    for kind in ("miejscowosci", "drogi", "nazwy"):
        assert data.ensure_area(kind, *KAUNAS, "LT")
    assert data.server.requests == asked


def test_connection_is_reused_and_renewed(monkeypatch):
    made = []

    class Response:
        status, will_close = 206, False

        def read(self):
            return b"ab"

    class Connection:
        def __init__(self, *_a, **_k):
            made.append(self)
            self.dead = False

        def request(self, *_a, **_k):
            if self.dead:
                raise ConnectionResetError

        def getresponse(self):
            return Response()

        def close(self):
            pass
    monkeypatch.setattr(fd.urllib.request, "getproxies", lambda: {})
    monkeypatch.setattr(fd.quick_net, "_Connection", Connection)
    monkeypatch.setattr(fd, "_IDLE", [])
    for _ in range(3):
        assert fd.http_get("https://serwer.example/plik", 0, 2) == b"ab"
    assert len(made) == 1
    made[0].dead = True  # serwer zamknął połączenie — program otwiera nowe
    assert fd.http_get("https://serwer.example/plik", 0, 2) == b"ab" and len(made) == 2


def test_planner_abroad_local_time_and_search():
    from datetime import date
    import route_planner as rp
    day = date(2026, 7, 1)
    rise, sunset = rp.sun_times(day, 51.507, -0.128)  # Londyn: 4:47 i 21:21 czasu miejscowego
    assert rise.hour == 4 and sunset.hour == 21
    rise, sunset = rp.sun_times(day, 54.898, 23.904)  # Kowno: 4:50 i 22:00
    assert rise.hour == 4 and (sunset.hour == 22 or sunset.minute > 50)
    assert not rp.in_poland(32.645, -16.908)  # brzeg Funchal: kraj najbliższy, nie Polska
    assert "timezone=Europe%2FLondon" in rp.weather_url(51.507, -0.128, day)
    assert rp.in_poland(54.16, 19.4) and not rp.in_poland(54.898, 23.904)
    seen = []
    reply = [{"name": "Trakai", "display_name": "Trakai, a, b, c, Litwa", "lat": "54.6", "lon": "24.9"}]
    found = rp.geocode("Trakai", {}, lambda url, *a, **k: (seen.append(url), json.dumps(reply))[1], near=(54.9, 23.9))
    assert found[0]["label"].endswith("Litwa") and "countrycodes" not in seen[0] and "viewbox=22.4" in seen[0]


def test_car_mode_and_mode_question():
    import qt_planner
    import route_planner as rp
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    plan = rp.new_plan("car")
    rp.add_point(plan, 54.16, 19.40)
    rp.add_point(plan, 54.38, 19.82)
    seen = []

    def fetch(url, *_a, **_k):
        seen.append(url)
        if "/elevation" in url:
            return json.dumps({"items": []})
        return json.dumps({"length": 40000, "duration": 2400, "geometry": {"type": "Feature", "geometry": {
            "type": "LineString", "coordinates": [[19.40, 54.16], [19.82, 54.38]]}}})
    rp.route_segment(plan, 0, {"mapy": "K"}, fetch=fetch)
    summ = rp.summary(plan)
    assert "routeType=car_fast" in seen[0] and summ["hours"] == pytest.approx(2 / 3, abs=0.01)
    assert rp.energy_text(summ, "car") == "" and rp.day_plan(plan, summ)["warning"] == ""
    assert "routeType=car_fast" in rp.mapy_link(plan) and rp.to_trip(plan)["kind"] == "Planowana samochodem"
    dialog = qt_planner.ModeDialog(current="bike_road")
    assert list(dialog.buttons) == list(rp.MODES) and dialog.mode == ""
    dialog.buttons["car"].click()
    assert dialog.mode == "car" and app is not None


def test_silent_server_gives_up_quickly(monkeypatch):
    calls = []

    def silent(url, headers, timeout, length):
        calls.append(timeout)
        raise TimeoutError("cisza")
    monkeypatch.setattr(fd, "_keep_alive", silent)
    monkeypatch.setattr(fd, "_REACHED", [])
    with pytest.raises(TimeoutError):
        fd.http_get("https://example.invalid/x")
    assert calls == [12]  # jedna krótka próba, bez ponawiania


def _ferry_plan(mode="bike_cross"):
    import route_planner as rp
    plan = rp.new_plan(mode)
    rp.add_point(plan, 54.30, 19.00)
    rp.add_point(plan, 54.40, 19.00)
    return rp, plan


def test_link_joins_banks_and_keeps_roads():
    rp, plan = _ferry_plan()
    plan["segments"][0].update(points=[[54.30, 19.0, None], [54.40, 19.0, None]], engine="mapy", m=60000)
    assert rp.detour(plan, 0) > 40000
    # brzegi wskazane w odwrotnej kolejności — program ustawia je zgodnie z kierunkiem trasy
    assert rp.add_link(plan, (54.36, 19.0), (54.35, 19.0), "ferry") == 1
    assert [p["lat"] for p in plan["points"]] == [54.30, 54.35, 54.36, 54.40]
    assert [bool(p["straight"]) for p in plan["points"]] == [False, True, False, False]
    done = rp.route_segment(plan, 1, {})
    rp.remember_segment(plan, done)
    assert rp.pending(plan) == [0, 2]
    assert rp.ferry_km(plan) == pytest.approx(1.11, abs=0.02) and rp.detour(plan, 1) == 0
    assert rp.summary(plan)["hours"] == pytest.approx(1.11 / rp.FERRY_SPEED, abs=0.01)
    rp.reverse(plan)
    assert [bool(p.get("link")) for p in plan["points"]] == [False, True, False, False]
    assert rp.insert_between(plan, 54.355, 19.001) != 2  # nowy punkt nie rozcina przeprawy
    _rp, other = _ferry_plan()
    rp.add_link(other, (54.35, 19.0), (54.36, 19.0))
    rp.remember_segment(other, rp.route_segment(other, 1, {}))
    rp.pending(other)
    assert rp.ferry_km(other) == 0
    assert rp.insert_on_route(other, 54.355, 19.001) == 2 and other["points"][2]["link"] == "path"  # zakręt
    rp.remove_point(other, 2)
    assert other["points"][1]["link"] == "path"
    rp.remove_point(other, 2)
    assert not any(p["straight"] or p.get("link") for p in other["points"])


def test_link_in_window(monkeypatch):
    import qt_planner
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    _rp, plan = _ferry_plan()
    window = types.SimpleNamespace(plan=plan, link_start=None, told=[], map=types.SimpleNamespace(run=lambda _c: None))
    window.status = types.SimpleNamespace(setText=window.told.append)
    for name in ("_start_link", "_end_link", "_cancel_link", "_finish_link", "_map_click"):
        setattr(window, name, types.MethodType(getattr(qt_planner.PlannerDialog, name), window))
    window._remember, window._refresh = window._end_link, lambda: None
    window._start_link(54.35, 19.0)
    window._cancel_link()
    assert len(plan["points"]) == 2 and window.link_start is None
    window._start_link(54.35, 19.0)
    window._map_click(54.36, 19.0)
    assert len(plan["points"]) == 4 and plan["points"][1]["link"] == "path" and window.link_start is None and app is not None


def test_ferry_has_no_climbs_and_sea_noise_is_dropped():
    import route_planner as rp
    asked = []

    def fetch(url, *_a, **_k):
        asked.append(url)
        count = len(urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["positions"][0].split(";"))
        return json.dumps({"items": [{"elevation": -200 if i % 2 else 1} for i in range(count)]})
    _rp, plan = _ferry_plan()
    rp.add_link(plan, (54.33, 19.0), (54.36, 19.0), "ferry")
    rp.remember_segment(plan, rp.route_segment(plan, 1, {"mapy": "K"}, fetch=fetch))
    rp.pending(plan)
    summ = rp.summary(plan)
    assert asked == [] and summ["up"] == 0 and summ["hours"] == pytest.approx(3.34 / rp.FERRY_SPEED, abs=0.01)
    rp.set_straight(plan, 1, True)  # zwykła kreska nad wodą: szum wysokości odrzucony
    rp.remember_segment(plan, rp.route_segment(plan, 1, {"mapy": "K"}, fetch=fetch))
    rp.pending(plan)
    assert len(asked) == 1 and rp.summary(plan)["up"] == 0 and rp.summary(plan)["min"] == 1


def test_every_window_opens_help_at_its_section():
    import qt_help
    from PySide6.QtGui import QShortcut
    from PySide6.QtWidgets import QApplication, QDialog, QTextBrowser
    app = QApplication.instance() or QApplication([])
    root = Path(qt_help.__file__).parent
    used = 0
    for path in root.glob("*.py"):
        code = path.read_text(encoding="utf-8")
        for section, rest in re.findall(r'help_button\((?:self|dialog), "([^"]+)"([^\n]*)', code):
            browser = QTextBrowser()
            name = "POMOC_PLANOWANIE.md" if "POMOC_PLANOWANIE" in rest else "POMOC.md"
            browser.setMarkdown((root / "docs" / name).read_text(encoding="utf-8"))
            assert qt_help.find_section(browser, section) is not None, (path.name, section)
            used += 1
    assert used >= 14
    window = QDialog()
    button = qt_help.help_button(window, "Zegar aparatu")
    assert [s.key().toString() for s in window.findChildren(QShortcut)] == ["F1"]
    button.click()
    opened = qt_help.show_help(window, "Nazwy")
    app.processEvents()
    app.processEvents()
    assert opened.browser.verticalScrollBar().value() > 0
    assert len(window.findChildren(QDialog, "gpsRenamerHelp")) == 1
    opened.close()


def test_time_zones_of_places():
    from datetime import datetime
    from time_zones import near_country, offset_hours, zone_name
    summer, winter = datetime(2026, 7, 10, 12), datetime(2026, 1, 10, 12)
    for lat, lon, name, in_summer, in_winter in (
            (54.38, 19.44, "Europe/Warsaw", 2, 1), (54.38, 19.82, "Europe/Warsaw", 2, 1),  # Krynica Morska, Zalew
            (32.647, -16.908, "Atlantic/Madeira", 1, 0), (32.640, -16.910, "Atlantic/Madeira", 1, 0),
            (38.708, -9.137, "Europe/Lisbon", 1, 0), (37.942, 23.646, "Europe/Athens", 3, 2),
            (41.01, 28.97, "Europe/Istanbul", 3, 3), (36.88, 30.70, "Europe/Istanbul", 3, 3),
            (39.93, 32.86, "Europe/Istanbul", 3, 3), (28.12, -15.43, "Atlantic/Canary", 1, 0),
            (37.74, -25.67, "Atlantic/Azores", 0, -1), (64.147, -21.942, "Atlantic/Reykjavik", 0, 0),
            (40.70, -74.01, "America/New_York", -4, -5), (25.77, -80.19, "America/New_York", -4, -5),
            (32.78, -96.80, "America/Chicago", -5, -6), (7.88, 98.39, "Asia/Bangkok", 7, 7),
            (-33.86, 151.21, "Australia/Sydney", 10, 11), (54.70, 25.28, "Europe/Vilnius", 3, 2)):
        assert zone_name(lat, lon) == name, (lat, lon, zone_name(lat, lon))
        assert (offset_hours(lat, lon, summer), offset_hours(lat, lon, winter)) == (in_summer, in_winter), name
    assert near_country(32.640, -16.910) == "PT"


def test_photos_from_far_trip_are_found():
    import trips
    from datetime import datetime, timedelta
    start = datetime(2026, 7, 10, 15)  # Nowy Jork 9:00 = 15:00 w Polsce
    index = trips.PhotoIndex.__new__(trips.PhotoIndex)
    index.data = {f"{i}.jpg": {"time": trips._iso(start - timedelta(hours=6) + timedelta(minutes=10 * i)), "lat": None,
                               "lon": None, "camera": "D90"} for i in range(13)}
    index.data["dom.jpg"] = {"time": trips._iso(start), "lat": None, "lon": None, "camera": "D90"}
    trip = trips._empty(start=trips._iso(start), end=trips._iso(start + timedelta(hours=2)))
    entries = trips.photos_for_trip(index, trip, 6 * 3600)
    assert len(entries) == 14 and len(trips.photos_for_trip(index, trip, 0)) == 1
    track = type("T", (), {"points": [(start, 40.70, -74.01)]})()
    index.data["telefon.jpg"] = {"time": trips._iso(start), "lat": 40.9, "lon": -74.01, "camera": "tel"}
    assert len(trips.photos_for_trip(index, trip, 6 * 3600, track)) == 14  # telefon 6 h później, daleko od trasy
    del index.data["telefon.jpg"]
    trips.add_photos(trip, entries)
    trip["offsets"]["D90"] = 6 * 3600
    assert trips.drop_outside(trip, entries) == 1 and "dom.jpg" not in trip["photos"] and len(trip["photos"]) == 13


def test_camera_clock_in_another_time_zone():
    import trips
    from datetime import datetime, timedelta
    from gpx_track import Track
    start = datetime(2026, 7, 10, 10, 0)  # czas komputera (Polska); na Maderze jest 9:00
    track = Track([(start + timedelta(minutes=i), 32.70 + i / 1000, -16.95) for i in range(121)])
    assert trips.zone_shift(track, home=2) == 3600
    poland = Track([(start, 54.16, 19.40), (start + timedelta(hours=1), 54.17, 19.41)])
    assert trips.zone_shift(poland, home=2) == 0
    trip = trips._empty()
    entries = [{"path": f"{i}.jpg", "time": trips._iso(start + timedelta(minutes=15 * i - 60)), "lat": None, "lon": None,
                "camera": "NIKON D750"} for i in range(9)]
    phone = {"path": "t.jpg", "time": trips._iso(start), "lat": 32.7, "lon": -16.95, "camera": "Telefon"}
    assert trips.cameras_to_ask(trip, entries + [phone], track, 3600) == [("NIKON D750", 9, True)]
    trip["offsets"]["NIKON D750"] = 3600
    placed = trips.place_photos(trip, entries, track)
    assert [round((p["lat"] - 32.70) * 1000) for p in placed] == [15 * i for i in range(9)]
    assert trips.cameras_to_ask(trip, entries, track, 3600) == []  # pytamy tylko raz
    assert trips.cameras_to_ask(trips._empty(), entries, poland, 0) == []
