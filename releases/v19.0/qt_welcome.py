# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: kreator „Pierwsze kroki” — łagodne wprowadzenie przy pierwszym uruchomieniu (i z przycisku
„Pierwsze kroki”). Trzy krótkie kroki: do czego używasz programu, gdzie są zdjęcia, skąd masz trasy."""
import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from modes import MODES
from qt_help import help_button

ACC = MODES["trips"]["accent"]
STYLE = f"""
QDialog, QStackedWidget, QWidget#page {{ background: white; }}
QLabel#title {{ font-size: 16pt; font-weight: 300; color: #1d2125; }}
QLabel#step {{ color: {ACC}; font-weight: 600; }}
QLabel#text {{ color: #4b545c; font-size: 10pt; }}
QPushButton {{ min-height: 28px; padding: 2px 16px; border: 1px solid #c3c7cb; border-radius: 3px; background: white; }}
QPushButton:hover {{ border-color: {ACC}; }}
QPushButton#accent {{ background: {ACC}; border-color: {ACC}; color: white; font-weight: 600; }}
QPushButton#link {{ border: none; background: transparent; color: #6b737a; }}
QPushButton#link:hover {{ color: {ACC}; text-decoration: underline; }}
QPushButton#choice {{ text-align: left; padding: 7px 16px; min-height: 38px; font-size: 9.5pt; color: #1d2125; }}
QPushButton#choice:checked {{ background: {MODES['trips']['soft']}; border: 2px solid {ACC}; color: #1d2125; }}
"""
# wybory w kroku 3 → akcja ekranu Wycieczki
SOURCES = (
    ("strava", "Strava", "Pobierasz archiwum konta (ZIP) ze strony Stravy i wskazujesz je tutaj."),
    ("account", "Polar albo zegarek przez Intervals.icu", "Łączysz konto raz — trasy pobierają się same."),
    ("archive", "Garmin Connect albo Google (ZIP)", "Archiwum z eksportu konta."),
    ("file", "Mam plik trasy (GPX, FIT, TCX)", "Np. z aplikacji w telefonie albo z zegarka."),
    ("photos", "Nie mam zegarka — tylko zdjęcia z telefonu", "Wycieczką stanie się dzień zdjęć z GPS."),
)


def _choice(title, text):
    button = QPushButton(f"{title}\n{text}")
    button.setObjectName("choice")
    button.setCheckable(True)
    button.setAutoExclusive(True)
    return button


class WelcomeWizard(QDialog):
    """Wynik: mode („trips” / „terrain”), folders (lista), source (klucz z SOURCES albo "")."""

    def __init__(self, parent=None, folders=(), mode="trips"):
        super().__init__(parent)
        self.setWindowTitle("Pierwsze kroki — GPS Renamer")
        self.setStyleSheet(STYLE)
        self.setMinimumSize(720, 560)
        self.mode, self.source = mode, ""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(34, 26, 34, 20)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #eef0f2;")
        outer.addWidget(line)
        nav = QHBoxLayout()
        self.skip = QPushButton("Pomiń kreator")
        self.skip.setObjectName("link")
        self.skip.clicked.connect(self.reject)
        nav.addWidget(self.skip)
        nav.addWidget(help_button(self, "Tryb Wycieczki"))
        nav.addStretch(1)
        self.back = QPushButton("← Wstecz")
        self.back.clicked.connect(self._back)
        nav.addWidget(self.back)
        self.next = QPushButton("Dalej →")
        self.next.setObjectName("accent")
        self.next.setMinimumWidth(160)
        self.next.clicked.connect(self._next)
        nav.addWidget(self.next)
        outer.addLayout(nav)
        self.pages.addWidget(self._page_mode())
        self.pages.addWidget(self._page_folders(folders))
        self.pages.addWidget(self._page_source())
        self.pages.addWidget(self._page_terrain())
        self.pages.addWidget(self._page_planner())  # 18.0
        self._update()

    # ---------------------------------------------------------------- strony
    def _page(self, step, title, text):
        page = QWidget()
        page.setObjectName("page")
        box = QVBoxLayout(page)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        if step:
            label = QLabel(step)
            label.setObjectName("step")
            box.addWidget(label)
        head = QLabel(title)
        head.setObjectName("title")
        head.setWordWrap(True)
        box.addWidget(head)
        body = QLabel(text)
        body.setObjectName("text")
        body.setWordWrap(True)
        box.addWidget(body)
        box.addSpacing(6)
        return page, box

    def _page_mode(self):
        page, box = self._page("", "Dzień dobry! Do czego chcesz używać programu?",
                               "GPS Renamer porządkuje zdjęcia według miejsca i czasu: nadaje im nazwy w rodzaju "
                               "„2026-08-14 - Wetlina - Połonina Wetlińska - 001.jpg”, pokazuje je na mapie i na "
                               "trasie z zegarka. Wszystko zostaje na Twoim dysku i wszystko można cofnąć.\n\n"
                               "Wybierz, co jest Ci bliższe (zmienisz to w każdej chwili przełącznikiem u góry):")
        self.trips_choice = _choice("Wycieczki",
                                    "Zdjęcia z wycieczek, spacerów, roweru, gór. Trasy z zegarka albo telefonu.")
        self.terrain_choice = _choice("Teren (praca)",
                                      "Dokumentacja budynków i obiektów: adresy, lista budynków, Excel, QGIS.")
        (self.trips_choice if self.mode == "trips" else self.terrain_choice).setChecked(True)
        box.addWidget(self.trips_choice)
        box.addWidget(self.terrain_choice)
        box.addStretch(1)
        return page

    def _page_folders(self, folders):
        page, box = self._page("Krok 1 z 3", "Gdzie trzymasz zdjęcia?",
                               "Wskaż folder (albo kilka), do którego trafiają zdjęcia z aparatu i telefonu — "
                               "np. „Obrazy” albo folder z kopią telefonu. Podfoldery też się liczą.\n"
                               "Program sam znajdzie w nich zdjęcia z każdej wycieczki. Nic nie zmienia bez pytania.")
        self.folder_list = QListWidget()
        self.folder_list.addItems(list(folders))
        self.folder_list.setMaximumHeight(150)
        box.addWidget(self.folder_list)
        row = QHBoxLayout()
        add = QPushButton("+ Dodaj folder ze zdjęciami…")
        add.clicked.connect(self._add_folder)
        row.addWidget(add)
        pictures = os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), "Pictures")
        if os.path.isdir(pictures):
            quick = QPushButton("Dodaj folder Obrazy")
            quick.clicked.connect(lambda: self._append(pictures))
            row.addWidget(quick)
        remove = QPushButton("Usuń z listy")
        remove.clicked.connect(lambda: [self.folder_list.takeItem(self.folder_list.row(i))
                                        for i in self.folder_list.selectedItems()])
        row.addWidget(remove)
        row.addStretch(1)
        box.addLayout(row)
        hint = QLabel("Możesz to pominąć i wskazać foldery później, na głównym ekranie.")
        hint.setObjectName("text")
        box.addWidget(hint)
        box.addStretch(1)
        return page

    def _page_source(self):
        page, box = self._page("Krok 2 z 3", "Skąd masz trasy wycieczek?",
                               "Wybierz jedno — od tego zaczniemy. Resztę dodasz później przyciskami po lewej.")
        self.source_buttons = {}
        for key, title, text in SOURCES:
            button = _choice(title, text)
            box.addWidget(button)
            self.source_buttons[key] = button
        box.addStretch(1)
        return page

    def _page_planner(self):
        """18.0: planowanie wycieczek — darmowy klucz Mapy.com (można pominąć)."""
        page, box = self._page("Krok 3 z 3", "Planujesz wycieczki?",
                               "Przyciskiem „🗺 Zaplanuj wycieczkę” ułożysz trasę jak w Mapy.com: po drogach i "
                               "szlakach, z profilem wysokości, pogodą, godziną powrotu i plikiem GPX na zegarek.\n\n"
                               "Do tras po drogach potrzebny jest darmowy klucz Mapy.com (zakładasz go raz, ok. 3 minut). "
                               "Możesz go wkleić tutaj albo później: Zaplanuj wycieczkę › Więcej › Klucze serwisów tras. "
                               "Bez klucza planujesz prostymi liniami.")
        row = QHBoxLayout()
        self.mapy_key = QLineEdit()
        self.mapy_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.mapy_key.setPlaceholderText("Klucz Mapy.com (niewymagany)")
        row.addWidget(self.mapy_key, 1)
        box.addLayout(row)
        row = QHBoxLayout()
        guide = QPushButton("Jak zdobyć klucz? Instrukcja krok po kroku")
        guide.clicked.connect(self._planner_help)
        site = QPushButton("Otwórz developer.mapy.com ↗")
        site.setObjectName("link")
        site.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://developer.mapy.com/")))
        row.addWidget(guide)
        row.addWidget(site)
        row.addStretch(1)
        box.addLayout(row)
        box.addStretch(1)
        return page

    def _planner_help(self):
        from qt_planner import show_planner_help
        show_planner_help(self)

    def _save_key(self):
        key = self.mapy_key.text().strip() if hasattr(self, "mapy_key") else ""
        if not key:
            return
        try:
            from qt_planner import load_keys, save_keys
            save_keys({**load_keys(), "mapy": key})
        except Exception:  # noqa: BLE001 — kreator nie może się wywrócić przez zapis klucza
            pass

    def _page_terrain(self):
        page, box = self._page("Tryb Teren", "Jak pracować w terenie",
                               "1. Zdjęcia › Wybierz zdjęcia… — pliki JPG albo cały folder.\n"
                               "2. (opcjonalnie) Trasy z zegarka i Lista budynków z Excela.\n"
                               "3. Uruchom analizę — program znajdzie adresy (baza PRG, bez internetu).\n"
                               "4. W oknie Sprawdź zatwierdzasz grupy i jednym przyciskiem zmieniasz nazwy.\n\n"
                               "Wskazówka: pierwszy raz spróbuj na kopii kilkunastu zdjęć. Pomoc (F1) opisuje "
                               "wszystko krok po kroku.")
        box.addStretch(1)
        return page

    # ---------------------------------------------------------------- nawigacja
    def _append(self, folder):
        folder = os.path.normpath(folder)
        if folder not in self.folders():
            self.folder_list.addItem(folder)

    def _add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Folder ze zdjęciami")
        if folder:
            self._append(folder)

    def folders(self):
        return [self.folder_list.item(i).text() for i in range(self.folder_list.count())]

    def _order(self):
        return [0, 1, 2, 4] if self.trips_choice.isChecked() else [0, 3]

    def _update(self):
        order = self._order()
        position = order.index(self.pages.currentIndex()) if self.pages.currentIndex() in order else 0
        self.back.setVisible(position > 0)
        last = position == len(order) - 1
        self.next.setText("Zaczynamy →" if last else "Dalej →")

    def _next(self):
        order = self._order()
        position = order.index(self.pages.currentIndex())
        if position == len(order) - 1:
            self.mode = "trips" if self.trips_choice.isChecked() else "terrain"
            if self.mode == "trips":
                self._save_key()
            self.source = next((k for k, b in self.source_buttons.items() if b.isChecked()), "") \
                if self.mode == "trips" else ""
            self.accept()
            return
        self.pages.setCurrentIndex(order[position + 1])
        self._update()

    def _back(self):
        order = self._order()
        position = order.index(self.pages.currentIndex())
        if position:
            self.pages.setCurrentIndex(order[position - 1])
        self._update()
