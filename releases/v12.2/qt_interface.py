# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Shared Qt controls for GPS Renamer's desktop windows."""

from PySide6.QtCore import QCoreApplication, QLibraryInfo, Qt, QTranslator
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QPushButton, QVBoxLayout,
)

from qt_address_review import STYLE, label, panel


def configure_application(app):
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE + """
QLineEdit, QSpinBox, QPlainTextEdit {
    background: white; border: 1px solid #d1d4d7; border-radius: 2px; padding: 4px;
}
QProgressBar { background: white; border: 1px solid #d1d4d7; text-align: center; }
QProgressBar::chunk { background: #9eb4ca; }
QPushButton#clearCache { background: #fff6f6; color: #a12028; border-color: #bb565c; }
QPushButton#clearCache:hover { background: #fce5e5; }
QPushButton#clearCache:disabled { background: #f4f4f4; color: #747b82; border-color: #d1d4d7; }
QPushButton#primary[manualAddress="true"] { font-weight: 600; }
QFrame#panel[statusTone="running"], QFrame#panel[statusTone="running"] QLabel { background: #fff5cd; }
QFrame#panel[statusTone="done"], QFrame#panel[statusTone="done"] QLabel { background: #e8f5e9; }
QFrame#panel[statusTone="partial"], QFrame#panel[statusTone="partial"] QLabel { background: #ffecd7; }
QFrame#panel[statusTone="error"], QFrame#panel[statusTone="error"] QLabel { background: #fce8e7; }
""")
    translator = QTranslator(app)
    if translator.load("qtbase_pl", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        QCoreApplication.installTranslator(translator)


class Value:
    """Keep the analysis controller's settings separate from widget state."""

    def __init__(self, value="", update=None):
        self.value = value
        self.update = update

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        if self.update is not None:
            self.update(value)


def bound_label(parent_layout, text="", kind=""):
    widget = label(text, kind)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    parent_layout.addWidget(widget)
    return Value(text, widget.setText)


def button(layout, text, callback, primary=False, enabled=True):
    widget = QPushButton(text)
    widget.setEnabled(enabled)
    widget.clicked.connect(callback)
    if primary:
        widget.setObjectName("primary")
    layout.addWidget(widget)
    return widget


def set_button(widget, text=None, enabled=None, primary=None):
    if text is not None:
        widget.setText(text)
    if enabled is not None:
        widget.setEnabled(enabled)
    if primary is not None:
        widget.setObjectName("primary" if primary else "")
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def section(layout, title, *, horizontal=False, stretch=0):
    frame, column = panel("panel")
    if title:
        column.addWidget(label(title, "heading"))
    content = QHBoxLayout() if horizontal else QVBoxLayout()
    column.addLayout(content)
    layout.addWidget(frame, stretch)
    return content


def header(layout, title):
    frame, row = panel("header")
    row.addWidget(label(title, "title"))
    layout.addWidget(frame)


# 12.2: wszystkie okna wyboru plików to zwykłe okna Windows (miniatury, ulubione foldery, ten sam wygląd).
FILE_DIALOG_OPTIONS = QFileDialog.Option(0)
