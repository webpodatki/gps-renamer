# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""Shared Qt controls for GPS Renamer's desktop windows."""

from PySide6.QtCore import QCoreApplication, QLibraryInfo, Qt, QTranslator
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QPushButton, QVBoxLayout,
)

from qt_address_review import STYLE, label, panel


def _indicator_images():
    """15.2: ptaszek, kropka i strzałka listy rysowane w programie (pliki PNG w folderze tymczasowym) —
    pola wyboru, przyciski opcji i listy rozwijane w jednym stylu we wszystkich oknach."""
    import tempfile
    from pathlib import Path
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
    folder = Path(tempfile.gettempdir()) / "GPS_Renamer_ui"
    folder.mkdir(exist_ok=True)
    size = 48

    def draw(name, paint):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint(painter)
        painter.end()
        path = folder / name
        pixmap.save(str(path))
        return path.as_posix()

    def tick(painter, color="white"):
        pen = QPen(QColor(color), 6.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        path = QPainterPath(QPointF(11, 25))
        path.lineTo(20, 34)
        path.lineTo(37, 14)
        painter.drawPath(path)

    def dot(painter, color="#2f5d8a"):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(24, 24), 11, 11)

    def arrow(painter, color="#4b545c"):
        pen = QPen(QColor(color), 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        path = QPainterPath(QPointF(12, 18))
        path.lineTo(24, 30)
        path.lineTo(36, 18)
        painter.drawPath(path)
    return {"check": draw("check.png", tick), "dot": draw("dot.png", dot),
            "dot_off": draw("dot_off.png", lambda p: dot(p, "#9aa1a7")),
            "check_off": draw("check_off.png", lambda p: tick(p, "#f4f4f4")),
            "arrow": draw("arrow.png", arrow)}


def indicator_style():
    try:
        images = _indicator_images()
    except Exception:  # bez zapisu do folderu tymczasowego — zostają wskaźniki Qt
        return ""
    return f"""
QCheckBox::indicator, QTableView::indicator, QListView::indicator, QTreeView::indicator {{
    width: 13px; height: 13px; border: 1px solid #8a9298; border-radius: 2px; background: white; }}
QCheckBox::indicator:hover, QTableView::indicator:hover {{ border-color: #2f5d8a; }}
QCheckBox::indicator:checked, QTableView::indicator:checked, QListView::indicator:checked,
QTreeView::indicator:checked {{ background: #2f5d8a; border-color: #2f5d8a; image: url({images["check"]}); }}
QCheckBox::indicator:disabled {{ border-color: #c3c7cb; background: #f4f4f4; }}
QCheckBox::indicator:checked:disabled {{ background: #c3c7cb; border-color: #c3c7cb; image: url({images["check_off"]}); }}
QRadioButton::indicator {{ width: 13px; height: 13px; border: 1px solid #8a9298; border-radius: 7px;
    background: white; }}
QRadioButton::indicator:hover {{ border-color: #2f5d8a; }}
QRadioButton::indicator:checked {{ border-color: #2f5d8a; image: url({images["dot"]}); }}
QRadioButton::indicator:checked:disabled {{ border-color: #c3c7cb; image: url({images["dot_off"]}); }}
QComboBox::down-arrow {{ image: url({images["arrow"]}); width: 10px; height: 10px; }}
"""


def configure_application(app):
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE + indicator_style() + """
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


# 12.3: wszystkie okna wyboru plików to zwykłe okna Windows (miniatury, ulubione foldery, ten sam wygląd).
FILE_DIALOG_OPTIONS = QFileDialog.Option(0)
