"""Desktop palette and scalable icons."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

STYLE = """
QWidget {background:#0e101b;color:#eff2ff;font:14px "Segoe UI","DejaVu Sans"}
QLabel,QStackedWidget,QScrollArea,QWidget#extra {background:transparent;border:0}
QFrame#card,QFrame#switch {background:#191d2d;border:1px solid #2b3045;border-radius:15px}
QFrame#nav {background:#141725;border-right:1px solid #282d40}
QFrame#inset {background:#202539;border:1px solid #323955;border-radius:11px}
QPushButton,QComboBox,QAbstractSpinBox {background:#242a40;border:1px solid #39415c;border-radius:9px;padding:8px 11px;min-height:20px}
QPushButton {font-weight:600}
QComboBox {padding-right:26px}
QComboBox::drop-down {width:23px;border:0}
QComboBox QAbstractItemView {background:#222940;selection-background-color:#44416b;selection-color:#ffffff;padding:5px;outline:none}
QAbstractSpinBox {padding-right:26px;selection-background-color:#6158a2}
QAbstractSpinBox::up-button,QAbstractSpinBox::down-button {width:25px;border:0;background:transparent}
QAbstractSpinBox::up-arrow,QAbstractSpinBox::down-arrow {width:0;height:0}
QAbstractSpinBox::up-button:hover,QAbstractSpinBox::down-button:hover {background:#3d4768;border-radius:6px}
QPushButton:hover,QComboBox:hover,QAbstractSpinBox:hover {background:#303854;border-color:#575f85}
QPushButton:pressed {background:#3a4267}
QPushButton#tab,QPushButton#segment {background:transparent;border:1px solid transparent;color:#adb6d3;padding:8px 6px}
QPushButton#tab {text-align:left;padding:11px 12px}
QPushButton#tab[mini="true"] {text-align:center;padding:11px 1px;font-size:12px}
QPushButton#tab:hover,QPushButton#segment:hover {background:#242940}
QPushButton#tab:checked,QPushButton#segment:checked,QPushButton:checked {background:#35325a;color:#ddd6ff;border-color:#514984}
QPushButton#go {background:#68e4c4;color:#082a27;border-color:#68e4c4}
QPushButton#go:hover {background:#98f1dc}
QPushButton#go:pressed {background:#4fcaa8}
QPushButton:disabled,QComboBox:disabled,QAbstractSpinBox:disabled,QPushButton#tab:disabled {background:#191d2d;color:#818aa9;border-color:#292f46}
QPushButton:focus,QPushButton#tab:focus,QComboBox:focus,QAbstractSpinBox:focus,QPushButton#go:focus,QPushButton#segment:focus {border:1px solid #b9adff}
QToolTip {color:#eef6ff;background:#272e46;border:1px solid #485477;padding:6px}
QProgressBar {background:#343951;border:0;border-radius:3px}
QProgressBar::chunk {background:#68e4c4;border-radius:3px}
QTableWidget {background:#191d2d;alternate-background-color:#1d2336;border:0;selection-background-color:#363558;selection-color:#f1eeff}
QTableWidget::item {border:0;padding:2px}
QTableWidget::item:hover {background:#303854}
QHeaderView::section {background:#272e45;color:#c3cae4;border:0;padding:8px 2px;font-size:12px;font-weight:600}
QScrollBar:vertical {width:9px;background:#141725}
QScrollBar::handle:vertical {background:#485170;border-radius:4px;min-height:24px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QSlider::groove:horizontal {height:5px;background:#383e5b;border-radius:2px}
QSlider::sub-page:horizontal {background:#9e90ff;border-radius:2px}
QSlider::handle:horizontal {width:14px;margin:-5px 0;background:#c9c1ff;border-radius:7px}
"""
PATHS = {
    "formula": "M20 5Q15 1 13 6L9 18Q7 24 3 19 M5 10H17 M15 15L21 21M21 15L15 21",
    "chart": "M3 3V21H21 M8 16V11 M13 16V6 M18 16V9",
    "compare": "M3 5H10V19H3Z M14 5H21V19H14Z M6 9H7 M17 9H18",
    "export": "M12 3V15 M7 10L12 15 17 10 M4 15V20H20V15",
    "book": "M12 6Q7 3 2 5V19Q7 17 12 20Q17 17 22 19V5Q17 3 12 6V20",
    "pulse": "M2 12H7L10 4 14 20 17 12H22",
    "info": "M12 10V16M12 6.8V7 M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12",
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
