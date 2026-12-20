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
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QPainter, QPainterPath, QPen, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QDateEdit, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMenu, QMessageBox, QPushButton, QScrollArea, QSplitter, QTimeEdit, QVBoxLayout,
                               QWidget)

import route_planner as rp
from qt_trips import ACC, SOFT, TRIPS_STYLE, TripMap

KEYS_SERVICE = "Trasy"
PLANNER_STYLE = TRIPS_STYLE + f"""
QPushButton#mode {{ min-height: 44px; padding: 2px 4px; }}
QPushButton#mode:checked {{ background: {SOFT}; border-color: {ACC}; color: {ACC}; font-weight: 600; }}
QPushButton#tool:checked {{ background: {SOFT}; border-color: {ACC}; color: {ACC}; font-weight: 600; }}
QLabel#big {{ font-size: 13pt; font-weight: 600; }}
QLabel#warn {{ color: #a05a00; }}
QListWidget#points {{ border: none; background: white; outline: 0; }}
QListWidget#points::item {{ border-bottom: 1px solid #f0f1f3; padding: 3px 0; }}
QListWidget#points::item:selected {{ background: {SOFT}; color: #1d2125; }}
"""

PLAN_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>
<style>html,body,#m{margin:0;height:100%;font:12px "Segoe UI",sans-serif}#m{cursor:crosshair}
.mk{width:20px;height:20px;border-radius:50%;color:#fff;font:700 11px "Segoe UI",sans-serif;display:flex;
align-items:center;justify-content:center;border:2px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,.45)}
.poi{font-size:15px;text-shadow:0 0 3px #fff}.hl{width:12px;height:12px;border-radius:50%;background:#1d2125;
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
const lay=L.layerGroup().addTo(map),poiLay=L.layerGroup().addTo(map);let hl=null,first=true,busy=false;
function send(t){console.log('GPSR|'+t);}
map.on('click',e=>{if(busy)return;send('click|'+e.latlng.lat+'|'+e.latlng.lng);});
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
function pois(list){poiLay.clearLayers();list.forEach((p,i)=>{L.marker([p.lat,p.lon],{icon:L.divIcon({className:'',iconSize:[20,20],iconAnchor:[10,10],html:'<div class="poi">'+p.icon+'</div>'}),title:p.name+' · km '+p.km}).addTo(poiLay).bindTooltip(p.name+' ('+p.kind+', km '+p.km+')');});}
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
        self.points, self.cursor_km = [], None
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
                             "Profil wysokości pojawi się po wyznaczeniu trasy.")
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
    menu = Signal(int)
    chosen = Signal(int)

    def _message(self, parts):
        try:
            kind = parts[0]
            if kind == "click":
                self.clicked.emit(float(parts[1]), float(parts[2]))
            elif kind == "move":
                self.moved.emit(int(parts[1]), float(parts[2]), float(parts[3]))
            elif kind == "ins":
                self.inserted.emit(float(parts[1]), float(parts[2]))
            elif kind == "menu":
                self.menu.emit(int(parts[1]))
            elif kind == "pick":
                self.chosen.emit(int(parts[1]))
        except (IndexError, ValueError):
            pass

    def load(self, data):
        if self.view is None:
            return
        html_text = PLAN_HTML.replace("ACC", ACC).replace("DATA", json.dumps(data))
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
        self.history, self.pois, self.weather_info = [], [], None
        self.keys = load_keys()
        self.straight_tool = False
        self._jobs, self._dirty, self._loaded = 0, False, False
        self.signals = _Signals()
        self.signals.done.connect(self._finished)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(14)
        scroll = QScrollArea()  # przy skali 150% (1280×720) lewa kolumna przewija się zamiast ucinać
        scroll.setWidget(self._left())
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedWidth(438)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        outer.addWidget(scroll, 0)
        outer.addLayout(self._right(), 1)
        self._weather_timer = QTimer(self)
        self._weather_timer.setSingleShot(True)
        self._weather_timer.timeout.connect(self._fetch_weather)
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
        panel.setFixedWidth(420)
        column = QVBoxLayout(panel)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(10)
        frame, box = self._card("Sposób podróży")
        row = QHBoxLayout()
        row.setSpacing(6)
        self.mode_group = QButtonGroup(self)
        for key, spec in rp.MODES.items():
            button = QPushButton(spec["label"])
            button.setObjectName("mode")
            button.setCheckable(True)
            button.setToolTip(spec["hint"])
            button.setChecked(key == self.plan["mode"])
            button.clicked.connect(lambda _c=False, k=key: self._set_mode(k))
            self.mode_group.addButton(button)
            row.addWidget(button)
        box.addLayout(row)
        column.addWidget(frame)

        frame, box = self._card("Trasa", "przeciągnij, by zmienić kolejność")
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
        column.addWidget(frame)

        row = QHBoxLayout()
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
        menu.addAction("Pokaż ciekawe miejsca przy trasie (300 m)", self._find_poi)
        menu.addAction("Odśwież pogodę", self._fetch_weather)
        menu.addSeparator()
        menu.addAction("Klucze serwisów tras…", self._keys_dialog)
        more.setMenu(menu)
        for button in (self.save_btn, gpx, more):
            row.addWidget(button)
        column.addLayout(row)
        return panel

    def _right(self):
        column = QVBoxLayout()
        column.setSpacing(10)
        tools = QHBoxLayout()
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
        tools.addStretch(1)
        self.engine_info = QLabel()
        self.engine_info.setObjectName("muted")
        tools.addWidget(self.engine_info)
        column.addLayout(tools)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.map = PlanMap()
        self.map.clicked.connect(self._map_click)
        self.map.moved.connect(self._map_move)
        self.map.inserted.connect(self._map_insert)
        self.map.menu.connect(self._point_menu)
        self.map.chosen.connect(lambda i: self.point_list.setCurrentRow(i))
        splitter.addWidget(self.map)
        lower = QFrame()
        lower.setObjectName("card")
        box = QVBoxLayout(lower)
        box.setContentsMargins(12, 8, 12, 8)
        self.profile_title = QLabel("Profil wysokości")
        self.profile_title.setObjectName("cardTitle")
        box.addWidget(self.profile_title)
        self.profile = ProfileWidget()
        self.profile.hovered.connect(self._profile_hover)
        box.addWidget(self.profile, 1)
        self.poi_list = QListWidget()
        self.poi_list.setMaximumHeight(110)
        self.poi_list.setVisible(False)
        self.poi_list.itemClicked.connect(self._poi_clicked)
        box.addWidget(self.poi_list)
        splitter.addWidget(lower)
        splitter.setSizes([560, 190])
        column.addWidget(splitter, 1)
        self.status = QLabel("Klik na mapie = dodaj punkt · przeciągnij punkt = przesuń · klik na linii = punkt "
                             "pośredni · prawy klik na punkcie = menu")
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
        self.point_list.clear()
        count = len(self.plan["points"])
        for number, point in enumerate(self.plan["points"]):
            mark = "A" if number == 0 else ("B" if number == count - 1 and count > 1 else str(number))
            label = point.get("name") or f"{point['lat']:.5f}, {point['lon']:.5f}"
            text = f"{mark}   {label}"
            if number < count - 1 and number < len(self.plan["segments"]):
                segment = self.plan["segments"][number]
                metres = segment.get("m") or 0
                how = {"line": "prostą linią", "gpx": "wczytany ślad", "mapy": "Mapy.com",
                       "ors": "openrouteservice"}.get(segment.get("engine"), "…wyznaczam" if not point.get("straight")
                                                      else "prosta linia")
                km_text = f"{metres / 1000:.1f}".replace(".", ",")
                text += f"\n      ↓ {km_text} km · {how}" if metres else f"\n      ↓ {how}"
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, number)
            if point.get("straight") and number < count - 1:
                item.setForeground(QColor("#a05a00"))
            self.point_list.addItem(item)
        self.point_list.blockSignals(False)

    def _remember(self):
        self.history.append(copy.deepcopy({k: v for k, v in self.plan.items() if k != "cache"}))
        self.history = self.history[-30:]
        self._dirty = True

    def _refresh(self, route=True):
        self._fill_points()
        self._draw()
        self._summary()
        if route:
            self._route_pending()

    def _route_pending(self):
        todo = rp.pending(self.plan)
        if not todo:
            return
        plan, keys = self.plan, dict(self.keys)
        engine = keys.get("engine", "mapy")

        def work():
            errors = []
            for number in todo:
                try:
                    rp.route_segment(plan, number, keys, engine)
                except rp.PlanError as error:
                    errors.append(str(error))
                except Exception as error:  # noqa: BLE001 — nie wywracamy okna przez jeden odcinek
                    errors.append(f"Nieoczekiwany błąd: {error}")
            return errors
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

    def _finished(self, name, result):
        self._jobs -= 1
        if name == "route":
            self._fill_points()
            self._draw()
            self._summary()
            if result:
                self.status.setText("⚠ " + result[0])
                if "klucza" in result[0]:
                    self._ask_keys(result[0])
            else:
                self.status.setText("Trasa wyznaczona.")
                self._weather_timer.start(800)
        elif name == "weather":
            if isinstance(result, Exception):
                self.weather_info = None
                self.weather_text.setText(f"Pogoda: {result}")
            else:
                self.weather_info = result
                self._show_weather()
            self.status.setText("")
        elif name == "poi":
            if isinstance(result, Exception):
                self.status.setText(f"Ciekawe miejsca: {result}")
                return
            self.pois = result
            self.map.run(f"pois({json.dumps(result)})")
            self.poi_list.clear()
            for poi in result:
                self.poi_list.addItem(f"{poi['icon']}  km {poi['km']:.1f} · {poi['name']} ({poi['kind']}, "
                                      f"{poi['off']} m od trasy)")
            self.poi_list.setVisible(bool(result))
            self.status.setText(f"Ciekawe miejsca przy trasie: {len(result)}." if result else
                                "Nie znaleziono ciekawych miejsc w pasie 300 m.")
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
            self.profile.set_profile([])
            self.engine_info.setText(self._engine_text())
            return
        summ = rp.summary(self.plan)
        self.stat_labels["km"].setText(f"{summ['km']:.1f} km".replace(".", ","))
        self.stat_labels["time"].setText(rp.hours_text(summ["hours"]).replace(" min", ""))
        self.stat_labels["up"].setText(f"↑ {summ['up']} m")
        self.stat_labels["down"].setText(f"↓ {summ['down']} m")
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
        self.profile.set_profile(prof)
        if summ["max"] is not None:
            self.profile_title.setText(f"Profil wysokości   ·   najwyżej {summ['max']} m n.p.m. · najniżej "
                                       f"{summ['min']} m · najbardziej stromo {summ['grade']}%"
                                       + (f" (km {summ['grade_km']:.1f})" if summ["grade_km"] is not None else ""))
        info = rp.day_plan(self.plan, summ)
        if info:
            text = f"Wyjście {info['start']:%H:%M} → powrót ok. {info['back']:%H:%M}"
            if info.get("sunrise"):
                text += f" · słońce {info['sunrise']:%H:%M}–{info['sunset']:%H:%M}"
            if info.get("latest_start") and info["warning"]:
                text += f" · wyjdź najpóźniej {info['latest_start']:%H:%M}"
            self.sun_text.setText(text + (f"\n⚠ {info['warning']}" if info["warning"] else ""))
            self.sun_text.setObjectName("warn" if info["warning"] else "")
            self.sun_text.setStyleSheet("color: #a05a00;" if info["warning"] else "")
        self.engine_info.setText(self._engine_text(summ))

    def _engine_text(self, summ=None):
        if summ and summ["engines"]:
            text = "Trasy: " + ", ".join(summ["engines"]) + " · © OpenStreetMap"
            return text.replace("Trasy: Mapy.com", "Routing by Mapy.com")
        if not (self.keys.get("mapy") or self.keys.get("ors")):
            return "Bez klucza serwisu tras — tylko prosta linia (F1: jak zdobyć darmowy klucz)"
        return ""

    # ------------------------------------------------------------ akcje mapy
    def _map_click(self, lat, lon):
        self._remember()
        previous = self.plan["points"][-1] if self.plan["points"] else None
        if previous is not None:
            previous["straight"] = self.straight_tool
        rp.add_point(self.plan, lat, lon)
        self._refresh()

    def _map_move(self, index, lat, lon):
        if index >= len(self.plan["points"]):
            return
        self._remember()
        rp.move_point(self.plan, index, lat, lon)
        self.plan["points"][index]["name"] = ""
        self._refresh()

    def _map_insert(self, lat, lon):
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
        menu.addAction("Pokaż na mapie", lambda: self.map.run(
            f"go({self.plan['points'][index]['lat']},{self.plan['points'][index]['lon']},15)"))
        menu.addSeparator()
        menu.addAction("Usuń punkt", lambda: self._remove(index))
        from PySide6.QtGui import QCursor
        menu.exec(QCursor.pos())

    def _toggle_straight(self, index, value):
        self._remember()
        rp.set_straight(self.plan, index, value)
        self._refresh()

    def _rename_point(self, index):
        from PySide6.QtWidgets import QInputDialog
        if index < 0 or index >= len(self.plan["points"]):
            return
        text, ok = QInputDialog.getText(self, "Nazwa punktu", "Nazwa (np. Wieża widokowa):",
                                        text=self.plan["points"][index].get("name", ""))
        if ok:
            self.plan["points"][index]["name"] = text.strip()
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
        self.map.run("pois([])")
        self.poi_list.clear()
        self.poi_list.setVisible(False)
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
        self._run("weather", lambda: rp.weather(point["lat"], point["lon"], day, start, end))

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
        text += "<br><span style='color:#8a9298'>Prognoza: Open-Meteo.com</span>"
        self.weather_text.setText(text)

    def _find_poi(self):
        if not any(s.get("points") for s in self.plan["segments"]):
            QMessageBox.information(self, "Ciekawe miejsca", "Najpierw wyznacz trasę.")
            return
        plan = copy.deepcopy({k: v for k, v in self.plan.items() if k != "cache"})
        self._run("poi", lambda: rp.points_of_interest(plan))

    def _poi_clicked(self, item):
        row = self.poi_list.row(item)
        if 0 <= row < len(self.pois):
            poi = self.pois[row]
            self.map.run(f"go({poi['lat']},{poi['lon']},16)")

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
        self._remember()
        if self.plan["points"]:
            self.plan["points"][-1]["straight"] = self.straight_tool
        rp.add_point(self.plan, place["lat"], place["lon"], name=place["name"])
        self.map.run(f"go({place['lat']},{place['lon']},14)")
        self.search.clear()
        self._refresh()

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
        name = self._default_name()
        safe = "".join(c for c in name if c not in '<>:"/\\|?*').strip() or "plan"
        path, _f = QFileDialog.getSaveFileName(self, "Zapisz PDF planu",
                                               str(Path.home() / f"{self.plan['day']} - {safe}.pdf"), "PDF (*.pdf)")
        if not path:
            return
        try:
            write_pdf(path, self.plan, name, self.map.grab().toImage(), self.profile.grab().toImage(),
                      self.weather_info, self.pois, self.version)
        except Exception as error:  # noqa: BLE001
            QMessageBox.warning(self, "PDF", f"Nie udało się zapisać PDF: {error}")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def reject(self):  # noqa: D401 — pytanie o niezapisany plan
        if self._dirty and any(s.get("points") for s in self.plan["segments"]):
            answer = QMessageBox.question(self, "Zaplanuj wycieczkę", "Zapisać plan na liście wycieczek?",
                                          QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                          | QMessageBox.StandardButton.Cancel)
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Save:
                self._save()
        self.map.close_bridge()
        super().reject()


def plan_html(plan, name, weather_info=None, pois=(), version=""):
    """Treść PDF planu (bez Qt — testowalna)."""
    e = html.escape
    summ = rp.summary(plan)
    info = rp.day_plan(plan, summ)
    out = [f"<h1>{e(name)}</h1>",
           f"<p class='muted'>{e(rp.MODES[plan['mode']]['label'])} · {info['day']:%d.%m.%Y} · GPS Renamer {e(version)}</p>",
           "<table class='stats'><tr>"
           f"<td><b>{summ['km']:.1f} km</b><br>długość</td><td><b>{e(rp.hours_text(summ['hours']))}</b><br>czas</td>"
           f"<td><b>↑ {summ['up']} m</b><br>podejścia</td><td><b>↓ {summ['down']} m</b><br>zejścia</td></tr></table>",
           f"<p>Wyjście {info['start']:%H:%M} → powrót ok. {info['back']:%H:%M}"
           + (f" · wschód {info['sunrise']:%H:%M}, zachód {info['sunset']:%H:%M}" if info.get("sunrise") else "")
           + "</p>"]
    if info.get("warning"):
        out.append(f"<p class='warn'>⚠ {e(info['warning'])}</p>")
    if weather_info:
        out.append(f"<p><b>Pogoda:</b> {e(rp.weather_text(weather_info))}"
                   + (f"<br>⚠ {e('; '.join(weather_info['advice']))}" if weather_info.get("advice") else "") + "</p>")
    if summ["surfaces"]:
        out.append("<p><b>Nawierzchnie:</b> " + e(" · ".join(f"{rp.SURFACE_LABELS.get(g, g)} {p}%"
                                                             for g, p in summ["surfaces"].items())) + "</p>")
    out.append("<p><img src='map.png' width='640'></p><p><img src='profile.png' width='640'></p>")
    out.append("<h2>Punkty trasy</h2><table class='list'><tr><th>#</th><th>Punkt</th><th>km</th><th>odcinek</th></tr>")
    km = 0.0
    count = len(plan["points"])
    for number, point in enumerate(plan["points"]):
        mark = "A" if number == 0 else ("B" if number == count - 1 else str(number))
        segment = plan["segments"][number] if number < len(plan["segments"]) else None
        how = {"line": "prostą linią", "gpx": "ślad GPX"}.get(segment.get("engine"), "po drogach") if segment else ""
        label = point.get("name") or f"{point['lat']:.5f}, {point['lon']:.5f}"
        out.append(f"<tr><td>{mark}</td><td>{e(label)}</td><td>{km:.1f}</td><td>{e(how)}</td></tr>")
        km += (segment.get("m") or 0) / 1000 if segment else 0
    out.append("</table>")
    if pois:
        out.append("<h2>Ciekawe miejsca przy trasie</h2><table class='list'>")
        for poi in pois:
            out.append(f"<tr><td>km {poi['km']:.1f}</td><td>{e(poi['name'])}</td><td>{e(poi['kind'])}</td>"
                       f"<td>{poi['off']} m od trasy</td></tr>")
        out.append("</table>")
    out.append("<p class='muted'>Trasa: " + e(", ".join(summ["engines"]) or "rysowana ręcznie")
               + " · dane © OpenStreetMap · pogoda Open-Meteo.com</p>")
    style = ("<style>body{font-family:'Segoe UI';font-size:10pt} h1{font-size:16pt;margin:0} h2{font-size:12pt}"
             ".muted{color:#6b737a}.warn{color:#a05a00} table.stats td{padding:4px 18px 4px 0}"
             "table.list{border-collapse:collapse} table.list td,table.list th{border-bottom:1px solid #ddd;"
             "padding:3px 8px;text-align:left}</style>")
    return "<html><head>" + style + "</head><body>" + "".join(out) + "</body></html>"


def write_pdf(path, plan, name, map_image, profile_image, weather_info=None, pois=(), version=""):
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter, QTextDocument
    from PySide6.QtCore import QMarginsF
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter)
    writer.setResolution(110)
    document = QTextDocument()
    document.addResource(QTextDocument.ResourceType.ImageResource, QUrl("map.png"), map_image)
    document.addResource(QTextDocument.ResourceType.ImageResource, QUrl("profile.png"), profile_image)
    document.setHtml(plan_html(plan, name, weather_info, pois, version))
    document.setPageSize(QRectF(0, 0, writer.width(), writer.height()).size())
    document.print_(writer)
