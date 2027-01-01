"""Frozen classroom playback and the pupil register."""

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from model import QUESTIONS, SIZE
from theme import icon
from view import MINT, RED, BLUE, FAINT, GOLD, INK
from widgets import (
    button,
    combo,
    grid,
    label,
    pane,
    row,
    tag,
)


class ClassroomPage(QObject):
    inline_details = False
    picked = Signal()

    def __init__(self, page: QWidget, people_page: QWidget):
        super().__init__(page)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.layout = QHBoxLayout(page)
        self.layout.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(8)
        self.layout.addLayout(left, 1)
        self.board = self.board_type()
        self.board.setMinimumSize(300, 226)
        self.board.setCursor(Qt.CursorShape.PointingHandCursor)
        self.board.setToolTip(
            "Выберите ученика за партой. Луч указывает следующую проверку, полоски – последние ответы."
        )
        left.addWidget(self.board, 1)
        strip = pane(left, 10)
        strip.parentWidget().setFixedHeight(64)
        self.controls = row(strip, 8)
        self.play = button("Старт", self.toggle, True)
        self.step = button("Следующий вопрос", self.single)
        self.replay = button("Сначала", self.reset)
        self.speed = combo(["1×", "2×", "5×", "20×"])
        self.speed.setAccessibleName("Скорость симуляции")
        self.speed.currentIndexChanged.connect(self.change_speed)
        self.speed.setToolTip("Скорость показа")
        for w, tip in [
            (self.play, "Запустить или приостановить   Ctrl+Enter"),
            (self.step, "Следующий вопрос   Ctrl+→"),
            (self.replay, "Сначала   Ctrl+R"),
        ]:
            w.setToolTip(tip)
            w.setAccessibleName(w.text())
            self.controls.addWidget(w, 1)
        self.controls.addWidget(self.speed)
        self.controls.setStretch(0, 1)
        self.controls.setStretch(2, 1)
        for control in (self.play, self.step, self.replay, self.speed):
            control.setFixedHeight(42)
        self.speed.setFixedWidth(86)
        # Keep changing text and scrollbars inside a separate column.
        self.side = QScrollArea()
        self.side.setWidgetResizable(True)
        self.side.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.layout.addWidget(self.side)
        container = QWidget()
        self.side.setWidget(container)
        column = QVBoxLayout(container)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        info = pane(column, 14)
        self.info = info
        line = row(info)
        line.addWidget(label("Вопрос", 16, INK, True))
        line.addStretch()
        self.status = label("", 15, MINT, True)
        line.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setRange(0, QUESTIONS)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(5)
        self.bar.setAccessibleName("Завершено вопросов")
        info.addWidget(self.bar)
        self.numbers = []
        stats = row(info, 6)
        for caption, tip in [
            ("Ср. балл", "Среднее по всем 18 ученикам, выбывшие получают ноль."),
            ("Поимки", "Число обнаруженных попыток, включая предупреждения."),
            ("Выбыло", "Участники, получившие второе замечание."),
        ]:
            line = QVBoxLayout()
            line.setSpacing(2)
            stats.addLayout(line, 1)
            text = label(caption, 12, FAINT)
            text.setToolTip(tip)
            value = label("0", 21, (INK, GOLD, RED)[len(self.numbers)], True)
            value.setToolTip(tip)
            self.numbers.append(value)
            line.addWidget(value)
            line.addWidget(text)
        info = pane(column, 14)
        if self.inline_details:
            info.addWidget(label("Преподаватель", 15, INK, True))
        else:
            self.teacher_button = self.disclosure(info, "Преподаватель")
        self.target = label("", 14, GOLD, True)
        self.target.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        info.addWidget(self.target)
        if self.inline_details:
            self.teacher_stats = self.statistics(info, ("Проверок", "Пропусков", "Награда"))
        else:
            self.teacher_detail = label("", 13, FAINT)
            info.addWidget(self.teacher_detail)
            self.teacher_detail.hide()
            self.teacher_detail.setFixedHeight(112)
            self.teacher_button.toggled.connect(self.teacher_detail.setVisible)
        info = pane(column, 14)
        column.setStretch(2, 1)
        if self.inline_details:
            info.addWidget(label("Ученик", 15, INK, True))
        else:
            self.pupil_button = self.disclosure(info, "Ученик")
        self.student = combo(
            [f"Ученик {i + 1:02}   Парта {i // 2 + 1}" for i in range(SIZE)]
        )
        self.student.setAccessibleName("Выбранный ученик")
        info.addWidget(self.student)
        line = row(info)
        self.state = label("", 13)
        self.score = label("", 14, INK, True)
        line.addWidget(self.state)
        line.addStretch()
        line.addWidget(self.score)
        if self.inline_details:
            self.observation = label("", 13, FAINT)
            info.addWidget(self.observation)
            self.pupil_stats = self.statistics(info, ("Проверок", "Навык", "Риск"))
        else:
            self.q_values = label("", 13, FAINT)
            info.addWidget(self.q_values)
            self.q_values.hide()
            self.q_values.setFixedHeight(38)
            self.pupil_button.toggled.connect(self.q_values.setVisible)
        self.history = grid(["Вопрос", "Ответ", "Балл"], 0, left=(1,))
        header = self.history.horizontalHeader()
        for j, width in [(0, 67), (2, 53)]:
            header.setSectionResizeMode(j, QHeaderView.ResizeMode.Fixed)
            self.history.setColumnWidth(j, width)
        header.setMinimumSectionSize(40)
        self.history.setColumnWidth(2, 53)
        self.history.verticalHeader().setDefaultSectionSize(28)
        self.history.setAccessibleName("Последние ответы ученика")
        self.history.setMinimumHeight(104)
        self.history.setVerticalScrollMode(self.history.ScrollMode.ScrollPerPixel)
        info.addWidget(self.history, 1)
        self.legend = row(info, 10)
        tag(self.legend, "Самостоятельно", BLUE)
        tag(self.legend, "Телефон", GOLD)
        self.legend.addStretch()
        self.board.picked.connect(self.student.setCurrentIndex)
        self.student.currentIndexChanged.connect(self.inspect)
        self.build_people(people_page)

    @staticmethod
    def statistics(layout, names):
        stats = row(layout, 4)
        values = []
        for name in names:
            column = QVBoxLayout()
            column.setSpacing(1)
            stats.addLayout(column, 1)
            column.addWidget(label(name, 12, FAINT))
            value = label("0", 15, INK, True)
            value.setAccessibleName(name)
            column.addWidget(value)
            values.append(value)
        return values

    @staticmethod
    def disclosure(layout, name):
        line = row(layout)
        line.addWidget(label(name, 15, INK, True))
        line.addStretch()
        b = button("Подробнее")
        b.setObjectName("link")
        b.setCheckable(True)
        b.setAccessibleName(f"{name}. Подробнее")
        b.toggled.connect(lambda opened: b.setText("Скрыть" if opened else "Подробнее"))
        line.addWidget(b)
        return b

    def compact(self, small: bool):
        pad = 8 if small else 14
        self.layout.setContentsMargins(pad, pad, pad, pad)
        self.side.setFixedWidth(276 if small else 336)
        self.info.setContentsMargins(pad, pad, pad, pad)
        self.info.setSpacing(6 if small else 10)
        self.layout.setSpacing(8 if small else 12)
        narrow = self.layout.parentWidget().window().width() < 810
        for b in (self.step, self.play, self.replay):
            b.setStyleSheet(
                "padding:3px;font-size:12px"
                if narrow
                else "padding:5px;font-weight:600"
            )
        self.speed.setFixedWidth(78 if narrow else 86)
        self.speed.setStyleSheet("padding-left:6px;font-size:12px" if narrow else "")
        self.controls.setStretch(0, 4 if narrow else 1)
        self.controls.setStretch(2, 3 if narrow else 1)
        self.step.setText("Шаг" if narrow else "Далее" if small else "Следующий вопрос")
        self.controls.setStretch(1, 2 if narrow else 1 if small else 2)
        self.replay.setText("Заново" if small else "Сначала")
        self.step.setIcon(icon("next"))
        self.replay.setIcon(icon("reset"))

    def build_people(self, page):
        layout = QVBoxLayout(page)
        layout.setContentsMargins(12, 12, 12, 12)
        columns = [
            ("Ученик", "Выберите строку, чтобы открыть ответы в аудитории."),
            ("Навык", "Базовая вероятность самостоятельного успеха."),
            ("Уверенность", "Оценка шанса до ответа на следующий вопрос."),
            ("Смены", "Число переключений между способами ответа."),
            ("Ответы", "Сколько раз ученик ответил на вопрос."),
            ("Сам", "Самостоятельные ответы."),
            ("Телефон", "Число ответов с телефоном."),
            ("Проверки", "Сколько раз ученика проверили."),
            ("Поимки", "Сколько попыток с телефоном обнаружено."),
            ("Балл", "Текущий балл, при выбытии обнуляется."),
            ("Статус", "Состояние участника на текущем шаге."),
        ]
        self.people = grid([n for n, _ in columns], SIZE, left=(0, 10))
        self.people.setAccessibleName("Ученики текущей контрольной")
        for j, (_, hint) in enumerate(columns):
            self.people.horizontalHeaderItem(j).setToolTip(hint)
        for j, width in [(2, 113), (6, 84), (7, 85), (8, 118), (10, 154)]:
            self.people.horizontalHeader().setSectionResizeMode(
                j, QHeaderView.ResizeMode.Fixed
            )
            self.people.setColumnWidth(j, width)
        self.people.horizontalHeader().setMinimumSectionSize(72)
        self.people.cellClicked.connect(self.pick)
        self.people.cellActivated.connect(self.pick)
        layout.addWidget(self.people)

    def pick(self, index, column):
        self.student.setCurrentIndex(index)
        self.picked.emit()

    def load(self, study, mode: int):
        self.study = study
        self.mode = mode
        self.reset()

    def reset(self):
        self.timer.stop()
        self.room = self.study.demo(self.mode)
        self.board.room = self.room
        self.change_speed()
        self.refresh()
        self.fill_people()

    def pause(self):
        if self.timer.isActive():
            self.timer.stop()
            self.refresh()

    def toggle(self):
        if self.timer.isActive():
            self.pause()
            return
        if self.room.done:
            self.reset()
        self.timer.start()
        self.refresh()
    @staticmethod
    def status_color(s):
        if s.status == "Удалён":
            return RED
        return GOLD if s.warned and s.status == "Пишет" else INK
