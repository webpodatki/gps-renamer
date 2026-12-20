# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Preview GPS Renamer CSV results without modifying source files."""
import csv
import json
from dataclasses import dataclass
from datetime import datetime
from math import cos, hypot, isfinite, radians
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from shiboken6 import isValid
from address_engine import address_key

from PySide6.QtCore import QSize, Qt, Signal, QUrl
from PySide6.QtGui import QDesktopServices, QImageReader, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QMessageBox,
    QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem, QPushButton, QRadioButton,
    QSplitter, QVBoxLayout, QWidget,
)

STYLE = """
QWidget { background: #f4f4f4; color: #1d2125; font: 9pt 'Segoe UI'; }
QDialog { background: white; }
QDialog QLabel, QDialog QCheckBox, QDialog QRadioButton { background: transparent; }
QFrame#header, QFrame#panel {background: white; border: 1px solid #d1d4d7; border-radius: 3px;}
QFrame#header QLabel, QFrame#panel QLabel, QFrame#panel QRadioButton {background: white;}
QLabel#title {font-size: 11pt; font-weight: 600;}
QLabel#heading {font-weight: 600;}
QLabel#muted {color: #4b545c;}
QPushButton {background: white; border: 1px solid #c3c7cb; border-radius: 3px; padding: 5px 14px; color: #1d2125;}
QPushButton:hover {background: #f2f6fa; border-color: #8fa9c2;}
QPushButton:focus {border-color: #2f5d8a;}
QPushButton:checked {background: #e6eef6; border-color: #2f5d8a; color: #1f4870; font-weight: 600;}
QPushButton#primary {background: #e6eef6; border-color: #2f5d8a; color: #1f4870; font-weight: 600;}
QPushButton#accent {background: #2f5d8a; border-color: #2f5d8a; color: white; font-weight: 600; padding: 5px 18px;}
QPushButton#accent:hover {background: #2a62a3;}
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#accent:disabled {
    background: #f4f4f4; color: #9aa1a7; border-color: #d1d4d7; font-weight: normal;}
QLineEdit, QComboBox {background: white; border: 1px solid #c3c7cb; border-radius: 3px; padding: 4px 8px;
    selection-background-color: #cfe0f1; selection-color: #1d2125;}
QLineEdit:focus, QComboBox:focus {border-color: #2f5d8a;}
QComboBox::drop-down {border: none; width: 22px;}
QComboBox QAbstractItemView {background: white; border: 1px solid #c3c7cb; selection-background-color: #e6eef6;
    selection-color: #1d2125;}
QTabWidget::pane {background: white; border: 1px solid #d1d4d7; border-radius: 3px; top: -1px;}
QTabBar::tab {background: #f2f4f6; color: #4b545c; border: 1px solid #d1d4d7; border-bottom: none;
    padding: 6px 14px; margin-right: 2px; border-top-left-radius: 3px; border-top-right-radius: 3px;}
QTabBar::tab:selected {background: white; color: #1d2125; font-weight: 600;}
QTabBar::tab:hover:!selected {background: #e9edf1;}
QTreeWidget, QTableWidget, QListWidget {background: white; border: 1px solid #d1d4d7; border-radius: 3px;
    gridline-color: #eef0f2;}
QTreeWidget::item {padding: 3px 8px;}
QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {background: #e6eef6;
    color: #1d2125;}
QHeaderView::section {background: #f2f4f6; color: #1d2125; font-weight: 600; padding: 6px 8px; border: none;
    border-bottom: 1px solid #d1d4d7;}
QFrame#panel QRadioButton {padding: 6px; border: 1px solid #d1d4d7; border-radius: 3px;}
QFrame#panel QRadioButton:checked {background: #e6eef6; border-color: #2f5d8a; font-weight: 600;}
QFrame#actions {background: #eef4fa; border: 1px solid #c9d9ea; border-radius: 3px;}
QFrame#actions QLabel {background: #eef4fa;}
QToolTip {background: white; color: #1d2125; border: 1px solid #c3c7cb; padding: 4px 6px;}
QMenu {background: white; border: 1px solid #c3c7cb;}
QMenu::item {padding: 5px 22px 5px 14px;}
QMenu::item:selected {background: #e6eef6; color: #1d2125;}
"""


@dataclass(frozen=True)
class Photo:
    name: str
    capture_time: str
    gps: tuple[float, float] | None
    address: tuple[str, str, str] | None
    shadow_address: tuple[str, str, str] | None = None
    alternatives: tuple[tuple[tuple[str, str, str], float, str], ...] = ()
    confirmed: bool = False
    locality: str = ""
    # 12.0: oznaczenia kandydatów — (adres, opis, kolejność); kolejność 0 = „★ Zalecany wybór”.
    marks: tuple = ()


def capture_time_label(date, time, notes=""):
    if "BRAK DATY EXIF" not in notes:
        for pattern, display in (("%Y-%m-%d %H-%M-%S", "%Y-%m-%d %H:%M:%S"),
                                 ("%Y-%m-%d %H-%M", "%Y-%m-%d %H:%M")):
            try:
                return datetime.strptime(f"{date} {time}", pattern).strftime(display)
            except ValueError:
                continue
    return "Brak czasu EXIF"


def read_photos(path):
    photos = []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, delimiter=";")
        if not {"Oryginalna nazwa", "Data", "Godzina", "GPS", "Miasto", "Ulica", "Numer budynku"} <= set(rows.fieldnames or ()):
            raise ValueError("Wybierz raport zdjęć GPS Renamera w formacie CSV.")
        for row in rows:
            name = row["Oryginalna nazwa"].strip()
            if not name:
                continue
            try:
                lat, lon = map(float, row["GPS"].split(","))
                gps = (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None
            except ValueError:
                gps = None
            parts = tuple(row[key].strip() for key in ("Miasto", "Ulica", "Numer budynku"))
            address = parts if all(parts) else None
            shadow_address = None
            if row.get("Tryb cienia") == "full":
                shadow = tuple((row.get(key) or "").strip() for key in
                               ("Proponowana miejscowość", "Proponowana ulica", "Proponowany numer"))
                if shadow[0] and shadow[2]:
                    shadow_address = shadow
            alternatives = []
            marks = []
            local = row.get("Kandydaci adresowi JSON") or row.get("Kandydaci GUGiK JSON", "")
            if local:
                try:
                    for candidate in json.loads(local):
                        alternative = tuple(candidate[field].strip() for field in ("city", "street", "number"))
                        meters = float(candidate["distance_m"])
                        if isfinite(meters) and meters >= 0 and all(isinstance(part, str) for part in alternative):
                            alternatives.append((alternative, meters, candidate.get("provider", "GUGiK")))
                            tags = []
                            if candidate.get("zalecany"):
                                tags.append("★ ZALECANY")
                            if candidate.get("provider") == "GPX":
                                tags.append(f"⌖ trasa GPX {candidate.get('gpx_czas', '')}".rstrip()
                                            + f" · {float(candidate['distance_m']):.0f} m")
                            if candidate.get("sasiednie"):
                                when = candidate.get("sasiednie_czas", "")
                                side = candidate["sasiednie"]
                                tags.append(f"zdjęcie z {when} ⇢" if side == "po" else
                                            f"⇠ przed i po ⇢ ({when})" if side == "przed i po" else
                                            f"⇠ zdjęcie z {when}".rstrip())
                            if "lista" in candidate:
                                tags.append("✔ lista" if candidate["lista"] else "✖ spoza listy")
                            tags.append({"view": "◎ w kadrze", "behind": "✖ za aparatem",
                                         "side": "– obok kadru"}.get(candidate.get("kierunek"), ""))
                            rank = (0 if candidate.get("zalecany") else
                                    1 if candidate.get("sasiednie") or candidate.get("provider") == "GPX" or (candidate.get("lista")
                                                                        and candidate.get("kierunek") == "view") else
                                    2 if candidate.get("kierunek") == "view" else 3)
                            marks.append((alternative, "  ".join(tag for tag in tags if tag), rank))
                except (AttributeError, ValueError, KeyError, TypeError):
                    alternatives.clear()
                    marks.clear()
            for entry in (() if alternatives else row.get("Kandydaci", "").split(" | ")):
                match = re.fullmatch(r"(.+, .+) — (\d+(?:[.,]\d+)?) m", entry.strip())
                if match:
                    address_match = re.fullmatch(r"([^,]+), (.+) (\d[\w/.-]*)", match[1])
                    if address_match:
                        alternatives.append((address_match.groups(), float(match[2].replace(",", ".")), ""))
            captured = capture_time_label(row["Data"], row["Godzina"], row.get("Uwagi", ""))
            photos.append(Photo(name, captured, gps, address, shadow_address, tuple(alternatives),
                                row.get("Zweryfikowano") == "TAK",
                                (row.get("Nazwa miejsca bez adresu") or row.get("Miasto") or "").strip(),
                                tuple(marks)))
    return photos


def geoportal_candidates(data, lat, lon):
    candidates = []
    for feature in data["features"]:
        geometry = feature.get("geometry") or {}
        if geometry.get("type") != "Point":
            continue
        x, y = geometry["coordinates"][:2]
        meters = hypot((x-lon)*111195*cos(radians(lat)), (y-lat)*111195)
        info = feature.get("properties") or {}
        parts = tuple(str(info.get(key) or "").strip() for key in
                      ("nazwaMiejscowosci", "nazwaUlicy", "numerPorzadkowy"))
        if meters <= 100 and parts[0] and parts[2]:
            candidates.append((parts, meters, "GUGiK online"))
    return candidates


def label(text, kind=""):
    widget = QLabel(text)
    widget.setObjectName(kind)
    return widget


def panel(name):
    frame = QFrame()
    frame.setObjectName(name)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(12, 10, 12, 10)
    layout.setSpacing(6)
    return frame, layout


class PhotoThumbnail(QLabel):
    activated = Signal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.pixmap() and not self.pixmap().isNull():
            self.activated.emit()
        super().mouseReleaseEvent(event)


class Review(QDialog):
    def __init__(self, report=None, destination=None, photo_folder=None, *, parent=None, on_save=None):
        super().__init__(parent)
        self.on_save = on_save
        self.destination = destination
        self.photo_folder = photo_folder
        self.setWindowTitle("GPS Renamer · Weryfikacja adresów")
        self.setMinimumSize(900, 520)
        self.resize(1050, 620)
        self.assigned = {}
        self.photos = []
        self.online_candidates = {}
        self.network = QNetworkAccessManager(self)
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 14, 15, 14)
        layout.setSpacing(10)

        header, heading = panel("header")
        heading.addWidget(label("Weryfikacja adresów zdjęć", "title"))
        self.source_note = label("Otwórz raport, aby przejrzeć adresy poszczególnych zdjęć.", "muted")
        heading.addWidget(self.source_note)
        open_report = QPushButton("Otwórz raport zdjęć CSV…")
        open_report.clicked.connect(self.open_report)
        if destination is None and on_save is None:
            heading.addWidget(open_report, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(header)

        splitter = QSplitter()
        layout.addWidget(splitter, 1)
        sidebar, sidebar_layout = panel("panel")
        splitter.addWidget(sidebar)
        sidebar_layout.addWidget(label("Zdjęcia do przejrzenia", "heading"))
        self.photo_list = QTreeWidget()
        self.photo_list.setHeaderHidden(True)
        self.photo_list.setSelectionMode(QTreeWidget.SelectionMode.SingleSelection)
        self.photo_list.setMinimumWidth(210)
        sidebar_layout.addWidget(self.photo_list, 1)
        self.remaining = label("", "muted")
        sidebar_layout.addWidget(self.remaining)
        self.attach = QPushButton("Dołącz zdjęcie bez GPS…")
        self.attach.clicked.connect(self.attach_without_gps)
        sidebar_layout.addWidget(self.attach)

        details, details_layout = panel("panel")
        splitter.addWidget(details)
        splitter.setStretchFactor(1, 1)
        self.photo_title = label("", "heading")
        details_layout.addWidget(self.photo_title)
        self.capture_time = label("", "muted")
        details_layout.addWidget(self.capture_time)
        details_layout.addWidget(label("Propozycje adresów do przypisania", "heading"))
        self.choice_host = QWidget()
        self.choice_host.setStyleSheet("background: white;")
        self.choice_layout = QVBoxLayout(self.choice_host)
        self.choice_layout.setContentsMargins(0, 0, 0, 0)
        self.choice_layout.setSpacing(4)
        details_layout.addWidget(self.choice_host)

        self.photo_path = None
        self.photo_dialog = None
        self.photo_preview = PhotoThumbnail("Wybierz zdjęcie")
        self.photo_preview.activated.connect(self.open_photo)
        self.photo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_preview.setWordWrap(True)
        self.photo_preview.setFixedWidth(210)
        self.photo_preview.setMinimumHeight(155)
        details_layout.addWidget(self.photo_preview, 1)

        actions, actions_layout = panel("actions")
        address_fields = QHBoxLayout()
        self.fields = []
        for title in ("Miejscowość", "Ulica", "Numer"):
            column = QVBoxLayout()
            control = QLineEdit()
            control.setAccessibleName(title)
            column.addWidget(label(title))
            column.addWidget(control)
            address_fields.addLayout(column, 1)
            control.textChanged.connect(self.update_status)
            self.fields.append(control)
        actions_layout.addLayout(address_fields)
        action_row = QHBoxLayout()
        self.map_button = QPushButton("Pokaż na mapie OSM")
        self.map_button.clicked.connect(self.open_map)
        self.geoportal = QPushButton("Sprawdź w Geoportalu")
        self.geoportal.clicked.connect(self.open_geoportal)
        self.confirm = QPushButton("Potwierdź adres")
        self.confirm.setObjectName("primary")
        self.confirm.clicked.connect(self.apply_address)
        action_row.addWidget(self.map_button)
        action_row.addWidget(self.geoportal)
        action_row.addStretch()
        action_row.addWidget(self.confirm)
        actions_layout.addLayout(action_row)
        details_layout.addWidget(actions)
        self.message = label("", "muted")
        details_layout.addWidget(self.message)
        self.photo_list.currentItemChanged.connect(self.select_photo)
        self.photo_list.itemChanged.connect(self.update_status)
        if destination is not None or on_save is not None:
            save = QPushButton("Przekaż decyzje do GPS Renamera")
            self.save = save
            save.setObjectName("accent")
            save.clicked.connect(self.write_decisions)
            layout.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)
        self.select_photo(None)
        if report is not None:
            self.load_report(report)

    def open_report(self):
        path, _ = QFileDialog.getOpenFileName(self, "Raport zdjęć GPS Renamera", "", "Raport CSV (*.csv)")
        if path:
            self.load_report(Path(path))

    def load_report(self, path):
        try:
            photos = read_photos(path)
        except (OSError, ValueError, UnicodeError) as exc:
            self.message.setText(str(exc))
            return
        self.load_photos(photos, path.name)

    def load_photos(self, photos, source_name):
        self.assigned.clear()
        self.online_candidates.clear()
        self.photos = [photo for photo in photos if not photo.confirmed]
        self.photo_list.blockSignals(True)
        self.photo_list.clear()
        groups = {}
        for photo in self.photos:
            proposal = photo.shadow_address
            if proposal is None and photo.alternatives:
                proposal = min(photo.alternatives, key=lambda item: item[1])[0]
            key = ("photo", photo.name)
            title = "Bez GPS" if not photo.gps else "Lokalizacja GPS"
            if photo.gps and proposal and proposal[0] and proposal[2]:
                key = ("address", address_key(proposal))
                title = ", ".join(part for part in proposal if part)
            elif photo.gps:
                key = ("gps", photo.gps)
                title = f"GPS {photo.gps[0]:.6f}, {photo.gps[1]:.6f}"
            if key not in groups:
                group = QTreeWidgetItem(self.photo_list)
                group.setData(0, Qt.ItemDataRole.UserRole, title)
                group.setFlags(group.flags() | Qt.ItemFlag.ItemIsAutoTristate | Qt.ItemFlag.ItemIsUserCheckable)
                groups[key] = group
            item = QTreeWidgetItem(groups[key], [photo.name])
            item.setData(0, Qt.ItemDataRole.UserRole, photo)
            item.setCheckState(0, Qt.CheckState.Checked)
        for group in groups.values():
            self.update_group_title(group)
        self.photo_list.blockSignals(False)
        self.source_note.setText(f"{source_name} · {len(photos)} zdjęć w raporcie")
        if groups:
            group = next(iter(groups.values()))
            group.setExpanded(True)
            self.photo_list.setCurrentItem(group.child(0))
        else:
            self.select_photo(None)

    def update_group_title(self, group):
        title = group.data(0, Qt.ItemDataRole.UserRole)
        group.setText(0, f"{title} · {group.childCount()} zdjęć")

    def current_group(self):
        item = self.photo_list.currentItem()
        return (item.parent() or item) if item else None

    def current_photo(self):
        item = self.photo_list.currentItem()
        if item and item.parent() is None:
            item = item.child(0)
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def attach_without_gps(self):
        group = self.current_group()
        photo = self.current_photo()
        if group is None or not photo or not photo.gps:
            return
        choices = {}
        for index in range(self.photo_list.topLevelItemCount()):
            other = self.photo_list.topLevelItem(index)
            if other is group:
                continue
            for i in range(other.childCount()):
                item = other.child(i)
                candidate = item.data(0, Qt.ItemDataRole.UserRole)
                if candidate.gps is None and candidate.name not in self.assigned:
                    choices[candidate.name] = item
        if not choices:
            self.message.setText("Brak wolnych zdjęć bez GPS.")
            return
        name, accepted = QInputDialog.getItem(self, "Zdjęcie bez GPS", "Dołącz do bieżącej grupy:", list(choices), editable=False)
        if accepted:
            item = choices[name]
            previous = item.parent()
            group.addChild(previous.takeChild(previous.indexOfChild(item)))
            item.setCheckState(0, Qt.CheckState.Checked)
            self.update_group_title(group)
            if previous.childCount():
                self.update_group_title(previous)
            else:
                self.photo_list.takeTopLevelItem(self.photo_list.indexOfTopLevelItem(previous))
            group.setExpanded(True)
            self.update_status()

    def select_photo(self, item, *_):
        photo = self.current_photo()
        group = self.current_group()
        self.photo_title.setText(f"{photo.name}  ·  grupa: {group.text(0)}" if photo and group
                                 else "Brak zdjęć do weryfikacji")
        self.capture_time.setText(photo.capture_time if photo else "")
        while self.choice_layout.count():
            widget = self.choice_layout.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        if hasattr(self, "choices"):
            self.choices.deleteLater()
        self.choices = QButtonGroup(self.choice_host)
        options = {}
        if photo:
            candidates = (*photo.alternatives, *self.online_candidates.get(photo.name, ()))
            for address, meters, provider in sorted(candidates, key=lambda item: item[1]):
                options.setdefault(address, f"{provider + ' · ' if provider else ''}{meters:.0f} m")
            if photo.shadow_address:
                source = options.get(photo.shadow_address, "")
                hint = f"Propozycja silnika · {source}" if source else "Propozycja silnika"
                options = {photo.shadow_address: hint, **{address: hint for address, hint in options.items()
                                                          if address != photo.shadow_address}}
            if photo.address:
                options.setdefault(photo.address, "Adres z raportu")
        for address, hint in list(options.items())[:3]:
            display = ", ".join(part for part in address if part)
            radio = QRadioButton(f"{display}  —  {hint}" if hint else display)
            radio.setProperty("address", list(address))
            self.choices.addButton(radio)
            self.choice_layout.addWidget(radio)
            radio.toggled.connect(lambda checked, b=radio: self.fill_fields(b.property("address")) if checked else None)
        previous = self.assigned.get(photo.name) if photo else None
        localities = {parts[0] for parts in options if parts[0]}
        streets = {parts[1] for parts in options if parts[1]}
        city = (photo.locality or next(iter(localities), "")) if photo and len(localities) <= 1 else ""
        street = next(iter(streets)) if len(streets) == 1 and len(localities) <= 1 else ""
        self.fill_fields(previous or (city, street, ""))
        self.show_photo(photo.name if photo else None)
        self.update_status()

    def show_photo(self, name):
        self.photo_path = None
        self.photo_preview.unsetCursor()
        self.photo_preview.setToolTip("")
        if not name or self.photo_folder is None:
            self.photo_preview.setText("Podgląd zdjęcia niedostępny")
            return
        if Path(name).name != name or Path(name).drive:
            self.photo_preview.setText("Nieprawidłowa nazwa zdjęcia")
            return
        reader = QImageReader(str(self.photo_folder / name))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(QSize(202, 245), Qt.AspectRatioMode.KeepAspectRatio))
        picture = reader.read()
        if picture.isNull():
            self.photo_preview.setText("Zdjęcie niedostępne")
            return
        self.photo_path = self.photo_folder / name
        self.photo_preview.setCursor(Qt.CursorShape.PointingHandCursor)
        self.photo_preview.setToolTip("Kliknij, aby powiększyć zdjęcie")
        self.photo_preview.setPixmap(QPixmap.fromImage(picture).scaled(
            QSize(202, 245), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        ))

    def open_photo(self):
        if self.photo_path is None:
            return
        dialog = QDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle(self.photo_path.name)
        layout = QVBoxLayout(dialog)
        screen = self.screen().availableGeometry().size()
        bounds = QSize(int(screen.width() * 0.88), int(screen.height() * 0.90))
        reader = QImageReader(str(self.photo_path))
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and size.width() * size.height() > 2 * bounds.width() * bounds.height():
            # Use a square decoding bound so EXIF rotation can still fill the available height.
            side = max(bounds.width(), bounds.height())
            reader.setScaledSize(size.scaled(QSize(side, side), Qt.AspectRatioMode.KeepAspectRatio))
        picture = reader.read()
        if picture.isNull():
            QMessageBox.warning(self, "Podgląd zdjęcia", "Nie można odczytać zdjęcia.")
            return
        preview = QLabel()
        preview.setPixmap(QPixmap.fromImage(picture).scaled(
            bounds, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        ))
        layout.addWidget(preview, alignment=Qt.AlignmentFlag.AlignCenter)
        if self.photo_dialog is not None:
            self.photo_dialog.close()
        self.photo_dialog = dialog
        dialog.finished.connect(self._clear_photo_dialog)
        dialog.show()

    def _clear_photo_dialog(self):
        self.photo_dialog = None

    def fill_fields(self, parts):
        for control, value in zip(self.fields, parts):
            control.setText(value)

    def selected_members(self):
        group = self.current_group()
        if not group:
            return []
        return [group.child(i) for i in range(group.childCount())
                if group.child(i).checkState(0) == Qt.CheckState.Checked]

    def update_status(self, *_):
        photo = self.current_photo()
        city, street, number = (field.text().strip() for field in self.fields)
        count = len(self.selected_members())
        self.confirm.setText(f"Potwierdź adres · {count} zdjęć")
        self.confirm.setEnabled(bool(count and city and (street or number)))
        self.map_button.setEnabled(bool(photo and (photo.gps or city or street)))
        self.geoportal.setEnabled(bool(photo and photo.gps))
        self.attach.setEnabled(bool(photo and photo.gps))
        saved = self.assigned.get(photo.name) if photo else None
        if saved:
            message = f"Zapisana decyzja: {', '.join(part for part in saved if part)}."
        elif photo and not self.choices.buttons():
            message = "Brak propozycji w raporcie. Uzupełnij adres poniżej."
        else:
            message = "Sprawdź adres i zaznaczone zdjęcia." if photo else ""
        self.message.setText(message)
        self.remaining.setText(f"Zdjęcia bez decyzji: {len(self.photos) - len(self.assigned)}")
        if self.destination is not None or self.on_save is not None:
            self.save.setEnabled(bool(self.assigned))

    def open_map(self):
        photo = self.current_photo()
        if not photo:
            return
        if photo.gps:
            lat, lon = photo.gps
            url = f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=19/{lat}/{lon}"
        else:
            query = " ".join(field.text().strip() for field in self.fields)
            url = "https://www.openstreetmap.org/search?" + urlencode({"query": query})
        QDesktopServices.openUrl(QUrl(url))

    def open_geoportal(self):
        photo = self.current_photo()
        if not photo or not photo.gps:
            return
        lat, lon = photo.gps
        north = 100 / 110000
        east = north / max(.01, cos(radians(lat)))
        bbox = f"{lon-east:.8f},{lat-north:.8f},{lon+east:.8f},{lat+north:.8f}"
        query = urlencode({"bbox": bbox, "f": "json", "limit": 200})
        url = QUrl("https://ogcapi.geoportal.gov.pl/res/ims/maps/prg_ad/apiFeatures/"
                   "collections/PunktAdresowy/items?" + query)
        request = QNetworkRequest(url)
        request.setTransferTimeout(8000)
        self.geoportal.setEnabled(False)
        self.message.setText("Sprawdzam punkty adresowe w GUGiK w promieniu 100 m…")
        reply = self.network.get(request)

        def finish():
            if not isValid(reply):
                return
            try:
                if not isValid(self) or getattr(self, "_closed", False):
                    return
                if reply.error() != QNetworkReply.NetworkError.NoError:
                    raise ValueError(reply.errorString())
                data = json.loads(bytes(reply.readAll()))
                candidates = geoportal_candidates(data, lat, lon)
                self.online_candidates[photo.name] = candidates
                if self.current_photo() is photo:
                    draft = [field.text() for field in self.fields]
                    self.select_photo(self.photo_list.currentItem())
                    for field, value in zip(self.fields, draft):
                        if value:
                            field.setText(value)
                    self.message.setText(f"GUGiK · {len(candidates)} propozycji w promieniu 100 m.")
            except (ValueError, KeyError, TypeError) as exc:
                if self.current_photo() is photo:
                    self.message.setText(f"GUGiK nie zwrócił danych: {exc}")
            finally:
                reply.deleteLater()
                if isValid(self) and isValid(self.geoportal) and not getattr(self, "_closed", False):
                    current = self.current_photo()
                    self.geoportal.setEnabled(bool(current and current.gps))

        reply.finished.connect(finish)

    def apply_address(self):
        parts = [field.text().strip() for field in self.fields]
        if not parts[0] or not (parts[1] or parts[2]):
            return
        for item in self.selected_members():
            photo = item.data(0, Qt.ItemDataRole.UserRole)
            self.assigned[photo.name] = parts
            item.setText(0, f"✓ {photo.name}")
        self.update_status()

    def write_decisions(self):
        if not self.assigned:
            self.message.setText("Najpierw potwierdź adres przynajmniej jednego zdjęcia.")
            return
        try:
            if self.on_save is not None:
                self.on_save(self.assigned)
            else:
                self.destination.write_text(json.dumps(self.assigned, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Zapis decyzji", str(exc))
            return
        self.close()


def main(report=None, destination=None, photo_folder=None):
    from qt_interface import configure_application

    app = QApplication([sys.argv[0]])
    configure_application(app)
    window = Review(report, destination, photo_folder)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
