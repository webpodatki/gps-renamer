# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Mapa kierunków zdjęć (GPS Renamer, od wersji 12.0).

Tworzy samodzielny plik HTML z mapą OpenStreetMap (Leaflet) i otwiera go w przeglądarce:
pinezka zdjęcia, klin pola widzenia w kierunku zdjęcia, propozycje adresów z oznaczeniami.
Nie wymaga dodatkowych bibliotek w programie; do podkładu potrzebny jest internet.
"""

import html
import json
import math
from pathlib import Path

from countries import HOME_COUNTRY, country_at, default_borders_path
from web_map import leaflet_head

CONE_HALF_ANGLE = 35.0   # ta sama tolerancja co w photo_direction.view_tolerance dla dalszych budynków
CONE_LENGTH_M = 45.0
# 12.7: przybliżenie mapy do podświetlonych zdjęć — promień widoku i zasięg uwzględnianych propozycji (Rafał: ok. 40 m)
FOCUS_RADIUS_M = 40
FOCUS_NEAR_M = 60
# 12.3: wspólna paleta zdjęć — ta sama na mapie wyboru adresu i na kolorowym pasku przy zdjęciu w programie.
PHOTO_PALETTE = ['#1f6feb', '#d1242f', '#1a7f37', '#bf8700', '#8250df', '#e16f24', '#0a8fa8', '#cf3f9c',
                 '#5a6b00', '#6e4c2f']


def photo_color(index):
    """Kolor zdjęcia według jego miejsca w grupie (stały, niezależny od zaznaczenia)."""
    return PHOTO_PALETTE[index % len(PHOTO_PALETTE)]


def destination(lat, lon, bearing_deg, meters):
    r = 6371000.0
    b = math.radians(bearing_deg)
    p1, l1 = math.radians(lat), math.radians(lon)
    d = meters / r
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(b))
    l2 = l1 + math.atan2(math.sin(b) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), math.degrees(l2)


def cone(lat, lon, direction, half_angle=CONE_HALF_ANGLE, length=CONE_LENGTH_M):
    points = [(lat, lon)]
    steps = 12
    for i in range(steps + 1):
        points.append(destination(lat, lon, direction - half_angle + 2 * half_angle * i / steps, length))
    points.append((lat, lon))
    return [[round(a, 7), round(b, 7)] for a, b in points]


def _foreign(lat, lon):
    try:
        return country_at(lat, lon, default_borders_path()) not in ("", HOME_COUNTRY)
    except Exception:
        return False


def build_html(photos, title="GPS Renamer — wybór adresu i kierunki zdjęć", bridge_url="", buildings=None,
               compact=False):
    """photos: lista słowników {name, time, lat, lon, direction (lub None), candidates: [...]}
    12.3: bridge_url — adres programu dla „Użyj adresu w tym miejscu”; buildings — budynki z listy obiektów
    [{lat, lon, label, id, state}] w kolorach stanu."""
    features = []
    for photo in photos:
        item = {"name": photo["name"], "time": photo.get("time", ""), "lat": photo["lat"], "lon": photo["lon"],
                "direction": photo.get("direction"), "cone": None, "candidates": [], "color": photo.get("color")}
        if photo.get("direction") is not None:
            item["cone"] = cone(photo["lat"], photo["lon"], photo["direction"])
        for c in photo.get("candidates", []):
            if c.get("lat") is None or c.get("lon") is None:
                continue
            label = " ".join(str(c.get(k) or "") for k in ("street", "number")).strip()
            if c.get("fid"):
                label += f" · fid {c['fid']}"  # 14.0: fid budynku z listy na etykiecie
            item["candidates"].append({
                "lat": c["lat"], "lon": c["lon"], "label": label,
                "meters": c.get("distance_m"), "star": bool(c.get("zalecany")),
                "list": c.get("lista", None), "view": c.get("kierunek", ""),
                "provider": str(c.get("provider", "")).upper(),
            })
        features.append(item)
    at_home = not any(_foreign(photo["lat"], photo["lon"]) for photo in photos)  # 19.0: polskie warstwy tylko w Polsce
    if not at_home:
        for item in features:
            for c in item["candidates"]:
                c["provider"] = c["provider"].replace("PRG", "REJESTR")
    data = json.dumps(features, ensure_ascii=False)
    extra = json.dumps({"bridge": bridge_url, "compact": bool(compact), "buildings": [b for b in (buildings or []) if b.get("lat") is not None]},
                       ensure_ascii=False)
    return f"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
{leaflet_head()}
<style>
html,body,#map{{height:100%;margin:0;font:13px "Segoe UI",sans-serif}}
.cnt{{position:absolute;left:7px;top:-20px;background:#1f2328;color:#fff;font:bold 11px sans-serif;padding:1px 5px;border-radius:8px;white-space:nowrap}}
.legend{{background:#fff;padding:8px 10px;max-height:45vh;overflow:auto;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);line-height:1.6}}
.lbl{{background:#fff;border:1px solid #888;border-radius:3px;padding:0 3px;font-weight:600;white-space:nowrap}}
.lbl.star{{background:#ffe680;border-color:#c90}}
.lbl.list{{border-color:#1a7f37}}
.lbl.off{{color:#888}}
</style></head><body><div id="map"></div>
<script>
const photos = {data};
// 12.7: w oknie programu przybliżenie co pół stopnia — widok podświetlonych zdjęć nie jest dwa razy za szeroki
const map = L.map('map', {{zoomSnap: {0.5 if compact else 1}}});
// Podkłady bez klucza API. Serwery OSM blokują mapy otwierane z pliku (file://), a CARTO wymaga klucza.
// 12.5: mapa w oknie programu jest podawana z http://127.0.0.1 — wtedy działa też podkład OpenStreetMap.
const streets = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}',
  {{maxZoom: 21, maxNativeZoom: 19, attribution: 'Mapa &copy; Esri'}}).addTo(map);
const osm = L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',
  {{maxZoom: 21, maxNativeZoom: 19, attribution: '&copy; autorzy OpenStreetMap'}});
const aerial = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}',
  {{maxZoom: 21, maxNativeZoom: 19, attribution: 'Zdjęcia &copy; Esri'}});
const orto = L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/HighResolution',
  {{layers: 'Raster', format: 'image/jpeg', version: '1.3.0', maxZoom: 21, attribution: 'Ortofotomapa &copy; GUGiK'}});
// 16.0: te same podkłady co w projekcie QGIS — ortofoto standardowe (cała Polska) i mapa wód (Geoportal)
const ortoStd = L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution',
  {{layers: 'Raster', format: 'image/jpeg', version: '1.3.0', maxZoom: 21, attribution: 'Ortofotomapa &copy; GUGiK'}});
const water = L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/img/guest/HYDRO/MapServer/WMSServer',
  {{layers: 'Raster', format: 'image/png', transparent: true, version: '1.3.0', maxZoom: 21,
    attribution: 'Mapa hydrograficzna &copy; GUGiK'}});
const topo = L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/img/guest/TOPO/MapServer/WMSServer',
  {{layers: 'Raster', format: 'image/png', version: '1.1.1', maxZoom: 21, attribution: 'Mapa topograficzna &copy; GUGiK'}});
const addresses = L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/ext/KrajowaIntegracjaNumeracjiAdresowej',
  {{layers: 'A07_Punkty_adresowe,A08_Ulice', tileSize: 512, format: 'image/png', transparent: true, version: '1.3.0', maxZoom: 21,
    attribution: 'Punkty adresowe PRG &copy; GUGiK'}});
const buildings = L.tileLayer.wms('https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaEwidencjiGruntow',
  {{layers: 'budynki', format: 'image/png', transparent: true, version: '1.3.0', maxZoom: 21,
    attribution: 'Budynki EGiB &copy; GUGiK'}});
const parcels = L.tileLayer.wms('https://integracja.gugik.gov.pl/cgi-bin/KrajowaIntegracjaEwidencjiGruntow',
  {{layers: 'dzialki,numery_dzialek', format: 'image/png', transparent: true, version: '1.3.0', maxZoom: 21,
    attribution: 'Działki EGiB &copy; GUGiK'}});
// 15.0: lasy — oddziały i wydzielenia z Banku Danych o Lasach (lasy państwowe i prywatne wg planów urządzenia).
const forest = L.tileLayer.wms('https://mapserver.bdl.lasy.gov.pl/ArcGIS/services/WMS_BDL/mapserver/WMSServer',
  {{layers: '0,1,2,3,4,5', format: 'image/png', transparent: true, version: '1.3.0', maxZoom: 21,
    attribution: 'Lasy &copy; Bank Danych o Lasach'}});
// 15.0: program włącza nakładkę po wyborze propozycji „Działka” albo „Las”.
window.gpsOverlay = function(name) {{
  const layer = {{parcels: parcels, forest: forest}}[name];
  if (layer && !map.hasLayer(layer)) layer.addTo(map);
}};
// 12.5: warstwy Geoportalu tylko w Polsce — za granicą zostaje sama mapa ulic (bez pustych, szarych nakładek).
const inPoland = {str(at_home).lower()} && photos.every(p => p.lat > 48.9 && p.lat < 55.0 && p.lon > 14.0 && p.lon < 24.2);
if (inPoland) {{ addresses.addTo(map); buildings.addTo(map); }}
L.control.layers(
  !inPoland ? {{'Mapa ulic (Esri)': streets, 'OpenStreetMap': osm, 'Zdjęcie lotnicze (Esri)': aerial}} :
  {{'Mapa ulic (Esri)': streets, 'OpenStreetMap': osm, 'Zdjęcie lotnicze (Esri)': aerial,
    'Ortofotomapa standardowa (Geoportal)': ortoStd, 'Ortofotomapa wysokiej rozdz. (Geoportal)': orto,
    'Mapa topograficzna (Geoportal)': topo}},
  !inPoland ? {{}} :
  {{'Punkty adresowe PRG (numery)': addresses, 'Budynki (EGiB)': buildings, 'Działki z numerami (EGiB)': parcels,
   'Lasy – oddziały (BDL)': forest, 'Wody – mapa hydrograficzna': water}},
  {{collapsed: true}}).addTo(map);
const bounds = [];
const seen = new Set();
const esc = s => String(s).replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
// 12.0: każde zdjęcie ma własny kolor wiązki i kropki; 12.3: kolor stały dla zdjęcia w grupie (jak pasek w programie).
const palette = {json.dumps(PHOTO_PALETTE)};
const photoLayers = [];
const spots = new Map();
// 12.7: zdjęcia podświetlone w programie — pogrubiony klin i większa kropka; program woła gpsFocus(...).
const extra = {extra};
const chosen = new Set();
let pickCount = 0;
function restyle(i) {{
  const layer = photoLayers[i]; if (!layer) return;
  const on = chosen.has(photos[i].name);
  if (layer.wedge) layer.wedge.setStyle({{weight: on ? 4 : 2, fillOpacity: on ? 0.4 : 0.18}});
}}
function pickPhoto(name, ev) {{
  const add = !!(ev && (ev.ctrlKey || ev.metaKey));
  document.title = 'gps-pick|' + (add ? 1 : 0) + '|' + (++pickCount) + '|' + name;
}}
window.gpsFocus = function(names, zoom) {{
  chosen.clear(); names.forEach(n => chosen.add(n));
  photos.forEach((p, i) => restyle(i));
  if (!zoom) return;
  const sel = photos.filter(p => chosen.has(p.name));
  const pts = [];
  // 12.7: zdjęcia i tylko bliskie propozycje (do FOCUS_NEAR_M od zdjęcia) — dalekie rozciągały widok na kilka przecznic
  (sel.length ? sel : photos).forEach(p => {{ pts.push([p.lat, p.lon]);
    p.candidates.forEach(c => {{ if (map.distance([p.lat, p.lon], [c.lat, c.lon]) <= {FOCUS_NEAR_M}) pts.push([c.lat, c.lon]); }}); }});
  if (!pts.length) return;
  // co najmniej FOCUS_RADIUS_M od środka — widać budynek i najbliższe sąsiedztwo, nie sam klin
  const box = L.latLngBounds(pts);
  box.extend(box.getCenter().toBounds({2 * FOCUS_RADIUS_M}));
  map.fitBounds(box, {{padding: [20, 20], maxZoom: 20}});
}};
photos.forEach((p, i) => {{
  const color = p.color || palette[i % palette.length];
  p.color = color;
  bounds.push([p.lat, p.lon]);
  const info = '<b>' + esc(p.name) + '</b><br>' + esc(p.time) +
      (p.direction === null ? '<br>brak kierunku w EXIF' : '<br>kierunek: ' + Math.round(p.direction) + '°');
  let wedge = null;
  if (p.cone) {{
    wedge = L.polygon(p.cone, {{color: color, weight: 2, fillColor: color, fillOpacity: 0.18}}).addTo(map)
      .bindTooltip(esc(p.name) + ' · ' + Math.round(p.direction) + '°' + (extra.compact ? ' · kliknij, aby podświetlić' : ''));
    // 12.7: w oknie programu klik w klin podświetla zdjęcie na liście (Ctrl + klik dokłada).
    if (extra.compact) wedge.on('click', e => {{ L.DomEvent.stop(e); pickPhoto(p.name, e.originalEvent); }});
    else wedge.bindPopup(info);
    wedge.on('mouseover', () => wedge.setStyle({{fillOpacity: 0.45, weight: 3}}));
    wedge.on('mouseout', () => restyle(i));
  }}
  // 12.0: zdjęcia z tą samą pozycją mają jedną kropkę z liczbą i wspólny dymek.
  const spot = p.lat.toFixed(7) + ',' + p.lon.toFixed(7);
  let shared = spots.get(spot);
  if (!shared) {{
    const dot = L.circleMarker([p.lat, p.lon], {{radius:6, color: color, fillColor:'#fff', fillOpacity:1, weight:3}}).addTo(map);
    shared = {{dot: dot, infos: [], count: null}};
    spots.set(spot, shared);
  }}
  shared.infos.push(info);
  if (shared.infos.length > 1) {{
    const html = '<b>' + shared.infos.length + ' zdjęcia w tym samym miejscu</b><hr style="margin:3px 0">' +
                 shared.infos.join('<hr style="margin:3px 0">');
    shared.dot.bindPopup(html, {{maxHeight: 260}});
    if (shared.count) map.removeLayer(shared.count);
    shared.count = L.marker([p.lat, p.lon], {{interactive: false, icon: L.divIcon({{className: '',
      html: '<span class="cnt">' + shared.infos.length + '</span>', iconSize: [0, 0]}})}}).addTo(map);
  }} else {{
    shared.dot.bindPopup(info);
  }}
  photoLayers.push({{dot: shared.dot, wedge: wedge}});
  p.candidates.forEach(c => {{
    const key = c.lat + ',' + c.lon;
    bounds.push([c.lat, c.lon]);
    if (seen.has(key) && !c.star) return;
    seen.add(key);
    const cls = c.star ? 'lbl star' : (c.list ? 'lbl list' : (c.list === '' ? 'lbl off' : 'lbl'));
    const text = (c.star ? '★ ' : '') + esc(c.label);
    L.marker([c.lat, c.lon], {{icon: L.divIcon({{className:'', html:'<span class="' + cls + '">' + text + '</span>'}})}})
      .addTo(map).bindPopup(esc(c.label) + '<br>' + esc(c.provider) + (c.meters != null ? ' · ' + Math.round(c.meters) + ' m' : '') +
        (c.list ? '<br>✔ na liście obiektów' : (c.list === '' ? '<br>✖ spoza listy' : '')) +
        (c.view === 'view' ? '<br>◎ aparat skierowany tutaj' : (c.view === 'behind' ? '<br>✖ za aparatem' : '')));
  }});
}});
// 12.3: budynki z listy obiektów w kolorach stanu i wybór adresu kliknięciem (wysyłany tylko do programu na tym komputerze).
// 12.5: w oknie programu krótszy podpis źródeł (bez „Leaflet”).
if (extra.compact) map.attributionControl.setPrefix(false);
// 14.0: wspólna paleta — fiolet = zapisane (nazwy zmienione), bursztyn = w toku (czeka na zapis)
const STATE_STYLE = {{done: ['#6639ba', '#8250df', '✔ udokumentowany'], pending: ['#9a6700', '#f2c94c', '◐ czeka na zapis'],
                     missing: ['#a40e26', '#e5534b', '✖ brak zdjęcia']}};
function sendPick(lat, lon, id) {{
  if (!extra.bridge) return;
  const url = extra.bridge + '&json=1&lat=' + lat.toFixed(7) + '&lon=' + lon.toFixed(7) + (id ? '&id=' + encodeURIComponent(id) : '');
  showToast('Wysyłam do programu…', 0);
  fetch(url, {{cache: 'no-store'}}).then(r => r.json()).then(d => {{
    map.closePopup();
    let tries = 0;
    const poll = () => fetch(extra.bridge.replace('/wybierz', '/stan') + '&n=' + d.n, {{cache: 'no-store'}})
      .then(r => r.json()).then(s => {{
        if (s.text) showToast(s.text, 8000);
        else if (++tries < 25) setTimeout(poll, 300);
        else showToast('Program nie odpowiedział — czy okno „Sprawdź i zmień nazwy” jest otwarte?', 8000);
      }}).catch(() => showToast('Program GPS Renamer nie odpowiada — czy jest uruchomiony?', 8000));
    setTimeout(poll, 300);
  }}).catch(() => showToast('Program GPS Renamer nie odpowiada — otwórz mapę ponownie przyciskiem w programie.', 8000));
}}
function showToast(text, ms) {{
  let t = document.getElementById('toast');
  if (!t) {{ t = document.createElement('div'); t.id = 'toast';
    t.style.cssText = 'position:absolute;top:10px;left:50%;transform:translateX(-50%);z-index:1000;background:#1f2328;color:#fff;padding:10px 16px;border-radius:8px;font:15px Segoe UI,sans-serif;max-width:80%;text-align:center;box-shadow:0 2px 10px rgba(0,0,0,.35)';
    document.body.appendChild(t); }}
  t.textContent = text; t.style.display = 'block';
  clearTimeout(t.timer); if (ms) t.timer = setTimeout(() => t.style.display = 'none', ms);
}}
function alertBox(text) {{ showToast(text, 8000); }}
document.addEventListener('click', ev => {{
  const btn = ev.target.closest ? ev.target.closest('button.pick') : null;
  if (btn) sendPick(Number(btn.dataset.lat), Number(btn.dataset.lon), btn.dataset.id);
}});
extra.buildings.forEach(b => {{
  const st = STATE_STYLE[b.state] || STATE_STYLE.missing;
  const marker = L.circleMarker([b.lat, b.lon], {{radius: 6, color: st[0], weight: 2,
    fillColor: st[1], fillOpacity: 0.85}}).addTo(map);
  marker.bindPopup('<b>' + esc(b.label) + '</b>' + (b.id ? '<br>ID: ' + esc(b.id) : '') + '<br>' + st[2] +
    (extra.bridge ? '<br><button class="pick" style="margin-top:6px" data-lat="' + b.lat + '" data-lon="' + b.lon +
      '" data-id="' + esc(String(b.id)) + '">Wybierz ten budynek</button>' : ''));
}});
if (extra.bridge) {{
  map.on('click', e => {{
    L.popup().setLatLng(e.latlng).setContent('<button class="pick" data-lat="' + e.latlng.lat + '" data-lon="' +
      e.latlng.lng + '" data-id="">Użyj adresu w tym miejscu</button><br><span style="color:#666">najbliższy adres z listy albo PRG</span>')
      .openOn(map);
  }});
}}
if (bounds.length) map.fitBounds(bounds, {{padding:[40,40], maxZoom:19}}); else map.setView([52, 19], 6);
const legend = L.control({{position:'bottomleft'}});
legend.onAdd = () => {{ const d = L.DomUtil.create('div','legend');
  d.innerHTML = '<div class="lhead" style="cursor:pointer;display:flex;justify-content:space-between;gap:12px" ' +
  'title="Zwiń legendę"><b>Wybór adresu i kierunki zdjęć</b><b>▾</b></div>● miejsce zdjęcia<br>▲ pole widzenia (±{int(CONE_HALF_ANGLE)}°)' +
  '<br><span class="lbl star">★ adres</span> zalecany wybór<br><span class="lbl list">adres</span> na liście obiektów' +
  '<br><span class="lbl off">adres</span> spoza listy' +
  (extra.buildings.length ? '<br><b>Budynki z listy:</b>' +
   '<br><span style="color:#8250df">●</span> ✔ udokumentowany (nazwy zmienione)' +
   '<br><span style="color:#f2c94c">●</span> ◐ czeka na zapis' +
   '<br><span style="color:#e5534b">●</span> ✖ brak zdjęcia' : '') +
  (extra.bridge ? '<br><i>Kliknij mapę, aby wybrać adres w tym miejscu</i>' : '') +
  (photos.length > 1 ? '<hr style="margin:4px 0">' + photos.map((p, i) =>
     '<div class="ph" data-i="' + i + '" style="cursor:pointer"><span style="display:inline-block;width:10px;height:10px;' +
     'border-radius:5px;background:' + p.color + ';margin-right:5px"></span>' + esc(p.name) +
     (p.time ? ' · ' + esc(String(p.time).slice(-8, -3) || p.time) : '') + (p.direction === null ? ' · bez kierunku' : '') +
     '</div>').join('') : '');
  L.DomEvent.disableClickPropagation(d);
  // 14.0: klik w nagłówek zwija legendę do jednej linijki „Legenda ▸”.
  d.querySelector('.lhead').addEventListener('click', () => {{ map.removeControl(legend); mini.addTo(map); }});
  d.querySelectorAll('.ph').forEach(el => el.addEventListener('click', () => {{
    const layer = photoLayers[Number(el.dataset.i)];
    layer.dot.openPopup();
    if (layer.wedge) {{ layer.wedge.setStyle({{fillOpacity: 0.45}}); setTimeout(() => layer.wedge.setStyle({{fillOpacity: 0.18}}), 1500); }}
  }}));
  return d; }};
// 12.5: w oknie programu legenda jest zwinięta do jednej linijki (rozwija się po kliknięciu).
const mini = L.control({{position:'bottomleft'}});
mini.onAdd = () => {{ const d = L.DomUtil.create('div','legend'); d.style.cursor = 'pointer';
  d.innerHTML = '<b>Legenda ▸</b>'; d.title = 'Rozwiń legendę'; L.DomEvent.disableClickPropagation(d);
  d.addEventListener('click', () => {{ map.removeControl(mini); legend.addTo(map); }}); return d; }};
if (!extra.compact) legend.addTo(map); else mini.addTo(map);
</script></body></html>"""


def photos_from_report_rows(rows):
    """Zamienia wiersze raportu CSV (słowniki) na dane dla mapy."""
    out = []
    for row in rows:
        try:
            lat, lon = map(float, (row.get("GPS") or "").split(","))
        except ValueError:
            continue
        try:
            direction = float(row.get("Kierunek zdjęcia (°)") or "")
        except ValueError:
            direction = None
        try:
            candidates = json.loads(row.get("Kandydaci adresowi JSON") or "[]")
        except ValueError:
            candidates = []
        out.append({"name": row.get("Oryginalna nazwa", ""), "time": row.get("Godzina", "").replace("-", ":"),
                    "lat": lat, "lon": lon, "direction": direction, "candidates": candidates})
    return out


def write_map(rows, folder, colors=None, bridge_url="", buildings=None, compact=False, fid_lookup=None):
    """colors: {nazwa pliku: kolor} — 12.3: kolor zdjęcia zgodny z paskiem na liście w programie;
    bridge_url i buildings — wybór adresu kliknięciem i budynki z listy obiektów;
    fid_lookup (14.0) — funkcja (miejscowość, ulica, numer) → fid budynku z listy albo ""."""
    photos = photos_from_report_rows(rows)
    for photo in photos:
        photo["color"] = (colors or {}).get(photo["name"])
        if fid_lookup is not None:
            for c in photo["candidates"]:
                c["fid"] = fid_lookup((c.get("city") or "", c.get("street") or "", str(c.get("number") or "")))
    path = Path(folder) / "GPS_Renamer_mapa_kierunkow.html"
    path.write_text(build_html(photos, bridge_url=bridge_url, buildings=buildings, compact=compact),
                    encoding="utf-8")
    return path


# --- 12.1: mapa trasy ----------------------------------------------------------------------------
ROUTE_COLORS = ['#1f6feb', '#d1242f', '#1a7f37', '#8250df', '#e16f24', '#0a8fa8', '#cf3f9c', '#5a6b00']


def _route_length(points):
    total = 0.0
    for (lat1, lon1), (lat2, lon2) in zip(points, points[1:]):
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp, dl = p2 - p1, math.radians(lon2 - lon1)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        total += 2 * 6371000.0 * math.asin(min(1.0, math.sqrt(a)))
    return total


# 12.5: kontrola jest piesza — szybki marsz to ok. 7 km/h. Szybszy „przeskok” między kolejnymi zdjęciami
# (np. przejazd samochodem w drugi rejon) nie jest rysowany jako trasa piesza ani doliczany do jej długości.
WALK_MAX_KMH = 8.0
JUMP_MIN_M = 150.0
BLOCK_JUMP_M = 300.0  # 14.0: skok ≥ 300 m między kolejnymi zdjęciami = nowy blok, bez linii (Rafał 2026-12-11)
PAUSE_S = 30 * 60   # 12.5: przerwa dłuższa niż 30 min (np. inny dzień) — linia trasy się urywa


def _seconds(stamp):
    from datetime import datetime
    try:
        return datetime.strptime(stamp[:19], "%Y-%m-%d %H:%M:%S").timestamp()
    except (TypeError, ValueError):
        return None


def split_walk(items):
    """items: [(czas, lat, lon, ...)] posortowane według czasu (bez zamrożonych).
    Zwraca (odcinki piesze [[(lat, lon), ...]], przejazdy [{"from", "to", "m", "min"}])."""
    segments, drives = [], []
    current = []
    previous = None
    for item in items:
        stamp, lat, lon = item[0], item[1], item[2]
        if previous is not None:
            meters = _route_length([(previous[1], previous[2]), (lat, lon)])
            start, end = _seconds(previous[0]), _seconds(stamp)
            seconds = (end - start) if start is not None and end is not None else None
            fast = seconds is not None and (seconds <= 0 or meters / seconds * 3.6 > WALK_MAX_KMH)
            if seconds is not None and seconds > PAUSE_S:
                # długa przerwa albo inny dzień — bez linii (ani marsz, ani przejazd)
                if len(current) > 1:
                    segments.append(current)
                current = []
            elif meters >= JUMP_MIN_M and fast:
                if len(current) > 1:
                    segments.append(current)
                drives.append({"from": [previous[1], previous[2]], "to": [lat, lon], "m": round(meters),
                               "min": round(seconds / 60) if seconds and seconds > 0 else 0,
                               "t": f"{previous[0][11:16]}–{stamp[11:16]}"})
                current = []
            elif meters >= BLOCK_JUMP_M:
                # 14.0: np. przejazd z postojem (średnia prędkość niska) — nie rysujemy długiej prostej linii
                if len(current) > 1:
                    segments.append(current)
                current = []
        current.append((lat, lon))
        previous = item
    if len(current) > 1:
        segments.append(current)
    return segments, drives


def build_route_html(cameras, track=None, buildings=None, title="GPS Renamer — mapa trasy", plan=None):
    """cameras: {nazwa aparatu: [(czas 'YYYY-MM-DD HH:MM:SS', lat, lon, nazwa pliku, zamrożone), ...]}
    track: [(czas, lat, lon)] z pliku GPX;
    buildings (12.3): [{lat, lon, label, id, state: done/pending/missing, near: przy trasie, photos, dates}]."""
    routes = []
    # 12.5: osobna trasa dla każdego dnia (zdjęcia z różnych dni w jednym folderze nie plączą się w jeden kłąb).
    by_day = {}
    for camera, items in cameras.items():
        for item in items:
            by_day.setdefault((item[0][:10], camera), []).append(item)
    days = sorted({day for day, _ in by_day})
    many_days = len(days) > 1
    for index, ((day, camera), items) in enumerate(sorted(by_day.items())):
        items = sorted(items)
        segments, drives = split_walk([item for item in items if not item[4]])
        routes.append({
            "camera": camera, "day": day, "color": ROUTE_COLORS[index % len(ROUTE_COLORS)],
            "segments": segments, "drives": drives,
            "length": round(sum(_route_length(segment) for segment in segments)),
            "start": items[0][0][11:16] if items else "", "end": items[-1][0][11:16] if items else "",
            "photos": [{"t": t[11:19], "lat": lat, "lon": lon, "name": name, "frozen": bool(frozen)}
                       for t, lat, lon, name, frozen in items],
        })
    # 15.2: track — lista śladów {name, color, dash, points: [(lat, lon)]} (każdy plik w swoim kolorze);
    # dawniej jedna lista punktów (czas, lat, lon) — rysowana jak dotąd (ciemnoszara przerywana).
    tracks = []
    if track and isinstance(track[0], dict):
        for item in track:
            points = [tuple(p[-2:]) for p in item.get("points", [])]
            if len(points) > 1:
                tracks.append({"name": item.get("name", ""), "color": item.get("color") or "#2b2f36",
                               "dash": bool(item.get("dash")), "points": points,
                               "length": round(_route_length(points)),
                               "stops": item.get("stops") or [], "gaps": item.get("gaps") or []})
        # 16.0: ile zdjęć zrobiono w czasie dziury w śladzie (pozycja z trasy wtedy niepewna)
        times = [str(photo[0]) for items in cameras.values() for photo in items]
        for item in tracks:
            for gap in item["gaps"]:
                gap["photos"] = sum(1 for t in times if gap["start"] <= t <= gap["end"])
    elif track:
        points = [(lat, lon) for _, lat, lon in track]
        tracks.append({"name": "Trasa GPX", "color": "#2b2f36", "dash": True, "points": points,
                       "length": round(_route_length(points))})
    gpx = [p for item in tracks for p in item["points"]]
    data = json.dumps({"routes": routes, "days": days if many_days else [], "gpx": gpx, "tracks": tracks,
                       "gpx_length": round(_route_length(gpx)),
                       "buildings": [b for b in (buildings or []) if b.get("lat") is not None],
                       # 15.0: plan trasy (GPX bez czasu / KML) — linie i punkty do odwiedzenia
                       "plan": [{"name": item.get("name", ""), "lines": item.get("lines", []),
                                 "points": item.get("points", [])} for item in (plan or [])]},
                      ensure_ascii=False)
    page = build_html([], title)
    head = page[:page.index("const bounds = [];")]
    return head + f"""const route = {data};
const bounds = [];
const esc = s => String(s).replace(/[&<>"]/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));
// 12.5: budynki z listy pod trasą (osobna warstwa niżej), trasa i zdjęcia na wierzchu.
map.createPane('buildingsPane'); map.getPane('buildingsPane').style.zIndex = 390;
map.createPane('photosPane'); map.getPane('photosPane').style.zIndex = 450;
route.tracks.forEach(t => {{  // 15.2: każdy ślad w swoim kolorze (Wybierz trasy › Kolor śladu)
  L.polyline(t.points, {{color: t.color, weight: 4, dashArray: t.dash ? '8 6' : null, opacity: 0.9}}).addTo(map)
    .bindTooltip(esc(t.name) + ' · ' + (t.length / 1000).toFixed(2) + ' km');
  t.points.forEach(p => bounds.push(p));
  // 16.0: postoje (≥ 2 min w jednym miejscu — zwykle budynek) i dziury w śladzie (brak punktów, skok pozycji)
  (t.stops || []).forEach(s => L.circleMarker([s.lat, s.lon], {{radius: 6, color: t.color, weight: 2,
      fillColor: '#ffffff', fillOpacity: 1}}).addTo(map)
    .bindTooltip('Postój ' + esc(s.start.slice(11, 16)) + '–' + esc(s.end.slice(11, 16)) + ' · ' + s.minutes + ' min'));
  (t.gaps || []).forEach(g => L.polyline([g.from, g.to], {{color: '#e03131', weight: 3, dashArray: '2 7',
      opacity: 0.95}}).addTo(map)
    .bindTooltip('Dziura w śladzie ' + esc(g.start.slice(11, 16)) + '–' + esc(g.end.slice(11, 16)) + ' · ' + g.m
      + ' m' + (g.photos ? ' · zdjęć w tym czasie: ' + g.photos + ' (pozycja z trasy niepewna)' : '')));
}});
// 15.0: plan trasy — zielona przerywana linia i punkty planu (pierścienie); pod trasą zdjęć.
route.plan.forEach(p => {{
  p.lines.forEach(line => {{ L.polyline(line, {{color:'#2e8b57', weight:5, dashArray:'2 8', lineCap:'round', opacity:0.9}})
    .addTo(map).bindTooltip('Plan trasy · ' + esc(p.name)); line.forEach(pt => bounds.push(pt)); }});
  p.points.forEach(pt => {{ L.circleMarker([pt[0], pt[1]], {{radius:7, color:'#2e8b57', weight:2, fill:false}}).addTo(map)
    .bindTooltip(esc(pt[2] || 'punkt planu') + ' · ' + esc(p.name)); bounds.push([pt[0], pt[1]]); }});
}});
// 12.5: każda trasa (dzień · aparat) w osobnej warstwie — w legendzie można ją ukryć albo pokazać sam jeden dzień.
const dayLayers = [];
const lastDay = route.days.length ? route.days[route.days.length - 1] : null;
route.routes.forEach(r => {{
  const group = L.layerGroup();
  dayLayers.push(group);
  if (!lastDay || r.day === lastDay) group.addTo(map);
  r.segments.forEach(seg => L.polyline(seg, {{color: r.color, weight: 4, opacity: 0.85}}).addTo(group)
    .bindTooltip(esc(r.camera) + ' · ' + r.start + '–' + r.end));
  // 12.5: przejazd (szybciej niż marsz) — cienka kropkowana linia, bez doliczania do trasy pieszej.
  r.drives.forEach(d => L.polyline([d.from, d.to], {{color: r.color, weight: 1.5, dashArray: '2 6', opacity: 0.6}})
    .addTo(group).bindTooltip('Przejazd ' + d.t + ' · ' + (d.m / 1000).toFixed(2) + ' km' + (d.min ? ' w ' + d.min + ' min' : '') +
      ' — szybciej niż marsz, nie liczony do trasy pieszej'));
  r.photos.forEach((p, i) => {{
    if (!lastDay || r.day === lastDay) bounds.push([p.lat, p.lon]);
    L.circleMarker([p.lat, p.lon], {{pane: 'photosPane', radius: p.frozen ? 4 : 6, color: p.frozen ? r.color : '#fff',
      weight: 2, fillColor: p.frozen ? '#fff' : r.color, fillOpacity: p.frozen ? 0.3 : 1, dashArray: p.frozen ? '2 2' : null}})
      .addTo(group).bindPopup('<b>' + esc(p.name) + '</b><br>' + esc(r.camera) + ' · ' + p.t +
        (p.frozen ? '<br>zamrożony GPS — pozycja niepewna (poza linią trasy)' : ''));
  }});
}});
// Stany budynków z listy — ✔ fioletowa kulka (14.0), ◐ żółta, ✖ czerwona.
const STATES = {{
  done:    {{sign:'✔', text:'udokumentowany (nazwy zmienione)', color:'#6639ba', fill:'#8250df'}},
  pending: {{sign:'◐', text:'zdjęcia dopasowane, czekają na zapis', color:'#9a6700', fill:'#f2c94c'}},
  missing: {{sign:'✖', text:'brak zdjęcia', color:'#a40e26', fill:'#e5534b'}}
}};
const buildingLayer = L.layerGroup().addTo(map);
let showAll = false;
function drawBuildings() {{
  buildingLayer.clearLayers();
  route.buildings.forEach(b => {{
    if (!showAll && !b.near) return;
    const st = STATES[b.state] || STATES.missing;
    const marker = L.circleMarker([b.lat, b.lon], {{pane: 'buildingsPane', radius: 5, color: st.color, weight: 1.5,
      opacity: 0.8, fillColor: st.fill, fillOpacity: 0.55}}).addTo(buildingLayer);
    marker.bindPopup('<b>' + st.sign + ' ' + esc(b.label) + '</b>' + (b.id ? '<br>ID: ' + esc(b.id) : '') +
      '<br>' + st.text + (b.photos ? '<br>zdjęcia: ' + b.photos : '') +
      (b.dates && b.dates.length ? '<br>daty: ' + esc(b.dates.join(', ')) : ''));
    if (b.state === 'missing' && b.near)
      marker.bindTooltip(st.sign + ' ' + esc(b.label), {{permanent: nearMissing <= 40, direction: 'right'}});
  }});
}}
const nearMissing = route.buildings.filter(b => b.near && b.state === 'missing').length;
route.buildings.filter(b => b.near).forEach(b => bounds.push([b.lat, b.lon]));
drawBuildings();
if (bounds.length) map.fitBounds(bounds, {{padding:[40,40], maxZoom:18}}); else map.setView([52, 19], 6);
const legend = L.control({{position:'bottomleft'}});
legend.onAdd = () => {{ const d = L.DomUtil.create('div','legend');
  const manyDays = route.days.length > 1;
  // 12.7: dwie zwijane sekcje — „Trasa” i „Budynki z listy”; stan zapamiętuje program (adres #legend=1,0).
  const open = (location.hash.match(/legend=([01]),([01])/) || [0, '1', '0']).slice(1).map(v => v === '1');
  const sec = (key, title, body, isOpen) => '<div class="sec" data-sec="' + key + '"><a href="#" class="sech" style="' +
    'display:block;font-weight:600;color:#182738;text-decoration:none;padding:2px 0">' + (isOpen ? '▾ ' : '▸ ') + title +
    '</a><div class="secb" style="display:' + (isOpen ? 'block' : 'none') + '">' + body + '</div></div>';
  const totalKm = route.routes.reduce((a, r) => a + r.length, 0) / 1000;
  d.innerHTML = '<b>Mapa trasy</b>' + sec('route', 'Trasa · ' + totalKm.toFixed(2) + ' km pieszo', (manyDays ? 'dni: ' + route.days.length +
    ' <a href="#" data-days="all">pokaż wszystkie</a> · <a href="#" data-days="last">tylko ostatni</a>' : '') +
    '<div style="max-height:40vh;overflow:auto">' + route.routes.map((r, i) =>
    '<div>' + (manyDays ? '<input type="checkbox" data-route="' + i + '"' + (r.day === lastDay ? ' checked' : '') +
    ' style="margin:0 4px -2px 0">' : '') +
    '<span style="display:inline-block;width:18px;height:4px;background:' + r.color + ';margin:0 6px 3px 0"></span>' +
    (manyDays ? '<b>' + esc(r.day) + '</b> · ' : '') + esc(r.camera) + ' · ' + r.start + '–' + r.end + ' · ' + (r.length / 1000).toFixed(2) + ' km pieszo · ' +
    r.photos.length + ' zdj.' + (r.photos.some(p => p.frozen) ? ' (' + r.photos.filter(p => p.frozen).length +
    ' z zamrożonym GPS — poza linią)' : '') + (r.drives.length ? '<br><span style="margin-left:24px;color:#666">' +
    'przejazdy: ' + r.drives.length + ' (' + (r.drives.reduce((a, d) => a + d.m, 0) / 1000).toFixed(2) +
    ' km, kropkowane — nie liczone)</span>' : '') + '</div>').join('') + '</div>' +
    route.tracks.map(t => '<div><span style="display:inline-block;width:18px;border-top:3px ' + (t.dash ? 'dashed' : 'solid') +
     ' ' + t.color + ';margin:0 6px 3px 0"></span>' + esc(t.name) + ' · ' + (t.length / 1000).toFixed(2) + ' km</div>').join('') +
    route.plan.map(p => '<div><span style="display:inline-block;width:18px;border-top:4px dotted #2e8b57;margin:0 6px 3px 0">' +
     '</span>plan: ' + esc(p.name) + (p.points.length ? ' · ' + p.points.length + ' pkt' : '') + '</div>').join('') +
    '<div id="daysum" style="margin-top:4px;padding-top:4px;border-top:1px solid #ddd"></div>', open[0]) +
    (route.buildings.length ? sec('build', 'Budynki z listy · ' + route.buildings.filter(b => b.near).length + ' przy trasie', '' +
     ['done', 'pending', 'missing'].map(k => {{ const st = STATES[k];
       const shown = route.buildings.filter(b => b.state === k);
       return '<div><span style="display:inline-block;width:12px;height:12px;border-radius:7px;background:' + st.fill +
         ';border:2px solid ' + st.color + ';margin:0 6px -2px 0"></span>' + st.sign + ' ' + st.text +
         ' · przy trasie ' + shown.filter(b => b.near).length + ' / na liście ' + shown.length + '</div>'; }}).join('') +
     '<div style="margin-top:4px">Pokaż: <label><input type="radio" name="show" value="near" checked> przy trasie</label> ' +
     '<label><input type="radio" name="show" value="all"> wszystkie z listy</label></div>', open[1]) : '');
  L.DomEvent.disableClickPropagation(d);
  d.querySelectorAll('a.sech').forEach(a => a.addEventListener('click', ev => {{
    ev.preventDefault();
    const body = a.nextElementSibling, show = body.style.display === 'none';
    body.style.display = show ? 'block' : 'none';
    a.textContent = (show ? '▾ ' : '▸ ') + a.textContent.slice(2);
    const state = ['route', 'build'].map(k => {{ const el = d.querySelector('.sec[data-sec="' + k + '"] .secb');
      return el && el.style.display !== 'none' ? 1 : 0; }});
    document.title = 'gps-legend|' + state.join('|') + '|' + Date.now();
  }}));
  L.DomEvent.disableScrollPropagation(d);
  // 12.5: włączanie i wyłączanie dni; mapa dopasowuje się do widocznych zdjęć.
  const boxes = Array.from(d.querySelectorAll('input[data-route]'));
  // 12.5: podsumowanie dnia (albo zaznaczonych dni).
  const mins = t => +t.slice(0, 2) * 60 + +t.slice(3, 5) + +t.slice(6, 8) / 60;
  function summary() {{
    const shown = route.routes.filter((r, i) => map.hasLayer(dayLayers[i]));
    const days = new Set(shown.map(r => r.day));
    let minutes = 0, walk = 0, drive = 0, photos = 0;
    shown.forEach(r => {{
      if (r.photos.length) minutes += Math.max(0, mins(r.photos[r.photos.length - 1].t) - mins(r.photos[0].t));
      walk += r.length; photos += r.photos.length; drive += r.drives.reduce((a, x) => a + x.m, 0);
    }});
    const built = route.buildings.filter(b => b.state !== 'missing' && (b.dates || []).some(x => days.has(x))).length;
    const hours = minutes / 60;
    const fmt = m => Math.floor(m / 60) + ' h ' + String(Math.round(m % 60)).padStart(2, '0') + ' min';
    const el = d.querySelector('#daysum');
    if (!shown.length) {{ el.innerHTML = '<i>Zaznacz dzień, aby zobaczyć podsumowanie.</i>'; return; }}
    el.innerHTML = '<b>Podsumowanie ' + (days.size > 1 ? days.size + ' dni' : 'dnia') + '</b><br>' +
      'w terenie ' + fmt(minutes) + ' · ' + (walk / 1000).toFixed(2) + ' km pieszo' +
      (hours > 0.1 ? ' (' + (walk / 1000 / hours).toFixed(1) + ' km/h)' : '') + '<br>' +
      '' + photos + ' zdj.' + (hours > 0.1 ? ' (' + Math.round(photos / hours) + ' na godzinę)' : '') +
      (route.buildings.length ? ' · ' + built + ' bud. udokumentowanych' +
        (hours > 0.1 && built ? ' (' + Math.round(minutes / built) + ' min na budynek)' : '') : '') +
      (drive ? '<br>przejazdy ' + (drive / 1000).toFixed(2) + ' km' : '');
  }}
  function fitVisible() {{
    summary();
    const pts = [];
    route.routes.forEach((r, i) => {{ if (map.hasLayer(dayLayers[i])) r.photos.forEach(p => pts.push([p.lat, p.lon])); }});
    if (pts.length) map.fitBounds(pts, {{padding:[40,40], maxZoom:18}});
  }}
  boxes.forEach(el => el.addEventListener('change', () => {{
    const layer = dayLayers[+el.dataset.route];
    if (el.checked) layer.addTo(map); else map.removeLayer(layer);
    fitVisible();
  }}));
  d.querySelectorAll('a[data-days]').forEach(a => a.addEventListener('click', ev => {{
    ev.preventDefault();
    boxes.forEach(el => {{
      el.checked = a.dataset.days === 'all' || route.routes[+el.dataset.route].day === lastDay;
      const layer = dayLayers[+el.dataset.route];
      if (el.checked) layer.addTo(map); else map.removeLayer(layer);
    }});
    fitVisible();
  }}));
  setTimeout(summary, 0);
  d.querySelectorAll('input[name=show]').forEach(el => el.addEventListener('change', () => {{
    showAll = el.value === 'all' && el.checked;
    drawBuildings();
  }}));
  return d; }};
legend.addTo(map);
// 14.0: klik w grupę na liście (przy włączonej „Trasie”) — mapa przybliża się do zdjęć tej grupy.
let focusLayer = null;
window.gpsRouteFocus = function(names) {{
  const wanted = new Set(names), pts = [];
  route.routes.forEach((r, i) => r.photos.forEach(p => {{
    if (!wanted.has(p.name)) return;
    pts.push([p.lat, p.lon]);
    if (!map.hasLayer(dayLayers[i])) {{
      dayLayers[i].addTo(map);
      const box = document.querySelector('input[data-route="' + i + '"]');
      if (box) box.checked = true;
    }}
  }}));
  if (focusLayer) {{ map.removeLayer(focusLayer); focusLayer = null; }}
  if (!pts.length) return;
  focusLayer = L.layerGroup(pts.map(p => L.circleMarker(p, {{radius: 11, color: '#1f6feb', weight: 3,
    fill: false, interactive: false}}))).addTo(map);
  const box = L.latLngBounds(pts), c = box.getCenter();
  const dLat = 100 / 111320, dLon = 100 / (111320 * Math.cos(c.lat * Math.PI / 180));
  box.extend([c.lat - dLat, c.lng - dLon]); box.extend([c.lat + dLat, c.lng + dLon]);
  map.flyToBounds(box, {{padding: [30, 30], maxZoom: 19, duration: 0.6}});
}};
</script></body></html>"""


def write_route_map(cameras, folder, track=None, buildings=None, plan=None):
    path = Path(folder) / "GPS_Renamer_mapa_trasy.html"
    path.write_text(build_route_html(cameras, track, buildings, plan=plan), encoding="utf-8")
    return path
