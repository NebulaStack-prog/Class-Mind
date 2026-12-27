"""Desktop palette and scalable icons."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

STYLE = """
QWidget {background:#0d121b;color:#edf3fb;font:14px "Segoe UI","DejaVu Sans"}
QLabel,QStackedWidget,QScrollArea {background:transparent;border:0}
QFrame#card {background:#171f2d;border:1px solid #293345;border-radius:16px}
QFrame#nav {background:#151d2b;border-radius:12px}
QPushButton,QComboBox,QSpinBox {background:#222e41;border:1px solid #344158;border-radius:9px;padding:8px 12px;min-height:19px}
QPushButton {font-weight:600}
QComboBox {padding-right:25px}
QComboBox::drop-down {width:23px;border:0}
QComboBox QAbstractItemView {background:#202b3d;selection-background-color:#33536a;padding:5px;outline:none}
QPushButton:hover,QComboBox:hover,QSpinBox:hover {background:#2c3b52}
QPushButton:pressed {background:#364761}
QPushButton#tab {background:transparent;border:1px solid transparent;color:#acbdd2;padding:8px 15px}
QPushButton#tab:checked {background:#263647;color:#77efd3}
QPushButton#tab:hover {background:#243042}
QPushButton#go {background:#67e7c4;color:#082a27;border-color:#67e7c4}
QPushButton#go:hover {background:#92f2d7}
QPushButton#go:pressed {background:#4fcaa8}
QPushButton:disabled,QComboBox:disabled,QSpinBox:disabled,QPushButton#tab:disabled {background:#192233;color:#74869f;border-color:#233147}
QPushButton:focus,QPushButton#tab:focus,QComboBox:focus,QSpinBox:focus,QPushButton#go:focus {border:1px solid #ffe29a}
QToolTip {color:#eef6ff;background:#26344a;border:1px solid #40526a;padding:6px}
QProgressBar {background:#303e54;border:0;border-radius:3px}
QProgressBar::chunk {background:#68e4c4;border-radius:3px}
QTableWidget {background:#171f2d;alternate-background-color:#1b2535;border:0;selection-background-color:#23483f;selection-color:#eafffa}
QTableWidget::item {border:0;padding:2px}
QTableWidget::item:hover {background:#29394d}
QHeaderView::section {background:#222e41;color:#becde1;border:0;padding:8px 2px;font-size:12px;font-weight:600}
QScrollBar:vertical {width:9px;background:#141d2a}
QScrollBar::handle:vertical {background:#40526a;border-radius:4px;min-height:24px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
"""
PATHS = {
    "mark": "M2 7 12 2 22 7 12 12Z M2 12 12 17 22 12 M2 17 12 22 22 17",
    "class": "M3 4H21V17H3Z M12 17V21 M8 21H16 M7 12L10 9 13 12 17 8",
    "lab": "M8 3H16 M10 3V10L4 19Q3 21 6 21H18Q21 21 20 19L14 10V3 M8 14H16",
    "people": "M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M2 20Q2 14 9 14T16 20 M17 5Q22 8 17 11 M18 14Q22 15 22 20",
    "play": "M6 4L19 12 6 20Z",
    "pause": "M7 5V19M17 5V19",
    "next": "M4 5L15 12 4 19Z M19 5V19",
    "reset": "M4 5V11H10 M4 11A8 8 0 1 1 6 18",
    "eye": "M2 12Q12 -3 22 12Q12 27 2 12Z M15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12",
    "person": "M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21Q4 14 12 14T20 21",
    "settings": "M3 7H8 M12 7H21 M3 17H13 M17 17H21 M12 7A2 2 0 1 1 8 7A2 2 0 1 1 12 7 M17 17A2 2 0 1 1 13 17A2 2 0 1 1 17 17",
}


def icon(name, color="#c3d3e6"):
    source = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" stroke="{color}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    with QPainter(pix) as p:
        QSvgRenderer(source.encode()).render(p)
    return QIcon(pix)
