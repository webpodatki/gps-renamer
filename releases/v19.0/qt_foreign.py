# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""19.0: okno „Dane zagraniczne” — co można pobrać, ile to waży, gdzie leży na dysku i jak to usunąć."""
from pathlib import Path
from threading import Event, Thread
import tempfile
import time

from PySide6.QtCore import QObject, QPointF, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QProgressBar, QPushButton, QSizePolicy, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

import foreign_data as fd
from qt_help import help_button

STYLE = """
QDialog#foreign { background: #f4f5f6; }
QDialog#foreign QLabel, QDialog#foreign QCheckBox { background: transparent; }
QCheckBox::indicator { width: 14px; height: 14px; border: 1px solid #8a97a3; border-radius: 3px; background: white; }
QCheckBox::indicator:hover { border-color: #2f5d8a; }
QCheckBox::indicator:checked { background: #2f5d8a; border-color: #2f5d8a; image: url("%CHECK%"); }
QLabel#title { font-size: 13pt; font-weight: 600; color: #1d2733; }
QLabel#hint { color: #6a737c; }
QFrame#box { background: white; border: 1px solid #dde1e5; border-radius: 6px; }
QFrame#box QLabel { border: none; }
QTableWidget { background: white; border: 1px solid #dde1e5; border-radius: 6px; gridline-color: #eef0f2; }
QTableWidget::item { padding: 2px 8px; }
QHeaderView::section { background: #f7f8f9; border: none; border-bottom: 1px solid #dde1e5; padding: 6px 8px;
    color: #3a4450; font-weight: 600; }
QPushButton { padding: 5px 14px; border: 1px solid #c9d0d6; border-radius: 4px; background: white; color: #1d2733; }
QPushButton:hover { background: #f0f4f8; }
QPushButton:disabled { color: #b5bcc3; }
QPushButton#accent { font-weight: 600; color: white; background: #2f5d8a; border-color: #2f5d8a; padding: 7px 22px; }
QPushButton#accent:disabled { background: #c9d3dd; border-color: #c9d3dd; }
QPushButton#remove { border: none; background: transparent; color: #a12028; padding: 0 4px; }
QPushButton#remove:hover { text-decoration: underline; }
QLabel#onDisk { color: #1a7f37; }
QLabel#none { color: #8a939c; }
"""
SPELLINGS = (("local", "miejscowa: Kaunas"), ("pl", "polska: Kowno"), ("both", "obie: Kaunas (Kowno)"))


def mb(value):
    """„37 MB”, „1,2 GB” z liczby megabajtów."""
    if value >= 1000:
        return f"{value / 1000:.1f} GB".replace(".", ",")
    return f"{value:.0f} MB" if value >= 1 or not value else f"{value:.1f} MB".replace(".", ",")


def _check_mark():
    """Biały ptaszek pola wyboru narysowany w programie (arkusz stylów potrzebuje pliku)."""
    path = Path(tempfile.gettempdir()) / "gps_renamer_ptaszek.png"
    pix = QPixmap(28, 28)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(Qt.GlobalColor.white, 3.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline([QPointF(6, 15), QPointF(12, 21), QPointF(22, 8)])
    painter.end()
    pix.save(str(path))
    return path.as_posix()


class _Signals(QObject):
    progress = Signal(str, float, float)
    done = Signal(str)


class _Choice(QWidget):
    """Komórka tabeli: pole wyboru z wielkością albo „✔ na dysku” z przyciskiem „Usuń”."""

    def __init__(self, changed, remove):
        super().__init__()
        self.row = QHBoxLayout(self)
        self.row.setContentsMargins(8, 0, 6, 0)
        self.changed, self.remove = changed, remove
        self.box = None

    def show_state(self, download, disk, on_disk):
        while self.row.count():
            item = self.row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.box = None
        if on_disk:
            size, day = on_disk
            label = QLabel(f"✔ na dysku {mb(size / 1e6)}")
            label.setObjectName("onDisk")
            label.setToolTip(f"Pobrano {day:%d.%m.%Y}")
            self.row.addWidget(label)
            self.row.addStretch()
            remove = QPushButton("Usuń")
            remove.setObjectName("remove")
            remove.clicked.connect(self.remove)
            self.row.addWidget(remove)
        elif disk:
            self.box = QCheckBox(f"pobierze {mb(download)}, zajmie {mb(disk)}")
            self.box.toggled.connect(self.changed)
            self.row.addWidget(self.box)
            self.row.addStretch()
        else:
            label = QLabel("brak w zbiorze")
            label.setObjectName("none")
            self.row.addWidget(label)
            self.row.addStretch()


class ForeignDialog(QDialog):
    """settings() → dict ustawień użytkownika, save(klucz, wartość)."""

    def __init__(self, parent, settings, save, data=None, highlight=()):
        super().__init__(parent)
        self.setObjectName("foreign")
        self.setStyleSheet(STYLE.replace("%CHECK%", _check_mark()))
        self.setWindowTitle("GPS Renamer — Dane zagraniczne")
        self.settings, self.save = settings, save
        self.data = data or open_data(settings())
        self.highlight = tuple(highlight) or tuple(sorted(self.data.seen))
        self.cancel_event = None
        self.signals = _Signals()
        self.signals.progress.connect(self._progress)
        self.signals.done.connect(self._done)
        screen = self.screen().availableGeometry()  # przy skali 150% (1280×720) okno ma się zmieścić z paskiem tytułu
        self.resize(min(940, screen.width() - 20), min(700, screen.height() - 60))
        self.setMinimumSize(860, 520)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(9)

        title = QLabel("Adresy i nazwy miejsc poza Polską")
        title.setObjectName("title")
        outer.addWidget(title)
        outer.addWidget(self._hint(
            "Dla zdjęć z zagranicy program sam pobiera małe fragmenty: okolicę każdego miejsca. Cały kraj warto pobrać "
            "przed wyjazdem albo do pracy bez internetu. Zdjęcia nie są nigdzie wysyłane."))

        options = QHBoxLayout()
        self.auto = QCheckBox("Pobieraj okolice zdjęć automatycznie")
        self.auto.setChecked(bool(settings().get("foreign_auto", True)))
        self.auto.setToolTip("Adresy: zwykle poniżej 1 MB na miejsce. Gdzie adresów nie ma, nazwy ulic i jezior: 5–50 MB pobierania.\n"
                             "W nowym kraju dochodzi spis zbioru (kilka–kilkanaście MB, raz). Na dysku zostaje ułamek tego.")
        self.auto.toggled.connect(lambda on: self.save("foreign_auto", bool(on)))
        options.addWidget(self.auto)
        options.addStretch()
        options.addWidget(QLabel("Pisownia miejscowości"))
        self.spelling = QComboBox()
        for value, text in SPELLINGS:
            self.spelling.addItem(text, value)
        self.spelling.setCurrentIndex(max(0, self.spelling.findData(settings().get("foreign_spelling", "local"))))
        self.spelling.currentIndexChanged.connect(self._spelling_changed)
        options.addWidget(self.spelling)
        outer.addLayout(options)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Szukaj kraju…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        outer.addWidget(self.search)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Kraj", "Adresy z numerami domów (rejestr państwowy)",
                                              "Nazwy ulic, miejscowości, jezior, szczytów"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(True)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 230)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        outer.addWidget(self.table, 1)

        pick = QHBoxLayout()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        pick.addWidget(self.summary, 1)
        self.stop = QPushButton("Przerwij")
        self.stop.clicked.connect(self._stop)
        self.stop.hide()
        pick.addWidget(self.stop)
        self.start = QPushButton("Pobierz wybrane")
        self.start.setObjectName("accent")
        self.start.clicked.connect(self.download)
        pick.addWidget(self.start)
        outer.addLayout(pick)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.hide()
        outer.addWidget(self.bar)

        box = QFrame()
        box.setObjectName("box")
        col = QVBoxLayout(box)
        col.setContentsMargins(12, 9, 12, 9)
        col.setSpacing(6)
        row = QHBoxLayout()
        row.addWidget(QLabel("<b>Katalog na dysku</b>"))
        self.path_label = QLabel()
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.path_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.path_label, 1)
        col.addLayout(row)
        row = QHBoxLayout()
        self.used_label = QLabel()
        self.used_label.setObjectName("hint")
        row.addWidget(self.used_label, 1)
        self.clear_areas = QPushButton("Wyczyść okolice zdjęć")
        self.clear_areas.clicked.connect(self._clear_areas)
        self.move_folder = QPushButton("Zmień katalog…")
        self.move_folder.clicked.connect(self._choose_folder)
        self.open_folder = QPushButton("Otwórz katalog")
        self.open_folder.clicked.connect(self._open_folder)
        for control in (self.clear_areas, self.move_folder, self.open_folder):
            row.addWidget(control)
        col.addLayout(row)
        outer.addWidget(box)

        bottom = QHBoxLayout()
        bottom.addWidget(self._hint("Źródło: Overture Maps (rejestry państwowe; nazwy © współtwórcy OpenStreetMap). "
                                    "Wielkości są przybliżone; dokładną program poda po rozpoczęciu pobierania."), 1)
        close = QPushButton("Zamknij")
        close.clicked.connect(self.reject)
        bottom.addWidget(help_button(self, "Zdjęcia z zagranicy"))
        bottom.addWidget(close)
        outer.addLayout(bottom)
        self.cells = {}
        self.fill()

    @staticmethod
    def _hint(text):
        label = QLabel(text)
        label.setObjectName("hint")
        label.setWordWrap(True)
        return label

    # ------------------------------------------------------------------ tabela
    def fill(self):
        """Kraje: najpierw z zaznaczonych zdjęć i pobrane, potem alfabetycznie."""
        on_disk = {(code, what): (size, day) for code, what, size, day in self.data.downloaded()}
        first = [code for code in fd.COUNTRIES if code in self.highlight]
        first += [code for code in fd.COUNTRIES if code not in first and any(c == code for c, _w in on_disk)]
        order = first + [code for code in fd.COUNTRIES if code not in first]
        chosen = set(self.chosen())
        self.table.setRowCount(len(order))
        self.cells = {}
        for index, code in enumerate(order):
            name, addr_get, addr_disk, names_get, names_disk = fd.COUNTRIES[code]
            note = fd.NOTES.get(code)
            text = name + (" · Twoje zdjęcia" if code in self.highlight else f" · {note}" if note else "")
            item = QTableWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.table.setItem(index, 0, item)
            for column, what, download, disk in ((1, "adresy", addr_get, addr_disk), (2, "nazwy", names_get, names_disk)):
                cell = _Choice(self._changed, lambda _c=False, c=code, w=what: self._remove(c, w))
                cell.show_state(download, disk, on_disk.get((code, what)))
                self.cells[(code, what)] = cell
                if cell.box is not None and (code, what) in chosen:
                    cell.box.setChecked(True)
                self.table.setCellWidget(index, column, cell)
        self._filter()
        self._changed()
        self._show_folder()

    def _filter(self, *_):
        wanted = self.search.text().strip().casefold()
        for index in range(self.table.rowCount()):
            name = self.table.item(index, 0).data(Qt.ItemDataRole.UserRole)
            self.table.setRowHidden(index, bool(wanted) and wanted not in name.casefold())

    def chosen(self):
        return [key for key, cell in getattr(self, "cells", {}).items() if cell.box is not None and cell.box.isChecked()]

    @staticmethod
    def weight(code, what):
        """(pobieranie, dysk) w MB — z tabeli."""
        row = fd.COUNTRIES[code]
        return (row[1], row[2]) if what == "adresy" else (row[3], row[4])

    def _changed(self, *_):
        if self.cancel_event is not None:
            return
        chosen = self.chosen()
        self.start.setEnabled(bool(chosen))
        free = self._free()
        if not chosen:
            self.summary.setText(f"Zaznacz, co pobrać. Wolne miejsce na dysku: {mb(free)}.")
            return
        download = sum(self.weight(*key)[0] for key in chosen)
        disk = sum(self.weight(*key)[1] for key in chosen)
        text = f"<b>Pobierze ok. {mb(download)}, na dysku zajmie ok. {mb(disk)}.</b> Wolne miejsce: {mb(free)}."
        if disk >= fd.WARN_MB:
            text += " <span style='color:#b35900'>To duży zestaw.</span>"
        self.summary.setText(text)

    def _free(self):
        try:
            return self.data.free() / 1e6
        except OSError:
            return 0

    # ------------------------------------------------------------------ pobieranie
    def download(self):
        chosen = self.chosen()
        if not chosen or self.cancel_event is not None:
            return
        disk = sum(self.weight(*key)[1] for key in chosen)
        free = self._free()
        if disk * 1.6 + 200 > free:  # w trakcie zapisu potrzebna jest też kopia robocza
            QMessageBox.warning(self, "Za mało miejsca", f"Potrzeba ok. {mb(disk * 1.6 + 200)} wolnego miejsca (razem z plikiem "
                                f"roboczym), a na tym dysku jest {mb(free)}. Wybierz mniej albo zmień katalog.")
            return
        if disk >= fd.WARN_MB and QMessageBox.question(
                self, "Duży zestaw danych", f"Na dysku przybędzie ok. {mb(disk)} danych w katalogu\n{self.data.folder}\n\n"
                "Pobrać? Do zwykłej pracy wystarczą okolice zdjęć, które program pobiera sam.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.cancel_event = Event()
        self._busy(True)
        cancel, data, signals = self.cancel_event, self.data, self.signals

        def work():
            message, ready = "", []
            try:
                for code, what in chosen:
                    label = f"{fd.COUNTRIES[code][0]} · {what}"
                    signals.progress.emit(f"{label}: sprawdzam wielkość…", 0, 0)
                    plan = data.plan(code, what)
                    last = [0.0]

                    def step(done, total, label=label, last=last):
                        now = time.monotonic()
                        if now - last[0] > 0.2 or done >= total:
                            last[0] = now
                            signals.progress.emit(label, done / 1e6, total / 1e6)
                    data.download_country(code, what, step, cancel.is_set, plan)
                    ready.append(label)
                message = "Pobrano: " + ", ".join(ready) + "."
            except fd.Cancelled:
                message = "Przerwano. " + (f"Pobrano: {', '.join(ready)}." if ready else "Nic nie zostało na dysku.")
            except Exception as exc:  # noqa: BLE001 — okno musi odzyskać przyciski po każdym błędzie
                message = f"Nie udało się pobrać ({exc}). " + (f"Pobrano: {', '.join(ready)}." if ready else "Spróbuj później.")
            signals.done.emit(message)
        Thread(target=work, daemon=True).start()

    def _busy(self, on):
        for control in (self.table, self.move_folder, self.clear_areas):
            control.setEnabled(not on)
        self.start.setVisible(not on)
        self.stop.setVisible(on)
        self.stop.setEnabled(True)
        self.bar.setVisible(on)
        self.bar.setRange(0, 0)

    def _progress(self, label, done, total):
        if total:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(1000 * done / total))
            self.summary.setText(f"<b>{label}</b>: {done:.0f} z {total:.0f} MB")
        else:
            self.bar.setRange(0, 0)
            self.summary.setText(f"<b>{label}</b>")

    def _done(self, message):
        self.cancel_event = None
        self._busy(False)
        self.fill()
        self.summary.setText(message)

    def _stop(self):
        if self.cancel_event is not None:
            self.cancel_event.set()
            self.stop.setEnabled(False)
            self.summary.setText("Przerywam…")

    # ------------------------------------------------------------------ katalog
    def _show_folder(self):
        self.path_label.setText(str(self.data.folder))
        self.path_label.setToolTip(str(self.data.folder))
        total, areas, index = (value / 1e6 for value in self.data.used())
        self.used_label.setText(f"Zajęte: {mb(total)} (całe kraje {mb(max(0, total - areas - index))}, "
                                f"okolice zdjęć {mb(areas)}, spis zbioru {mb(index)})")
        self.clear_areas.setEnabled(areas > 0)

    def _open_folder(self):
        self.data.write_readme()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data.folder)))

    def _choose_folder(self):
        chosen = QFileDialog.getExistingDirectory(self, "Katalog na dane zagraniczne", str(self.data.folder.parent))
        if chosen:
            self.use_folder(Path(chosen))

    def use_folder(self, chosen):
        """Nowy katalog; pliki ze starego zostają na miejscu i program o tym mówi."""
        folder = chosen if chosen.name == "Dane zagraniczne" else chosen / "Dane zagraniczne"
        old, had = self.data.folder, bool(self.data.downloaded())
        if folder == old:
            return
        self.save("foreign_folder", str(folder))
        self.data = fd.ForeignData(folder)
        self.fill()
        if had:
            self.summary.setText(f"Wcześniej pobrane pliki zostały w: {old}. Możesz je przenieść do nowego katalogu.")

    def _remove(self, code, what):
        if self.cancel_event is not None:
            return
        try:
            self.data.remove(code, what)
        except OSError:
            self.summary.setText("Plik jest teraz używany. Zamknij okno „Sprawdź i zmień nazwy” i spróbuj ponownie.")
            return
        self.fill()

    def _clear_areas(self):
        try:
            self.data.clear_areas()
        except OSError:
            self.summary.setText("Plik jest teraz używany. Spróbuj za chwilę.")
            return
        self._show_folder()

    def _spelling_changed(self, *_):
        value = self.spelling.currentData()
        self.save("foreign_spelling", value)
        fd.set_spelling(value)

    def reject(self):
        if self.cancel_event is not None:
            self._stop()  # pobieranie kończy się samo; plik niedokończony znika
        super().reject()


def open_data(settings):
    """ForeignData według ustawień użytkownika (katalog, automatyczne pobieranie, pisownia)."""
    return fd.from_settings(settings)
