"""Shared desktop widgets."""

from PySide6.QtCore import QLocale, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidgetItem,
    QVBoxLayout,
)

from theme import icon
from view import FAINT, INK, MINT

VIOLET = "#b9adff"


def card(parent, margin=16):
    frame = QFrame()
    frame.setObjectName("card")
    parent.addWidget(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(10)
    return layout


def row(parent, space=10):
    layout = QHBoxLayout()
    layout.setSpacing(space)
    parent.addLayout(layout)
    return layout


def title(parent, name, key, color=MINT):
    line = row(parent, 8)
    mark = QLabel()
    mark.setPixmap(icon(key, color).pixmap(19, 19))
    line.addWidget(mark)
    line.addWidget(label(name, 16, INK, True))
    line.addStretch()
    return line


def tag(line, text, color):
    line.addWidget(
        label(f'<span style="color:{color}">●</span> &nbsp;{text}', 12, "#c0cde0")
    )


def cell(text, color=INK):
    item = QTableWidgetItem(str(text))
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    item.setForeground(QColor(color))
    return item


def label(s, size=14, color=INK, bold=False):
    a = QLabel(s)
    a.setStyleSheet(
        f"font-size:{size}px;color:{color};font-weight:{700 if bold else 400}"
    )
    return a


def button(name, fn, primary=False):
    b = QPushButton(name)
    if primary:
        b.setObjectName("go")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(fn)
    return b


class SpinArrows:
    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            x = self.width() - 14
            for y, dy, enabled in [
                (self.height() // 4, 2, self.value() < self.maximum()),
                (3 * self.height() // 4, -2, self.value() > self.minimum()),
            ]:
                color = FAINT if enabled and self.isEnabled() else "#575d79"
                p.setPen(QPen(QColor(color), 1.6))
                p.drawLine(x - 4, y + dy, x, y - dy)
                p.drawLine(x, y - dy, x + 4, y + dy)

    def wheelEvent(self, event):
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class IntegerBox(SpinArrows, QSpinBox):
    pass


class DecimalBox(SpinArrows, QDoubleSpinBox):
    pass


def spin(lo, hi, val):
    a = IntegerBox()
    a.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    a.setRange(lo, hi)
    a.setValue(val)
    return a


class Dropdown(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(FAINT), 1.6))
            x, y = self.width() - 15, self.height() // 2
            p.drawLine(x - 4, y - 2, x, y + 2)
            p.drawLine(x, y + 2, x + 4, y - 2)

    def wheelEvent(self, event):
        if self.view().isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()


def combo(items):
    a = Dropdown()
    a.addItems(items)
    return a


def note(text, size=14, color=FAINT):
    w = label(text, size, color)
    w.setWordWrap(True)
    w.setMinimumWidth(60)
    w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    return w


def decimal(lo, hi, val, step=0.05, places=2):
    a = DecimalBox()
    a.setLocale(QLocale(QLocale.Language.Russian))
    a.setDecimals(places)
    a.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    a.setRange(lo, hi)
    a.setSingleStep(step)
    a.setValue(val)
    return a


def segmented(parent, names):
    from PySide6.QtWidgets import QButtonGroup

    frame = QFrame()
    frame.setObjectName("switch")
    parent.addWidget(frame)
    group = QButtonGroup(frame)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(5, 5, 5, 5)
    layout.setSpacing(3)
    for i, name in enumerate(names):
        b = QPushButton(name)
        b.setObjectName("segment")
        b.setCheckable(True)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addWidget(b, 1)
        group.addButton(b, i)
    group.button(0).setChecked(True)
    return group


def fmt(number, digits=2, sign=False):
    if abs(number) < 0.5 * 10 ** (-digits):
        number = 0.0
    return (
        format(number, ("+" if sign else "") + f".{digits}f")
        .replace(".", ",")
        .replace("-", "−")
    )
