# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""18.0: okno „Zaplanuj wycieczkę” (jak Mapy.com) — mapa z punktami, sposób podróży, prosta linia,
profil wysokości, nawierzchnie, czas i powrót przed zmrokiem, pogoda, ciekawe miejsca przy trasie,
szukanie po nazwie, GPX (zapis na zegarek i wczytanie do poprawki), PDF i zapis na listę wycieczek.
Logika bez Qt: route_planner.py."""
import copy
import html
import json
from datetime import date, timedelta
from pathlib import Path
from threading import Thread

from PySide6.QtCore import QDate, QObject, QPointF, QRectF, Qt, QTime, QTimer, QUrl, Signal
from PySide6.QtGui import (QActionGroup, QColor, QDesktopServices, QKeySequence, QPainter, QPainterPath, QPen,
                           QShortcut)
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy,
                               QSplitter, QTabWidget, QTimeEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

import route_planner as rp
from qt_help import help_button
from qt_trips import ACC, SOFT, TRIPS_STYLE, TripMap
from web_map import leaflet_head

PROFILE_EMPTY = "Profil wysokości pojawi się po wyznaczeniu trasy."
LINK_LABELS = {"path": "╱ własny skrót", "ferry": "⛴ prom"}
PROFILE_UNKNOWN = "Brak danych o wysokości — prosta linia ich nie podaje."

KEYS_SERVICE = "Trasy"
PLANNER_STYLE = TRIPS_STYLE + f"""
QPushButton#mode {{ min-height: 26px; padding: 2px 6px; }}
QPushButton#mode:checked {{ background: {SOFT}; border-color: {ACC}; color: {ACC}; font-weight: 600; }}
QPushButton#tool:checked {{ background: {SOFT}; border-color: {ACC}; color: {ACC}; font-weight: 600; }}
QLabel#big {{ font-size: 13pt; font-weight: 600; }}
QWidget#plain {{ background: transparent; }}
QSplitter::handle {{ background: #e3e8e5; border-radius: 3px; margin: 2px; }}
QSplitter::handle:hover {{ background: {ACC}; }}
QLabel#warn {{ color: #a05a00; }}
QListWidget#points {{ border: none; background: white; outline: 0; }}
QListWidget#points::item {{ border-bottom: 1px solid #f0f1f3; padding: 3px 0; }}
QListWidget#points::item:selected {{ background: {SOFT}; color: #1d2125; }}
"""

PLAN_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
LEAFLET
<style>html,body,#m{margin:0;height:100%;font:12px "Segoe UI",sans-serif}#m{cursor:crosshair}
.mk{width:20px;height:20px;border-radius:50%;color:#fff;font:700 11px "Segoe UI",sans-serif;display:flex;
align-items:center;justify-content:center;border:2px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,.45)}
.poi{font-size:15px;text-shadow:0 0 3px #fff}
.wx{background:rgba(255,255,255,.92);border:1px solid #c9ced2;border-radius:9px;padding:1px 6px;font:600 11px "Segoe UI",sans-serif;
white-space:nowrap;box-shadow:0 1px 2px rgba(0,0,0,.2);color:#1d2125}.wa{font-size:20px;line-height:20px;text-align:center}.hl{width:12px;height:12px;border-radius:50%;background:#1d2125;
border:2px solid #fff}</style></head><body><div id="m"></div><script>
const map=L.map('m',{doubleClickZoom:false});
const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap'});
const topo=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Esri'});
const aerial=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Esri'});
const orto=L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution',{layers:'Raster',format:'image/jpeg',maxZoom:20,attribution:'Geoportal'});
const cyclosm=L.tileLayer('https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png',{maxZoom:20,subdomains:'abc',attribution:'CyclOSM · © OpenStreetMap'});
const bike=L.tileLayer('https://tile.waymarkedtrails.org/cycling/{z}/{x}/{y}.png',{maxNativeZoom:18,maxZoom:20,opacity:0.8,attribution:'Szlaki: waymarkedtrails.org'});
const hike=L.tileLayer('https://tile.waymarkedtrails.org/hiking/{z}/{x}/{y}.png',{maxNativeZoom:18,maxZoom:20,opacity:0.8,attribution:'Szlaki: waymarkedtrails.org'});
osm.addTo(map);hike.addTo(map);
L.control.layers({'Mapa (OpenStreetMap)':osm,'Mapa rowerowa (CyclOSM)':cyclosm,'Mapa turystyczna (Esri)':topo,'Zdjęcie lotnicze (Esri)':aerial,'Ortofotomapa (Geoportal)':orto},{'Szlaki piesze':hike,'Szlaki rowerowe':bike}).addTo(map);
L.control.scale({imperial:false}).addTo(map);
const lay=L.layerGroup().addTo(map),wxLay=L.layerGroup().addTo(map),poiLay=L.layerGroup().addTo(map);let hl=null,first=true,busy=false;
function send(t){console.log('GPSR|'+t);}
map.on('click',e=>{if(busy)return;send('click|'+e.latlng.lat+'|'+e.latlng.lng);});
map.on('contextmenu',e=>{if(busy)return;send('here|'+e.latlng.lat+'|'+e.latlng.lng);});
function icon(t,c){return L.divIcon({className:'',iconSize:[24,24],iconAnchor:[12,12],html:'<div class="mk" style="background:'+c+'">'+t+'</div>'});}
let logo=null;const Logo=L.Control.extend({options:{position:'bottomleft'},onAdd:function(){const a=L.DomUtil.create('a');
a.href='https://mapy.com/';a.target='_blank';a.title='Routing by Mapy.com';a.innerHTML='<img src="https://api.mapy.com/img/api/logo.svg" style="height:30px;display:block">';return a;}});
function draw(D){if(D.mapy&&!logo){logo=new Logo().addTo(map);}else if(!D.mapy&&logo){map.removeControl(logo);logo=null;}
lay.clearLayers();const b=[];
 D.segs.forEach((s,i)=>{if(s.p.length<2)return;const col=s.e=='line'?'#e0a100':(s.e=='gpx'?'#2b6cb0':'ACC');
  const pl=L.polyline(s.p,{color:col,weight:5,opacity:.9,dashArray:s.e=='line'?'8 7':null}).addTo(lay);
  L.polyline(s.p,{color:'#000',weight:18,opacity:0}).addTo(lay).on('click',e=>{L.DomEvent.stop(e);send('ins|'+e.latlng.lat+'|'+e.latlng.lng);});
  s.p.forEach(p=>b.push(p));});
 D.pts.forEach((p,i)=>{const n=D.pts.length,t=i==0?'A':(i==n-1&&n>1?'B':String(i)),c=i==0?'ACC':(i==n-1&&n>1?'#c0392b':'#5b6770');
  const m=L.marker([p.lat,p.lon],{icon:icon(t,c),draggable:true,title:p.name||''}).addTo(lay);
  m.on('dragstart',()=>{busy=true;});m.on('dragend',e=>{const ll=e.target.getLatLng();send('move|'+i+'|'+ll.lat+'|'+ll.lng);setTimeout(()=>{busy=false;},50);});
  m.on('contextmenu',e=>{L.DomEvent.stop(e);send('menu|'+i);});m.on('click',e=>{L.DomEvent.stop(e);send('pick|'+i);});
  b.push([p.lat,p.lon]);});
 if(first&&b.length){first=false;map.fitBounds(b,{padding:[40,40],maxZoom:15});}else if(first){map.setView([52.1,19.4],6);}}
function fit(){const b=[];lay.eachLayer(l=>{if(l.getLatLngs)l.getLatLngs().forEach(p=>b.push(p));else if(l.getLatLng)b.push(l.getLatLng());});if(b.length)map.fitBounds(b,{padding:[40,40],maxZoom:16});}
function go(lat,lon,z){map.setView([lat,lon],z||14);}
function mark(lat,lon){if(hl){map.removeLayer(hl);hl=null;}if(lat==null)return;hl=L.marker([lat,lon],{icon:L.divIcon({className:'',iconSize:[16,16],iconAnchor:[8,8],html:'<div class="hl"></div>'}),interactive:false}).addTo(map);}
function pois(list){poiLay.clearLayers();list.forEach((p,i)=>{L.marker([p.lat,p.lon],{icon:L.divIcon({className:'',iconSize:[20,20],iconAnchor:[10,10],html:'<div class="poi">'+p.icon+'</div>'}),title:p.name+' · km '+p.km}).addTo(poiLay).bindTooltip(p.name+(p.name==p.kind?'':' ('+p.kind+')')+', km '+p.km+' · klik = dodaj do trasy').on('click',e=>{L.DomEvent.stop(e);send('poi|'+i);});});}
function lbl(p,h,w){return L.marker([p.lat,p.lon],{interactive:false,icon:L.divIcon({className:'',iconSize:null,iconAnchor:[w||22,26],html:h})});}
function wx(W,kind){wxLay.clearLayers();if(!W||!kind)return;
 if(kind=='wind')W.lines.forEach(s=>L.polyline(s.p,{color:s.c,weight:9,opacity:.55,interactive:false}).addTo(wxLay));
 W.points.forEach(p=>{let h='';
  if(kind=='temp')h='<div class="wx">'+p.icon+' '+(p.temp==null?'–':Math.round(p.temp)+'°')+' <span style="font-weight:400">'+p.time+'</span></div>';
  else if(kind=='rain'){const r=p.rain_prob||0,c=r>=60?'#1c5fb8':(r>=30?'#4a90d9':'#6b737a');h='<div class="wx" style="color:'+c+'">☂ '+Math.round(r)+'% · '+(p.rain||0).toFixed(1)+' mm</div>';}
  else if(kind=='wind'&&p.dir!=null){h='<div class="wx"><span style="display:inline-block;transform:rotate('+((p.dir+180)%360)+'deg)">⬆</span> '+Math.round(p.wind||0)+' km/h <span style="font-weight:400">porywy '+Math.round(p.gusts||0)+'</span></div>';}
  if(h)lbl(p,h).addTo(wxLay).bindTooltip('km '+p.km+' · '+p.time);});}
draw(DATA);
</script></body></html>"""


def load_keys():
    try:
        from track_accounts import load_accounts
        return load_accounts().get(KEYS_SERVICE, {}) or {}
    except Exception:
        return {}


def save_keys(data):
    from track_accounts import save_account
    save_account(KEYS_SERVICE, {k: v for k, v in data.items() if v} or None)


def help_path():
    """docs/POMOC_PLANOWANIE.md — obok programu (PyInstaller: _internal/docs) albo w źródłach."""
    import sys
    for base in (Path(getattr(sys, "_MEIPASS", "")), Path(sys.argv[0]).resolve().parent, Path(__file__).resolve().parent):
        candidate = base / "docs" / "POMOC_PLANOWANIE.md"
        if str(base) and candidate.is_file():
            return candidate
    return None


def show_planner_help(parent):
    """Pomoc planowania (F1, przycisk) — instrukcja kluczy API, planowania, GPX, porównania."""
    from PySide6.QtWidgets import QTextBrowser
    path = help_path()
    if path is None:
        QMessageBox.warning(parent, "Pomoc", "Brak pliku docs/POMOC_PLANOWANIE.md w paczce programu.")
        return
    dialog = QDialog(parent)
    dialog.setWindowTitle("Pomoc: planowanie wycieczek")
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    dialog.resize(820, 700)
    layout = QVBoxLayout(dialog)
    browser = QTextBrowser(dialog)
    browser.setOpenExternalLinks(True)
    browser.setMarkdown(path.read_text(encoding="utf-8"))
    layout.addWidget(browser)
    close = QPushButton("Zamknij")
    close.clicked.connect(dialog.close)
    layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
    dialog.show()
    return dialog


MODE_ICONS = {"foot_hiking": "🥾", "foot_fast": "🚶", "bike_mountain": "🚵", "bike_cross": "🚲", "bike_road": "🚴", "car": "🚗"}


class ModeDialog(QDialog):
    """19.0: pierwsze pytanie planowania — czym jedziesz albo czy idziesz pieszo."""

    def __init__(self, parent=None, current="foot_hiking"):
        super().__init__(parent)
        self.mode = ""
        self.setWindowTitle("Zaplanuj wycieczkę")
        self.setStyleSheet(PLANNER_STYLE + """
QPushButton#choice { text-align: left; padding: 9px 14px; min-height: 26px; font-size: 11pt; }""")
        column = QVBoxLayout(self)
        column.setContentsMargins(22, 18, 22, 18)
        column.setSpacing(8)
        title = QLabel("Jaką podróż planujesz?")
        title.setObjectName("big")
        column.addWidget(title)
        note = QLabel("Od tego zależy, którędy poprowadzi trasa. Później też możesz to zmienić.")
        note.setObjectName("muted")
        column.addWidget(note)
        self.buttons = {}
        for key, spec in rp.MODES.items():
            what = spec["hint"].partition(" — ")[2]
            button = QPushButton(f"{MODE_ICONS[key]}   {spec['label']}  –  {what}")
            button.setObjectName("choice")
            button.setAutoDefault(key == current)
            button.setDefault(key == current)
            button.clicked.connect(lambda _c=False, k=key: self._pick(k))
            self.buttons[key] = button
            column.addWidget(button)
        cancel = QPushButton("Anuluj")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addWidget(help_button(self, "2. Planowanie trasy", name="POMOC_PLANOWANIE.md",
                                  title="Pomoc: planowanie wycieczek"))
        row.addStretch(1)
        row.addWidget(cancel)
        column.addLayout(row)
        self.buttons.get(current, self.buttons["foot_hiking"]).setFocus()

    def _pick(self, key):
        self.mode = key
        self.accept()


def choose_mode(parent=None, current="foot_hiking"):
    """Wybrany sposób podróży albo "" (Anuluj)."""
    dialog = ModeDialog(parent, current)
    dialog.exec()
    return dialog.mode


class _Signals(QObject):
    done = Signal(object, object)   # (zadanie, wynik albo wyjątek)


class KeysDialog(QDialog):
    """Darmowe klucze serwisów tras — każdy użytkownik zakłada własny (tak radzą Mapy.com i openrouteservice)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Klucze serwisów tras")
        self.setStyleSheet(PLANNER_STYLE)
        data = load_keys()
        box = QVBoxLayout(self)
        hint = QLabel("Trasy po drogach i szlakach wyznacza serwis w internecie. Oba poniżej są darmowe — wystarczy "
                      "założyć konto i skopiować klucz API.\n\n"
                      "• Mapy.com (polecany, ten sam silnik co mapy.cz): developer.mapy.com → Moje konto → "
                      "Projekty → klucz API. 250 000 kredytów miesięcznie gratis (jedna trasa = 4).\n"
                      "• openrouteservice (nawierzchnie dróg, zapasowy silnik): account.heigit.org → załóż konto → "
                      "skopiuj klucz (token).\n\nKlucze są zapisane tylko na tym komputerze (zaszyfrowane).")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        box.addWidget(hint)
        form = QFormLayout()
        self.mapy = QLineEdit(data.get("mapy", ""))
        self.ors = QLineEdit(data.get("ors", ""))
        for edit in (self.mapy, self.ors):
            edit.setEchoMode(QLineEdit.EchoMode.Password)
            edit.setMinimumWidth(380)
        self.engine = QComboBox()
        for key, name in rp.ENGINES.items():
            self.engine.addItem(name, key)
        self.engine.setCurrentIndex(max(0, self.engine.findData(data.get("engine", "mapy"))))
        form.addRow("Klucz Mapy.com", self.mapy)
        form.addRow("Klucz openrouteservice", self.ors)
        form.addRow("Główny silnik tras", self.engine)
        box.addLayout(form)
        row = QHBoxLayout()
        guide = QPushButton("Instrukcja krok po kroku")
        guide.clicked.connect(lambda: show_planner_help(self))
        row.addWidget(guide)
        QShortcut(QKeySequence("F1"), self).activated.connect(lambda: show_planner_help(self))
        for text, url in (("Mapy.com dla programistów ↗", "https://developer.mapy.com/"),
                          ("openrouteservice ↗", "https://account.heigit.org/")):
            link = QPushButton(text)
            link.setObjectName("link")
            link.clicked.connect(lambda _c=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            row.addWidget(link)
        row.addStretch(1)
        box.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Zapisz")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Anuluj")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def _save(self):
        save_keys({"mapy": self.mapy.text().strip(), "ors": self.ors.text().strip(),
                   "engine": self.engine.currentData()})
        self.accept()


class ProfileWidget(QWidget):
    """Profil wysokości; ruch myszy → hovered(km) (punkt na mapie)."""
    hovered = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.points, self.cursor_km, self.empty_text = [], None, PROFILE_EMPTY
        self.setMinimumHeight(110)
        self.setMouseTracking(True)

    def set_profile(self, points):
        self.points, self.cursor_km = points, None
        self.update()

    def _area(self):
        return QRectF(48, 8, max(10, self.width() - 84), max(10, self.height() - 26))

    def paintEvent(self, _event):  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("white"))
        area = self._area()
        if len(self.points) < 2:
            painter.setPen(QColor("#8a9298"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             self.empty_text)
            return
        km_max = self.points[-1][0] or 1
        low = min(e for _k, e in self.points)
        high = max(e for _k, e in self.points)
        span = max(20.0, high - low)
        low -= span * 0.1
        span *= 1.2

        def xy(k, e):
            return QPointF(area.left() + area.width() * k / km_max, area.bottom() - area.height() * (e - low) / span)
        path = QPainterPath(xy(*self.points[0]))
        for k, e in self.points[1:]:
            path.lineTo(xy(k, e))
        fill = QPainterPath(path)
        fill.lineTo(QPointF(area.right(), area.bottom()))
        fill.lineTo(QPointF(area.left(), area.bottom()))
        fill.closeSubpath()
        painter.fillPath(fill, QColor(SOFT))
        painter.setPen(QPen(QColor(ACC), 2))
        painter.drawPath(path)
        painter.setPen(QColor("#8a9298"))
        for value in (low + span * 0.1, low + span * 0.9):
            painter.drawText(QRectF(0, xy(0, value).y() - 8, 40, 16), Qt.AlignmentFlag.AlignRight, f"{value:.0f} m")
        steps = 5
        for i in range(steps + 1):
            k = km_max * i / steps
            painter.drawText(QRectF(xy(k, low).x() - 30, area.bottom() + 3, 60, 14), Qt.AlignmentFlag.AlignCenter,
                             f"{k:.1f} km".replace(".", ","))
        if self.cursor_km is not None:
            elevation = self._elevation(self.cursor_km)
            point = xy(self.cursor_km, elevation)
            painter.setPen(QPen(QColor("#1d2125"), 1, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(point.x(), area.top()), QPointF(point.x(), area.bottom()))
            painter.drawText(QRectF(point.x() + 4, area.top(), 140, 14), Qt.AlignmentFlag.AlignLeft,
                             f"km {self.cursor_km:.1f} · {elevation:.0f} m")

    def _elevation(self, km):
        for (k1, e1), (k2, e2) in zip(self.points, self.points[1:]):
            if k1 <= km <= k2:
                return e1 + (e2 - e1) * ((km - k1) / (k2 - k1) if k2 > k1 else 0)
        return self.points[-1][1]

    def mouseMoveEvent(self, event):  # noqa: N802
        if len(self.points) < 2:
            return
        area = self._area()
        share = min(1.0, max(0.0, (event.position().x() - area.left()) / area.width()))
        self.cursor_km = share * self.points[-1][0]
        self.update()
        self.hovered.emit(self.cursor_km)

    def leaveEvent(self, _event):  # noqa: N802
        self.cursor_km = None
        self.update()
        self.hovered.emit(-1.0)


class PlanMap(TripMap):
    """Mapa planowania: klik = punkt, przeciąganie punktów, klik w linię = punkt pośredni, prawy klik = menu."""
    clicked = Signal(float, float)
    moved = Signal(int, float, float)
    inserted = Signal(float, float)
    here = Signal(float, float)
    menu = Signal(int)
    chosen = Signal(int)
    poi = Signal(int)

    def _message(self, parts):
        try:
            kind = parts[0]
            if kind == "click":
                self.clicked.emit(float(parts[1]), float(parts[2]))
            elif kind == "move":
                self.moved.emit(int(parts[1]), float(parts[2]), float(parts[3]))
            elif kind == "here":
                self.here.emit(float(parts[1]), float(parts[2]))
            elif kind == "ins":
                self.inserted.emit(float(parts[1]), float(parts[2]))
            elif kind == "menu":
                self.menu.emit(int(parts[1]))
            elif kind == "pick":
                self.chosen.emit(int(parts[1]))
            elif kind == "poi":
                self.poi.emit(int(parts[1]))
        except (IndexError, ValueError):
            pass

    def load(self, data):
        if self.view is not None:  # prawy klik obsługuje nasze menu, nie menu przeglądarki
            self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        if self.view is None:
            return
        html_text = PLAN_HTML.replace("ACC", ACC).replace("DATA", json.dumps(data)).replace("LEAFLET", leaflet_head(), 1)
        if self._bridge is None:
            try:
                from map_bridge import MapBridge
                self._bridge = MapBridge()
                self._bridge.start()
            except Exception:
                self._bridge = False
        self._count += 1
        if self._bridge:
            self.view.setUrl(QUrl(self._bridge.serve_page(html_text) + f"&n={self._count}"))
        else:
            self.view.setHtml(html_text, QUrl("https://localhost/"))


class PlannerDialog(QDialog):
    """Okno planowania. on_save(trip) zapisuje planowaną wycieczkę na liście."""

    def __init__(self, parent=None, plan=None, on_save=None, version=""):
        super().__init__(parent)
        self.setWindowTitle("Zaplanuj wycieczkę — GPS Renamer")
        self.setStyleSheet(PLANNER_STYLE)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.on_save, self.version = on_save, version
        self.plan = copy.deepcopy(plan) if plan else rp.new_plan()
        if not self.plan.get("day"):
            self.plan["day"] = (date.today() + timedelta(days=1)).isoformat()
        self.history, self.pois, self.places, self.weather_info = [], [], [], None
        self.route_wx, self.wx_kind, self.stops, self._explored, self.shown_pois = None, "", [], None, []
        self.stations = []
        self._naming, self._unnamed, self._finder = False, set(), None
        self.keys = load_keys()
        self.straight_tool = False
        self._asked_keys = False
        self.link_start = None  # (lat, lon, rodzaj) — początek skrótu, gdy czekamy na koniec
        self.add_between = True
        self._routing, self._failed = False, {}  # liczenie w tle; odcinki, których serwis nie wyznaczył
        self._jobs, self._dirty, self._loaded = 0, False, False
        self.signals = _Signals()
        self.signals.done.connect(self._finished)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(14)
        scroll = self.left_scroll = QScrollArea()  # przy skali 150% (1280×720) lewa kolumna przewija się zamiast ucinać
        scroll.setWidget(self._left())
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(360)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        right = QWidget()
        right.setObjectName("plain")
        right.setLayout(self._right())
        right.layout().setContentsMargins(0, 0, 0, 0)
        self.main_split = QSplitter(Qt.Orientation.Horizontal)  # krawędź między kolumną a mapą da się przesuwać
        self.main_split.setObjectName("plain")
        self.main_split.setHandleWidth(8)
        self.main_split.setChildrenCollapsible(False)
        left = QWidget()
        left.setObjectName("plain")
        left_column = QVBoxLayout(left)
        left_column.setContentsMargins(0, 0, 0, 0)
        left_column.setSpacing(8)
        left_column.addWidget(scroll, 1)
        left_column.addWidget(self.actions)
        self.main_split.addWidget(left)
        self.main_split.addWidget(right)
        self.main_split.setStretchFactor(1, 1)
        self.main_split.setSizes([460, 940])
        outer.addWidget(self.main_split, 1)
        self._weather_timer = QTimer(self)
        self._weather_timer.setSingleShot(True)
        self._weather_timer.timeout.connect(self._fetch_weather)
        self._explore_timer = QTimer(self)
        self._explore_timer.setSingleShot(True)
        self._explore_timer.timeout.connect(lambda: self._find_poi(auto=True))
        QShortcut(QKeySequence("F1"), self).activated.connect(lambda: show_planner_help(self))
        self.resize(1400, 820)
        self._load_map()
        self._refresh(route=True)

    # ------------------------------------------------------------ układ
    def _card(self, title, hint=""):
        frame = QFrame()
        frame.setObjectName("card")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 10, 14, 12)
        box.setSpacing(6)
        head = QHBoxLayout()
        label = QLabel(title)
        label.setObjectName("cardTitle")
        head.addWidget(label)
        head.addStretch(1)
        if hint:
            note = QLabel(hint)
            note.setObjectName("muted")
            head.addWidget(note)
        box.addLayout(head)
        return frame, box

    def _left(self):
        panel = QWidget()
        panel.setMinimumWidth(340)
        column = QVBoxLayout(panel)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(10)
        frame, box = self._card("Sposób podróży")
        row = QGridLayout()
        row.setSpacing(6)
        self.mode_group = QButtonGroup(self)
        for number, (key, spec) in enumerate(rp.MODES.items()):
            button = QPushButton(spec["label"])
            button.setObjectName("mode")
            button.setCheckable(True)
            button.setToolTip(spec["hint"])
            button.setChecked(key == self.plan["mode"])
            button.clicked.connect(lambda _c=False, k=key: self._set_mode(k))
            self.mode_group.addButton(button)
            row.addWidget(button, number // 3, number % 3)
        box.addLayout(row)
        column.addWidget(frame)

        frame, box = self._card("Trasa", "przeciągnij albo ↑ ↓, by zmienić kolejność")
        search = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Szukaj miejsca, np. Frombork, Wieża Kopernika…")
        self.search.returnPressed.connect(self._search)
        go = QPushButton("Szukaj")
        go.clicked.connect(self._search)
        search.addWidget(self.search, 1)
        search.addWidget(go)
        box.addLayout(search)
        self.point_list = QListWidget()
        self.point_list.setObjectName("points")
        self.point_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.point_list.model().rowsMoved.connect(self._reordered)
        self.point_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.point_list.customContextMenuRequested.connect(
            lambda pos: self._point_menu(self.point_list.indexAt(pos).row()))
        self.point_list.itemDoubleClicked.connect(lambda item: self._rename_point(self.point_list.row(item)))
        self.point_list.setMinimumHeight(130)
        adding = QHBoxLayout()
        adding.setSpacing(6)
        caption = QLabel("Nowy punkt:")
        caption.setObjectName("muted")
        adding.addWidget(caption)
        self.between_btn = QPushButton("po drodze")
        self.between_btn.setToolTip("Klik na mapie wstawia punkt między start a metę — meta zostaje metą")
        self.end_btn = QPushButton("na koniec")
        self.end_btn.setToolTip("Klik na mapie przedłuża trasę: nowy punkt staje się metą")
        for button, value in ((self.between_btn, True), (self.end_btn, False)):
            button.setObjectName("tool")
            button.setCheckable(True)
            button.setMinimumWidth(92)
            button.clicked.connect(lambda _c=False, v=value: self._set_add_between(v))
            adding.addWidget(button)
        self.between_btn.setChecked(True)
        adding.addStretch(1)
        for text, step, tip in (("↑", -1, "Przesuń zaznaczony punkt wyżej"), ("↓", 1, "Przesuń zaznaczony punkt niżej")):
            button = QPushButton(text)
            button.setObjectName("tool")
            button.setToolTip(tip)
            button.setFixedWidth(34)
            button.clicked.connect(lambda _c=False, k=step: self._shift(self.point_list.currentRow(), k))
            adding.addWidget(button)
        box.addLayout(adding)
        box.addWidget(self.point_list, 1)
        row = QHBoxLayout()
        for text, slot, tip in (("⇄ Odwróć", self._reverse, "Zamień start z metą"),
                                ("↺ Wróć do startu", self._back_to_start, "Dodaj powrót do punktu startu (pętla)"),
                                ("↶ Cofnij", self._undo, "Cofnij ostatnią zmianę"),
                                ("Wyczyść", self._clear, "Usuń wszystkie punkty")):
            button = QPushButton(text)
            button.setObjectName("link")
            button.setToolTip(tip)
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch(1)
        box.addLayout(row)
        column.addWidget(frame, 1)

        frame, box = self._card("Podsumowanie")
        grid = QGridLayout()
        grid.setSpacing(6)
        self.stat_labels = {}
        for number, (key, caption) in enumerate((("km", "długość"), ("time", "czas"), ("up", "podejścia"),
                                                 ("down", "zejścia"))):
            cell = QFrame()
            cell.setStyleSheet("background: #f6f8f7; border-radius: 4px;")
            inner = QVBoxLayout(cell)
            inner.setContentsMargins(8, 5, 8, 5)
            inner.setSpacing(0)
            value = QLabel("–")
            value.setObjectName("big")
            small = QLabel(caption)
            small.setObjectName("muted")
            inner.addWidget(value)
            inner.addWidget(small)
            self.stat_labels[key] = value
            grid.addWidget(cell, 0, number)
        box.addLayout(grid)
        self.surface_bar = QLabel()
        self.surface_bar.setFixedHeight(8)
        box.addWidget(self.surface_bar)
        self.surface_text = QLabel()
        self.surface_text.setObjectName("muted")
        self.surface_text.setWordWrap(True)
        box.addWidget(self.surface_text)
        # dzień, słońce, pogoda, podpowiedź i kalorie — pod zwijaną belką, żeby lista punktów miała miejsce
        self.more_btn = QPushButton()
        self.more_btn.setObjectName("link")
        self.more_btn.setCheckable(True)
        self.more_btn.toggled.connect(self._toggle_more)
        box.addWidget(self.more_btn)
        self.more_box = QWidget()
        self.more_box.setObjectName("plain")
        outer_box = box
        box = QVBoxLayout(self.more_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        outer_box.addWidget(self.more_box)
        when = QHBoxLayout()
        when.addWidget(QLabel("Dzień"))
        self.day = QDateEdit()
        self.day.setCalendarPopup(True)
        self.day.setDisplayFormat("ddd dd.MM.yyyy")
        self.day.setDate(QDate.fromString(self.plan["day"], "yyyy-MM-dd"))
        self.day.dateChanged.connect(self._when_changed)
        when.addWidget(self.day)
        when.addWidget(QLabel("wyjście"))
        self.start_time = QTimeEdit(QTime.fromString(self.plan.get("start_time") or "09:00", "HH:mm"))
        self.start_time.setDisplayFormat("HH:mm")
        self.start_time.timeChanged.connect(self._when_changed)
        when.addWidget(self.start_time)
        when.addStretch(1)
        box.addLayout(when)
        self.sun_text = QLabel()
        self.sun_text.setWordWrap(True)
        box.addWidget(self.sun_text)
        self.weather_text = QLabel("Pogoda: wyznacz trasę.")
        self.weather_text.setWordWrap(True)
        self.weather_text.setObjectName("muted")
        box.addWidget(self.weather_text)
        self.advice_label = QLabel()
        self.advice_label.setWordWrap(True)
        self.advice_label.setVisible(False)
        self.advice_label.linkActivated.connect(self._apply_advice)
        box.addWidget(self.advice_label)
        self.energy_label = QLabel()
        self.energy_label.setWordWrap(True)
        self.energy_label.setObjectName("muted")
        box.addWidget(self.energy_label)
        self._toggle_more(False)
        column.addWidget(frame)

        row = QGridLayout()  # dwa rzędy: przy wąskiej kolumnie napisy się nie ucinają
        row.setSpacing(6)
        new = QPushButton("+ Nowa trasa")
        new.setToolTip("Zacznij nową trasę — bieżącą program najpierw zaproponuje zapisać")
        new.clicked.connect(lambda: self._new_route(ask_mode=True))
        self.save_btn = QPushButton("Zapisz jako planowaną")
        self.save_btn.setObjectName("accent")
        self.save_btn.clicked.connect(self._save)
        gpx = QPushButton("GPX na zegarek")
        gpx.setToolTip("Zapisz trasę jako plik GPX — wgraj go do zegarka (Garmin Connect, Polar Flow, Suunto, "
                       "Coros) albo do telefonu")
        gpx.clicked.connect(self._export_gpx)
        more = QPushButton("Więcej ▾")
        menu = QMenu(more)
        menu.addAction("Otwórz GPX do poprawki…", self._open_gpx)
        menu.addAction("Zapisz PDF planu…", self._export_pdf)
        menu.addAction("Odśwież ciekawe miejsca i przebieg trasy", self._find_poi)
        menu.addAction("Odśwież pogodę", self._fetch_weather)
        menu.addAction("Kopiuj przebieg trasy do schowka", self._copy_itinerary)
        menu.addSeparator()
        menu.addAction("Otwórz trasę w Mapy.com (przeglądarka / telefon)", self._open_mapy)
        menu.addAction("Kopiuj link do trasy — wyślij znajomym", self._copy_link)
        menu.addSeparator()
        menu.addAction("Klucze serwisów tras…", self._keys_dialog)
        more.setMenu(menu)
        for number, button in enumerate((self.save_btn, new, gpx, more)):
            row.addWidget(button, number // 2, number % 2)
        self.actions = QWidget()  # 18.1: przyciski poza przewijaną kolumną — zawsze widoczne na dole
        self.actions.setObjectName("plain")
        row.setContentsMargins(0, 0, 0, 0)
        self.actions.setLayout(row)
        return panel

    def _right(self):
        column = QVBoxLayout()
        column.setSpacing(10)
        tools = QHBoxLayout()
        home = QPushButton("← Ekran główny")
        home.setToolTip("Zamknij planowanie i wróć do ekranu głównego (program zapyta o zapis trasy)")
        home.clicked.connect(self.reject)
        tools.addWidget(home)
        self.road_btn = QPushButton("✎ Po drogach")
        self.line_btn = QPushButton("╱ Prostą linią")
        for button, value in ((self.road_btn, False), (self.line_btn, True)):
            button.setObjectName("tool")
            button.setCheckable(True)
            button.clicked.connect(lambda _c=False, v=value: self._set_tool(v))
            tools.addWidget(button)
        self.road_btn.setChecked(True)
        self.line_btn.setToolTip("Następny odcinek rysuj prostą linią (np. przez łąkę, plażę, bez drogi)")
        help_btn = QPushButton("Pomoc (F1)")
        help_btn.setToolTip("Jak zdobyć darmowy klucz Mapy.com i openrouteservice, jak planować, GPX na zegarek")
        help_btn.clicked.connect(lambda: show_planner_help(self))
        tools.addWidget(help_btn)
        fit = QPushButton("Pokaż całą trasę")
        fit.clicked.connect(lambda: self.map.run("fit()"))
        tools.addWidget(fit)
        self.see_btn = QPushButton("📍 Co warto zobaczyć")
        self.see_btn.setObjectName("tool")
        self.see_btn.setCheckable(True)
        self.see_btn.setChecked(True)
        self.see_btn.setToolTip("Zabytki, punkty widokowe, pomniki przyrody, stare stacje… przy trasie (OpenStreetMap). "
                                "Klik w znaczek na mapie = dodaj do trasy")
        self.see_btn.clicked.connect(self._see_toggled)
        tools.addWidget(self.see_btn)
        self.wx_btn = QPushButton("🌦 Pogoda ▾")
        self.wx_btn.setObjectName("tool")
        self.wx_btn.setCheckable(True)
        self.wx_btn.setToolTip("Pogoda na mapie na godzinę, o której będziesz w danym miejscu (Open-Meteo)")
        wx_menu = QMenu(self.wx_btn)
        group = QActionGroup(wx_menu)
        for kind, label in (("", "Bez pogody na mapie"), ("temp", "🌡 Temperatura i niebo"), ("rain", "☂ Opady"),
                            ("wind", "🧭 Wiatr — w twarz / w plecy")):
            action = wx_menu.addAction(label, lambda k=kind: self._set_wx(k))
            action.setCheckable(True)
            action.setChecked(kind == "")
            group.addAction(action)
        self.wx_btn.setMenu(wx_menu)
        tools.addWidget(self.wx_btn)
        self.engine_info = QLabel()
        self.engine_info.setObjectName("muted")
        self.engine_info.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        tools.addStretch(1)
        column.addLayout(tools)
        column.addWidget(self.engine_info)  # 18.1: osobny wiersz na całą szerokość — napis się nie ucina
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.map = PlanMap()
        self.map.clicked.connect(self._map_click)
        self.map.moved.connect(self._map_move)
        self.map.inserted.connect(self._map_insert)
        self.map.here.connect(self._map_menu)
        self.map.menu.connect(self._point_menu)
        self.map.chosen.connect(lambda i: self.point_list.setCurrentRow(i))
        splitter.addWidget(self.map)
        self.map.poi.connect(self._poi_from_map)
        self.tabs = QTabWidget()
        lower = QWidget()
        box = QVBoxLayout(lower)
        box.setContentsMargins(10, 6, 10, 6)
        self.profile_title = QLabel("Profil wysokości")
        self.profile_title.setObjectName("muted")
        box.addWidget(self.profile_title)
        self.profile = ProfileWidget()
        self.profile.hovered.connect(self._profile_hover)
        box.addWidget(self.profile, 1)
        self.tabs.addTab(lower, "Profil wysokości")
        # przebieg trasy: poziom 1 = główne miejscowości z najciekawszymi miejscami, poziom 2 = szczegóły
        route_tab = QWidget()
        box = QVBoxLayout(route_tab)
        box.setContentsMargins(10, 6, 10, 6)
        row = QHBoxLayout()
        self.details_box = QCheckBox("Szczegóły: mniejsze miejscowości, podjazdy, skręty")
        self.details_box.toggled.connect(self._fill_itinerary)
        row.addWidget(self.details_box)
        row.addStretch(1)
        self.itinerary_info = QLabel("")
        self.itinerary_info.setObjectName("muted")
        row.addWidget(self.itinerary_info)
        box.addLayout(row)
        self.train_label = QLabel("")
        self.train_label.setWordWrap(True)
        self.train_label.setTextFormat(Qt.TextFormat.RichText)  # także bez linku (za granicą): inaczej widać &#x27;
        self.train_label.setOpenExternalLinks(True)
        self.train_label.setVisible(False)
        box.addWidget(self.train_label)
        self.route_tree = QTreeWidget()
        self.route_tree.setHeaderHidden(True)
        self.route_tree.setRootIsDecorated(False)
        self.route_tree.setIndentation(18)
        self.route_tree.itemClicked.connect(self._tree_clicked)
        self.route_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.route_tree.customContextMenuRequested.connect(self._tree_menu)
        box.addWidget(self.route_tree, 1)
        self.tabs.addTab(route_tab, "Przebieg trasy")
        see_tab = QWidget()
        box = QVBoxLayout(see_tab)
        box.setContentsMargins(10, 6, 10, 6)
        row = QHBoxLayout()
        self.services_box = QCheckBox("Pokaż też usługi: parkingi, wiaty, woda, toalety, jedzenie, sklepy")
        self.services_box.toggled.connect(self._fill_pois)
        row.addWidget(self.services_box)
        row.addStretch(1)
        add = QPushButton("+ Dodaj do trasy")
        add.setToolTip("Dodaj zaznaczone miejsce jako przystanek — trasa przeliczy się przez nie")
        add.clicked.connect(lambda: self._add_poi(self.poi_list.currentRow()))
        row.addWidget(add)
        box.addLayout(row)
        self.poi_list = QListWidget()
        self.poi_list.itemClicked.connect(self._poi_clicked)
        self.poi_list.itemDoubleClicked.connect(lambda item: self._add_poi(self.poi_list.row(item)))
        box.addWidget(self.poi_list, 1)
        self.tabs.addTab(see_tab, "Co warto zobaczyć")
        splitter.addWidget(self.tabs)
        splitter.setSizes([540, 220])
        column.addWidget(splitter, 1)
        self.status = QLabel("Klik na mapie = dodaj punkt · przeciągnij punkt = przesuń · klik na linii = punkt "
                             "pośredni · prawy klik na mapie = dodaj do trasy · prawy klik na punkcie = menu")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        column.addWidget(self.status)
        return column

    # ------------------------------------------------------------ mapa i lista
    def _map_data(self):
        return {"pts": self.plan["points"], "mapy": any(s.get("engine") == "mapy" for s in self.plan["segments"]),
                "segs": [{"p": [[p[0], p[1]] for p in s.get("points") or []], "e": s.get("engine", "")}
                         for s in self.plan["segments"]]}

    def _load_map(self):
        self.map.load(self._map_data())
        self._loaded = True

    def _draw(self):
        self.map.run(f"draw({json.dumps(self._map_data())})")

    def _fill_points(self):
        self.point_list.blockSignals(True)
        chosen = self.point_list.currentRow()
        self.point_list.clear()
        count = len(self.plan["points"])
        for number, point in enumerate(self.plan["points"]):
            mark = "A" if number == 0 else ("B" if number == count - 1 and count > 1 else str(number))
            label = point.get("name") or ("szukam nazwy…" if self._naming else rp.point_label(point, number, count))
            text = f"{mark}   {label}"
            if number < count - 1 and number < len(self.plan["segments"]):
                segment = self.plan["segments"][number]
                metres = segment.get("m") or 0
                how = {"line": "prostą linią", "gpx": "wczytany ślad", "mapy": "Mapy.com",
                       "ors": "openrouteservice"}.get(segment.get("engine"), "…wyznaczam" if not point.get("straight")
                                                      else "prosta linia")
                if point.get("link"):
                    how = LINK_LABELS[point["link"]]
                extra = rp.detour(self.plan, number)
                if extra:
                    how += f" · ⚠ objazd +{extra / 1000:.0f} km"
                if not metres and segment.get("key") in self._failed:
                    how = "⚠ nie wyznaczono (prawy klik › Wyznacz ponownie)"
                km_text = f"{metres / 1000:.1f}".replace(".", ",")
                text += f"\n      ↓ {km_text} km · {how}" if metres else f"\n      ↓ {how}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, number)
            if point.get("straight") and number < count - 1:
                item.setForeground(QColor("#a05a00"))
            self.point_list.addItem(item)
        if 0 <= chosen < self.point_list.count():
            self.point_list.setCurrentRow(chosen)
        self.point_list.blockSignals(False)

    def _remember(self):
        self._end_link()
        self.history.append(copy.deepcopy({k: v for k, v in self.plan.items() if k != "cache"}))
        self.history = self.history[-30:]
        self._dirty = True

    def _refresh(self, route=True):
        self._name_points()
        self._fill_points()
        self._draw()
        self._summary()
        if route:
            self._route_pending()

    def _route_pending(self, retry=True):
        if self._routing:  # poprzednie liczenie jeszcze trwa — po nim policzymy, co zostało
            return
        if retry:
            self._failed.clear()
        todo = [n for n in rp.pending(self.plan) if self.plan["segments"][n]["key"] not in self._failed]
        if not todo:
            return
        self._routing = True
        # wątek liczy na kopii planu: zmiana punktów w trakcie (np. nowy punkt po drodze) nie miesza odcinków
        plan = {"mode": self.plan["mode"], "points": copy.deepcopy(self.plan["points"]),
                "segments": [dict(s) for s in self.plan["segments"]]}
        keys = dict(self.keys)
        engine = keys.get("engine", "mapy")

        def work():
            errors, done, failed = [], [], {}
            for number in todo:
                try:
                    done.append(rp.route_segment(plan, number, keys, engine))
                except rp.PlanError as error:
                    errors.append(str(error))
                    failed[plan["segments"][number]["key"]] = errors[-1]
                except Exception as error:  # noqa: BLE001 — nie wywracamy okna przez jeden odcinek
                    errors.append(f"Nieoczekiwany błąd: {error}")
                    failed[plan["segments"][number]["key"]] = errors[-1]
            return errors, done, failed
        self._run("route", work)

    def _run(self, name, work):
        self._jobs += 1
        self.status.setText("Wyznaczam trasę…" if name == "route" else "Pobieram dane…")

        def runner():
            try:
                result = work()
            except Exception as error:  # noqa: BLE001
                result = error
            self.signals.done.emit(name, result)
        Thread(target=runner, daemon=True).start()

    def _detour_hint(self):
        extra = max((rp.detour(self.plan, n) for n in range(len(self.plan["segments"]))), default=0)
        return (f"⚠ Trasa nadkłada {extra / 1000:.0f} km. Znasz krótsze przejście albo prom? Prawy klik na mapie na "
                "jego początku › Własny skrót albo Prom, potem klik na końcu.") if extra else ""

    def _finished(self, name, result):
        self._jobs -= 1
        if name == "route":
            self._routing = False
            result, done, failed = result if isinstance(result, tuple) else ([str(result)], [], {})
            self._failed.update(failed)
            for segment in done:
                rp.remember_segment(self.plan, segment)
            rp.pending(self.plan)  # wyniki z pamięci trafiają do bieżących odcinków
            self._route_pending(retry=False)  # punkty dodane w trakcie; odcinki z błędem czekają na ponowienie
            if not result:
                result = [self._failed[s["key"]] for s in self.plan["segments"]
                          if not s.get("points") and s["key"] in self._failed]
            self._fill_points()
            self._draw()
            self._summary()
            if result:
                self.status.setText("⚠ " + result[0])
                if "klucza" in result[0] and not self._asked_keys:  # raz na otwarcie okna
                    self._asked_keys = True
                    self._ask_keys(result[0])
            else:
                self.status.setText(self._detour_hint() or ("Trasa wyznaczona. Kliknij na kresce, aby dodać na niej zakręt."
                                    if any(p.get("link") for p in self.plan["points"]) else "Trasa wyznaczona."))
                self._weather_timer.start(800)
                self._explore_timer.start(1800)
        elif name == "weather":
            if isinstance(result, Exception):
                self.weather_info, self.route_wx = None, None
                self.weather_text.setText(f"Pogoda: {result}")
            else:
                self.weather_info, self.route_wx = result
                self._show_weather()
            self._draw_wx()
            self.status.setText(self._detour_hint())  # pogoda przychodzi po trasie — podpowiedź o objeździe zostaje
        elif name == "poi":
            if isinstance(result, Exception):
                self.status.setText(f"Co warto zobaczyć: {result}")
                self.itinerary_info.setText("Bez miejscowości z OpenStreetMap — serwer przeciążony.")
                self.pois, self.places = [], []
                self._fill_itinerary()
                return
            self.pois, self.places = result["pois"], result["places"]
            self.stations = result.get("stations") or []
            self._fill_pois()
            self._fill_itinerary()
            sights = sum(1 for p in self.pois if p.get("group") == "zobacz")
            self.status.setText(self._detour_hint() or f"Co warto zobaczyć przy trasie: {sights} (zakładka „Co warto zobaczyć”, "
                                "klik w znaczek na mapie = dodaj do trasy)." if sights else self._detour_hint() or
                                "Nie znaleziono zabytków ani punktów widokowych przy trasie.")
        elif name in ("names", "names_town"):
            if name == "names":
                self._naming = False
            else:
                self._jobs += 1  # wynik pośredni — zadanie trwa dalej
            if isinstance(result, Exception):
                result = []
            for lat, lon, found in result:
                for point in self.plan["points"]:
                    if (not point.get("name") or point.get("auto_name")) and point["lat"] == lat \
                            and point["lon"] == lon and found:
                        point.update(name=found, auto_name=True)
            if name == "names_town":
                self._fill_points()
                return
            self._fill_points()
            self._draw()
            if not rp.pending(self.plan):
                self._fill_itinerary()
            if any(not p.get("name") and (p["lat"], p["lon"]) not in self._unnamed for p in self.plan["points"]):
                self._name_points()
        elif name == "search":
            self._search_results(result)

    def _summary(self):
        has_route = any(s.get("points") for s in self.plan["segments"])
        if not has_route:
            for label in self.stat_labels.values():
                label.setText("–")
            self.surface_bar.setStyleSheet("background: #eef0f2; border-radius: 4px;")
            self.surface_text.setText("")
            self.sun_text.setText("")
            self.profile.empty_text = PROFILE_EMPTY
            self.profile.set_profile([])
            self.profile_title.setText("Profil wysokości")
            self.engine_info.setText(self._engine_text())
            self.engine_info.setToolTip(self.engine_info.text())
            return
        summ = rp.summary(self.plan)
        self.stat_labels["km"].setText(f"{summ['km']:.1f} km".replace(".", ","))
        self.stat_labels["time"].setText(rp.hours_text(summ["hours"]).replace(" min", "" if summ["hours"] >= 1 else " min"))
        known = summ["max"] is not None  # prosta linia nie ma wysokości — nie udajemy „0 m”
        self.stat_labels["up"].setText(f"↑ {summ['up']} m" if known else "–")
        self.stat_labels["down"].setText(f"↓ {summ['down']} m" if known else "–")
        stops, position = [], 0.0
        for group, share in summ["surfaces"].items():
            color = rp.SURFACE_COLORS.get(group, "#c9ced2")
            stops.append(f"stop:{position / 100:.3f} {color}")
            position += share
            stops.append(f"stop:{min(position, 100) / 100 - 0.0001:.4f} {color}")
        self.surface_bar.setStyleSheet("border-radius: 4px; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
                                       + ", ".join(stops) + ");" if stops else "background: #eef0f2;")
        self.surface_text.setText(" · ".join(f"{rp.SURFACE_LABELS.get(g, g)} {p}%" for g, p in
                                             summ["surfaces"].items()) or "")
        prof = rp.profile(self.plan)
        self.profile.empty_text = PROFILE_UNKNOWN
        self.profile.set_profile(prof)
        self.profile_title.setText("Profil wysokości")
        if summ["max"] is not None:
            self.profile_title.setText(f"Profil wysokości   ·   najwyżej {summ['max']} m n.p.m. · najniżej "
                                       f"{summ['min']} m · najbardziej stromo {summ['grade']}%"
                                       + (f" (km {summ['grade_km']:.1f})" if summ["grade_km"] is not None else ""))
        info = rp.day_plan(self.plan, summ)
        if info:
            text = f"Wyjście {info['start']:%H:%M} → {rp.arrival_word(self.plan)} ok. {info['back']:%H:%M}"
            if info.get("sunrise"):
                text += f" · słońce {info['sunrise']:%H:%M}–{info['sunset']:%H:%M}"
            if info.get("latest_start") and info["warning"]:
                text += f" · wyjdź najpóźniej {info['latest_start']:%H:%M}"
            self.sun_text.setText(text + (f"\n⚠ {info['warning']}" if info["warning"] else ""))
            self.sun_text.setObjectName("warn" if info["warning"] else "")
            self.sun_text.setStyleSheet("color: #a05a00;" if info["warning"] else "")
        self.engine_info.setText(self._engine_text(summ))
        self.engine_info.setToolTip(self.engine_info.text())
        self._show_energy(summ)

    def _engine_text(self, summ=None):
        if summ and summ["engines"]:
            text = "Trasy: " + ", ".join(summ["engines"]) + " · © OpenStreetMap"
            return text.replace("Trasy: Mapy.com", "Routing by Mapy.com")
        if not (self.keys.get("mapy") or self.keys.get("ors")):
            return "Bez klucza serwisu tras — tylko prosta linia (F1: jak zdobyć darmowy klucz)"
        return ""

    # ------------------------------------------------------------ akcje mapy
    def _add_click(self, lat, lon, name="", between=None):
        """Start i meta zostają: gdy są już dwa punkty, nowy trafia po drodze (tam, gdzie najmniej wydłuża
        trasę); przycisk „na koniec” przedłuża trasę za metę."""
        points = self.plan["points"]
        between = self.add_between if between is None else between
        if between == "start":
            self._remember()
            rp.add_point(self.plan, lat, lon, name=name, index=0, straight_line=self.straight_tool)
            self._refresh()
            return
        if between and any(s.get("engine") == "gpx" for s in self.plan["segments"]):
            self.status.setText("Wczytany ślad zostaje bez zmian. Punkt po drodze: kliknij na linii śladu. "
                                "Przedłużenie trasy: wybierz „na koniec”.")
            return
        self._remember()
        if len(points) >= 2 and between:
            index = rp.insert_between(self.plan, lat, lon)
            if self.straight_tool:
                points[index - 1]["straight"] = points[index]["straight"] = True
            points[index]["name"] = name
            self.status.setText("Dodano punkt po drodze. Kolejność zmienisz, przeciągając go na liście "
                                "albo przyciskami ↑ ↓.")
        else:
            if points:
                points[-1].update(straight=self.straight_tool, link="")
            rp.add_point(self.plan, lat, lon, name=name)
        self._refresh()

    def _map_click(self, lat, lon):
        if self.link_start:
            self._finish_link(lat, lon)
        else:
            self._add_click(lat, lon)

    # ------------------------------------------------------------ własny skrót i prom
    def _start_link(self, lat, lon, kind="path"):
        if any(s.get("engine") == "gpx" for s in self.plan["segments"]):
            self.status.setText("Wczytany ślad zostaje bez zmian — skrót dodasz w trasie wyznaczonej w programie.")
            return
        self.link_start = (lat, lon, kind)
        self.map.run(f"mark({lat},{lon})")
        self.status.setText("Teraz kliknij na mapie drugi koniec. Rezygnacja: prawy klik › Anuluj.")

    def _end_link(self):
        if self.link_start:
            self.link_start = None
            self.map.run("mark(null)")

    def _cancel_link(self):
        self._end_link()
        self.status.setText("Anulowano.")

    def _finish_link(self, lat, lon):
        start = self.link_start
        self._remember()
        if rp.add_link(self.plan, start[:2], (lat, lon), start[2]) is None:
            self.status.setText("Najpierw wskaż start i metę trasy, potem skrót.")
            return
        self.status.setText("Połączono kreską. Kliknij na kresce, aby dodać na niej zakręt.")
        self._refresh()

    def _map_move(self, index, lat, lon):
        if index >= len(self.plan["points"]):
            return
        self._remember()
        rp.move_point(self.plan, index, lat, lon)
        if self.plan["points"][index].get("auto_name"):  # nazwę wpisaną ręcznie zostawiamy
            self.plan["points"][index]["name"] = ""
        self._refresh()

    def _map_menu(self, lat, lon):
        """Prawy klik na mapie: dodaj to miejsce do trasy — po drodze, jako nową metę albo nowy start."""
        from PySide6.QtGui import QCursor
        menu = QMenu(self)
        count = len(self.plan["points"])
        if self.link_start:
            menu.addAction("Drugi koniec jest tutaj", lambda: self._finish_link(lat, lon))
            menu.addAction("Anuluj", self._cancel_link)
            menu.addSeparator()
        elif count >= 2:
            menu.addAction("╱ Własny skrót stąd… (znam tu przejście)", lambda: self._start_link(lat, lon))
            menu.addAction("⛴ Prom stąd…", lambda: self._start_link(lat, lon, "ferry"))
            menu.addSeparator()
        if count >= 2:
            menu.addAction("Dodaj do trasy — po drodze", lambda: self._add_click(lat, lon, between=True))
        menu.addAction("Dodaj do trasy — jako nową metę" if count else "Ustaw tu start",
                       lambda: self._add_click(lat, lon, between=False))
        if count:
            menu.addAction("Dodaj do trasy — jako nowy start", lambda: self._add_click(lat, lon, between="start"))
        menu.exec(QCursor.pos())

    def _map_insert(self, lat, lon):
        if self.link_start:
            self._finish_link(lat, lon)
            return
        self._remember()
        if rp.split_fixed(self.plan, lat, lon) is None:
            rp.insert_on_route(self.plan, lat, lon)
        self.status.setText("Dodano punkt pośredni — przeciągnij go, gdzie trasa ma przebiegać.")
        self._refresh()

    def _point_menu(self, index):
        if index < 0 or index >= len(self.plan["points"]):
            return
        menu = QMenu(self)
        menu.addAction("Zmień nazwę punktu…", lambda: self._rename_point(index))
        if index < len(self.plan["points"]) - 1:
            point = self.plan["points"][index]
            if point.get("straight"):
                menu.addAction("Następny odcinek po drogach", lambda: self._toggle_straight(index, False))
            else:
                menu.addAction("Następny odcinek prostą linią", lambda: self._toggle_straight(index, True))
            if point.get("link") != "ferry":
                menu.addAction("⛴ Następny odcinek promem", lambda: self._toggle_straight(index, True, "ferry"))
        count = len(self.plan["points"])
        if index > 0:
            menu.addAction("↑ Wyżej na liście", lambda: self._shift(index, -1))
        if index < count - 1:
            menu.addAction("↓ Niżej na liście", lambda: self._shift(index, 1))
            menu.addAction("Ustaw jako metę", lambda: self._shift(index, count - 1 - index))
        if rp.pending(self.plan):
            menu.addAction("Wyznacz ponownie", self._refresh)
        menu.addAction("Pokaż na mapie", lambda: self.map.run(
            f"go({self.plan['points'][index]['lat']},{self.plan['points'][index]['lon']},15)"))
        menu.addSeparator()
        menu.addAction("Usuń punkt", lambda: self._remove(index))
        from PySide6.QtGui import QCursor
        menu.exec(QCursor.pos())

    def _shift(self, index, step):
        if index < 0:
            return
        self._remember()
        target = index
        for _ in range(abs(step)):
            target = rp.move_in_list(self.plan, target, 1 if step > 0 else -1)
        self._refresh()
        self.point_list.setCurrentRow(target)

    def _toggle_more(self, shown):
        self.more_box.setVisible(shown)
        if shown:  # 18.1: rozwinięta część od razu widoczna
            QTimer.singleShot(50, lambda: self.left_scroll.ensureWidgetVisible(self.more_box, 0, 10))
        self.more_btn.setText(("▾ " if shown else "▸ ") + "Dzień i godzina wyjścia, słońce, pogoda, kalorie")

    def _set_add_between(self, value):
        self.add_between = value
        self.between_btn.setChecked(value)
        self.end_btn.setChecked(not value)

    def _toggle_straight(self, index, value, link=""):
        self._remember()
        rp.set_straight(self.plan, index, value, link)
        self._refresh()

    def _rename_point(self, index):
        from PySide6.QtWidgets import QInputDialog
        if index < 0 or index >= len(self.plan["points"]):
            return
        text, ok = QInputDialog.getText(self, "Nazwa punktu", "Nazwa (np. Wieża widokowa):",
                                        text=self.plan["points"][index].get("name", ""))
        if ok:
            self.plan["points"][index].update(name=text.strip(), auto_name=False)
            self._fill_points()

    def _remove(self, index):
        self._remember()
        rp.remove_point(self.plan, index)
        self._refresh()

    def _reordered(self, *_args):
        order = [self.point_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.point_list.count())]
        old = list(self.plan["points"])
        if sorted(order) != list(range(len(old))):
            self._fill_points()
            return
        self._remember()
        self.plan["points"] = [old[i] for i in order]
        rp.pending(self.plan)
        self._refresh()

    def _set_mode(self, key):
        if key == self.plan["mode"]:
            return
        self._remember()
        self.plan["mode"] = key
        for button in self.mode_group.buttons():
            button.setChecked(button.text() == rp.MODES[key]["label"])
        self._refresh()

    def _set_tool(self, straight):
        self.straight_tool = straight
        self.road_btn.setChecked(not straight)
        self.line_btn.setChecked(straight)
        self.status.setText("Następne odcinki: prostą linią (bez drogi)." if straight else
                            "Następne odcinki: po drogach i szlakach.")

    def _reverse(self):
        self._remember()
        rp.reverse(self.plan)
        self._refresh()

    def _back_to_start(self):
        if len(self.plan["points"]) < 2:
            return
        self._remember()
        self.plan["points"][-1]["straight"] = self.straight_tool
        rp.back_to_start(self.plan)
        self._refresh()

    def _undo(self):
        if not self.history:
            return
        cache = self.plan.get("cache", {})
        self.plan = self.history.pop()
        self.plan["cache"] = cache
        rp.pending(self.plan)
        for button in self.mode_group.buttons():
            button.setChecked(button.text() == rp.MODES[self.plan["mode"]]["label"])
        self._refresh()

    def _clear(self):
        if not self.plan["points"]:
            return
        self._remember()
        self.plan["points"], self.plan["segments"], self.plan["source_gpx"] = [], [], ""
        self.pois, self.places, self.stops, self.route_wx, self._explored = [], [], [], None, None
        self.map.run("pois([])")
        self.map.run("wx(null,'')")
        self.poi_list.clear()
        self.route_tree.clear()
        self._refresh()

    # ------------------------------------------------------------ profil, pogoda, POI, szukanie
    def _profile_hover(self, km):
        if km < 0:
            self.map.run("mark(null)")
            return
        total, previous = 0.0, None
        for point in rp.all_points(self.plan):
            if previous:
                total += rp.distance(previous[0], previous[1], point[0], point[1])
            previous = point
            if total / 1000 >= km:
                self.map.run(f"mark({point[0]},{point[1]})")
                return

    def _when_changed(self, *_args):
        self.plan["day"] = self.day.date().toString("yyyy-MM-dd")
        self.plan["start_time"] = self.start_time.time().toString("HH:mm")
        self._dirty = True
        self._summary()
        self._fill_itinerary()
        self._weather_timer.start(900)

    def _fetch_weather(self):
        if not self.plan["points"]:
            return
        point = self.plan["points"][0]
        try:
            day = date.fromisoformat(self.plan["day"])
        except ValueError:
            return
        info = rp.day_plan(self.plan)
        start, end = info.get("start"), info.get("back")
        self.weather_text.setText("Pogoda: pobieram prognozę…")
        plan = copy.deepcopy({k: v for k, v in self.plan.items() if k != "cache"})

        def work():
            daily = rp.weather(point["lat"], point["lon"], day, start, end)
            try:
                along = rp.route_weather(plan) if any(seg.get("points") for seg in plan["segments"]) else None
            except (rp.PlanError, ValueError, KeyError):
                along = None  # pogoda na mapie jest dodatkiem — bez niej zostaje prognoza dnia
            return daily, along
        self._run("weather", work)

    def _show_weather(self):
        info = self.weather_info
        if not info:
            return
        hours = " · ".join(f"{h['time']:%H}: {h['icon']} {h['temp']:.0f}°" + (
            f" {h['rain_prob']:.0f}%" if h.get("rain_prob") else "") for h in info["hours"][::2] if h.get("temp")
            is not None)
        text = f"<b>Pogoda:</b> {html.escape(rp.weather_text(info))}"
        if hours:
            text += f"<br><span style='color:#6b737a'>{html.escape(hours)}</span>"
        if info["advice"]:
            text += "<br><span style='color:#a05a00'>⚠ " + html.escape("; ".join(info["advice"])) + "</span>"
        along = rp.route_weather_text(self.route_wx, self.plan["mode"])
        if along:
            text += f"<br>{html.escape(along)} <span style='color:#8a9298'>(przycisk 🌦 Pogoda nad mapą)</span>"
        text += "<br><span style='color:#8a9298'>Prognoza: Open-Meteo.com</span>"
        self.weather_text.setText(text)
        self._show_energy()
        self._show_advice()

    def _show_energy(self, summ=None):
        if not any(s.get("points") for s in self.plan["segments"]):
            self.energy_label.setText("")
            return
        summ = summ or rp.summary(self.plan)
        tmax = (self.weather_info or {}).get("tmax")
        self.energy_label.setText(rp.energy_text(summ, self.plan["mode"], tmax))

    def _show_advice(self):
        self.advice = rp.best_start(self.plan, self.route_wx, loop=self._loop()) if self.route_wx else None
        text = rp.best_start_text(self.advice, rp.day_plan(self.plan).get("start") if self.advice else None)
        if self.advice and self.advice["better"]:
            text = html.escape(text) + " <a href='apply'>Zastosuj</a>"
        self.advice_label.setText(text)
        self.advice_label.setVisible(bool(text))

    def _apply_advice(self, *_args):
        advice = getattr(self, "advice", None)
        if not advice or not advice["better"]:
            return
        if advice["reverse"]:
            self._reverse()
        self.start_time.setTime(QTime(advice["start"].hour, advice["start"].minute))
        self.status.setText("Ustawiono podpowiadaną godzinę wyjścia" + (" i odwrócono pętlę." if advice["reverse"]
                                                                       else "."))

    def _find_poi(self, auto=False):
        if not any(s.get("points") for s in self.plan["segments"]):
            if not auto:
                QMessageBox.information(self, "Co warto zobaczyć", "Najpierw wyznacz trasę.")
            return
        if rp.pending(self.plan):
            return
        plan = copy.deepcopy({k: v for k, v in self.plan.items() if k != "cache"})
        key = json.dumps([plan["mode"], [s.get("m") for s in plan["segments"]], plan["points"]], default=str)
        if auto and key == self._explored:
            self._fill_itinerary()
            return
        self._explored = key
        self.itinerary_info.setText("Szukam miejscowości i miejsc wartych zobaczenia…")
        self._run("poi", lambda: rp.explore(plan))

    def _name_points(self):
        """Nazwy punktów z rejestru nazw geograficznych (PRNG, Geoportal) i OpenStreetMap — w tle, bez klucza."""
        if self._naming:
            return
        todo = [(p["lat"], p["lon"]) for p in self.plan["points"]
                if not p.get("name") and (p["lat"], p["lon"]) not in self._unnamed]
        if not todo:
            return
        if self._finder is None:
            try:
                from place_names import PlaceFinder
                from trips import config_dir
                import foreign_data
                self._finder = PlaceFinder(config_dir() / "nazwy_miejsc.json", foreign=foreign_data.shared())
            except Exception:  # noqa: BLE001
                self._finder = False
        if not self._finder:
            return
        finder, self._naming = self._finder, True

        def work():
            # najpierw sama miejscowość (szybko, rejestr PRNG), potem dokładniejsza nazwa miejsca:
            # OpenStreetMap (pomnik przyrody, zamek, park, las…), a gdy tam nic — obiekt z rejestru PRNG
            towns = [(lat, lon, finder.town(lat, lon)) for lat, lon in todo]
            self.signals.done.emit("names_town", towns)
            out = []
            for lat, lon, town in towns:
                key = f"osm2:{lat:.4f},{lon:.4f}"
                cached = finder.cache.get(key)
                if isinstance(cached, list):
                    town, spot = cached
                else:
                    town, spot = rp.point_place(lat, lon, town)
                    if spot:
                        finder.cache[key] = [town, spot]
                if not spot:
                    spot = finder.spot(lat, lon, osm=False)  # rejestr PRNG; Overpass bywa zbyt wolny
                found = rp.auto_name(town, spot)
                if not found:
                    self._unnamed.add((lat, lon))  # bez sieci albo pustkowie — zostaje „Punkt N”
                out.append((lat, lon, found))
            finder.save()
            return out
        self._jobs += 1

        def runner():
            try:
                result = work()
            except Exception as error:  # noqa: BLE001
                result = error
            self.signals.done.emit("names", result)
        Thread(target=runner, daemon=True).start()

    def _loop(self):
        points = self.plan["points"]
        return len(points) > 1 and rp.distance(points[0]["lat"], points[0]["lon"], points[-1]["lat"],
                                                points[-1]["lon"]) < 300

    def _visible_pois(self):
        services = self.services_box.isChecked()
        info = rp.train_access(self.stations, self._loop())
        trains = [s for s in [info["start"], info["end"]] + info["along"] if s]
        rail = [{"name": s["name"], "kind": "przystanek kolejowy" if s.get("halt") else "stacja kolejowa",
                 "icon": "🚆", "group": "kolej", "rank": 0, "lat": s["lat"], "lon": s["lon"], "km": s["km"],
                 "off": s["off"]} for s in {id(s): s for s in trains}.values()]
        return sorted([p for p in self.pois if services or p.get("group", "zobacz") == "zobacz"] + rail,
                      key=lambda p: (p["km"], p["off"]))

    def _fill_pois(self, *_args):
        self.shown_pois = self._visible_pois()
        self.map.run(f"pois({json.dumps(self.shown_pois if self.see_btn.isChecked() else [])})")
        self.poi_list.clear()
        for poi in self.shown_pois:
            label = poi["name"] if poi["name"] == poi["kind"] else f"{poi['name']} — {poi['kind']}"
            self.poi_list.addItem(f"{poi['icon']}  km {poi['km']:.1f} · {label} · {poi['off']} m od trasy")
        sights = sum(1 for p in self.pois if p.get("group") == "zobacz")
        self.tabs.setTabText(2, f"Co warto zobaczyć ({sights})" if self.pois else "Co warto zobaczyć")

    def _see_toggled(self, *_args):
        self._fill_pois()
        if self.see_btn.isChecked() and not self.pois:
            self._find_poi()

    def _poi_clicked(self, item):
        row = self.poi_list.row(item)
        if 0 <= row < len(self.shown_pois):
            poi = self.shown_pois[row]
            self.map.run(f"go({poi['lat']},{poi['lon']},16)")
            self.map.run(f"mark({poi['lat']},{poi['lon']})")

    def _poi_from_map(self, index):
        if 0 <= index < len(self.shown_pois):
            poi = self.shown_pois[index]
            answer = QMessageBox.question(self, "Co warto zobaczyć", f"{poi['icon']} {poi['name']}"
                                          + ("" if poi["name"] == poi["kind"] else f" ({poi['kind']})")
                                          + f"\nkm {poi['km']:.1f}, {poi['off']} m od trasy.\n\nDodać do trasy "
                                          "jako przystanek?")
            if answer == QMessageBox.StandardButton.Yes:
                self._add_poi(index)

    def _add_poi(self, row, poi=None):
        poi = poi or (self.shown_pois[row] if 0 <= row < len(getattr(self, "shown_pois", [])) else None)
        if not poi:
            self.status.setText("Zaznacz miejsce na liście, potem „Dodaj do trasy”.")
            return
        if len(self.plan["points"]) < 2:
            return
        self._remember()
        rp.insert_on_route(self.plan, poi["lat"], poi["lon"])
        for point in self.plan["points"]:
            if abs(point["lat"] - poi["lat"]) < 1e-9 and abs(point["lon"] - poi["lon"]) < 1e-9:
                point["name"] = poi["name"]
        self._refresh()
        self.status.setText(f"Dodano do trasy: {poi['name']}. Wyznaczam trasę przez to miejsce…")

    # ------------------------------------------------------------ przebieg trasy i pogoda na mapie
    def _fill_itinerary(self, *_args):
        self.route_tree.clear()
        if not any(s.get("points") for s in self.plan["segments"]) or rp.pending(self.plan):
            self.stops = []
            return
        self.stops = rp.itinerary(self.plan, self.places, self.pois)
        trains = rp.train_text(self.stations, self._loop())
        start = self.plan["points"][0]
        home = rp.in_poland(start["lat"], start["lon"])  # 19.0: polski rozkład tylko dla tras w Polsce
        self.train_label.setText(html.escape(trains) + (" · <a href='https://portalpasazera.pl/'>Rozkład jazdy "
                                 "(Portal Pasażera PKP PLK)</a>" if home else "") if trains else "")
        self.train_label.setVisible(bool(trains))
        details = self.details_box.isChecked()
        bold = self.route_tree.font()
        bold.setBold(True)

        def sight_item(parent, poi):
            label = poi["name"] if poi["name"] == poi["kind"] else f"{poi['name']} — {poi['kind']}"
            item = QTreeWidgetItem(parent, [f"{poi['icon']}  {label} · {poi['off']} m od trasy"])
            item.setData(0, Qt.ItemDataRole.UserRole, {"poi": poi})
            item.setToolTip(0, "Klik = pokaż na mapie · prawy klik = dodaj do trasy")
        for stop in self.stops:
            when = f"{stop['time']:%H:%M}" if stop.get("time") else ""
            extra = {"start": " · start", "meta": " · meta"}.get(stop["what"], "")
            top = QTreeWidgetItem(self.route_tree, [f"{stop['km']:5.1f} km   {when}   {stop['name']}{extra}"])
            top.setFont(0, bold)
            top.setData(0, Qt.ItemDataRole.UserRole, {"km": stop["km"], "lat": stop.get("lat")})
            for poi in (stop["sights"] if details else stop["top"]):
                sight_item(top, poi)
            if details:
                for part in stop["details"]:
                    icon = {"miejscowość": "·", "podjazd": "↗", "skręt": "↱"}.get(part["kind"], "·")
                    when = f"{part['time']:%H:%M}" if part.get("time") else ""
                    child = QTreeWidgetItem(top, [f"{icon} {part['km']:5.1f} km   {when}   {part['text']}"])
                    child.setData(0, Qt.ItemDataRole.UserRole, {"km": part["km"]})
                    for poi in part["sights"]:
                        sight_item(child, poi)
        self.route_tree.expandAll()
        mains = len(self.stops)
        small = sum(1 for s in self.stops for d in s["details"] if d["kind"] == "miejscowość")
        self.itinerary_info.setText(f"{mains} głównych punktów" + (f", {small} mniejszych miejscowości"
                                                                    if small else "")
                                    + ("" if self.places else " · miejscowości: po wczytaniu z OpenStreetMap"))

    def _tree_clicked(self, item, _column=0):
        data = item.data(0, Qt.ItemDataRole.UserRole) or {}
        if data.get("poi"):
            poi = data["poi"]
            self.map.run(f"go({poi['lat']},{poi['lon']},16)")
            self.map.run(f"mark({poi['lat']},{poi['lon']})")
        elif data.get("km") is not None:
            self._profile_hover(data["km"])

    def _tree_menu(self, pos):
        item = self.route_tree.itemAt(pos)
        data = (item.data(0, Qt.ItemDataRole.UserRole) or {}) if item else {}
        if not data.get("poi"):
            return
        menu = QMenu(self)
        menu.addAction("+ Dodaj do trasy jako przystanek", lambda: self._add_poi(-1, data["poi"]))
        menu.exec(self.route_tree.viewport().mapToGlobal(pos))

    def _open_mapy(self):
        link = rp.mapy_link(self.plan)
        if not link:
            self.status.setText("Najpierw zaznacz start i metę.")
            return
        QDesktopServices.openUrl(QUrl(link))
        self.status.setText("Trasa otwarta w Mapy.com. Mapy.com same wyznaczają drogę między Twoimi punktami.")

    def _copy_link(self):
        link = rp.mapy_link(self.plan)
        if not link:
            self.status.setText("Najpierw zaznacz start i metę.")
            return
        QApplication.clipboard().setText(link)
        self.status.setText("Link do trasy skopiowany — wklej go w wiadomości. Otworzy się w Mapy.com "
                            "(w telefonie w aplikacji, która poprowadzi).")

    def _fresh_stops(self):
        """18.1: przebieg liczony od nowa dla obecnej trasy — miejsca znalezione dla poprzedniego jej kształtu
        dostają nowy kilometr, a te daleko od trasy odpadają."""
        points = rp.all_points(self.plan)
        self.stops = rp.itinerary(self.plan, rp.relocate(self.places, points, 1600),
                                  rp.relocate(self.pois, points, 2500))
        return self.stops

    def _fresh_route_wx(self):
        """Pogoda na trasie tylko wtedy, gdy była liczona dla trasy o tej samej długości."""
        wx = self.route_wx
        if wx and wx.get("points") and abs(wx["points"][-1]["km"] - rp.summary(self.plan)["km"]) > 1:
            return None
        return wx

    def _copy_itinerary(self):
        if not self._fresh_stops():
            self.status.setText("Przebieg trasy pojawi się po wyznaczeniu trasy.")
            return
        QApplication.clipboard().setText(rp.itinerary_text(self.stops, self.details_box.isChecked()))
        self.status.setText("Przebieg trasy skopiowany do schowka.")

    def _set_wx(self, kind):
        self.wx_kind = kind
        self.wx_btn.setChecked(bool(kind))
        if kind and not self.route_wx:
            self.status.setText("Pobieram pogodę na trasie…")
            self._fetch_weather()
        self._draw_wx()

    def _draw_wx(self):
        self.wx_btn.setChecked(bool(self.wx_kind))
        self.map.run(f"wx({json.dumps(self.route_wx)},{json.dumps(self.wx_kind)})")
        if self.wx_kind == "wind" and self.route_wx:
            share = self.route_wx.get("share") or {}
            self.status.setText("Wiatr na trasie: " + " · ".join(
                f"{rp.WIND_LABELS[k]} {share[k]}%" for k in ("twarz", "bok", "plecy") if share.get(k))
                + " (czerwony = w twarz, żółty = z boku, zielony = w plecy)")

    def _search(self):
        text = self.search.text().strip()
        if not text:
            return
        near = (self.plan["points"][-1]["lat"], self.plan["points"][-1]["lon"]) if self.plan["points"] else None
        keys = dict(self.keys)
        self._run("search", lambda: rp.geocode(text, keys, near=near))

    def _search_results(self, result):
        if isinstance(result, Exception):
            self.status.setText(f"Szukanie: {result}")
            return
        if not result:
            self.status.setText("Nic nie znaleziono — spróbuj innej nazwy.")
            return
        self.status.setText("")
        menu = QMenu(self)
        for place in result:
            label = place["name"] + (f" — {place['label']}" if place.get("label") else "")
            menu.addAction(label, lambda p=place: self._use_place(p))
        menu.exec(self.search.mapToGlobal(self.search.rect().bottomLeft()))

    def _use_place(self, place):
        self._add_click(place["lat"], place["lon"], name=place["name"])
        self.map.run("fit()" if len(self.plan["points"]) > 1 else f"go({place['lat']},{place['lon']},14)")
        self.search.clear()

    # ------------------------------------------------------------ klucze, zapis, GPX, PDF
    def _ask_keys(self, message):
        if QMessageBox.question(self, "Klucz serwisu tras", message + "\n\nJak zdobyć darmowy klucz: F1 (Pomoc)."
                                "\n\nWpisać klucz teraz?") == \
                QMessageBox.StandardButton.Yes:
            self._keys_dialog()

    def _keys_dialog(self):
        if KeysDialog(self).exec() == QDialog.DialogCode.Accepted:
            self.keys = load_keys()
            self._refresh()

    def _default_name(self):
        points = self.plan["points"]
        names = [p.get("name") for p in (points[0], points[-1])] if points else []
        return self.plan.get("name") or " – ".join(n for n in names if n) or "Planowana wycieczka"

    def _save(self):
        if not any(s.get("points") for s in self.plan["segments"]):
            QMessageBox.information(self, "Zapisz", "Najpierw zaznacz na mapie start i metę.")
            return
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Planowana wycieczka", "Nazwa wycieczki:", text=self._default_name())
        if not ok:
            return
        self.plan["name"] = name.strip()
        trip = rp.to_trip(self.plan, self.plan.get("id", ""))
        if self.on_save:
            self.on_save(trip)
        self._dirty = False
        self.status.setText("Zapisano na liście „Ostatnie wycieczki” jako planowaną.")

    def _export_gpx(self):
        if not any(s.get("points") for s in self.plan["segments"]):
            QMessageBox.information(self, "GPX", "Najpierw wyznacz trasę.")
            return
        name = self._default_name()
        safe = "".join(c for c in name if c not in '<>:"/\\|?*').strip() or "plan"
        path, _f = QFileDialog.getSaveFileName(self, "Zapisz GPX na zegarek",
                                               str(Path.home() / f"{self.plan['day']} - {safe}.gpx"), "GPX (*.gpx)")
        if not path:
            return
        Path(path).write_text(rp.to_gpx(self.plan, name), encoding="utf-8")
        self.status.setText(f"Zapisano {Path(path).name}. Wgraj go do zegarka: Garmin Connect → Kursy → Importuj; "
                            "Polar Flow → Trasy → Importuj; Suunto/Coros — w aplikacji telefonu.")

    def _open_gpx(self):
        path, _f = QFileDialog.getOpenFileName(self, "Otwórz GPX do poprawki", str(Path.home()), "GPX (*.gpx)")
        if not path:
            return
        try:
            plan = rp.from_gpx(Path(path).read_text(encoding="utf-8", errors="replace"), self.plan["mode"])
        except (OSError, rp.PlanError) as error:
            QMessageBox.warning(self, "GPX", str(error))
            return
        self._remember()
        plan.update(day=self.plan["day"], start_time=self.plan["start_time"], source_gpx=str(path))
        self.plan = plan
        self.map.run("first=true")
        self._refresh()
        self.map.run("fit()")
        self.status.setText("Wczytano ślad (niebieski). Klik na śladzie = punkt; przeciągnięcie punktu wyznacza "
                            "ten fragment od nowa.")

    def _export_pdf(self):
        if not any(s.get("points") for s in self.plan["segments"]):
            QMessageBox.information(self, "PDF", "Najpierw wyznacz trasę.")
            return
        if self._routing:
            QMessageBox.information(self, "PDF", "Trasa jeszcze się wyznacza. Spróbuj za chwilę.")
            return
        self.map.run("fit()")  # 18.1: w PDF cała trasa; kafelki wczytają się, zanim użytkownik wybierze plik
        name = self._default_name()
        ask = QMessageBox(self)
        ask.setWindowTitle("Zapisz PDF planu")
        ask.setText("Jaki PDF przygotować?")
        ask.setInformativeText("Checklista: główne miejscowości z godziną i najciekawsze miejsca do odhaczenia "
                               "(nawigację prowadzi GPX w zegarku lub telefonie).\n\nZe szczegółami: dodatkowo "
                               "mniejsze miejscowości, podjazdy i skręty.")
        short = ask.addButton("Checklista", QMessageBox.ButtonRole.AcceptRole)
        full = ask.addButton("Ze szczegółami", QMessageBox.ButtonRole.AcceptRole)
        ask.addButton(QMessageBox.StandardButton.Cancel)
        ask.setDefaultButton(short)
        ask.exec()
        if ask.clickedButton() not in (short, full):
            return
        details = ask.clickedButton() is full
        safe = "".join(c for c in name if c not in '<>:"/\\|?*').strip() or "plan"
        path, _f = QFileDialog.getSaveFileName(self, "Zapisz PDF planu",
                                               str(Path.home() / f"{self.plan['day']} - {safe}.pdf"), "PDF (*.pdf)")
        if not path:
            return
        try:
            stops = self._fresh_stops()
            write_pdf(path, self.plan, name, self.map.grab().toImage(), self.profile.grab().toImage(),
                      self.weather_info, self._visible_pois(), self.version, stops, details, self._fresh_route_wx(),
                      [rp.best_start_text(getattr(self, "advice", None)) if getattr(self, "advice", None) and
                       self.advice["better"] else "", rp.train_text(self.stations, self._loop()),
                       self.energy_label.text()])
        except Exception as error:  # noqa: BLE001
            QMessageBox.warning(self, "PDF", f"Nie udało się zapisać PDF: {error}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _ask_save(self):
        """Pytanie o niezapisany plan. False = użytkownik się rozmyślił (Anuluj)."""
        if self._dirty and any(s.get("points") for s in self.plan["segments"]):
            answer = QMessageBox.question(self, "Zaplanuj wycieczkę", "Zapisać plan na liście wycieczek?",
                                          QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                          | QMessageBox.StandardButton.Cancel)
            if answer == QMessageBox.StandardButton.Cancel:
                return False
            if answer == QMessageBox.StandardButton.Save:
                self._save()
        return True

    def _new_route(self, ask_mode=False):
        """Nowa trasa od zera (ten sam dzień), po pytaniu o zapis bieżącej i o sposób podróży."""
        if not self._ask_save():
            return
        mode = choose_mode(self, self.plan["mode"]) if ask_mode else self.plan["mode"]
        if not mode:
            return
        self._clear()
        self._end_link()
        self.plan = rp.new_plan(mode) | {"day": self.plan.get("day", ""),
                                                      "start_time": self.plan.get("start_time", "09:00")}
        for button in self.mode_group.buttons():
            button.setChecked(button.text() == rp.MODES[mode]["label"])
        self.history, self._dirty, self.weather_info = [], False, None
        self.weather_text.setText("Pogoda: wyznacz trasę.")
        self._refresh(route=False)
        self.status.setText("Nowa trasa: kliknij na mapie start, potem metę.")

    def reject(self):  # noqa: D401 — pytanie o niezapisany plan
        if not self._ask_save():
            return
        self.map.close_bridge()
        super().reject()


def plan_html(plan, name, weather_info=None, pois=(), version="", stops=None, details=False, route_wx=None,
              extras=()):
    """Treść PDF planu (bez Qt — testowalna). Ze `stops` (rp.itinerary) PDF ma checklistę przebiegu trasy:
    główne miejscowości z najciekawszymi miejscami, a z `details` także mniejsze miejscowości, podjazdy i skręty."""
    e = html.escape
    summ = rp.summary(plan)
    info = rp.day_plan(plan, summ)
    out = [f"<h1>{e(name)}</h1>",
           f"<p class='muted'>{e(rp.MODES[plan['mode']]['label'])} · {info['day']:%d.%m.%Y} · GPS Renamer {e(version)}</p>",
           "<table class='stats'><tr>"
           f"<td><b>{summ['km']:.1f}".replace(".", ",") + f" km</b><br>długość</td><td><b>{e(rp.hours_text(summ['hours']))}</b><br>czas</td>"
           + (f"<td><b>↑ {summ['up']} m</b><br>podejścia</td><td><b>↓ {summ['down']} m</b><br>zejścia</td>"
              if summ["max"] is not None else "<td><b>–</b><br>brak danych o wysokości</td>") + "</tr></table>",
           f"<p>Wyjście {info['start']:%H:%M} → {rp.arrival_word(plan)} ok. {info['back']:%H:%M}"
           + (f" · wschód {info['sunrise']:%H:%M}, zachód {info['sunset']:%H:%M}" if info.get("sunrise") else "")
           + "</p>"]
    if info.get("warning"):
        out.append(f"<p class='warn'>⚠ {e(info['warning'])}</p>")
    if weather_info:
        along = rp.route_weather_text(route_wx)
        out.append(f"<p><b>Pogoda:</b> {e(rp.weather_text(weather_info))}"
                   + (f"<br>{e(along)}" if along else "")
                   + (f"<br>⚠ {e('; '.join(weather_info['advice']))}" if weather_info.get("advice") else "") + "</p>")
    for line in extras:
        if line:
            out.append("<p>" + e(line).replace("\n", "<br>") + "</p>")
    link = rp.mapy_link(plan)
    if link:
        out.append(f"<p class='muted'>Trasa w Mapy.com (telefon): <a href='{e(link)}'>{e(link)}</a></p>")
    if summ["surfaces"]:
        out.append("<p><b>Nawierzchnie:</b> " + e(" · ".join(f"{rp.SURFACE_LABELS.get(g, g)} {p}%"
                                                             for g, p in summ["surfaces"].items())) + "</p>")
    out.append("<p><img src='map.png' width='640'></p><p><img src='profile.png' width='640'></p>")
    if stops:
        box = "☐"
        out.append("<h2>Przebieg trasy — do odhaczania</h2><table class='check'>")
        for stop in stops:
            when = f"{stop['time']:%H:%M}" if stop.get("time") else ""
            extra = {"start": " (start)", "meta": " (meta)"}.get(stop["what"], "")
            out.append(f"<tr><td class='box'>{box}</td><td><b>{rp.km_text(stop['km'])}</b></td><td><b>{when}</b></td>"
                       f"<td><b>{e(stop['name'])}</b>{e(extra)}</td></tr>")
            rows = [("", poi) for poi in (stop["sights"] if details else stop["top"])]
            if details:
                rows = rows + [(part, poi) for part in stop["details"] for poi in [None] + part["sights"]]
            for part, poi in rows:
                if poi is None:
                    when = f"{part['time']:%H:%M}" if part.get("time") else ""
                    out.append(f"<tr><td></td><td class='muted'>{rp.km_text(part['km'])}</td><td class='muted'>{when}</td>"
                               f"<td class='muted'>{e(part['text'])}</td></tr>")
                    continue
                label = poi["name"] if poi["name"] == poi["kind"] else f"{poi['name']} — {poi['kind']}"
                out.append(f"<tr><td></td><td></td><td class='box'>{box}</td><td>{e(poi['icon'])} {e(label)}"
                           f" <span class='muted'>· {poi['off']} m od trasy</span></td></tr>")
        out.append("</table>")
    if route_wx and route_wx.get("points"):
        out.append("<h2>Pogoda na trasie</h2><table class='list'><tr><th>km</th><th>godz.</th><th>niebo</th>"
                   "<th>temp.</th><th>opady</th><th>wiatr</th></tr>")
        for point in route_wx["points"]:
            temp = "–" if point["temp"] is None else f"{point['temp']:.0f} °C"
            out.append(f"<tr><td>{rp.km_text(point['km'])[:-3]}</td><td>{point['time']}</td><td>{e(point['icon'])} {e(point['text'])}"
                       f"</td><td>{temp}</td><td>{point['rain_prob'] or 0:.0f}%</td><td>{point['wind'] or 0:.0f} km/h, "
                       f"{e(rp.WIND_LABELS.get(point['rel'], ''))}</td></tr>")
        out.append("</table>")
    out.append("<h2>Punkty trasy</h2><table class='list'><tr><th>#</th><th>Punkt</th><th>km</th><th>odcinek</th></tr>")
    km = 0.0
    count = len(plan["points"])
    for number, point in enumerate(plan["points"]):
        mark = "A" if number == 0 else ("B" if number == count - 1 else str(number))
        segment = plan["segments"][number] if number < len(plan["segments"]) else None
        how = {"line": "prostą linią", "gpx": "ślad GPX"}.get(segment.get("engine"), "po drogach") if segment else ""
        if segment and point.get("link"):
            how = {"ferry": "prom (sprawdź kursy)", "path": "własny skrót"}[point["link"]]
        label = rp.point_label(point, number, count)
        out.append(f"<tr><td>{mark}</td><td>{e(label)}</td><td>{rp.km_text(km)[:-3]}</td><td>{e(how)}</td></tr>")
        km += (segment.get("m") or 0) / 1000 if segment else 0
    out.append("</table>")
    if pois and not stops:
        out.append("<h2>Ciekawe miejsca przy trasie</h2><table class='list'>")
        for poi in pois:
            out.append(f"<tr><td>{rp.km_text(poi['km'])}</td><td>{e(poi['name'])}</td><td>{e(poi['kind'])}</td>"
                       f"<td>{poi['off']} m od trasy</td></tr>")
        out.append("</table>")
    out.append("<p class='muted'>Trasa: " + e(", ".join(summ["engines"]) or "rysowana ręcznie")
               + " · dane © OpenStreetMap · pogoda Open-Meteo.com</p>")
    style = ("<style>body{font-family:'Segoe UI';font-size:10pt} h1{font-size:16pt;margin:0} h2{font-size:12pt}"
             ".muted{color:#6b737a}.warn{color:#a05a00} table.stats td{padding:4px 18px 4px 0}"
             "table.list{border-collapse:collapse} table.list td,table.list th{border-bottom:1px solid #ddd;"
             "padding:3px 8px;text-align:left} table.check td{padding:2px 8px 2px 0} td.box{font-size:12pt}</style>")
    return "<html><head>" + style + "</head><body>" + "".join(out) + "</body></html>"


def write_pdf(path, plan, name, map_image, profile_image, weather_info=None, pois=(), version="", stops=None,
              details=False, route_wx=None, extras=()):
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
    from PySide6.QtCore import QMarginsF
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)
    writer.setResolution(110)
    document = QTextDocument()
    document.addResource(QTextDocument.ResourceType.ImageResource, QUrl("map.png"), map_image)
    document.addResource(QTextDocument.ResourceType.ImageResource, QUrl("profile.png"), profile_image)
    document.setHtml(plan_html(plan, name, weather_info, pois, version, stops, details, route_wx, extras))
    document.setPageSize(QRectF(0, 0, writer.width(), writer.height()).size())
    document.print_(writer)
