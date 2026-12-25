# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: ekran trybu Wycieczki — lista wycieczek z importem (Strava ZIP, Polar, Intervals, Garmin/Google ZIP,
GPX/FIT/TCX, wycieczka ze zdjęć), mapa wycieczki z kropkami zdjęć (przeciąganie po trasie), pasek miniatur,
ulubione (okładka), zegar aparatu, podgląd i zmiana nazw z cofaniem, eksport KML/GPX, opis do Intervals.icu.
Logika bez Qt: trips.py, place_names.py, photo_xmp.py."""
import json
import os
from datetime import datetime
from pathlib import Path
from threading import Thread

from PySide6.QtCore import QDateTime, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDateTimeEdit, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSizePolicy,
                               QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

import trips as core
from qt_help import help_button
from modes import MODES
from web_map import leaflet_head

try:
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:  # pragma: no cover — bez Qt WebEngine mapa w przeglądarce
    QWebEngineView = None

ACC = MODES["trips"]["accent"]
SOFT = MODES["trips"]["soft"]
TRIPS_STYLE = f"""
QWidget#tripsPage {{ background: #f4f5f7; }}
QFrame#bar, QFrame#card {{ background: white; border: 1px solid #e3e5e7; border-radius: 6px; }}
QFrame#bar QLabel, QFrame#card QLabel {{ background: transparent; border: none; }}
QLabel#brand {{ font-size: 13pt; font-weight: 600; color: #1d2125; }}
QLabel#brandSub {{ color: #8a9298; }}
QLabel#cardTitle {{ font-weight: 600; }}
QLabel#tripTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#muted, QLabel#hint {{ color: #6b737a; }}
QLabel#hello {{ font-size: 15pt; font-weight: 300; }}
QPushButton {{ min-height: 26px; padding: 2px 14px; border: 1px solid #c3c7cb; border-radius: 3px; background: white; }}
QPushButton:hover {{ border-color: {ACC}; }}
QPushButton:disabled {{ color: #a3a9ae; border-color: #e1e3e5; }}
QPushButton#accent {{ background: {ACC}; border-color: {ACC}; color: white; font-weight: 600; }}
QPushButton#accent:disabled {{ background: #a9c9b8; border-color: #a9c9b8; }}
QPushButton#big {{ min-height: 40px; font-size: 10.5pt; }}
QPushButton#link {{ border: none; background: transparent; color: #4b545c; padding: 2px 8px; }}
QPushButton#link:hover {{ color: {ACC}; text-decoration: underline; }}
QListWidget#tripList {{ border: none; background: white; outline: 0; }}
QListWidget#tripList::item {{ border-bottom: 1px solid #eef0f2; }}
QListWidget#tripList::item:selected {{ background: {SOFT}; border-left: 3px solid {ACC}; color: #1d2125; }}
QListWidget#strip {{ border: none; background: white; outline: 0; }}
QListWidget#strip::item {{ color: #4b545c; border-radius: 3px; padding: 2px; }}
QListWidget#strip::item:selected {{ background: {SOFT}; color: #1d2125; border: 2px solid {ACC}; }}
QFrame#shiftBar {{ background: #fff8dc; border: 1px solid #e0a100; border-radius: 3px; }}
QFrame#shiftBar QLabel {{ background: transparent; border: none; }}
"""


def _plural(count, one, few, many):
    if count == 1:
        return one
    return few if 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14 else many


def _km(value):
    return f"{value:.1f} km".replace(".", ",")


def _hours(value):
    return f"{int(value)} h {int(round(value * 60)) % 60:02d} min" if value >= 1 else f"{int(round(value * 60))} min"


def line_pixmap(lines, size=QSize(54, 40), color=ACC, dashed=False):
    """Mały obrazek śladu wycieczki (gdy nie ma jeszcze zdjęć na okładkę)."""
    pixmap = QPixmap(size)
    pixmap.fill(QColor("#e8eedf"))
    points = [p for line in lines for p in line]
    if len(points) >= 2:
        lats, lons = [p[0] for p in points], [p[1] for p in points]
        span = max(max(lats) - min(lats), (max(lons) - min(lons)) * 0.65, 1e-6)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color), 2)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        width, height = size.width() - 8, size.height() - 8
        for line in lines:
            xy = [(4 + (lon - min(lons)) * 0.65 / span * width, 4 + (max(lats) - lat) / span * height)
                  for lat, lon in line]
            for (x1, y1), (x2, y2) in zip(xy, xy[1:]):
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        painter.end()
    return pixmap


def mode_pill(current, callback):
    """Przełącznik trybów „Wycieczki | Teren” (dobrze widoczny, na górnym pasku)."""
    box = QWidget()
    row = QHBoxLayout(box)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    accent = MODES[current]["accent"]
    box.setStyleSheet(f"QPushButton#pillOn {{ background: {accent}; border: 1px solid {accent}; color: white; "
                      "font-weight: 600; border-radius: 13px; padding: 3px 22px; min-height: 20px; }"
                      "QPushButton#pillOff { background: #f2f4f6; border: 1px solid #c3c7cb; color: #4b545c; "
                      "border-radius: 13px; padding: 3px 22px; min-height: 20px; }"
                      "QPushButton#pillOff:hover { border-color: #6b737a; color: #1d2125; }")
    for key in ("trips", "terrain"):
        button = QPushButton(MODES[key]["title"])
        button.setObjectName("pillOn" if key == current else "pillOff")
        button.setMinimumWidth(110)
        if key != current:
            button.clicked.connect(lambda _c=False, k=key: callback(k))
        button.setToolTip({"trips": "Wycieczki: trasy z zegarka i zdjęcia na trasie, ulubione, ładne nazwy.",
                           "terrain": "Teren: inwentaryzacja — adresy PRG, lista budynków, Excel, QGIS."}[key])
        row.addWidget(button)
    return box


# --------------------------------------------------------------------------- mapa
MAP_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
LEAFLET
<style>html,body,#m{margin:0;height:100%;font:12px "Segoe UI",sans-serif}
.ph{width:12px;height:12px;border-radius:50%;background:#e0a100;border:2px solid #fff;box-shadow:0 1px 3px rgba(0,0,0,.4);
box-sizing:content-box}.ph.unc{background:#fff;border:2px dashed #c0392b}.ph.fav{background:#f2b705}
.ph.sel{width:16px;height:16px;background:ACC;outline:2px solid ACC}
.star{position:absolute;left:-1px;top:-15px;color:#f2b705;font-size:14px;text-shadow:0 0 2px #000}
.cam{font-size:15px}</style></head><body><div id="m"></div><script>
const D=DATA;const map=L.map('m');
const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap'});
const topo=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Esri'});
const aerial=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Esri'});
const orto=L.tileLayer.wms('https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution',{layers:'Raster',format:'image/jpeg',maxZoom:20,attribution:'Geoportal'});
const cyclosm=L.tileLayer('https://{s}.tile-cyclosm.openstreetmap.fr/cyclosm/{z}/{x}/{y}.png',{maxZoom:20,subdomains:'abc',attribution:'CyclOSM · © OpenStreetMap'});
const bike=L.tileLayer('https://tile.waymarkedtrails.org/cycling/{z}/{x}/{y}.png',{maxNativeZoom:18,maxZoom:20,opacity:0.8,attribution:'Szlaki: waymarkedtrails.org · © OpenStreetMap'});
const hike=L.tileLayer('https://tile.waymarkedtrails.org/hiking/{z}/{x}/{y}.png',{maxNativeZoom:18,maxZoom:20,opacity:0.8,attribution:'Szlaki: waymarkedtrails.org · © OpenStreetMap'});
osm.addTo(map);L.control.layers({'Mapa (OpenStreetMap)':osm,'Mapa rowerowa (CyclOSM)':cyclosm,'Mapa turystyczna (Esri)':topo,'Zdjęcie lotnicze (Esri)':aerial,'Ortofotomapa (Geoportal)':orto},{'Szlaki rowerowe':bike,'Szlaki piesze':hike}).addTo(map);
const bounds=[];
(D.plan||[]).forEach(l=>{if(l.length<2)return;L.polyline(l,{color:'#5b6770',weight:4,opacity:.7,dashArray:'2 8'}).addTo(map).bindTooltip('plan');l.forEach(p=>bounds.push(p));});
D.lines.forEach(l=>{if(l.length<2)return;L.polyline(l,{color:'ACC',weight:4,opacity:.85,dashArray:D.dashed?'6 8':null}).addTo(map);l.forEach(p=>bounds.push(p));});
D.lines.forEach(l=>{if(!l.length)return;L.circleMarker(l[0],{radius:6,color:'ACC',fillColor:'ACC',fillOpacity:1}).addTo(map);
L.circleMarker(l[l.length-1],{radius:6,color:'ACC',fillColor:'#fff',fillOpacity:1,weight:3}).addTo(map);});
const M=[];let SEL=-1;
function ic(p,sel){return L.divIcon({className:'',iconSize:[16,16],iconAnchor:[8,8],
 html:'<div class="ph'+(p.u?' unc':'')+(p.f?' fav':'')+(sel?' sel':'')+'"></div>'+(p.f?'<span class="star">★</span>':'')});}
D.photos.forEach((p,i)=>{if(p.lat==null)return;const m=L.marker([p.lat,p.lon],{icon:ic(p,false),draggable:D.drag,title:p.t});
m.on('click',()=>console.log('GPSR|pick|'+i));
m.on('dragend',e=>{const ll=e.target.getLatLng();console.log('GPSR|drag|'+i+'|'+ll.lat+'|'+ll.lng);});
m.addTo(map);M[i]=m;bounds.push([p.lat,p.lon]);});
let moved=false;['mousedown','wheel','keydown','touchstart'].forEach(e=>document.addEventListener(e,()=>{moved=true;},{capture:true,passive:true}));
function fit(){map.invalidateSize({animate:false});if(bounds.length)map.fitBounds(bounds,{padding:[30,30],maxZoom:17,animate:false});else map.setView([52.1,19.4],6);}
fit();window.addEventListener('resize',()=>{if(!moved)fit();});
function select(i){if(SEL>=0&&M[SEL])M[SEL].setIcon(ic(D.photos[SEL],false));SEL=i;if(M[i]){M[i].setIcon(ic(D.photos[i],true));
M[i].setZIndexOffset(1000);if(!map.getBounds().contains(M[i].getLatLng()))map.panTo(M[i].getLatLng());}}
function moveTo(i,lat,lon,u){D.photos[i].lat=lat;D.photos[i].lon=lon;D.photos[i].u=u;if(M[i]){M[i].setLatLng([lat,lon]);M[i].setIcon(ic(D.photos[i],i==SEL));}}
function setFav(i,f){D.photos[i].f=f;if(M[i])M[i].setIcon(ic(D.photos[i],i==SEL));}
</script></body></html>"""


if QWebEngineView is not None:
    class _MapPage(QWebEnginePage):
        def __init__(self, parent, handler):
            super().__init__(parent)
            self.handler = handler

        def javaScriptConsoleMessage(self, _level, message, _line, _source):  # noqa: N802
            if message.startswith("GPSR|"):
                self.handler(message.split("|")[1:])


class TripMap(QWidget):
    """Mapa wycieczki w oknie (Qt WebEngine). picked(i), dragged(i, lat, lon)."""
    picked = Signal(int)
    dragged = Signal(int, float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.view, self._bridge, self._count = None, None, 0
        if QWebEngineView is not None:
            self.view = QWebEngineView()
            self.view.setPage(_MapPage(self.view, self._message))
            self.view.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
            layout.addWidget(self.view)
        else:
            label = QLabel("Mapa w oknie wymaga Qt WebEngine.")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)

    def _message(self, parts):
        try:
            if parts[0] == "pick":
                self.picked.emit(int(parts[1]))
            elif parts[0] == "drag":
                self.dragged.emit(int(parts[1]), float(parts[2]), float(parts[3]))
        except (IndexError, ValueError):
            pass

    def show_trip(self, lines, photos, dashed=False, drag=False, plan=None):
        data = {"lines": lines, "dashed": dashed, "drag": drag, "photos": photos, "plan": plan or []}
        html = MAP_HTML.replace("ACC", ACC).replace("DATA", json.dumps(data)).replace("LEAFLET", leaflet_head(), 1)
        if self.view is None:
            return
        if self._bridge is None:
            try:
                from map_bridge import MapBridge
                self._bridge = MapBridge()
                self._bridge.start()
            except Exception:
                self._bridge = False
        self._count += 1
        if self._bridge:
            self.view.setUrl(QUrl(self._bridge.serve_page(html) + f"&n={self._count}"))
        else:
            self.view.setHtml(html, QUrl("https://localhost/"))

    def run(self, script):
        if self.view is not None:
            self.view.page().runJavaScript(script)

    def close_bridge(self):
        if self._bridge:
            try:
                self._bridge.stop()
            except Exception:
                pass
            self._bridge = None


# --------------------------------------------------------------------------- okna pomocnicze
class FoldersDialog(QDialog):
    """Foldery ze zdjęciami (aparat, telefon…) — wskazane raz; program sam szuka w nich zdjęć z wycieczki."""

    def __init__(self, parent, folders):
        super().__init__(parent)
        self.setWindowTitle("Foldery ze zdjęciami")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        hint = QLabel("Wskaż raz foldery, do których trafiają zdjęcia z aparatu i telefonu (także z podfolderami). "
                      "Program sam znajdzie w nich zdjęcia z czasu wycieczki (±2 godziny).")
        hint.setWordWrap(True)
        hint.setObjectName("hint")
        layout.addWidget(hint)
        self.list = QListWidget()
        self.list.addItems(folders)
        layout.addWidget(self.list)
        row = QHBoxLayout()
        add = QPushButton("+ Dodaj folder…")
        add.clicked.connect(self._add)
        remove = QPushButton("Usuń z listy")
        remove.clicked.connect(lambda: [self.list.takeItem(self.list.row(i)) for i in self.list.selectedItems()])
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch(1)
        layout.addLayout(row)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton(help_button(self, "Pierwsza wycieczka"), QDialogButtonBox.ButtonRole.HelpRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _add(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder ze zdjęciami")
        if folder and folder not in self.folders():
            self.list.addItem(os.path.normpath(folder))

    def folders(self):
        return [self.list.item(i).text() for i in range(self.list.count())]


class ClockDialog(QDialog):
    """Zegar aparatu: o ile minut przesunąć wszystkie zdjęcia z danego aparatu."""

    def __init__(self, parent, cameras, offsets):
        super().__init__(parent)
        self.setWindowTitle("Zegar aparatu")
        layout = QVBoxLayout(self)
        hint = QLabel("Gdy zegar aparatu spieszy się albo spóźnia, przesuń wszystkie jego zdjęcia.\n"
                      "Plus = zdjęcia trafią dalej na trasie (później).")
        hint.setObjectName("hint")
        layout.addWidget(hint)
        form = QFormLayout()
        self.spins = {}
        for camera, count in cameras.items():
            spin = QSpinBox()
            spin.setRange(-24 * 60, 24 * 60)
            spin.setSuffix(" min")
            spin.setValue(round(offsets.get(camera, 0) / 60))
            form.addRow(f"{camera or 'Aparat bez nazwy'} ({count} zdj.)", spin)
            self.spins[camera] = spin
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton(help_button(self, "Zegar aparatu"), QDialogButtonBox.ButtonRole.HelpRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        return {camera: spin.value() * 60 for camera, spin in self.spins.items() if spin.value()}


class RangeDialog(QDialog):
    """Ręczny zakres dat wycieczki (np. wycieczka wielodniowa, zdjęcia przed startem zegarka)."""

    def __init__(self, parent, start, end):
        super().__init__(parent)
        self.setWindowTitle("Zakres wycieczki")
        form = QFormLayout(self)
        self.start, self.end = QDateTimeEdit(), QDateTimeEdit()
        for edit, value in ((self.start, start), (self.end, end)):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd HH:mm")
            edit.setDateTime(QDateTime(value) if value else QDateTime.currentDateTime())
        form.addRow("Początek", self.start)
        form.addRow("Koniec", self.end)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton(help_button(self, "Więcej"), QDialogButtonBox.ButtonRole.HelpRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def values(self):
        return self.start.dateTime().toPython(), self.end.dateTime().toPython()


class PreviewDialog(QDialog):
    """Podgląd przed zmianą nazw: kilka par „stara → nowa”, zdjęcia bez miejsca, „Wszystko można cofnąć”."""

    def __init__(self, parent, plan, settings, rebuild):
        super().__init__(parent)
        self.setWindowTitle("Nadaj nazwy zdjęciom")
        self.setMinimumWidth(720)
        self.plan, self.rebuild = plan, rebuild
        layout = QVBoxLayout(self)
        self.head = QLabel()
        self.head.setObjectName("cardTitle")
        layout.addWidget(self.head)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMinimumHeight(220)
        layout.addWidget(self.text)
        self.camera = QCheckBox("+ aparat w nazwie (przydaje się, gdy zdjęcia są z telefonu i z aparatu)")
        self.camera.setChecked(bool(settings.get("trip_name_camera")))
        self.camera.toggled.connect(self._refresh)
        layout.addWidget(self.camera)
        self.xmp = QCheckBox("Zapisz w zdjęciu ulubione (5 gwiazdek) i oryginalną nazwę pliku")
        self.xmp.setChecked(settings.get("trip_write_xmp", False))
        layout.addWidget(self.xmp)
        undo = QLabel("Wszystko można cofnąć przyciskiem „Cofnij nazwy”.")
        undo.setObjectName("hint")
        layout.addWidget(undo)
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Zmień nazwy", QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok.setObjectName("accent")
        buttons.addButton("Anuluj", QDialogButtonBox.ButtonRole.RejectRole)
        buttons.addButton(help_button(self, "Nazwy"), QDialogButtonBox.ButtonRole.HelpRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh()

    def _refresh(self, *_args):
        self.plan = self.rebuild(self.camera.isChecked())
        summary = core.plan_summary(self.plan)
        cameras = len({Path(s["old"]).parent for s in self.plan})
        self.head.setText(f"Nowe nazwy: {summary['changes']} "
                          f"{_plural(summary['changes'], 'zdjęcie', 'zdjęcia', 'zdjęć')}"
                          + (f" · bez zmian: {summary['same']}" if summary["same"] else "")
                          + (f" · bez miejsca (stara nazwa): {summary['missing']}" if summary["missing"] else "")
                          + (f" · folderów: {cameras}" if cameras > 1 else ""))
        lines = [f"{Path(s['old']).name}  →  {Path(s['new']).name}" for s in self.plan if s["old"] != s["new"]]
        missing = [Path(s["old"]).name for s in self.plan if s["missing"]]
        text = "\n".join(lines[:12]) + (f"\n… i {len(lines) - 12} więcej" if len(lines) > 12 else "")
        if missing:
            text += ("\n\nBez miejsca — zostają ze starą nazwą (brak GPS i trasy albo brak internetu; możesz je "
                     "przeciągnąć na trasę):\n" + ", ".join(missing[:15]))
        self.text.setPlainText(text or "Wszystkie zdjęcia mają już takie nazwy.")
        self.ok.setEnabled(bool(lines))


class TripSettingsDialog(QDialog):
    """17.0: Ustawienia trybu Wycieczki — zawsze pod ręką (po kreatorze): źródła tras, foldery, nazwy."""

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setWindowTitle("Ustawienia — Wycieczki")
        self.setMinimumWidth(780)
        settings = page.settings()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 14)
        layout.setSpacing(12)

        def card(title):
            frame = QFrame()
            frame.setObjectName("card")
            box = QVBoxLayout(frame)
            box.setContentsMargins(14, 10, 14, 12)
            label = QLabel(title)
            label.setObjectName("cardTitle")
            box.addWidget(label)
            layout.addWidget(frame)
            return box

        box = card("Źródła tras")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        self.status = {}
        rows = (("Intervals.icu", "Intervals", "Garmin, Suunto, Coros, Huawei…", page._accounts),
                ("Polar Flow", "Polar", "zegarki Polar", page._accounts),
                ("Strava", "", "archiwum ZIP z konta", page._import_archive),
                ("Garmin / Google", "", "archiwum ZIP z konta", page._import_archive),
                ("Plik trasy", "", "GPX, FIT, TCX", page._import_files))
        for number, (title, key, text, slot) in enumerate(rows):
            name = QLabel(f"<b>{title}</b>")
            grid.addWidget(name, number, 0)
            info = QLabel(text)
            info.setObjectName("muted")
            grid.addWidget(info, number, 1)
            state = QLabel()
            grid.addWidget(state, number, 2)
            if key:
                self.status[key] = state
            button = QPushButton("Połącz…" if key else "Wczytaj…")
            button.clicked.connect(lambda _c=False, f=slot: (f(), self._refresh()))
            grid.addWidget(button, number, 3)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)

        box = card("Foldery ze zdjęciami")
        self.folders = QListWidget()
        self.folders.addItems(settings.get("photo_folders") or [])
        self.folders.setMaximumHeight(90)
        box.addWidget(self.folders)
        row = QHBoxLayout()
        add = QPushButton("+ Dodaj folder…")
        add.clicked.connect(self._add_folder)
        remove = QPushButton("Usuń z listy")
        remove.clicked.connect(lambda: [self.folders.takeItem(self.folders.row(i))
                                        for i in self.folders.selectedItems()])
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch(1)
        box.addLayout(row)

        box = card("Nazwy plików i opis")
        self.checks = {}
        for key, text, default in (
                ("trip_online", "Szukaj nazw miejsc w internecie (rejestr nazw PRNG, OpenStreetMap)", True),
                ("trip_name_camera", "Dodawaj aparat do nazwy pliku", False),
                ("trip_write_xmp", "Zapisuj w zdjęciu ulubione (5 gwiazdek) i oryginalną nazwę pliku", False),
                ("trip_auto_intervals", "Po nadaniu nazw wysyłaj opis wycieczki do Intervals.icu", False)):
            check = QCheckBox(text)
            check.setChecked(bool(settings.get(key, default)))
            box.addWidget(check)
            self.checks[key] = check

        row = QHBoxLayout()
        wizard = QPushButton("Pierwsze kroki (kreator)…")
        wizard.clicked.connect(lambda: (self._save(), self.accept(), page.run_welcome()))
        row.addWidget(wizard)
        foreign = QPushButton("Dane zagraniczne…")
        foreign.setToolTip("Adresy i nazwy miejsc poza Polską: co pobrać, ile zajmuje i gdzie leży na dysku")
        foreign.clicked.connect(self._foreign)
        row.addWidget(foreign)
        poland = QPushButton("Adresy w Polsce…")  # 19.01
        poland.setToolTip("Rejestr adresów PRG: z kiedy są dane województw, czy są nowsze i odświeżanie")
        poland.clicked.connect(self._poland)
        row.addWidget(poland)
        row.addStretch(1)
        row.addWidget(help_button(self, "Ustawienia Wycieczek"))
        close = QPushButton("Zapisz i zamknij")
        close.setObjectName("accent")
        close.clicked.connect(lambda: (self._save(), self.accept()))
        row.addWidget(close)
        layout.addLayout(row)
        self._refresh()

    def _foreign(self):
        from qt_foreign import ForeignDialog
        ForeignDialog(self, self.page.settings, self.page.save_setting).exec()

    def _poland(self):
        from prg_regions import data_directory
        from qt_prg import PrgDialog
        PrgDialog(self, data_directory(), self.page.settings, self.page.save_setting).exec()

    def _refresh(self):
        names = self.page.connected()
        for key, label in self.status.items():
            on = key in names
            label.setText("● połączone" if on else "niepołączone")
            label.setStyleSheet(f"color: {ACC}; font-weight: 600;" if on else "color: #8a9298;")

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder ze zdjęciami")
        if folder:
            folder = os.path.normpath(folder)
            if folder not in [self.folders.item(i).text() for i in range(self.folders.count())]:
                self.folders.addItem(folder)

    def _save(self):
        folders = [self.folders.item(i).text() for i in range(self.folders.count())]
        changed = folders != (self.page.settings().get("photo_folders") or [])
        self.page.save_setting("photo_folders", folders)
        for key, check in self.checks.items():
            self.page.save_setting(key, check.isChecked())
        if changed:
            self.page.rescan()


# --------------------------------------------------------------------------- ekran Wycieczki
class TripsPage(QWidget):
    """Ekran startowy trybu Wycieczki. settings() → dict, save_setting(klucz, wartość), prg_databases() → bazy,
    switch_mode(klucz), show_help(), show_about()."""

    def __init__(self, *, settings, save_setting, prg_databases, switch_mode, show_help, show_about, version):
        super().__init__()
        self.setObjectName("tripsPage")
        self.setStyleSheet(TRIPS_STYLE)
        self.settings, self.save_setting, self.prg_databases = settings, save_setting, prg_databases
        self.switch_mode, self.show_help, self.show_about = switch_mode, show_help, show_about
        self.store = core.TripStore()
        self.index = core.PhotoIndex()
        self.trip, self.track, self.entries, self.placed = None, None, [], []
        self._last_shift = None
        self._thumbs = {}
        self._jobs = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 6)
        outer.setSpacing(10)
        self.version = version
        outer.addWidget(self._header(version))
        body = QHBoxLayout()
        body.setSpacing(14)
        outer.addLayout(body, 1)
        body.addLayout(self._left(), 0)
        self.right = QStackedWidget()
        self.right.addWidget(self._empty_state())
        self.right.addWidget(self._detail())
        body.addWidget(self.right, 1)
        foot = QHBoxLayout()
        self.status = QLabel(MODES["trips"]["hint"])
        self.status.setObjectName("muted")
        foot.addWidget(self.status, 1)
        copyright_label = QLabel("© 2026 Rafał Kotyła · GNU GPL v3")
        copyright_label.setObjectName("muted")
        foot.addWidget(copyright_label)
        outer.addLayout(foot)
        restored = core.recover_journal()  # zmiana nazw przerwana np. wyłączeniem komputera
        if restored:
            self.status.setText(f"Poprzednia zmiana nazw została przerwana — przywrócono nazwy {restored} plików.")
        if self.store.damaged:
            self.status.setText(f"Lista wycieczek była uszkodzona — odłożono ją jako {Path(self.store.damaged).name} "
                                "(kopia poprzedniej wersji: wycieczki.bak).")
        self._thumb_timer = QTimer(self)
        self._thumb_timer.timeout.connect(self._apply_thumbs)
        self.refresh_list()
        QTimer.singleShot(400, self.rescan)

    # ---------------------------------------------------------------- układ
    def _header(self, version):
        bar = QFrame()
        bar.setObjectName("bar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 8, 10, 8)
        brand = QLabel("GPS Renamer")
        brand.setObjectName("brand")
        row.addWidget(brand)
        sub = QLabel(f"{MODES['trips']['subtitle']} · {version}")
        sub.setObjectName("brandSub")
        row.addWidget(sub)
        row.addStretch(1)
        row.addWidget(mode_pill("trips", self.switch_mode))
        row.addStretch(1)
        plan = QPushButton("🗺 Zaplanuj wycieczkę")
        plan.setObjectName("accent")
        plan.setToolTip("Zaplanuj trasę jak w Mapy.com: start, punkty, meta, profil wysokości, pogoda, GPX na zegarek")
        plan.clicked.connect(lambda: self.plan_trip())
        row.addWidget(plan)
        settings = QPushButton("⚙ Ustawienia")
        settings.setToolTip("Źródła tras (Strava, Polar, Intervals, Garmin, Google), foldery ze zdjęciami, nazwy plików")
        settings.clicked.connect(self._settings_dialog)
        row.addWidget(settings)
        for text, slot in (("Pomoc", self.show_help), ("O programie", self.show_about)):
            button = QPushButton(text)
            button.setObjectName("link")
            button.clicked.connect(slot)
            row.addWidget(button)
        return bar

    def _left(self):
        column = QVBoxLayout()
        column.setSpacing(10)
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(420)
        box = QVBoxLayout(card)
        box.setContentsMargins(14, 10, 14, 12)
        title = QLabel("Dodaj wycieczkę")
        title.setObjectName("cardTitle")
        box.addWidget(title)
        grid = QGridLayout()
        grid.setSpacing(8)
        buttons = (("Strava (archiwum ZIP)", self._import_archive, "accent"),
                   ("Polar · Intervals (konto)", self._accounts, "account"),
                   ("Garmin / Google (ZIP)", self._import_archive, ""),
                   ("Plik trasy GPX, FIT, TCX…", self._import_files, ""),
                   ("Wycieczka ze zdjęć…", self._photo_trip, ""),
                   ("Wszystkie wycieczki…", self._history, ""))
        for number, (text, slot, name) in enumerate(buttons):
            button = QPushButton(text)
            if name == "account":
                self.account_btn = button
            elif name:
                button.setObjectName(name)
            button.clicked.connect(slot)
            grid.addWidget(button, number // 2, number % 2)
        box.addLayout(grid)
        self._refresh_accounts()
        column.addWidget(card)
        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(420)
        box = QVBoxLayout(card)
        box.setContentsMargins(0, 8, 0, 0)
        head = QHBoxLayout()
        head.setContentsMargins(14, 0, 14, 4)
        title = QLabel("Ostatnie wycieczki")
        title.setObjectName("cardTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.list_info = QLabel()
        self.list_info.setObjectName("muted")
        head.addWidget(self.list_info)
        box.addLayout(head)
        self.list = QListWidget()
        self.list.setObjectName("tripList")
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setIconSize(QSize(54, 40))
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._list_menu)
        self.list.itemSelectionChanged.connect(self._selected)
        box.addWidget(self.list, 1)
        column.addWidget(card, 1)
        return column

    def _empty_state(self):
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.addStretch(2)
        hello = QLabel("Dzień dobry! Zacznij od wycieczki")
        hello.setObjectName("hello")
        hello.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(hello)
        hint = QLabel("Dodaj trasę z zegarka albo telefonu — program sam znajdzie zdjęcia z tego dnia,\n"
                      "ustawi je na trasie i nada im porządne nazwy, np. 2026-08-14 - Wetlina - Połonina Wetlińska - "
                      "001.jpg.\nNie masz zegarka? Utwórz wycieczkę z samych zdjęć z telefonu (z GPS).\n"
                      "Dopiero planujesz? Ułóż trasę na mapie, sprawdź pogodę i zapisz GPX na zegarek.")
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(hint)
        row = QHBoxLayout()
        row.addStretch(1)
        for text, slot, name in (("Dodaj trasę (konto, ZIP, GPX)", self._add_track_menu, "accent"),
                                 ("Utwórz wycieczkę ze zdjęć", self._photo_trip, ""),
                                 ("🗺 Zaplanuj wycieczkę", lambda: self.plan_trip(), "")):
            button = QPushButton(text)
            button.setObjectName(name or "big")
            if name:
                button.setStyleSheet("min-height: 40px; font-size: 10.5pt;")
            button.setMinimumWidth(250)
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch(1)
        box.addSpacing(10)
        box.addLayout(row)
        folders = QPushButton("Najpierw wskaż foldery ze zdjęciami (aparat, telefon)…")
        folders.setObjectName("link")
        folders.clicked.connect(self._folders)
        box.addWidget(folders, 0, Qt.AlignmentFlag.AlignCenter)
        box.addStretch(3)
        return card

    def _detail(self):
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        head = QHBoxLayout()
        head.setContentsMargins(16, 10, 12, 10)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.title = QLabel()
        self.title.setObjectName("tripTitle")
        self.subtitle = QLabel()
        self.subtitle.setObjectName("muted")
        texts.addWidget(self.title)
        texts.addWidget(self.subtitle)
        head.addLayout(texts, 1)
        self.cover_row = QHBoxLayout()
        self.cover_row.setSpacing(4)
        head.addLayout(self.cover_row)
        self.add_btn = QPushButton("Dodaj zdjęcia z tej wycieczki")
        self.add_btn.setObjectName("accent")
        self.add_btn.clicked.connect(self._add_photos)
        head.addWidget(self.add_btn)
        more = QPushButton("Więcej ▾")
        menu = QMenu(more)
        menu.addAction("Dodaj zdjęcia z dysku…", self._add_photos_manual)
        menu.addAction("Zegar aparatu…", self._clock)
        menu.addAction("Zakres dat wycieczki…", self._range)
        menu.addAction("Zmień nazwę wycieczki…", self._rename_trip)
        menu.addSeparator()
        menu.addAction("Eksport: KML (Google Earth) i GPX…", self._export)
        self.intervals_action = menu.addAction("Wyślij opis do dziennika treningów (Intervals.icu)…", self._intervals)
        menu.aboutToShow.connect(lambda: self.intervals_action.setVisible("Intervals" in self.connected()))
        menu.addSeparator()
        menu.addAction("Usuń zdjęcie z wycieczki", self._remove_photo)
        more.setMenu(menu)
        head.addWidget(more)
        box.addLayout(head)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #eef0f2;")
        box.addWidget(line)
        self.map = TripMap()
        self.map.setMinimumHeight(240)
        self.map.picked.connect(self._pick)
        self.map.dragged.connect(self._dragged)
        box.addWidget(self.map, 1)
        self.shift_bar = QFrame()
        self.shift_bar.setObjectName("shiftBar")
        shift = QHBoxLayout(self.shift_bar)
        shift.setContentsMargins(10, 4, 10, 4)
        self.shift_label = QLabel()
        shift.addWidget(self.shift_label, 1)
        self.shift_all = QPushButton("Przesuń wszystkie z tego aparatu")
        self.shift_all.clicked.connect(self._shift_camera)
        shift.addWidget(self.shift_all)
        undo = QPushButton("Cofnij")
        undo.clicked.connect(self._shift_undo)
        shift.addWidget(undo)
        self.shift_bar.hide()
        box.addWidget(self.shift_bar)
        strip_head = QHBoxLayout()
        strip_head.setContentsMargins(16, 6, 16, 2)
        self.strip_info = QLabel()
        self.strip_info.setObjectName("muted")
        strip_head.addWidget(self.strip_info, 1)
        self.fav_btn = QPushButton("☆ Ulubione")
        self.fav_btn.setToolTip("Ulubione zdjęcie (gwiazdka) — okładka wycieczki. Skrót: klawisz U.")
        self.fav_btn.clicked.connect(self._toggle_favorite)
        strip_head.addWidget(self.fav_btn)
        note = QPushButton("Notatka do zdjęcia…")
        note.clicked.connect(self._note)
        strip_head.addWidget(note)
        box.addLayout(strip_head)
        self.strip = QListWidget()
        self.strip.setObjectName("strip")
        self.strip.setViewMode(QListWidget.ViewMode.IconMode)
        self.strip.setFlow(QListWidget.Flow.LeftToRight)
        self.strip.setWrapping(False)
        self.strip.setMovement(QListWidget.Movement.Static)
        self.strip.setIconSize(QSize(84, 60))
        self.strip.setGridSize(QSize(96, 86))
        self.strip.setFixedHeight(104)
        self.strip.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.strip.itemSelectionChanged.connect(self._strip_selected)
        self.strip.itemDoubleClicked.connect(lambda item: QDesktopServices.openUrl(
            QUrl.fromLocalFile(item.data(Qt.ItemDataRole.UserRole))))
        box.addWidget(self.strip)
        self.stats = QLabel()
        self.stats.setObjectName("muted")
        self.stats.setContentsMargins(16, 2, 16, 2)
        box.addWidget(self.stats)
        act = QHBoxLayout()
        act.setContentsMargins(16, 8, 16, 10)
        self.example = QLabel()
        self.example.setObjectName("hint")
        act.addWidget(self.example, 1)
        self.undo_btn = QPushButton("Cofnij nazwy")
        self.undo_btn.clicked.connect(self._undo_names)
        act.addWidget(self.undo_btn)
        self.approve_btn = QPushButton("Zatwierdź i nadaj nazwy")
        self.approve_btn.setObjectName("accent")
        self.approve_btn.setMinimumWidth(230)
        self.approve_btn.clicked.connect(self._approve)
        act.addWidget(self.approve_btn)
        box.addLayout(act)
        return card

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_U and self.strip.currentItem() is not None:
            self._toggle_favorite()
        else:
            super().keyPressEvent(event)

    # ---------------------------------------------------------------- lista wycieczek
    def refresh_list(self, select=None):
        current = select or (self.trip["id"] if self.trip else None)
        self.list.blockSignals(True)
        self.list.clear()
        chosen = None
        for trip in self.store.trips:
            start = core._dt(trip["start"])
            count = len(trip["photos"])
            state = "nazwy nadane" if trip.get("named") else ("w toku" if count else "bez zdjęć")
            what = " · ".join(part for part in (core.day_text(start), trip.get("kind") or "",
                                                _km(trip["km"]) if trip["km"] else "") if part)
            photos = f"{count} {_plural(count, 'zdjęcie', 'zdjęcia', 'zdjęć')}" if count else ""
            item = QListWidgetItem(f"{core.display_name(trip)}\n{what}" + (f"\n{photos} · {state}" if photos else ""))
            item.setData(Qt.ItemDataRole.UserRole, trip["id"])
            item.setSizeHint(QSize(400, 62))
            cover = core.cover(trip, 1)
            thumb = core.thumbnail(cover[0], size=(108, 80)) if cover else None
            item.setIcon(QIcon(QPixmap(str(thumb)) if thumb else line_pixmap(trip["lines"],
                                                                             dashed=trip.get("from_photos"))))
            self.list.addItem(item)
            if trip["id"] == current:
                chosen = item
        self.list.blockSignals(False)
        year = datetime.now().year
        this_year = sum(1 for t in self.store.trips if t["start"][:4] == str(year))
        self.list_info.setText(f"{len(self.store.trips)} · w {year}: {this_year}" if self.store.trips else "")
        if chosen is None and self.list.count():
            chosen = self.list.item(0)
        if chosen is not None:
            self.list.setCurrentItem(chosen)
        else:
            self.trip = None
            self.right.setCurrentIndex(0)

    def _selected(self):
        items = self.list.selectedItems()
        if len(items) != 1:
            return
        trip = self.store.get(items[0].data(Qt.ItemDataRole.UserRole))
        if trip is not None and (self.trip is None or trip["id"] != self.trip["id"]):
            self.open_trip(trip)

    def _list_menu(self, point):
        items = self.list.selectedItems()
        if not items:
            return
        menu = QMenu(self)
        if len(items) > 1:
            menu.addAction(f"Połącz zaznaczone ({len(items)}) w jedną wycieczkę", self._merge)
        else:
            menu.addAction("Zmień nazwę…", self._rename_trip)
            menu.addAction("Zakres dat…", self._range)
            trip = self.store.get(items[0].data(Qt.ItemDataRole.UserRole))
            if trip and trip.get("plan"):
                menu.addAction("Edytuj plan…", lambda: self.plan_trip(trip))
            elif trip:
                plans = [t for t in self.store.trips if t.get("plan")]
                compare = menu.addMenu("Porównaj z planem")
                compare.setEnabled(bool(plans))
                for planned in plans[:30]:
                    compare.addAction(core.display_name(planned), lambda p=planned, t=trip: self._compare(t, p))
                if trip.get("compare_plan"):
                    compare.addSeparator()
                    compare.addAction("Bez porównania", lambda t=trip: self._compare(t, None))
        menu.addAction("Usuń z listy (pliki zostają)", self._remove_trips)
        menu.exec(self.list.mapToGlobal(point))

    # ---------------------------------------------------------------- 18.0: planowanie
    def plan_trip(self, trip=None):
        from qt_planner import PlannerDialog, choose_mode
        plan = trip.get("plan") if trip else None
        if not plan:  # 19.0: najpierw pytanie o sposób podróży
            mode = choose_mode(self)
            if not mode:
                return
            from route_planner import new_plan
            plan = new_plan(mode)
        dialog = PlannerDialog(self, plan=plan, on_save=self._save_plan,
                               version=self.version)
        dialog.exec()

    def _save_plan(self, planned):
        old = self.store.get(planned["id"])
        if old:  # poprawiony plan — zachowujemy zdjęcia i ulubione, jeśli ktoś je już dodał
            keep = {k: old[k] for k in ("photos", "favorites", "offsets", "photo_offsets", "renamed", "named")}
            self.store.remove(planned["id"])
            planned.update(keep)
        self.store.add(planned)
        self.store.save()
        self.refresh_list(select=planned["id"])
        self.status.setText(f"Zapisano planowaną wycieczkę: {core.display_name(planned)}.")

    def _compare(self, trip, planned):
        if planned is None:
            trip.pop("compare_plan", None)
        else:
            trip["compare_plan"] = planned["id"]
        self.store.save()
        if self.trip and self.trip["id"] == trip["id"]:
            self._show()
        else:
            self.refresh_list(select=trip["id"])

    def _plan_overlay(self, trip):
        """(linie planu, opis porównania) dla wycieczki porównywanej z planem."""
        planned = self.store.get(trip.get("compare_plan") or "")
        if not planned or not planned.get("plan"):
            return [], ""
        import route_planner as rp
        points = rp.all_points(planned["plan"])
        walked = [[(p[0], p[1]) for p in line] for line in trip["lines"]]
        if self.track is not None:
            walked = [[(lat, lon) for _t, lat, lon in self.track.thinned(10)]]
        text = rp.compare_text(rp.compare(points, walked))
        return [[[p[0], p[1]] for p in points]], (f"Porównanie z planem „{core.display_name(planned)}”: {text}"
                                                    if text else "")

    def _add_trips(self, groups):
        """groups — listy ścieżek tras (każda lista = jedna wycieczka). Zwraca liczbę nowych."""
        added, errors, last = 0, 0, None
        known = self.store.known_tracks()
        for paths in groups:
            if all(core.fold(p) in known for p in paths):
                continue
            try:
                trip = core.trip_from_tracks(paths)
            except Exception:
                errors += 1
                continue
            last = self.store.add(trip)
            added += 1
        self.store.save()
        if last is not None:
            self.refresh_list(select=last["id"])
        self.status.setText(f"Nowe wycieczki: {added}" + (f" · nie udało się wczytać: {errors}" if errors else ""))
        return added

    def _import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Wybierz pliki tras (GPX, FIT, TCX)", "",
                                                "Trasy (*.gpx *.fit *.tcx)")
        if paths:
            self._add_trips([[p] for p in paths])

    def _add_track_menu(self):
        menu = QMenu(self)
        menu.addAction("Strava, Garmin, Google (archiwum ZIP)…", self._import_archive)
        menu.addAction("Polar · Intervals.icu (konto)…", self._accounts)
        menu.addAction("Plik trasy GPX, FIT, TCX…", self._import_files)
        from PySide6.QtGui import QCursor
        menu.exec(QCursor.pos())

    def _import_archive(self):
        from track_archive import import_archive
        path, _ = QFileDialog.getOpenFileName(self, "Archiwum ZIP (eksport konta Stravy, Garmina albo Google Takeout)",
                                              "", "Archiwum ZIP (*.zip)")
        if not path:
            return
        self.status.setText("Rozpakowuję trasy z archiwum…")

        def done(result, error):
            if error:
                QMessageBox.warning(self, "Archiwum tras", f"Nie udało się wczytać archiwum:\n{error}")
                return
            _folder, added, skipped = result
            if not added:
                QMessageBox.information(self, "Archiwum tras", "Nie ma nowych tras w archiwum"
                                        + (f" (już wczytane: {skipped})." if skipped else "."))
                return
            if len(added) <= 10:
                self._add_trips([[p] for p in added])
            else:
                self._pick_from_history(added, f"W archiwum jest {len(added)} tras. Zaznacz wycieczki do dodania "
                                               "(np. ostatnie, z Ctrl kilka).")
        self._background(lambda: import_archive(path), done)

    def _pick_from_history(self, files, hint=""):
        from qt_history import HistoryDialog
        dialog = HistoryDialog(self, files, core.config_dir() / "historia_tras.json")
        dialog.load_btn.setText("Dodaj zaznaczone do wycieczek")
        if hint:
            dialog.status.setText(hint)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected:
            self._add_trips([[p] for p in dialog.selected])

    def _history(self):
        from gpx_track import TRACK_SUFFIXES
        folders = {str(Path(p).parent) for t in self.store.trips for p in t["tracks"]}
        for item in self.settings().get("track_collections") or []:
            if item.get("folder"):
                folders.add(item["folder"])
        files = [str(p) for folder in folders if Path(folder).is_dir() for p in Path(folder).iterdir()
                 if p.suffix.casefold() in TRACK_SUFFIXES]
        if not files:
            QMessageBox.information(self, "Wszystkie wycieczki", "Najpierw dodaj trasy (archiwum ZIP, konto albo plik).")
            return
        self._pick_from_history(files)

    def _accounts(self):
        from qt_accounts import AccountsDialog
        dialog = AccountsDialog(self, TRIPS_STYLE)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        self._refresh_accounts()
        if accepted and dialog.added:
            self._add_trips([[p] for p in dialog.added])

    @staticmethod
    def connected():
        """Połączone konta: [„Polar”, „Intervals”]."""
        try:
            from track_accounts import load_accounts
            return [name for name, data in load_accounts().items() if data and name in ("Polar", "Intervals")]
        except Exception:
            return []

    def _refresh_accounts(self):
        names = self.connected()
        self.account_btn.setText("● " + " · ".join(names) + " (połączone)" if names else "Polar · Intervals (konto)")
        self.account_btn.setStyleSheet(f"color: {ACC}; font-weight: 600;" if names else "")
        self.account_btn.setToolTip("Pobierz nowe trasy z połączonego konta" if names else
                                    "Połącz konto Polar Flow albo Intervals.icu (Garmin, Suunto, Coros, Huawei…)")

    def _settings_dialog(self):
        dialog = TripSettingsDialog(self)
        dialog.exec()
        self._refresh_accounts()

    def _photo_trip(self):
        days = self.index.gps_days()
        used = {t["start"][:10] for t in self.store.trips}
        choices = [f"{day} · {len(items)} {_plural(len(items), 'zdjęcie', 'zdjęcia', 'zdjęć')} z GPS"
                   for day, items in sorted(days.items(), reverse=True) if day not in used][:120]
        pick_files = "Wybierz zdjęcia z dysku…"
        if choices:
            choice, ok = QInputDialog.getItem(self, "Wycieczka ze zdjęć", "Dzień ze zdjęciami (z folderów ze "
                                              "zdjęciami):", [*choices, pick_files], 0, False)
            if not ok:
                return
        else:
            choice = pick_files
        if choice == pick_files:
            paths, _ = QFileDialog.getOpenFileNames(self, "Zdjęcia z wycieczki", "", "Zdjęcia JPG (*.jpg *.jpeg)")
            entries = [core.photo_entry(p, self.index) for p in paths]
        else:
            entries = days[choice[:10]]
        try:
            trip = core.trip_from_photos(entries)
        except ValueError:
            QMessageBox.information(self, "Wycieczka ze zdjęć", "Zdjęcia nie mają daty wykonania.")
            return
        trip = self.store.add(trip)
        self.store.save()
        self.refresh_list(select=trip["id"])

    def _merge(self):
        chosen = [self.store.get(i.data(Qt.ItemDataRole.UserRole)) for i in self.list.selectedItems()]
        merged = core.merge_trips([t for t in chosen if t],
                                  camera_of=lambda path: (self.index.entry(path) or {}).get("camera", ""))
        for trip in chosen:
            self.store.remove(trip["id"])
        self.store.add(merged)
        self.store.save()
        self.trip = None
        self.refresh_list(select=merged["id"])

    def _remove_trips(self):
        items = self.list.selectedItems()
        if QMessageBox.question(self, "Usuń z listy", f"Usunąć z listy wycieczek: {len(items)}?\nPliki tras i zdjęcia "
                                "zostają na dysku.") != QMessageBox.StandardButton.Yes:
            return
        for item in items:
            self.store.remove(item.data(Qt.ItemDataRole.UserRole))
        self.store.save()
        self.trip = None
        self.refresh_list()

    def _rename_trip(self):
        if not self.trip:
            return
        name, ok = QInputDialog.getText(self, "Nazwa wycieczki", "Nazwa:", text=core.display_name(self.trip))
        if ok:
            self.trip["name"] = name.strip()
            self._save_trip()

    def _range(self):
        if not self.trip:
            return
        dialog = RangeDialog(self, core._dt(self.trip["start"]), core._dt(self.trip["end"]))
        if dialog.exec() == QDialog.DialogCode.Accepted:
            start, end = dialog.values()
            if end > start:
                self.trip["start"], self.trip["end"] = core._iso(start), core._iso(end)
                self._save_trip()

    def _save_trip(self):
        self.store.save()
        self.refresh_list()
        self._show()

    # ---------------------------------------------------------------- kreator „Pierwsze kroki”
    def run_welcome(self):
        """17.0: łagodne wprowadzenie — do czego program, gdzie zdjęcia, skąd trasy."""
        from qt_welcome import WelcomeWizard
        wizard = WelcomeWizard(self, self.settings().get("photo_folders") or [])
        accepted = wizard.exec() == QDialog.DialogCode.Accepted
        self.save_setting("welcome_done", True)
        if not accepted:
            return
        self.save_setting("photo_folders", wizard.folders())
        if wizard.mode == "terrain":
            self.switch_mode("terrain")
            return
        actions = {"strava": self._import_archive, "archive": self._import_archive, "account": self._accounts,
                   "file": self._import_files, "photos": self._photo_trip}
        action = actions.get(wizard.source)
        if wizard.source == "photos":
            self.rescan(then=action)  # dni ze zdjęciami znamy dopiero po przejrzeniu folderów
        else:
            self.rescan()
            if action:
                QTimer.singleShot(200, action)

    # ---------------------------------------------------------------- foldery ze zdjęciami
    def _folders(self):
        dialog = FoldersDialog(self, self.settings().get("photo_folders") or [])
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.save_setting("photo_folders", dialog.folders())
            self.rescan()

    def rescan(self, then=None):
        folders = self.settings().get("photo_folders") or []
        if not folders:
            if then:
                then()
            return
        self.status.setText("Przeglądam foldery ze zdjęciami…")

        def done(result, _error):
            self.index.save()
            self.status.setText(f"Zdjęcia w folderach: {len(self.index.data)}" + (f" (nowe: {result})" if result
                                                                                    else "")
                                + (f" · pominięte pliki tylko w chmurze (OneDrive): {self.index.cloud} — "
                                   "„Zawsze zachowuj na tym urządzeniu”, by je dodać" if self.index.cloud else "")
                                + (f" · pominięte zdjęcia HEIC (iPhone): {self.index.skipped} — ta wersja czyta "
                                   "tylko JPG; w iPhonie: Ustawienia › Aparat › Formaty › Najbardziej zgodne"
                                   if self.index.skipped else ""))
            if then:
                then()
        self._background(lambda: self.index.scan(folders), done)

    # ---------------------------------------------------------------- wycieczka
    def open_trip(self, trip):
        self.trip = trip
        self.track = core.load_track(trip)
        self._last_shift = None
        self.shift_bar.hide()
        self.right.setCurrentIndex(1)
        self._show(full=True)

    def _show(self, full=True):
        trip = self.trip
        if trip is None:
            return
        self.entries = [core.photo_entry(p, self.index) for p in trip["photos"] if Path(p).exists()]
        self.placed = core.place_photos(trip, self.entries, self.track)
        start = core._dt(trip["start"])
        self.title.setText(core.display_name(trip))
        origin = "ze zdjęć" if trip.get("from_photos") else (f"źródło: {trip['source']}" if trip.get("source") else "")
        self.subtitle.setText(" · ".join(p for p in (core.day_text(start) + (f" ({core.days(trip)} dni)"
                                                                            if core.days(trip) > 1 else ""),
                                                     trip.get("kind") or "", origin) if p))
        data = self._photo_data()
        plan_lines, compare_text = self._plan_overlay(trip)
        self.map.show_trip(trip["lines"], data, dashed=trip.get("from_photos") or trip.get("planned"),
                           drag=self.track is not None, plan=plan_lines)
        if compare_text:
            self.status.setText(compare_text)
        self._fill_strip()
        self._fill_cover()
        info = core.stats(trip, self.track)
        cameras = {}
        for item in self.placed:
            cameras[item["camera"] or "aparat"] = cameras.get(item["camera"] or "aparat", 0) + 1
        parts = [_km(info["km"]), _hours(info["hours"])]
        if self.track is not None and info["stops"]:
            parts.append(f"{info['stops']} {_plural(info['stops'], 'postój', 'postoje', 'postojów')}")
        self.stats.setText("  ·  ".join(parts))
        count = len(self.placed)
        unsure = sum(1 for item in self.placed if item["uncertain"])
        self.strip_info.setText((f"{count} {_plural(count, 'zdjęcie', 'zdjęcia', 'zdjęć')}" + (
            " · " + " · ".join(f"{name} {n}" for name, n in cameras.items()) if len(cameras) > 1 else "")
            + (f" · niepewne miejsce: {unsure} (?)" if unsure else "")) if count else
            "Brak zdjęć — kliknij „Dodaj zdjęcia z tej wycieczki”.")
        self.approve_btn.setText(f"Zatwierdź i nadaj nazwy ({count})" if count else "Zatwierdź i nadaj nazwy")
        self.approve_btn.setEnabled(bool(count))
        self.undo_btn.setVisible(bool(trip.get("renamed")))
        # 18.1: przykład z dniem tej wycieczki, bez miejsca z innej części kraju
        day = str(trip.get("start") or "")[:10]
        self.example.setText(f"Przykładowa nazwa: {day} - Miejscowość - Miejsce - 001.jpg" if day
                             else f"Przykładowa nazwa: {MODES['trips']['example']}")

    def _photo_data(self):
        favorites = set(self.trip["favorites"])
        return [{"lat": item["lat"], "lon": item["lon"], "u": item["uncertain"], "f": item["path"] in favorites,
                 "t": f"{Path(item['path']).name} · {item['time']:%H:%M}" if item["time"] else Path(item['path']).name}
                for item in self.placed]

    def _fill_strip(self):
        self.strip.blockSignals(True)
        self.strip.clear()
        favorites = set(self.trip["favorites"])
        placeholder = QPixmap(84, 60)
        placeholder.fill(QColor("#e3e8e4"))
        for item in self.placed:
            label = f"{item['time']:%H:%M}" if item["time"] else "—"
            if item["path"] in favorites:
                label = "★ " + label
            if item["uncertain"]:
                label += " ?"
            cell = QListWidgetItem(QIcon(self._thumbs.get(item["path"]) or placeholder), label)
            cell.setData(Qt.ItemDataRole.UserRole, item["path"])
            cell.setToolTip(f"{Path(item['path']).name}\n" + ("miejsce z GPS zdjęcia" if item["source"] == "gps" else
                            "miejsce z trasy (wg godziny)" if item["source"] == "trasa" else
                            "brak miejsca — przeciągnij kropkę albo popraw zegar aparatu")
                            + ("\nNiepewne: dziura w śladzie" if item["uncertain"] and item["lat"] is not None else ""))
            self.strip.addItem(cell)
        self.strip.blockSignals(False)
        missing = [item["path"] for item in self.placed if item["path"] not in self._thumbs]
        if missing:
            self._thumb_queue = {}

            def work():
                for path in missing:
                    thumb = core.thumbnail(path)
                    if thumb:
                        self._thumb_queue[path] = str(thumb)
            Thread(target=work, daemon=True).start()
            self._thumb_timer.start(250)

    def _apply_thumbs(self):
        queue = getattr(self, "_thumb_queue", {})
        for path in list(queue):
            self._thumbs[path] = QPixmap(queue.pop(path))
        for row in range(self.strip.count()):
            cell = self.strip.item(row)
            pixmap = self._thumbs.get(cell.data(Qt.ItemDataRole.UserRole))
            if pixmap is not None and cell.data(Qt.ItemDataRole.UserRole + 1) is None:
                cell.setIcon(QIcon(pixmap))
                cell.setData(Qt.ItemDataRole.UserRole + 1, True)
        if all(item["path"] in self._thumbs for item in self.placed):
            self._thumb_timer.stop()
            self._fill_cover()

    def _fill_cover(self):
        while self.cover_row.count():
            widget = self.cover_row.takeAt(0).widget()
            if widget:
                widget.deleteLater()
        for number, path in enumerate(p for p in self.trip["favorites"] if p in self.trip["photos"]):
            if number >= 5:
                break
            pixmap = self._thumbs.get(path)
            if pixmap is None:
                continue
            label = QLabel()
            size = QSize(64, 46) if number == 0 else QSize(40, 30)
            label.setPixmap(pixmap.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                          Qt.TransformationMode.SmoothTransformation))
            label.setToolTip("Okładka wycieczki (ulubione)")
            self.cover_row.addWidget(label)

    def _current_index(self):
        item = self.strip.currentItem()
        return self.strip.row(item) if item is not None else -1

    def _strip_selected(self):
        index = self._current_index()
        if index < 0:
            return
        self.map.run(f"select({index})")
        favorite = self.placed[index]["path"] in self.trip["favorites"]
        self.fav_btn.setText("★ Ulubione" if favorite else "☆ Ulubione")

    def _pick(self, index):
        if 0 <= index < self.strip.count():
            self.strip.setCurrentRow(index)
            self.strip.scrollToItem(self.strip.item(index))

    def _toggle_favorite(self):
        index = self._current_index()
        if index < 0:
            return
        path = self.placed[index]["path"]
        on = core.toggle_favorite(self.trip, path)
        self.store.save()
        self.map.run(f"setFav({index},{'true' if on else 'false'})")
        cell = self.strip.item(index)
        text = cell.text().removeprefix("★ ")
        cell.setText(("★ " if on else "") + text)
        self.fav_btn.setText("★ Ulubione" if on else "☆ Ulubione")
        self._fill_cover()
        self.refresh_list()

    def _note(self):
        index = self._current_index()
        if index < 0:
            QMessageBox.information(self, "Notatka", "Zaznacz zdjęcie na pasku miniatur.")
            return
        from photo_note_write import read_note, write_note
        path = self.placed[index]["path"]
        try:
            old = read_note(path).get("exif", "")
        except Exception:
            old = ""
        text, ok = QInputDialog.getMultiLineText(self, "Notatka do zdjęcia", f"{Path(path).name}\nOpis zapisze się "
                                                 "w zdjęciu (widać go w Eksploratorze Windows › Komentarze):", old)
        if ok:
            try:
                write_note(path, text)
                self.index.forget(path)
                self.status.setText(f"Zapisano opis w zdjęciu {Path(path).name}.")
            except Exception as exc:
                QMessageBox.warning(self, "Notatka", f"Nie udało się zapisać opisu:\n{exc}")

    def _remove_photo(self):
        index = self._current_index()
        if index < 0:
            return
        path = self.placed[index]["path"]
        self.trip["photos"] = [p for p in self.trip["photos"] if p != path]
        self.trip["favorites"] = [p for p in self.trip["favorites"] if p != path]
        self.trip["photo_offsets"].pop(path, None)
        self._save_trip()

    # ---------------------------------------------------------------- zdjęcia z wycieczki
    def _add_photos(self):
        if not self.trip:
            return
        if not (self.settings().get("photo_folders") or []):
            QMessageBox.information(self, "Foldery ze zdjęciami", "Wskaż raz foldery, do których trafiają zdjęcia "
                                    "z aparatu i telefonu. Potem program sam znajdzie zdjęcia z każdej wycieczki.")
            self._folders()
            if not (self.settings().get("photo_folders") or []):
                return

        def found():
            shift = core.zone_shift(self.track)
            known = set(self.trip["photos"])
            entries = core.photos_for_trip(self.index, self.trip, shift, self.track)
            added = core.add_photos(self.trip, entries)
            self._ask_clock()
            outside = core.drop_outside(self.trip, [e for e in entries if e["path"] not in known]) if shift else 0
            self.store.save()
            self.status.setText(f"Znalezione zdjęcia z czasu wycieczki (±2 h): {len(entries) - outside} · nowe: {added - outside}")
            if len(entries) == outside:
                QMessageBox.information(self, "Zdjęcia z wycieczki", "W folderach ze zdjęciami nie ma zdjęć z czasu "
                                        "tej wycieczki (±2 godziny).\nSprawdź foldery albo użyj „Więcej › Dodaj zdjęcia "
                                        "z dysku…”.")
            self.refresh_list()
            self._show()
        self.rescan(then=found)

    def _ask_clock(self):
        """19.0: wycieczka w innej strefie czasowej — aparat bez GPS mógł mieć czas miejscowy albo z domu.
        Tego nie da się odczytać ze zdjęcia, więc pytamy raz o każdy aparat."""
        shift = core.zone_shift(self.track)
        entries = [core.photo_entry(p, self.index) for p in self.trip["photos"] if Path(p).exists()] if shift else []
        for camera, count, local in core.cameras_to_ask(self.trip, entries, self.track, shift):
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle("Zegar aparatu")
            box.setText(f"Jaki czas pokazywał zegar aparatu {camera or 'bez nazwy'} na tej wycieczce?")
            box.setInformativeText(f"Wycieczka była w innej strefie czasowej (różnica {core.shift_text(abs(shift))[1:]}). "
                                   f"Zdjęcia bez GPS: {count}. Program ustawi je na trasie według godziny. Pomyłkę "
                                   "poprawisz w „Więcej › Zegar aparatu…”.")
            there = box.addButton("Czas miejsca wycieczki", QMessageBox.ButtonRole.AcceptRole)
            home = box.addButton("Czas z domu (nieprzestawiany)", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(there if local else home)
            box.setEscapeButton(home)
            box.exec()
            self.trip["offsets"][camera] = shift if box.clickedButton() is there else 0

    def _add_photos_manual(self):
        if not self.trip:
            return
        paths, _ = QFileDialog.getOpenFileNames(self, "Zdjęcia z wycieczki", "", "Zdjęcia JPG (*.jpg *.jpeg)")
        if paths:
            core.add_photos(self.trip, [core.photo_entry(p, self.index) for p in paths])
            self._ask_clock()
            self._save_trip()

    def _dragged(self, index, lat, lon):
        if self.track is None or not 0 <= index < len(self.placed):
            return
        path = self.placed[index]["path"]
        entry = next(e for e in self.entries if e["path"] == path)
        seconds, point = core.drag_offset(self.trip, entry, self.track, lat, lon)
        if seconds is None:
            return
        previous = self.trip["photo_offsets"].get(path)
        self.trip["photo_offsets"][path] = seconds
        self._last_shift = (path, previous, entry.get("camera") or "")
        self.store.save()
        self.map.run(f"moveTo({index},{point[0]},{point[1]},false)")
        self.placed[index].update(lat=point[0], lon=point[1], source="trasa", uncertain=False)
        camera = entry.get("camera") or "aparat"
        self.shift_label.setText(f"{Path(path).name}: przesunięto o {core.shift_text(seconds)} "
                                 f"(tylko to zdjęcie).")
        self.shift_all.setText(f"Przesuń wszystkie z tego aparatu ({camera})")
        self.shift_all.setEnabled(bool(entry.get("camera")))  # nieznany aparat = wiele różnych urządzeń
        self.placed[index]["time"] = core.corrected_time(self.trip, entry)
        self.shift_bar.show()

    def _shift_camera(self):
        if not self._last_shift:
            return
        path, _previous, camera = self._last_shift
        same = [e["path"] for e in self.entries if (e.get("camera") or "") == camera]
        seconds = core.apply_to_camera(self.trip, path, camera, same)
        self.store.save()
        self._last_shift = None
        self.shift_bar.hide()
        self.status.setText(f"Zegar aparatu {camera or ''}: {core.shift_text(self.trip['offsets'].get(camera, 0))} "
                            f"(zmiana {core.shift_text(seconds)}).")
        self._show()

    def _shift_undo(self):
        if not self._last_shift:
            return
        path, previous, _camera = self._last_shift
        if previous is None:
            self.trip["photo_offsets"].pop(path, None)
        else:
            self.trip["photo_offsets"][path] = previous
        self.store.save()
        self._last_shift = None
        self.shift_bar.hide()
        self._show()

    def _clock(self):
        if not self.trip or not self.entries:
            return
        cameras = {}
        for entry in self.entries:
            cameras[entry.get("camera") or ""] = cameras.get(entry.get("camera") or "", 0) + 1
        dialog = ClockDialog(self, cameras, self.trip["offsets"])
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.trip["offsets"] = dict.fromkeys(self.trip["offsets"], 0) | dialog.values()
            self._save_trip()

    # ---------------------------------------------------------------- nazwy
    def _finder(self):
        from place_names import PlaceFinder
        try:
            databases = self.prg_databases()
        except Exception:
            databases = []
        import foreign_data
        return PlaceFinder(core.config_dir() / "nazwy_miejsc.json", databases=databases,
                           online=self.settings().get("trip_online", True),
                           foreign=foreign_data.from_settings(self.settings()))

    def _show_count(self):
        count = len(self.placed)
        self.approve_btn.setText(f"Zatwierdź i nadaj nazwy ({count})" if count else "Zatwierdź i nadaj nazwy")

    def _approve(self):
        if getattr(self, "_cancel", None) is not None:  # przycisk działa teraz jako „Przerwij”
            self._cancel.set()
            self.approve_btn.setText("Przerywam…")
            return
        if not self.placed or self._busy:
            return
        from threading import Event
        cancel = self._cancel = Event()
        self.approve_btn.setText("Przerwij szukanie nazw")
        trip = self.trip  # pozycje i godziny liczone od nowa (np. po przeciągnięciu przez północ)
        placed = core.place_photos(trip, self.entries, self.track)
        finder = self._finder()
        progress = {"done": 0}

        def work():
            from concurrent.futures import ThreadPoolExecutor

            def one(item):
                if cancel.is_set():
                    return item["path"], ("", "")
                result = finder.place(item["lat"], item["lon"]) if item["lat"] is not None else ("", "")
                progress["done"] += 1
                return item["path"], result
            with ThreadPoolExecutor(max_workers=2) as pool:  # dwa zapytania naraz — szybciej, a nie obciąża Geoportalu
                places = {path: result for path, result in pool.map(one, placed) if any(result)}
            finder.save()
            return places

        def tick():
            if self._busy:
                self.status.setText(f"Szukam nazw miejsc (PRNG, OSM) · {progress['done']} z {len(placed)}…")
                QTimer.singleShot(300, tick)

        def done(places, error):
            self._cancel = None
            self._show_count()
            if cancel.is_set():
                self.status.setText("Przerwano szukanie nazw — znalezione nazwy są zapamiętane, dalej pójdzie szybciej.")
                return
            if error:
                QMessageBox.warning(self, "Nazwy miejsc", f"Nie udało się znaleźć nazw miejsc:\n{error}")
                return
            if self.trip is not trip:  # w międzyczasie otwarto inną wycieczkę
                self.status.setText("Otwarto inną wycieczkę — nazwy miejsc są zapamiętane, kliknij „Zatwierdź” jeszcze raz.")
                return
            if finder.errors and not any(spot for _town, spot in places.values()):
                self.status.setText("Brak internetu albo serwer nazw nie odpowiada — w nazwach będzie miejscowość.")
            self._places = places
            self._preview(placed, places)
        self._background(work, done)
        tick()

    def _preview(self, placed, places):
        settings = self.settings()

        def rebuild(camera):
            return core.rename_plan(placed, places, with_camera=camera)
        dialog = PreviewDialog(self, rebuild(bool(settings.get("trip_name_camera"))), settings, rebuild)
        cameras = {item["camera"] for item in placed if item["camera"]}
        if len(cameras) > 1 and not settings.get("trip_name_camera"):
            dialog.camera.setText(dialog.camera.text() + f" — w wycieczce są {len(cameras)} aparaty")
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.save_setting("trip_name_camera", dialog.camera.isChecked())
        self.save_setting("trip_write_xmp", dialog.xmp.isChecked())
        plan = dialog.plan
        try:
            done = core.apply_plan(plan)
        except OSError as exc:
            QMessageBox.warning(self, "Zmiana nazw", f"Nie udało się zmienić nazw:\n{exc}")
            return
        not_written = self._write_ratings(plan, done) if dialog.xmp.isChecked() else 0
        self._moved(done)
        core.remap(self.trip, done)
        core.record_renames(self.trip, done)
        self.trip["named"] = True
        spots = [places.get(step["old"], ("", ""))[1] for step in plan]
        towns = [places.get(step["old"], ("", ""))[0] for step in plan]
        best = max(set(s for s in spots if s) or set(t for t in towns if t) or {""}, key=lambda n: (
            spots.count(n) + towns.count(n)))
        if best and not self.trip.get("place"):
            self.trip["place"] = best
        self.store.save()
        self.refresh_list()
        self._show()
        self.status.setText(f"Zmieniono nazwy: {len(done)} · można cofnąć („Cofnij nazwy”)."
                            + (f" Gwiazdek i pierwotnej nazwy nie zapisano w {not_written} zdjęciach (nietypowe "
                               "albo zbyt duże dane w pliku — zdjęcia są nienaruszone)." if not_written else ""))
        if self.settings().get("trip_auto_intervals"):
            self._intervals(auto=True)

    def _moved(self, pairs):
        """Spis zdjęć, miniatury i inne wycieczki z tym samym zdjęciem po zmianie nazw (także A ↔ B)."""
        self.index.rename_many(pairs)
        thumbs = {new: self._thumbs.pop(old) for old, new in pairs if old in self._thumbs}
        self._thumbs.update(thumbs)
        self.index.save()
        olds = {old for old, _new in pairs}
        for other in self.store.trips:
            if other is not self.trip and olds & set(other.get("photos") or []):
                core.remap(other, pairs)

    def _write_ratings(self, plan, done):
        """Ulubione: 5 gwiazdek (poprzednia ocena zapamiętana do „Cofnij”); zdjęcie, które przestało być ulubione,
        wraca do swojej oceny; oceny pozostałych zdjęć (np. z Lightrooma) zostają bez zmian. Plus pierwotna nazwa."""
        from photo_xmp import XmpSkipped, read_tags, write_tags
        moved = {old: new for old, new in done}
        skipped = 0
        favorites = set(self.trip["favorites"])  # jeszcze stare ścieżki (remap później)
        ratings = self.trip.setdefault("renamed_ratings", {})
        for step in plan:
            if step.get("companion"):
                continue
            now = moved.get(step["old"], step["old"])
            original = core.original_of(self.trip, step["old"])
            try:
                if step["old"] in favorites:
                    if original not in ratings:
                        ratings[original] = read_tags(now)["rating"]
                    rating = 5
                elif original in ratings:
                    rating = ratings.pop(original) or 0
                else:
                    rating = None
                write_tags(now, rating=rating, original=Path(original).name)
            except XmpSkipped:
                skipped += 1
            except Exception:
                skipped += 1
        return skipped

    def _undo_names(self):
        if not self.trip or not self.trip.get("renamed"):
            return
        try:
            back = core.undo(self.trip["renamed"])
        except OSError as exc:
            QMessageBox.warning(self, "Cofnij nazwy", f"Nie udało się cofnąć:\n{exc}")
            return
        from photo_xmp import write_tags
        for path, rating in (self.trip.pop("renamed_ratings", None) or {}).items():
            try:  # po cofnięciu pliki mają pierwotne nazwy
                write_tags(path, rating=rating or 0)
            except Exception:
                pass
        self._moved(back)
        core.remap(self.trip, back)
        self.trip["renamed"] = []
        self.trip["named"] = False
        self._save_trip()
        self.status.setText(f"Przywrócono nazwy: {len(back)}.")

    # ---------------------------------------------------------------- eksport, Intervals
    def _export(self):
        if not self.trip:
            return
        stem = core._clean(core.display_name(self.trip).replace("·", "-")) or "wycieczka"
        path, _ = QFileDialog.getSaveFileName(self, "Eksport wycieczki (KML + GPX)", stem + ".kml",
                                              "Google Earth KML (*.kml)")
        if not path:
            return
        places = getattr(self, "_places", {})
        try:
            core.export_kml(self.trip, self.placed, path, places)
            gpx = str(Path(path).with_suffix(".gpx"))
            core.export_gpx(self.trip, self.placed, gpx, self.track)
        except OSError as exc:
            QMessageBox.warning(self, "Eksport", f"Nie udało się zapisać:\n{exc}")
            return
        self.status.setText(f"Zapisano: {Path(path).name} i {Path(gpx).name}")
        from explorer_select import show_in_folder
        try:
            show_in_folder([path, gpx])
        except Exception:
            pass

    def _intervals(self, auto=False):
        if not self.trip:
            return
        from track_accounts import activity_id, intervals_describe, load_accounts
        ids = [activity_id(p) for p in self.trip["tracks"] if Path(p).name.startswith("Intervals - ")]
        ids = [i for i in ids if i]
        account = load_accounts().get("Intervals") or {}
        if not ids or not account.get("api_key"):
            if not auto:
                QMessageBox.information(self, "Opis → Intervals.icu", "Ta wycieczka nie pochodzi z Intervals.icu "
                                        "albo konto nie jest połączone (Konta › Intervals.icu).")
            return
        text = core.trip_description(self.trip, self.placed, getattr(self, "_places", {}))
        if not auto:
            box = QMessageBox(self)
            box.setWindowTitle("Opis → Intervals.icu")
            box.setText("Dopisać do opisu aktywności w Intervals.icu?\n\n" + text)
            auto_box = QCheckBox("Wysyłaj sam po każdym nadaniu nazw")
            auto_box.setChecked(bool(self.settings().get("trip_auto_intervals")))
            box.setCheckBox(auto_box)
            box.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
            answer = box.exec()
            self.save_setting("trip_auto_intervals", auto_box.isChecked())
            if answer != QMessageBox.StandardButton.Ok:
                return

        def done(_result, error):
            self.status.setText(f"Intervals.icu: {error}" if error else "Opis wycieczki zapisany w Intervals.icu.")
        self._background(lambda: [intervals_describe(account["api_key"], i, text) for i in ids], done)

    # ---------------------------------------------------------------- praca w tle
    @property
    def _busy(self):
        return self._jobs > 0

    def _background(self, work, finished):
        state = {}
        self._jobs += 1

        def run():
            try:
                state["result"] = work()
            except Exception as exc:  # błąd pokazujemy w oknie, program działa dalej
                state["error"] = exc

        Thread(target=run, daemon=True).start()

        def poll():
            if "result" in state or "error" in state:
                self._jobs -= 1
                finished(state.get("result"), state.get("error"))
            else:
                QTimer.singleShot(150, poll)
        QTimer.singleShot(150, poll)

    def shutdown(self):
        if getattr(self, "_cancel", None) is not None:  # szukanie nazw w toku — wątki kończą się od razu
            self._cancel.set()
        self.map.close_bridge()
        self.store.save()
        self.index.save()
