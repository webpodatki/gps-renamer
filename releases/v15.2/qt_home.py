# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""14.0: elementy nowego ekranu głównego — cienkie ikony, kafelki Zdjęcia | Trasy | Lista budynków
i okno „Ustawienia nazwy i wyszukiwania” z zakładkami Nazwa | Wyszukiwanie | Trasy."""
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QRadioButton, QScrollArea,
    QSizePolicy, QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget, QWidgetAction,
)

from app_core import NAME_TEMPLATES, NameModel, STATE_COLORS

ACCENT = "#1f4f82"

HOME_STYLE = """
QWidget#home { background: #f4f5f6; }
QFrame#homeHeader, QFrame#tile, QFrame#runPanel, QFrame#detailsBar, QFrame#recentPanel {
    background: white; border: 1px solid #dde1e5; border-radius: 6px; }
QFrame#homeHeader QLabel, QFrame#tile QLabel, QFrame#runPanel QLabel, QFrame#detailsBar QLabel, QFrame#recentPanel QLabel {
    background: transparent; border: none; }
QLabel#brand { font-size: 13pt; font-weight: 600; color: #1d2733; }
QLabel#brandVersion { font-size: 11pt; color: #57606a; }
QLabel#brandSub { color: #8a939c; padding-left: 10px; }
QWidget#recentRow { background: transparent; border-top: 1px solid #eef0f2; }
QLabel#recentName { font-weight: 600; color: #1d2733; }
QLabel#recentMeta { color: #6a737c; font-size: 8.5pt; }
QLabel#tileTitle { font-size: 11pt; font-weight: 600; color: #1d2733; }
QLabel#tileInfo { color: #3a4450; }
QLabel#example { color: #1d2733; }
QLabel#paramBar { color: #6a737c; }
QLabel#hint { color: #6a737c; }
QLabel#bigNumber { font-size: 15pt; font-weight: 600; color: #1d2733; }
QLabel#bigCaption { color: #6a737c; font-size: 8pt; }
QLabel#stage { color: #1d2733; font-weight: 600; }
QWidget#progressPanel, QWidget#progressPanel QLabel { background: transparent; }
QFrame#runPanel[statusTone="running"] { border-color: #e3c867; }
QFrame#runPanel[statusTone="done"] { border-color: #9fd3ac; }
QFrame#runPanel[statusTone="partial"] { border-color: #e9b97a; }
QFrame#runPanel[statusTone="error"] { border-color: #e5a3a8; }
QPushButton#runButton { font-size: 12pt; font-weight: 600; padding: 9px 30px; color: white;
    background: #2f6db5; border: 1px solid #2a62a3; border-radius: 4px; }
QPushButton#runButton:hover { background: #2a62a3; }
QPushButton#runButton:disabled { background: #c9d3dd; border-color: #c9d3dd; color: #f4f6f8; }
QPushButton#reviewButton { font-size: 10.5pt; font-weight: 600; padding: 7px 26px; color: #0b3d91;
    background: #e8f1fd; border: 1px solid #1f6feb; border-radius: 4px; }
QPushButton#reviewButton:hover { background: #d8e8fc; }
QToolButton#detach { border: none; color: #8a939c; font-size: 12pt; padding: 0 4px; background: transparent; }
QToolButton#detach:hover { color: #a12028; }
QPushButton#linkButton { border: none; background: transparent; color: #1f5fa8; padding: 0 2px; }
QPushButton#linkButton:hover { text-decoration: underline; }
QPushButton#detailsToggle { border: none; background: transparent; text-align: left; font-weight: 600;
    color: #1d2733; padding: 2px 0; }
QPushButton#footerLink { border: none; background: transparent; color: #3a4450; padding: 2px 6px; }
QPushButton#footerLink:hover { color: #0b3d91; text-decoration: underline; }
QPushButton#footerDanger { border: none; background: transparent; color: #a12028; padding: 2px 6px; }
QPushButton#footerDanger:hover { text-decoration: underline; }
QPushButton#footerLink:disabled, QPushButton#footerDanger:disabled { color: #b5bcc3; }
"""


def line_icon(kind, color=ACCENT, size=40):
    """Cienkie ikony rysowane w programie (bez plików graficznych i logo firm)."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), size / 16)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    s = size / 40
    if kind == "photo":
        p.drawRoundedRect(QRectF(6 * s, 12 * s, 28 * s, 20 * s), 3 * s, 3 * s)
        p.drawEllipse(QPointF(20 * s, 22 * s), 5.5 * s, 5.5 * s)
        p.drawLine(QPointF(14 * s, 12 * s), QPointF(16 * s, 8 * s))
        p.drawLine(QPointF(16 * s, 8 * s), QPointF(24 * s, 8 * s))
        p.drawLine(QPointF(24 * s, 8 * s), QPointF(26 * s, 12 * s))
    elif kind == "route":
        path = QPainterPath(QPointF(7 * s, 33 * s))
        path.cubicTo(QPointF(14 * s, 30 * s), QPointF(12 * s, 18 * s), QPointF(20 * s, 20 * s))
        path.cubicTo(QPointF(27 * s, 22 * s), QPointF(26 * s, 11 * s), QPointF(33 * s, 8 * s))
        p.drawPath(path)
        p.drawEllipse(QPointF(7 * s, 33 * s), 2 * s, 2 * s)
        p.drawEllipse(QPointF(33 * s, 8 * s), 2 * s, 2 * s)
    elif kind == "building":
        p.drawPolyline([QPointF(6 * s, 18 * s), QPointF(20 * s, 7 * s), QPointF(34 * s, 18 * s)])
        p.drawLine(QPointF(10 * s, 15 * s), QPointF(10 * s, 33 * s))
        p.drawLine(QPointF(30 * s, 15 * s), QPointF(30 * s, 33 * s))
        p.drawLine(QPointF(7 * s, 33 * s), QPointF(33 * s, 33 * s))
        p.drawRect(QRectF(17 * s, 23 * s, 6 * s, 10 * s))
    elif kind == "gear":
        p.drawEllipse(QPointF(20 * s, 20 * s), 5 * s, 5 * s)
        import math
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(20 * s + 9 * s * math.cos(a), 20 * s + 9 * s * math.sin(a)),
                       QPointF(20 * s + 13 * s * math.cos(a), 20 * s + 13 * s * math.sin(a)))
        p.drawEllipse(QPointF(20 * s, 20 * s), 9 * s, 9 * s)
    elif kind == "play":
        p.setBrush(QColor(color))
        p.drawPolygon([QPointF(14 * s, 10 * s), QPointF(30 * s, 20 * s), QPointF(14 * s, 30 * s)])
    p.end()
    return QIcon(pix)


class Tile(QFrame):
    """Kafelek ekranu głównego: ikona i tytuł, dwa wiersze opisu, opcjonalna lista wyboru,
    dwa równe przyciski na dole i × (odłącz) w rogu."""

    def __init__(self, icon, title, parent=None):
        super().__init__(parent)
        self.setObjectName("tile")
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 12, 16, 14)
        column.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        mark = QLabel()
        mark.setPixmap(line_icon(icon).pixmap(22, 22))
        head.addWidget(mark)
        self.title = QLabel(title)
        self.title.setObjectName("tileTitle")
        head.addWidget(self.title, 1)
        self.detach = QToolButton()
        self.detach.setObjectName("detach")
        self.detach.setText("×")
        self.detach.hide()
        head.addWidget(self.detach)
        column.addLayout(head)
        self.info = QLabel()
        self.info.setObjectName("tileInfo")
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.RichText)
        self.info.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.info.setMinimumHeight(self.info.fontMetrics().lineSpacing() * 3)
        column.addWidget(self.info)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.combo.setMinimumContentsLength(10)
        self.combo.hide()
        column.addWidget(self.combo)
        column.addStretch(1)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(8)
        column.addLayout(self.buttons)

    def add_button(self, text, callback):
        control = QPushButton(text)
        control.clicked.connect(callback)
        control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.buttons.addWidget(control, 1)
        return control

    def set_info(self, main, sub=""):
        text = f"<span>{main}</span>"
        if sub:
            text += f"<br><span style='color:#6a737c'>{sub}</span>"
        self.info.setText(text)


class RecentPanel(QFrame):
    """14.0: „Ostatnie prace” — do 10 folderów (widać tyle, ile zmieści ekran, co najmniej 3); „Kontynuuj” wczytuje folder, listę, trasy i ustawienia,
    uruchamia analizę i otwiera okno Sprawdź tam, gdzie skończono."""
    continue_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("recentPanel")
        column = QVBoxLayout(self)
        column.setContentsMargins(16, 7, 16, 7)
        column.setSpacing(2)
        head = QHBoxLayout()
        title = QLabel("Ostatnie prace")
        title.setObjectName("tileTitle")
        head.addWidget(title)
        head.addStretch()
        hint = QLabel("Kontynuuj — program wczyta wszystko i otworzy okno Sprawdź tam, gdzie praca została przerwana")
        hint.setObjectName("recentMeta")
        head.addWidget(hint)
        column.addLayout(head)
        # Wiersze w przewijanym obszarze: panel bierze tylko wolne miejsce pod „Szczegółami”
        # i nigdy nie ściska panelu analizy (Full HD 150%).
        holder = QWidget()
        holder.setObjectName("recentHolder")
        holder.setStyleSheet("QWidget#recentHolder { background: transparent; }")
        self.rows = QVBoxLayout(holder)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(0)
        self.rows.addStretch(1)
        self.scroll = QScrollArea()
        self.scroll.setWidget(holder)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: transparent; }")
        self.scroll.viewport().setStyleSheet("background: transparent;")
        column.addWidget(self.scroll, 1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.hide()

    def sizeHint(self):
        hint = super().sizeHint()
        hint.setHeight(getattr(self, "_desired", hint.height()))
        return hint

    VISIBLE_ROWS = 3  # Rafał 2026-12-13: co najmniej 3 pozycje bez paska przewijania

    def minimumSizeHint(self):
        hint = super().minimumSizeHint()
        hint.setHeight(getattr(self, "_minimum", 0))
        return hint

    def set_items(self, items, current="", busy=False):
        while self.rows.count() > 1:  # ostatni element to rozpychacz
            widget = self.rows.takeAt(0).widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        for item in items:
            folder = str(item.get("folder", ""))
            row = QWidget()
            row.setObjectName("recentRow")
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 2, 0, 2)
            line.setSpacing(12)
            name = QLabel(folder.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1] or folder)
            name.setObjectName("recentName")
            name.setToolTip(folder)
            name.setMinimumWidth(160)
            line.addWidget(name)
            meta = []
            if item.get("saved_at"):
                meta.append(str(item["saved_at"]).replace("T", " "))
            if item.get("photos") not in (None, "", "—"):
                meta.append(f"{item['photos']} zdj.")
            if item.get("renamed") not in (None, "", "—") and item.get("photos") not in (None, "", "—"):
                meta.append(f"zapisane {item['renamed']} z {item['photos']}")
            if item.get("list"):
                meta.append(f"lista: {item['list']}")
            info = QLabel(" · ".join(meta))
            info.setObjectName("recentMeta")
            info.setToolTip(folder)
            line.addWidget(info, 1)
            is_current = folder.casefold() == str(current).casefold()
            control = QPushButton("Kontynuuj" + (" (bieżąca)" if is_current else ""))
            control.setMinimumWidth(150)
            control.setFixedHeight(26)
            control.setStyleSheet("padding: 0 10px;")
            control.setEnabled(not busy)
            control.setToolTip(f"Wczytaj ponownie: {folder}")
            control.clicked.connect(lambda _checked=False, value=folder: self.continue_requested.emit(value))
            line.addWidget(control)
            self.rows.insertWidget(self.rows.count() - 1, row)
        margins = self.layout().contentsMargins()
        head = self.layout().itemAt(0).sizeHint().height()
        heights = [self.rows.itemAt(i).widget().sizeHint().height() for i in range(self.rows.count() - 1)]
        frame = margins.top() + head + self.layout().spacing() + margins.bottom() + 3
        self._desired = frame + sum(heights)
        self._minimum = frame + sum(heights[:self.VISIBLE_ROWS])
        self.setVisible(bool(items))
        self.updateGeometry()


def _hint(text):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: #6a737c;")
    return label


class SettingsDialog(QDialog):
    """Okno „Ustawienia nazwy i wyszukiwania”. Zmiany obowiązują od następnej analizy."""
    online_requested = Signal()

    def __init__(self, parent, model, radius, radius_options, online, track_folder, country_name="Polska",
                 qgis_epsg="2180"):
        super().__init__(parent)
        self.setWindowTitle("Ustawienia nazwy i wyszukiwania")
        self.setMinimumWidth(620)
        self.model = NameModel(**{k: getattr(model, k) for k in ("order", "country", "camera", "fid", "note",
                                                                 "auto_review")})
        self.radius = radius
        self.online = online
        self.track_folder = track_folder
        self.country_name = country_name
        self.qgis_epsg = str(qgis_epsg or "2180")
        outer = QVBoxLayout(self)
        tabs = QTabWidget()
        outer.addWidget(tabs)

        # --- Nazwa
        page = QWidget()
        col = QVBoxLayout(page)
        col.setSpacing(8)
        # 15.0: gotowe szablony nazw — wybór ustawia kolejność i pola; zmiana ręczna = „Własny”.
        template_row = QHBoxLayout()
        template_row.addWidget(QLabel("<b>Szablon</b>"))
        self.template_box = QComboBox()
        self.template_box.addItems([*NAME_TEMPLATES, "Własny"])
        self.template_box.currentTextChanged.connect(self._template_chosen)
        template_row.addWidget(self.template_box, 1)
        col.addLayout(template_row)
        col.addWidget(QLabel("<b>Kolejność</b>"))
        order_row = QHBoxLayout()
        self.place_first = QRadioButton("Od miejsca")
        self.date_first = QRadioButton("Od daty")
        self.fid_first = QRadioButton("Od fid obiektu")
        group = QButtonGroup(self)
        for control in (self.place_first, self.date_first, self.fid_first):
            group.addButton(control)
            order_row.addWidget(control)
            control.toggled.connect(self._changed)
        order_row.addStretch()
        col.addLayout(order_row)
        col.addWidget(QLabel("<b>Dodatkowe pola w nazwie</b>"))
        fields_row = QHBoxLayout()
        self.country = QCheckBox("Kraj")
        self.camera = QCheckBox("Aparat")
        self.fid = QCheckBox("fid budynku")
        self.note = QCheckBox("Notatka")
        for control in (self.country, self.camera, self.fid, self.note):
            fields_row.addWidget(control)
            control.toggled.connect(self._changed)
        fields_row.addStretch()
        col.addLayout(fields_row)
        col.addWidget(_hint("Kraj: wyłączony — kraj pojawia się tylko przy zdjęciach spoza Polski. "
                            "fid dopisywany tylko, gdy adres pochodzi z listy budynków. "
                            "Notatka: włączona — każda notatka trafia do nazwy (skracana do 40 znaków); "
                            "wyłączona — tylko notatki z zaznaczonym „do nazwy pliku”."))
        col.addWidget(QLabel("<b>Podgląd</b>"))
        self.preview = QLabel()
        self.preview.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.preview.setStyleSheet("background: #eaf2fb; border: 1px solid #b9d3ee; border-radius: 4px; padding: 6px 9px;")
        self.preview.setWordWrap(True)
        col.addWidget(self.preview)
        self.auto_review = QCheckBox("Po analizie sam otwórz „Sprawdź i zmień nazwy”")
        col.addWidget(self.auto_review)
        col.addStretch()
        defaults = QPushButton("Przywróć domyślne")
        defaults.clicked.connect(self._defaults)
        row = QHBoxLayout()
        row.addWidget(defaults)
        row.addStretch()
        col.addLayout(row)
        tabs.addTab(page, "Nazwa")

        # --- Wyszukiwanie
        page = QWidget()
        col = QVBoxLayout(page)
        col.addWidget(QLabel("<b>Promień szukania adresu wokół zdjęcia</b>"))
        radius_row = QHBoxLayout()
        radius_row.setSpacing(4)
        self.radius_buttons = {}
        for value in radius_options:
            control = QPushButton(f"{value} m")
            control.setCheckable(True)
            control.clicked.connect(lambda _c=False, v=value: self._set_radius(v))
            control.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            radius_row.addWidget(control, 1)
            self.radius_buttons[value] = control
        radius_row.addSpacing(16)
        self.online_box = QCheckBox("Geokodowanie online")
        radius_row.addWidget(self.online_box)
        col.addLayout(radius_row)
        col.addWidget(_hint("Najpierw lista budynków (z fid), potem lokalna baza PRG — bez internetu. "
                            "Geokodowanie online (Nominatim, Overpass) wysyła tylko współrzędne, nie zdjęcia."))
        col.addStretch()
        tabs.addTab(page, "Wyszukiwanie")

        # --- Trasy
        page = QWidget()
        col = QVBoxLayout(page)
        col.addWidget(QLabel("<b>Folder z trasami</b>"))
        folder_row = QHBoxLayout()
        self.folder_label = QLabel()
        self.folder_label.setWordWrap(True)
        folder_row.addWidget(self.folder_label, 1)
        choose = QPushButton("Wybierz folder…")
        choose.clicked.connect(self._choose_folder)
        folder_row.addWidget(choose)
        self.clear_folder = QPushButton("Odłącz")
        self.clear_folder.clicked.connect(self._clear_folder)
        folder_row.addWidget(self.clear_folder)
        col.addLayout(folder_row)
        col.addWidget(_hint("Program sam weźmie z folderu pliki GPX i FIT z dni, w których zrobiono zdjęcia "
                            "(np. eksport ze Stravy, Garmin Connect, zegarka)."))
        col.addSpacing(10)
        col.addWidget(QLabel("<b>Strava</b>"))
        col.addWidget(_hint("Bezpośrednie pobieranie tras ze Stravy pojawi się w jednej z kolejnych wersji (wymaga własnej "
                            "aplikacji API w Stravie, a to — płatnej subskrypcji). Dziś: na stronie Stravy "
                            "otwórz trening › ⋯ › „Eksportuj GPX” i zapisz plik w folderze z trasami."))
        col.addStretch()
        tabs.addTab(page, "Trasy")

        # --- QGIS (15.2): układ współrzędnych pliku GeoPackage
        page = QWidget()
        col = QVBoxLayout(page)
        col.setSpacing(8)
        col.addWidget(QLabel("<b>Układ współrzędnych pliku dla QGIS (GeoPackage)</b>"))
        col.addWidget(_hint("Dotyczy warstw „zdjecia”, „obiekty” i „trasy”. Plik odświeża się przy każdej zmianie nazw."))
        self.epsg_group = QButtonGroup(self)
        self.epsg_2180 = QRadioButton("EPSG:2180 — PL-1992 (jeden układ na całą Polskę; Geoportal, BDL)")
        self.epsg_2000 = QRadioButton("EPSG:2176–2179 — PL-2000 (mapa zasadnicza, ewidencja gruntów)")
        self.epsg_other = QRadioButton("Inny kod EPSG:")
        for control in (self.epsg_2180, self.epsg_2000):
            self.epsg_group.addButton(control)
            col.addWidget(control)
        zone_row = QHBoxLayout()
        zone_row.setContentsMargins(24, 0, 0, 0)
        self.zone_box = QComboBox()
        self.zone_box.addItem("Strefa automatycznie wg położenia zdjęć", "2000")
        for code, (zone, meridian) in ((2176, (5, 15)), (2177, (6, 18)), (2178, (7, 21)), (2179, (8, 24))):
            self.zone_box.addItem(f"EPSG:{code} · strefa {zone} · {meridian}°E", str(code))
        zone_row.addWidget(self.zone_box, 1)
        col.addLayout(zone_row)
        other_row = QHBoxLayout()
        self.epsg_group.addButton(self.epsg_other)
        other_row.addWidget(self.epsg_other)
        self.epsg_edit = QLineEdit()
        self.epsg_edit.setPlaceholderText("np. 4326")
        self.epsg_edit.setMaximumWidth(110)
        other_row.addWidget(self.epsg_edit)
        self.epsg_name = QLabel()
        self.epsg_name.setStyleSheet("color: #6a737c;")
        other_row.addWidget(self.epsg_name, 1)
        col.addLayout(other_row)
        col.addWidget(_hint("Strefy PL-2000: 5 (do 16,5°E), 6 (16,5–19,5°), 7 (19,5–22,5°), 8 (od 22,5°). "
                            "Przy wyborze automatycznym, gdy zdjęcia leżą w dwóch strefach, program bierze strefę "
                            "większości zdjęć i pisze o tym w dzienniku. Układ jest zapisany w pliku — QGIS rozpozna go sam."))
        col.addStretch()
        self.epsg_edit.textChanged.connect(self._epsg_typed)
        self.zone_box.activated.connect(lambda _i: self.epsg_2000.setChecked(True))
        tabs.addTab(page, "QGIS")

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Anuluj")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Zapisz")
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self.accept)
        for control in (cancel, save):
            control.setMinimumWidth(110)
            buttons.addWidget(control)
        outer.addLayout(buttons)
        self._load()

    def _load(self):
        m = NameModel(**{k: getattr(self.model, k) for k in ("order", "country", "camera", "fid", "note",
                                                             "auto_review")})
        self._loading = True
        {"date_place": self.date_first, "fid_place": self.fid_first}.get(m.order, self.place_first).setChecked(True)
        for name in ("country", "camera", "fid", "note"):
            getattr(self, name).setChecked(getattr(m, name))
        self.auto_review.setChecked(m.auto_review)
        self.online_box.setChecked(self.online)
        self._set_radius(self.radius)
        self._show_folder()
        self._load_epsg()
        self._loading = False
        self._changed()

    def _defaults(self):
        auto = self.auto_review.isChecked()
        self.model = NameModel(auto_review=auto)
        self._load()

    def _changed(self, *_):
        if getattr(self, "_loading", False):
            return
        m = self.model
        m.order = ("date_place" if self.date_first.isChecked() else
                   "fid_place" if self.fid_first.isChecked() else "place_date")
        for name in ("country", "camera", "fid", "note"):
            setattr(m, name, getattr(self, name).isChecked())
        self.preview.setText(m.example())
        with QSignalBlocker(self.template_box):
            self.template_box.setCurrentText(m.template())

    def _template_chosen(self, name):
        if getattr(self, "_loading", False) or name not in NAME_TEMPLATES:
            return
        self.model.apply_template(name)
        self._load()

    def _set_radius(self, value):
        self.radius = value
        for radius, control in self.radius_buttons.items():
            control.setChecked(radius == value)
            control.setObjectName("primary" if radius == value else "")
            control.style().unpolish(control)
            control.style().polish(control)

    def _load_epsg(self):
        code = self.qgis_epsg
        index = self.zone_box.findData(code)
        if code == "2180":
            self.epsg_2180.setChecked(True)
        elif index >= 0:
            self.epsg_2000.setChecked(True)
            self.zone_box.setCurrentIndex(index)
        else:
            self.epsg_other.setChecked(True)
            self.epsg_edit.setText(code)

    def _epsg_typed(self, text):
        if text.strip():
            self.epsg_other.setChecked(True)
        from geopackage import check_epsg
        name = check_epsg(text) if text.strip() else ""
        self.epsg_name.setText(name if name or not text.strip() else "nieznany kod")
        self.epsg_name.setStyleSheet("color: #6a737c;" if name or not text.strip() else "color: #cf222e;")

    def epsg_value(self):
        """15.2: "2180", "2000" (strefa automatycznie), "2176"…"2179" albo inny kod EPSG."""
        if self.epsg_2000.isChecked():
            return self.zone_box.currentData()
        if self.epsg_other.isChecked():
            from geopackage import check_epsg
            text = self.epsg_edit.text().strip().upper().replace("EPSG:", "")
            if text.isdigit() and check_epsg(text):
                return text
        return "2180"

    def _show_folder(self):
        self.folder_label.setText(self.track_folder or "nie wybrano")
        self.clear_folder.setEnabled(bool(self.track_folder))

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Wybierz folder z trasami GPX / FIT", self.track_folder or "")
        if folder:
            self.track_folder = folder
            self._show_folder()

    def _clear_folder(self):
        self.track_folder = ""
        self._show_folder()

    def values(self):
        self._changed()
        self.model.auto_review = self.auto_review.isChecked()
        return {"model": self.model, "radius": self.radius, "online": self.online_box.isChecked(),
                "track_folder": self.track_folder, "qgis_epsg": self.epsg_value()}


def state_dot(kind, size=10):
    """Mała kropka stanu (do legend) w kolorach wspólnej palety."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    color = QColor(STATE_COLORS[kind])
    if kind == "none":
        p.setPen(QPen(color, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
    p.drawEllipse(QRectF(1, 1, size - 2, size - 2))
    p.end()
    return pix


def ask_online(parent):
    """Świadoma zgoda na wysyłanie współrzędnych do usług zewnętrznych."""
    return QMessageBox.question(
        parent, "Geokodowanie online — przekazywanie lokalizacji",
        "Po włączeniu tej opcji program będzie wysyłał współrzędne GPS zdjęć do usług Nominatim i Overpass "
        "w celu ustalenia adresów. Usługi te są zewnętrzne i podlegają własnym zasadom prywatności. "
        "Pliki zdjęć nie są wysyłane. Czy włączyć geokodowanie online?",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
    ) == QMessageBox.StandardButton.Yes


class ReorderDialog(QDialog):
    """15.1: okno „Zmień kolejność w nazwach” — przestawia pola w nazwach nadanych już przez program
    (bez ponownej analizy). Logikę zmiany nazw (dziennik, cofanie, Excel, QGIS) podaje program główny:
    apply(folder, pary) → tekst, undo(folder) → tekst, undo_count(folder) → liczba."""

    def __init__(self, parent, folder, order, *, apply, undo, undo_count, choose_folder):
        super().__init__(parent)
        from name_order import ORDER_TITLES
        self.setWindowTitle("Zmień kolejność w nazwach")
        self.resize(1100, 640)
        self.folder, self._apply, self._undo, self._undo_count = folder, apply, undo, undo_count
        self._choose_folder, self.pairs = choose_folder, []
        self.setStyleSheet(
            "QPushButton:checked { background: #e6eef6; border: 1px solid #2f5d8a; color: #1f4870;"
            " font-weight: 600; }"
            "QPushButton#primary { background: #2f5d8a; border: 1px solid #2f5d8a; color: white; font-weight: 600;"
            " padding: 6px 18px; } QPushButton#primary:hover { background: #2a62a3; }"
            "QPushButton#primary:disabled { background: #c9d3dd; border-color: #c9d3dd; }"
            "QHeaderView::section { background: #f2f4f6; padding: 5px 8px; border: none;"
            " border-bottom: 1px solid #d1d4d7; font-weight: 600; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.setSpacing(10)

        row = QHBoxLayout()
        caption = QLabel("Folder")
        caption.setFixedWidth(120)
        row.addWidget(caption)
        self.folder_label = QLabel()
        self.folder_label.setStyleSheet("border: 1px solid #c3c7cb; border-radius: 3px; padding: 5px 8px;"
                                        "background: #fafafa;")
        self.folder_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(self.folder_label, 1)
        pick = QPushButton("Wybierz folder…")
        pick.clicked.connect(self._pick)
        row.addWidget(pick)
        layout.addLayout(row)

        row = QHBoxLayout()
        caption = QLabel("Nowa kolejność")
        caption.setFixedWidth(120)
        row.addWidget(caption)
        self.orders = QButtonGroup(self)
        for key, title in ORDER_TITLES.items():
            control = QPushButton(title)
            control.setCheckable(True)
            control.setMinimumWidth(170)
            control.setProperty("order", key)
            control.setChecked(key == order)
            self.orders.addButton(control)
            row.addWidget(control)
        self.orders.setExclusive(True)
        if self.orders.checkedButton() is None:
            self.orders.buttons()[1].setChecked(True)
        self.orders.buttonClicked.connect(lambda _button: self.refresh())
        row.addStretch(1)
        layout.addLayout(row)

        self.example = QLabel()
        self.example.setObjectName("example")
        self.example.setContentsMargins(130, 0, 0, 0)
        self.example.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.example)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setStyleSheet("background: #eef4fa; border: 1px solid #c9d9ea; border-radius: 3px;"
                                "padding: 7px 10px; color: #294d70;")
        layout.addWidget(self.info)

        from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Obecna nazwa", "Nowa nazwa"])
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setWordWrap(False)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.table, 1)

        foot = QHBoxLayout()
        self.status = QLabel("Zmianę można cofnąć przyciskiem „Cofnij ostatnie”.")
        self.status.setObjectName("hint")
        foot.addWidget(self.status, 1)
        close = QPushButton("Zamknij")
        close.clicked.connect(self.reject)
        foot.addWidget(close)
        self.undo_btn = QPushButton("Cofnij ostatnie")
        self.undo_btn.clicked.connect(self._do_undo)
        foot.addWidget(self.undo_btn)
        self.apply_btn = QPushButton()
        self.apply_btn.setObjectName("primary")
        self.apply_btn.clicked.connect(self._do_apply)
        foot.addWidget(self.apply_btn)
        layout.addLayout(foot)
        self.refresh()

    def order(self):
        checked = self.orders.checkedButton()
        return checked.property("order") if checked is not None else "date_place"

    def _pick(self):
        chosen = self._choose_folder(self, self.folder)
        if chosen:
            self.folder = chosen
            self.refresh()

    def refresh(self):
        from PySide6.QtWidgets import QTableWidgetItem
        from name_order import plan
        self.folder_label.setText(str(self.folder or "— wybierz folder ze zdjęciami —"))
        rows = []
        if self.folder:
            try:
                rows = plan(self.folder, self.order())
            except OSError as exc:
                self.info.setText(f"Nie można odczytać folderu: {exc}")
        self.pairs = [(old, new) for old, new, _ in rows if new]
        foreign = sum(1 for _, new, why in rows if why == "nazwa nie pochodzi z GPS Renamera")
        same = len(rows) - len(self.pairs) - foreign
        if self.folder and rows:
            self.info.setText(f"Zdjęcia z nazwą nadaną przez GPS Renamer: {len(rows) - foreign} · do zmiany: "
                              f"{len(self.pairs)} · bez zmian: {same} · inne pliki (pominięte): {foreign}. "
                              "Program nie pobiera niczego ponownie — przestawia tylko części nazwy. "
                              "Excel listy i plik QGIS dostaną nowe nazwy.")
        elif self.folder:
            self.info.setText("W tym folderze nie ma zdjęć JPG.")
        else:
            self.info.setText("Wybierz folder ze zdjęciami, którym GPS Renamer zmienił już nazwy.")
        shown = self.pairs or [(old, "") for old, _, _ in rows]
        self.example.setText(f"Przykład: <b>{shown[0][1]}</b>" if self.pairs else "")
        self.table.setRowCount(len(rows))
        for index, (old, new, why) in enumerate(sorted(rows, key=lambda r: (not r[1], r[0].casefold()))):
            first = QTableWidgetItem(old)
            first.setToolTip(old)
            first.setForeground(QColor("#6b737a"))
            second = QTableWidgetItem(new or f"— {why}")
            second.setToolTip(new)
            if not new:
                second.setForeground(QColor("#9aa1a7"))
            self.table.setItem(index, 0, first)
            self.table.setItem(index, 1, second)
        self.apply_btn.setText(f"Zmień kolejność · {len(self.pairs)}")
        self.apply_btn.setEnabled(bool(self.pairs))
        count = self._undo_count(self.folder) if self.folder else 0
        self.undo_btn.setEnabled(count > 0)
        self.undo_btn.setText(f"Cofnij ostatnie · {count}" if count else "Cofnij ostatnie")

    def _do_apply(self):
        try:
            self.status.setText(self._apply(self.folder, list(self.pairs)))
        except Exception as exc:
            QMessageBox.warning(self, "Zmień kolejność w nazwach", str(exc))
        self.refresh()

    def _do_undo(self):
        if QMessageBox.question(self, "Cofnij ostatnie",
                                "Cofnąć ostatnią zmianę nazw w tym folderze?") != QMessageBox.StandardButton.Yes:
            return
        try:
            self.status.setText(self._undo(self.folder))
        except Exception as exc:
            QMessageBox.warning(self, "Cofnij ostatnie", str(exc))
        self.refresh()


# --------------------------------------------------------------------------- 15.2: Wybierz trasy do wczytania
def _swatch(color, dash=False, width=30, height=12):
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 4)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    if dash:
        pen.setStyle(Qt.PenStyle.DashLine)
    painter.setPen(pen)
    painter.drawLine(3, height // 2, width - 3, height // 2)
    painter.end()
    return QIcon(pixmap)


class TracksDialog(QDialog):
    """15.2: okno „Wybierz trasy do wczytania” — kolekcje tras (folder albo zestaw plików), lista tras
    z ✔ (domyślnie tylko z dni zdjęć) i kolor śladu każdej trasy (paleta, ciągła / przerywana)."""
    MAX_DETAILS = 60  # dystans liczymy tylko dla tylu widocznych tras (pełny odczyt pliku)

    def __init__(self, parent, collections, current, selected, styles, photo_days, auto):
        super().__init__(parent)
        from gpx_track import TRACK_PALETTE
        self.palette = TRACK_PALETTE
        self.setWindowTitle("Wybierz trasy do wczytania")
        self.setMinimumSize(860, 520)
        self.collections = [dict(item, files=list(item.get("files") or [])) for item in collections]
        self.selected = {str(path) for path in selected}
        self.styles = {key: dict(value) for key, value in (styles or {}).items()}
        self.photo_days = set(photo_days or ())
        self._info = {}
        outer = QVBoxLayout(self)
        outer.setSpacing(8)
        outer.addWidget(QLabel("<b>Kolekcja tras</b>"))
        row = QHBoxLayout()
        self.combo = QComboBox()
        self.combo.setMinimumWidth(380)
        self.combo.activated.connect(lambda _i: self._fill())
        row.addWidget(self.combo, 1)
        for text, callback in (("+ Dodaj folder…", self._add_folder), ("Dodaj pliki…", self._add_files),
                               ("Usuń z listy", self._remove_collection)):
            control = QPushButton(text)
            control.clicked.connect(callback)
            row.addWidget(control)
        outer.addLayout(row)
        row = QHBoxLayout()
        self.days_only = QCheckBox("tylko z dni zdjęć")
        self.days_only.setChecked(bool(self.photo_days))
        self.days_only.setEnabled(bool(self.photo_days))
        if not self.photo_days:
            self.days_only.setToolTip("Dni zdjęć program zna po analizie zdjęć.")
        self.days_only.toggled.connect(lambda _on: self._fill())
        row.addWidget(self.days_only)
        row.addStretch(1)
        self.count_label = QLabel()
        row.addWidget(self.count_label)
        outer.addLayout(row)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["", "Data", "Nazwa", "Źródło", "Czas", "Dystans", "Kolor śladu"])
        self.table.verticalHeader().hide()
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for column in (0, 1, 3, 4, 5, 6):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemChanged.connect(self._checked)
        outer.addWidget(self.table, 1)
        outer.addWidget(_hint("Lista pamięta kolekcje (foldery i pojedyncze pliki) oraz kolory — przy następnym "
                              "uruchomieniu są te same. Kolory widać na mapie trasy (w oknie i w przeglądarce) "
                              "oraz w warstwie „trasy” pliku dla QGIS."))
        self.auto = QCheckBox("Przy każdej analizie dobieraj z tej kolekcji trasy z dni zdjęć (automatycznie)")
        self.auto.setChecked(bool(auto))
        self.auto.setToolTip("Jak dawny „Folder z trasami”: zaznaczenie na liście nie jest wtedy potrzebne.")
        outer.addWidget(self.auto)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = QPushButton("Anuluj")
        cancel.clicked.connect(self.reject)
        self.load_btn = QPushButton()
        self.load_btn.setObjectName("primary")
        self.load_btn.setDefault(True)
        self.load_btn.clicked.connect(self.accept)
        for control in (cancel, self.load_btn):
            control.setMinimumWidth(130)
            buttons.addWidget(control)
        outer.addLayout(buttons)
        self._fill_combo(current)
        self._fill()

    # ---------------------------------------------------------------- kolekcje
    def _files(self, collection):
        from gpx_track import track_files
        files = track_files(collection["folder"]) if collection.get("folder") else []
        known = {path.casefold() for path in files}
        return files + [path for path in collection.get("files", []) if path.casefold() not in known
                        and Path(path).is_file()]

    def _fill_combo(self, current=0):
        with QSignalBlocker(self.combo):
            self.combo.clear()
            for item in self.collections:
                where = f" ({item['folder']})" if item.get("folder") else ""
                self.combo.addItem(f"{item['name']}{where} · {len(self._files(item))} tras")
            self.combo.setCurrentIndex(min(max(0, current), len(self.collections) - 1))
        self.auto.setEnabled(bool(self.current() and self.current().get("folder")))

    def current(self):
        index = self.combo.currentIndex()
        return self.collections[index] if 0 <= index < len(self.collections) else None

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Dodaj folder z trasami (np. eksport ze Stravy)")
        if not folder:
            return
        folder = str(Path(folder))
        for index, item in enumerate(self.collections):
            if (item.get("folder") or "").casefold() == folder.casefold():
                self._fill_combo(index)
                return self._fill()
        self.collections.append({"name": Path(folder).name or folder, "folder": folder, "files": []})
        self._fill_combo(len(self.collections) - 1)
        self._fill()

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Dodaj pliki tras", "",
                                                "Trasa GPX, FIT, TCX (*.gpx *.fit *.tcx);;Wszystkie pliki (*)")
        if not paths:
            return
        target = self.current()
        if target is None:
            target = {"name": "Wczytane pliki", "folder": "", "files": []}
            self.collections.append(target)
        known = {path.casefold() for path in target["files"]}
        target["files"] += [str(Path(p)) for p in paths if str(Path(p)).casefold() not in known]
        self.selected.update(str(Path(p)) for p in paths)
        self._fill_combo(self.collections.index(target))
        self._fill()

    def _remove_collection(self):
        item = self.current()
        if item is None:
            return
        if QMessageBox.question(self, "Kolekcja tras", f"Usunąć z listy kolekcję „{item['name']}”?\n"
                                "Pliki na dysku zostają.") != QMessageBox.StandardButton.Yes:
            return
        self.collections.remove(item)
        self._fill_combo(0)
        self._fill()

    # ---------------------------------------------------------------- lista tras
    def _details(self, path, full):
        from gpx_track import Track, first_time, track_source
        key = str(path)
        info = self._info.get(key)
        if info is None:
            moment = first_time(path)
            local = moment.astimezone().replace(tzinfo=None) if moment else None
            info = self._info[key] = {"day": local.date() if local else None, "start": local,
                                      "source": track_source(path), "end": None, "km": None}
        if full and info["km"] is None:
            try:
                track = Track.from_file(path)
                info.update(start=track.points[0][0], end=track.points[-1][0], day=track.points[0][0].date(),
                            km=track.length_m() / 1000)
            except Exception:
                info["km"] = 0.0
        return info

    def _fill(self):
        from gpx_track import default_styles
        item = self.current()
        files = self._files(item) if item else []
        rows = [(path, self._details(path, False)) for path in files]
        if self.days_only.isChecked() and self.photo_days:
            rows = [(path, info) for path, info in rows if info["day"] in self.photo_days or path in self.selected]
        rows.sort(key=lambda r: (str(r[1]["start"] or ""), r[0]), reverse=True)
        self.styles.update({k: v for k, v in default_styles([p for p, _ in rows], self.styles).items()})
        full = len(rows) <= self.MAX_DETAILS
        with QSignalBlocker(self.table):
            self.table.setRowCount(len(rows))
            for index, (path, info) in enumerate(rows):
                info = self._details(path, full)
                check = QTableWidgetItem()
                check.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                check.setCheckState(Qt.CheckState.Checked if path in self.selected else Qt.CheckState.Unchecked)
                check.setData(Qt.ItemDataRole.UserRole, path)
                self.table.setItem(index, 0, check)
                start, end = info["start"], info["end"]
                span = f"{start:%H:%M}" + (f"–{end:%H:%M}" if end else "") if start else ""
                km = f"{info['km']:.1f} km".replace(".", ",") if info["km"] is not None else "—"
                values = [f"{info['day']:%Y-%m-%d}" if info["day"] else "", Path(path).stem, info["source"], span, km]
                for column, value in enumerate(values, 1):
                    cell = QTableWidgetItem(value)
                    cell.setToolTip(path)
                    if column == 5:
                        cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.table.setItem(index, column, cell)
                self.table.setCellWidget(index, 6, self._color_button(path))
        self._count()

    def _color_button(self, path):
        style = self.styles.get(path, {"color": "#2b2f36", "dash": False})
        button = QToolButton()
        button.setIcon(_swatch(style["color"], style.get("dash")))
        button.setIconSize(QPixmap(30, 12).size())
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setToolTip("Kolor śladu na mapie i w QGIS")
        menu = QMenu(button)
        grid = QWidget()
        layout = QGridLayout(grid)
        layout.setContentsMargins(8, 8, 8, 4)
        layout.setSpacing(6)
        for index, color in enumerate(self.palette):
            cell = QToolButton()
            cell.setFixedSize(24, 24)
            cell.setStyleSheet(f"QToolButton {{ background: {color}; border: 2px solid "
                               f"{'#1d2125' if color == style['color'] else 'white'}; border-radius: 3px; }}")
            cell.clicked.connect(lambda _c=False, c=color: (self._set_style(path, color=c), menu.close()))
            layout.addWidget(cell, index // 6, index % 6)
        action = QWidgetAction(menu)
        action.setDefaultWidget(grid)
        menu.addAction(action)
        dash = QAction("Linia przerywana", menu)
        dash.setCheckable(True)
        dash.setChecked(bool(style.get("dash")))
        dash.toggled.connect(lambda on: self._set_style(path, dash=on))
        menu.addAction(dash)
        other = QAction("Inny kolor…", menu)
        other.triggered.connect(lambda: self._other_color(path))
        menu.addAction(other)
        button.setMenu(menu)
        return button

    def _other_color(self, path):
        color = QColorDialog.getColor(QColor(self.styles.get(path, {}).get("color", "#2b2f36")), self, "Kolor śladu")
        if color.isValid():
            self._set_style(path, color=color.name())

    def _set_style(self, path, color=None, dash=None):
        style = self.styles.setdefault(path, {"color": "#2b2f36", "dash": False})
        if color is not None:
            style["color"] = color
        if dash is not None:
            style["dash"] = bool(dash)
        for row in range(self.table.rowCount()):
            if self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) == path:
                self.table.setCellWidget(row, 6, self._color_button(path))

    def _checked(self, cell):
        if cell.column() != 0:
            return
        path = cell.data(Qt.ItemDataRole.UserRole)
        if cell.checkState() == Qt.CheckState.Checked:
            self.selected.add(path)
        else:
            self.selected.discard(path)
        self._count()

    def _count(self):
        shown = [self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) for row in range(self.table.rowCount())]
        chosen = [path for path in shown if path in self.selected]
        km = sum(self._info.get(path, {}).get("km") or 0 for path in chosen)
        self.count_label.setText(f"Zaznaczone: <b>{len(chosen)} z {len(shown)}</b>"
                                 + (f" · {km:.1f} km".replace(".", ",") if km else ""))
        self.load_btn.setText(f"Wczytaj zaznaczone · {len(chosen)}")

    def values(self):
        """Kolekcje, wybrana kolekcja, zaznaczone trasy (z widocznej listy), kolory i tryb automatyczny."""
        shown = [self.table.item(row, 0).data(Qt.ItemDataRole.UserRole) for row in range(self.table.rowCount())]
        return {"collections": self.collections, "current": self.combo.currentIndex(),
                "selected": [path for path in shown if path in self.selected],
                "styles": {path: style for path, style in self.styles.items()},
                "auto": self.auto.isEnabled() and self.auto.isChecked()}
