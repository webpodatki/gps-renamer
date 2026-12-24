# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""16.0: okno „Historia wycieczek” — wszystkie trasy ze wszystkich kolekcji (Strava, Google, zegarek…),
pogrupowane po miesiącach, z sumami (liczba, km, godziny), wyszukiwaniem, filtrem źródła i roku,
podglądem śladu i mapą. Dane tras (czas, dystans) są zapamiętywane w pliku podręcznym, więc tylko
pierwsze otwarcie dużego archiwum trwa dłużej (liczenie w tle)."""
import json
import re
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path
from threading import Thread

from PySide6.QtCore import QDate, QSignalBlocker, Qt, QTimer, QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDateEdit, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout)

from qt_help import help_button

try:  # mapa w oknie (jak w oknie Sprawdź); bez Qt WebEngine — prosty podgląd śladu
    from PySide6.QtWebEngineCore import QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError:  # pragma: no cover
    QWebEngineView = None

MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień",
          "październik", "listopad", "grudzień"]
KINDS = {"walk": "spacer", "hike": "wędrówka", "run": "bieg", "ride": "rower", "e-bike ride": "rower el.",
         "walking": "spacer", "hiking": "wędrówka", "running": "bieg", "biking": "rower", "cycling": "rower",
         "virtualride": "rower", "ebikeride": "rower el.", "road biking": "rower", "mountain biking": "rower",
         "trail running": "bieg", "nordicski": "narty", "nordic walking": "nordic walking"}


def describe(path):
    """(rodzaj, nazwa) z nazwy pliku po imporcie archiwum: „Strava - 2026-12-13 - Walk - Bażantarnia (123)”."""
    stem = Path(path).stem
    parts = [part.strip() for part in stem.split(" - ")]
    if parts and parts[0] in ("Strava", "Google Fit", "Intervals", "Polar"):
        parts = parts[1:]
    if parts and re.fullmatch(r"\d{4}-\d{2}-\d{2}", parts[0]):
        parts = parts[1:]
    kind = ""
    if len(parts) > 1:
        kind, parts = parts[0], parts[1:]
    else:
        match = re.search(r"_([A-Z_]+)$", stem)  # Google Takeout: …_WALKING
        if match:
            kind = match.group(1).replace("_", " ")
    kind = KINDS.get(kind.casefold(), kind.casefold())
    name = re.sub(r"\s*\(i?\d+\)$", "", " - ".join(parts)) or stem
    return kind, name


def track_summary(path):
    """{start, end, km, source, line} — pełny odczyt pliku trasy."""
    from gpx_track import Track, track_source
    track = Track.from_file(path)
    return {"start": f"{track.points[0][0]:%Y-%m-%dT%H:%M:%S}", "end": f"{track.points[-1][0]:%Y-%m-%dT%H:%M:%S}",
            "km": round(track.length_m() / 1000, 2), "source": track_source(path),
            "line": [(round(lat, 5), round(lon, 5)) for _t, lat, lon in track.thinned(40)][:400]}


class HistoryCache:
    """Plik podręczny (JSON): ścieżka → dane trasy, ważne dopóki plik ma ten sam rozmiar i datę zmiany."""

    def __init__(self, path):
        self.path = Path(path) if path else None
        self.data = {}
        if self.path and self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self.data = {}

    @staticmethod
    def _stamp(path):
        stat = Path(path).stat()
        return f"{stat.st_size}:{int(stat.st_mtime)}"

    def get(self, path):
        entry = self.data.get(str(path))
        try:
            return entry if entry and entry.get("stamp") == self._stamp(path) else None
        except OSError:
            return None

    def compute(self, path):
        entry = self.get(path)
        if entry is None:
            try:
                entry = track_summary(path)
            except Exception:
                entry = {"start": "", "end": "", "km": 0.0, "source": "", "line": [], "error": True}
            try:
                entry["stamp"] = self._stamp(path)
            except OSError:
                entry["stamp"] = ""
            self.data[str(path)] = entry
        return entry

    def save(self):
        if self.path:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
            except OSError:
                pass


def history_rows(files, cache):
    """Wiersze historii (posortowane od najnowszej): path, start (datetime), end, km, source, kind, name."""
    rows = []
    for path in files:
        entry = cache.get(path)
        if not entry or entry.get("error") or not entry.get("start"):
            continue
        kind, name = describe(path)
        rows.append({"path": str(path), "start": datetime.fromisoformat(entry["start"]),
                     "end": datetime.fromisoformat(entry["end"]) if entry.get("end") else None,
                     "km": float(entry.get("km") or 0), "source": entry.get("source", ""), "kind": kind,
                     "name": name, "line": entry.get("line") or []})
    rows.sort(key=lambda row: row["start"], reverse=True)
    return rows


def totals(rows):
    hours = sum((row["end"] - row["start"]).total_seconds() for row in rows if row["end"]) / 3600
    return len(rows), sum(row["km"] for row in rows), hours


def _fmt_totals(count, km, hours):
    return (f"{count} {'wycieczka' if count == 1 else 'wycieczki' if 1 < count % 10 < 5 and count // 10 % 10 != 1 else 'wycieczek'}"
            f" · {km:.1f} km · {int(hours)} h {int(hours * 60) % 60:02d} min").replace(".", ",", 1)


class HistoryDialog(QDialog):
    """Historia wycieczek. selected — ścieżki wybrane do wczytania (po „Wczytaj zaznaczone” w oknie tras)."""

    def __init__(self, parent, files, cache_path, styles=None):
        super().__init__(parent)
        from qt_home import TRACKS_STYLE, _TrackPreview
        self.setWindowTitle("Historia wycieczek")
        self.setMinimumSize(1100, 640)
        self.setStyleSheet(TRACKS_STYLE + "QTableWidget::item:selected { background: #e6eef6; color: #1f4870; }")
        self.files = list(dict.fromkeys(str(path) for path in files))
        self.cache = HistoryCache(cache_path)
        self.styles = styles or {}
        self.selected = []
        self.rows = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 14, 18, 12)
        outer.setSpacing(10)
        head = QHBoxLayout()
        title = QLabel("<b>Historia wycieczek</b>")
        head.addWidget(title)
        head.addStretch(1)
        self.summary = QLabel()
        head.addWidget(self.summary)
        outer.addLayout(head)
        filters = QHBoxLayout()
        filters.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Szukaj: nazwa, data (np. Bażantarnia, 2026-12)")
        self.search.textChanged.connect(lambda _t: self._fill())
        filters.addWidget(self.search, 1)
        self.source = QComboBox()
        self.kind = QComboBox()  # rodzaj aktywności: spacer, rower, bieg…
        self.year = QComboBox()
        for combo in (self.kind, self.source, self.year):
            combo.setMinimumWidth(130)
            combo.activated.connect(lambda _i: self._fill())
            filters.addWidget(combo)
        self.period = QCheckBox("Okres od")
        self.period.toggled.connect(lambda _on: self._fill())
        filters.addWidget(self.period)
        self.date_from, self.date_to = QDateEdit(), QDateEdit()
        today = QDate.currentDate()
        self.date_from.setDate(today.addMonths(-1))
        self.date_to.setDate(today)
        for index, edit in enumerate((self.date_from, self.date_to)):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
            edit.dateChanged.connect(lambda _d: (self.period.setChecked(True), self._fill()))
            if index:
                filters.addWidget(QLabel("do"))
            filters.addWidget(edit)
        outer.addLayout(filters)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Data", "Nazwa", "Rodzaj", "Źródło", "Czas", "Dystans"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for column in (0, 2, 3, 4, 5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._preview)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(self.table)
        self.map_view = None
        self._map_file = Path(tempfile.gettempdir()) / "GPS_Renamer_historia_mapa.html"
        if QWebEngineView is not None:  # 16.0: zaznaczone wycieczki na mapie w oknie
            self.map_view = QWebEngineView()
            self.map_view.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
                                                  True)
            self.map_view.setMinimumWidth(380)
            split.addWidget(self.map_view)
            self.preview = None
        else:
            self.preview = _TrackPreview()
            split.addWidget(self.preview)
        split.setSizes([640, 460])
        outer.addWidget(split, 1)
        self._map_timer = QTimer(self)
        self._map_timer.setSingleShot(True)
        self._map_timer.timeout.connect(self._update_map)
        buttons = QHBoxLayout()
        self.status = QLabel()
        self.status.setStyleSheet("color: #6a737c;")
        buttons.addWidget(self.status, 1)
        self.map_btn = QPushButton("Mapa w przeglądarce ↗")
        self.map_btn.clicked.connect(self._show_map)
        close = QPushButton("Zamknij")
        close.clicked.connect(self.reject)
        self.load_btn = QPushButton("Wczytaj zaznaczone do analizy")
        self.load_btn.setObjectName("accent")
        self.load_btn.clicked.connect(self._load)
        for control in (help_button(self, "Historia wycieczek"), self.map_btn, close, self.load_btn):
            control.setMinimumWidth(130)
            buttons.addWidget(control)
        outer.addLayout(buttons)
        self._state = {"done": 0, "finished": False}
        missing = [path for path in self.files if self.cache.get(path) is None]
        if missing:
            Thread(target=self._work, args=(missing,), daemon=True).start()
            QTimer.singleShot(300, self._poll)
        else:
            self._state["finished"] = True
            self._reload()

    # ---------------------------------------------------------------- liczenie w tle
    def _work(self, paths):
        for path in paths:
            self.cache.compute(path)
            self._state["done"] += 1
        self.cache.save()
        self._state["finished"] = True

    def _poll(self):
        if not self.isVisible() and self._state["done"] == 0:
            QTimer.singleShot(300, self._poll)
            return
        missing = len(self.files) - sum(1 for p in self.files if p in self.cache.data)
        if not self._state["finished"]:
            self.status.setText(f"Liczę trasy · {len(self.files) - missing} z {len(self.files)}…")
            if self._state["done"] % 25 == 0:
                self._reload()
            QTimer.singleShot(400, self._poll)
            return
        self._reload()

    # ---------------------------------------------------------------- lista
    def _reload(self):
        self.rows = history_rows(self.files, self.cache)
        for combo, values, first in ((self.source, sorted({r["source"] for r in self.rows if r["source"]}),
                                      "Wszystkie źródła"),
                                     (self.kind, sorted({r["kind"] for r in self.rows if r["kind"]}),
                                      "Wszystkie rodzaje"),
                                     (self.year, sorted({f"{r['start']:%Y}" for r in self.rows}, reverse=True),
                                      "Wszystkie lata")):
            current = combo.currentText()
            with QSignalBlocker(combo):
                combo.clear()
                combo.addItems([first, *values])
                if current in values:
                    combo.setCurrentText(current)
        self.status.setText(f"Tras w kolekcjach: {len(self.files)}" if self._state["finished"] else self.status.text())
        self._fill()

    def _visible(self):
        text = self.search.text().strip().casefold()
        source = self.source.currentText() if self.source.currentIndex() > 0 else ""
        year = self.year.currentText() if self.year.currentIndex() > 0 else ""
        kind = self.kind.currentText() if self.kind.currentIndex() > 0 else ""
        first = self.date_from.date().toString("yyyy-MM-dd") if self.period.isChecked() else ""
        last = self.date_to.date().toString("yyyy-MM-dd") if self.period.isChecked() else ""
        out = []
        for row in self.rows:
            if source and row["source"] != source or year and f"{row['start']:%Y}" != year:
                continue
            day = f"{row['start']:%Y-%m-%d}"
            if kind and row["kind"] != kind or first and not first <= day <= last:
                continue
            if text and text not in f"{row['start']:%Y-%m-%d} {row['name']} {row['kind']} {row['source']}".casefold():
                continue
            out.append(row)
        return out

    def _fill(self):
        rows = self._visible()
        self.summary.setText(_fmt_totals(*totals(rows)) if rows else "")
        months = {}
        for row in rows:
            months.setdefault((row["start"].year, row["start"].month), []).append(row)
        with QSignalBlocker(self.table):
            self.table.clearContents()
            self.table.setRowCount(len(rows) + len(months))
            index = 0
            for (year, month), items in months.items():
                header = QTableWidgetItem(f"{MONTHS[month - 1]} {year}  ·  " + _fmt_totals(*totals(items)))
                header.setFlags(Qt.ItemFlag.ItemIsEnabled)
                header.setForeground(QColor("#2f5d8a"))
                font = header.font()
                font.setBold(True)
                header.setFont(font)
                self.table.setItem(index, 0, header)
                self.table.setSpan(index, 0, 1, 6)
                index += 1
                for row in items:
                    span = f"{row['start']:%H:%M}" + (f"–{row['end']:%H:%M}" if row["end"] else "")
                    values = [f"{row['start']:%Y-%m-%d}", row["name"], row["kind"], row["source"], span,
                              f"{row['km']:.1f} km".replace(".", ",")]
                    for column, value in enumerate(values):
                        cell = QTableWidgetItem(value)
                        cell.setToolTip(row["path"])
                        cell.setData(Qt.ItemDataRole.UserRole, row["path"])
                        if column == 5:
                            cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                        self.table.setItem(index, column, cell)
                    index += 1
        self._preview()

    def _chosen(self):
        paths = []
        for item in self.table.selectedItems():
            path = item.data(Qt.ItemDataRole.UserRole)
            if path and path not in paths:
                paths.append(path)
        return paths

    def _lines(self, paths):
        from gpx_track import default_styles
        styles = default_styles(paths, self.styles)
        by_path = {row["path"]: row for row in self.rows}
        return [(styles[p]["color"], styles[p]["dash"], by_path[p]["line"]) for p in paths if p in by_path]

    def _preview(self):
        paths = self._chosen()
        if self.preview is not None:
            self.preview.lines = self._lines(paths)
            self.preview.update()
        else:
            self._map_timer.start(250)
        self.load_btn.setEnabled(bool(paths))
        self.map_btn.setEnabled(bool(paths))
        if paths:
            chosen = [row for row in self.rows if row["path"] in paths]
            self.status.setText("Zaznaczone: " + _fmt_totals(*totals(chosen)))

    def _map_html(self):
        from view_map import build_route_html
        by_path = {row["path"]: row for row in self.rows}
        paths = [p for p in self._chosen() if p in by_path]
        tracks = [{"name": f"{by_path[p]['start']:%Y-%m-%d} {by_path[p]['name']}", "color": color, "dash": dash,
                   "points": line} for p, (color, dash, line) in zip(paths, self._lines(paths))]
        return build_route_html({}, track=tracks, title="GPS Renamer — historia wycieczek")

    def _update_map(self):
        if self.map_view is None:
            return
        if not self._chosen():
            self.map_view.setHtml("<p style='font:13px sans-serif;color:#666;padding:20px'>"
                                  "Zaznacz wycieczkę (albo kilka z Ctrl), aby zobaczyć ją na mapie.</p>")
            return
        try:
            self._map_file.write_text(self._map_html(), encoding="utf-8")
        except OSError:
            return
        bridge = getattr(self, "_bridge", None)
        if bridge is None:  # strona z http://127.0.0.1 — wtedy działa też podkład OpenStreetMap (jak w oknie Sprawdź)
            try:
                from map_bridge import MapBridge
                bridge = self._bridge = MapBridge()
                bridge.start()
            except Exception:
                bridge = self._bridge = False
        if bridge:
            self.map_view.setUrl(QUrl(bridge.serve_page(self._map_html())))
        else:
            self.map_view.setUrl(QUrl.fromLocalFile(str(self._map_file)))

    def _show_map(self):
        html = self._map_html()
        handle = tempfile.NamedTemporaryFile("w", suffix=".html", prefix="historia_", delete=False, encoding="utf-8")
        with handle:
            handle.write(html)
        webbrowser.open(Path(handle.name).as_uri())

    def _load(self):
        self.selected = self._chosen()
        self.accept()

    def done(self, result):
        bridge = getattr(self, "_bridge", None)
        if bridge:
            try:
                bridge.stop()
            except Exception:
                pass
        super().done(result)
