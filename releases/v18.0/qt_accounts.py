"""16.1: okno „Połącz konto” — pobieranie tras z Intervals.icu i Polar Flow (darmowe łącza)."""
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDateEdit, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTabWidget, QVBoxLayout, QWidget,
)

import track_accounts as accounts

INTERVALS_HELP = ("Intervals.icu zbiera treningi z wielu zegarków: Garmin, Polar, Suunto, Coros, Wahoo, "
                  "Huawei, Amazfit (Zepp). Połącz tam swój zegarek, a potem wpisz poniżej klucz API "
                  "i numer zawodnika (strona Intervals › Settings › Developer Settings). "
                  "Treningi przesłane do Intervals ze Stravy nie są dostępne.")
POLAR_HELP = ("Polar Flow: raz załóż darmowego klienta na stronie admin.polaraccesslink.com "
              f"(adres zwrotny: {accounts.REDIRECT_URL}), wpisz poniżej jego numer i hasło "
              "(client id / client secret) i kliknij „Połącz”. Polar udostępnia treningi z ostatnich "
              "30 dni, wgrane po połączeniu konta.")


def _card(text):
    frame = QFrame()
    frame.setObjectName("card")
    layout = QVBoxLayout(frame)
    hint = QLabel(text)
    hint.setWordWrap(True)
    hint.setObjectName("hint")
    layout.addWidget(hint)
    return frame, layout


class AccountsDialog(QDialog):
    def __init__(self, parent=None, styles=""):
        super().__init__(parent)
        self.setWindowTitle("Połącz konto")
        if styles:
            self.setStyleSheet(styles)
        self.result_folder, self.added = None, []
        self.stored = accounts.load_accounts()
        outer = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._intervals_tab(), "Intervals.icu")
        self.tabs.addTab(self._polar_tab(), "Polar Flow")
        outer.addWidget(self.tabs)
        row = QHBoxLayout()
        row.addWidget(QLabel("Okres od"))
        self.date_from = QDateEdit(QDate.currentDate().addDays(-30))
        self.date_to = QDateEdit(QDate.currentDate())
        for edit in (self.date_from, self.date_to):
            edit.setCalendarPopup(True)
            edit.setDisplayFormat("yyyy-MM-dd")
        row.addWidget(self.date_from)
        row.addWidget(QLabel("do"))
        row.addWidget(self.date_to)
        row.addStretch(1)
        outer.addLayout(row)
        row = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setPlaceholderText("Folder na pobrane trasy (domyślny dla serwisu)")
        choose = QPushButton("Folder…")
        choose.clicked.connect(self._choose_folder)
        row.addWidget(self.folder, 1)
        row.addWidget(choose)
        outer.addLayout(row)
        self.auto = QCheckBox("Przy analizie zdjęć pobieraj same trasy z dni zdjęć z tego konta")
        self.auto.toggled.connect(self._auto_toggled)
        outer.addWidget(self.auto)
        row = QHBoxLayout()
        self.status = QLabel("")
        self.status.setObjectName("hint")
        row.addWidget(self.status, 1)
        guide = QPushButton("Instrukcja krok po kroku (F1)")
        guide.clicked.connect(self._help)
        row.addWidget(guide)
        close = QPushButton("Zamknij")
        close.clicked.connect(self.reject)
        self.fetch = QPushButton("Pobierz trasy")
        self.fetch.setObjectName("accent")
        self.fetch.clicked.connect(self._download)
        row.addWidget(close)
        row.addWidget(self.fetch)
        outer.addLayout(row)
        self.tabs.currentChanged.connect(lambda _i: self._refresh())
        from PySide6.QtGui import QKeySequence, QShortcut
        QShortcut(QKeySequence("F1"), self).activated.connect(self._help)
        self.resize(640, 400)
        self._refresh()

    def _help(self):
        from qt_planner import show_planner_help
        show_planner_help(self)

    # --- karty ---
    def _intervals_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        frame, card = _card(INTERVALS_HELP)
        grid = QGridLayout()
        data = self.stored.get("Intervals", {})
        self.iv_athlete = QLineEdit(data.get("athlete_id", ""))
        self.iv_athlete.setPlaceholderText("np. i123456")
        self.iv_key = QLineEdit(data.get("api_key", ""))
        self.iv_key.setEchoMode(QLineEdit.EchoMode.Password)
        grid.addWidget(QLabel("Numer zawodnika"), 0, 0)
        grid.addWidget(self.iv_athlete, 0, 1)
        grid.addWidget(QLabel("Klucz API"), 1, 0)
        grid.addWidget(self.iv_key, 1, 1)
        card.addLayout(grid)
        row = QHBoxLayout()
        page_link = QPushButton("Otwórz ustawienia Intervals ↗")
        page_link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://intervals.icu/settings")))
        save = QPushButton("Zapisz")
        save.clicked.connect(self._save_intervals)
        forget = QPushButton("Rozłącz")
        forget.clicked.connect(lambda: self._forget("Intervals"))
        row.addWidget(page_link)
        row.addStretch(1)
        row.addWidget(forget)
        row.addWidget(save)
        card.addLayout(row)
        layout.addWidget(frame)
        layout.addStretch(1)
        return page

    def _polar_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        frame, card = _card(POLAR_HELP)
        grid = QGridLayout()
        data = self.stored.get("Polar", {})
        self.pl_client = QLineEdit(data.get("client_id", ""))
        self.pl_secret = QLineEdit(data.get("client_secret", ""))
        self.pl_secret.setEchoMode(QLineEdit.EchoMode.Password)
        grid.addWidget(QLabel("Client id"), 0, 0)
        grid.addWidget(self.pl_client, 0, 1)
        grid.addWidget(QLabel("Client secret"), 1, 0)
        grid.addWidget(self.pl_secret, 1, 1)
        card.addLayout(grid)
        row = QHBoxLayout()
        admin = QPushButton("Załóż klienta Polar ↗")
        admin.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://admin.polaraccesslink.com")))
        connect = QPushButton("Połącz")
        connect.clicked.connect(self._connect_polar)
        forget = QPushButton("Rozłącz")
        forget.clicked.connect(lambda: self._forget("Polar"))
        row.addWidget(admin)
        row.addStretch(1)
        row.addWidget(forget)
        row.addWidget(connect)
        card.addLayout(row)
        layout.addWidget(frame)
        layout.addStretch(1)
        return page

    # --- akcje ---
    def _service(self):
        return accounts.SERVICES[self.tabs.currentIndex()]

    def _refresh(self):
        service = self._service()
        ready = service in self.stored and (service != "Polar" or self.stored["Polar"].get("token"))
        self.fetch.setEnabled(bool(ready))
        self.auto.setEnabled(bool(ready))
        self.auto.blockSignals(True)
        self.auto.setChecked(bool(ready) and self.stored[service].get("auto", True))
        self.auto.blockSignals(False)
        self.folder.setText(self.stored.get(service, {}).get("folder", ""))
        self.status.setText("Konto połączone." if ready else "Konto niepołączone.")
        self.folder.setPlaceholderText(str(accounts.default_folder(service)))

    def _auto_toggled(self, checked):
        service = self._service()
        if service in self.stored:
            self.stored[service]["auto"] = bool(checked)
            accounts.save_account(service, self.stored[service])

    def _save_intervals(self):
        athlete, key = self.iv_athlete.text().strip(), self.iv_key.text().strip()
        if not athlete or not key:
            QMessageBox.information(self, "Intervals.icu", "Wpisz numer zawodnika i klucz API.")
            return
        self.stored["Intervals"] = {**self.stored.get("Intervals", {}), "athlete_id": athlete, "api_key": key}
        accounts.save_account("Intervals", self.stored["Intervals"])
        self._refresh()

    def _connect_polar(self):
        client, secret = self.pl_client.text().strip(), self.pl_secret.text().strip()
        if not client or not secret:
            QMessageBox.information(self, "Polar Flow", "Wpisz client id i client secret.")
            return
        self.status.setText("Zaloguj się do Polar Flow w przeglądarce…")
        QApplication.processEvents()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            token = accounts.polar_authorize(client, secret)
        except accounts.AccountError as error:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Polar Flow", str(error))
            self._refresh()
            return
        QApplication.restoreOverrideCursor()
        self.stored["Polar"] = {"client_id": client, "client_secret": secret, **token}
        accounts.save_account("Polar", self.stored["Polar"])
        self._refresh()

    def _forget(self, service):
        self.stored.pop(service, None)
        accounts.save_account(service, None)
        if service == "Intervals":
            self.iv_key.clear()
        else:
            self.pl_secret.clear()
        self._refresh()

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder na pobrane trasy", self.folder.text())
        if folder:
            self.folder.setText(folder)

    def _download(self):
        service = self._service()
        oldest = self.date_from.date().toPython()
        newest = self.date_to.date().toPython()
        if oldest > newest:
            oldest, newest = newest, oldest
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        def progress(number, total):
            self.status.setText(f"Pobieram {number} z {total}…")
            QApplication.processEvents()

        try:
            folder, added, skipped = accounts.download(service, self.stored[service], oldest, newest,
                                                       self.folder.text().strip() or None, progress)
        except accounts.AccountError as error:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Połącz konto", str(error))
            self._refresh()
            return
        QApplication.restoreOverrideCursor()
        self.result_folder, self.added = folder, added
        if self.folder.text().strip():
            self.stored[service]["folder"] = self.folder.text().strip()
            accounts.save_account(service, self.stored[service])
        self.status.setText(f"Nowe trasy: {len(added)}" + (f", już były: {skipped}" if skipped else "") + ".")
        if added or skipped:
            self.accept()
        else:
            QMessageBox.information(self, "Połącz konto", "W tym okresie nie ma tras z GPS.")
