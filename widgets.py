"""Shared desktop widgets."""

from math import copysign

from PySide6.QtCore import QLocale, Qt, QRectF, QEvent
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QRegion
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QListView,
    QStyledItemDelegate,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from view import FAINT, INK

LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter


def rule(parent):
    line = QFrame()
    line.setObjectName("rule")
    line.setFixedHeight(1)
    parent.addWidget(line)


def grid(headers, rows, left=(0,)):
    table = QTableWidget(rows, len(headers))
    table.setHorizontalHeaderLabels(headers)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    header.setMinimumSectionSize(64)
    for j in range(len(headers)):
        table.horizontalHeaderItem(j).setTextAlignment(LEFT if j in left else RIGHT)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(32)
    table.setAlternatingRowColors(True)
    table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    table.setShowGrid(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
    return table


def pane(parent, margin=16):
    frame = QFrame()
    frame.setObjectName("pane")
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


def tag(line, text, color):
    line.addWidget(
        label(f'<span style="color:{color}">●</span> &nbsp;{text}', 12, "#c0cde0")
    )


def cell(text, color=INK, align=RIGHT):
    item = QTableWidgetItem(str(text))
    item.setTextAlignment(align)
    item.setForeground(QColor(color))
    return item


def selectable(text, size=15, color=INK):
    a = label(text, size, color)
    a.setTextFormat(Qt.TextFormat.PlainText)
    a.setTextInteractionFlags(
        Qt.TextInteractionFlag.TextSelectableByMouse
        | Qt.TextInteractionFlag.TextSelectableByKeyboard
    )
    a.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    a.setStyleSheet(
        a.styleSheet()
        + ';font-family:"Cascadia Mono","Consolas","DejaVu Sans Mono",monospace'
    )
    return a


def label(s, size=14, color=INK, bold=False):
    a = QLabel(s)
    a.setStyleSheet(
        f"font-size:{size}px;color:{color};font-weight:{600 if bold else 400}"
    )
    return a


def button(name, fn=None, primary=False):
    b = QPushButton(name)
    if primary:
        b.setObjectName("go")
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if fn is not None:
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
    """Retain native selection and keyboard handling, clip the popup window itself."""

    def __init__(self):
        super().__init__()
        self.setView(QListView())
        self.setItemDelegate(QStyledItemDelegate(self))
        self.view().setMouseTracking(True)
        self.view().setMaximumHeight(310)
        self.setMaxVisibleItems(8)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        popup = self.view().window()
        popup.setObjectName("popup")
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        popup.installEventFilter(self)

    def eventFilter(self, obj, event):
        if (
            event.type() in (QEvent.Type.Resize, QEvent.Type.Show)
            and obj.objectName() == "popup"
        ):
            self.clip_popup(obj)
        return super().eventFilter(obj, event)

    @staticmethod
    def clip_popup(popup):
        path = QPainterPath()
        path.addRoundedRect(QRectF(popup.rect()), 12, 12)
        popup.setMask(QRegion(path.toFillPolygon().toPolygon()))

    def showPopup(self):
        # Size long labels independently of compact controls.
        width = max(
            (
                self.fontMetrics().horizontalAdvance(self.itemText(i))
                for i in range(self.count())
            ),
            default=0,
        )
        self.view().setMinimumWidth(max(self.width() - 2, width + 44))
        super().showPopup()
        popup = self.view().window()
        self.clip_popup(popup)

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

    frame = QFrame()
    frame.setObjectName("clear")
    parent.addWidget(frame)
    group = QButtonGroup(frame)
    layout = QHBoxLayout(frame)
    layout.setContentsMargins(0, 0, 0, 0)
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
    # Match the browser on decimal ties without rounding data used for inference.
    number += copysign(1e-11, number)
    if abs(number) < 0.5 * 10 ** (-digits):
        number = 0.0
    return (
        format(number, ("+" if sign else "") + f".{digits}f")
        .replace(".", ",")
        .replace("-", "−")
    )
