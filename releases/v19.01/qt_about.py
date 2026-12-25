# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""17.0: ekran powitalny przy starcie (jak w Wordzie i Excelu) i okno „O programie” — ten sam tekst."""
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QSplashScreen, QVBoxLayout

from modes import MODES

SITE = "gps-renamer.kotel.net.pl"
REPO = "github.com/webpodatki/gps-renamer"
CREDITS = (
    "Autor i kierownik projektu: Rafał Kotyła",
    "© 2026 Rafał Kotyła · prawa autorskie należą do autora",
    "Programowanie i konsultacje: Claude (Anthropic), ChatGPT (OpenAI), Gemini (Google)",
    "Licencja GNU GPL v3 · " + SITE,
)
CONTACT = ("Rozwijasz ten kod albo bierzesz z niego moduły? Program jest wolny (GNU GPL v3), ale autor prosi "
           "o krótką wiadomość — przez stronę " + SITE + " albo zgłoszenie na GitHubie (" + REPO + "). "
           "Dziękuję za szacunek dla tej pracy.")


def splash_pixmap(version, width=640, height=360, loading=True):
    pixmap = QPixmap(width, height)
    pixmap.fill(QColor("white"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    accent = QColor(MODES["trips"]["accent"])
    painter.fillRect(0, 0, width, 8, accent)
    painter.fillRect(0, 8, 10, height - 8, QColor(MODES["trips"]["soft"]))
    painter.setPen(QColor("#1d2125"))
    font = QFont("Segoe UI", 26)
    font.setWeight(QFont.Weight.DemiBold)
    painter.setFont(font)
    painter.drawText(QRect(44, 50, width - 80, 50), Qt.AlignmentFlag.AlignLeft, "GPS Renamer")
    painter.setPen(accent)
    painter.setFont(QFont("Segoe UI", 12))
    painter.drawText(QRect(46, 104, width - 80, 26), Qt.AlignmentFlag.AlignLeft,
                     f"{MODES['trips']['subtitle']} · wersja {version}")
    painter.setPen(QColor("#4b545c"))
    painter.setFont(QFont("Segoe UI", 9))
    for number, line in enumerate(CREDITS):
        painter.drawText(QRect(46, 190 + number * 24, width - 80, 22), Qt.AlignmentFlag.AlignLeft, line)
    painter.setPen(QColor("#c3c7cb"))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRect(0, 0, width - 1, height - 1)
    if loading:
        painter.setPen(QColor("#8a9298"))
        painter.drawText(QRect(46, height - 34, width - 80, 20), Qt.AlignmentFlag.AlignLeft, "Uruchamianie…")
    painter.end()
    return pixmap


def show_splash(version):
    splash = QSplashScreen(splash_pixmap(version), Qt.WindowType.WindowStaysOnTopHint)
    splash.show()
    return splash


class AboutDialog(QDialog):
    def __init__(self, parent, version, check_updates=None):
        super().__init__(parent)
        self.setWindowTitle("O programie")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 14)
        picture = QLabel()
        picture.setPixmap(splash_pixmap(version, 560, 320, loading=False))
        layout.addWidget(picture)
        contact = QLabel(CONTACT)
        contact.setWordWrap(True)
        contact.setMaximumWidth(560)
        layout.addWidget(contact)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        if check_updates is not None:  # 19.01
            check = buttons.addButton("Sprawdź aktualizacje", QDialogButtonBox.ButtonRole.ActionRole)
            check.clicked.connect(lambda: check_updates(self))
        layout.addWidget(buttons)
