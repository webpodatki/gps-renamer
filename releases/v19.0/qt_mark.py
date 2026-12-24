# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright © 2026 Rafał Kotyła
"""16.0: okno „Oznacz na zdjęciu” — strzałka, kółko, prostokąt i podpis na KOPII zdjęcia.

Kopia: <folder danych>\\Oznaczone\\<nazwa>_oznaczone.jpg, z EXIF oryginału (GPS, data, aparat), więc działa też
w QGIS i w raporcie PDF. Oryginał zostaje bez zmian. Rysowanie: przeciągnij myszą; podpis — kliknij miejsce."""
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QInputDialog, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from qt_help import help_button

TOOLS = (("arrow", "➘ Strzałka"), ("circle", "◯ Kółko"), ("rect", "▭ Prostokąt"), ("text", "T Podpis"))
COLORS = (("#e03131", "czerwony"), ("#ffd43b", "żółty"), ("#ffffff", "biały"))


def marked_path(folder, photo):
    return Path(folder) / f"{Path(photo).stem}_oznaczone.jpg"


def render(photo, shapes, target):
    """Rysuje kształty (współrzędne w pikselach zdjęcia) na kopii i zapisuje ją z EXIF oryginału."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    with Image.open(photo) as source:
        exif = source.info.get("exif")
        image = ImageOps.exif_transpose(source).convert("RGB")
    draw = ImageDraw.Draw(image)
    width = max(3, round(max(image.size) / 250))
    for shape in shapes:
        kind, color = shape["kind"], shape["color"]
        (x1, y1), (x2, y2) = shape["start"], shape.get("end", shape["start"])
        if kind == "rect":
            draw.rectangle([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)], outline=color, width=width)
        elif kind == "circle":
            draw.ellipse([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)], outline=color, width=width)
        elif kind == "arrow":
            draw.line([x1, y1, x2, y2], fill=color, width=width)
            angle, size = math.atan2(y2 - y1, x2 - x1), width * 5
            for side in (-0.45, 0.45):
                draw.line([x2, y2, x2 - size * math.cos(angle + side), y2 - size * math.sin(angle + side)],
                          fill=color, width=width)
        elif kind == "text" and shape.get("text"):
            size = max(16, round(max(image.size) / 30))
            try:
                font = ImageFont.truetype("arial.ttf", size)
            except OSError:
                font = ImageFont.load_default(size=size)
            box = draw.textbbox((x1, y1), shape["text"], font=font)
            draw.rectangle([box[0] - 6, box[1] - 4, box[2] + 6, box[3] + 4], fill="#000000")
            draw.text((x1, y1), shape["text"], fill=color, font=font)
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    options = {"quality": 92}
    if exif:
        try:  # obraz już obrócony wg EXIF — orientacja w kopii = 1
            from PIL import Image as _I
            data = _I.Exif()
            data.load(exif)
            data[0x0112] = 1
            options["exif"] = data.tobytes()
        except Exception:
            options["exif"] = exif
    image.save(target, "JPEG", **options)
    return target


class _Canvas(QWidget):
    def __init__(self, dialog, pixmap):
        super().__init__()
        self.dialog = dialog
        self.pixmap = pixmap
        self.setMinimumSize(640, 420)
        self.drag = None
        self.setCursor(Qt.CursorShape.CrossCursor)

    def _frame(self):
        size = self.pixmap.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        left, top = (self.width() - size.width()) / 2, (self.height() - size.height()) / 2
        return QRectF(left, top, size.width(), size.height()), self.pixmap.width() / max(1, size.width())

    def to_image(self, point):
        frame, k = self._frame()
        return ((point.x() - frame.left()) * k, (point.y() - frame.top()) * k)

    def to_screen(self, xy):
        frame, k = self._frame()
        return QPointF(frame.left() + xy[0] / k, frame.top() + xy[1] / k)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#20252b"))
        frame, _k = self._frame()
        painter.drawPixmap(frame.toRect(), self.pixmap)
        for shape in self.dialog.shapes + ([self.drag] if self.drag else []):
            pen = QPen(QColor(shape["color"]), 3)
            painter.setPen(pen)
            a, b = self.to_screen(shape["start"]), self.to_screen(shape.get("end", shape["start"]))
            rect = QRectF(a, b).normalized()
            if shape["kind"] == "rect":
                painter.drawRect(rect)
            elif shape["kind"] == "circle":
                painter.drawEllipse(rect)
            elif shape["kind"] == "arrow":
                painter.drawLine(a, b)
                angle = math.atan2(b.y() - a.y(), b.x() - a.x())
                for side in (-0.45, 0.45):
                    painter.drawLine(b, QPointF(b.x() - 16 * math.cos(angle + side), b.y() - 16 * math.sin(angle + side)))
            elif shape["kind"] == "text":
                font = QFont(self.font())
                font.setPointSize(13)
                font.setBold(True)
                painter.setFont(font)
                box = painter.fontMetrics().boundingRect(shape.get("text", "")).translated(a.toPoint())
                painter.fillRect(box.adjusted(-5, -3, 5, 3), QColor("#000000"))
                painter.drawText(a, shape.get("text", ""))

    def mousePressEvent(self, event):
        point = self.to_image(event.position())
        if self.dialog.tool == "text":
            text, ok = QInputDialog.getText(self, "Podpis", "Tekst na zdjęciu:", text=self.dialog.default_text)
            if ok and text.strip():
                self.dialog.add({"kind": "text", "color": self.dialog.color, "start": point, "text": text.strip()})
            return
        self.drag = {"kind": self.dialog.tool, "color": self.dialog.color, "start": point, "end": point}

    def mouseMoveEvent(self, event):
        if self.drag:
            self.drag["end"] = self.to_image(event.position())
            self.update()

    def mouseReleaseEvent(self, _event):
        if self.drag:
            shape, self.drag = self.drag, None
            (x1, y1), (x2, y2) = shape["start"], shape["end"]
            if abs(x2 - x1) + abs(y2 - y1) > 8:
                self.dialog.add(shape)
            self.update()


class MarkDialog(QDialog):
    def __init__(self, parent, photo, folder, default_text=""):
        super().__init__(parent)
        from PIL import Image, ImageOps
        from PySide6.QtGui import QImage
        self.setWindowTitle(f"Oznacz na zdjęciu — {Path(photo).name}")
        self.photo, self.folder = Path(photo), Path(folder)
        self.default_text = default_text.split(": ", 1)[-1] if default_text else ""
        self.shapes, self.tool, self.color, self.saved = [], "arrow", COLORS[0][0], None
        with Image.open(self.photo) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
        self.image_size = image.size
        preview = image.copy()
        preview.thumbnail((1600, 1600))
        scale = image.size[0] / preview.size[0]
        data = preview.tobytes("raw", "RGB")
        qimage = QImage(data, preview.size[0], preview.size[1], preview.size[0] * 3, QImage.Format.Format_RGB888)
        self.scale = scale
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        tools = QHBoxLayout()
        group = QButtonGroup(self)
        for key, text in TOOLS:
            control = QPushButton(text)
            control.setCheckable(True)
            control.setChecked(key == self.tool)
            control.clicked.connect(lambda _c=False, value=key: setattr(self, "tool", value))
            group.addButton(control)
            tools.addWidget(control)
        tools.addSpacing(16)
        colors = QButtonGroup(self)
        for value, name in COLORS:
            control = QPushButton("")
            control.setToolTip(name)
            control.setCheckable(True)
            control.setChecked(value == self.color)
            control.setFixedSize(26, 26)
            control.setStyleSheet(f"QPushButton {{ background: {value}; border: 1px solid #8a9199; border-radius: 13px; }}"
                                  "QPushButton:checked { border: 3px solid #2f5d8a; }")
            control.clicked.connect(lambda _c=False, v=value: setattr(self, "color", v))
            colors.addButton(control)
            tools.addWidget(control)
        tools.addStretch(1)
        undo = QPushButton("↶ Cofnij")
        undo.clicked.connect(self.undo)
        tools.addWidget(undo)
        outer.addLayout(tools)
        self.canvas = _Canvas(self, QPixmap.fromImage(qimage.copy()))
        outer.addWidget(self.canvas, 1)
        hint = QLabel("Przeciągnij myszą, aby narysować. Podpis: wybierz „T Podpis” i kliknij miejsce. "
                      "Zapis tworzy kopię zdjęcia — oryginał zostaje bez zmian.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #6a737c;")
        outer.addWidget(hint)
        buttons = QHBoxLayout()
        buttons.addWidget(help_button(self, "Oznacz na zdjęciu"))
        buttons.addStretch(1)
        cancel = QPushButton("Anuluj")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Zapisz oznaczone zdjęcie")
        save.setObjectName("accent")
        save.clicked.connect(self.save)
        for control in (cancel, save):
            control.setMinimumWidth(150)
            buttons.addWidget(control)
        outer.addLayout(buttons)
        self.resize(1100, 780)

    def add(self, shape):
        self.shapes.append(shape)
        self.canvas.update()

    def undo(self):
        if self.shapes:
            self.shapes.pop()
            self.canvas.update()

    def save(self):
        k = self.scale
        shapes = [dict(shape, start=(shape["start"][0] * k, shape["start"][1] * k),
                       end=(shape.get("end", shape["start"])[0] * k, shape.get("end", shape["start"])[1] * k))
                  for shape in self.shapes]
        self.saved = render(self.photo, shapes, marked_path(self.folder, self.photo))
        self.accept()
