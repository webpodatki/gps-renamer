# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""19.01: okno „Nowa wersja” — opis zmian, pobranie instalatora po zgodzie i uruchomienie go."""
from threading import Event, Thread
import time

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout

import update_check


class _Signals(QObject):
    progress = Signal(float, float)
    done = Signal(object, str)


class UpdateDialog(QDialog):
    """Niemodalne: podczas pobierania można dalej pracować.

    blocked() → powód, dla którego nie wolno teraz zamknąć programu („” = wolno); quit() zamyka program."""

    def __init__(self, parent, release, current, user_agent, blocked, quit_app, skip):
        super().__init__(parent)
        self.release, self.user_agent = release, user_agent
        self.blocked, self.quit_app = blocked, quit_app
        self.cancel_event, self.setup = None, None
        self.signals = _Signals()
        self.signals.progress.connect(self._progress)
        self.signals.done.connect(self._done)
        self.setWindowTitle("Nowa wersja GPS Renamera")
        self.resize(640, 480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 14)
        layout.setSpacing(10)
        title = QLabel(f"<b style='font-size:13pt'>Jest nowa wersja {release.version}</b> (masz {current})")
        layout.addWidget(title)
        notes = QTextBrowser()
        notes.setOpenExternalLinks(True)
        notes.setMarkdown(release.notes or "Opis zmian jest na stronie wydania.")
        layout.addWidget(notes, 1)
        self.can_install = bool(release.setup_url) and update_check.installed_by_setup()
        if self.can_install:
            text = (f"Program pobierze instalator (ok. {release.size / 1e6:.0f} MB) i sprawdzi, czy plik jest nienaruszony. "
                    "Ustawienia, bazy adresów i projekty zostaną.")
        elif release.setup_url:
            text = "Używasz wersji bez instalacji. Nową paczkę portable.zip pobierz ze strony wydania i rozpakuj."
        else:
            text = "Tej wersji nie da się pobrać z programu. Pobierz ją ze strony wydania."
        self.status = QLabel(text)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(self.status.fontMetrics().lineSpacing() * 2 + 4)
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.hide()
        layout.addWidget(self.bar)
        row = QHBoxLayout()
        self.skip = QPushButton("Pomiń tę wersję")
        self.skip.setToolTip("Program nie będzie o niej przypominał. Znajdziesz ją w oknie „O programie”.")
        self.skip.clicked.connect(lambda: (skip(release.version), self.close()))
        row.addWidget(self.skip)
        page = QPushButton("Strona wydania ↗")
        page.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(release.url)))
        row.addWidget(page)
        row.addStretch(1)
        self.later = QPushButton("Później")
        self.later.clicked.connect(self.close)
        row.addWidget(self.later)
        self.action = QPushButton("Pobierz i zainstaluj")
        self.action.setDefault(True)
        self.action.clicked.connect(self._act)
        self.action.setVisible(self.can_install)
        row.addWidget(self.action)
        layout.addLayout(row)

    def _act(self):
        if self.setup is not None:
            self._install()
        elif self.cancel_event is None:
            self._download()

    def _download(self):
        self.cancel_event = cancel = Event()
        release, agent, signals = self.release, self.user_agent, self.signals
        self.action.setEnabled(False)
        self.skip.setEnabled(False)
        self.later.setText("Przerwij")
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.show()
        self.status.setText("Łączę się z GitHubem…")
        last = [0.0]

        def step(done, total):
            now = time.monotonic()
            if now - last[0] > 0.2 or done >= total:
                last[0] = now
                signals.progress.emit(done / 1e6, total / 1e6)

        def work():
            try:
                path = update_check.download_setup(release, update_check.update_folder(), agent, step, cancel.is_set)
                signals.done.emit(path, "")
            except update_check.Cancelled:
                signals.done.emit(None, "Pobieranie przerwane.")
            except Exception as exc:  # noqa: BLE001 — okno musi odzyskać przyciski po każdym błędzie
                signals.done.emit(None, f"Nie udało się pobrać: {exc}")
        Thread(target=work, name="update-download", daemon=True).start()

    def _progress(self, done, total):
        if total:
            self.bar.setValue(int(1000 * done / total))
        self.status.setText(f"Pobieram: {done:.0f} z {total:.0f} MB. Możesz dalej pracować.")

    def _done(self, path, message):
        self.cancel_event = None
        self.bar.hide()
        self.later.setText("Później")
        self.action.setEnabled(True)
        self.skip.setEnabled(True)
        self.setup = path
        if path is None:
            self.status.setText(message)
            return
        self.action.setText("Zamknij program i zainstaluj")
        self.status.setText("Pobrano, plik jest prawidłowy. Program się zamknie, Windows zapyta o zgodę, "
                            "a w instalatorze wystarczy kliknąć „Zainstaluj”.")

    def _install(self):
        reason = self.blocked()
        if reason:
            self.status.setText(reason)
            return
        try:
            started = update_check.run_setup(self.setup, self.release)
        except (OSError, ValueError) as exc:
            self.setup = None
            self.action.setText("Pobierz i zainstaluj")
            self.status.setText(str(exc))
            return
        if started:
            self.quit_app()
        else:
            self.status.setText("Instalator nie dostał zgody Windows. Nic się nie zmieniło, możesz spróbować ponownie.")

    def closeEvent(self, event):
        if self.cancel_event is not None:
            self.cancel_event.set()
        super().closeEvent(event)

    def reject(self):  # Esc zamyka tak samo jak „Później”
        self.close()
