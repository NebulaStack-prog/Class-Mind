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

from model import ACTIONS, QUESTIONS, SIZE, STRATEGIES, Study
from theme import icon
from view import MINT, RED, BLUE, FAINT, GOLD, INK, Classroom
from widgets import (
    LEFT,
    RIGHT,
    button,
    cell,
    combo,
    fmt,
    grid,
    label,
    pane,
    row,
    tag,
)


class ClassroomPage(QObject):
    inline_details = False
    board_type = Classroom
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

    def fill_people(self):
        r = self.room
        for i, s in enumerate(r.students):
            values = (
                f"{i + 1:02}",
                f"{s.skill:.0%}",
                (
                    f"{r.confidence[i]:.0%}"
                    if r.variant & 1 and s.status == "Пишет"
                    else "–"
                ),
                s.switches,
                s.answered,
                s.answered - s.phones,
                s.phones,
                s.checks,
                s.caught,
                s.score,
                self.status_text(s),
            )
            for j, value in enumerate(values):
                item = cell(
                    value,
                    self.status_color(s) if j == 10 else INK,
                    LEFT if j in (0, 10) else RIGHT,
                )
                self.people.setItem(i, j, item)
        self.people.selectRow(self.student.currentIndex())

    @staticmethod
    def status_text(s):
        return "Предупреждение" if s.warned and s.status == "Пишет" else s.status

    @staticmethod
    def status_color(s):
        if s.status == "Удалён":
            return RED
        return GOLD if s.warned and s.status == "Пишет" else INK

    def pick(self, index, column):
        self.student.setCurrentIndex(index)
        self.picked.emit()

    def load(self, study: Study, mode: int):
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

    def change_speed(self):
        self.timer.setInterval((1500, 750, 300, 75)[self.speed.currentIndex()])
        self.board.sync(self.timer.isActive(), self.timer.interval())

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

    def single(self):
        self.timer.stop()
        self.tick()

    def tick(self):
        self.room.step()
        if self.room.done:
            self.timer.stop()
        self.refresh()

    def refresh(self):
        r = self.room
        running = self.timer.isActive()
        self.board.sync(running, self.timer.interval())
        self.play.setText(
            "Пауза"
            if running
            else "Повторить" if r.done else "Продолжить" if r.time else "Старт"
        )
        self.play.setIcon(icon("pause" if running else "play", "#092a24"))
        self.play.setAccessibleName(self.play.text())
        self.step.setEnabled(not r.done)
        self.bar.setValue(r.time)
        self.status.setText(
            f"{r.time + 1} / {QUESTIONS}"
            if not r.done
            else f"Завершено   {r.time} / {QUESTIONS}"
        )
        for w, v in zip(
            self.numbers,
            (
                fmt(r.metrics()[0]),
                r.hits,
                sum(s.status == "Удалён" for s in r.students),
            ),
        ):
            w.setText(str(v))
        p = r.prediction
        if p:
            rule_name = (
                STRATEGIES[p.strategy]
                if p.strategy >= 0
                else ("По оценке Q" if r.teacher_rl else "Случайный выбор")
            )
            self.target.setText(f"Ученик {p.target + 1:02}  ·  {rule_name}")
        else:
            self.target.setText("Контрольная завершена")
        lines = [f"Сумма наград   {fmt(r.reward, 3)}"]
        if p:
            lines.append(f"Прогноз телефона   {fmt(p.probability * 100)}%")
            if p.strategy >= 0 and r.teacher_rl:
                values = r.memory.teacher.get(p.state, (0, 0, 0))
                lines += [
                    f"Q   {name}   {fmt(q, 3)}" for name, q in zip(STRATEGIES, values)
                ]
        if r.history:
            prev, _, reward = r.history[-1]
            lines.append(
                f"№ {r.time}   Ученик {prev.target + 1:02}   {fmt(reward, 2, True)}"
            )
        self.teacher_detail.setText("\n".join(lines))
        self.inspect()

    def inspect(self):
        i = self.student.currentIndex()
        self.board.index = i
        self.board.update()
        r = self.room
        s = r.students[i]
        self.state.setText(self.status_text(s))
        self.state.setStyleSheet(f"font-size:13px;color:{self.status_color(s)}")
        self.score.setText(f"Балл   {s.score}")
        info = [f"Проверки   {s.checks}     Обнаружения   {s.caught}"]
        if s.status == "Пишет" and r.student_rl:
            q = r.memory.pupils[i].get(r.observe(i), (0, 0))
            info.append(f"Q   Сам   {fmt(q[0], 3)}     Телефон   {fmt(q[1], 3)}")
        self.q_values.setText("\n".join(info))
        self.history.setRowCount(min(10, len(s.log)))
        for j, (n, a, score) in enumerate(reversed(s.log[-10:])):
            color = {ACTIONS[0]: BLUE, "Выбыл": RED}.get(a, GOLD)
            for k, item in enumerate(
                (cell(n, FAINT), cell(a, color, LEFT), cell(score))
            ):
                self.history.setItem(j, k, item)
