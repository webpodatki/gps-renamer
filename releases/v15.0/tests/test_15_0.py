# SPDX-License-Identifier: GPL-3.0-or-later
"""15.0: propozycje terenowe, obiekty terenowe, GeoPackage, raport PDF."""
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import geopackage  # noqa: E402
import terrain  # noqa: E402
from object_list import ObjectList, apply_object_list, object_type, terrain_label  # noqa: E402
from report_pdf import build_html, completeness  # noqa: E402

LAT, LON = 54.18176, 19.45489
SQUARE = {"type": "Polygon", "coordinates": [[[LON - .001, LAT - .001], [LON + .001, LAT - .001],
                                                [LON + .001, LAT + .001], [LON - .001, LAT + .001],
                                                [LON - .001, LAT - .001]]]}


# ------------------------------------------------------------------ działka
def test_parse_uldk_and_candidate_city():
    parcel = terrain.parse_uldk("0\n286101_1.0012.45/3|warmińsko-mazurskie|Elbląg|Elbląg|0012|45/3\n")
    assert parcel["parcel"] == "45/3"
    parts, hint = terrain.parcel_candidate(parcel)
    assert parts == ("Elbląg", "obr. 12", "dz. 45/3")
    assert "286101_1.0012.45/3" in hint


def test_parcel_village_obreb_is_place():
    parcel = terrain.parse_uldk("0\n280402_2.0005.17|warmińsko-mazurskie|elbląski|Elbląg (gmina wiejska)|Nowina|17")
    parts, _ = terrain.parcel_candidate(parcel)
    assert parts == ("Nowina", "", "dz. 17")


def test_parse_uldk_no_result():
    assert terrain.parse_uldk("-1 brak wyników") is None
    assert terrain.parse_uldk("") is None


# ------------------------------------------------------------------ las
def test_forest_range_and_subarea():
    ranges = {"features": [{"geometry": SQUARE, "properties": {
        "forest_range_name": "Bażyny", "adress_forest": "15-01-2-09-      -    -"}}]}
    forest = terrain.parse_forest_range(ranges, LAT, LON)
    assert forest["name"] == "Bażyny" and forest["rdlp"] == "15"
    subareas = {"features": [{"geometry": SQUARE, "properties": {
        "adr_for": "15-01-2-09-93C   -n   -00", "nazwa": "BDL_15_01_CHOCZEWO_2026"}}]}
    sub = terrain.parse_subarea(subareas, LAT, LON)
    assert sub == {"division": "93C", "subarea": "n", "district": "Choczewo"}
    parts, hint = terrain.forest_candidate(forest, sub, "Elbląg")
    assert parts == ("Elbląg", "leśn. Bażyny", "oddz. 93C")
    assert "Nadl. Choczewo" in hint and "wydz. n" in hint


def test_point_outside_polygon():
    assert not terrain.point_in_geometry(LAT + 0.01, LON, SQUARE)


# ------------------------------------------------------------------ całość z podmienionym internetem
def test_lookup_all_sources_offline_fake():
    def fake(url, data=None):
        if "uldk" in url:
            return "0\n286101_1.0012.45/3|warmińsko-mazurskie|Elbląg|Elbląg|0012|45/3"
        if "lesnictwa" in url:
            return json.dumps({"features": [{"geometry": SQUARE, "properties": {
                "forest_range_name": "Bażyny", "adress_forest": "15-01-2-09-      -    -"}}]})
        if "RDLP_Gdansk" in url:
            return json.dumps({"features": [{"geometry": SQUARE, "properties": {
                "adr_for": "15-01-2-09-93C   -n   -00", "nazwa": "BDL_15_01_ELBLAG_2026"}}]})
        if "overpass" in url:
            return json.dumps({"elements": [{"tags": {"name": "Lasy Komunalne Bażantarnia", "landuse": "forest"}},
                                            {"tags": {"name": "Elbląg", "boundary": "administrative"}}]})
        raise AssertionError(url)
    found, errors = terrain.lookup(LAT, LON, fetch=fake)
    assert not errors
    kinds = [kind for kind, _, _ in found]
    assert kinds == ["parcel", "forest", "area"]
    assert found[2][1] == ("Elbląg", "Lasy Komunalne Bażantarnia", "")


def test_lookup_survives_network_errors():
    def broken(url, data=None):
        raise OSError("brak sieci")
    found, errors = terrain.lookup(LAT, LON, fetch=broken)
    assert found == [] and len(errors) == 3


def test_uldk_url_in_pl1992():
    url = terrain.uldk_url(LAT, LON)
    assert "GetParcelByXY" in url and "xy=" in url
    x, y = map(float, url.split("xy=")[1].split("&")[0].split(","))
    assert 400000 < x < 700000 and 600000 < y < 800000


# ------------------------------------------------------------------ obiekty terenowe na liście
def _csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(rows)


def test_terrain_objects_on_list(tmp_path):
    path = tmp_path / "lista.csv"
    _csv(path, [["ID", "Typ", "Miejscowość", "Ulica", "Numer", "lat", "lon"],
                ["4127", "budynek", "Elbląg", "Królewiecka", "160", "54.1830", "19.4500"],
                ["S-123", "słup", "", "", "", str(LAT), str(LON)],
                ["7", "szafka", "Elbląg", "", "", str(LAT + .0002), str(LON)],
                ["8", "budynek", "Elbląg", "Królewiecka", "", "54.1", "19.4"]])
    objects = ObjectList.from_table(path)
    labels = [entry["street"] for entry in objects.entries]
    assert labels == ["Królewiecka", "słup S-123", "szafka 7"]
    assert objects.skipped == 1  # budynek bez numeru — jak dotąd pomijany
    assert objects.match("", "słup S-123", "")["id"] == "S-123"
    source = {"candidates": [{"city": "Elbląg", "street": "Okrężna", "number": "1", "distance_m": 300}]}
    _, candidates = apply_object_list(source, objects, (LAT, LON), None, None)
    terrain_items = [item for item in candidates if item.get("typ")]
    assert [(item["city"], item["street"]) for item in terrain_items] == [("Elbląg", "słup S-123"),
                                                                           ("Elbląg", "szafka 7")]


def test_object_type_names():
    assert object_type("SŁUP") == "słup" and object_type("budynek") == ""
    assert terrain_label("słup", "słup 5") == "słup 5"


# ------------------------------------------------------------------ GeoPackage
def test_geopackage_roundtrip(tmp_path):
    path = geopackage.write(tmp_path / "wynik.gpkg",
                            [{"lat": LAT, "lon": LON, "nazwa": "a.jpg", "sciezka": "C:/x/a.jpg", "kierunek": 72.0,
                              "stan": "zapisane", "miejscowosc": "Elbląg"}, {"lat": None, "lon": None, "nazwa": "b"}],
                            [{"lat": LAT, "lon": LON, "fid_obiektu": "S-123", "typ": "słup", "stan": "udokumentowany",
                              "liczba_zdjec": 1}])
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA application_id").fetchone()[0] == 1196444487
        assert db.execute("SELECT COUNT(*) FROM zdjecia").fetchone()[0] == 1
        assert {r[0] for r in db.execute("SELECT f_table_name FROM layer_styles")} == {"zdjecia", "obiekty"}
        assert "ExternalResource" in db.execute("SELECT styleQML FROM layer_styles WHERE f_table_name='zdjecia'"
                                                ).fetchone()[0]
        srs = db.execute("SELECT srs_id FROM gpkg_geometry_columns").fetchall()
        assert srs == [(2180,), (2180,)]
    headers, rows = geopackage.read_table(path)
    assert headers[-2:] == ["lat", "lon"]
    assert abs(rows[0][-2] - LAT) < 1e-6 and abs(rows[0][-1] - LON) < 1e-6
    # lista obiektów wczytana prosto z GeoPackage
    objects = ObjectList.from_table(path)
    assert objects.entries[0]["street"] == "słup S-123" and objects.entries[0]["type"] == "słup"


def test_geopackage_polygon_center():
    import struct
    ring = [(0, 0), (10, 0), (10, 20), (0, 20), (0, 0)]
    wkb = struct.pack("<BII", 1, 3, 1) + struct.pack("<I", len(ring)) + b"".join(struct.pack("<dd", *p) for p in ring)
    blob = b"GP" + bytes([0, 1]) + struct.pack("<i", 2180) + wkb
    assert geopackage.blob_center(blob) == (5, 10, 2180)


# ------------------------------------------------------------------ kontrola kompletności / PDF
def test_completeness_and_html():
    objects = [{"fid_obiektu": "1", "stan": "brak zdjęcia", "liczba_zdjec": 0, "ulica": "A", "numer": "1"},
               {"fid_obiektu": "2", "stan": "udokumentowany", "liczba_zdjec": 1, "ulica": "A", "numer": "2"},
               {"fid_obiektu": "3", "stan": "udokumentowany", "liczba_zdjec": 3, "ulica": "A", "numer": "3"}]
    photos = [{"nazwa": "x.jpg", "lat": None, "fid_obiektu": "2", "stan": "zapisane"},
              {"nazwa": "y.jpg", "lat": 1, "fid_obiektu": "", "stan": "zapisane"}]
    check = completeness(photos, objects)
    assert [len(check[k]) for k in ("missing", "few", "no_gps", "off_list")] == [1, 1, 1, 1]
    assert check["percent"] == 67
    text = build_html(folder="C:/zdjecia", photos=photos, objects=objects, list_name="Lista", version="15.0")
    assert "Obiekty bez zdjęcia: 1" in text and "2 z 3" in text
