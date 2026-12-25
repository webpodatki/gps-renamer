# SPDX-License-Identifier: GPL-3.0-or-later
"""18.0: planowanie wycieczek — rdzeń (route_planner.py) bez sieci: silniki tras na atrapach odpowiedzi."""
import json
import sys
import urllib.parse
from datetime import date, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import route_planner as rp  # noqa: E402

A = (54.3830, 19.8240)   # Braniewo
B = (54.3900, 19.8500)
C = (54.4000, 19.8700)


def fake_fetch(log):
    def fetch(url, data=None, headers=None, timeout=25, method=None):
        log.append((url, data, headers))
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        if "/routing/route" in url:
            s = [float(v) for v in query["start"][0].split(",")]
            e = [float(v) for v in query["end"][0].split(",")]
            mid = [(s[0] + e[0]) / 2 + 0.002, (s[1] + e[1]) / 2]
            return json.dumps({"length": 2000, "duration": 1800, "geometry": {"type": "Feature", "geometry": {
                "type": "LineString", "coordinates": [s, mid, e]}}}).encode()
        if "/elevation" in url:
            positions = query["positions"][0].split(";")
            return json.dumps({"items": [{"elevation": 10.0 + 20 * i, "position": {}} for i in range(len(positions))]}
                              ).encode()
        if "openrouteservice" in url:
            body = json.loads(data)
            (lo1, la1), (lo2, la2) = body["coordinates"]
            coords = [[lo1, la1, 5.0], [(lo1 + lo2) / 2, (la1 + la2) / 2, 25.0], [lo2, la2, 15.0]]
            return json.dumps({"features": [{"geometry": {"coordinates": coords}, "properties": {
                "extras": {"surface": {"values": [[0, 1, 3], [1, 2, 11]]}}}}]}).encode()
        if "geocode" in url:
            return json.dumps({"items": [{"name": "Frombork", "location": "Braniewo, Polska",
                                          "position": {"lat": 54.357, "lon": 19.68}}]}).encode()
        if "nominatim" in url:
            return json.dumps([{"name": "Frombork", "display_name": "Frombork, gmina Frombork, powiat braniewski, "
                                "województwo warmińsko-mazurskie, Polska", "lat": "54.357", "lon": "19.68"}]).encode()
        raise AssertionError(url)
    return fetch


def _plan(mode="foot_hiking"):
    plan = rp.new_plan(mode)
    for lat, lon in (A, B, C):
        rp.add_point(plan, lat, lon)
    return plan


def _route(plan, keys, engine="mapy", log=None):
    log = [] if log is None else log
    for number in rp.pending(plan):
        rp.route_segment(plan, number, keys, engine, fake_fetch(log))
    return log


def test_mapy_route_with_elevation_and_summary():
    plan = _plan()
    log = _route(plan, {"mapy": "K"})
    assert len(plan["segments"]) == 2 and all(s["engine"] == "mapy" for s in plan["segments"])
    assert "routeType=foot_hiking" in log[0][0] and "apikey=K" in log[0][0]
    points = rp.all_points(plan)
    assert len(points) == 5 and all(p[2] is not None for p in points)
    summ = rp.summary(plan)
    assert summ["km"] > 3 and summ["up"] > 0 and summ["hours"] > 0.5
    assert summ["surfaces"] == {"nieznana": 100}
    assert rp.pending(plan) == []  # odcinki zapamiętane


def test_mapy_plus_ors_gives_surfaces_and_ors_alone():
    plan = _plan("bike_mountain")
    log = _route(plan, {"mapy": "K", "ors": "O"})
    assert any("cycling-mountain" in url for url, _d, _h in log)
    assert set(rp.summary(plan)["surfaces"]) <= {"asfalt", "gruntowa", "nieznana"}
    plan = _plan("bike_road")
    _route(plan, {"ors": "O"}, engine="mapy")  # brak klucza Mapy.com → openrouteservice
    assert {s["engine"] for s in plan["segments"]} == {"ors"}
    assert rp.summary(plan)["up"] >= 10


def test_straight_segment_without_key_and_error_without_key():
    plan = _plan()
    rp.set_straight(plan, 0)
    rp.route_segment(plan, 0, {}, "mapy", fake_fetch([]))
    assert plan["segments"][0]["engine"] == "line"
    assert rp.summary(plan)["straight_km"] > 1
    with pytest.raises(rp.PlanError):
        rp.route_segment(plan, 1, {}, "mapy", fake_fetch([]))


def test_move_insert_remove_reverse_keep_cache():
    plan = _plan()
    _route(plan, {"mapy": "K"})
    rp.move_point(plan, 2, C[0] + 0.01, C[1])
    assert rp.pending(plan) == [1]
    _route(plan, {"mapy": "K"})
    where = rp.insert_on_route(plan, (A[0] + B[0]) / 2 + 0.002, (A[1] + B[1]) / 2)
    assert where == 1 and len(plan["points"]) == 4 and rp.pending(plan) == [0, 1]
    rp.remove_point(plan, 1)
    assert rp.pending(plan) == []  # wrócił stary odcinek A–B z pamięci
    first = plan["points"][0]["lat"]
    rp.reverse(plan)
    assert plan["points"][-1]["lat"] == first and rp.pending(plan) == []
    rp.back_to_start(plan)
    assert plan["points"][-1]["lat"] == plan["points"][0]["lat"] and rp.pending(plan) == [2]


def test_walking_time_din_and_bike():
    assert rp.walking_hours(12, 0, 0, "foot_hiking") == pytest.approx(3.0)
    assert rp.walking_hours(4, 600, 0, "foot_hiking") == pytest.approx(2.5)
    assert rp.walking_hours(22, 0, 0, "bike_road") == pytest.approx(1.0)
    assert rp.hours_text(3.17) == "3 h 10 min"


def test_sun_times_braniewo():
    rise, sunset = rp.sun_times(date(2026, 12, 21), 54.38, 19.82)
    assert rise.strftime("%H:%M")[:4] in ("07:5", "08:0")
    assert sunset.strftime("%H:%M")[:4] in ("15:1", "15:2")
    rise, sunset = rp.sun_times(date(2026, 6, 21), 54.38, 19.82)
    assert rise.hour == 4 and sunset.hour == 21  # czas letni


def test_day_plan_warns_after_sunset():
    plan = _plan()
    _route(plan, {"mapy": "K"})
    plan.update(day="2026-12-21", start_time="14:30")
    info = rp.day_plan(plan, {"hours": 2.0})
    assert info["back"].strftime("%H:%M") == "16:30" and "zachodzie" in info["warning"]
    plan["start_time"] = "10:00"
    assert rp.day_plan(plan, {"hours": 2.0})["warning"] == ""


def test_weather_parse_and_text():
    data = {"daily": {"weather_code": [63], "temperature_2m_max": [4.2], "temperature_2m_min": [-1.0],
                      "precipitation_sum": [3.4], "precipitation_probability_max": [80], "wind_speed_10m_max": [25],
                      "wind_gusts_10m_max": [65], "uv_index_max": [1], "sunrise": ["2026-12-21T08:02"],
                      "sunset": ["2026-12-21T15:27"]},
            "hourly": {"time": [f"2026-12-21T{h:02d}:00" for h in range(24)],
                       "temperature_2m": list(range(24)), "weather_code": [3] * 24,
                       "precipitation_probability": [50] * 24}}
    info = rp.parse_weather(data, datetime(2026, 12, 21, 10), datetime(2026, 12, 21, 13))
    assert info["text"] == "deszcz" and len(info["hours"]) == 6
    assert any("kurtkę" in a for a in info["advice"]) and any("wiatr" in a for a in info["advice"])
    assert any("mróz" in a for a in info["advice"])
    assert "-1…4 °C" in rp.weather_text(info)
    assert "timezone=Europe%2FWarsaw" in rp.weather_url(54.4, 19.8, date(2026, 12, 21))


def test_geocode_mapy_and_nominatim():
    found = rp.geocode("Frombork", {"mapy": "K"}, fake_fetch([]))
    assert found[0]["name"] == "Frombork" and found[0]["lat"] == 54.357
    found = rp.geocode("Frombork", {}, fake_fetch([]))
    assert found[0]["name"] == "Frombork" and "powiat" in found[0]["label"]
    assert rp.geocode("  ", {}, fake_fetch([])) == []


def test_poi_parse_along_route():
    points = [[54.38, 19.82, None], [54.39, 19.82, None], [54.40, 19.82, None]]
    data = {"elements": [
        {"type": "node", "lat": 54.3951, "lon": 19.8205, "tags": {"tourism": "viewpoint", "name": "Widok"}},
        {"type": "way", "center": {"lat": 54.3801, "lon": 19.8201}, "tags": {"amenity": "parking"}},
        {"type": "node", "lat": 54.39, "lon": 19.90, "tags": {"amenity": "shelter"}},  # za daleko
        {"type": "node", "lat": 54.39, "lon": 19.8201, "tags": {"highway": "bus_stop"}}]}
    found = rp.parse_poi(data, points)
    assert [p["kind"] for p in found] == ["parking", "punkt widokowy"]
    assert found[1]["km"] > 1.5 and found[1]["name"] == "Widok"
    assert "around:300" in rp.poi_query(points)


def test_gpx_roundtrip_and_split():
    plan = _plan()
    _route(plan, {"mapy": "K"})
    plan["name"] = "Wieża & bobry"
    text = rp.to_gpx(plan)
    assert "<trkpt" in text and "<wpt" in text and "&amp;" in text and "<ele>" in text
    loaded = rp.from_gpx(text)
    assert loaded["name"] == "Wieża & bobry" or loaded["name"] == "Wieża &amp; bobry"
    assert len(loaded["points"]) == 2 and rp.pending(loaded) == []
    assert rp.summary(loaded)["km"] == pytest.approx(rp.summary(plan)["km"], abs=0.05)
    middle = rp.all_points(loaded)[len(rp.all_points(loaded)) // 2]
    assert rp.split_fixed(loaded, middle[0], middle[1]) == 1
    assert len(loaded["points"]) == 3 and rp.pending(loaded) == []
    loaded["mode"] = "bike_road"
    assert rp.pending(loaded) == []  # zmiana sposobu nie kasuje wczytanego śladu
    with pytest.raises(rp.PlanError):
        rp.from_gpx("<gpx></gpx>")


def test_to_trip_and_compare():
    plan = _plan()
    _route(plan, {"mapy": "K"})
    plan.update(day="2026-08-14", start_time="10:00", name="Bobry")
    trip = rp.to_trip(plan)
    assert trip["planned"] and trip["kind"].startswith("Planowana") and trip["start"].startswith("2026-08-14T10:00")
    assert trip["plan"]["id"] == trip["id"] and trip["km"] > 3 and "cache" not in trip["plan"]
    points = rp.all_points(plan)
    same = rp.compare(points, [[(p[0], p[1]) for p in points]])
    assert same["covered"] == 100 and same["detours"] == 0
    detour = [(p[0], p[1]) for p in points[:3]] + [(55.0, 20.5)] + [(p[0], p[1]) for p in points[3:]]
    other = rp.compare(points, [detour])
    assert other["detours"] == 1 and other["walked_km"] > other["plan_km"]
    assert "zboczenia" in rp.compare_text(other)


def test_pdf_html_and_window_smoke(monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import qt_planner
    plan = _plan()
    _route(plan, {"mapy": "K", "ors": "O"})
    plan.update(day="2026-12-21", start_time="10:00")
    text = qt_planner.plan_html(plan, "Bobry <i>", {"code": 3, "text": "pochmurno", "icon": "☁", "tmin": -1,
                                                    "tmax": 3, "advice": ["mróz"]},
                                [{"km": 1.2, "name": "Wieża", "kind": "wieża widokowa", "off": 40}], "18.0")
    assert "Bobry &lt;i&gt;" in text and "map.png" in text and "Wieża" in text and "mróz" in text
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    saved = []
    dialog = qt_planner.PlannerDialog(plan=plan, on_save=saved.append, version="18.0")
    assert dialog.point_list.count() == 3 and "km" in dialog.stat_labels["km"].text()
    dialog._set_mode("bike_road")
    assert dialog.plan["mode"] == "bike_road" and rp.pending(dialog.plan) == [0, 1]
    dialog._undo()
    assert dialog.plan["mode"] == "foot_hiking" and rp.pending(dialog.plan) == []
    dialog._dirty = False
    dialog.map.close_bridge()
    dialog.close()
    assert app is not None


def test_poi_html_error_falls_back_and_explains():
    plan = _plan()
    rp.set_straight(plan, 0)
    rp.set_straight(plan, 1)
    for number in rp.pending(plan):
        rp.route_segment(plan, number, {}, "mapy", fake_fetch([]))
    calls = []

    def broken(url, data=None, headers=None, timeout=25, method=None):
        calls.append(url)
        if len(calls) == 1:
            return b"<html>database error</html>"
        return json.dumps({"elements": []}).encode()
    assert rp.points_of_interest(plan, fetch=broken) == [] and len(calls) == 2
    with pytest.raises(rp.PlanError, match="przeciążony"):
        rp.points_of_interest(plan, fetch=lambda *a, **k: b"<html>")


def test_planner_help_file_has_key_instructions():
    import qt_planner
    path = qt_planner.help_path()
    text = path.read_text(encoding="utf-8")
    for needle in ("developer.mapy.com", "CREATE NEW PROJECT", "API keys", "account.heigit.org/manage/key",
                   "Klucze serwisów tras", "F1", "Garmin Connect", "intervals.icu/settings",
                   "admin.polaraccesslink.com", "localhost:5000/oauth2_callback"):
        assert needle in text
    assert "POMOC_PLANOWANIE.md" in (Path(__file__).resolve().parents[1] / "build.ps1").read_text(encoding="utf-8")


# --------------------------------------------------------------- 18.0 (druga tura): przebieg, miejsca, pogoda na trasie
def _osm():
    return {"elements": [
        {"type": "node", "lat": A[0], "lon": A[1], "tags": {"place": "town", "name": "Braniewo"}},
        {"type": "node", "lat": 54.3865, "lon": 19.8372, "tags": {"place": "village", "name": "Rudłowo"}},
        {"type": "node", "lat": 54.3955, "lon": 19.8600, "tags": {"place": "hamlet", "name": "Osada"}},
        {"type": "node", "lat": 54.3870, "lon": 19.8380, "tags": {"denotation": "natural_monument", "natural": "tree"}},
        {"type": "way", "center": {"lat": 54.3902, "lon": 19.8505},
         "tags": {"railway": "station", "heritage": "4", "name": "Stara stacja"}},
        {"type": "node", "lat": 54.3998, "lon": 19.8695, "tags": {"historic": "castle", "tourism": "attraction",
                                                                  "name": "Zamek", "wikidata": "Q1"}},
        {"type": "node", "lat": 54.3999, "lon": 19.8698, "tags": {"amenity": "parking"}},
        {"type": "node", "lat": 54.3990, "lon": 19.8690, "tags": {"historic": "memorial"}},  # bezimienny — pomijamy
        {"type": "node", "lat": 54.3997, "lon": 19.8697, "tags": {"historic": "castle", "name": "ZAMEK"}}]}


def test_poi_kinds_groups_and_best_kind():
    assert rp._poi_kind({"historic": "castle", "tourism": "attraction"})[0] == "zamek / pałac / dwór"
    assert rp._poi_kind({"railway": "station", "heritage": "2"})[0] == "zabytkowa stacja kolejowa"
    assert rp._poi_kind({"railway": "station"}) is None
    assert rp._poi_kind({"historic": "city_gate"})[0] == "brama / wieża / mury"
    assert rp._poi_kind({"amenity": "parking"})[2] == "usługi"
    query = rp.poi_query([[A[0], A[1], None], [B[0], B[1], None]])
    assert "around:1000" in query and "around:300" in query and '"place"' in query


def test_explore_one_query_fallback_and_cache():
    plan = _plan()
    _route(plan, {"mapy": "K"})
    calls = []

    def fetch(url, data=None, headers=None, timeout=25, method=None):
        calls.append(url)
        if len(calls) == 1:
            return json.dumps({"elements": [], "remark": "runtime error: open64 failed"}).encode()
        return json.dumps(_osm()).encode()
    found = rp.explore(plan, fetch=fetch)
    assert len(calls) == 2 and calls[0] == calls[1]  # ponowienie głównego serwera
    names = [p["name"] for p in found["pois"]]
    assert "Zamek" in names and "Stara stacja" in names and "pomnik przyrody" in names
    assert "zabytek" not in names and "ZAMEK" not in names
    assert {p["name"] for p in found["places"]} >= {"Braniewo", "Rudłowo"}


def test_itinerary_two_levels_and_text():
    plan = _plan()
    _route(plan, {"mapy": "K"})
    plan.update(day="2026-12-21", start_time="10:00")
    places = []
    pois = rp.parse_poi(_osm(), rp.all_points(plan), places=places)
    stops = rp.itinerary(plan, places, pois)
    assert stops[0]["name"] == "Braniewo" and stops[0]["what"] == "start" and stops[-1]["what"] == "meta"
    assert stops[0]["time"].strftime("%H:%M") == "10:00"
    assert all(s["main"] for s in stops)
    assert len(stops[0]["top"]) <= 3
    short = rp.itinerary_text(stops)
    full = rp.itinerary_text(stops, details=True)
    assert "Braniewo" in short and "Zamek" in short and "parking" not in full
    assert "Rudłowo" in full and len(full) >= len(short)


def test_climbs_and_ors_turns():
    prof = [(0, 10), (0.5, 40), (1.0, 70), (1.2, 60), (1.5, 100), (2.0, 50), (2.5, 55)]
    found = rp.climbs(prof)
    assert found and found[0]["up"] == 90 and found[0]["km_from"] == 0
    plan = _plan()
    plan["segments"] = [{"m": 1000, "steps": [{"m": 200, "text": "Skręć w lewo w ul. Morską"}]},
                        {"m": 500, "steps": [{"m": 100, "text": "Skręć w prawo"}]}]
    assert [s["km"] for s in rp.turn_steps(plan)] == [0.2, 1.1]


def test_wind_relation_and_route_weather():
    assert rp.wind_relation(0, 0) == "twarz" and rp.wind_relation(180, 0) == "plecy"
    assert rp.wind_relation(90, 0) == "bok"
    assert 80 < rp.bearing(54.0, 19.0, 54.0, 19.1) < 100
    plan = _plan()
    _route(plan, {"mapy": "K"})
    day = date.today().isoformat()
    plan.update(day=day, start_time="10:00")
    samples = rp.weather_samples(plan, count=3)
    assert len(samples) == 3 and samples[0]["km"] == 0

    def fetch(url, data=None, headers=None, timeout=25, method=None):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        count = len(query["latitude"][0].split(","))
        hours = [f"{day}T{h:02d}:00" for h in range(24)]
        return json.dumps([{"hourly": {"time": hours, "temperature_2m": [5] * 24, "precipitation_probability": [30] * 24,
                                       "precipitation": [0.2] * 24, "weather_code": [3] * 24,
                                       "wind_speed_10m": [20] * 24, "wind_direction_10m": [45] * 24,
                                       "wind_gusts_10m": [35] * 24}} for _ in range(count)]).encode()
    result = rp.route_weather(plan, fetch=fetch, count=3)
    assert len(result["points"]) == 3 and result["points"][0]["time"] == "10:00"
    assert result["lines"] and sum(result["share"].values()) in (99, 100, 101)
    assert result["points"][0]["rel"] == "twarz"  # idziemy na północny wschód, wiatr z północnego wschodu
    assert "w twarz" in rp.route_weather_text(result)


def test_ors_steps_saved_on_segment():
    plan = _plan()

    def fetch(url, data=None, headers=None, timeout=25, method=None):
        body = json.loads(data)
        assert body["instructions"] is True
        (lo1, la1), (lo2, la2) = body["coordinates"]
        coords = [[lo1, la1, 5.0], [(lo1 + lo2) / 2, (la1 + la2) / 2, 25.0], [lo2, la2, 15.0]]
        return json.dumps({"features": [{"geometry": {"coordinates": coords}, "properties": {
            "segments": [{"steps": [{"type": 11, "instruction": "Start", "way_points": [0, 0]},
                                    {"type": 0, "instruction": "Skręć w lewo", "way_points": [1, 2]},
                                    {"type": 10, "instruction": "Cel", "way_points": [2, 2]}]}]}}]}).encode()
    for number in rp.pending(plan):
        rp.route_segment(plan, number, {"ors": "O"}, "ors", fetch)
    steps = rp.turn_steps(plan)
    assert [s["text"] for s in steps] == ["Skręć w lewo", "Skręć w lewo"] and steps[0]["km"] > 0


def test_pdf_checklist_and_window_tabs(monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import qt_planner
    plan = _plan()
    _route(plan, {"mapy": "K"})
    plan.update(day="2026-12-21", start_time="10:00")
    places = []
    pois = rp.parse_poi(_osm(), rp.all_points(plan), places=places)
    stops = rp.itinerary(plan, places, pois)
    wx = {"points": [{"km": 0.0, "time": "10:00", "icon": "☁", "text": "pochmurno", "temp": 4, "rain_prob": 20,
                      "wind": 18, "rel": "twarz"}], "lines": [], "share": {"twarz": 100}}
    short = qt_planner.plan_html(plan, "Plan", {"code": 3, "text": "pochmurno", "icon": "☁", "advice": []}, pois,
                                 "18.0", stops, False, wx)
    full = qt_planner.plan_html(plan, "Plan", None, pois, "18.0", stops, True, wx)
    assert "do odhaczania" in short and "☐" in short and "Zamek" in short and "Rudłowo" not in short
    assert "Rudłowo" in full and "Pogoda na trasie" in short and "wiatr w twarz" in short
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    dialog = qt_planner.PlannerDialog(plan=plan, version="18.0")
    dialog._finished("poi", {"pois": pois, "places": places})
    assert dialog.route_tree.topLevelItemCount() == len(stops) and "(" in dialog.tabs.tabText(2)
    assert all(p["group"] == "zobacz" for p in dialog.shown_pois)
    dialog.services_box.setChecked(True)
    assert any(p["group"] == "usługi" for p in dialog.shown_pois)
    dialog.details_box.setChecked(True)
    before = len(dialog.plan["points"])
    castle = next(p for p in pois if p["name"] == "Zamek")
    dialog._add_poi(-1, castle)
    assert len(dialog.plan["points"]) == before + 1 and any(p.get("name") == "Zamek" for p in dialog.plan["points"])
    dialog._finished("weather", ({"code": 3, "text": "", "icon": "", "hours": [], "advice": []}, wx))
    dialog._set_wx("wind")
    assert dialog.wx_btn.isChecked() and "w twarz" in dialog.status.text()
    dialog._dirty = False
    dialog.map.close_bridge()
    dialog.close()
    assert app is not None


def test_points_get_names_not_coordinates(monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import qt_planner
    assert rp.auto_name("Elbląg", "Bażantarnia") == "Bażantarnia, Elbląg"
    assert rp.auto_name("Elbląg", "") == "Elbląg" and rp.auto_name("", "Dąb Bartek") == "Dąb Bartek"
    assert rp.auto_name("Frombork", "Wzgórze Katedralne we Fromborku") == "Wzgórze Katedralne we Fromborku"
    plan = _plan()
    assert [rp.point_label(p, i, 3) for i, p in enumerate(plan["points"])] == ["Start", "Punkt 1", "Meta"]
    plan["points"][1]["name"] = "Wieża"
    gpx = rp.to_gpx(plan, "x")
    assert "<name>Start</name>" in gpx and "<name>Wieża</name>" in gpx and "54.38300," not in gpx

    class Finder:
        cache = {}

        def town(self, lat, lon):
            return "Braniewo"

        def spot(self, lat, lon, osm=True):
            assert osm is False
            return ""

        def save(self):
            pass
    monkeypatch.setattr(rp, "point_place", lambda lat, lon, town="": (town, "Park Miejski" if lat < 54.385 else ""))
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {})
    plan["points"][1]["name"] = ""
    _route(plan, {"mapy": "K"})
    import place_names
    monkeypatch.setattr(place_names, "PlaceFinder", lambda *a, **k: Finder())
    monkeypatch.setattr(qt_planner.PlannerDialog, "_ask_keys", lambda self, message: None)
    dialog = qt_planner.PlannerDialog(plan=plan, version="18.0")
    for _ in range(100):
        if not dialog._naming:
            break
        loop = QEventLoop()
        QTimer.singleShot(20, loop.quit)
        loop.exec()
    names = [p.get("name") for p in dialog.plan["points"]]
    assert names[0] == "Park Miejski, Braniewo" and names[1] == "Braniewo"
    texts = [dialog.point_list.item(i).text() for i in range(dialog.point_list.count())]
    assert not any("54.3" in t for t in texts)
    dialog.plan["points"][0]["auto_name"] = True
    dialog._finder = False
    dialog._map_move(0, 54.3831, 19.8241)
    assert dialog.plan["points"][0]["name"] == ""  # nazwa automatyczna znika przy przesunięciu
    dialog._dirty = False
    dialog.map.close_bridge()
    dialog.close()
    assert app is not None


def test_point_name_from_nominatim():
    lat, lon = 50.98757, 20.65004
    calls = []

    def fetch(url, data=None, headers=None, timeout=25, method=None):
        calls.append(url)
        if "layer=natural" in url:
            return json.dumps({"name": "Dąb Bartek", "category": "natural", "type": "tree",
                               "lat": str(lat), "lon": str(lon)}).encode()
        raise AssertionError(url)
    assert rp.point_name(lat, lon, "Zagnańsk", fetch) == "Dąb Bartek" and len(calls) == 1
    assert "nominatim.openstreetmap.org/reverse" in calls[0] and "zoom=18" in calls[0]
    assert rp.parse_reverse_poi({"name": "Bartek", "category": "natural", "type": "tree", "lat": str(lat),
                                 "lon": str(lon)}, lat, lon) == "pomnik przyrody Bartek"
    assert rp.parse_reverse_poi({"name": "Żabka", "category": "shop", "type": "convenience"}, lat, lon) == ""
    assert rp.parse_reverse_poi({"name": "Kościół św. Wojciecha", "category": "amenity", "type": "place_of_worship",
                                 "lat": str(lat), "lon": str(lon + 0.01)}, lat, lon) == ""  # za daleko

    def fetch2(url, data=None, headers=None, timeout=25, method=None):
        if "layer=natural" in url:
            return json.dumps({"error": "Unable to geocode"}).encode()
        return json.dumps({"name": "Bażantarnia", "category": "place", "type": "suburb",
                           "addresstype": "suburb", "address": {"suburb": "Bażantarnia", "city": "Elbląg"}}).encode()
    assert rp.point_place(54.177, 19.446, "Dębice", fetch2) == ("Elbląg", "Bażantarnia")
    assert rp.auto_name("Elbląg", "Bażantarnia") == "Bażantarnia, Elbląg"
    assert rp.parse_reverse_area({"name": "UTC+01:00", "category": "boundary", "type": "timezone"}) == ""
    assert rp.parse_reverse_area({"name": "Centrum", "category": "place", "addresstype": "suburb"}) == ""
    assert rp.parse_reverse_area({"name": "Malbork", "category": "place", "addresstype": "town"}, "Malbork") == ""


def test_trains_link_energy():
    points = [[A[0], A[1], None], [C[0], C[1], None]]
    data = {"elements": [
        {"type": "node", "lat": A[0] + 0.002, "lon": A[1], "tags": {"railway": "station", "name": "Braniewo"}},
        {"type": "node", "lat": C[0] + 0.01, "lon": C[1], "tags": {"railway": "halt", "name": "Frombork"}},
        {"type": "node", "lat": B[0], "lon": B[1], "tags": {"railway": "station", "station": "subway", "name": "Metro"}},
        {"type": "node", "lat": B[0], "lon": B[1], "tags": {"railway": "halt", "disused": "yes", "name": "Stara"}}]}
    stations = []
    rp.parse_poi(data, points, stations=stations)
    assert [s["name"] for s in stations] == ["Braniewo", "Frombork"]
    text = rp.train_text(stations)
    assert "start: stacja Braniewo" in text and "meta: stacja Frombork" in text and "kursują" in text
    assert "meta" not in rp.train_text(stations, loop=True)
    assert '"railway"~"^(station|halt)$"' in rp.poi_query(points)
    plan = _plan("bike_road")
    link = rp.mapy_link(plan)
    assert link.startswith("https://mapy.com/fnc/v1/route?") and "routeType=bike_road" in link
    assert f"start={A[1]:.6f},{A[0]:.6f}" in link and "waypoints=" in link
    e = rp.energy({"hours": 2.0, "up": 100}, "foot_hiking")
    assert e["woman"] == 850 and e["man"] == 1050 and e["bars"] == (3.5, 4.0)
    text = rp.energy_text({"hours": 2.0, "up": 100, "km": 8}, "foot_hiking", 30)
    assert "850 kcal (kobieta)" in text and "Upał" in text and "Snickers" not in text


def test_best_start_reverses_loop_for_tailwind_at_the_end():
    day = "2026-06-15"  # stały letni dzień: zimą słońce wschodzi po 8 i wczesne wyjście nie jest możliwe
    plan = rp.new_plan("bike_road")
    for lat, lon in ((54.38, 19.82), (54.42, 19.82), (54.40, 19.88), (54.3801, 19.8201)):
        rp.add_point(plan, lat, lon)
    for number in rp.pending(plan):
        rp.set_straight(plan, number)
    for number in rp.pending(plan):
        rp.route_segment(plan, number, {}, "mapy", fake_fetch([]))
    plan.update(day=day, start_time="09:00")
    summ = rp.summary(plan)
    samples = rp.weather_samples(plan, summ, count=6)

    def result(direction, speed=25, rain_from=None):
        hours = [f"{day}T{h:02d}:00" for h in range(24)]
        rain = [90 if rain_from is not None and h >= rain_from else 0 for h in range(24)]
        items = [{"hourly": {"time": hours, "temperature_2m": [10] * 24, "precipitation_probability": rain,
                             "precipitation": [r / 30 for r in rain], "weather_code": [1] * 24,
                             "wind_speed_10m": [speed] * 24, "wind_direction_10m": [direction] * 24,
                             "wind_gusts_10m": [30] * 24}} for _ in samples]
        return rp.parse_route_weather(items, samples, rp.all_points(plan))
    from datetime import datetime
    early = datetime.fromisoformat(f"{day}T06:00")
    advice = rp.best_start(plan, result(300), summ, now=early)
    assert advice["better"] and advice["reverse"] and advice["start"].hour == 9
    text = rp.best_start_text(advice)
    assert "przejedź pętlę" in text and "z wiatrem na powrót" in text and text.count("wiatr") == 2
    assert not rp.best_start(plan, result(300, speed=5), summ, now=early)["better"]  # słaby wiatr — wszystko jedno
    rainy = rp.best_start(plan, result(0, speed=5, rain_from=9), summ, now=early)
    assert rainy["better"] and rainy["start"].hour < 9 and "mniej deszczu" in rainy["reasons"] and not rainy["reverse"]
    late = rp.best_start(plan, result(0, speed=5, rain_from=9), summ, now=datetime.fromisoformat(f"{day}T08:55"))
    assert not late["better"] or late["start"] >= datetime.fromisoformat(f"{day}T09:00")  # bez godzin z przeszłości


def test_best_start_never_promises_daylight_after_sunset():
    from datetime import datetime
    plan = _plan("bike_road")
    _route(plan, {"mapy": "K"})
    day = "2026-12-20"
    plan.update(day=day, start_time="18:00")
    summ = rp.summary(plan)
    samples = rp.weather_samples(plan, summ, count=3)
    hours = [f"{day}T{h:02d}:00" for h in range(24)]
    items = [{"hourly": {"time": hours, "temperature_2m": [3] * 24, "precipitation_probability": [0] * 24,
                         "precipitation": [0] * 24, "weather_code": [1] * 24, "wind_speed_10m": [5] * 24,
                         "wind_direction_10m": [0] * 24, "wind_gusts_10m": [8] * 24}} for _ in samples]
    result = rp.parse_route_weather(items, samples, rp.all_points(plan))
    advice = rp.best_start(plan, result, summ, now=datetime.fromisoformat(f"{day}T16:30"))
    text = rp.best_start_text(advice)
    assert not advice["better"] and "nie zdążysz przed zmrokiem" in text and "powrót przed zmrokiem" not in text
    plan["start_time"] = "09:00"  # godzina już minęła, a do zachodu za mało czasu
    text = rp.best_start_text(rp.best_start(plan, result, rp.summary(plan), now=datetime.fromisoformat(f"{day}T16:30")))
    assert "już minęła" in text and "nie zdążysz" in text and "dobre" not in text
    plan["start_time"] = "09:00"
    morning = rp.best_start(plan, result, rp.summary(plan), now=datetime.fromisoformat(f"{day}T08:00"))
    assert not morning["better"] and "dobre" in rp.best_start_text(morning)


def test_click_adds_between_start_and_finish(monkeypatch):
    import qt_planner
    plan = rp.new_plan()
    rp.add_point(plan, 54.15, 19.40, name="Elbląg")
    rp.add_point(plan, 54.36, 19.68, name="Frombork")
    assert rp.insert_between(plan, 54.25, 19.55) == 1 and plan["points"][-1]["name"] == "Frombork"
    assert rp.move_in_list(plan, 1, 1) == 2 and plan["points"][1]["name"] == "Frombork"
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    monkeypatch.setattr(qt_planner.PlannerDialog, "_ask_keys", lambda self, message: None)
    monkeypatch.setattr(qt_planner.PlannerDialog, "_route_pending", lambda self: None)
    plan = rp.new_plan()
    rp.add_point(plan, 54.15, 19.40, name="Elbląg", straight_line=True)
    rp.add_point(plan, 54.36, 19.68, name="Frombork")
    dialog = qt_planner.PlannerDialog(plan=plan)
    dialog._map_click(54.30, 19.60)
    names = [p["name"] for p in dialog.plan["points"]]
    assert len(names) == 3 and names[-1] == "Frombork"
    dialog.point_list.setCurrentRow(1)
    dialog._shift(dialog.point_list.currentRow(), 1)
    assert dialog.point_list.currentRow() == 2
    dialog._shift(dialog.point_list.currentRow(), -1)
    dialog._shift(dialog.point_list.currentRow(), -1)
    assert dialog.point_list.currentRow() == 0
    dialog._shift(1, 1)
    dialog._set_add_between(False)
    dialog._map_click(54.40, 19.70)
    assert dialog.plan["points"][-1]["lat"] == 54.4
    assert not dialog.more_box.isVisibleTo(dialog)
    dialog.more_btn.setChecked(True)
    assert dialog.more_box.isVisibleTo(dialog) and dialog.main_split.count() == 2
    dialog._dirty = False
    dialog.map.close_bridge()
    app.processEvents()


def test_click_beside_loaded_gpx_keeps_track(monkeypatch):
    import qt_planner
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    monkeypatch.setattr(qt_planner.PlannerDialog, "_route_pending", lambda self: None)
    plan = rp.new_plan()
    rp.add_point(plan, 54.15, 19.40)
    rp.add_point(plan, 54.36, 19.68)
    plan["segments"] = [{"key": "g", "engine": "gpx", "m": 30000,
                         "points": [[54.15, 19.40, 0], [54.25, 19.50, 0], [54.36, 19.68, 0]]}]
    dialog = qt_planner.PlannerDialog(plan=plan)
    dialog._map_click(54.30, 19.60)
    assert len(dialog.plan["points"]) == 2 and dialog.plan["segments"][0]["engine"] == "gpx"
    assert "Wczytany ślad" in dialog.status.text()
    dialog._dirty = False
    dialog.map.close_bridge()
    app.processEvents()


def test_point_added_while_routing_gets_routed(monkeypatch):
    import qt_planner
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {"mapy": "K"})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    jobs = []
    monkeypatch.setattr(qt_planner.PlannerDialog, "_run", lambda self, name, work: jobs.append((name, work)))

    def fake(plan, number, keys, engine="mapy", fetch=None):
        a, b = plan["points"][number], plan["points"][number + 1]
        segment = plan["segments"][number]
        segment.update(points=[[a["lat"], a["lon"], 0], [b["lat"], b["lon"], 0]], engine="mapy", surfaces=[],
                       m=1000, steps=[])
        return segment
    monkeypatch.setattr(rp, "route_segment", fake)
    dialog = qt_planner.PlannerDialog(plan=rp.new_plan())
    dialog._map_click(54.15, 19.40)
    dialog._map_click(54.36, 19.68)
    assert len(jobs) == 1  # liczy się start → meta
    dialog._map_click(54.30, 19.60)  # punkt po drodze w trakcie liczenia
    assert len(jobs) == 1 and dialog._routing
    name, work = jobs.pop()
    dialog._finished(name, work())  # stary wynik nie trafia do nowych odcinków, za to rusza nowe liczenie
    assert len(jobs) == 1
    name, work = jobs.pop()
    dialog._finished(name, work())
    assert not rp.pending(dialog.plan) and len(dialog.plan["segments"]) == 2
    assert dialog.plan["segments"][1]["points"][-1][:2] == [54.36, 19.68]
    dialog._dirty = False
    dialog.map.close_bridge()
    app.processEvents()


def test_new_route_and_home_button(monkeypatch):
    import qt_planner
    from PySide6.QtWidgets import QApplication, QPushButton
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    monkeypatch.setattr(qt_planner.PlannerDialog, "_route_pending", lambda self: None)
    plan = rp.new_plan("bike_road")
    rp.add_point(plan, 54.15, 19.40, straight_line=True)
    rp.add_point(plan, 54.36, 19.68)
    dialog = qt_planner.PlannerDialog(plan=plan)
    texts = [b.text() for b in dialog.findChildren(QPushButton)]
    assert "← Ekran główny" in texts and "+ Nowa trasa" in texts
    dialog._new_route()  # bez zmian = bez pytania
    assert dialog.plan["points"] == [] and dialog.plan["mode"] == "bike_road" and dialog.point_list.count() == 0
    dialog.map.close_bridge()
    app.processEvents()


def test_failed_segment_marked_and_new_point_still_routed(monkeypatch):
    import qt_planner
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(qt_planner, "load_keys", lambda: {"mapy": "K"})
    monkeypatch.setattr(qt_planner.PlannerDialog, "_name_points", lambda self: None)
    jobs = []
    monkeypatch.setattr(qt_planner.PlannerDialog, "_run", lambda self, name, work: jobs.append((name, work)))
    bad = {"lat": 54.36}

    def fake(plan, number, keys, engine="mapy", fetch=None):
        a, b = plan["points"][number], plan["points"][number + 1]
        if b["lat"] == bad["lat"] and len(plan["points"]) == 2:
            raise rp.PlanError("Limit zapytań Mapy.com")
        segment = plan["segments"][number]
        segment.update(points=[[a["lat"], a["lon"], 0], [b["lat"], b["lon"], 0]], engine="mapy", surfaces=[],
                       m=1000, steps=[])
        return segment
    monkeypatch.setattr(rp, "route_segment", fake)
    dialog = qt_planner.PlannerDialog(plan=rp.new_plan())
    dialog._map_click(54.15, 19.40)
    dialog._map_click(54.36, 19.68)
    dialog._map_click(54.30, 19.60)  # w trakcie liczenia
    name, work = jobs.pop()
    dialog._finished(name, work())  # start → meta: błąd; nowe odcinki liczą się dalej
    assert len(jobs) == 1
    name, work = jobs.pop()
    dialog._finished(name, work())
    assert not rp.pending(dialog.plan)
    dialog.plan["points"].append({"lat": 54.5, "lon": 19.9, "name": "", "straight": False})
    bad["lat"] = 54.5
    jobs.clear()
    rp.pending(dialog.plan)
    dialog._failed[dialog.plan["segments"][-1]["key"]] = "Limit"
    dialog._fill_points()
    assert "nie wyznaczono" in dialog.point_list.item(2).text()
    dialog._dirty = False
    dialog.map.close_bridge()
    app.processEvents()
