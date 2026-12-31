"""ClassMind desktop entry point and navigation."""

import sys
import threading
import webbrowser

from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from classroom import ClassroomPage
from experiments import ExperimentPage
from formulas import FormulaPage
from model import MODES, VERSION
from theme import STYLE, icon
from training import TrainingPage
from view import INK, MINT
from widgets import button, combo, label


class App(QWidget):
    additional_tabs = ()
    modes = MODES
    mode_tabs = (0, 1, 2)
    version = VERSION
    room_page = ClassroomPage
    training_page = TrainingPage
    experiment_page = ExperimentPage
    formula_page = FormulaPage

    def __init__(self):
        super().__init__()
        self.lab_server = None
        self.setWindowTitle(f"ClassMind {self.version}")
        self.setWindowIcon(icon("mark", MINT))
        self.setStyleSheet(STYLE)
        screen = self.screen().availableGeometry()
        self.resize(min(1380, screen.width() - 24), min(860, screen.height() - 48))
        shell = QVBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("bar")
        bar.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        shell.addWidget(bar)
        self.top = QHBoxLayout(bar)
        self.top.setContentsMargins(16, 3, 16, 3)
        self.top.setSpacing(6)
        self.mark = QLabel()
        self.mark.setPixmap(self.windowIcon().pixmap(25, 25))
        self.top.addWidget(self.mark)
        self.brand = label("ClassMind", 18, INK, True)
        self.top.addWidget(self.brand)
        self.top.addStretch()

        self.tabs = QStackedWidget()
        shell.addWidget(self.tabs)
        self.pages = []
        self.group = QButtonGroup(self)
        names = (
            "Аудитория",
            "Ученики",
            "Обучение",
            "Эксперименты",
            "Формулы",
        ) + self.additional_tabs
        for i, name in enumerate(names):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            page = QWidget()
            scroll.setWidget(page)
            self.pages.append(page)
            self.tabs.addWidget(scroll)
            tab = button(name, lambda checked=False, i=i: self.tabs.setCurrentIndex(i))
            tab.setObjectName("tab")
            tab.setCheckable(True)
            tab.setShortcut(QKeySequence(f"Alt+{i + 1}"))
            tab.setToolTip(f"{name}   Alt+{i + 1}")
            self.group.addButton(tab, i)
            self.top.addWidget(tab)
        self.group.button(0).setChecked(True)
        self.top.addStretch()
        self.mode = combo(self.modes)
        policy = self.mode.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.mode.setSizePolicy(policy)
        self.mode.setCurrentIndex(3)
        self.mode.setAccessibleName("Режим класса")
        self.mode.setToolTip(
            "Смена режима повторяет контрольную с начала. Память каждого режима сохраняется."
        )
        self.top.addWidget(self.mode)
        self.classroom = self.room_page(self.pages[0], self.pages[1])
        self.training = self.training_page(self.pages[2], self.mode, self.open_research)
        self.experiments = self.experiment_page(self.pages[3])
        self.formulas = self.formula_page(self.pages[4])
        self.classroom.picked.connect(lambda: self.tabs.setCurrentIndex(0))
        self.training.busy.connect(self.training_active)
        self.training.changed.connect(self.restart)
        self.mode.currentIndexChanged.connect(self.restart)
        self.tabs.currentChanged.connect(self.switch_tab)
        self.room_keys = []
        for key, b in [
            ("Ctrl+Return", self.classroom.play),
            ("Ctrl+Right", self.classroom.step),
            ("Ctrl+R", self.classroom.replay),
        ]:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(b.click)
            self.room_keys.append(shortcut)
        self.restart()
        self.switch_tab(0)

    def restart(self):
        study = self.training.study
        self.classroom.load(study, self.mode.currentIndex())

    def training_active(self, busy: bool):
        for i in (0, 1):
            self.group.button(i).setEnabled(not busy)
        self.mode.setEnabled(not busy)

    def switch_tab(self, index: int):
        self.group.button(index).setChecked(True)
        if any(b.hasFocus() for b in self.group.buttons()):
            self.group.button(index).setFocus()
        self.classroom.pause()
        if index == 1:
            self.classroom.fill_people()
        for shortcut in self.room_keys:
            shortcut.setEnabled(index == 0)
        self.arrange()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.arrange()

    def arrange(self):
        width = self.width()
        narrow = width < 1170 + 120 * len(self.additional_tabs)
        self.brand.setVisible(not narrow)
        self.mark.setVisible(width >= 900)
        self.top.setSpacing(2 if narrow else 6)
        self.top.setContentsMargins(6 if narrow else 18, 8, 6 if narrow else 18, 8)
        self.mode.setVisible(self.tabs.currentIndex() in self.mode_tabs)
        self.mode.setFixedWidth(
            205
            if width < 1000 and self.additional_tabs
            else 226 if width < 900 else 251
        )
        self.training.compact(width < 970)
        for tab, glyph in zip(
            self.group.buttons(), ("class", "people", "chart", "lab", "math", "people")
        ):
            tab.setIcon(
                icon(glyph, MINT if tab.isChecked() else "#b1bfda")
                if not narrow
                else QIcon()
            )
            tab.setStyleSheet(
                "QPushButton#tab {font-size:12px;padding:10px 3px}"
                if width < 820
                else (
                    "QPushButton#tab {font-size:13px;padding:10px 5px}"
                    if narrow
                    else ""
                )
            )
        self.classroom.compact(width < 980 or self.height() < 660)
        self.experiments.compact(width < 930)
        self.formulas.compact(width < 960)

    def open_research(self):
        from lab import server

        try:
            if self.lab_server is None:
                self.lab_server = server()
                threading.Thread(
                    target=self.lab_server.serve_forever, daemon=True
                ).start()
            if not webbrowser.open(self.lab_server.url):
                QMessageBox.information(
                    self, "Откройте в браузере", self.lab_server.url
                )
        except (OSError, ValueError, webbrowser.Error) as error:
            QMessageBox.warning(self, "Не удалось открыть лабораторию", str(error))

    def closeEvent(self, event):
        self.classroom.pause()
        self.training.shutdown()
        self.experiments.shutdown()
        if self.lab_server is not None:
            self.lab_server.shutdown()
            self.lab_server.server_close()
            self.lab_server = None
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = App()
    w.show()
    sys.exit(app.exec())
