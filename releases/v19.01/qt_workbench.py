# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Połączony podgląd grup i kolejka zmiany nazw."""
import html
import json
import math
import re
import sys
import time as clock
from urllib.parse import urlencode
from dataclasses import dataclass
from math import isfinite
from queue import Empty, Queue
from threading import Thread

from PySide6.QtCore import QObject, QSettings, QEvent, QItemSelectionModel, QPoint, QSignalBlocker, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (QColor, QStandardItem, QStandardItemModel, QDesktopServices, QFont, QIcon, QImageReader, QKeySequence, QPainter, QPixmap,
                           QShortcut)
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QMenu,
    QAbstractItemView, QApplication, QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QScrollArea, QToolButton,
    QCompleter, QSizePolicy, QSplitter, QVBoxLayout, QWidget,
    QGridLayout, QHeaderView, QTabWidget, QTableWidget, QTableWidgetItem,
)
from shiboken6 import isValid

# 12.5: mapa w oknie programu (Qt WebEngine). Bez tego modułu mapa otwiera się w przeglądarce, jak dotąd.
try:
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:  # pragma: no cover — zależy od instalacji
    QWebEngineView = None

from address_engine import address_key
from app_core import NOTE_COLORS, NOTE_KINDS, STATE_COLORS as CORE_COLORS, distance_m, fid_text, format_km, geoportal_url, mapy_url, split_blocks
from countries import HOME_COUNTRY, country_at, default_borders_path
from view_map import ROUTE_COLORS, photo_color, write_map, write_route_map
from photo_info import as_text as info_as_text, read_info, software as photo_software
from explorer_select import show_in_folder
from qt_address_review import Review
from qt_help import help_button
from qt_interface import button, section, set_button
import terrain


class FitText(QObject):
    """18.1: napis przycisku łamany według prawdziwej szerokości, żeby nic się nie ucinało (trzy równe kolumny).
    Przyciski z tej samej grupy mają wspólną wysokość — najwyższego."""
    def __init__(self, control, group):
        super().__init__(control)
        self.control, self.text, self.group = control, control.text(), group
        self.height = control.minimumHeight()
        group.append(self)
        control.installEventFilter(self)

    def eventFilter(self, _obj, event):
        if event.type() == QEvent.Type.Resize and event.size().width() != event.oldSize().width():
            self.fit(event.size().width() - 31)
        return False

    def fit(self, width):
        metrics, lines = self.control.fontMetrics(), []
        for source in self.text.split("\n"):
            line = ""
            for word in source.split(" "):
                longer = f"{line} {word}" if line else word
                if line and metrics.horizontalAdvance(longer) > width:
                    lines.append(line)
                    line = word
                else:
                    line = longer
            lines.append(line)
        self.control.setText("\n".join(lines))
        self.height = metrics.lineSpacing() * len(lines) + 14
        for other in [item for item in self.group if isValid(item) and isValid(item.control)]:
            other.control.setMinimumHeight(max(item.height for item in self.group if isValid(item)))
        QTimer.singleShot(0, self.control, self.relayout)

    def relayout(self):
        """19.0: wysokość zmieniona w trakcie układania okna — panel liczy ją od nowa, inaczej rzędy zachodzą na siebie."""
        panel = self.control.parentWidget()
        if panel is not None and panel.layout() is not None:
            panel.layout().invalidate()
            panel.updateGeometry()

PHASES = {"review": "Wymaga decyzji", "certain": "Propozycja pewna",
          "ready": "Gotowe do zmiany nazwy", "done": "Zmienione nazwy", "skip": "Pominięte"}
ROLE = Qt.ItemDataRole.UserRole


def quantity(number, forms=("zdjęcie", "zdjęcia", "zdjęć")):
    slot = 0 if number == 1 else 1 if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14 else 2
    return f"{number} {forms[slot]}"


def format_address(parts):
    return ", ".join(part for part in parts if part)


@dataclass
class Group:
    key: tuple
    phase: str
    title: str
    members: list


@dataclass(frozen=True)
class Draft:
    address: tuple[str, str, str]
    included: frozenset[str]

    @property
    def ready(self):
        return bool(self.included and self.address[0] and (self.address[1] or self.address[2]))


def lead(photo):
    # 12.0: gdy zdjęcie ma kierunek, grupę wyznacza budynek, na który był skierowany aparat
    # (★ zalecany, potem z listy i w kierunku, potem w kierunku). Zdjęcia z jednego miejsca
    # w różne strony trafiają dzięki temu do różnych grup.
    ranks = {parts: rank for parts, _text, rank in getattr(photo, "marks", ())}
    if photo.shadow_address and ranks.get(photo.shadow_address, 2) <= 2:
        return photo.shadow_address
    candidates = [candidate for candidate in photo.alternatives if candidate[0][0] and candidate[0][2]]
    aimed = [candidate for candidate in candidates if ranks.get(candidate[0], 3) <= 2]
    if aimed:
        return min(aimed, key=lambda candidate: (ranks[candidate[0]], candidate[1]))[0]
    if photo.shadow_address:
        return photo.shadow_address
    return min(candidates, key=lambda candidate: candidate[1])[0] if candidates else None


def read_scaled_image(path, side):
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    dim = reader.size()
    if dim.isValid():
        reader.setScaledSize(dim.scaled(QSize(side, side), Qt.AspectRatioMode.KeepAspectRatio))
    return reader.read()


def read_thumbnail(path, outcome):
    try:
        outcome.put(read_scaled_image(path, 76))
    except Exception:
        outcome.put(None)



# 14.0: wspólna paleta (app_core): szary — bez adresu, niebieski — wybrany (✎), zielony — zatwierdzony (✔),
# fiolet — zapisany (●, nazwy zmienione). Te same kolory na mapie, w legendach i w Excelu.
STATE_COLORS = {key: CORE_COLORS[key] for key in ("none", "draft", "ready", "done", "skip")}
_STATE_ICONS = {}


def state_icon(kind):
    """12.6: wyraźny, kolorowy znaczek stanu grupy (kółko z białym symbolem):
    ○ bez adresu (szary pierścień), ✎ wybrany (niebieski), ✔ zatwierdzony (zieleń), ● zapisany (fiolet)."""
    if kind in _STATE_ICONS:
        return _STATE_ICONS[kind]
    from PySide6.QtGui import QPen
    size = 36
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor(STATE_COLORS[kind])
    if kind == "none":  # pusty pierścień — „jeszcze nic nie wybrano”
        painter.setPen(QPen(color, 3.4))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(6, 6, 24, 24)
        painter.end()
        _STATE_ICONS[kind] = QIcon(pix)
        return _STATE_ICONS[kind]
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(2, 2, 32, 32)
    pen = QPen(QColor("white"), 3.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    if kind == "draft":  # ołówek
        painter.drawLine(12, 24, 22, 14)
        painter.drawLine(11, 26, 13, 26)
        painter.drawLine(22, 14, 24, 12)
    elif kind == "ready":  # ptaszek
        painter.drawPolyline([QPoint(10, 18), QPoint(15, 23), QPoint(26, 12)])
    elif kind == "done":  # biała kropka w środku
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("white"))
        painter.drawEllipse(13, 13, 10, 10)
    else:  # pominięte — kreska
        painter.drawLine(11, 18, 25, 18)
    painter.end()
    _STATE_ICONS[kind] = QIcon(pix)
    return _STATE_ICONS[kind]


def session_icon(kind):
    """12.3: proste ikonki rysowane w programie (bez logo firm): „sheet” — arkusz, „route” — trasa z pinezką."""
    size = 44
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    from PySide6.QtGui import QPen
    if kind == "sheet_open":
        # 12.4: mniejszy arkusz i cienka strzałka „otwórz” w prawym górnym rogu
        painter.setPen(QPen(QColor("#2e8b57"), 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(5, 13, 26, 26, 4, 4)
        painter.setPen(QPen(QColor("#2e8b57"), 1.4))
        for x in (14, 22):
            painter.drawLine(x, 14, x, 38)
        for y in (22, 30):
            painter.drawLine(6, y, 30, y)
        arrow = QPen(QColor("#2e8b57"), 2.2)
        arrow.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arrow)
        painter.drawLine(24, 20, 38, 6)
        painter.drawLine(38, 6, 30, 6)
        painter.drawLine(38, 6, 38, 14)
    elif kind == "sheet":
        # lekki arkusz: cienki zielony kontur i cienka kratka
        painter.setPen(QPen(QColor("#2e8b57"), 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(7, 7, 30, 30, 4, 4)
        painter.setPen(QPen(QColor("#2e8b57"), 1.4))
        for x in (17, 27):
            painter.drawLine(x, 8, x, 36)
        for y in (17, 27):
            painter.drawLine(8, y, 36, y)
    else:
        pen = QPen(QColor("#1f6feb"), 2.2)
        pen.setStyle(Qt.PenStyle.DashLine)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPolyline([QPoint(6, 37), QPoint(15, 28), QPoint(24, 32), QPoint(31, 21)])
        painter.setPen(QPen(QColor("#d1242f"), 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(27, 5, 12, 12)
        painter.drawLine(33, 17, 33, 22)
    painter.end()
    return QIcon(pix)


def rough_candidates(data, lat, lon):
    """12.6: propozycja „orientacyjnie” z odpowiedzi Nominatim reverse: ulica i numer, a gdy ich brak —
    nazwa miejsca (jezioro, park, plaża…). Nazwy miejscowe, tak jak na mapie i tablicach."""
    if not isinstance(data, dict) or data.get("error"):
        return ()
    address = data.get("address") or {}
    city = next((str(address[k]).strip() for k in ("city", "town", "village", "hamlet", "municipality",
                                                     "suburb", "county") if address.get(k)), "")
    road = str(address.get("road") or address.get("pedestrian") or address.get("footway") or "").strip()
    number = str(address.get("house_number") or "").strip()
    name = str(data.get("name") or "").strip()
    street = road or name
    if not (city or street):
        return ()
    try:
        meters = 2 * 6371000 * math.asin(min(1, math.sqrt(
            math.sin(math.radians(float(data["lat"]) - lat) / 2) ** 2
            + math.cos(math.radians(lat)) * math.cos(math.radians(float(data["lat"])))
            * math.sin(math.radians(float(data["lon"]) - lon) / 2) ** 2)))
    except (KeyError, TypeError, ValueError):
        meters = 0.0
    return (((city, street, number if road else ""), round(meters, 1), "OSM ≈"),)


# 12.7: kolory pasków przypisanych adresów (✎) — różne adresy w jednej grupie mają różne kolory.
ADDRESS_COLORS = ("#bf8700", "#8250df", "#0a8fa8", "#cf3f9c", "#1a7f37", "#e16f24")


class ElidedLabel(QLabel):
    """14.0: tytuł grupy skracany „…” na wąskim oknie (pełny tekst w podpowiedzi)."""

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text)

    def minimumSizeHint(self):
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, _event):
        painter = QPainter(self)
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, rect.width())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(rect, int(self.alignment() | Qt.AlignmentFlag.AlignVCenter), text)


class Workbench(QDialog):
    # Both displays use the same OSM link and Geoportal response behavior.
    open_map = Review.open_map
    # 14.0: przycisk „Geoportal ↗” otwiera mapy.geoportal.gov.pl w przeglądarce (jak OSM); dociąganie punktów
    # adresowych GUGiK do propozycji jest osobną akcją (sama przy „Geokodowaniu online”, inaczej przyciskiem).
    fetch_gugik = Review.open_geoportal

    def open_geoportal(self):
        photo = self.current_photo()
        if photo is None or not photo.gps:
            return
        # 19.0: ten sam przycisk — w Polsce Geoportal, za granicą Mapy.com
        QDesktopServices.openUrl(QUrl((mapy_url if self.photo_abroad(photo) else geoportal_url)(*photo.gps)))

    def __init__(self, app, backend):
        super().__init__(app.root)
        self.app, self.backend = app, backend
        self.photo_folder = backend.folder
        self.window = self
        self._closed = False
        self.finished.connect(self.mark_closed)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("GPS Renamer — Sprawdź i zmień nazwy")
        # 12.6: przyciski Minimalizuj/Maksymalizuj — dwuklik w górną belkę okna powiększa je i przywraca.
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowMinMaxButtonsHint)
        # 14.0: projekt pod Full HD przy skali 125% (1536×864 pkt); przy 150% (1280×720) nic się nie ucina,
        # a prawy panel może się zwinąć. Okno startuje na prawie cały ekran.
        self.setMinimumSize(1000, 600)
        screen = QApplication.primaryScreen()
        free = screen.availableGeometry() if screen is not None else None
        if free is not None:
            self.resize(max(1000, free.width() - 16), max(600, free.height() - 40))
        else:
            self.resize(1520, 820)
        self.history = []
        self.address_source = ""  # 12.4: skąd jest adres w polach (propozycja, mapa, ręcznie…)
        self._note_targets = None
        self.photo_notes = {}
        self.drafts = {}
        self.nearest_drafts = {}
        self.skipped = set()
        self.exceptions = set()
        self.joined = {}
        self.online_candidates = {}
        self.included = set()
        self.range_anchor = None
        self.highlighted = set()
        self.photo_rows = {}
        self.pending_thumbnails = {}
        self.thumbnail_job = None
        self.thumbnail_timer = QTimer(self)
        self.thumbnail_timer.setInterval(40)
        self.thumbnail_timer.timeout.connect(self.load_visible_thumbnail)
        self.groups = {}
        self.group = None
        self.look_at = None
        self.network = QNetworkAccessManager(self)
        self.setObjectName("workbench")
        self.setStyleSheet("""
            QDialog#workbench, QWidget#workDetails, QWidget#workPhotos { background: white; }
            QWidget#workSidebar, QFrame#workHeader { background: #f2f5f9; }
            QFrame#workHeader { border: 1px solid #d5dfe9; border-radius: 6px; }
            QFrame#workHeader QLabel, QLabel#workBrand { background: transparent; }
            QLabel#workBrand { font-weight: 600; }
            QLabel#workTitle { font-size: 13.5pt; font-weight: 600; background: white; }
            QLabel#workReason { background: #fff0cc; color: #2b3038; padding: 6px 9px; border-radius: 4px; }
            QFrame#workCandidates { background: #f7f9fc; border: 1px solid #dce5ef; border-radius: 4px; }
            QLabel#candidateCaption { font-weight: 600; background: transparent; }
            QLabel#candidateHint { color: #40546b; background: transparent; }
            QListWidget#workGroups { background: #f2f5f9; border: none; }
            QListWidget#workGroups::item { background: white; border: 1px solid #d5dfe9;
                border-radius: 5px; padding: 4px 7px; margin: 2px 2px 2px 0; color: #182738; }
            QListWidget#workGroups::item:selected { background: #e2effd; border-color: #b6d2f3; }
            QListWidget#workGroups::item:disabled { background: #f2f5f9; border-color: transparent; color: #405a74; }
            QFrame#workOperations { background: white; border: 1px solid #d5dfe9; border-radius: 4px; }
            QFrame#workPhotoRow[highlighted="true"],
            QFrame#workPhotoRow[highlighted="true"] QLabel,
            QFrame#workPhotoRow[highlighted="true"] QCheckBox,
            QFrame#workPhotoRow[highlighted="true"] QPushButton#workFilename { background: #e2effd; }
            QScrollArea#workScroll { background: white; border: none; }
            QPushButton[bestCandidate="true"], QPushButton#primary[bestCandidate="true"] {
                border: 2px solid #1f6feb; }
            QPushButton#chip { border: 1px solid #d0d7de; border-radius: 11px; padding: 2px 2px; background: white;
                color: #3a4450; font-size: 7.5pt; min-width: 0px; }
            QPushButton#chip:checked { background: #fff4d6; border-color: #bf8700; color: #5c3d00; font-weight: 600; }
            QPushButton#stage { border: none; background: transparent; color: #57606a; padding: 3px 10px;
                border-radius: 12px; }
            QPushButton#stage:hover { color: #0b3d91; }
            QPushButton#stage[current="true"] { background: #e2effd; color: #0b3d91; font-weight: 600; }
            QLabel#stageArrow { color: #a0a8b0; background: transparent; }
            QLabel#counter { color: #3a4450; background: transparent; }
            QProgressBar#counterBar { background: #e6e9ec; border: none; border-radius: 3px; max-height: 6px; }
            QProgressBar#counterBar::chunk { background: #1a7f37; border-radius: 3px; }
            QFrame#workPhotoRow { background: white; border-top: 1px solid #d5dfe9; }
            QFrame#workPhotoRow QLabel, QFrame#workPhotoRow QCheckBox { background: white; }
            QPushButton#workFilename { background: white; border: none; text-align: left;
                padding: 0px; font-weight: 600; }
            QPushButton#workFilename:hover { color: #175597; }
            QPushButton#skipPhoto { background: transparent; border: 1px solid transparent; color: #7a8794;
                font-size: 8pt; padding: 1px 6px; }
            QPushButton#skipPhoto:hover { color: #a40e26; border-color: #e5b8be; background: #fff5f6; }
            QWidget#workSide { background: white; }
            QWidget#workSideStrip { background: #f2f5f9; border-left: 1px solid #d5dfe9; }
            QWidget#workSideStrip QToolButton { border: none; background: transparent; font-size: 13pt; color: #40546b;
                padding: 3px; }
            QWidget#workSideStrip QToolButton:hover { background: #e2effd; border-radius: 4px; }
            QTabWidget#workSideTabs::pane { border: 1px solid #d5dfe9; border-top: none; }
            QTabWidget#workSideTabs QTabBar::tab { padding: 5px 12px; color: #57606a; background: transparent;
                border: none; border-bottom: 2px solid transparent; }
            QTabWidget#workSideTabs QTabBar::tab:selected { color: #0b3d91; border-bottom: 2px solid #1f6feb;
                font-weight: 600; }
            QTabWidget#workSideTabs QTabBar::tab:hover { color: #0b3d91; }
            QPushButton#infoHeader { border: none; border-bottom: 1px solid #e3e8ee; background: transparent;
                font-weight: 600; text-align: left; padding: 5px 0px 3px 0px; color: #182738; border-radius: 0px; }
            QPushButton#infoHeader:checked { background: transparent; }
            QPushButton#infoHeader:hover { color: #0b3d91; }
            QWidget#infoBody, QScrollArea#infoScroll { background: white; }
            QLabel#workPreview { background: #eaf2fb; border: 1px solid #b9d3ee; border-radius: 4px;
                padding: 4px 9px; color: #182738; }
        """)
        self._build()
        self._refresh()
        self.restore_review()

    def restore_review(self):
        """14.0: „Kontynuuj” — wybory ✎ (nie zatwierdzone), pominięte i ostatnia grupa z poprzedniej pracy."""
        loader = getattr(self.app, "load_review_state", None)
        state = loader() if callable(loader) else {}
        if not isinstance(state, dict) or not state:
            self._saved_review = None
            return
        by_name = {photo.name: photo for photo in self.photos}
        drafts = {name: tuple(parts) for name, parts in (state.get("drafts") or {}).items()
                  if name in by_name and not by_name[name].confirmed
                  and isinstance(parts, (list, tuple)) and len(parts) == 3}
        skipped = {name for name in state.get("skipped") or [] if name in by_name}
        self.nearest_drafts.update(drafts)
        self.skipped.update(skipped)
        self._saved_review = self.review_snapshot()
        if drafts or skipped:
            self._refresh()
        last = state.get("last_photo")
        if last in by_name:
            for row in range(self.photo_list.count()):
                item = self.photo_list.item(row)
                group = self.groups.get(item.data(ROLE))
                if group is not None and any(p.name == last for p in group.members):
                    self.photo_list.setCurrentItem(item, QItemSelectionModel.SelectionFlag.ClearAndSelect)
                    self.photo_list.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
                    break
        if drafts:
            self.message.setText(f"Przywrócono wybrane adresy (✎) z poprzedniej pracy · {quantity(len(drafts))}. "
                                 "Zatwierdź je albo zmień.")

    def review_snapshot(self):
        return {"drafts": {name: list(parts) for name, parts in sorted(self.nearest_drafts.items())},
                "skipped": sorted(self.skipped),
                "last_photo": self.look_at.name if self.look_at else ""}

    def persist_review(self):
        """14.0: zapis wyborów ✎ do pliku pracy — tylko gdy coś się zmieniło."""
        saver = getattr(self.app, "save_review_state", None)
        if not callable(saver) or not hasattr(self, "_saved_review") or self._closed:
            return
        snapshot = self.review_snapshot()
        if snapshot == getattr(self, "_saved_review", None):
            return
        self._saved_review = snapshot
        saver(**snapshot)

    def mark_closed(self):
        self.persist_review()
        self._closed = True
        self.thumbnail_timer.stop()

    def _build(self):
        main = QVBoxLayout(self)
        topbar = QFrame()
        topbar.setObjectName("workHeader")
        navigation = QHBoxLayout(topbar)
        navigation.setContentsMargins(12, 4, 12, 4)
        brand = QLabel("GPS Renamer")
        brand.setObjectName("workBrand")
        navigation.addWidget(brand)
        navigation.addSpacing(18)
        # 14.0: pasek etapów „Dane › Sprawdź › Gotowe” (klik w „Dane” — powrót do ekranu głównego)
        self.stage_buttons = {}
        for index, (key, text) in enumerate((("data", "✔ Dane"), ("check", "② Sprawdź"), ("done", "③ Gotowe"))):
            if index:
                arrow = QLabel("›")
                arrow.setObjectName("stageArrow")
                navigation.addWidget(arrow)
            control = QPushButton(text)
            control.setObjectName("stage")
            control.setProperty("current", key == "check")
            navigation.addWidget(control)
            self.stage_buttons[key] = control
        self.stage_buttons["data"].clicked.connect(self.return_to_analysis)
        self.stage_buttons["data"].setToolTip("Wróć do ekranu głównego (zdjęcia, trasy, lista budynków)")
        self.stage_buttons["done"].clicked.connect(lambda: self.set_phase_filter("done"))
        self.stage_buttons["done"].setToolTip("Pokaż grupy gotowe do zmiany nazwy i zapisane")
        navigation.addStretch(1)
        self.counter = QLabel()
        self.counter.setObjectName("counter")
        self.counter.setTextFormat(Qt.TextFormat.RichText)
        self.list_progress = QLabel()
        self.list_progress.setObjectName("counter")
        navigation.addWidget(self.list_progress)
        navigation.addSpacing(14)
        navigation.addWidget(self.counter)
        from PySide6.QtWidgets import QProgressBar
        self.counter_bar = QProgressBar()
        self.counter_bar.setObjectName("counterBar")
        self.counter_bar.setTextVisible(False)
        self.counter_bar.setFixedWidth(180)
        self.counter_bar.setFixedHeight(6)
        navigation.addWidget(self.counter_bar)
        navigation.addSpacing(14)
        help_btn = help_button(self, "Okno „Sprawdź i zmień nazwy”", "Pomoc")
        help_btn.setObjectName("stage")
        navigation.addWidget(help_btn)
        main.addWidget(topbar)
        # 12.7: prawy panel (mapa) sięga do samego dołu, do belki z copyright — dolne przyciski stoją tylko pod
        # listą grup i blokiem zdjęć. Zewnętrzny podział: [lista + zdjęcia + przyciski] | [panel].
        self.outer_split = QSplitter()
        self.outer_split.splitterMoved.connect(lambda *_: self.sync_bottom_bar())
        main.addWidget(self.outer_split, 1)
        work_area = QWidget()
        self.work_column = QVBoxLayout(work_area)
        self.work_column.setContentsMargins(0, 0, 0, 0)
        self.work_column.setSpacing(6)
        self.outer_split.addWidget(work_area)
        split = QSplitter()
        self.split = split
        split.splitterMoved.connect(lambda *_: self.sync_bottom_bar())
        self.work_column.addWidget(split, 1)
        self.sidebar = QWidget()
        self.sidebar.setObjectName("workSidebar")
        left = QVBoxLayout(self.sidebar)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Szukaj ulicy lub pliku")
        self.search.textChanged.connect(self.render_groups)
        # 14.0: filtry z liczbami zamiast ptaszka „Tylko wymagające decyzji” (klik — tylko ta sekcja, drugi klik — wszystko)
        self.phase_filter = None
        self.chip_bar = QWidget()
        chips = QHBoxLayout(self.chip_bar)
        chips.setContentsMargins(0, 0, 0, 0)
        chips.setSpacing(4)
        self.chips = {}
        for key, text, tip in (("review", "Decyzja", "Grupy, które wymagają Twojej decyzji"),
                               ("certain", "Pewne", "Grupy z pewną propozycją — wystarczy zatwierdzić"),
                               ("done", "Gotowe", "Zatwierdzone (✔) i zapisane (●)"),
                               ("skip", "Pominięte", "Zdjęcia odłożone przyciskiem „Pomiń”")):
            control = QPushButton(text)
            control.setObjectName("chip")
            control.setCheckable(True)
            control.setToolTip(tip)
            # 14.0: cztery równe przyciski (szerokość tylko z podziału, nie z długości napisu).
            control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            control.clicked.connect(lambda _checked=False, value=key: self.set_phase_filter(value))
            chips.addWidget(control, 1)
            self.chips[key] = control
        self.photo_list = QListWidget()
        self.photo_list.setObjectName("workGroups")
        self.photo_list.setIconSize(QSize(18, 18))
        self.photo_list.setWordWrap(True)
        self.photo_list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.photo_list.currentItemChanged.connect(self.select_photo)
        self.photo_list.itemSelectionChanged.connect(self.update_status)
        # 12.0: sortowanie listy grup — według adresu albo czasu (kolejność chodzenia po terenie).
        sort_row = QHBoxLayout()
        sort_row.addWidget(QLabel("Sortuj:"))
        self.sort_settings = QSettings("GPS Renamer", "Sprawdz")
        saved_mode = self.sort_settings.value("sort_mode", "address")
        self.sort_mode = saved_mode if saved_mode in ("time", "events") else "address"
        self.sort_buttons = {}
        for mode, text in (("address", "Adres"), ("time", "Czas"), ("events", "Wydarzenia")):  # 16.0
            control = button(sort_row, text, lambda _checked=False, value=mode: self.set_sort_mode(value))
            control.setCheckable(True)
            # 12.3: przyciski rozciągnięte po równo na szerokość bloku (miejsce na kolejny, np. „Wydarzenia”).
            control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            sort_row.setStretch(sort_row.count() - 1, 1)
            self.sort_buttons[mode] = control
        # 12.3: przy sortowaniu „Czas” — wybór aparatu (każdy telefon ma swoją trasę).
        self.camera_filter = str(self.sort_settings.value("camera_filter", "") or "")
        self.camera_bar = QWidget()
        # 14.0: siatka równych przycisków, najwyżej 4 w rzędzie (więcej aparatów → kolejny rząd).
        self.camera_row = QGridLayout(self.camera_bar)
        self.camera_row.setContentsMargins(0, 0, 0, 0)
        self.camera_row.setSpacing(4)
        self.camera_buttons = {}
        self.camera_bar.resizeEvent = lambda event: (QWidget.resizeEvent(self.camera_bar, event),
                                                     self.layout_camera_grid())
        self.camera_bar.hide()
        self.refresh_sort_buttons()
        left.addWidget(self.search)
        left.addLayout(sort_row)
        self.progress_label = QLabel()
        self.progress_label.setObjectName("muted")
        self.progress_label.setStyleSheet("background: transparent; color: #40546b; font-size: 8.5pt;")
        left.addWidget(self.camera_bar)
        # 14.0: obok licznika — skok do następnej grupy, która czeka na decyzję.
        progress_row = QHBoxLayout()
        progress_row.setContentsMargins(0, 0, 0, 0)
        progress_row.addWidget(self.progress_label, 1)
        self.next_decision_btn = QPushButton("Następna do decyzji ›")
        self.next_decision_btn.setObjectName("linkButton")
        self.next_decision_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.next_decision_btn.setFlat(True)
        self.next_decision_btn.setStyleSheet("QPushButton { color: #0b4fb5; border: none; background: transparent;"
                                             " padding: 0 2px; font-size: 8.5pt; }"
                                             "QPushButton:hover { text-decoration: underline; }"
                                             "QPushButton:disabled { color: #9aa4ae; }")
        self.next_decision_btn.setToolTip("Przechodzi do następnej grupy, która wymaga Twojej decyzji (skrót: F3)")
        self.next_decision_btn.clicked.connect(self.next_decision)
        progress_row.addWidget(self.next_decision_btn)
        left.addWidget(self.chip_bar)
        left.addLayout(progress_row)
        left.addWidget(self.photo_list)
        # 12.5: legenda symboli stanu pod listą grup
        # 12.6: legenda z tymi samymi kolorowymi znaczkami co na liście.
        # 14.0: legenda w kolorach wspólnej palety; na wąskiej kolumnie zawija się do dwóch linii (nic nie jest ucinane)
        marks = {"none": "○", "draft": "●", "ready": "●", "done": "●"}
        legend = QLabel("&nbsp;&nbsp; ".join(
            f"<span style='white-space:nowrap'><span style='color:{STATE_COLORS[kind]}'>{marks[kind]}</span>&nbsp;{text}</span>"
            for kind, text in (("none", "bez adresu"), ("draft", "wybrany"), ("ready", "zatwierdzony"),
                               ("done", "zapisane"))))
        legend.setTextFormat(Qt.TextFormat.RichText)
        legend.setWordWrap(True)
        legend.setAlignment(Qt.AlignmentFlag.AlignCenter)
        legend.setStyleSheet("font-size: 7.5pt; color: #57606a; background: transparent;")
        left.addWidget(legend)
        split.addWidget(self.sidebar)
        details = QWidget()
        details.setObjectName("workDetails")
        right = QVBoxLayout(details)
        top = QHBoxLayout()
        self.title = ElidedLabel()
        self.title.setObjectName("workTitle")
        top.addWidget(self.title, 1)
        self.title.setMinimumWidth(0)
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.show_folder = button(top, "Pokaż w folderze", self.show_in_explorer)
        self.show_folder.setToolTip("Otwiera Eksplorator i podświetla wybrane zdjęcia grupy\n"
                                    "(podświetlone na niebiesko, a bez podświetlenia — zaznaczone; prawy przycisk "
                                    "myszy na zdjęciu pokazuje jedno zdjęcie).")
        self.expand_btn = button(top, "Rozwiń panel", self.toggle_panel)
        right.addLayout(top)
        self.reason = QLabel()
        self.reason.setObjectName("workReason")
        self.reason.setWordWrap(True)
        right.addWidget(self.reason)
        self.candidate_panel = QFrame()
        self.candidate_panel.setObjectName("workCandidates")
        candidate_layout = QVBoxLayout(self.candidate_panel)
        candidate_layout.setContentsMargins(8, 5, 8, 5)
        candidate_layout.setSpacing(4)
        caption = QLabel("Propozycje adresów")
        caption.setObjectName("candidateCaption")
        caption_row = QHBoxLayout()
        caption_row.addWidget(caption)
        caption_row.addStretch()
        # 12.7: zawsze widać, kogo dotyczy klik w propozycję — całej grupy czy podświetlonych zdjęć.
        self.target_info = QLabel()
        self.target_info.setObjectName("candidateHint")
        caption_row.addWidget(self.target_info)
        candidate_layout.addLayout(caption_row)
        self.options = QHBoxLayout()
        self.options.setSpacing(5)
        candidate_layout.addLayout(self.options)
        # 12.0: drugi rząd propozycji, używany tylko gdy kandydatów jest więcej niż 3 (najwyżej 6).
        self.options_more = QHBoxLayout()
        self.options_more.setSpacing(5)
        candidate_layout.addLayout(self.options_more)
        self.candidate_panel.setMinimumHeight(80)
        right.addWidget(self.candidate_panel)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("workScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumHeight(125)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.verticalScrollBar().valueChanged.connect(self.queue_visible_thumbnails)
        right.addWidget(self.scroll, 1)
        self.map_group_key = None
        # 12.4: jeden sposób zatwierdzania — przyciski obok pól adresu (adres z propozycji, z mapy czy wpisany).
        fields = QHBoxLayout()
        self.fields = []
        for label in ("Miejscowość", "Ulica", "Numer"):
            col = QVBoxLayout()
            # 15.0: te same pola przyjmują też działkę (obręb, dz.) i oddział leśny (leśn., oddz.).
            caption = QLabel({"Ulica": "Ulica / obręb / las", "Numer": "Nr / działka"}.get(label, label))
            caption.setToolTip("Dla zdjęć z lasu i pól: np. „obr. 12” + „dz. 45/3” albo „leśn. Bażyny” + „oddz. 123a”.")
            caption.setStyleSheet("background: transparent; color: #57606a;")
            col.addWidget(caption)
            edit = QLineEdit()
            edit.setAccessibleName(label)
            edit.textChanged.connect(self.update_status)
            edit.textEdited.connect(self.remember_current)
            edit.textEdited.connect(lambda _text: self.set_address_source("✎ wpisany ręcznie"))
            col.addWidget(edit)
            fields.addLayout(col, 1 if label == "Numer" else 2)
            self.fields.append(edit)
        # 12.7: „Zatwierdź grupę” — zdjęcia z adresem (✎) przechodzą do „Gotowe”, lista idzie do następnej grupy.
        self.confirm_btn = QPushButton("✔ Zatwierdź grupę")
        self.confirm_btn.setObjectName("primary")
        self.confirm_btn.setProperty("emphasis", True)
        self.confirm_btn.clicked.connect(self.confirm_group)
        self.confirm_btn.setToolTip("Zdjęcia z przypisanym adresem (✎) przechodzą do „Gotowe do zmiany nazwy”\n"
                                    "(każdy adres osobno); zdjęcia bez adresu zostają w grupie. Skrót: Enter.\n"
                                    "Gdy nic nie przypisano — zatwierdza adres z pól dla podświetlonych zdjęć (albo całej grupy).")
        self.area_btn = QPushButton("Nazwa obszaru")
        self.area_btn.setToolTip("Użyj nazwy obszaru z pola Miejscowość (np. „Jezioro Drwęckie”) zamiast adresu.")
        self.area_btn.clicked.connect(self.apply_area)
        for control in (self.confirm_btn, self.area_btn):
            fields.addWidget(control, 0, Qt.AlignmentFlag.AlignBottom)
        right.addLayout(fields)
        # 12.4: notatka dla zdjęć (grupy, kilku grup albo podświetlonych zdjęć) — w Excelu i opcjonalnie w nazwie.
        note_row = QHBoxLayout()
        note_caption = QLabel("Notatka")
        note_caption.setObjectName("muted")
        note_caption.setStyleSheet("background: transparent; color: #57606a;")
        note_row.addWidget(note_caption)
        self.note_edit = QLineEdit()
        self.note_edit.setAccessibleName("Notatka")
        self.note_edit.setPlaceholderText("np. Szafka Vectra uszkodzona — zapis po Enter albo po wyjściu z pola")
        self.note_edit.textEdited.connect(self.note_edited)
        self.note_edit.editingFinished.connect(self.save_note)
        note_row.addWidget(self.note_edit, 1)
        self.note_in_name = QCheckBox("do nazwy pliku")
        self.note_in_name.setToolTip("Notatka trafi do nowej nazwy pliku, za adresem (długa notatka jest skracana).")
        self.note_in_name.toggled.connect(self.note_toggled)
        note_row.addWidget(self.note_in_name)
        right.addLayout(note_row)
        # 16.0: rodzaj notatki (pastylki) i „Oznacz na zdjęciu”
        kind_row = QHBoxLayout()
        kind_row.setSpacing(6)
        kind_caption = QLabel("Rodzaj")
        kind_caption.setStyleSheet("background: transparent; color: #57606a;")
        kind_row.addWidget(kind_caption)
        self.note_kind = ""
        self.kind_buttons = {}
        for kind in NOTE_KINDS:
            chip = QPushButton(kind)
            chip.setCheckable(True)
            chip.setObjectName("chip")
            color = NOTE_COLORS[kind]
            chip.setStyleSheet(f"QPushButton#chip {{ background: white; border: 1px solid {color}; border-radius: 11px;"
                               f" padding: 2px 12px; color: {color}; min-height: 18px; }}"
                               f"QPushButton#chip:checked {{ background: {color}; color: white; font-weight: 600; }}"
                               "QPushButton#chip:disabled { border-color: #d0d7de; color: #a0a7ae; }")
            chip.clicked.connect(lambda checked, value=kind: self.note_kind_clicked(value, checked))
            kind_row.addWidget(chip)
            self.kind_buttons[kind] = chip
        kind_row.addStretch(1)
        self.mark_btn = QPushButton("✎ Oznacz na zdjęciu")
        self.mark_btn.setToolTip("Strzałka, kółko, prostokąt i podpis na kopii zdjęcia (oryginał bez zmian).")
        self.mark_btn.clicked.connect(self.mark_photo)
        kind_row.addWidget(self.mark_btn)
        right.addLayout(kind_row)
        # 12.3: podpowiedzi ulic i numerów — najpierw lista obiektów (✔ i ID), potem PRG w okolicy zdjęcia.
        self._lookup = None
        self._completion_keys = {}
        self.map_timer = QTimer(self)
        self.map_timer.setInterval(400)
        self.map_timer.timeout.connect(self.take_map_pick)
        self.completers = []
        for index, edit in enumerate(self.fields[1:], 1):
            completer = QCompleter(QStandardItemModel(self), self)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(Qt.MatchFlag.MatchContains if index == 1 else Qt.MatchFlag.MatchStartsWith)
            completer.setCompletionRole(Qt.ItemDataRole.UserRole)
            completer.setMaxVisibleItems(12)
            edit.setCompleter(completer)
            edit.textEdited.connect(lambda _text, i=index: self.refresh_completions(i))
            edit.setProperty("completionField", index)
            edit.installEventFilter(self)
            self.completers.append(completer)
        self.context_actions = QHBoxLayout()
        right.addLayout(self.context_actions)
        self.preview = QLabel()
        self.preview.setObjectName("workPreview")
        self.preview.setWordWrap(True)
        self.preview.setTextFormat(Qt.TextFormat.RichText)
        tools = QHBoxLayout()
        tools.addWidget(self.preview, 1)
        # 12.5: mapy są w prawym panelu (zakładka „Mapa”); tu zostaje tylko adres dla grupy i nowa nazwa.
        # Bez Qt WebEngine przycisk „Wybierz na mapie” otwiera mapę w przeglądarce, jak w 12.4.
        self.direction_map = QPushButton("Wybierz na mapie\nzobacz kierunki")
        self.direction_map.clicked.connect(self.show_direction_map)
        self.direction_map.setStyleSheet("QPushButton { font-size: 8pt; padding: 4px 18px; border: 1px solid #2da44e; border-radius: 4px; background: white; }"
                                         "QPushButton:hover { background: #eafbee; }")
        self.direction_map.setToolTip("Mapa wyboru adresu: miejsca i kierunki zdjęć z grupy, propozycje adresów\n"
                                      "i budynki z listy. Kliknij na mapie, aby wpisać adres w pola powyżej.")
        self.map_button = QPushButton("OSM ↗")
        self.map_button.clicked.connect(self.open_map)
        self.map_button.setToolTip("Otwiera miejsce zdjęcia na openstreetmap.org w przeglądarce")
        self.geoportal = QPushButton("Geoportal ↗")
        self.geoportal.clicked.connect(self.open_geoportal)
        self.geoportal.setToolTip("Otwiera miejsce zdjęcia w Geoportalu w przeglądarce")
        if QWebEngineView is None:
            tools.addWidget(self.direction_map)
            maps_height = self.direction_map.sizeHint().height()
            for control in (self.map_button, self.geoportal):
                tools.addWidget(control)
                control.setFixedHeight(maps_height)
        right.addLayout(tools)
        split.addWidget(details)
        self.build_side_panel(self.outer_split)
        split.setSizes([270, 560])
        split.setStretchFactor(1, 1)
        split.setCollapsible(1, False)
        self.outer_split.setStretchFactor(0, 1)
        self.outer_split.setStretchFactor(1, 1)
        self.outer_split.setCollapsible(0, False)
        details.setMinimumWidth(500)
        self.sidebar.setMinimumWidth(280)

        decision = section(self.work_column, "", horizontal=True)
        decision.setSpacing(4)
        self.decision_row = decision
        # 12.4: pod listą grup — przygotowanie wszystkich grup; razem tak szerokie jak lista (kreska pod jej granicą).
        self.prep_box = QWidget()
        prep = QHBoxLayout(self.prep_box)
        prep.setContentsMargins(0, 0, 0, 0)
        prep.setSpacing(4)
        self.nearest_btn = button(prep, "Wybierz najbliższe", self.choose_nearest_addresses)
        self.nearest_btn.setToolTip("Przypisuje (✎) każdemu zdjęciu we wszystkich grupach najbliższy adres — "
                                    "potem wystarczy przejrzeć i zatwierdzić.")
        self.certain_btn = button(prep, "Zatwierdź pewne", self.confirm_certain)
        decision.addWidget(self.prep_box)
        self.prep_divider = QFrame()
        self.prep_divider.setFixedWidth(1)
        self.prep_divider.setStyleSheet("background: #c9cdd1; border: none;")
        decision.addWidget(self.prep_divider)
        operations = QFrame()
        operations.setObjectName("workOperations")
        actions = QHBoxLayout(operations)
        actions.setContentsMargins(5, 3, 5, 3)
        actions.setSpacing(4)
        # 12.6: ramka z głównymi przyciskami wypełnia całą belkę między kreskami; przyciski obok siebie, po równo.
        decision.addWidget(operations, 1)
        # 12.5: jeden główny przycisk — zatwierdza wybrane adresy, zmienia nazwy i zapisuje Excela.
        self.rename_btn = button(actions, "Zmień nazwy i zapisz Excel", self.commit_all, primary=True)
        self.undo_btn = button(actions, "↶ Cofnij", self.undo)
        self.decision_buttons = (self.nearest_btn, self.certain_btn, self.confirm_btn,
                                 self.area_btn, self.rename_btn, self.undo_btn)
        button_size = QSize(140, 0)
        for control in self.decision_buttons:
            control.setStyleSheet("font-size: 8pt; padding-left: 9px; padding-right: 9px;")
            control.ensurePolished()
            label = control.text()
            control.setText(f"{label} · {quantity(888)}")
            button_size = button_size.expandedTo(control.sizeHint())
            control.setText(label)
        button_size.setHeight(max(button_size.height() + 6, 32))
        for control in self.decision_buttons:
            label = control.text()
            control.setText(f"{label} · 88")
            control.setMinimumWidth(control.sizeHint().width())
            control.setText(label)
            control.setFixedHeight(button_size.height())
            control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            control.setMaximumWidth(button_size.width())
        # 12.4: przyciski pod listą rozciągają się razem z nią (bez górnej granicy, z małym minimum).
        for control in (self.nearest_btn, self.certain_btn):
            control.setMinimumWidth(80)
            control.setMaximumWidth(16777215)
        self.prep_divider.setFixedHeight(button_size.height())
        self.prep_natural = 2 * button_size.width() + 4
        # 12.5: główny przycisk szerszy (druga linijka: liczba zdjęć · zapis do Excela), wyróżniony kolorem.
        self.rename_btn.setText(f"Zmień nazwy i zapisz Excel · {quantity(888)}")
        wide = self.rename_btn.sizeHint().width() + 16
        self.rename_btn.setText("Zmień nazwy i zapisz Excel")
        self.rename_btn.setMinimumWidth(wide)
        for control in (self.rename_btn, self.undo_btn):
            control.setMaximumWidth(16777215)
            actions.setStretchFactor(control, 1)
        # 12.6: pola adresu tej samej wysokości co przyciski obok nich (licują górą i dołem).
        for field in self.fields:
            field.setFixedHeight(button_size.height())
        self.rename_btn.setStyleSheet("QPushButton { font-size: 8.5pt; padding-left: 9px; padding-right: 9px;"
                                      " font-weight: 600; color: white; background: #2f5d8a; border: 1px solid #2f5d8a;"
                                      " border-radius: 3px; }"
                                      "QPushButton:hover { background: #2a62a3; }"
                                      "QPushButton:disabled { color: #9aa4ae; background: #f4f4f4; border-color: #d1d4d7;"
                                      " font-weight: normal; }")
        self.confirm_btn.setStyleSheet(self.rename_btn.styleSheet())
        operations.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # 12.7: „Otwórz Excel” obok „Cofnij” — wszystko, co dotyczy wyniku pracy, w jednej ramce.
        # „Mapa trasy” znika z belki: trasę pokazuje przycisk „Trasa” pod mapą, a na cały ekran —
        # „Otwórz mapę w nowym oknie”.
        self.excel_open_btn = QToolButton()
        self.excel_open_btn.setText("Otwórz Excel")
        self.excel_open_btn.setIcon(session_icon("sheet_open"))
        self.excel_open_btn.setToolTip("Zapisuje zakładkę „Dokumentacja zdjęciowa” i otwiera plik listy w Excelu.")
        self.excel_open_btn.clicked.connect(self.open_excel_now)
        self.excel_open_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.excel_open_btn.setIconSize(QSize(18, 18))
        self.excel_open_btn.setStyleSheet(
            "QToolButton { font-size: 8pt; background: white; border: 1px solid #d1d4d7; border-radius: 3px;"
            " padding: 0px 10px; }"
            "QToolButton:hover { background: #f3f6f9; }"
            "QToolButton:disabled { color: #9aa4ae; background: #f4f4f4; }")
        self.excel_open_btn.setFixedHeight(button_size.height())
        self.excel_open_btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        actions.addWidget(self.excel_open_btn)
        # 15.0: wynik dla QGIS (GeoPackage EPSG:2180) i raport PDF z kontrolą kompletności — obok Excela.
        self.qgis_open_btn = QToolButton()
        self.qgis_open_btn.setText("QGIS")
        self.qgis_open_btn.setToolTip("Zapisuje plik GeoPackage (układ z Ustawień › QGIS, domyślnie EPSG:2180)\n"
                                      "z warstwami „zdjecia”, „obiekty” i „trasy” i otwiera go w QGIS. Zdjęcia są załącznikami punktów\n"
                                      "(podgląd w formularzu i w dymku). Plik odświeża się przy każdej zmianie nazw.")
        self.qgis_open_btn.clicked.connect(self.open_qgis_now)
        self.pdf_open_btn = QToolButton()
        self.pdf_open_btn.setText("Raport PDF")
        self.pdf_open_btn.setToolTip("Tworzy raport PDF: podsumowanie, kontrola kompletności (obiekty bez zdjęć,\n"
                                     "z jednym zdjęciem, zdjęcia bez GPS) oraz lista obiektów i zdjęć.")
        self.pdf_open_btn.clicked.connect(self.open_pdf_now)
        # 16.1: adresy i notatki ze zdjęć do opisu aktywności w Intervals.icu (gdy trasy są stamtąd)
        self.intervals_btn = QToolButton()
        self.intervals_btn.setText("Opis → Intervals")
        self.intervals_btn.setToolTip("Dopisuje do opisu aktywności w Intervals.icu liczbę zdjęć, miejsca (ulice i numery)\n"
                                      "oraz notatki ze zdjęć zrobionych w czasie treningu. Reszta opisu zostaje.")
        self.intervals_btn.clicked.connect(self.send_intervals_now)
        has_fn = getattr(self.backend, "has_intervals_tracks", None)
        self.intervals_btn.setVisible(bool(callable(has_fn) and has_fn()))
        for control in (self.qgis_open_btn, self.pdf_open_btn, self.intervals_btn):
            control.setStyleSheet(self.excel_open_btn.styleSheet())
            control.setFixedHeight(button_size.height())
            control.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            actions.addWidget(control)
        footer = QHBoxLayout()
        # 12.5: Excel otwarty → zapis czeka; program sam ponawia zapis co kilka sekund.
        self.excel_warning = QLabel("⚠ Plik listy jest otwarty w Excelu — zamknij go, program zapisze zmiany sam")
        self.excel_warning.setObjectName("workReason")
        self.excel_warning.hide()
        footer.addWidget(self.excel_warning)
        self.excel_retry = QTimer(self)
        self.excel_retry.setInterval(4000)
        self.excel_retry.timeout.connect(self.retry_excel)
        self.message = QLabel()
        self.message.setWordWrap(True)
        footer.addWidget(self.message, 1)
        # 12.3: gdy plik listy był otwarty w Excelu — ręczne ponowienie zapisu zakładki.
        self.selection_status = QLabel()
        footer.addWidget(self.selection_status)
        copyright_label = QLabel("Copyright © 2026 Rafał Kotyła · Licencja GNU GPL v3")
        copyright_label.setObjectName("muted")
        footer.addWidget(copyright_label)
        main.addLayout(footer)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.confirm_shortcut)
        # 12.0: obsługa z klawiatury (mysz działa jak dotąd). Pola tekstowe dostają swoje klawisze
        # (cyfry, Ctrl + A) — skróty działają, gdy kursor nie stoi w polu.
        QShortcut(QKeySequence("Ctrl+A"), self, activated=self.highlight_all)
        for number in range(1, 6):
            QShortcut(QKeySequence(str(number)), self, activated=lambda n=number: self.choose_option(n))
        QShortcut(QKeySequence(Qt.Key.Key_Return), self, activated=self.enter_pressed)
        QShortcut(QKeySequence(Qt.Key.Key_Enter), self, activated=self.enter_pressed)
        QShortcut(QKeySequence(Qt.Key.Key_Down), self, activated=lambda: self.step_group(1))
        QShortcut(QKeySequence(Qt.Key.Key_Up), self, activated=lambda: self.step_group(-1))
        # 12.7: Delete — pomiń; Esc — bez podświetlenia (cała grupa); ← → — poprzednie / następne zdjęcie.
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self, activated=lambda: self.skip_photos(None))
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self.clear_highlight)
        QShortcut(QKeySequence(Qt.Key.Key_F3), self, activated=self.next_decision)  # 14.0
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=lambda: self.step_photo(-1))
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=lambda: self.step_photo(1))

    # --- 12.5: prawy panel Podgląd | Mapa | Informacje | Tabela ---------------------------------------------
    PANEL_TABS = (("preview", "Podgląd", "▣"), ("map", "Mapa", "⌖"), ("info", "Informacje", "ⓘ"), ("table", "Tabela", "▦"))
    AUTO_COLLAPSE_WIDTH = 1240  # okno węższe niż ok. 1280 punktów → panel zwija się do paska z symbolami

    def build_side_panel(self, split):
        self.side_manual = None  # True/False — wybór użytkownika; None — panel zwija się sam przy wąskim oknie
        self.side_collapsed = False
        self._side_state = {}
        self.side = QWidget()
        self.side.setObjectName("workSide")
        outer = QHBoxLayout(self.side)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        # pasek widoczny, gdy panel jest zwinięty: cztery cienkie symbole zakładek i strzałka „rozwiń”
        self.side_strip = QWidget()
        self.side_strip.setObjectName("workSideStrip")
        strip = QVBoxLayout(self.side_strip)
        strip.setContentsMargins(3, 4, 3, 4)
        strip.setSpacing(4)
        expand = QToolButton()
        expand.setText("⇤")
        expand.setToolTip("Rozwiń panel")
        expand.clicked.connect(lambda: self.set_side_collapsed(False, manual=True))
        strip.addWidget(expand)
        for index, (_key, name, symbol) in enumerate(self.PANEL_TABS):
            control = QToolButton()
            control.setText(symbol)
            control.setToolTip(name)
            control.clicked.connect(lambda _checked=False, i=index: (self.side_tabs.setCurrentIndex(i),
                                                                      self.set_side_collapsed(False, manual=True)))
            strip.addWidget(control)
        strip.addStretch()
        self.side_strip.setFixedWidth(34)
        self.side_strip.hide()
        outer.addWidget(self.side_strip)
        self.side_tabs = QTabWidget()
        self.side_tabs.setObjectName("workSideTabs")
        self.side_tabs.setDocumentMode(True)
        collapse = QToolButton()
        collapse.setText("⇥")
        collapse.setToolTip("Zwiń panel (więcej miejsca na zdjęcia)")
        collapse.setAutoRaise(True)
        collapse.clicked.connect(lambda: self.set_side_collapsed(True, manual=True))
        self.side_tabs.setCornerWidget(collapse, Qt.Corner.TopRightCorner)
        outer.addWidget(self.side_tabs, 1)

        # Podgląd — duże zdjęcie bieżącego pliku (klik → powiększenie)
        self.preview_image = QLabel("Wybierz zdjęcie")
        self.preview_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_image.setObjectName("muted")
        self.preview_image.setMinimumSize(200, 150)
        self.preview_image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.preview_image.mousePressEvent = lambda _event: self.open_lightbox(self.group.members.index(self.look_at)) \
            if self.group and self.look_at in self.group.members else None
        # 14.0: przełącznik Dopasuj / 100% (przy 100% zdjęcie przewija się w panelu)
        preview_page = QWidget()
        preview_layout = QVBoxLayout(preview_page)
        preview_layout.setContentsMargins(0, 0, 0, 4)
        preview_layout.setSpacing(4)
        self.preview_scroll = QScrollArea()
        self.preview_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.preview_scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_scroll.setWidgetResizable(True)
        self.preview_scroll.setWidget(self.preview_image)
        preview_layout.addWidget(self.preview_scroll, 1)
        zoom_row = QHBoxLayout()
        zoom_row.setContentsMargins(4, 0, 4, 4)
        zoom_row.setSpacing(4)
        self.preview_mode = "fit"
        self.preview_mode_buttons = {}
        for mode, text in (("fit", "Dopasuj"), ("full", "100%")):
            control = button(zoom_row, text, lambda _checked=False, value=mode: self.set_preview_mode(value))
            control.setCheckable(True)
            control.setChecked(mode == "fit")
            self.preview_mode_buttons[mode] = control
        # 14.0: te same skróty do map co pod mapą — widoczne też przy podglądzie zdjęcia.
        self.preview_osm = button(zoom_row, "OSM ↗", self.open_map)
        self.preview_osm.setToolTip(self.map_button.toolTip())
        self.preview_geo = button(zoom_row, "Geoportal ↗", self.open_geoportal)
        self.preview_geo.setToolTip(self.geoportal.toolTip())
        for index in range(zoom_row.count()):
            widget = zoom_row.itemAt(index).widget()
            widget.setMinimumWidth(0)
            widget.setStyleSheet("padding-left: 2px; padding-right: 2px;")
            widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            zoom_row.setStretch(index, max(6, len(widget.text())))
        preview_layout.addLayout(zoom_row)
        self.side_tabs.addTab(preview_page, "Podgląd")

        # Mapa — mapa kierunków (ta sama co w przeglądarce) w oknie programu
        map_page = QWidget()
        map_layout = QVBoxLayout(map_page)
        map_layout.setContentsMargins(0, 0, 0, 0)
        map_layout.setSpacing(4)
        self.map_view = None
        if QWebEngineView is not None:
            self.map_view = QWebEngineView()
            settings = self.map_view.settings()
            settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
            # 12.7: mapa mówi do programu przez tytuł strony (klik w klin, stan legendy trasy).
            self.map_view.titleChanged.connect(self.map_title)
            self.map_view.loadFinished.connect(lambda _ok: (setattr(self, "_last_focus", None),
                                                            self.focus_map(zoom=bool(self.highlighted))))
            map_layout.addWidget(self.map_view, 1)
        else:
            missing = QLabel("Mapa w oknie wymaga składnika Qt WebEngine.\nMapa otworzy się w przeglądarce.")
            missing.setAlignment(Qt.AlignmentFlag.AlignCenter)
            missing.setObjectName("muted")
            map_layout.addWidget(missing, 1)
        map_tools = QHBoxLayout()
        map_tools.setContentsMargins(4, 0, 4, 4)
        map_tools.setSpacing(4)
        self.map_mode = "group"
        self.map_mode_buttons = {}
        for mode, text, tip in (("group", "Grupa", "Zdjęcia bieżącej grupy z kierunkami i propozycjami adresów"),
                                ("route", "Trasa", "Cała trasa: każdy aparat, trasa GPX i budynki z listy")):
            control = button(map_tools, text, lambda _checked=False, value=mode: self.set_map_mode(value))
            control.setCheckable(True)
            control.setToolTip(tip)
            self.map_mode_buttons[mode] = control
        # 12.7: jasna nazwa zamiast „Przeglądarka ↗”; otwiera to, co widać (grupę albo trasę), na cały ekran.
        # 14.0: przyciski pod mapą na całą jej szerokość: [Grupa][Trasa][Duża ↗][OSM ↗][Geoportal ↗]
        browser = button(map_tools, "Duża ↗", self.open_map_in_browser)
        browser.setToolTip("Otwórz mapę w nowym oknie: ta sama mapa (grupa albo trasa) w przeglądarce, na cały ekran")
        self.new_window_btn = browser
        for control in (*self.map_mode_buttons.values(), self.map_button, self.geoportal):
            control.setMinimumWidth(0)
            control.setStyleSheet("padding-left: 3px; padding-right: 3px;")
        browser.setMinimumWidth(0)
        browser.setStyleSheet("QPushButton { padding-left: 3px; padding-right: 3px; color: #0b3d91;"
                              " border: 1px solid #1f6feb; border-radius: 3px; background: white; }"
                              "QPushButton:hover { background: #e8f1fd; }")
        map_tools.addWidget(self.map_button)
        map_tools.addWidget(self.geoportal)
        for index in range(map_tools.count()):
            widget = map_tools.itemAt(index).widget()
            if widget is not None:
                widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                map_tools.setStretch(index, max(4, len(widget.text())))
        self.geoportal.setToolTip("Otwiera mapy.geoportal.gov.pl w przeglądarce, w miejscu zdjęcia")
        map_layout.addLayout(map_tools)
        self.side_tabs.addTab(map_page, "Mapa")

        # Informacje — EXIF / IPTC / XMP w zwijanych sekcjach
        info_page = QWidget()
        info_layout = QVBoxLayout(info_page)
        info_layout.setContentsMargins(0, 0, 0, 4)
        self.info_scroll = QScrollArea()
        self.info_scroll.setObjectName("infoScroll")
        self.info_scroll.setWidgetResizable(True)
        self.info_scroll.setFrameShape(QFrame.Shape.NoFrame)
        info_layout.addWidget(self.info_scroll, 1)
        info_tools = QHBoxLayout()
        info_tools.setContentsMargins(4, 0, 4, 0)
        info_tools.addStretch()
        button(info_tools, "Kopiuj wszystko", self.copy_info)
        info_layout.addLayout(info_tools)
        self.info_sections = []
        self.info_open = {"Plik": True, "Aparat": True, "Parametry zdjęcia": True, "Lokalizacja": True,
                          "Autor i opis": True, "Pozostałe EXIF": False}
        self.side_tabs.addTab(info_page, "Informacje")

        # Tabela — podgląd zakładki „Dokumentacja zdjęciowa” na żywo (bez otwierania Excela)
        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(0, 4, 0, 4)
        self.table_counts = QLabel()
        self.table_counts.setObjectName("muted")
        table_layout.addWidget(self.table_counts)
        self.doc_table = QTableWidget()
        self.doc_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.doc_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.doc_table.verticalHeader().setVisible(False)
        self.doc_table.setWordWrap(False)
        self.doc_table.setSortingEnabled(True)
        table_layout.addWidget(self.doc_table, 1)
        self.side_tabs.addTab(table_page, "Tabela")

        self.side_tabs.currentChanged.connect(lambda _index: self.refresh_side_panel())
        self.side_settings = QSettings("GPS Renamer", "Sprawdz")
        self.side_tabs.setCurrentIndex(int(self.side_settings.value("side_tab", 1) or 1))
        self.side.setMinimumWidth(320)
        split.addWidget(self.side)

    def set_side_collapsed(self, collapsed, manual=False):
        if manual:
            self.side_manual = collapsed
        if collapsed == self.side_collapsed:
            return
        self.side_collapsed = collapsed
        self.side_tabs.setVisible(not collapsed)
        self.side_strip.setVisible(collapsed)
        if collapsed:
            self.side.setMinimumWidth(34)
            self.side.setMaximumWidth(34)
        else:
            self.side.setMaximumWidth(16777215)
            self.side.setMinimumWidth(320)
            sizes = self.outer_split.sizes()
            if len(sizes) == 2 and sizes[1] < 320:
                total = sum(sizes)
                side = max(320, int(total * 0.36))
                self.outer_split.setSizes([total - side, side])
            self.refresh_side_panel()
        QTimer.singleShot(0, self.sync_bottom_bar)

    def auto_collapse_side(self):
        """Panel zwija się sam, gdy okno jest węższe niż ok. 1280 punktów (np. laptop 1366×768 albo Full HD przy 150%)."""
        if not hasattr(self, "side") or self.side_manual is not None:
            return
        self.set_side_collapsed(self.width() < self.AUTO_COLLAPSE_WIDTH)

    def refresh_side_panel(self, force=False):
        """Odświeża tylko widoczną zakładkę i tylko gdy zmieniło się zdjęcie, grupa albo dane."""
        if not hasattr(self, "side_tabs") or self.side_collapsed or self._closed:
            return
        index = self.side_tabs.currentIndex()
        if hasattr(self, "side_settings"):
            self.side_settings.setValue("side_tab", index)
        kind = self.PANEL_TABS[index][0]
        photo = self.look_at
        if kind == "preview":
            key = (photo.name if photo else None, getattr(self, "preview_mode", "fit"),
                   self.preview_scroll.viewport().width() // 40, self.preview_scroll.viewport().height() // 40)
            if force or self._side_state.get(kind) != key:
                self._side_state[kind] = key
                self.show_preview_image()
        elif kind == "info":
            key = photo.name if photo else None
            if force or self._side_state.get(kind) != key:
                self._side_state[kind] = key
                self.show_info()
        elif kind == "map":
            members = tuple(sorted(p.name for p in self.group.members)) if self.group else ()
            key = (self.map_mode, self.group.key if self.group and self.map_mode == "group" else None, members
                   if self.map_mode == "group" else len(self.photos))
            if force or self._side_state.get(kind) != key:
                self._side_state[kind] = key
                self.show_embedded_map()
        elif kind == "table":
            self.refresh_table()

    def set_preview_mode(self, mode):
        self.preview_mode = mode
        for key, control in self.preview_mode_buttons.items():
            control.setChecked(key == mode)
            set_button(control, primary=key == mode)
        self.preview_scroll.setWidgetResizable(mode == "fit")
        self._side_state.pop("preview", None)
        self.show_preview_image()

    def show_preview_image(self):
        photo = self.look_at
        if photo is None or self.photo_path(photo) is None:
            self.preview_image.setPixmap(QPixmap())
            self.preview_image.setText("Wybierz zdjęcie")
            return
        if getattr(self, "preview_mode", "fit") == "full":
            reader = QImageReader(str(self.photo_path(photo)))
            reader.setAutoTransform(True)
            image = reader.read()
            if image.isNull():
                self.preview_image.setText("Nie można wczytać podglądu")
                return
            self.preview_image.setPixmap(QPixmap.fromImage(image))
            self.preview_image.resize(image.size())
            self.preview_image.setToolTip(photo.name + " · 100% · kliknij, aby powiększyć")
            return
        size = self.preview_scroll.viewport().size()
        pixmap = self.load_pixmap(photo, QSize(max(200, size.width() - 8), max(150, size.height() - 8)))
        if pixmap.isNull():
            self.preview_image.setText("Nie można wczytać podglądu")
        else:
            self.preview_image.setPixmap(pixmap)
        self.preview_image.setToolTip(photo.name + " · kliknij, aby powiększyć")

    def show_info(self):
        photo = self.look_at
        body = QWidget()
        body.setObjectName("infoBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(2)
        self.info_sections = []
        path = self.photo_path(photo) if photo else None
        if path is None or not path.exists():
            empty = QLabel("Wybierz zdjęcie, aby zobaczyć informacje o pliku.")
            empty.setObjectName("muted")
            layout.addWidget(empty)
        else:
            try:
                self.info_sections = read_info(path)
            except Exception as exc:  # uszkodzony plik nie może zatrzymać okna
                self.info_sections = [("Błąd", [("Odczyt", str(exc))])]
            for title, rows in self.info_sections:
                if not rows:
                    continue
                header = QPushButton()
                header.setObjectName("infoHeader")
                header.setFlat(True)
                header.setCheckable(True)
                header.setChecked(self.info_open.get(title, True))
                header.setCursor(Qt.CursorShape.PointingHandCursor)
                header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                grid_box = QWidget()
                grid = QGridLayout(grid_box)
                grid.setContentsMargins(14, 0, 0, 6)
                grid.setHorizontalSpacing(10)
                grid.setVerticalSpacing(2)
                grid.setColumnStretch(1, 1)
                for row_index, (name, value) in enumerate(rows):
                    label = QLabel(name)
                    label.setObjectName("muted")
                    label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
                    shown = QLabel(value)
                    shown.setWordWrap(True)
                    shown.setTextFormat(Qt.TextFormat.PlainText)
                    shown.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    grid.addWidget(label, row_index, 0)
                    grid.addWidget(shown, row_index, 1)

                def toggle(checked, box=grid_box, control=header, name=title, count=len(rows)):
                    box.setVisible(checked)
                    control.setText(f"{'▾' if checked else '▸'}  {name} ({count})")
                    self.info_open[name] = checked
                header.toggled.connect(toggle)
                toggle(header.isChecked())
                layout.addWidget(header)
                layout.addWidget(grid_box)
        layout.addStretch()
        self.info_scroll.setWidget(body)

    def copy_info(self):
        if self.info_sections:
            QApplication.clipboard().setText(info_as_text(self.info_sections))
            self.message.setText("Skopiowano informacje o pliku do schowka.")

    def refresh_table(self):
        if not hasattr(self, "doc_table") or self.side_collapsed or self.side_tabs.currentIndex() != 3:
            return
        reader = getattr(self.backend, "documentation_rows", None)
        try:
            data = reader() if reader else None
        except (OSError, RuntimeError, ValueError, KeyError) as exc:
            self.table_counts.setText(f"Nie można odczytać listy obiektów: {exc}")
            return
        if data is None:
            self.doc_table.clear()
            self.doc_table.setRowCount(0)
            self.doc_table.setColumnCount(0)
            self.table_counts.setText("Wczytaj listę budynków (okno „Analiza zdjęć”), aby zobaczyć tabelę.")
            return
        headers, lines, counts = data
        from object_list import DONE, MISSING, PENDING
        self.table_counts.setText(f"Dokumentacja zdjęciowa · ✔ {counts[DONE]} · ◐ {counts[PENDING]} · "
                                  f"✖ {counts[MISSING]} · tak jak w Excelu po zapisie")
        fills = {DONE: "#c6efce", PENDING: "#ffeb9c", MISSING: "#ffc7ce"}
        fonts = {DONE: "#006100", PENDING: "#9c5700", MISSING: "#9c0006"}
        self.doc_table.setSortingEnabled(False)
        self.doc_table.clear()
        self.doc_table.setColumnCount(len(headers))
        self.doc_table.setRowCount(len(lines))
        self.doc_table.setHorizontalHeaderLabels(headers)
        state_column = headers.index("Stan") if "Stan" in headers else -1
        for row, (state, values) in enumerate(lines):
            for column, value in enumerate(values):
                item = QTableWidgetItem()
                item.setData(Qt.ItemDataRole.DisplayRole, value if isinstance(value, (int, float)) else str(value or ""))
                if column == state_column:
                    item.setBackground(QColor(fills[state]))
                    item.setForeground(QColor(fonts[state]))
                self.doc_table.setItem(row, column, item)
        header = self.doc_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        self.doc_table.setSortingEnabled(True)

    def set_map_mode(self, mode):
        self.map_mode = mode
        for value, control in self.map_mode_buttons.items():
            control.setChecked(value == mode)
        self.refresh_side_panel(force=True)

    def show_direction_map(self):
        """„Wybierz na mapie”: w oknie programu (zakładka Mapa) albo — bez Qt WebEngine — w przeglądarce."""
        if self.map_view is None:
            self.open_direction_map()
            return
        self.set_side_collapsed(False, manual=self.side_collapsed or self.side_manual)
        self.side_tabs.setCurrentIndex(1)
        self.set_map_mode("group")

    def open_map_in_browser(self):
        if self.map_mode == "route":
            self.open_route_map()
        else:
            self.open_direction_map()

    def show_embedded_map(self):
        for value, control in self.map_mode_buttons.items():
            control.setChecked(value == self.map_mode)
        if self.map_view is None:
            return
        if self.map_mode == "route":
            path = self.open_route_map(external=False)
            if path is not None:
                url = QUrl.fromLocalFile(str(path))
                url.setFragment("legend=" + str(self.side_settings.value("route_legend", "1,0") or "1,0"))
                self.map_view.setUrl(url)
            else:
                self.map_view.setHtml("<p style='font:13px sans-serif;color:#666;padding:20px'>"
                                      "Brak zdjęć z GPS do pokazania na mapie trasy.</p>")
            return
        url = self.open_direction_map(external=False)
        if url:
            self.map_view.setUrl(QUrl(url))
        else:
            self.map_view.setHtml("<p style='font:13px sans-serif;color:#666;padding:20px'>"
                                  "Ta grupa nie ma zdjęć z pozycją GPS.</p>")

    def map_title(self, title):
        """12.7: wiadomości z mapy w oknie: „gps-pick|ctrl|n|plik” (klik w klin), „gps-legend|1|0|…”."""
        parts = str(title or "").split("|", 3)
        if parts[0] == "gps-legend" and len(parts) >= 3:
            self.side_settings.setValue("route_legend", f"{parts[1]},{parts[2]}")
        elif parts[0] == "gps-pick" and len(parts) == 4 and parts[3] in self.photo_rows:
            name = parts[3]
            self._from_map = True
            try:
                if parts[1] == "1":
                    self.highlight_toggle(name)
                else:
                    self.highlight_range(name, False)
                    if self.highlighted != {name}:
                        self.highlighted = {name}
                        self.refresh_highlights()
            finally:
                self._from_map = False
            frame = self.photo_rows.get(name, (None, None))[0]
            if frame is not None and isValid(frame):
                self.scroll.ensureWidgetVisible(frame)

    def focus_map(self, zoom=True):
        """12.7: podświetlone zdjęcia na mapie — pogrubiony klin; mapa obejmuje je (min. 100 m wokół) i propozycje."""
        if self.map_view is None or self.map_mode != "group" or self.side_collapsed:
            return
        chosen = sorted(self.highlighted)
        if zoom and chosen == getattr(self, "_last_focus", None):
            zoom = False  # to samo podświetlenie — nie zabieramy mapy, którą ktoś przesunął
        if zoom or not chosen:
            self._last_focus = chosen
        names = json.dumps(chosen, ensure_ascii=False)
        self.map_view.page().runJavaScript(
            f"window.gpsFocus && window.gpsFocus({names}, {'true' if zoom else 'false'});")

    def return_to_analysis(self):
        self.hide()
        self.app.root.raise_()
        self.app.root.activateWindow()

    def toggle_panel(self):
        visible = self.sidebar.isVisible()
        self.sidebar.setVisible(not visible)
        self.expand_btn.setText("Pokaż grupy" if visible else "Rozwiń panel")
        QTimer.singleShot(0, self.sync_bottom_bar)

    def sync_bottom_bar(self):
        """12.4: kreska w dolnej belce stoi pod granicą listy grup i przesuwa się razem z nią;
        dwa przyciski przed kreską wypełniają szerokość listy."""
        if not hasattr(self, "prep_box"):
            return
        if self.sidebar.isVisible():
            handle = self.split.handle(1)
            center = handle.mapTo(self, QPoint(handle.width() // 2, 0)).x()
            left = self.prep_box.mapTo(self, QPoint(0, 0)).x()
            width = center - left - self.decision_row.spacing()
        else:
            width = self.prep_natural
        self.prep_box.setFixedWidth(max(2 * 80 + 4, width))

    def enter_pressed(self):
        """12.0: Enter w polu tekstowym przechodzi do następnego pola; poza polami zatwierdza wybór."""
        focus = self.focusWidget()
        if focus is self.note_edit:
            self.save_note()
            return
        if isinstance(focus, QLineEdit):
            if focus in self.fields:
                index = self.fields.index(focus)
                if index + 1 < len(self.fields):
                    self.fields[index + 1].setFocus()
                    self.fields[index + 1].selectAll()
                else:
                    # 12.7: Enter w polu „Numer” przypisuje wpisany adres podświetlonym zdjęciom (✎).
                    self.assign_fields()
                    self.photo_list.setFocus()
            return
        self.confirm_shortcut()

    def confirm_shortcut(self):
        if self.confirm_btn.isEnabled():
            self.confirm_group()

    def _refresh(self):
        if self._closed:
            return
        current = self.group.key if self.group else None
        self.rows, self.photos = self.backend.read()
        self._lookup, self._completion_keys = None, {}  # 12.3: lista obiektów mogła się zmienić
        notes = getattr(self.backend, "notes", None)
        self.photo_notes = notes() if notes else {}
        grouped = {}
        by_camera = bool(self.camera_filter and self.sort_mode == "time")
        for photo in self.photos:
            row = self.rows[photo.name]
            proposed = lead(photo)
            if photo.name in self.skipped:
                phase = "skip"
            elif photo.confirmed and row["_safe"] and row["_target"] != row["_original"]:
                phase = "ready"
            elif not photo.confirmed and photo.shadow_address:
                phase = "certain"
            else:
                phase = "review"
            if photo.confirmed:
                value = (row["Miasto"], row["Ulica"], row["Numer budynku"])
                key, title = (phase, address_key(value)), format_address(value)
            elif photo.name in self.joined:
                key, title = self.joined[photo.name]
            elif photo.name in self.exceptions:
                key, title = (phase, photo.name), f"{photo.name} · wyjątek"
            elif not photo.gps:
                key, title = (phase, photo.name), "Bez GPS"
            elif proposed and str(row.get("Powód oceny") or row.get("_reason") or "").startswith("Pozycja GPS zamrożona"):
                # 12.0: grupa z zamrożonym GPS — adres z podpowiedzi, ze znakiem zapytania.
                key, title = (phase, address_key(proposed), "zamrożony"), f"{format_address(proposed)}? · zamrożony GPS"
            elif proposed:
                key, title = (phase, address_key(proposed)), format_address(proposed)
            else:
                lat, lon = photo.gps
                prefix = photo.locality or "GPS"
                key, title = (phase, photo.gps), f"{prefix} · {lat:.5f}, {lon:.5f}"
                if near := self.foreign_candidates(photo):  # 19.0: nazwa zamiast współrzędnych
                    town, place, _number = min(near, key=lambda item: item[1])[0]
                    title = f"{town} · okolica: {place}" if town else f"Okolica: {place}"
                elif self.foreign_missing(photo):
                    title = f"{self.country_name(photo)} · {photo.name}"
            if by_camera:
                # 14.0: przy filtrze aparatu grupy dzielą się według aparatu — wybrany aparat nie pokazuje
                # zdjęć z innych (jeden budynek sfotografowany dwoma telefonami = dwie grupy).
                key = (*key, ("aparat", self.photo_camera(photo)))
            group = grouped.setdefault(key, Group(key, phase, title or photo.name, []))
            group.members.append(photo)
        # 12.4: zdjęcia z już zmienioną nazwą zostają widoczne (sekcja „Zmienione nazwy”, pod nową nazwą).
        renamed = getattr(self.backend, "renamed", None)
        for name, (row, photo, parts) in (renamed() if renamed else {}).items():
            if name in self.rows:
                continue
            self.rows[name] = row
            key = ("done", address_key(parts))
            if by_camera:
                key = (*key, ("aparat", self.photo_camera(photo, row)))
            group = grouped.setdefault(key, Group(key, "done", format_address(parts) or name, []))
            group.members.append(photo)
        for group in grouped.values():
            group.members.sort(key=lambda p: (p.capture_time == "Brak czasu EXIF", p.capture_time, p.name.casefold()))
        self.groups = grouped
        self.compute_frozen_series()
        if current not in grouped and self.look_at is not None:
            # 14.0: po zmianie podziału (filtr aparatu) zostajemy przy grupie z tym samym zdjęciem.
            current = next((g.key for g in grouped.values()
                            if any(p.name == self.look_at.name for p in g.members)), None)
        self.render_groups(current if current in grouped else None)
        self.update_status()
        self.refresh_list_progress()
        self.refresh_table()

    def refresh_list_progress(self):
        """12.0: licznik postępu listy obiektów („27/698 udokumentowanych”)."""
        project = getattr(self.app, "project", None)
        if project is None:
            self.list_progress.hide()
            return
        objects = project.objects
        self.list_progress.setText(f"Lista: {len(project.documented())}/{len(objects.entries)}")
        self.list_progress.setToolTip(f"{objects.name}\nUdokumentowano {len(project.documented())} z "
                                      f"{len(objects.entries)} obiektów — odświeża się po każdym zatwierdzeniu.")
        self.list_progress.show()

    def camera_labels(self):
        """12.3: {ID aparatu: (marka, model, kolor trasy)} — kolory jak na mapie trasy (alfabetycznie po modelu)."""
        found = {}
        for row in self.rows.values():
            camera_id = str(row.get("ID aparatu", "")).strip()
            if camera_id and camera_id not in found:
                found[camera_id] = (str(row.get("Producent aparatu", "")).strip(),
                                    str(row.get("Model aparatu", "")).strip() or "Nieznany aparat")
        models = sorted({model for _brand, model in found.values()})
        out = {}
        for camera_id, (brand, model) in found.items():
            short = model[len(brand):].strip() if brand and model.casefold().startswith(brand.casefold()) else model
            out[camera_id] = (brand.title() if brand.islower() else brand, short or model,
                              ROUTE_COLORS[models.index(model) % len(ROUTE_COLORS)])
        return out

    def refresh_camera_bar(self):
        cameras = self.camera_labels() if self.sort_mode == "time" else {}
        if self.camera_filter and self.camera_filter not in cameras:
            self.camera_filter = ""
        if len(cameras) < 2:
            self.camera_bar.hide()
            self.camera_filter = ""
            return
        if set(self.camera_buttons) != {""} | set(cameras):
            while self.camera_row.count():
                item = self.camera_row.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            self.camera_buttons = {}
            entries = [("", "Wszystkie\naparaty", None)] + [
                    (key, f"{brand}\n{model}" if brand else model, color)
                    for key, (brand, model, color) in sorted(cameras.items(), key=lambda kv: kv[1][1])]
            for index, (camera_id, text, color) in enumerate(entries):
                # 12.3: napis w osobnej etykiecie wyśrodkowanej w przycisku (kropka koloru trasy nie
                # przesuwa tekstu w bok); przycisk sam w sobie nie ma tekstu.
                control = QPushButton()
                control.setCheckable(True)
                control.setStyleSheet("padding: 2px 4px;")
                control.setFixedHeight(40)
                control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                lines = [html.escape(line) for line in text.split("\n")]
                if color:
                    lines[0] = f'<span style="color:{color};">●</span>&nbsp;' + lines[0]
                    control.setToolTip("Tylko zdjęcia z tego aparatu · kolor trasy na mapie trasy")
                caption = QLabel("<br>".join(lines), control)
                caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
                caption.setTextFormat(Qt.TextFormat.RichText)
                caption.setStyleSheet("font-size: 8pt; background: transparent; border: none;")
                caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                inner = QVBoxLayout(control)
                inner.setContentsMargins(4, 2, 4, 2)
                inner.addWidget(caption)
                caption.setWordWrap(True)
                control.clicked.connect(lambda _checked=False, value=camera_id: self.set_camera_filter(value))
                self.camera_row.addWidget(control, 0, index)
                self.camera_buttons[camera_id] = control
            self._camera_per_row = None
            self.layout_camera_grid()
        for camera_id, control in self.camera_buttons.items():
            control.setChecked(camera_id == self.camera_filter)
            set_button(control, primary=camera_id == self.camera_filter)
        self.camera_bar.show()

    def set_camera_filter(self, camera_id):
        self.camera_filter = camera_id
        self.sort_settings.setValue("camera_filter", camera_id)
        self.regroup()

    def regroup(self):
        """14.0: filtr aparatu zmienia podział na grupy — przeliczamy grupy (wybory ✎ zostają, są przy zdjęciach)."""
        if getattr(self, "photos", None) is None or not hasattr(self, "groups"):
            self.render_groups()
            return
        self._refresh()

    def photo_camera(self, photo, row=None):
        row = row if row is not None else self.rows.get(photo.name, {})
        return str(row.get("ID aparatu", "")).strip()

    def camera_matches(self, group):
        if not self.camera_filter or self.sort_mode != "time":
            return True
        return all(self.photo_camera(p) == self.camera_filter for p in group.members)

    def set_sort_mode(self, mode):
        self.sort_mode = mode
        self.sort_settings.setValue("sort_mode", mode)
        self.refresh_sort_buttons()
        self.regroup() if self.camera_filter else self.render_groups()

    @staticmethod
    def wrap_hint(hint, limit=24):
        """14.0: opis propozycji łamany na wiersze po „ · ”, żeby nic nie ucinało się w równych kolumnach."""
        lines, line = [], ""
        for part in str(hint).split(" · "):
            candidate = f"{line} · {part}" if line else part
            if line and len(candidate) > limit:
                lines.append(line)
                line = part
            else:
                line = candidate
        if line:
            lines.append(line)
        return "\n".join(lines[:3])

    CAMERA_BUTTON_MIN = 70

    def layout_camera_grid(self, *_args):
        """14.0: równe przyciski aparatów; gdy kolumna jest wąska — dwa (albo więcej) rzędy zamiast ucinania."""
        controls = list(self.camera_buttons.values())
        if not controls:
            return
        count = len(controls)
        fit = max(1, (self.camera_bar.width() + 4) // (self.CAMERA_BUTTON_MIN + 4))
        per_row = min(count, fit)
        if per_row < count:
            rows = -(-count // per_row)
            per_row = -(-count // rows)  # rzędy możliwie równe (4 aparaty → 2 + 2, nie 3 + 1)
        if per_row == getattr(self, "_camera_per_row", None):
            return
        self._camera_per_row = per_row
        for control in controls:
            self.camera_row.removeWidget(control)
        for column in range(max(count, 8)):
            self.camera_row.setColumnStretch(column, 1 if column < per_row else 0)
        for index, control in enumerate(controls):
            self.camera_row.addWidget(control, index // per_row, index % per_row)

    def refresh_sort_buttons(self):
        for mode, control in self.sort_buttons.items():
            control.setChecked(mode == self.sort_mode)
            set_button(control, primary=mode == self.sort_mode)

    @staticmethod
    def group_start(group):
        times = [p.capture_time for p in group.members if p.capture_time[:4].isdigit()]
        return min(times) if times else "9999"

    def many_cameras(self):
        return len({row.get("ID aparatu", "") for row in self.rows.values()} - {""}) > 1

    def compute_frozen_series(self):
        """12.0: przedziały czasu zamrożonych serii GPS (dla każdego aparatu) i grupy w ich trakcie."""
        self.frozen_series, self.in_series = [], {}
        for group in self.groups.values():
            if len(group.key) < 3 or group.key[2] != "zamrożony":
                continue
            times = [(p.capture_time, self.rows.get(p.name, {}).get("ID aparatu", "")) for p in group.members
                     if p.capture_time[:4].isdigit()]
            for camera in {c for _, c in times}:
                own = sorted(t for t, c in times if c == camera)
                self.frozen_series.append({"camera": camera, "start": own[0], "end": own[-1], "group": group})
        for group in self.groups.values():
            if len(group.key) >= 3 and group.key[2] == "zamrożony":
                continue
            for series in self.frozen_series:
                if any(series["start"] <= p.capture_time <= series["end"]
                       and self.rows.get(p.name, {}).get("ID aparatu", "") == series["camera"] for p in group.members):
                    self.in_series[group.key] = series
                    break

    def render_groups(self, preferred=None):
        current = preferred if isinstance(preferred, tuple) else (self.group.key if self.group else None)
        term = self.search.text().strip().casefold()
        self.refresh_camera_bar()
        self.photo_list.blockSignals(True)
        self.photo_list.clear()
        items = {}
        # 14.0: bloki trasy liczone dla wszystkich widocznych grup naraz — numeracja wspólna dla sekcji
        all_blocks = self.time_blocks([g for g in self.groups.values() if self.camera_matches(g)]) \
            if self.sort_mode == "time" else {}
        for phase, label in PHASES.items():
            if self.phase_filter and phase not in self.FILTER_PHASES[self.phase_filter]:
                continue
            candidates = [g for g in self.groups.values() if g.phase == phase and self.camera_matches(g)
                          and term in (g.title + " " + " ".join(p.name for p in g.members)
                                       + " " + " ".join(self.note_label(p.name) for p in g.members)).casefold()]
            if self.sort_mode == "events":  # 16.0: tylko grupy z notatką, po kolei w czasie
                candidates = [g for g in candidates if any(self.photo_notes.get(p.name) for p in g.members)]
                candidates.sort(key=lambda g: (self.group_start(g), g.title.casefold()))
                if not candidates:
                    continue
            elif self.sort_mode == "time":
                candidates.sort(key=lambda g: (self.group_start(g), g.title.casefold()))
            elif self.app._active_naming_order == "date_place":
                candidates.sort(key=lambda g: (self.rows[g.members[0].name].get("Data", ""),
                                               self.rows[g.members[0].name].get("Godzina", ""), g.title.casefold()))
            else:
                candidates.sort(key=lambda g: (not any(p.gps for p in g.members), g.title.casefold()))
            heading = QListWidgetItem(f"{label} · {quantity(sum(len(g.members) for g in candidates))}")
            heading.setFlags(Qt.ItemFlag.NoItemFlags)
            font = QFont(self.photo_list.font())
            font.setBold(True)
            heading.setFont(font)
            heading.setForeground(QColor("#405a74"))
            heading.setSizeHint(QSize(0, 27))
            self.photo_list.addItem(heading)
            last_day = None
            block_of = all_blocks
            last_block = None
            for g in candidates:
                day = self.group_start(g)[:10] if self.sort_mode == "time" else None
                block = block_of.get(g.key)
                new_day = bool(day and day != last_day and day[:4].isdigit())
                if block is not None and (block["number"] != last_block or new_day):
                    # 14.0: blok trasy — skok ≥ 300 m między kolejnymi zdjęciami zaczyna nowy blok (godziny i km).
                    if new_day:
                        day_item = QListWidgetItem(day)
                        day_item.setFlags(Qt.ItemFlag.NoItemFlags)
                        day_item.setForeground(QColor("#6a7a8a"))
                        day_item.setSizeHint(QSize(0, 22))
                        self.photo_list.addItem(day_item)
                    text = f"Blok {block['number']} · {block['start']}–{block['end']} · "
                    text += format_km(block["km"]) if block["jump"] < 300 else \
                        f"skok {format_km(block['jump'] / 1000)}"
                    day_item = QListWidgetItem(text)
                    day_item.setFlags(Qt.ItemFlag.NoItemFlags)
                    day_item.setForeground(QColor("#1f4f82"))
                    font = QFont(self.photo_list.font())
                    font.setBold(True)
                    day_item.setFont(font)
                    day_item.setSizeHint(QSize(0, 24))
                    self.photo_list.addItem(day_item)
                    last_block = block["number"]
                elif new_day:
                    # 12.0: nagłówek dnia przy sortowaniu według czasu.
                    day_item = QListWidgetItem(day)
                    day_item.setFlags(Qt.ItemFlag.NoItemFlags)
                    day_item.setForeground(QColor("#6a7a8a"))
                    day_item.setSizeHint(QSize(0, 22))
                    self.photo_list.addItem(day_item)
                last_day = day or last_day
                item = QListWidgetItem()
                self.decorate_item(item, g)
                item.setData(ROLE, g.key)
                self.photo_list.addItem(item)
                items[g.key] = item
        item = items.get(current) or next((i for k,i in items.items() if self.groups[k].phase == "review"), None)
        self.photo_list.setCurrentItem(item or next(iter(items.values()), None))
        self.photo_list.blockSignals(False)
        self.select_photo(self.photo_list.currentItem())
        if current is None:
            self.photo_list.scrollToTop()

    def time_blocks(self, groups):
        """14.0: bloki trasy dla listy grup posortowanej według czasu. Zdjęcia wszystkich grup idą po kolei
        (każdy dzień osobno); skok ≥ 300 m między kolejnymi zdjęciami = nowy blok. Grupa należy do bloku
        swojego pierwszego zdjęcia. Zwraca {klucz grupy: {"number", "start", "end", "km", "jump"}}."""
        photos = sorted(((p.capture_time, p.name, p.gps, g.key) for g in groups for p in g.members
                         if p.capture_time[:4].isdigit()), key=lambda item: (item[0], item[1]))
        out = {}
        by_day = {}
        for item in photos:
            by_day.setdefault(item[0][:10], []).append(item)
        for day_items in by_day.values():
            blocks = split_blocks([(index, item[2]) for index, item in enumerate(day_items)])
            for number, block in enumerate(blocks, 1):
                members = [day_items[i] for i in block["keys"]]
                info = {"number": number, "start": members[0][0][11:16], "end": members[-1][0][11:16],
                        "km": block["km"], "jump": block["jump"]}
                for item in members:
                    out.setdefault(item[3], info)
        return out

    def decorate_item(self, item, group):
        title = f"{group.title} · {quantity(len(group.members))}"
        if getattr(self, "sort_mode", "address") == "time":
            start = self.group_start(group)
            prefix = start[11:16] if start[:4].isdigit() else "--:--"
            if self.many_cameras():
                model = self.rows.get(group.members[0].name, {}).get("Model aparatu", "")
                prefix += f" · {model}" if model else ""
            title = f"{prefix} · {title}"
        if getattr(self, "sort_mode", "address") == "events":  # 16.0: rodzaj i treść notatki
            start = self.group_start(group)
            labels = list(dict.fromkeys(self.note_label(p.name) for p in group.members if self.photo_notes.get(p.name)))
            title = (f"{start[:10]} {start[11:16]} · " if start[:4].isdigit() else "") + title
            title = " | ".join(labels) + "\n" + title
        series = getattr(self, "in_series", {}).get(group.key)
        if series:
            title += f"\n⚠ w trakcie serii „{series['group'].title.split(' · ')[0]}”"
        if group.phase in {"ready", "done"}:
            first, last = (self.rows[p.name]["_target"] for p in (group.members[0], group.members[-1]))
            title += "\n" + first + (f" … {last.rsplit(' - ',1)[-1]}" if first != last else "")
        draft = self.drafts.get(group.key) if group.phase in {"review", "certain"} else None
        if draft and draft.ready:
            title += f"\nWybrano {format_address(draft.address)} · {quantity(len(draft.included))}"
        elif draft:
            title += "\nWybór do uzupełnienia"
        elif any(p.name in self.nearest_drafts for p in group.members):
            # 12.7: ✎ — adresy przypisane zdjęciom (jeszcze niezatwierdzone); grupa może mieć kilka adresów.
            chosen = [self.nearest_drafts[p.name] for p in group.members if p.name in self.nearest_drafts]
            kinds = {address_key(a) for a in chosen}
            what = format_address(chosen[0]) if len(kinds) == 1 else f"{len(kinds)} adresy"
            title += f"\n✎ {what} · {len(chosen)} z {len(group.members)} zdj."
        # 12.5: symbol stanu grupy — ○ bez adresu, ✎ wybrany, ✔ zatwierdzony, ● nazwy zmienione.
        if group.phase == "done":
            state = "done"
        elif group.phase == "ready":
            state = "ready"
        elif group.phase == "skip":
            state = "skip"
        elif (draft and draft.ready) or any(p.name in self.nearest_drafts for p in group.members):
            state = "draft"
        else:
            state = "none"
        item.setIcon(state_icon(state))
        item.setText(title)
        item.setToolTip(title)
        item.setSizeHint(QSize(0, self.item_height(title)))

    def note_label(self, name):
        """16.0: „Usterka: pęknięta obudowa” — rodzaj i treść notatki zdjęcia (pusty tekst bez notatki)."""
        note = self.photo_notes.get(name) or {}
        if not note.get("text"):
            return ""
        return f"{note.get('kind')}: {note['text']}" if note.get("kind") else f"Notatka: {note['text']}"

    def item_height(self, title):
        """14.0: wysokość pozycji listy według liczby linii po zawinięciu (wąska kolumna przy 150%)."""
        width = max(120, self.photo_list.viewport().width() - 64)
        rect = self.photo_list.fontMetrics().boundingRect(0, 0, width, 2000, Qt.TextFlag.TextWordWrap, title)
        return max(36, rect.height() + 22)

    def relayout_items(self):
        for index in range(self.photo_list.count()):
            item = self.photo_list.item(index)
            if item.flags() != Qt.ItemFlag.NoItemFlags:
                item.setSizeHint(QSize(0, self.item_height(item.text())))

    def current_photo(self):
        return self.look_at

    def photo_abroad(self, photo):
        """12.6: zdjęcie spoza Polski (granice Natural Earth) — bez PRG, Geoportalu i listy obiektów."""
        if photo is None or not photo.gps:
            return False
        cache = self.__dict__.setdefault("_abroad", {})
        key = (round(photo.gps[0], 3), round(photo.gps[1], 3))
        if key not in cache:
            try:
                country = country_at(photo.gps[0], photo.gps[1], default_borders_path())
            except Exception:
                country = ""
            cache[key] = bool(country) and country != HOME_COUNTRY
        return cache[key]

    def online_allowed(self):
        switch = getattr(self.app, "online_lookup_var", None)
        try:
            return bool(switch.get()) if switch is not None else False
        except (AttributeError, RuntimeError):
            return False

    def allow_rough(self):
        self._rough_allowed = True
        self.render_options(self.group, self.look_at)

    def group_abroad(self, group=None):
        group = group or self.group
        return bool(group and group.members and all(self.photo_abroad(p) for p in group.members if p.gps)
                    and any(p.gps for p in group.members))

    def rough_address(self, photo):
        """12.6: adres orientacyjny z Nominatim (OpenStreetMap) dla zdjęć z zagranicy.
        Zwraca None, gdy zapytanie trwa, () gdy brak wyniku, krotkę propozycji gdy jest."""
        cache = self.__dict__.setdefault("_rough", {})
        lat, lon = photo.gps
        key = (round(lat, 4), round(lon, 4))
        if key in cache:
            value = cache[key]
            if value and value != "error":
                self.apply_rough(key, value)
            return value
        cache[key] = None
        # Zasady Nominatim: najwyżej 1 zapytanie na sekundę i własny User-Agent.
        wait = max(0, int((getattr(self, "_rough_last", 0) + 1.1 - clock.monotonic()) * 1000))
        self._rough_last = clock.monotonic() + wait / 1000
        QTimer.singleShot(wait, lambda: self.fetch_rough(key, lat, lon))
        return None

    def fetch_rough(self, key, lat, lon):
        if self._closed or not isValid(self):
            return
        query = urlencode({"lat": f"{lat:.6f}", "lon": f"{lon:.6f}", "format": "jsonv2", "zoom": 18,
                           "addressdetails": 1})
        request = QNetworkRequest(QUrl("https://nominatim.openstreetmap.org/reverse?" + query))
        main = sys.modules.get("__main__")
        agent = getattr(main, "USER_AGENT", "") or "GPS_Renamer (+https://github.com/webpodatki/gps-renamer)"
        request.setRawHeader(b"User-Agent", agent.encode("utf-8"))
        request.setRawHeader(b"Accept-Language", b"*")  # nazwy miejscowe: „Kaunas”, nie „Kowno”
        request.setTransferTimeout(10000)
        reply = self.network.get(request)

        def finish():
            if not isValid(reply):
                return
            try:
                if self._closed or not isValid(self):
                    return
                if reply.error() == QNetworkReply.NetworkError.NoError:
                    value = rough_candidates(json.loads(bytes(reply.readAll()) or b"{}"), lat, lon)
                    self._rough[key] = value
                else:
                    value = "error"  # bez połączenia — spróbujemy przy następnym otwarciu okna
                    self._rough[key] = value
                if value and value != "error":
                    self.apply_rough(key, value)
                photo = self.look_at
                if photo is not None and photo.gps and (round(photo.gps[0], 4), round(photo.gps[1], 4)) == key:
                    self.render_options(self.group, photo)
            except (ValueError, TypeError, KeyError, RuntimeError):
                if isValid(self):
                    self._rough[key] = ()
            finally:
                reply.deleteLater()
        reply.finished.connect(finish)

    def apply_rough(self, key, value):
        for group in self.groups.values():
            for member in group.members:
                if member.gps and (round(member.gps[0], 4), round(member.gps[1], 4)) == key:
                    own = self.foreign_candidates(member)  # 19.0: OpenStreetMap dokłada się, nie zastępuje
                    self.online_candidates[member.name] = (*value, *(c for c in own if c[0] not in {v[0] for v in value}))

    @staticmethod
    def country_name(photo):
        try:
            return country_at(photo.gps[0], photo.gps[1], default_borders_path()) or "Zagranica"
        except Exception:
            return "Zagranica"

    def foreign_missing(self, photo):
        """19.0: zdjęcie z zagranicy, dla którego nie udało się pobrać okolicy (np. bez internetu)."""
        if photo.alternatives or not photo.gps or not self.photo_abroad(photo) or self.foreign_candidates(photo):
            return False
        try:
            return not self.backend.foreign().has_area("nazwy", *photo.gps)
        except Exception:
            return False

    def foreign_candidates(self, photo):
        """19.0: najbliższe ulice i miejsca (jezioro, szczyt…) z danych zagranicznych na dysku — bez internetu."""
        if photo.alternatives or not photo.gps or not self.photo_abroad(photo):
            return ()
        cache = self.__dict__.setdefault("_foreign", {})
        key = (round(photo.gps[0], 4), round(photo.gps[1], 4))
        if key not in cache:
            try:
                import foreign_data
                cache[key] = foreign_data.suggest(self.backend.foreign(), *photo.gps) if foreign_data.abroad(*photo.gps) else ()
            except Exception:
                cache[key] = ()
        return cache[key]

    def camera_name(self, photo):
        """12.6: marka i model aparatu z raportu, np. „Apple iPhone 13”, „OnePlus 12”."""
        row = self.rows.get(photo.name, {})
        brand = str(row.get("Producent aparatu") or "").strip()
        model = str(row.get("Model aparatu") or "").strip()
        if model and brand and not model.casefold().startswith(brand.casefold()):
            return f"{brand} {model}"
        return model or brand

    def camera_app(self, photo):
        """12.5: nazwa aplikacji aparatu (EXIF „Software” / XMP „CreatorTool”), zapamiętana dla pliku."""
        cache = self.__dict__.setdefault("_camera_apps", {})
        if photo.name not in cache:
            path = self.photo_path(photo)
            value = photo_software(path) if path is not None and path.exists() else ""
            cache[photo.name] = value[:40]
        return cache[photo.name]

    def show_in_explorer(self, names=None):
        """12.0: Eksplorator z podświetlonymi plikami: wskazane → podświetlone → zaznaczone → kliknięte → grupa."""
        members = list(self.group.members) if self.group else []
        chosen = [p for p in members if names and p.name in names]
        if not chosen and self.highlighted:
            chosen = [p for p in members if p.name in self.highlighted]
        if not chosen:
            chosen = [p for p in members if p.name in self.included]
        if not chosen and self.current_photo():
            chosen = [self.current_photo()]
        if not chosen:
            chosen = members
        paths = [self.photo_path(p) for p in chosen]
        if not show_in_folder(paths) and self.photo_folder is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.photo_folder)))

    def open_route_map(self, external=True):
        """12.1: mapa trasy wszystkich zdjęć z analizy + „co pominąłem” z listy obiektów.
        12.5: external=False — tylko zapis pliku mapy (dla mapy w oknie programu); zwraca ścieżkę albo None."""
        import tempfile
        cameras = {}
        # 15.0: także zdjęcia z już zmienioną nazwą (sekcja „Zmienione nazwy”) — pod nową nazwą, żeby klik
        # w taką grupę przesuwał mapę trasy (wcześniej mapa zostawała w starym miejscu).
        seen_names = {photo.name for photo in self.photos}
        renamed_photos = [p for g in self.groups.values() if g.phase == "done" for p in g.members
                          if p.name not in seen_names]
        for photo in [*self.photos, *renamed_photos]:
            row = self.rows.get(photo.name, {})
            if not photo.gps or not photo.capture_time[:4].isdigit():
                continue
            camera = " ".join(part for part in (row.get("Model aparatu", ""),) if part) or "Nieznany aparat"
            frozen = str(row.get("Powód oceny") or row.get("_reason") or "").startswith("Pozycja GPS zamrożona")
            cameras.setdefault(camera, []).append((photo.capture_time, photo.gps[0], photo.gps[1], photo.name, frozen))
        track = getattr(self.app, "track", None)
        track_points = track.thinned() if track is not None else []
        if not cameras and not track_points and not getattr(self.app, "plan_paths", None):
            if external:
                self.message.setText("Brak zdjęć z GPS do pokazania na mapie trasy.")
            return None
        # 12.3: wszystkie budynki z listy z kolorem stanu (✔ / ◐ / ✖); „przy trasie” = do 30 m od trasy.
        buildings = []
        project = getattr(self.app, "project", None)
        if project is not None:
            states = project.states(getattr(project, "session", None))
            points = [(lat, lon) for items in cameras.values() for _, lat, lon, _, frozen in items if not frozen]
            points += [(lat, lon) for _, lat, lon in track_points]
            near = set()
            for lat, lon in points:
                near.update(entry["id"] for _meters, entry in project.objects.near(lat, lon, 30))
            for entry in project.objects.entries:
                if entry["lat"] is None:
                    continue
                info = states.get(entry["id"], {"state": "missing", "photos": 0, "dates": []})
                buildings.append({"lat": entry["lat"], "lon": entry["lon"], "label": self.building_label(project, entry),
                                  "id": entry["id"], "state": info["state"], "near": entry["id"] in near,
                                  "photos": info["photos"], "dates": info["dates"]})
        plan_fn = getattr(self.app, "plan_data", None)
        plan = plan_fn() if callable(plan_fn) else []
        layers_fn = getattr(self.app, "track_layers", None)  # 15.2: każdy ślad w swoim kolorze
        layers = layers_fn() if callable(layers_fn) else []
        path = write_route_map(cameras, tempfile.gettempdir(), layers or track_points, buildings, plan)
        if not external:
            return path
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        missed = sum(1 for b in buildings if b["near"] and b["state"] == "missing")
        if missed:
            self.message.setText(f"Mapa trasy: {missed} budynków z listy przy trasie nie ma jeszcze zdjęcia.")

    def open_direction_map(self, external=True):
        """12.0: mapa w przeglądarce z klinem pola widzenia dla zdjęć wybranej grupy.
        12.5: external=False — mapa dla zakładki „Mapa” w oknie programu; zwraca jej adres (albo "")."""
        import tempfile
        members = list(self.group.members) if self.group else []
        self.map_group_key = self.group.key if self.group else None
        if not members and self.current_photo():
            members = [self.current_photo()]
        # 12.7: na mapie zawsze cała grupa — podświetlone zdjęcia mają pogrubiony klin (gpsFocus).
        # 15.0: nazwa na mapie = nazwa na liście (po zmianie nazwy — nowa), żeby podświetlenie i przybliżenie
        # działały także w grupach „Gotowe do zmiany nazwy” i „Zmienione nazwy”.
        rows = [{**self.rows[p.name], "Oryginalna nazwa": p.name} for p in members if p.name in self.rows and p.gps]
        if not rows:
            return ""
        # 12.3: kolor zdjęcia według miejsca w całej grupie — taki sam jak pasek przy zdjęciu na liście.
        everyone = list(self.group.members) if self.group else members
        colors = {p.name: photo_color(i) for i, p in enumerate(everyone)}
        # 12.3: budynki z listy w okolicy (kolory stanu) i wybór adresu kliknięciem na mapie.
        bridge_factory = getattr(self.backend, "map_bridge", None)
        bridge = bridge_factory() if bridge_factory else None
        url = ""
        if bridge is not None:
            try:
                url = bridge.start()
            except OSError as exc:
                self.message.setText(f"Wybór adresu z mapy niedostępny: {exc}")
            else:
                self.map_timer.start()
        buildings = []
        project = getattr(self.app, "project", None)
        gps_points = [p.gps for p in members if p.gps]
        if project is not None and gps_points:
            states = project.states(getattr(project, "session", None))
            seen = set()
            for lat, lon in gps_points:
                for _meters, entry in project.objects.near(lat, lon, 300):
                    if entry["id"] not in seen:
                        seen.add(entry["id"])
                        buildings.append({"lat": entry["lat"], "lon": entry["lon"], "id": entry["id"],
                                          "label": self.building_label(project, entry),
                                          "state": states.get(entry["id"], {}).get("state", "missing")})
        path = write_map(rows, tempfile.gettempdir(), colors, url, buildings, compact=not external,
                         fid_lookup=self.fid_for)
        if not external:
            return bridge.serve_page(path.read_text(encoding="utf-8")) if url else QUrl.fromLocalFile(str(path)).toString()
        if url:
            # 12.3: mapę podaje sam program — kliknięcie na mapie trafia do niego bez blokady przeglądarki.
            QDesktopServices.openUrl(QUrl(bridge.serve_page(path.read_text(encoding="utf-8"))))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def select_photo(self, item, *_):
        key = item.data(ROLE) if item else None
        group = self.groups.get(key)
        changed = group is not self.group
        self.group = group
        if changed:
            self.range_anchor = None
            self.highlighted.clear()
            self.look_at = group.members[0] if group else None
            # 12.7: bez ptaszków — zawsze cała grupa; wybór zdjęć tylko podświetleniem.
            self.included = {photo.name for photo in group.members} if group else set()
            draft = None
            self._note_targets = None
            self.address_source = ("✔ zatwierdzony" if group and group.phase == "ready"
                                   else "✔ nazwy zmienione" if group and group.phase == "done" else "")
        self.render_detail(reset=changed)
        if changed:
            self.fill_note()
            self.focus_route()

    def focus_route(self):
        """14.0: przy włączonej „Trasie” klik w grupę na liście przybliża mapę trasy do zdjęć tej grupy."""
        if self.map_view is None or self.map_mode != "route" or self.side_collapsed or not self.group:
            return
        names = json.dumps([photo.name for photo in self.group.members], ensure_ascii=False)
        self.map_view.page().runJavaScript(f"window.gpsRouteFocus && window.gpsRouteFocus({names});")

    @staticmethod
    def clear(layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().hide()
                item.widget().deleteLater()

    def render_options(self, group, photo):
        """Przyciski propozycji adresów (12.0: liczone dla zaznaczonych zdjęć grupy)."""
        self.clear(self.options)
        self.clear(self.options_more)
        self.scroll.setMinimumHeight(125)
        rough_state = ()
        rough_asked = False
        if photo is not None and photo.gps and self.photo_abroad(photo):
            # 12.6: z „Geokodowaniem online” od razu; bez niego dopiero po kliknięciu (prywatność).
            # 19.0: najpierw rejestr adresów i nazwy z dysku; OpenStreetMap tylko tam, gdzie rejestru nie ma.
            for member in (group.members if group else [photo]):
                if member.name not in self.online_candidates and (own := self.foreign_candidates(member)):
                    self.online_candidates[member.name] = own
            rough_asked = self.online_allowed() or getattr(self, "_rough_allowed", False)
            if rough_asked and not photo.alternatives:
                rough_state = self.rough_address(photo)
        abroad = photo is not None and self.photo_abroad(photo)
        options = {}
        clear_winner = True
        strong = []
        if photo:
            # 12.0: propozycje z całej grupy (zaznaczonych zdjęć) — każde zdjęcie „głosuje”
            # na swój najlepszy adres; kolejność: liczba głosów, oznaczenia, odległość.
            voters = [p for p in group.members if p.name in self.included] if group else []
            if not voters:
                voters = list(group.members) if group and group.members else [photo]
            stats = {}
            counted = 0
            for member in voters:
                member_marks = {parts: (rank, text) for parts, text, rank in getattr(member, "marks", ())}
                alternatives = [value for value in (*member.alternatives, *self.online_candidates.get(member.name, ()))
                                if isfinite(value[1])]
                if not alternatives:
                    continue
                for parts, meters, provider in alternatives:
                    entry = stats.setdefault(parts, {"meters": meters, "provider": provider,
                                                     "rank": 9, "text": "", "votes": 0})
                    if meters < entry["meters"]:
                        entry.update(meters=meters, provider=provider)
                    rank, text = member_marks.get(parts, (9, ""))
                    if rank < entry["rank"]:
                        entry.update(rank=rank, text=text)
                best = min(alternatives, key=lambda value: (member_marks.get(value[0], (9, ""))[0],
                                                            abroad and not value[0][2], value[1]))[0]
                stats[best]["votes"] += 1
                counted += 1
            ordered = sorted(stats.items(), key=lambda item: (-item[1]["votes"], item[1]["rank"],
                                                              abroad and not item[0][2], item[1]["meters"]))
            if counted > 1 and len(ordered) > 1 and ordered[0][1]["votes"] == ordered[1][1]["votes"]:
                clear_winner = False  # remis w głosowaniu — bez zielonej obwódki
            # 12.0: najmocniejsze wskazówki (sąsiednie zdjęcia, ★ zalecany, z listy i w kadrze) — górny rząd.
            strong = [parts for parts, entry in ordered if entry["rank"] <= 1][:2]
            for parts, entry in ordered:
                if entry["provider"].upper() in ("SĄSIEDNIE", "GPX"):
                    # 12.0: odległość od zamrożonej pozycji nic nie mówi — tylko opis podpowiedzi.
                    options.setdefault(parts, entry["text"] or "podpowiedź z sąsiedniego zdjęcia")
                    continue
                # 14.0: źródło po ludzku — „z listy ✔ · 27 m · 4/4 zdj.” albo „PRG · 27 m”
                extra = entry["text"] or ""
                on_list = "✔ lista" in extra
                source = "z listy ✔" if on_list else entry["provider"].upper()
                if abroad and source == "PRG":
                    source = "REJESTR"
                hint = f"{source} · {entry['meters']:.0f} m"
                if counted > 1 and entry["votes"]:
                    hint += f" · {entry['votes']}/{counted} zdj."
                extra = extra.replace("✔ lista", "").strip()
                if extra:
                    hint += "  " + extra
                options.setdefault(parts, hint)
            if photo.shadow_address and photo.shadow_address not in options:
                options[photo.shadow_address] = "Propozycja silnika"
        if options:
            # 12.0: najwyżej 5 propozycji — u góry do 2 szerokich (najmocniejsze wskazówki),
            # u dołu 3 według GPS zdjęcia; bez powtórzeń. Bez wskazówek: jeden rząd z 3 adresami.
            top = [parts for parts in strong if parts in options]
            # 12.0: adresy grup zrobionych w trakcie tej zamrożonej serii — pierwsze w dolnym rzędzie.
            during = []
            for other_key, series in getattr(self, "in_series", {}).items():
                other = self.groups.get(other_key)
                if group and other and series["group"] is group:
                    parts = lead(other.members[0])
                    if parts and parts not in top and parts not in during:
                        options[parts] = f"◷ w trakcie serii · {quantity(len(other.members))}"
                        during.append(parts)
            rest = during + [parts for parts in options if parts not in top and parts not in during]
            bottom = rest[:6] if abroad and not top else rest[:3]  # 19.0: za granicą ulice i miejsca
            best = None
            if top:
                on_list = [parts for parts in top if "z listy ✔" in options[parts]]
                if len(top) == 1:
                    best = top[0]
                elif len(on_list) == 1:
                    best = on_list[0]
                    top = [best, *[parts for parts in top if parts != best]]
            elif bottom and clear_winner:
                best = bottom[0]
            if best is not None and "za aparatem" in options[best]:
                best = None
            # 14.0: wszystkie propozycje w równych kolumnach po 3 (najlepsza pierwsza, z niebieską obwódką).
            flat = list(top) + [parts for parts in bottom if parts not in top]
            rows = ((self.options, flat[:3]), (self.options_more, flat[3:6]))
            fitted = []
            for row_layout, chosen in rows:
                for parts in chosen:
                    hint = options[parts]
                    # 12.0: dwa wiersze — adres bez miejscowości (jest w tytule grupy) i krótkie oznaczenia.
                    # 14.0 (Rafał 2026-12-13): 1. wiersz — sam adres; 2. — fid i „z listy ✔”; dalej reszta opisu.
                    short = " ".join(part for part in (parts[1], parts[2]) if part) or format_address(parts)
                    fid = self.fid_for(parts)
                    hint_parts = [part for part in str(hint).split(" · ") if part]
                    list_parts = [part for part in hint_parts if "z listy" in part or "spoza listy" in part]
                    rest = " · ".join(part for part in hint_parts if part not in list_parts)
                    second = " · ".join(([fid_text(fid)] if fid else []) + list_parts)
                    text = "\n".join(line for line in (short, second, self.wrap_hint(rest)) if line)
                    control = button(row_layout, text, lambda _checked=False, value=parts: self.choose_candidate(value))
                    control.setToolTip(f"{format_address(parts)} · {hint}\n"
                                       "◎ w kadrze – aparat był skierowany na ten budynek · ✖ za aparatem · – obok kadru\n"
                                       "✔ lista / ✖ spoza listy – adres z wczytanej listy obiektów · ★ zalecany wybór\n"
                                       "4/6 zdj. – dla tylu zaznaczonych zdjęć grupy to najlepszy adres\n"
                                       "⇠ zdjęcie z … / zdjęcie z … ⇢ – adres zdjęcia zrobionego tuż przed / tuż po")
                    control.setProperty("addressCandidate", list(parts))
                    if parts == best:
                        # 12.0: zielona obwódka — adres, który algorytm uznał za najlepszy.
                        control.setProperty("bestCandidate", True)
                        control.setToolTip("Najlepsza propozycja programu\n" + control.toolTip())
                    control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                    control.setMinimumHeight(control.fontMetrics().lineSpacing() * (text.count("\n") + 1) + 14)
                    row_layout.setStretch(row_layout.count() - 1, 1)
                    FitText(control, fitted)
            if len(flat) > 3:  # 19.0: w niskim oknie drugi rząd dostaje miejsce od listy zdjęć (przewijanej)
                self.scroll.setMinimumHeight(66)
            # Oba rzędy zawsze w 3 równych kolumnach i równej wysokości.
            for row_layout in (self.options, self.options_more):
                buttons = [row_layout.itemAt(i).widget() for i in range(row_layout.count())]
                tallest = max([b.minimumHeight() for b in buttons if b is not None] or [0])
                for b in buttons:
                    if b is not None:
                        b.setMinimumHeight(tallest)
                if 0 < row_layout.count() < 3:
                    for _ in range(3 - row_layout.count()):
                        blank = QWidget()
                        blank.setStyleSheet("background: transparent;")
                        row_layout.addWidget(blank, 1)
        else:
            if photo and photo.confirmed:
                hint = "Adres jest już zatwierdzony."
            elif photo and photo.gps and self.photo_abroad(photo):
                # 12.6: za granicą nie ma PRG — adres orientacyjny z OpenStreetMap (Nominatim).
                if not rough_asked:
                    hint = None
                elif rough_state == "error":
                    hint = "Brak połączenia z OpenStreetMap. Wpisz adres albo użyj nazwy obszaru."
                elif rough_state is None:
                    hint = "Szukam adresu orientacyjnie w OpenStreetMap…"
                else:
                    hint = "OpenStreetMap nie zna adresu w pobliżu. Wpisz adres albo użyj nazwy obszaru."
            elif photo and photo.gps and self.render_terrain(photo, options):
                return options
            elif photo and photo.gps:
                # 14.0: punkty adresowe GUGiK — same przy „Geokodowaniu online”, bez niego na życzenie (przycisk).
                asked = getattr(self, "_gugik_asked", set())
                self._gugik_asked = asked
                if photo.name in self.online_candidates:
                    hint = "Brak propozycji także w punktach adresowych GUGiK. Wpisz adres albo użyj nazwy obszaru."
                elif self.online_allowed() and photo.name not in asked:
                    asked.add(photo.name)
                    QTimer.singleShot(0, self.fetch_gugik)
                    hint = "Brak propozycji w promieniu wyszukiwania — sprawdzam punkty adresowe GUGiK…"
                else:
                    # 15.0: zdjęcie w lesie / w polu — działka, oddział leśny, obszar (online, na życzenie).
                    terrain_btn = button(self.options, "Propozycje terenowe: działka, las, obszar (online)",
                                         lambda _checked=False, p=photo: self.fetch_terrain(p))
                    terrain_btn.setToolTip("Program wyśle współrzędne zdjęcia do GUGiK (działki), Banku Danych o Lasach\n"
                                           "(oddziały leśne) i OpenStreetMap (nazwy lasów, parków, jezior).\n"
                                           "Przy włączonym „Geokodowaniu online” dzieje się to samo.")
                    control = button(self.options, "Dociągnij punkty adresowe GUGiK (online, 100\u00a0m)", self.fetch_gugik)
                    control.setToolTip("Program wyśle współrzędne zdjęcia do usługi GUGiK i doda znalezione punkty "
                                       "adresowe do propozycji. Mapę Geoportalu otwiera przycisk „Geoportal ↗” pod mapą.")
                    fitted = []
                    for index, control in enumerate((terrain_btn, control)):
                        control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
                        self.options.setStretch(index, 1)
                        FitText(control, fitted)
                    return options
            elif photo:
                hint = "Brak GPS. Wpisz adres lub użyj podpowiedzi z sąsiedniego zdjęcia."
            else:
                hint = "Wybierz grupę, aby zobaczyć propozycje."
            if hint is None:
                control = button(self.options, "Szukaj adresu orientacyjnie w OpenStreetMap", self.allow_rough)
                control.setToolTip("Za granicą nie ma bazy PRG. Program wyśle współrzędne zdjęcia do Nominatim\n"
                                   "(OpenStreetMap) i podpowie najbliższą ulicę albo nazwę miejsca.")
                self.options.addStretch()
                return options
            label = QLabel(hint)
            label.setObjectName("candidateHint")
            label.setWordWrap(True)
            self.options.addWidget(label, 1)
        return options

    # ------------------------------------------------------------------ 15.0: propozycje terenowe
    @staticmethod
    def terrain_key(photo):
        return (round(photo.gps[0], 4), round(photo.gps[1], 4))

    def render_terrain(self, photo, options):
        """15.0: zdjęcie bez adresów w pobliżu — propozycje Działka / Las / Obszar.
        Zwraca True, gdy coś pokazano (przyciski albo „szukam…”)."""
        if photo.confirmed or self.photo_abroad(photo):
            return False
        cache = self.__dict__.setdefault("_terrain", {})
        key = self.terrain_key(photo)
        state = cache.get(key)
        if state is None and key not in cache:
            if not self.online_allowed():
                return False
            self.fetch_terrain(photo, rerender=False)
            state = cache.get(key)
        if state is None:
            label = QLabel("Brak adresów w pobliżu — szukam propozycji terenowych (działka, las, obszar)…")
            label.setObjectName("candidateHint")
            label.setWordWrap(True)
            self.options.addWidget(label, 1)
            return True
        found, errors = state
        if not found:
            text = "Brak propozycji terenowych w tym miejscu. Wpisz nazwę ręcznie albo użyj nazwy obszaru."
            if errors:
                text += " (Niedostępne: " + "; ".join(e.split(":")[0] for e in errors) + ".)"
            label = QLabel(text)
            label.setObjectName("candidateHint")
            label.setWordWrap(True)
            self.options.addWidget(label, 1)
            return True
        self.terrain_kinds = getattr(self, "terrain_kinds", {})
        fitted = []
        for index, (kind, parts, hint) in enumerate(found[:6]):
            row_layout = self.options if index < 3 else self.options_more
            options[parts] = hint
            self.terrain_kinds[parts] = kind
            # Jak przy adresach (zasada Rafała 13.12): 1. wiersz — sam „adres”, 2. — rodzaj, 3. — krótki opis.
            short = " ".join(part for part in (parts[1], parts[2]) if part) or parts[0]
            source = {"parcel": "Działka · GUGiK", "forest": "Las · Bank Danych o Lasach",
                      "area": "Obszar · mapa OSM", "near": "Najbliższy adres"}[kind]
            brief = hint.split(" · ")[0] if kind == "parcel" else hint.replace("najbliższy adres · ", "")
            if kind == "area":
                brief = ""
            text = "\n".join(line for line in (short, source, self.wrap_hint(brief)) if line)
            control = button(row_layout, text, lambda _checked=False, value=parts: self.choose_candidate(value))
            control.setToolTip(f"{terrain.KIND_TITLES[kind]}: {format_address(parts)}\n{hint}")
            control.setProperty("addressCandidate", list(parts))
            control.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            control.setMinimumHeight(control.fontMetrics().lineSpacing() * (text.count("\n") + 1) + 14)
            row_layout.setStretch(row_layout.count() - 1, 1)
            FitText(control, fitted)
        buttons = [layout.itemAt(i).widget() for layout in (self.options, self.options_more)
                   for i in range(layout.count())]
        tallest = max([b.minimumHeight() for b in buttons if b is not None] or [0])
        for b in buttons:
            if b is not None:
                b.setMinimumHeight(tallest)  # wszystkie propozycje równej wysokości
        for row_layout in (self.options, self.options_more):
            if 0 < row_layout.count() < 3:
                for _ in range(3 - row_layout.count()):
                    row_layout.addWidget(QWidget(), 1)
        self.reason.setText("Brak adresów w pobliżu — propozycje terenowe: działka, las, obszar.")
        return True

    def fetch_terrain(self, photo, rerender=True):
        """15.0: zapytania do GUGiK, BDL i OSM w osobnym wątku (okno nie zamarza)."""
        if not photo or not photo.gps:
            return
        cache = self.__dict__.setdefault("_terrain", {})
        key = self.terrain_key(photo)
        if key in cache and (cache[key] is None or cache[key][0]):
            return  # trwa albo już są wyniki (po błędzie bez wyników — można spróbować jeszcze raz)
        cache[key] = None
        results = Queue()
        main = sys.modules.get("__main__")
        agent = getattr(main, "USER_AGENT", "") or "GPS_Renamer (+https://github.com/webpodatki/gps-renamer)"
        factory = getattr(self.backend, "prg_databases", None)
        try:
            databases = factory() if callable(factory) else []
        except Exception:
            databases = []
        lat, lon = photo.gps

        def work():
            try:
                info = {}
                value = terrain.lookup(lat, lon, databases, info=info,
                                       fetch=lambda url, data=None: terrain._get(url, data, agent))
                store = getattr(self.backend, "store_terrain", None)
                if store is not None and info:
                    try:
                        store(lat, lon, info)  # 15.0: kolumny działki i lasu w GeoPackage
                    except OSError:
                        pass
                results.put(value)
            except Exception as exc:  # nigdy nie zostawiamy „szukam…” na zawsze
                results.put(([], [str(exc)]))

        Thread(target=work, daemon=True).start()

        def poll():
            if self._closed or not isValid(self):
                return
            try:
                value = results.get_nowait()
            except Empty:
                QTimer.singleShot(150, poll)
                return
            cache[key] = value
            current = self.look_at
            if current is not None and current.gps and self.terrain_key(current) == key:
                self.keep_typed(lambda: self.render_detail(reset=True))
        QTimer.singleShot(150, poll)
        if rerender and self.look_at is photo:
            self.render_detail()

    def render_detail(self, reset=False):
        group, photo = self.group, self.look_at
        self.clear(self.context_actions)
        shelf = QWidget()
        shelf.setObjectName("workPhotos")
        layout = QVBoxLayout(shelf)
        layout.setContentsMargins(0, 0, 2, 0)
        layout.setSpacing(0)
        self.photo_rows.clear()
        self.pending_thumbnails.clear()
        self.scroll.setWidget(shelf)
        self.title.setText(f"{group.title} · {quantity(len(group.members))}" if group else "Brak zdjęć w kolejce")
        row = self.rows.get(photo.name, {}) if photo else {}
        reason = row.get("Powód oceny") or row.get("_reason", "")
        if group and group.phase == "ready":
            reason = "Adres potwierdzony · gotowe do zmiany nazwy"
        elif group and group.phase == "done":
            reason = "Nazwy plików zmienione · aby je przywrócić, użyj „↶ Cofnij”"
        elif photo and photo.confirmed and group.phase == "review":
            reason = row["_reason"] or "Plik ma już proponowaną nazwę."
            if reason.startswith("Kolizja:"):
                reason = "Adres zatwierdzony · nazwa pliku zajęta. " + reason
        if row.get("Źródło adresu pierwotnego") == "Tylko PRG — OSM niedostępne" and not photo.confirmed:
            reason = "Tylko PRG — OSM niedostępne"
        series = getattr(self, "in_series", {}).get(group.key) if group else None
        if series:
            reason = (f"Zdjęcia zrobione w trakcie zamrożonej serii {series['start'][11:16]}–{series['end'][11:16]} "
                      f"(grupa „{series['group'].title.split(' · ')[0]}”) — możliwe, że to ten sam budynek"
                      + (" · " + reason if reason else ""))
        if group and group.members and not any(
                str(self.rows.get(p.name, {}).get("Kierunek zdjęcia (°)", "")).strip() for p in group.members):
            # 12.0: bez kierunku (np. Samsung, zdjęcia z wnętrz) ocena opiera się tylko na odległości.
            reason = (reason + " · " if reason else "") + "brak kierunku w zdjęciach — ocena tylko po odległości"
        if photo is not None and reason.startswith("Brak propozycji w promieniu") and self.foreign_candidates(photo):
            reason = reason.replace("Brak propozycji w promieniu wyszukiwania",  # 19.0
                                    "Brak numeru domu w pobliżu — wybierz najbliższą ulicę albo miejsce")
        elif photo is not None and reason.startswith("Brak propozycji w promieniu") and self.foreign_missing(photo):
            reason = "Brak danych tej okolicy na dysku — włącz internet (albo zezwól programowi w zaporze) i uruchom analizę ponownie"
        self.reason.setText(reason or "Wybierz zdjęcia i sprawdź adres.")
        options = self.render_options(group, photo)
        if (group and photo and group.phase in {"review", "certain"} and not photo.confirmed
                and photo.name not in self.nearest_drafts and any(len(a) > 2 and a[2] for a in options)):
            # 18.1: numer z tytułu grupy nie wchodzi do nazwy sam — napisz, co zrobić
            hint = "Kliknij propozycję, aby wstawić adres z numerem"
            self.reason.setText(hint if not reason or reason.startswith("Brak propozycji w promieniu")
                                else f"{hint} · {reason}")
        elif photo and photo.name in self.nearest_drafts and str(reason).startswith("Brak propozycji w promieniu"):
            self.reason.setText("Adres wybrany · kliknij „Zatwierdź grupę”")
        address_colors = {}
        numbers = {}
        if group:
            for index, member in enumerate(group.members):
                frame = QFrame()
                frame.setObjectName("workPhotoRow")
                line = QHBoxLayout(frame)
                line.setContentsMargins(0, 4, 5, 4)
                # 12.3: kolorowy pasek — ten sam kolor co wiązka i kropka zdjęcia na mapie wyboru adresu.
                bar = QFrame()
                bar.setObjectName("photoColorBar")
                bar.setFixedWidth(5)
                bar.setStyleSheet(f"QFrame#photoColorBar {{ background: {photo_color(index)}; border: none; }}")
                bar.setToolTip("Kolor zdjęcia na mapie wyboru adresu")
                line.addWidget(bar)
                # 12.7: bez ptaszków — zdjęcia wybiera się podświetleniem (klik, Ctrl, Shift, Ctrl+A).
                line.addSpacing(4)
                thumb = QPushButton()
                thumb.setFixedSize(80, 60)
                thumb.setAccessibleName("Powiększ " + member.name)
                thumb.setText("Podgląd")
                path = self.photo_path(member)
                if path is not None:
                    self.pending_thumbnails[thumb] = path
                thumb.clicked.connect(lambda _checked=False, i=index: self.open_lightbox(i))
                line.addWidget(thumb)
                # 12.4: zatwierdzone zdjęcie pokazuje od razu nową nazwę (stara — drobnym drukiem pod spodem).
                member_row = self.rows.get(member.name, {})
                target = str(member_row.get("_target") or "")
                original = str(member_row.get("_original") or member.name)
                renamed_view = group.phase in {"ready", "done"} and target and target != original
                title = QPushButton(target if renamed_view else member.name)
                title.setFlat(True)
                title.setObjectName("workFilename")
                for control in (frame, title, thumb):
                    control.setProperty("photoRow", member.name)
                    control.installEventFilter(self)
                    control.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                    control.customContextMenuRequested.connect(
                        lambda point, name=member.name, widget=control: self.photo_menu(name, widget.mapToGlobal(point)))
                title.clicked.connect(lambda _checked=False, name=member.name: self.highlight_range(name, False))
                caption = QVBoxLayout()
                caption.setSpacing(1)
                caption.addWidget(title, alignment=Qt.AlignmentFlag.AlignLeft)
                if renamed_view:
                    old_name = QLabel(("było: " if group.phase == "done" else "obecnie: ") + original)
                    old_name.setObjectName("muted")
                    old_name.setTextFormat(Qt.TextFormat.PlainText)
                    old_name.setStyleSheet("font-size: 8pt; color: #7a8794;")
                    caption.addWidget(old_name)
                # 12.5: pod datą — aplikacja aparatu, jeśli telefon ją zapisał (EXIF „Software”).
                # 12.6: pod datą także model aparatu; sam numer wersji systemu (np. „18.0.1” z iPhone'a) pomijamy.
                app_name = self.camera_app(member)
                if re.fullmatch(r"[\d.]+", app_name or ""):
                    app_name = ""
                camera_name = self.camera_name(member)
                time = QLabel(" · ".join(part for part in (member.capture_time, camera_name, app_name) if part))
                if app_name:
                    time.setToolTip(f"Aplikacja aparatu: {app_name}")
                time.setObjectName("muted")
                time.setProperty("photoRow", member.name)
                time.installEventFilter(self)
                caption.addWidget(time)
                suggested = self.nearest_drafts.get(member.name)
                note = self.photo_notes.get(member.name)
                if note:
                    note_label = QLabel(f"📝 {self.note_label(member.name)}")
                    note_label.setObjectName("muted")
                    if note.get("kind") in NOTE_COLORS:  # 16.0: kolor rodzaju notatki
                        note_label.setStyleSheet(f"color: {NOTE_COLORS[note['kind']]}; font-weight: 600;")
                    note_label.setTextFormat(Qt.TextFormat.PlainText)
                    caption.addWidget(note_label)
                if suggested and not member.confirmed:
                    # 12.7: ✎ przypisany adres — kolorowy pasek (każdy adres w grupie ma swój kolor) i nowa nazwa.
                    color = address_colors.setdefault(address_key(suggested),
                                                      ADDRESS_COLORS[len(address_colors) % len(ADDRESS_COLORS)])
                    try:
                        new_name = self.backend.preview(member.name, suggested, self.note_for(member.name))
                    except TypeError:
                        new_name = self.backend.preview(member.name, suggested)
                    if new_name:  # 18.1: kolejne zdjęcia z tą samą nazwą mają w podglądzie 001, 002…
                        numbers[new_name] = numbers.get(new_name, 0) + 1
                        new_name = re.sub(r" - 001(?=\.\w+$)", f" - {numbers[new_name]:03d}", new_name)
                    address_label = QLabel(f"✎ {format_address(suggested)}" + (f"  →  {new_name}" if new_name else ""))
                    address_label.setObjectName("nearestAddress")
                    address_label.setTextFormat(Qt.TextFormat.PlainText)
                    address_label.setWordWrap(True)
                    address_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                    address_label.setToolTip(address_label.text())
                    address_label.setStyleSheet(f"QLabel#nearestAddress {{ color: #0b4fb5; font-weight: 600;"
                                                f" border-left: 4px solid {color}; padding-left: 5px; }}")
                    address_label.setProperty("photoRow", member.name)
                    address_label.installEventFilter(self)
                    caption.addWidget(address_label)
                line.addLayout(caption, 1)
                if group.phase in {"review", "certain"}:
                    # 12.7: „Pomiń” zamiast odznaczania ptaszka (z podświetlonymi — pomija wszystkie podświetlone).
                    skip = QPushButton("Pomiń")
                    skip.setObjectName("skipPhoto")
                    skip.setCursor(Qt.CursorShape.PointingHandCursor)
                    skip.setToolTip("Pomija to zdjęcie (albo wszystkie podświetlone) — trafi do „Pominięte”.\n"
                                    "Skrót: Delete. Cofnięcie: „↶ Cofnij” albo „Przywróć do sprawdzenia”.")
                    skip.clicked.connect(lambda _checked=False, name=member.name: self.skip_photos(name))
                    skip.setMinimumWidth(skip.sizeHint().width())  # 12.7: napis „Pomiń” nigdy nie jest ucinany
                    line.addWidget(skip, 0, Qt.AlignmentFlag.AlignTop)
                self.photo_rows[member.name] = (frame, None)
                layout.addWidget(frame)
            self.refresh_highlights()
            if photo and not photo.gps and group.phase != "done":
                self.no_gps_actions(photo)
            if group.phase == "skip":
                button(self.context_actions, "Przywróć do sprawdzenia", self.restore_skipped)
        layout.addStretch()
        self.queue_visible_thumbnails()
        self.refresh_side_panel()
        if reset:
            draft = self.drafts.get(group.key) if group else None
            if draft:
                self.fill_fields(draft.address)
            elif photo and photo.name in self.nearest_drafts:
                self.fill_fields(self.nearest_drafts[photo.name])
            elif photo and photo.confirmed:
                self.fill_fields((row.get("Miasto", ""), row.get("Ulica", ""), row.get("Numer budynku", "")))
            else:
                cities = {a[0] for a in options if a[0]}
                streets = {a[1] for a in options if a[1]}
                city = (photo.locality or next(iter(cities), "")) if photo and len(cities) <= 1 else ""
                street = next(iter(streets)) if len(streets) == 1 and len(cities) <= 1 else ""
                self.fill_fields((city, street, ""))
        self.update_status()

    def no_gps_actions(self, photo):
        chronological = [p for p in self.photos if p.capture_time != "Brak czasu EXIF"]
        chronological.sort(key=lambda p: (p.capture_time, p.name))
        if photo in chronological:
            i = chronological.index(photo)
            for label, sequence in (("Poprzednie", list(reversed(chronological[:i]))), ("Następne", chronological[i+1:])):
                for candidate in sequence:
                    parts = candidate.address or lead(candidate)
                    if candidate.gps and parts and parts[0] and parts[2]:
                        button(self.context_actions, f"{label} · {candidate.capture_time[11:16]} · {format_address(parts)}",
                               lambda _checked=False, value=parts: self.choose_candidate(value))
                        break
        picker = QComboBox()
        picker.addItem("Przenieś do grupy…")
        for group in self.groups.values():
            if group is not self.group and group.phase in {"review", "certain"} and any(p.gps for p in group.members):
                picker.addItem(group.title, group.key)
        picker.activated.connect(lambda index: self.move_without_gps(picker.itemData(index)))
        self.context_actions.addWidget(picker)

    def eventFilter(self, obj, event):
        completion_field = obj.property("completionField")
        if completion_field and event.type() == QEvent.Type.FocusIn:
            self.refresh_completions(int(completion_field))  # 12.3: podpowiedzi gotowe przed pierwszą literą
        name = obj.property("photoRow")
        mouse_events = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease)
        if name and event.type() in mouse_events and event.button() == Qt.MouseButton.LeftButton:
            extend = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            toggle = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)
            if toggle:
                # 12.0: Ctrl + kliknięcie dodaje / usuwa pojedyncze zdjęcie z podświetlenia.
                if event.type() == QEvent.Type.MouseButtonRelease:
                    self.highlight_toggle(name)
                return True
            if extend or not isinstance(obj, QPushButton):
                if event.type() == QEvent.Type.MouseButtonRelease:
                    self.highlight_range(name, extend)
                return True
        return super().eventFilter(obj, event)

    def highlight_range(self, name, extend):
        names = list(self.photo_rows)
        if name not in names:
            return
        if not extend or self.range_anchor not in names:
            self.range_anchor = name
        start, end = sorted((names.index(self.range_anchor), names.index(name)))
        self.highlighted = set(names[start:end + 1])
        if not extend:
            photo = next(p for p in self.group.members if p.name == name)
            if photo is not self.look_at:
                scroll_position = self.scroll.verticalScrollBar().value()
                self.look_at = photo
                self.render_detail(reset=False)
                if self.group.key not in self.drafts and photo.name in self.nearest_drafts:
                    self.fill_fields(self.nearest_drafts[photo.name])
                self.scroll.verticalScrollBar().setValue(scroll_position)
                return
        self.refresh_highlights()

    def highlight_toggle(self, name):
        if name not in self.photo_rows:
            return
        if name in self.highlighted:
            self.highlighted.discard(name)
        else:
            if not self.highlighted and self.look_at and self.look_at.name in self.photo_rows:
                self.highlighted.add(self.look_at.name)
            self.highlighted.add(name)
        self.range_anchor = name
        self.refresh_highlights()

    def highlight_all(self):
        """12.0: Ctrl + A — podświetla wszystkie zdjęcia grupy (w polach tekstowych zaznacza tekst)."""
        if self.photo_rows:
            self.highlighted = set(self.photo_rows)
            self.refresh_highlights()

    def photo_menu(self, name, position):
        menu = QMenu(self)
        menu.addAction("📂 Pokaż w folderze", lambda: self.show_in_explorer({name}))
        if self.group and self.group.phase in {"review", "certain"}:
            many = len(self.highlighted) > 1 and name in self.highlighted
            menu.addAction(f"Pomiń podświetlone ({len(self.highlighted)})" if many else "Pomiń to zdjęcie",
                           lambda: self.skip_photos(name))
            if name in self.nearest_drafts:
                menu.addAction("Usuń przypisany adres (✎)", lambda: self.unassign(name))
        if self.group and self.group.phase == "ready" and self.backend.editable():
            # 12.7: dawne „zdjęcie ptaszka” w zatwierdzonej grupie — zdjęcie wraca do sprawdzenia.
            many = len(self.highlighted) > 1 and name in self.highlighted
            menu.addAction(f"Wróć do sprawdzenia ({len(self.highlighted)})" if many else "Wróć do sprawdzenia",
                           lambda: self.release_confirmed(set(self.highlighted) if many else {name}))
        if len(self.highlighted) > 1 and name in self.highlighted:
            menu.addAction(f"📂 Pokaż w folderze podświetlone ({len(self.highlighted)})",
                           lambda: self.show_in_explorer(set(self.highlighted)))
        menu.exec(position)

    def choose_option(self, number):
        """12.0: klawisze 1–5 wybierają propozycję adresu (jak kliknięcie przycisku)."""
        controls = [self.options.itemAt(i).widget() for i in range(self.options.count())]
        controls += [self.options_more.itemAt(i).widget() for i in range(self.options_more.count())]
        controls = [c for c in controls if isinstance(c, QPushButton) and c.property("addressCandidate")]
        if 0 < number <= len(controls):
            controls[number - 1].click()

    def step_group(self, delta):
        """12.0: strzałki góra / dół przełączają grupy na liście."""
        count = self.photo_list.count()
        row = self.photo_list.currentRow()
        for _ in range(count):
            row += delta
            if not 0 <= row < count:
                return
            item = self.photo_list.item(row)
            if item.data(ROLE) in self.groups:
                self.photo_list.setCurrentItem(item, QItemSelectionModel.SelectionFlag.ClearAndSelect)
                self.photo_list.scrollToItem(item)
                return

    def refresh_highlights(self, from_map=False):
        changed = False
        for name, (frame, _) in self.photo_rows.items():
            highlighted = name in self.highlighted
            if bool(frame.property("highlighted")) == highlighted:
                continue
            changed = True
            frame.setProperty("highlighted", highlighted)
            for control in (frame, *frame.findChildren(QWidget)):
                control.style().unpolish(control)
                control.style().polish(control)
                control.update()
        if hasattr(self, "target_info"):
            self.update_status()
        # 12.7: mapa przeskakuje tylko przy zmianie podświetlenia z listy (klik na mapie — tylko pogrubienie).
        from_map = from_map or getattr(self, "_from_map", False)
        if changed or from_map:
            self.focus_map(zoom=not from_map)

    # --- 12.7: przypisywanie adresów podświetlonym zdjęciom (✎), „Zatwierdź grupę”, „Pomiń” -------------------
    def note_for(self, name):
        note = self.photo_notes.get(name) or {}
        return note.get("text", "") if note.get("name") else ""

    def assign(self, parts, source=""):
        """12.7: adres trafia od razu do podświetlonych zdjęć (bez podświetlenia — do całej grupy) jako ✎.
        Zatwierdzone zdjęcia (grupa „Gotowe”) dostają nowy adres od razu (dawne „Zmień adres”)."""
        group = self.group
        parts = tuple(parts)
        if not group or not parts[0] or not self.backend.editable():
            return
        split = bool(self.highlighted and self.photo_rows)
        if split:
            targets = [p for p in group.members if p.name in self.highlighted]
        else:
            targets = self.edit_targets()
            # 14.0 (Rafał 2026-12-13): po podziale grupy klik bez podświetlenia nie nadpisuje adresów, które
            # podświetlone zdjęcia już dostały — trafia tylko do zdjęć jeszcze bez adresu.
            without = [p for p in targets if p.name not in self.nearest_drafts and not p.confirmed]
            if without and len(without) < len(targets) and len(self.selected_groups()) <= 1:
                targets = without
        if not targets:
            return
        self.fill_fields(parts)
        if source:
            self.address_source = source
        if any(p.confirmed for p in targets):
            self.apply_current(parts)
            self.release_highlight(split)
            return
        previous = self.snapshot()
        scroll_position = self.scroll.verticalScrollBar().value()
        for photo in targets:
            self.nearest_drafts[photo.name] = parts
        self.history.append((previous, len(targets)))
        self.render_detail(reset=False)
        self.scroll.verticalScrollBar().setValue(scroll_position)
        item = self.photo_list.currentItem()
        if item is not None and item.data(ROLE) == group.key:
            self.decorate_item(item, group)
        left = sum(p.name not in self.nearest_drafts for p in group.members)
        self.message.setText(f"✎ {format_address(parts)} · {quantity(len(targets))}"
                             + (f" · bez adresu w grupie: {left}" if left else " · cała grupa ma adres — „Zatwierdź grupę”"))
        self.release_highlight(split)

    def release_highlight(self, split):
        """14.0: po przypisaniu adresu podświetlenie się zwalnia — kolejny klik nie zmienia już tych samych zdjęć."""
        if split and self.highlighted:
            self.highlighted.clear()
            self.range_anchor = None
            self.refresh_highlights()

    def assign_fields(self):
        city, street, number = self.parts()
        if city and (street or number):
            self.assign((city, street, number))

    def group_choices(self, group=None):
        group = group or self.group
        if not group or group.phase not in {"review", "certain"}:
            return {}
        return {p.name: self.nearest_drafts[p.name] for p in group.members
                if p.name in self.nearest_drafts and not p.confirmed}

    def confirm_group(self):
        """12.7: „Zatwierdź grupę” — zdjęcia z przypisanym adresem (✎) przechodzą do „Gotowe do zmiany nazwy”
        (każdy adres osobno), zdjęcia bez adresu zostają; lista przechodzi do NASTĘPNEJ grupy."""
        group = self.group
        if not group or not self.backend.editable():
            return
        if group.phase == "ready":
            self.apply_current()  # zatwierdzona grupa — zmiana adresu z pól
            return
        choices = self.group_choices()
        if not choices:
            city, street, number = self.parts()
            if not (city and (street or number)):
                self.message.setText("Wybierz propozycję albo wpisz adres, a potem zatwierdź grupę.")
                return
            targets = [p for p in self.edit_targets() if not p.confirmed]
            offered = next((parts for p in targets for parts in [p.address or lead(p)] if parts and parts[2]
                            and parts[1].casefold() == street.casefold()), None) if not number else None
            if offered and not self.ask("Adres bez numeru", f"W nazwie nie będzie numeru budynku. Program proponuje: "
                                        f"{format_address(offered)}.\n\nZatwierdzić bez numeru?"):
                self.message.setText("Kliknij propozycję, aby wstawić numer.")
                return
            choices = {p.name: (city, street, number) for p in targets}
        if not choices:
            return
        if self._note_targets:
            self.save_note()
        previous = self.snapshot()
        position = max(0, self.photo_list.currentRow())
        try:
            self.backend.save(choices)
        except (OSError, RuntimeError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        for name in choices:
            self.nearest_drafts.pop(name, None)
        self.drafts.pop(group.key, None)
        self.history.append((previous, len(choices)))
        left = len(group.members) - len(choices)
        self._refresh()
        # zdjęcia bez adresu zostają w grupie (na tym samym miejscu listy) — idziemy do następnej pozycji
        self.advance(position + 1 if left else position)
        self.message.setText(f"Zatwierdzono · {quantity(len(choices))}" + (f" · bez adresu zostało: {left}" if left else ""))

    def skip_photos(self, name=None):
        """12.7: „Pomiń” — zdjęcie (albo wszystkie podświetlone) trafia do „Pominięte”."""
        group = self.group
        if not group or group.phase not in {"review", "certain"}:
            return
        if name is None or (name in self.highlighted and len(self.highlighted) > 1):
            names = set(self.highlighted) if self.highlighted else ({self.look_at.name} if self.look_at else set())
        else:
            names = {name}
        names &= {p.name for p in group.members}
        if not names:
            return
        previous = self.snapshot()
        position = max(0, self.photo_list.currentRow())
        self.skipped.update(names)
        for skipped in names:
            self.nearest_drafts.pop(skipped, None)
        self.highlighted.difference_update(names)
        self.history.append((previous, len(names)))
        whole = len(names) == len(group.members)
        self._refresh()
        if whole:
            self.advance(position)
        self.message.setText(f"Pominięto · {quantity(len(names))}")

    def unassign(self, name):
        names = set(self.highlighted) if name in self.highlighted else {name}
        names &= set(self.nearest_drafts)
        if names:
            self.history.append((self.snapshot(), len(names)))
            for target in names:
                self.nearest_drafts.pop(target, None)
            self.render_detail(reset=False)
            if self.photo_list.currentItem() is not None and self.group:
                self.decorate_item(self.photo_list.currentItem(), self.group)

    def release_confirmed(self, names):
        """Zatwierdzone zdjęcie traci adres i wraca do sprawdzenia (Cofnij ostatnie to odwraca)."""
        previous = self.snapshot()
        try:
            self.backend.unconfirm(set(names))
        except (OSError, RuntimeError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        self.history.append((previous, len(names)))
        self._refresh()
        self.message.setText(f"Wróciło do sprawdzenia · {quantity(len(names))}")

    def clear_highlight(self):
        """12.7: Esc — bez podświetlenia; propozycja trafi wtedy do całej grupy."""
        if self.highlighted:
            self.highlighted.clear()
            self.refresh_highlights()

    def step_photo(self, delta):
        """12.7: strzałki w lewo / w prawo — poprzednie / następne zdjęcie grupy (podświetlone)."""
        names = list(self.photo_rows)
        if not names:
            return
        current = self.look_at.name if self.look_at and self.look_at.name in names else names[0]
        index = max(0, min(len(names) - 1, names.index(current) + (delta if self.highlighted else 0)))
        self.highlight_range(names[index], False)
        frame = self.photo_rows.get(names[index], (None, None))[0]
        if frame is not None:
            self.scroll.ensureWidgetVisible(frame)

    def choose_candidate(self, parts):
        kind = getattr(self, "terrain_kinds", {}).get(tuple(parts))
        self.assign(parts, terrain.KIND_TITLES[kind].lower() if kind else "propozycja")
        if kind in ("parcel", "forest") and getattr(self, "map_view", None) is not None:
            # 15.0: po wyborze działki / oddziału mapa sama włącza nakładkę tego źródła.
            layer = "parcels" if kind == "parcel" else "forest"
            self.map_view.page().runJavaScript(f"window.gpsOverlay && window.gpsOverlay('{layer}');")

    def remember_current(self, *_):
        """12.7: wpisywanie w pola niczego jeszcze nie przypisuje (Enter w polu „Numer” albo „Zatwierdź grupę”)."""
        self.update_status()

    def draft_choices(self):
        choices = {}
        for key, group in self.groups.items():
            if group.phase not in {"review", "certain"}:
                continue
            draft = self.drafts.get(key)
            if draft is None:
                choices.update({p.name: self.nearest_drafts[p.name] for p in group.members
                                if not p.confirmed and p.name in self.nearest_drafts})
            elif draft.ready:
                choices.update({p.name: draft.address for p in group.members
                                if p.name in draft.included and not p.confirmed})
        return choices

    def choose_nearest_addresses(self):
        if not self.backend.editable():
            return
        prepared = {}
        remaining = 0
        for group in self.groups.values():
            if group.phase not in {"review", "certain"} or group.key in self.drafts or not self.camera_matches(group):
                continue
            for photo in group.members:
                if photo.confirmed or photo.name in self.nearest_drafts:
                    continue
                if group is self.group and photo.name not in self.included:
                    continue
                ranked = {}
                outside = self.photo_abroad(photo)  # 19.0: za granicą wystarczy nazwa ulicy albo miejsca
                if photo.gps:
                    for parts, meters, _ in (*photo.alternatives, *(self.online_candidates.get(photo.name)
                                                                         or self.foreign_candidates(photo))):
                        if parts[0] and (parts[2] or parts[1] and outside) and isfinite(meters) and meters >= 0:
                            key = address_key(parts)
                            if key not in ranked or meters < ranked[key][0]:
                                ranked[key] = (meters, parts)
                candidates = sorted(ranked.values())
                if outside:  # adres z numerem przed samą nazwą
                    candidates = [c for c in candidates if c[1][2]] or candidates[:1]
                if candidates and (len(candidates) == 1 or candidates[1][0] - candidates[0][0] >= 8):
                    prepared[photo.name] = candidates[0][1]
                else:
                    remaining += 1
        if prepared:
            self.history.append((self.snapshot(), len(prepared)))
            self.nearest_drafts.update(prepared)
            self.render_groups()
            if self.look_at and self.look_at.name in prepared:
                self.fill_fields(prepared[self.look_at.name])
        self.message.setText(
            f"Wybrano najbliższe adresy · {quantity(len(prepared))}. "
            f"Bez automatycznego wyboru · {quantity(remaining)}."
        )

    def take_map_pick(self):
        """12.3: adres wybrany kliknięciem na mapie wyboru adresu trafia do pól Miejscowość / Ulica / Numer."""
        bridge_factory = getattr(self.backend, "map_bridge", None)
        bridge = bridge_factory() if bridge_factory else None
        pick = bridge.take() if bridge is not None else None
        if pick is None:
            return
        lat, lon, object_id = pick
        lookup = self.lookup()
        project = getattr(self.app, "project", None)
        entry = next((e for e in project.objects.entries if e["id"] == object_id), None) if project and object_id else None
        if entry is not None:
            found = (entry["city"], entry["street"], entry["number"], 0, entry["id"])
        else:
            found = lookup.at_point(lat, lon) if lookup is not None else None
        if not found:
            text = "Z mapy: w tym miejscu nie znaleziono adresu (lista obiektów i PRG)."
            self.message.setText(text)
            bridge.report(bridge.last_seq, "✖ " + text[len("Z mapy: "):].capitalize() + " Kliknij bliżej budynku.")
            return
        city, street, number, meters, list_id = found
        # 12.3: adres trafia do grupy, dla której otwarto mapę — także gdy w międzyczasie wybrano inną grupę.
        if self.map_group_key and (self.group is None or self.group.key != self.map_group_key):
            for row in range(self.photo_list.count()):
                item = self.photo_list.item(row)
                if item.data(ROLE) == self.map_group_key:
                    self.photo_list.setCurrentItem(item)
                    self.photo_list.scrollToItem(item)
                    break
        if self.group is None or self.group.phase not in {"review", "certain", "ready"} or not self.backend.editable():
            bridge.report(bridge.last_seq, "✖ Program nie może teraz wpisać adresu — wybierz grupę zdjęć w oknie "
                                           "„Sprawdź i zmień nazwy”.")
            return
        # 12.7: „Wybierz ten budynek” przypisuje adres podświetlonym zdjęciom (✎), jak klik w propozycję.
        where = f"{street} {number}".strip() or city
        text = (f"{city}, {where}" + (f" · ✔ lista ({list_id})" if list_id else "")
                + (f" · {meters:.0f} m od kliknięcia" if meters else ""))
        photos = len(self.edit_targets())
        self.assign((city, street, number), f"📍 z mapy · {text}")
        self.flash_fields()
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        QApplication.alert(self, 3000)
        self.message.setText(f"Z mapy: ✎ {text} · {quantity(photos)} — sprawdź i zatwierdź grupę.")
        bridge.report(bridge.last_seq, f"✔ Przypisano w programie: {text} · {photos} zdj. — sprawdź i zatwierdź grupę.")

    def flash_fields(self):
        """12.3: pola wypełnione z mapy podświetlają się na chwilę na żółto."""
        for field in self.fields:
            field.setStyleSheet("background: #fff3b0;")
        QTimer.singleShot(2500, lambda: [field.setStyleSheet("") for field in self.fields if isValid(field)])

    def lookup(self):
        if self._lookup is None:
            factory = getattr(self.backend, "address_lookup", None)
            self._lookup = factory() if factory else None
        return self._lookup

    def refresh_completions(self, index):
        """12.3: przebudowuje podpowiedzi pola Ulica (index 1) albo Numer (index 2)."""
        lookup = self.lookup()
        if lookup is None:
            return
        photo = self.look_at or self.current_photo()
        gps = photo.gps if photo is not None and photo.gps else None
        city, street, _number = self.parts()
        key = (city.casefold(), street.casefold() if index == 2 else "", gps)
        if self._completion_keys.get(index) == key:
            return
        self._completion_keys[index] = key
        model = self.completers[index - 1].model()
        model.clear()
        try:
            if index == 1:
                for name, on_list in lookup.streets(city, gps):
                    item = QStandardItem(f"{name}  ✔ lista" if on_list else name)
                    item.setData(name, Qt.ItemDataRole.UserRole)
                    model.appendRow(item)
            else:
                for number, meters, object_id in lookup.numbers(city, street, gps):
                    text = number + (f" · {meters:.0f} m" if meters is not None else "")
                    text += f" · ✔ {object_id}" if object_id else ""
                    item = QStandardItem(text)
                    item.setData(number, Qt.ItemDataRole.UserRole)
                    model.appendRow(item)
        except Exception as exc:  # noqa: BLE001 — podpowiedzi nigdy nie mogą przerwać pracy
            self.message.setText(f"Podpowiedzi adresów niedostępne: {exc}")

    def fill_fields(self, parts):
        self._filled = tuple(str(part or "").strip() for part in parts)
        for field, part in zip(self.fields, parts):
            field.setText(part)

    def keep_typed(self, action):
        """18.1: odświeżenie tej samej grupy nie kasuje adresu, który użytkownik właśnie wpisał."""
        typed = self.parts()
        key = self.group.key if self.group else None
        changed = key is not None and typed != getattr(self, "_filled", ("", "", ""))
        action()
        if changed and self.group and self.group.key == key and self.parts() != typed:
            for field, part in zip(self.fields, typed):
                field.setText(part)

    def tell(self, title, text):
        QMessageBox.information(self, title, text)

    def selected_groups(self):
        keys = [item.data(ROLE) for item in self.photo_list.selectedItems()]
        return [self.groups[key] for key in keys
                if key in self.groups and self.groups[key].phase in {"review", "certain", "ready"}]

    def edit_targets(self):
        """12.4: zdjęcia, których dotyczy „Zatwierdź / Zmień adres”, „Użyj nazwy obszaru” i notatka.
        Kilka grup zaznaczonych na liście (Ctrl/Shift, nie muszą leżeć obok siebie) — ich wszystkie zdjęcia
        (w grupie na ekranie: z ptaszkiem). Jedna grupa — podświetlone zdjęcia (Ctrl/Shift, gdy więcej niż jedno),
        inaczej zdjęcia z ptaszkiem."""
        group = self.group
        if not group or group.phase not in {"review", "certain", "ready"}:
            return []
        groups = self.selected_groups()
        if group not in groups:
            groups = [group, *groups]
        if len(groups) > 1:
            return [p for g in groups for p in g.members if g is not group or p.name in self.included]
        # 12.7: podświetlone zdjęcia (choćby jedno); bez podświetlenia — cała grupa.
        names = self.highlighted if self.highlighted else self.included
        return [p for p in group.members if p.name in names and p.name in self.included]

    def set_address_source(self, text):
        self.address_source = text
        self.update_status()

    def note_text(self):
        return self.note_edit.text().strip()

    def fill_note(self):
        """12.4: pole notatki pokazuje wspólną notatkę zdjęć grupy (różne notatki — puste pole)."""
        names = [p.name for p in self.edit_targets()]
        notes = {(self.photo_notes.get(n) or {}).get("text", "") for n in names}
        flags = {bool((self.photo_notes.get(n) or {}).get("name")) for n in names}
        common = notes.pop() if len(notes) == 1 else ""
        self.note_edit.setText(common)
        kinds = {(self.photo_notes.get(n) or {}).get("kind", "") for n in names}  # 16.0
        self.note_kind = kinds.pop() if len(kinds) == 1 and common else ""
        for value, chip in self.kind_buttons.items():
            with QSignalBlocker(chip):
                chip.setChecked(value == self.note_kind)
                chip.setEnabled(bool(names and self.backend.editable()))
        self.mark_btn.setEnabled(bool(names))
        with QSignalBlocker(self.note_in_name):
            self.note_in_name.setChecked(bool(common) and flags == {True})
        self.note_edit.setEnabled(bool(names and self.backend.editable()))
        self.note_in_name.setEnabled(self.note_edit.isEnabled())

    def note_edited(self, *_):
        if self._note_targets is None:
            self._note_targets = {p.name for p in self.edit_targets()}
        self.update_status()

    def note_toggled(self, _checked):
        if self._note_targets is None:
            self._note_targets = {p.name for p in self.edit_targets()}
        self.save_note()

    def note_kind_clicked(self, kind, checked):
        """16.0: rodzaj notatki — klik drugi raz zdejmuje rodzaj."""
        self.note_kind = kind if checked else ""
        for value, chip in self.kind_buttons.items():
            with QSignalBlocker(chip):
                chip.setChecked(value == self.note_kind)
        if self._note_targets is None:
            self._note_targets = {p.name for p in self.edit_targets()}
        self.save_note()

    def mark_photo(self):
        """16.0: „Oznacz na zdjęciu” — dla zdjęcia podświetlonego (albo pierwszego z grupy)."""
        from qt_mark import MarkDialog
        targets = self.edit_targets()
        if not targets:
            return
        photo = next((p for p in targets if p.name in self.highlighted), targets[0])
        path = self.photo_path(photo)
        if path is None:
            return
        folder = getattr(self.backend, "results_folder", None)
        if folder is None:
            return
        dialog = MarkDialog(self, path, folder() / "Oznaczone", self.note_label(photo.name))
        if dialog.exec() and dialog.saved:
            self.message.setText(f"Oznaczone zdjęcie zapisane: {dialog.saved.name} (oryginał bez zmian)")

    def save_note(self):
        names, self._note_targets = self._note_targets, None
        if not names or not self.backend.editable():
            return
        text = self.note_text()
        stored = {(self.photo_notes.get(n) or {}).get("text", "") for n in names}
        flags = {bool((self.photo_notes.get(n) or {}).get("name")) for n in names}
        kinds = {(self.photo_notes.get(n) or {}).get("kind", "") for n in names}
        if stored == {text} and (not text or (flags == {self.note_in_name.isChecked()} and kinds == {self.note_kind})):
            return
        try:
            self.backend.set_notes(names, text, self.note_in_name.isChecked(), self.note_kind)
        except (OSError, RuntimeError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        self.keep_typed(self._refresh)
        self.message.setText((f"Zapisano notatkę · {quantity(len(names))}" if text
                              else f"Usunięto notatkę · {quantity(len(names))}")
                             + getattr(self.backend, "note_file_message", ""))

    def targets(self, groups):
        return [p for g in groups for p in g.members if not p.confirmed
                and (g is not self.group or p.name in self.included)]

    def parts(self):
        return tuple(field.text().strip() for field in self.fields)

    def update_status(self, *_):
        self.persist_review()
        pending = getattr(self.backend, "excel_pending", None)
        has_list = getattr(self.app, "project", None) is not None
        waiting = bool(has_list and pending and pending())
        self.excel_open_btn.setEnabled(has_list)
        self.excel_warning.setVisible(waiting)
        if waiting and not self.excel_retry.isActive():
            self.excel_retry.start()
        elif not waiting:
            self.excel_retry.stop()
        groups = self.selected_groups()
        targets = self.edit_targets()
        city, street, number = self.parts()
        current = self.look_at
        live = self.backend.editable()
        self.nearest_btn.setEnabled(bool(live and any(
            p.gps and not p.confirmed and p.name not in self.nearest_drafts
            for g in self.groups.values() if g.phase in {"review", "certain"} and g.key not in self.drafts
            and self.camera_matches(g) for p in g.members
        )))
        ready = sum(len(g.members) for g in self.groups.values() if g.phase == "ready")
        certain = sum(len(g.members) for g in self.groups.values()
                      if g.phase == "certain" and g.key not in self.drafts and self.camera_matches(g))
        draft_count = len(self.draft_choices())
        replacing = bool(self.group and self.group.phase == "ready")
        fields_ok = bool(city and (street or number))
        if replacing:
            self.confirm_btn.setText(f"Zmień adres · {len(targets)}")
            self.confirm_btn.setEnabled(bool(live and targets and fields_ok))
        else:
            chosen = len(self.group_choices())
            members = len(self.group.members) if self.group else 0
            shown = chosen or (len(targets) if fields_ok else 0)
            self.confirm_btn.setText("✔ Zatwierdź grupę")
            self.confirm_btn.setToolTip(f"Zatwierdza {shown} z {members} zdj. tej grupy (zdjęcia z adresem ✎ albo adres z pól).\n"
                                        "Skrót: Enter. Zdjęcia bez adresu zostają w grupie.")
            self.confirm_btn.setEnabled(bool(live and self.group and self.group.phase in {"review", "certain"}
                                             and (chosen or (targets and fields_ok))))
        if self.group and self.group.phase in {"review", "certain", "ready"}:
            count = len(self.group.members)
            self.target_info.setText(f"dla podświetlonych: {len(self.highlighted)} z {count} · Esc = cała grupa"
                                     if self.highlighted else f"dla całej grupy · {quantity(count)}")
        else:
            self.target_info.setText("")
        self.refresh_progress()
        total = ready + draft_count
        has_list = getattr(self.app, "project", None) is not None
        self.rename_btn.setText(f"Zmień nazwy i zapisz Excel · {quantity(total)}" if has_list
                                else f"Zmień nazwy · {quantity(total)}")
        self.rename_btn.setEnabled(bool(not self.app.running and total and (live or not draft_count)))
        self.rename_btn.setToolTip("Zatwierdza wybrane adresy (✎) we wszystkich grupach, zmienia nazwy zatwierdzonych "
                                   "zdjęć (✔)\ni od razu zapisuje zakładkę „Dokumentacja zdjęciowa” w Excelu listy.")
        self.certain_btn.setText(f"Zatwierdź pewne · {certain}")
        self.certain_btn.setEnabled(bool(live and certain))
        area = self.area_name()
        self.area_btn.setText("Nazwa obszaru")
        self.area_btn.setEnabled(bool(live and targets and area))
        self.area_btn.setToolTip(f"Do nazwy pliku: {area}" if area else "Uzupełnij nazwę obszaru w polu Miejscowość.")
        decision_to_undo = self.history[-1] if self.history else None
        undo_count = decision_to_undo[1] if decision_to_undo else self.backend.undo_count()
        self.undo_btn.setEnabled(bool(not self.app.running and undo_count))
        self.undo_btn.setText(f"↶ Cofnij · {undo_count}" if undo_count else "↶ Cofnij")
        self.undo_btn.setToolTip("Cofnij decyzję adresową" if decision_to_undo else "Przywróć poprzednie nazwy plików")
        self.map_button.setEnabled(bool(current and (current.gps or city or street)))
        self.geoportal.setEnabled(bool(current and current.gps))
        # 12.6: za granicą licznik listy obiektów (polskie budynki) nic nie mówi — chowamy go.
        abroad = self.group_abroad()
        outside = self.photo_abroad(current)
        for control in (self.geoportal, getattr(self, "preview_geo", self.geoportal)):  # 19.0: za granicą — Mapy.com
            control.setText("Mapy.com ↗" if outside else "Geoportal ↗")
            control.setToolTip("Sprawdź na Mapy.com: otwiera miejsce zdjęcia w przeglądarce" if outside else
                               "Otwiera mapy.geoportal.gov.pl w przeglądarce, w miejscu zdjęcia")
        if hasattr(self, "preview_osm"):
            self.preview_osm.setEnabled(self.map_button.isEnabled())
            self.preview_geo.setEnabled(self.geoportal.isEnabled())
        self.list_progress.setVisible(getattr(self.app, "project", None) is not None and not abroad)
        self.selection_status.setText(quantity(len(groups), ("grupa", "grupy", "grup")) if len(groups)>1 else "")
        note = self.note_text() if self.note_in_name.isChecked() else ""
        try:
            preview = self.backend.preview(current.name, self.parts(), note) if current else ""
        except TypeError:  # zaplecze bez notatek (testy)
            preview = self.backend.preview(current.name, self.parts()) if current else ""
        # 12.4: adres dla grupy i skąd pochodzi, pod spodem nowa nazwa pliku.
        address = format_address(self.parts())
        fid = self.fid_for(self.parts())
        source_text = " · ".join(part for part in (self.address_source, fid_text(fid) if fid else "") if part)
        source = f" <span style='color:#6b7580'>· {html.escape(source_text)}</span>" if source_text else ""
        first = (f"Adres dla grupy: <b>{html.escape(address)}</b>{source}" if address
                 else "Uzupełnij miejscowość oraz ulicę lub numer.")
        second = (f"<br><span style='color:#40546b'>Nowa nazwa: {html.escape(preview)}</span>" if preview else "")
        if self.group and self.group.phase == "done" and current:
            second = f"<br><span style='color:#40546b'>Nazwa pliku: {html.escape(current.name)}</span>"
        self.preview.setText(first + second)
        controls = [layout.itemAt(index).widget() for layout in (self.options, self.options_more)
                    for index in range(layout.count())]
        for control in controls:
            if isinstance(control, QPushButton):
                set_button(control, primary=tuple(control.property("addressCandidate") or ()) == (city, street, number))

    FILTER_PHASES = {"review": {"review"}, "certain": {"certain"}, "done": {"ready", "done"}, "skip": {"skip"}}

    def set_phase_filter(self, key):
        """14.0: filtr listy grup — klik w chip pokazuje tylko tę sekcję, drugi klik — wszystkie."""
        self.phase_filter = None if self.phase_filter == key else key
        for name, control in self.chips.items():
            control.setChecked(name == self.phase_filter)
        self.render_groups()
        if self.phase_filter:
            # 14.0: od razu pierwsza grupa z tej sekcji
            for index in range(self.photo_list.count()):
                item = self.photo_list.item(index)
                if item.data(ROLE) in self.groups:
                    self.photo_list.setCurrentItem(item, QItemSelectionModel.SelectionFlag.ClearAndSelect)
                    self.photo_list.scrollToItem(item)
                    break

    @staticmethod
    def building_label(project, entry):
        """14.0: etykieta budynku z listy na mapie — adres i fid (gdy lista ma kolumnę fid/ID)."""
        label = project.objects.label(entry)
        entry_id = str(entry.get("id") or "")
        return f"{label} · {fid_text(entry_id)}" if entry_id and entry_id != f"W{entry.get('row')}" else label

    def fid_for(self, parts):
        """14.0: fid budynku z listy dla adresu (do propozycji, podglądu i etykiet) albo ""."""
        finder = getattr(self.app, "_fid_for", None)
        if not callable(finder) or not parts or len(parts) != 3 or not parts[2]:
            return ""
        try:
            return finder(tuple(parts), for_name=False) or ""
        except Exception:  # noqa: BLE001 — fid to tylko podpowiedź
            return ""

    def phase_counts(self):
        """Liczba grup i zdjęć w każdej sekcji — jedno źródło dla licznika w nagłówku, filtrów i podsumowania."""
        counts = {phase: [0, 0] for phase in PHASES}
        for group in self.groups.values():
            counts[group.phase][0] += 1
            counts[group.phase][1] += len(group.members)
        return counts

    def refresh_progress(self):
        """12.7: licznik postępu nad listą. 14.0: także licznik w nagłówku „Zatwierdzone x z y grup · a z b zdjęć”
        i liczby na filtrach — wszystkie z tego samego podziału na sekcje (Gotowe = zatwierdzone + zapisane)."""
        if not hasattr(self, "progress_label"):
            return
        counts = self.phase_counts()
        todo = [key for key, g in self.groups.items() if g.phase in {"review", "certain"}]
        ready = counts["ready"][1]
        done = counts["done"][1]
        position = ""
        if self.group and self.group.key in todo:
            order = [self.photo_list.item(i).data(ROLE) for i in range(self.photo_list.count())]
            order = [key for key in order if key in todo]
            if self.group.key in order:
                position = f"Grupa {order.index(self.group.key) + 1} z {len(order)} · "
        elif todo:
            position = f"Do sprawdzenia: {len(todo)} grup · "
        self.progress_label.setText(f"{position}gotowe {quantity(ready)}" + (f" · zapisane {done}" if done else ""))
        chips = getattr(self, "chips", {})
        for key, control in chips.items():
            number = sum(counts[phase][0] for phase in self.FILTER_PHASES[key])
            control.setText(f"{control.text().split(' ')[0]} {number}")
        if hasattr(self, "counter"):
            total_groups = sum(counts[phase][0] for phase in PHASES if phase != "skip")
            total_photos = sum(counts[phase][1] for phase in PHASES if phase != "skip")
            ok_groups = counts["ready"][0] + counts["done"][0]
            ok_photos = ready + done
            self.counter.setText(f"Zatwierdzone <b>{ok_groups} z {total_groups}</b> grup · "
                                 f"<b>{ok_photos} z {total_photos}</b> zdjęć")
            self.counter.setToolTip("Zatwierdzone (✔) i zapisane (●) — tyle samo pokazuje filtr „Gotowe”.\n"
                                    "Pominięte zdjęcia nie są liczone.")
            self.counter_bar.setMaximum(max(1, total_photos))
            self.counter_bar.setValue(ok_photos)
            finished = bool(total_photos) and ok_photos == total_photos
            for key, control in self.stage_buttons.items():
                control.setProperty("current", key == ("done" if finished else "check"))
                control.style().unpolish(control)
                control.style().polish(control)
            self.stage_buttons["done"].setText("✔ Gotowe" if finished else "③ Gotowe")

    def snapshot(self):
        return (set(self.skipped), set(self.exceptions), dict(self.joined), dict(self.drafts),
                dict(self.nearest_drafts), self.backend.decisions())

    def area_name(self):
        return self.parts()[0] or (self.look_at.locality if self.look_at else "")

    def apply_area(self):
        area = self.area_name()
        if area:
            self.assign((area, "", ""), "nazwa obszaru")

    def apply_current(self, address=None):
        targets = self.edit_targets()
        if not targets or not self.backend.editable():
            return
        parts = address if isinstance(address, tuple) else self.parts()
        if not parts[0] or (not isinstance(address, tuple) and not (parts[1] or parts[2])):
            return
        if self._note_targets:
            self.save_note()  # 12.4: notatka wpisana tuż przed zatwierdzeniem
        previous = self.snapshot()
        position = max(0, self.photo_list.currentRow())
        replacing = any(p.confirmed for p in targets)
        names = {p.name for p in targets}
        try:
            self.backend.save({p.name: parts for p in targets}, replace=True)
            for photo in targets:
                self.nearest_drafts.pop(photo.name, None)
            for group in [*self.selected_groups(), self.group]:  # 12.5: lista (Group nie jest haszowalna)
                if group is not None:
                    self.drafts.pop(group.key, None)
            self.history.append((previous, len(targets)))
            self._refresh()
            if replacing:
                # 12.4: po zmianie adresu zostajemy przy poprawionych zdjęciach.
                key = next((g.key for g in self.groups.values() if any(p.name in names for p in g.members)), None)
                if key is not None:
                    self.render_groups(key)
            else:
                self.advance(position)
            self.message.setText(f"{'Zmieniono adres' if replacing else 'Zapisano wybór'} · {quantity(len(targets))}")
        except (OSError, RuntimeError, ValueError) as exc:
            self.message.setText(str(exc))

    def next_decision(self):
        """14.0: następna grupa „Wymaga decyzji” (od bieżącej w dół, potem od góry listy)."""
        count = self.photo_list.count()
        start = self.photo_list.currentRow() + 1
        for index in [*range(min(start, count), count), *range(0, min(start, count))]:
            item = self.photo_list.item(index)
            group = self.groups.get(item.data(ROLE))
            if group is not None and group.phase == "review" and group is not self.group:
                self.photo_list.setCurrentItem(item, QItemSelectionModel.SelectionFlag.ClearAndSelect)
                self.photo_list.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
                return
        self.message.setText("Nie ma więcej grup, które wymagają decyzji.")

    def advance(self, start=0):
        # 12.0: szukamy od miejsca, w którym była zatwierdzona grupa (potem od początku listy).
        count = self.photo_list.count()
        for index in [*range(min(start, count), count), *range(0, min(start, count))]:
            item = self.photo_list.item(index)
            if item.data(ROLE) in self.groups and self.groups[item.data(ROLE)].phase in {"review", "certain"}:
                self.photo_list.setCurrentItem(item, QItemSelectionModel.SelectionFlag.ClearAndSelect)
                # 12.7: lista zostaje w tym miejscu (następna grupa widoczna), nie skacze na górę.
                self.photo_list.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
                break

    def restore_skipped(self):
        previous = self.snapshot()
        members = {p.name for p in self.group.members}
        restored = len(self.skipped & members)
        self.skipped.difference_update(members)
        if restored:
            self.history.append((previous, restored))
        self._refresh()

    def move_without_gps(self, key):
        if key not in self.groups or not self.backend.editable():
            return
        selected = [photo.name for photo in self.group.members if not photo.gps and photo.name in self.included]
        if not selected:
            return
        self.history.append((self.snapshot(), len(selected)))
        target = self.groups[key]
        for name in selected:
            self.joined[name] = (target.key, target.title)
        self._refresh()
        self.render_groups(target.key)

    def ask(self, title, text):
        return QMessageBox.question(self, title, text, QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.No, QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes

    def confirm_certain(self):
        # 14.0: przy filtrze aparatu — tylko grupy widoczne na liście (wybrany aparat).
        decisions = {p.name:p.shadow_address for g in self.groups.values()
                     if g.phase == "certain" and g.key not in self.drafts and self.camera_matches(g) for p in g.members}
        if not decisions or not self.backend.editable() or not self.ask("Zatwierdź pewne propozycje", self.confirmation_details(decisions)):
            return
        previous = self.snapshot()
        try:
            self.backend.save(decisions)
            self.history.append((previous, len(decisions)))
            self._refresh()
            self.message.setText(f"Zapisano pewne propozycje · {quantity(len(decisions))}")
        except (OSError, RuntimeError, ValueError) as exc:
            self.message.setText(str(exc))

    @staticmethod
    def confirmation_details(choices):
        counts = {}
        for address in choices.values():
            counts[address] = counts.get(address, 0) + 1
        detail = "\n".join(f"{format_address(address)} · {quantity(count)}"
                           for address, count in list(counts.items())[:8])
        if len(counts) > 8:
            detail += f"\n… i {len(counts) - 8} pozostałych adresów"
        return f"{quantity(len(choices))} przejdzie do kolejki zmiany nazw.\n\n{detail}"

    def commit_all(self):
        """12.5: jeden krok — zatwierdza wybrane adresy (✎) we wszystkich grupach, zmienia nazwy wszystkich
        zatwierdzonych zdjęć (✔) i zapisuje Excela (zapis robi samo zaplecze po zmianie nazw)."""
        if self.app.running:
            return
        choices = self.draft_choices()
        if choices and not self.backend.editable():
            self.message.setText("Uruchom analizę zdjęć, aby zatwierdzić wybrane adresy.")
            return
        ready_now = sum(len(g.members) for g in self.groups.values() if g.phase == "ready")
        if not choices and not ready_now:
            return
        text = f"Zmienię nazwy plików · {quantity(ready_now + len(choices))}."
        if choices:
            text += "\n\nNajpierw zatwierdzę wybrane adresy:\n" + self.confirmation_details(choices).split("\n\n", 1)[-1]
        if getattr(self.app, "project", None) is not None:
            text += "\n\nPotem zapiszę zakładkę „Dokumentacja zdjęciowa” w Excelu listy."
        if not self.ask("Zmień nazwy i zapisz Excel", text):
            return
        if choices:
            previous = self.snapshot()
            try:
                self.backend.save(choices)
            except (OSError, RuntimeError, ValueError) as exc:
                self.message.setText(str(exc))
                return
            for name in choices:
                self.nearest_drafts.pop(name, None)
            for key in list(self.drafts):
                group = self.groups.get(key)
                if group and any(p.name in choices for p in group.members):
                    self.drafts.pop(key)
            self.history.append((previous, len(choices)))
            self._refresh()
        ready = [self.rows[p.name] for g in self.groups.values() if g.phase == "ready" for p in g.members]
        if not ready:
            self.message.setText(f"Zatwierdzono adresy · {quantity(len(choices))} · brak nazw do zmiany "
                                 "(sprawdź kolizje nazw).")
            return
        try:
            self.backend.rename(ready)
            self.history.append(None)
            excel = getattr(self.backend, "excel_text", "")
            self.message.setText(f"Zmieniono nazwy · {quantity(len(ready))}" + (f" · {excel}" if excel else ""))
        except (OSError, RuntimeError, ValueError) as exc:
            if self.backend.can_undo():
                self.history.append(None)
            self.message.setText(str(exc))
            if getattr(exc, "skipped", None):  # 18.1: pominięte zdjęcia muszą być widoczne, nie drobnym drukiem
                self.tell("Zmiana nazw", str(exc))
        self._refresh()

    def retry_excel(self):
        """12.5: gdy plik listy był otwarty w Excelu — ponowny zapis, gdy tylko zostanie zamknięty."""
        busy = getattr(self.backend, "excel_busy", None)
        if busy is not None and busy():
            return
        save = getattr(self.backend, "save_excel", None)
        text = save() if save else ""
        if text:
            self.message.setText(text)
        self.update_status()
        self.refresh_table()

    def undo(self):
        if not self.history or self.history[-1] is None:
            if not self.ask("Cofnij zmianę nazw", "Przywrócić nazwy sprzed ostatniej zmiany?"):
                return
            try:
                self.backend.undo_names()
            except (OSError, RuntimeError, ValueError) as exc:
                self.message.setText(str(exc))
                return
        else:
            skipped, exceptions, joined, drafts, nearest_drafts, decisions = self.history[-1][0]
            try:
                self.backend.restore(decisions)
            except (OSError, RuntimeError, ValueError) as exc:
                self.message.setText(str(exc))
                return
            self.skipped, self.exceptions, self.joined, self.drafts = skipped, exceptions, joined, drafts
            self.nearest_drafts = nearest_drafts
        if self.history:
            self.history.pop()
        self._refresh()
        excel = getattr(self.backend, "excel_text", "")
        self.message.setText("Cofnięto ostatnią operację." + (f" · {excel}" if excel else ""))
        self.backend.excel_text = ""

    def open_excel_now(self):
        """12.4: zapis zakładki i otwarcie pliku listy (gdy plik jest już otwarty — tylko otwarcie)."""
        save = getattr(self.backend, "save_excel", None)
        text = save() if save else ""
        opener = getattr(self.app, "open_object_list_file", None)
        if opener is not None and getattr(self.app, "project", None) is not None:
            opener()
        self.message.setText(text or "Brak wczytanej listy obiektów.")
        self.update_status()

    def open_result_file(self, saver, label):
        """15.0: zapis pliku wyniku (GeoPackage / PDF) i otwarcie go w programie przypisanym w Windows."""
        save = getattr(self.backend, saver, None)
        if save is None:
            return
        try:
            path = save()
        except Exception as exc:  # pyproj, uprawnienia, plik otwarty w innym programie…
            self.message.setText(f"{label}: nie udało się zapisać ({exc}).")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            self.message.setText(f"{label} zapisany: {path} (brak programu do otwarcia tego pliku).")
            return
        self.message.setText(f"{label} zapisany i otwarty: {path.name}")

    def open_qgis_now(self):
        """15.0: przed zapisem — przy „Geokodowaniu online” — uzupełnia działki i lasy dla wszystkich zdjęć
        (osobne kolumny w GeoPackage). Zapytania idą w tle; okno działa dalej."""
        missing_fn = getattr(self.backend, "missing_terrain", None)
        points = []
        if missing_fn is not None and self.online_allowed():
            try:
                points = missing_fn()
            except Exception:
                points = []
        if not points:
            self.open_result_file("save_qgis_project", "Projekt QGIS")
            return
        self.qgis_open_btn.setEnabled(False)
        state = {"done": 0, "total": len(points), "finished": False}
        main = sys.modules.get("__main__")
        agent = getattr(main, "USER_AGENT", "") or "GPS_Renamer"

        def work():
            try:
                self.backend.fill_terrain(points, lambda url, data=None: terrain._get(url, data, agent),
                                          lambda done, total: state.update(done=done))
            finally:
                state["finished"] = True
        Thread(target=work, daemon=True).start()

        def poll():
            if self._closed or not isValid(self):
                return
            if not state["finished"]:
                self.message.setText(f"Uzupełniam działki i lasy dla QGIS · {state['done']} z {state['total']} miejsc…")
                QTimer.singleShot(300, poll)
                return
            self.qgis_open_btn.setEnabled(True)
            self.open_result_file("save_qgis_project", "Projekt QGIS")
        poll()

    def send_intervals_now(self):
        """16.1: podgląd i wysłanie opisów do Intervals.icu."""
        try:
            reports = self.backend.intervals_reports()
        except Exception as exc:
            QMessageBox.warning(self, "Opis → Intervals", f"Nie udało się przygotować opisu:\n{exc}")
            return
        if not reports:
            QMessageBox.information(self, "Opis → Intervals", "Brak zdjęć z adresem w czasie tras z Intervals.icu.")
            return
        preview = "\n\n".join(f"{name}\n{text}" for _ident, name, text in reports)
        box = QMessageBox(QMessageBox.Icon.Question, "Opis → Intervals",
                          f"Dopisać opis do {len(reports)} aktywności w Intervals.icu?", parent=self)
        box.setDetailedText(preview)
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        if box.exec() != QMessageBox.StandardButton.Yes:
            return
        try:
            count = self.backend.send_intervals_reports(reports)
        except Exception as exc:
            QMessageBox.warning(self, "Opis → Intervals", str(exc))
            return
        self.message.setText(f"Opis dopisany do {count} aktywności w Intervals.icu.")

    def open_pdf_now(self):
        self.open_result_file("save_pdf_report", "Raport PDF")

    def load_pixmap(self, photo, size):
        path = self.photo_path(photo)
        if path is None:
            return QPixmap()
        image = read_scaled_image(path, max(size.width(), size.height()))
        return QPixmap.fromImage(image).scaled(size, Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation)

    def photo_path(self, photo):
        if self.photo_folder is None or any(mark in photo.name for mark in ("/", "\\", ":")):
            return None
        return self.photo_folder / photo.name

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_sized", False):
            # 14.0: start — lista grup ok. 20%, środek ok. 35%, mapa ok. 45% szerokości; suwaki przesuwają
            # granice, proporcje są zapamiętywane i zachowywane przy zmianie rozmiaru okna.
            self._sized = True
            self.apply_column_ratios()
            self.outer_split.splitterMoved.connect(lambda *_: self.save_column_ratios())
            self.split.splitterMoved.connect(lambda *_: (self.save_column_ratios(), self.relayout_items()))
        QTimer.singleShot(0, self.relayout_items)
        self.auto_collapse_side()
        self.queue_visible_thumbnails()
        QTimer.singleShot(0, self.sync_bottom_bar)

    COLUMN_RATIOS = (0.23, 0.32, 0.45)

    def column_ratios(self):
        settings = QSettings("GPS Renamer", "Sprawdz")
        try:
            values = [float(v) for v in str(settings.value("columns_14", "") or "").split(",")]
        except ValueError:
            values = []
        if len(values) != 3 or not all(0.1 <= v <= 0.7 for v in values) or abs(sum(values) - 1) > 0.02:
            return self.COLUMN_RATIOS
        return tuple(values)

    def apply_column_ratios(self):
        left, middle, side = self.column_ratios()
        total = max(1, sum(self.outer_split.sizes()) or self.width())
        if self.side_collapsed:
            work = total - 34
            self.outer_split.setSizes([work, 34])
            share = left / (left + middle)
            self.split.setSizes([int(work * share), work - int(work * share)])
            return
        side_px = max(320, int(total * side))
        work = total - side_px
        left_px = max(280, int(total * left))
        self.outer_split.setSizes([work, side_px])
        self.split.setSizes([left_px, max(500, work - left_px)])

    def save_column_ratios(self):
        if self.side_collapsed or not self.sidebar.isVisible():
            return
        outer = self.outer_split.sizes()
        inner = self.split.sizes()
        total = sum(outer)
        if total <= 0 or len(inner) != 2:
            return
        values = (inner[0] / total, inner[1] / total, outer[1] / total)
        QSettings("GPS Renamer", "Sprawdz").setValue("columns_14", ",".join(f"{v:.3f}" for v in values))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if getattr(self, "_sized", False) and event.oldSize().width() > 0:
            self.apply_column_ratios()  # 14.0: kolumny zachowują proporcje
        QTimer.singleShot(0, self.relayout_items)
        self.auto_collapse_side()
        if hasattr(self, "side_tabs") and self.side_tabs.currentIndex() == 0:
            QTimer.singleShot(0, self.refresh_side_panel)
        self.queue_visible_thumbnails()
        QTimer.singleShot(0, self.sync_bottom_bar)

    def queue_visible_thumbnails(self):
        if self.pending_thumbnails and not self.thumbnail_timer.isActive():
            self.thumbnail_timer.start()

    def load_visible_thumbnail(self):
        if self.thumbnail_job is not None:
            thumb, outcome = self.thumbnail_job
            try:
                image = outcome.get_nowait()
            except Empty:
                return
            self.thumbnail_job = None
            if isValid(thumb) and image is not None and not image.isNull():
                thumb.setText("")
                thumb.setIcon(QIcon(QPixmap.fromImage(image)))
                thumb.setIconSize(QSize(76, 56))
        if not self.pending_thumbnails:
            self.thumbnail_timer.stop()
            return
        if not self.isVisible():
            self.thumbnail_timer.stop()
            return
        viewport = self.scroll.viewport()
        for thumb, path in self.pending_thumbnails.items():
            if thumb.rect().translated(thumb.mapTo(viewport, QPoint())).intersects(viewport.rect()):
                self.pending_thumbnails.pop(thumb)
                outcome = Queue(maxsize=1)
                try:
                    Thread(target=read_thumbnail, args=(path, outcome), daemon=True).start()
                except RuntimeError:
                    return
                self.thumbnail_job = (thumb, outcome)
                return
        self.thumbnail_timer.stop()

    def open_lightbox(self, index):
        photos = self.group.members
        viewer = QDialog(self)
        screen = self.screen().availableGeometry().size()
        viewer.resize(int(screen.width()*.6), int(screen.height()*.8))
        body = QVBoxLayout(viewer)
        image = QLabel()
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(image)
        body.addWidget(scroll,1)
        controls = QHBoxLayout()
        body.addLayout(controls)
        pos, zoom = index, False

        def show(delta=0):
            nonlocal pos
            pos = (pos+delta)%len(photos)
            viewer.setWindowTitle(photos[pos].name)
            size = QSize(int(screen.width()*.86),int(screen.height()*.81))
            pixmap = self.load_pixmap(photos[pos],size*2 if zoom else size)
            image.setPixmap(pixmap)
            image.setMinimumSize(pixmap.size() if not pixmap.isNull() else QSize())
            if not zoom and not pixmap.isNull() and not viewer.isMaximized():
                # 12.0: okno tylko tak duże jak zdjęcie (plus przyciski) — nie zasłania pulpitu.
                frame = 2 * scroll.frameWidth() + body.contentsMargins().left() + body.contentsMargins().right()
                extra = (controls.sizeHint().height() + body.spacing() + body.contentsMargins().top()
                         + body.contentsMargins().bottom() + 2 * scroll.frameWidth())
                width = max(controls.sizeHint().width() + 24, pixmap.width() + frame + 4)
                viewer.resize(min(width, int(screen.width() * .96)), min(pixmap.height() + extra + 4,
                                                                         int(screen.height() * .94)))

        def set_zoom(value):
            nonlocal zoom
            zoom = value
            show()

        class WheelZoom(QWidget):
            def eventFilter(self, obj, event):
                if event.type() == QEvent.Type.Wheel:
                    set_zoom(event.angleDelta().y() > 0)
                    return True
                return False
        zoom_filter = WheelZoom(viewer)
        scroll.viewport().installEventFilter(zoom_filter)
        image.installEventFilter(zoom_filter)

        button(controls,"← Poprzednie",lambda:show(-1))
        button(controls,"Następne →",lambda:show(1))
        button(controls,"Powiększ / dopasuj",lambda:set_zoom(not zoom))
        button(controls,"Zamknij",viewer.reject)
        QShortcut(QKeySequence(Qt.Key.Key_Left),viewer,activated=lambda:show(-1))
        QShortcut(QKeySequence(Qt.Key.Key_Right),viewer,activated=lambda:show(1))
        image.mousePressEvent = lambda event: viewer.reject() if not image.pixmap().isNull() and (
            abs(event.position().x()-image.width()/2) > image.pixmap().width()/2 or
            abs(event.position().y()-image.height()/2) > image.pixmap().height()/2) else None
        show()
        viewer.exec()
