"""Desktop palette and scalable icons."""

from functools import lru_cache

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

STYLE = """
QWidget {background:#121721;color:#e3e9f1;font-size:14px}
QLabel,QStackedWidget,QScrollArea,QWidget#clear {background:transparent;border:none}
QFrame#pane {background:#191f2b;border:1px solid #303948;border-radius:6px}
QFrame#bar {background:#191f2b;border-bottom:1px solid #333c4b}
QFrame#rule {background:#333d4e;border:none}
QPushButton,QComboBox,QAbstractSpinBox {background:#252e3d;border:1px solid #414c60;border-radius:5px;padding:6px 11px;min-height:20px}
QComboBox {padding-right:26px}
QComboBox::drop-down {width:23px;border:0}
QComboBox QAbstractItemView {background:#232c3a;selection-background-color:#364f62;selection-color:white;padding:4px;outline:none}
QAbstractSpinBox {padding-right:26px;selection-background-color:#426978}
QAbstractSpinBox::up-button,QAbstractSpinBox::down-button {width:25px;border:0;background:transparent}
QAbstractSpinBox::up-arrow,QAbstractSpinBox::down-arrow {width:0;height:0}
QAbstractSpinBox::up-button:hover,QAbstractSpinBox::down-button:hover {background:#354359;border-radius:4px}
QPushButton:hover,QComboBox:hover,QAbstractSpinBox:hover {background:#303c4f;border-color:#63738b}
QPushButton:pressed {background:#40506a}
QPushButton#tab,QPushButton#link,QPushButton#segment {background:transparent;border:1px solid transparent;color:#b6c1d1}
QPushButton#tab {padding:12px 10px;border-radius:0;border-bottom:2px solid transparent}
QPushButton#tab:hover,QPushButton#segment:hover,QPushButton#link:hover {background:#242d3c;color:white}
QPushButton#tab:checked {border-bottom:2px solid #71d7c2;color:#fff}
QPushButton#segment:checked,QPushButton:checked {background:#293948;color:#f1f6fc;border-color:#526c81}
QPushButton#link {padding:4px 6px}
QPushButton#go {background:#74d7be;color:#0b2523;border-color:#74d7be;font-weight:600}
QPushButton#go:hover {background:#92e3ce}
QPushButton#go:pressed {background:#59bea6}
QPushButton:disabled,QComboBox:disabled,QAbstractSpinBox:disabled,QPushButton#tab:disabled,QPushButton#go:disabled {background:#1b222e;color:#8390a3;border-color:#303948}
QPushButton:focus,QPushButton#tab:focus,QComboBox:focus,QAbstractSpinBox:focus,QPushButton#go:focus,QPushButton#segment:focus,QPushButton#link:focus {border:1px solid #99bff0}
QPushButton#tab:checked:focus {border:1px solid transparent;border-bottom:2px solid #71d7c2;background:#202a38}
QToolTip {color:#eef2f8;background:#283344;border:1px solid #4d5a70;padding:6px}
QProgressBar {background:#354054;border:0;border-radius:2px}
QProgressBar::chunk {background:#70d4bf;border-radius:2px}
QTableWidget {background:#191f2b;alternate-background-color:#1d2532;border:0;selection-background-color:#294251;selection-color:#f1f6ff}
QTableWidget::item {border:0;padding:2px 6px}
QTableWidget::item:hover {background:#2a3848}
QHeaderView::section {background:#253040;color:#bcc9dc;border:0;padding:7px 6px;font-size:13px;font-weight:500}
QScrollBar:vertical {width:10px;background:#141a24}
QScrollBar:horizontal {height:10px;background:#141a24}
QScrollBar::handle {background:#48566d;border-radius:4px;min-height:24px;min-width:24px}
QScrollBar::add-line,QScrollBar::sub-line {height:0;width:0}
QSlider::groove:horizontal {height:5px;background:#3b4a60;border-radius:2px}
QSlider::sub-page:horizontal {background:#609d94;border-radius:2px}
QSlider::handle:horizontal {width:14px;margin:-5px 0;background:#83d3bf;border-radius:7px}
QSlider::handle:horizontal:focus {border:2px solid white}
"""
PATHS = {
    "compare": "M3 5H10V19H3Z M14 5H21V19H14Z M6 9H7 M17 9H18",
    "export": "M12 3V15 M7 10L12 15 17 10 M4 15V20H20V15",
    "mark": "M2 7 12 2 22 7 12 12Z M2 12 12 17 22 12 M2 17 12 22 22 17",
    "next": "M4 5L15 12 4 19Z M19 5V19",
    "reset": "M4 5V11H10 M4 11A8 8 0 1 1 6 18",
    "settings": "M3 7H8 M12 7H21 M3 17H13 M17 17H21 M12 7A2 2 0 1 1 8 7A2 2 0 1 1 12 7 M17 17A2 2 0 1 1 13 17A2 2 0 1 1 17 17",
}


@lru_cache(maxsize=32)
def icon(name, color="#c3d3e6"):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" stroke="{color}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as p:
        QSvgRenderer(source.encode()).render(p)
    return QIcon(pix)
