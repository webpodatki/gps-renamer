"""19.0: jedna Pomoc dla wszystkich okien — F1 i przycisk „Pomoc (F1)” otwierają docs/POMOC.md od razu
na rozdziale opisującym dane okno."""
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QDialog, QMessageBox, QPushButton, QTextBrowser, QVBoxLayout


def help_file(name="POMOC.md"):
    """docs/<name> — obok programu (PyInstaller) albo w źródłach."""
    path = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "docs" / name
    return path if path.is_file() else None


def find_section(browser, section):
    """Akapit nagłówka zaczynającego się od `section` albo None."""
    block = browser.document().begin()
    while block.isValid():
        if block.blockFormat().headingLevel() and block.text().strip().startswith(section):
            return block
        block = block.next()
    return None


def show_help(parent, section="", name="POMOC.md", title="Pomoc GPS Renamera"):
    """Okno Pomocy przewinięte do rozdziału; drugi raz — to samo okno."""
    dialog = parent.findChild(QDialog, "gpsRenamerHelp", Qt.FindChildOption.FindDirectChildrenOnly)
    if dialog is None:
        path = help_file(name)
        if path is None:
            QMessageBox.warning(parent, title, f"Brak pliku docs/{name} w paczce programu.")
            return None
        dialog = QDialog(parent)
        dialog.setObjectName("gpsRenamerHelp")
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.setWindowTitle(title)
        dialog.resize(820, 650)
        layout = QVBoxLayout(dialog)
        dialog.browser = QTextBrowser(dialog)
        dialog.browser.setOpenExternalLinks(True)
        dialog.browser.setSearchPaths([str(path.parent)])  # odnośnik do FUNKCJE.md działa w oknie Pomocy
        dialog.browser.setMarkdown(path.read_text(encoding="utf-8"))
        layout.addWidget(dialog.browser)
        close = QPushButton("Zamknij")
        close.clicked.connect(dialog.close)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
    if section:
        def scroll():
            block = find_section(dialog.browser, section)
            if block is not None:
                top = dialog.browser.document().documentLayout().blockBoundingRect(block).top()
                dialog.browser.verticalScrollBar().setValue(int(top))
        QTimer.singleShot(0, dialog, scroll)
    return dialog


def help_button(window, section, text="Pomoc (F1)", **options):
    """Przycisk Pomocy okna `window`; od razu włącza też klawisz F1."""
    button = QPushButton(text)
    button.setAutoDefault(False)
    button.setToolTip("Otwórz Pomoc na rozdziale o tym oknie (F1)")
    button.clicked.connect(lambda: show_help(window, section, **options))
    QShortcut(QKeySequence("F1"), window).activated.connect(button.click)
    return button
