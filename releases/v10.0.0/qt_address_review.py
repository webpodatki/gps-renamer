"""Preview GPS Renamer CSV results without modifying source files."""
import csv
import json
from dataclasses import dataclass
from datetime import datetime
from math import asin, cos, isfinite, radians, sin, sqrt
from pathlib import Path
import re
import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QInputDialog, QMessageBox,
    QLabel, QListWidget, QListWidgetItem, QPushButton, QRadioButton,
    QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

STYLE = """
QWidget { background: #f4f4f4; color: #212529; font: 9pt 'Segoe UI'; }
QFrame#header, QFrame#panel {background: white; border: 1px solid #d1d4d7; border-radius: 2px;}
QFrame#header QLabel, QFrame#panel QLabel, QFrame#panel QRadioButton {background: white;}
QLabel#title {font-size: 11pt; font-weight: 600;}
QLabel#heading {font-weight: 600;}
QLabel#muted {color: #535b63;}
QPushButton {background: white; border: 1px solid #d1d4d7; border-radius: 2px; padding: 6px 12px;}
QPushButton:hover {background: #f2f7fc; border-color: #9eb4ca;}
QPushButton:focus {border-color: #27639b;}
QPushButton#primary {background: #e3eef9; border-color: #27639b;}
QPushButton:disabled, QPushButton#primary:disabled {background: #f4f4f4; color: #747b82; border-color: #d1d4d7;}
QListWidget, QTableWidget {background: white; border: 1px solid #d1d4d7; border-radius: 2px; gridline-color: #e4e6e8;}
QListWidget::item {padding: 3px 8px;}
QListWidget::item:selected, QTableWidget::item:selected {background: #e3eef9; color: #212529;}
QHeaderView::section {background: #f4f4f4; color: #212529; padding: 5px 7px; border: none; border-bottom: 1px solid #d1d4d7;}
QFrame#panel QRadioButton {padding: 6px; border: 1px solid #d1d4d7; border-radius: 2px;}
QFrame#panel QRadioButton:checked {background: #e3eef9; border-color: #27639b; font-weight: 600;}
QFrame#actions {background: #e3eef9; border: 1px solid #cbdceb; border-radius: 2px;}
QFrame#actions QLabel {background: #e3eef9;}
"""


@dataclass(frozen=True)
class Series:
    span: str
    names: tuple[str, ...]
    candidates: tuple[str, ...]

    @property
    def count(self):
        return len(self.names)


@dataclass(frozen=True)
class Photo:
    name: str
    time: datetime | None
    gps: tuple[float, float] | None
    camera: str
    address: str
    reference_m: float | None
    review: bool
    alternatives: tuple[tuple[str, float], ...] = ()
    minute_precision: bool = False


def demo_names(first, stop):
    return tuple(f"Zdjęcie-{n:03}.jpg" for n in range(first, stop))


SERIES = (
    Series("10:05:06–10:06:51", demo_names(1, 101), ("Flisa 9", "Flisa 11", "Flisa 13")),
    Series("10:17:12–10:17:49", demo_names(101, 109), ("Flisa 11", "Flisa 13")),
    Series("10:23:26–10:23:38", demo_names(109, 112), ("Flisa 13",)),
)
CHECKED = Qt.CheckState.Checked
UNCHECKED = Qt.CheckState.Unchecked
ROLE = Qt.ItemDataRole.UserRole


def distance(a, b):
    lat, lon, other_lat, other_lon = map(radians, (*a, *b))
    arc = sin((lat - other_lat) / 2) ** 2 + cos(lat) * cos(other_lat) * sin((lon - other_lon) / 2) ** 2
    return 12742000 * asin(min(1, sqrt(arc)))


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
            time = None
            minute_precision = False
            for pattern in ("%Y-%m-%d %H-%M-%S", "%Y-%m-%d %H-%M"):
                try:
                    time = datetime.strptime(f"{row['Data']} {row['Godzina']}", pattern)
                    if "BRAK DATY EXIF" in row.get("Uwagi", ""):
                        time = None
                    minute_precision = pattern == "%Y-%m-%d %H-%M"
                    break
                except ValueError:
                    continue
            try:
                lat, lon = map(float, row["GPS"].split(","))
                gps = (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None
            except ValueError:
                gps = None
            try:
                meters = float(row.get("Odległość m", "").replace(",", "."))
                meters = meters if isfinite(meters) and meters >= 0 else None
            except ValueError:
                meters = None
            parts = [row[key].strip() for key in ("Miasto", "Ulica", "Numer budynku")]
            address = ", ".join(parts) if all(parts) else ""
            review = (not address or meters is None or not gps or not time
                      or row.get("Pewność dopasowania", "").strip().upper() not in {"WYSOKA", "HIGH"}
                      or bool(row.get("Weryfikacja korelacji")))
            camera = row.get("ID aparatu", "")
            if "NIEZNANY" in camera:
                camera = ""
            alternatives = []
            for entry in row.get("Kandydaci", "").split(" | "):
                match = re.fullmatch(r"(.+, .+) — (\d+(?:[.,]\d+)?) m", entry.strip())
                if match:
                    address_match = re.fullmatch(r"(.+, .+) (\d[\w/.-]*)", match[1])
                    if address_match:
                        alternatives.append((f"{address_match[1]}, {address_match[2]}", float(match[2].replace(",", "."))))
            photos.append(Photo(name, time, gps, camera, address, meters, review, tuple(alternatives), minute_precision))
    return photos


def build_series(photos, radius=15, seconds=120, candidate_radius=50):
    groups = []
    active = []
    camera = None
    for photo in sorted(photos, key=lambda p: (p.camera, p.time or datetime.max, p.name.casefold())):
        if not photo.time or not photo.gps or not photo.camera:
            groups.append([photo])
            continue
        if camera != photo.camera:
            active = []
            camera = photo.camera
        active = [g for g in active if (photo.time - g[0].time).total_seconds() <= seconds]
        fits = [g for g in active if all(
            distance(photo.gps, member.gps) <= radius
            and (photo.time - member.time).total_seconds() + (60 if photo.minute_precision or member.minute_precision else 0) <= seconds
            for member in g
        )]
        if len(fits) == 1:
            fits[0].append(photo)
        else:
            group = [photo]
            groups.append(group)
            if not fits:
                active.append(group)

    output = []
    for group in groups:
        if not any(member.review for member in group) and len({member.address.casefold() for member in group}) == 1:
            continue
        candidates = {}
        for photo in photos:
            if not photo.gps:
                continue
            offset = min((distance(member.gps, photo.gps) for member in group if member.gps), default=float("inf"))
            if offset > candidate_radius:
                continue
            addresses = [(photo.address, photo.reference_m, photo.review)] if photo.address else []
            addresses.extend((address, meters, True) for address, meters in photo.alternatives
                             if offset + meters <= candidate_radius)
            for address, meters, review in addresses:
                score = (review, offset, meters if meters is not None else float("inf"), address.casefold())
                key = " ".join(address.casefold().split())
                if key not in candidates or score < candidates[key][0]:
                    candidates[key] = (score, address)
        times = [member.time for member in group if member.time]
        span = "Brak czasu EXIF"
        if times:
            span = min(times).strftime("%H:%M:%S")
            if max(times) != min(times):
                span += "–" + max(times).strftime("%H:%M:%S")
        output.append((min(times, default=datetime.max),
                       Series(span, tuple(member.name for member in group),
                              tuple(address for _, address in sorted(candidates.values())[:3]))))
    return tuple(series for _, series in sorted(output, key=lambda pair: pair[0]))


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


class Review(QWidget):
    def __init__(self, report=None, destination=None):
        super().__init__()
        self.destination = destination
        self.setWindowTitle("GPS Renamer · Weryfikacja adresów")
        self.setMinimumSize(900, 520)
        self.resize(1050, 620)
        self.excluded = {}
        self.assigned = {}
        self.active_index = None
        self.series = SERIES
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 14, 15, 14)
        layout.setSpacing(10)

        header, heading = panel("header")
        heading.addWidget(label("Weryfikacja adresów zdjęć", "title"))
        self.source_note = label("Przykładowe dane · wybierz adres dla serii i odznacz zdjęcia wykonane gdzie indziej.", "muted")
        heading.addWidget(self.source_note)
        open_report = QPushButton("Otwórz raport zdjęć CSV…")
        open_report.clicked.connect(self.open_report)
        if destination is None:
            heading.addWidget(open_report, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(header)

        splitter = QSplitter()
        layout.addWidget(splitter, 1)
        sidebar, sidebar_layout = panel("panel")
        splitter.addWidget(sidebar)
        sidebar_layout.addWidget(label("Serie do przejrzenia", "heading"))
        self.series_list = QListWidget()
        self.series_list.setMinimumWidth(210)
        sidebar_layout.addWidget(self.series_list, 1)
        self.remaining = label("", "muted")
        sidebar_layout.addWidget(self.remaining)

        details, details_layout = panel("panel")
        splitter.addWidget(details)
        splitter.setStretchFactor(1, 1)
        self.series_title = label("", "heading")
        details_layout.addWidget(self.series_title)
        details_layout.addWidget(label("Propozycje adresów do przypisania", "heading"))
        self.choice_host = QWidget()
        self.choice_host.setStyleSheet("background: white;")
        self.choice_layout = QVBoxLayout(self.choice_host)
        self.choice_layout.setContentsMargins(0, 0, 0, 0)
        self.choice_layout.setSpacing(4)
        details_layout.addWidget(self.choice_host)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Uwzględnij", "Zdjęcie", "Adres po potwierdzeniu"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(23)
        self.table.setShowGrid(False)
        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        details_layout.addWidget(self.table, 1)

        actions, actions_layout = panel("actions")
        action_row = QHBoxLayout()
        self.quantity = label("")
        action_row.addWidget(self.quantity, 1)
        self.confirm = QPushButton("Potwierdź adres dla zaznaczonych")
        self.confirm.setObjectName("primary")
        self.confirm.clicked.connect(self.apply_address)
        self.manual = QPushButton("Wpisz adres…")
        self.manual.clicked.connect(self.enter_address)
        action_row.addWidget(self.manual)
        action_row.addWidget(self.confirm)
        actions_layout.addLayout(action_row)
        details_layout.addWidget(actions)
        self.message = label("Wybierz adres, aby potwierdzić zaznaczoną część serii.", "muted")
        details_layout.addWidget(self.message)
        self.table.itemChanged.connect(self.update_selection)
        self.series_list.currentRowChanged.connect(self.show_series)
        if destination is not None:
            save = QPushButton("Przekaż decyzje do GPS Renamera")
            save.setObjectName("primary")
            save.clicked.connect(self.write_decisions)
            layout.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)
        if report is None:
            self.load_series(SERIES)
        else:
            self.load_report(report)

    def open_report(self):
        path, _ = QFileDialog.getOpenFileName(self, "Raport zdjęć GPS Renamera", "", "Raport CSV (*.csv)")
        if path:
            self.load_report(Path(path))

    def load_report(self, path):
        try:
            photos = read_photos(path)
            groups = build_series([p for p in photos if p.gps] if self.destination is not None else photos)
        except (OSError, ValueError, UnicodeError) as exc:
            self.message.setText(str(exc))
            return
        self.load_series(groups)
        self.source_note.setText(f"{path.name} · {len(photos)} zdjęć w raporcie · podgląd odczytowy")

    def load_series(self, groups):
        self.series = groups
        self.excluded.clear()
        self.assigned.clear()
        self.series_list.blockSignals(True)
        self.series_list.clear()
        for series in groups:
            count_label = "zdjęcie" if series.count == 1 else "zdjęcia" if series.count % 10 in (2, 3, 4) and series.count % 100 not in (12, 13, 14) else "zdjęć"
            item = QListWidgetItem(f"{series.span}  ·  {series.count} {count_label}")
            item.setSizeHint(QSize(0, 27))
            self.series_list.addItem(item)
        self.series_list.blockSignals(False)
        if groups:
            self.series_list.setCurrentRow(0)
        else:
            self.table.setRowCount(0)
            self.show_series(-1)

    def show_series(self, index):
        self.active_index = index
        series = self.series[index] if index >= 0 else Series("Brak zdjęć do weryfikacji", (), ())
        self.series_title.setText(f"{series.span}  ·  {series.count} zdjęć" if series.count else series.span)
        while self.choice_layout.count():
            widget = self.choice_layout.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        if hasattr(self, "choices"):
            self.choices.deleteLater()
        self.choices = QButtonGroup(self.choice_host)
        for candidate in series.candidates:
            radio = QRadioButton(candidate)
            self.choices.addButton(radio)
            self.choice_layout.addWidget(radio)
            radio.toggled.connect(self.update_status)
        if series.count and not series.candidates:
            self.choice_layout.addWidget(label("Brak propozycji w raporcie. Możesz wpisać adres ręcznie.", "muted"))

        self.table.blockSignals(True)
        self.table.setRowCount(series.count)
        for row, key in enumerate(series.names):
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            check.setData(ROLE, key)
            check.setCheckState(UNCHECKED if self.excluded.get(key) or key in self.assigned else CHECKED)
            self.table.setItem(row, 0, check)
            for column, value in ((1, key), (2, self.assigned.get(key, "—"))):
                item = QTableWidgetItem(value)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.table.setItem(row, column, item)
        self.table.blockSignals(False)
        self.update_status()

    def update_selection(self, item):
        if item.column() == 0:
            self.excluded[item.data(ROLE)] = item.checkState() == UNCHECKED
            self.update_status()

    def selected_keys(self):
        items = (self.table.item(row, 0) for row in range(self.table.rowCount()))
        return [item.data(ROLE) for item in items if item.checkState() == CHECKED]

    def update_status(self):
        count = len(self.selected_keys())
        self.quantity.setText(f"Zaznaczone zdjęcia: {count} z {self.table.rowCount()}")
        candidate = self.choices.checkedButton()
        self.confirm.setEnabled(bool(count and candidate))
        self.manual.setEnabled(bool(count))
        if candidate:
            self.message.setText(f"Wybrany adres: {candidate.text()}.")
        self.remaining.setText(f"Zdjęcia bez decyzji: {sum(item.count for item in self.series) - len(self.assigned)}")

    def apply_address(self):
        address = self.choices.checkedButton()
        if address is None:
            return
        self.assign(address.text())

    def enter_address(self):
        address, accepted = QInputDialog.getText(self, "Adres serii", "Podaj miejscowość, ulicę i numer.")
        if accepted:
            fields = tuple(field.strip() for field in address.split(","))
            if len(fields) != 3 or not all(fields):
                self.message.setText("Podaj miejscowość, ulicę i numer oddzielone przecinkami.")
                return
            self.assign(", ".join(fields))

    def assign(self, address):
        keys = self.selected_keys()
        self.assigned.update(dict.fromkeys(keys, address))
        self.message.setText(f"Przypisano {address} · liczba zdjęć: {len(keys)}.")
        self.show_series(self.active_index)


    def write_decisions(self):
        decisions = {name: address.split(", ") for name, address in self.assigned.items()}
        if not decisions:
            self.message.setText("Najpierw potwierdź adres przynajmniej jednej serii.")
            return
        try:
            self.destination.write_text(json.dumps(decisions, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Zapis decyzji", str(exc))
            return
        self.close()


def main(report=None, destination=None):
    app = QApplication([sys.argv[0]])
    window = Review(report, destination)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
