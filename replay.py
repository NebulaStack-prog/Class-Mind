"""Side-by-side replay of one paired test with frozen memories."""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog, QHBoxLayout, QSlider, QVBoxLayout

from model import EVAL, QUESTIONS, STRATEGIES
from theme import icon
from view import FAINT, GOLD, INK, MINT, Classroom
from widgets import VIOLET, button, card, fmt, label, row, title


class Replay(QDialog):
    def __init__(self, parent, rooms, names, episodes):
        super().__init__(parent)
        self.setWindowTitle("ClassMind  ·  Сравнение двух классов")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        screen = parent.screen().availableGeometry()
        self.resize(min(1260, screen.width() - 48), min(830, screen.height() - 64))
        self.rooms = rooms
        self.clock = QTimer(self)
        self.clock.setInterval(420)
        self.clock.timeout.connect(self.forward)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        top = row(layout)
        top.addWidget(label("Один тест в двух условиях", 20, INK, True))
        top.addStretch()
        top.addWidget(
            label(
                f"Seed {rooms[0].seed}   ·   Тест {EVAL}   ·   Обучение до {episodes} эп.",
                13,
                FAINT,
            )
        )
        panels = row(layout, 14)
        self.views = []
        for room, name, color in zip(rooms, names, (VIOLET, MINT)):
            room.reset(EVAL)
            box = card(panels, 12)
            line = title(box, name, "class", color)
            state = label("", 13, color, True)
            line.addWidget(state)
            board = Classroom()
            board.setMinimumSize(310, 220)
            board.room = room
            board.setAccessibleName(name)
            box.addWidget(board, 1)
            latest = label("", 13, GOLD)
            box.addWidget(latest)
            stats = QHBoxLayout()
            box.addLayout(stats)
            numbers = []
            for key in ["Телефон", "Пропуски", "Награда", "Ср. балл"]:
                col = QVBoxLayout()
                col.setSpacing(2)
                num = label("", 18, color, True)
                col.addWidget(num)
                col.addWidget(label(key, 12, FAINT))
                stats.addLayout(col, 1)
                numbers.append(num)
            self.views.append((board, state, latest, numbers))
        layout.addWidget(
            label(
                "Луч показывает следующую проверку. Под классом — итог последнего шага и накопленные показатели.",
                13,
                FAINT,
            )
        )
        bottom = row(layout)
        self.play = button("Пуск", self.toggle, True)
        self.step = button("Шаг", self.forward_manual)
        self.step.setIcon(icon("next"))
        self.position = QSlider(Qt.Orientation.Horizontal)
        self.position.setRange(0, QUESTIONS)
        self.position.setAccessibleName("Номер вопроса")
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
        bottom.addWidget(button("Закрыть", self.close))
        self.render(0)
        self.finished.connect(self.pause)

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
        self.play.setText("Пуск")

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
                f"Финиш на {r.time}" if r.done else STRATEGIES[r.prediction.strategy]
            )
            if r.history:
                p, h, reward = r.history[-1]
                outcome = "обнаружен телефон" if h else "самостоятельно"
                latest.setText(
                    f"№ {r.time}   ·   Ученик {p.target + 1:02}   ·   {outcome}   ·   {fmt(reward, 2, True)}"
                )
            else:
                latest.setText("Проверок пока не было")
            m = r.metrics()
            for item, value in zip(
                nums,
                [
                    f"{fmt(m[8], 1)}%",
                    str(r.attempts - r.hits),
                    fmt(r.reward),
                    fmt(m[0], 1),
                ],
            ):
                item.setText(value)
        done = all(r.done for r in self.rooms)
        self.step.setEnabled(not done)
        self.count.setText(f"{t} / {QUESTIONS}")
        if done:
            self.pause()
