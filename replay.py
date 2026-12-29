"""Side-by-side replay of one paired test with frozen memories."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QSlider, QVBoxLayout

from model import EVAL, QUESTIONS, STRATEGIES
from theme import icon
from view import FAINT, INK, Classroom
from widgets import button, fmt, label, pane, row


class Replay(QDialog):
    board_type = Classroom
    length = QUESTIONS
    step_title = "Следующий вопрос"
    position_title = "Номер вопроса"

    def __init__(self, parent, rooms, names, episodes):
        super().__init__(parent)
        self.setWindowTitle("ClassMind – парное воспроизведение")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        screen = parent.screen().availableGeometry()
        self.resize(min(1260, screen.width() - 48), min(830, screen.height() - 64))
        self.rooms = rooms
        self.clock = QTimer(self)
        self.clock.setInterval(420)
        self.clock.timeout.connect(self.forward)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)
        top = row(layout)
        top.addWidget(label("Демонстрация одного теста", 16, INK, True))
        top.addStretch()
        top.addWidget(
            label(
                f"Серия {rooms[0].seed}     Эпизоды обучения  {episodes}",
                13,
                FAINT,
            )
        )
        panels = row(layout, 14)
        self.views = []
        for room, name in zip(rooms, names):
            room.reset(EVAL)
            box = pane(panels, 10)
            panels.setStretch(panels.count() - 1, 1)
            box.addWidget(label(name, 15, INK, True))
            state = label("", 13, FAINT)
            state.setFixedHeight(22)
            box.addWidget(state)
            board = self.board_type()
            board.setMinimumSize(246, 180)
            board.index = -1
            board.room = room
            board.setAccessibleName(name)
            box.addWidget(board, 1)
            latest = label("", 12, FAINT)
            latest.setMinimumWidth(1)
            latest.setFixedHeight(22)
            box.addWidget(latest)
            stats = QHBoxLayout()
            box.addLayout(stats)
            numbers = []
            for key in ["Телефон", "Пропуски", "Сумма", "Балл"]:
                col = QVBoxLayout()
                col.setSpacing(2)
                num = label("", 15, INK, True)
                num.setFixedHeight(24)
                col.addWidget(num)
                col.addWidget(label(key, 12, FAINT))
                stats.addLayout(col, 1)
                numbers.append(num)
            self.views.append((board, state, latest, numbers))
        bottom = row(layout)
        self.play = button("Старт", self.toggle, True)
        self.step = button(self.step_title, self.forward_manual)
        self.step.setIcon(icon("next"))
        self.step.setAccessibleName(self.step_title)
        self.step.setToolTip(self.step_title)
        self.play.setFixedWidth(130)
        self.position = QSlider(Qt.Orientation.Horizontal)
        self.position.setRange(0, self.length)
        self.position.setAccessibleName(self.position_title)
        self.position.valueChanged.connect(self.render)
        self.position.sliderPressed.connect(self.pause)
        self.count = label("", 14, INK, True)
        self.count.setMinimumWidth(84)
        self.restart = button("Сначала", self.reset)
        bottom.addWidget(self.play)
        bottom.addWidget(self.step)
        bottom.addWidget(self.position, 1)
        bottom.addWidget(self.count)
        bottom.addWidget(self.restart)
        self.close_btn = button("Закрыть", self.close)
        bottom.addWidget(self.close_btn)
        self.render(0)
        self.finished.connect(self.pause)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.step.setText(self.step_title if self.width() >= 850 else "Шаг")

    def toggle(self):
        if self.clock.isActive():
            self.pause()
        else:
            if all(room.done for room in self.rooms):
                self.reset()
            self.play.setText("Пауза")
            self.clock.start()

    def pause(self):
        self.clock.stop()
        self.play.setText(
            "Повторить"
            if all(r.done for r in self.rooms)
            else "Продолжить" if self.position.value() else "Старт"
        )

    def forward_manual(self):
        self.pause()
        self.forward()

    def forward(self):
        self.position.setValue(self.position.value() + 1)

    def reset(self):
        self.pause()
        self.position.setValue(0)

    def render(self, t):
        for r, (board, state, latest, nums) in zip(self.rooms, self.views):
            if t < r.time:
                r.reset(EVAL)
            while r.time < t and not r.done:
                r.step()
            board.update()
            state.setText(
                f"Завершено вопросов   {r.time}"
                if r.done
                else STRATEGIES[r.prediction.strategy]
            )
            if r.history:
                p, h, reward = r.history[-1]
                outcome = "обнаружен телефон" if h else "самостоятельно"
                latest.setText(
                    f"№ {r.time}   Ученик {p.target + 1:02}   {outcome}   {fmt(reward, 2, True)}"
                )
            else:
                latest.setText("")
            m = r.metrics()
            for item, value in zip(
                nums,
                [
                    f"{fmt(m[8])} %",
                    str(r.attempts - r.hits),
                    fmt(r.reward),
                    fmt(m[0]),
                ],
            ):
                item.setText(value)
        done = all(r.done for r in self.rooms)
        self.step.setEnabled(not done)
        self.count.setText(f"{max(r.time for r in self.rooms)} / {QUESTIONS}")
        if done:
            self.pause()
