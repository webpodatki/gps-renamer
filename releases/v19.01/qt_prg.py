# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""19.01: okno „Adresy w Polsce” — z kiedy są pobrane województwa (PRG), czy są nowsze i przycisk Odśwież."""
from datetime import date, datetime
from threading import Event, Thread

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QProgressBar,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

import prg_regions as prg
from qt_foreign import STYLE, _check_mark
from qt_help import help_button


def day(text):
    return datetime.fromisoformat(text).astimezone().strftime("%d.%m.%Y")


class _Signals(QObject):
    checked = Signal(dict, int)
    status = Signal(str)
    done = Signal(str)


def find_newer(folder, cancelled=lambda: False):
    """({kod: True/False/None}, liczba województw, których nie udało się sprawdzić)."""
    states, failed = {}, 0
    for code, path in prg.downloaded_regions(folder).items():
        if cancelled():
            break
        try:
            states[code] = prg.is_newer_package(prg.local_info(path), prg.remote_info(code))
        except (OSError, ValueError):
            failed += 1
    return states, failed


class PrgDialog(QDialog):
    """busy() → True, gdy trwa analiza (bazy są wtedy używane)."""

    def __init__(self, parent, folder, settings, save, busy=lambda: False, states=None):
        super().__init__(parent)
        self.setObjectName("foreign")
        self.setStyleSheet(STYLE.replace("%CHECK%", _check_mark()))
        self.setWindowTitle("GPS Renamer — Adresy w Polsce (PRG)")
        self.folder, self.save, self.busy = folder, save, busy
        self.states = dict(states or {})
        self.cancel_event = None
        self.signals = _Signals()
        self.signals.checked.connect(self._checked)
        self.signals.status.connect(lambda text: self.summary.setText(text))
        self.signals.done.connect(self._done)
        self.resize(700, 440)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(9)
        title = QLabel("Adresy z rejestru państwowego (PRG)")
        title.setObjectName("title")
        outer.addWidget(title)
        hint = QLabel("Województwo pobiera się samo, gdy pierwszy raz analizujesz zdjęcia z jego terenu. "
                      "Odśwież je, gdy brakuje nowych ulic albo budynków. Stare dane działają, dopóki nowe nie są gotowe.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        outer.addWidget(hint)
        self.auto = QCheckBox("Raz w miesiącu sprawdzaj, czy są nowsze dane (bez pobierania)")
        self.auto.setChecked(bool(settings().get("prg_check", True)))
        self.auto.toggled.connect(lambda on: self.save("prg_check", bool(on)))
        outer.addWidget(self.auto)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Województwo", "Pobrano", "Stan", ""])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        header = self.table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        for column, width in ((0, 210), (1, 110), (3, 120)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(column, width)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        outer.addWidget(self.table, 1)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setRange(0, 0)
        self.bar.hide()
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        outer.addWidget(self.summary)
        outer.addWidget(self.bar)
        row = QHBoxLayout()
        self.check = QPushButton("Sprawdź teraz")
        self.check.clicked.connect(self.check_now)
        row.addWidget(self.check)
        row.addWidget(help_button(self, "Adresy w Polsce"))
        row.addStretch(1)
        self.close_button = QPushButton("Zamknij")
        self.close_button.clicked.connect(self.reject)
        row.addWidget(self.close_button)
        self.stop = QPushButton("Przerwij")
        self.stop.clicked.connect(self._stop)
        self.stop.hide()
        row.addWidget(self.stop)
        self.all = QPushButton("Odśwież wszystkie nowsze")
        self.all.setObjectName("accent")
        self.all.clicked.connect(lambda: self.refresh([code for code, newer in self.states.items() if newer]))
        row.addWidget(self.all)
        outer.addLayout(row)
        self.fill()

    def fill(self):
        regions = prg.downloaded_regions(self.folder)
        self.table.setRowCount(len(regions))
        for index, (code, path) in enumerate(regions.items()):
            newer = self.states.get(code, "")
            state = {True: "są nowsze dane", False: "✔ aktualne", None: "serwer nie podaje daty"}.get(newer, "nie sprawdzono")
            for column, text in enumerate((prg.REGION_NAMES[code], day(prg.local_info(path)["downloaded"]), state)):
                self.table.setItem(index, column, QTableWidgetItem(text))
            button = QPushButton("Odśwież")
            button.setAutoDefault(False)
            button.clicked.connect(lambda _c=False, c=code: self.refresh([c]))
            self.table.setCellWidget(index, 3, button)
        if not regions:
            self.summary.setText("Nie ma jeszcze pobranych województw.")
        self.check.setEnabled(bool(regions))
        self.all.setVisible(any(self.states.values()))

    def _run(self, work):
        self.cancel_event = Event()
        for control in (self.table, self.check, self.all, self.close_button):
            control.setEnabled(False)
        self.stop.setEnabled(True)
        self.stop.show()
        self.bar.show()
        Thread(target=work, args=(self.cancel_event, self.signals, self.folder), daemon=True).start()

    def check_now(self):
        if self.cancel_event is not None:
            return
        self.summary.setText("Sprawdzam daty paczek w GUGiK…")

        def work(cancel, signals, folder):
            signals.checked.emit(*find_newer(folder, cancel.is_set))
        self._run(work)

    def _checked(self, states, failed):
        self.states.update(states)
        if states:
            self.save("prg_check_date", date.today().isoformat())
        newer = sum(1 for value in states.values() if value)
        text = (f"Nowsze dane: {newer} z {len(states)}." if newer else
                "Masz aktualne dane." if states and all(value is False for value in states.values()) else "")
        if failed:
            text += f" Nie udało się sprawdzić: {failed}. Spróbuj później."
        self._done(text.strip())

    def refresh(self, codes):
        if self.cancel_event is not None or not codes:
            return
        if self.busy():
            self.summary.setText("Trwa analiza zdjęć, która korzysta z tych danych. Odśwież po jej zakończeniu.")
            return

        def work(cancel, signals, folder):
            ready = []
            try:
                for code in codes:
                    prg.ensure_region(folder, code, signals.status.emit, cancel.is_set, refresh=True)
                    self.states[code] = False
                    ready.append(prg.REGION_NAMES[code])
                message = "Odświeżono: " + ", ".join(ready) + ". Uruchom analizę ponownie, aby użyć nowych adresów."
            except InterruptedError:
                message = "Przerwano. Dotychczasowe dane zostały bez zmian."
            except PermissionError:
                message = "Plik jest teraz używany. Zamknij okno „Sprawdź i zmień nazwy” i spróbuj ponownie."
            except Exception as exc:  # noqa: BLE001 — okno musi odzyskać przyciski po każdym błędzie
                message = f"Nie udało się odświeżyć ({exc}). Dotychczasowe dane zostały bez zmian."
            if ready and not message.startswith("Odświeżono"):
                message = f"Odświeżono: {', '.join(ready)}. Reszta: {message}"
            signals.done.emit(message)
        self._run(work)

    def _done(self, message):
        self.cancel_event = None
        for control in (self.table, self.check, self.all, self.close_button):
            control.setEnabled(True)
        self.stop.hide()
        self.bar.hide()
        self.summary.setText(message)
        self.fill()

    def _stop(self):
        if self.cancel_event is not None:
            self.cancel_event.set()
            self.stop.setEnabled(False)
            self.summary.setText("Przerywam…")

    def reject(self):
        self._stop()  # niedokończone pobieranie znika samo, stara baza zostaje
        super().reject()
