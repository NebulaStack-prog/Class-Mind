"""Desktop viewer and paired experiment for ClassMind 2.0."""

import sys
import math
from statistics import mean, stdev
from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, QElapsedTimer, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPen, QColor
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QStackedWidget,
    QGridLayout,
    QProgressBar,
)
from theme import STYLE, icon
from widgets import button, combo, label, row, pane, rule, spin, tag
from view import (
    scenery,
    box,
    panel,
    head,
    pupil,
    text,
    rect,
    EDGE,
    MINT,
    BLUE,
    GOLD,
    RED,
    FAINT,
    INK,
    DESKS,
)
from spatial import Room, Policy, position, SEATS, RADIUS, HALF, LIMIT, COUNT


def clock(t):
    return f"{t//60:02}:{t%60:02}"


class Board(QWidget):
    picked = Signal(int)

    def __init__(self):
        super().__init__()
        self.bg = scenery()
        self.index = 7
        self.f = 0
        self.setMinimumSize(500, 375)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def transform_room(self):
        k = min(self.width() / 400, self.height() / 300)
        return k, self.width() / 2 - 200 * k, self.height() / 2 - 150 * k

    def mousePressEvent(self, e):
        k, a, b = self.transform_room()
        for i, (x, y) in enumerate(SEATS):
            if (
                abs((e.position().x() - a) / k - x) < 20
                and abs((e.position().y() - b) / k - y) < 20
            ):
                self.picked.emit(i)
                break

    def paintEvent(self, e):
        r = self.room
        k, a, b = self.transform_room()
        t = r.time + self.f
        with QPainter(self) as p:
            p.translate(a, b)
            p.scale(k, k)
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(0, 0, 400, 300), 9, 9)
            p.setClipPath(clip)
            p.drawPixmap(0, 0, self.bg)
            text(
                p,
                134,
                8,
                132,
                22,
                "Итоги" if r.done else f"{clock(LIMIT-r.time)}   ·   {COUNT} вопросов",
                "#fff1d2",
                10,
                True,
            )
            for x, y in DESKS:
                box(p, x - 41, y - 7, 86, 24, "#4c261c21")
                panel(p, x - 42, y - 12, 84, 24, "#795437")
                panel(p, x - 42, y - 12, 84, 20, "#b88156")
                box(p, x - 41, y - 11, 82, 1, "#e2af77")
            x, y = position(t)
            if not r.done:
                cone = QPainterPath(QPointF(x, y))
                cone.arcTo(
                    QRectF(x - RADIUS, y - RADIUS, 2 * RADIUS, 2 * RADIUS),
                    -math.degrees(r.angle - HALF),
                    -math.degrees(2 * HALF),
                )
                cone.closeSubpath()
                p.setPen(QPen(QColor("#c5ffea92"), 0.8))
                p.setBrush(QColor("#42ffdc72"))
                p.drawPath(cone)
            for i, (u, v) in enumerate(SEATS):
                s = r.students[i]
                if r.checked == i and not r.done:
                    rect(p, u - 20, v - 17, 40, 37, "#50fff088", 4, "#fff08c")
                p.save()
                p.translate(u, v)
                pupil(
                    p,
                    0,
                    0,
                    i,
                    s,
                    t,
                    self.index == i,
                    0.35 if s.phase == "Думает" else None,
                )
                if s.phase == "Смотрит":
                    head(p, 3 if x > u else -3, -4, i, y > v)
                    box(p, -4, -16, 8, 2, MINT)
                if s.status != "Удалён":
                    box(p, -6, 12, 12, 2, EDGE)
                    box(p, -6, 12, round(12 * s.answered / COUNT), 2, MINT)
                text(p, -13, 16, 26, 12, f"{i+1:02}", "#fff4df", 8, True)
                p.restore()
            p.translate(x, y)
            stride = round(2 * math.sin(9 * t))
            box(p, -8, 3, 17, 4, "#550e0e1b")
            for d in (-1, 1):
                box(p, 3 * d - 2, -1 + d * stride, 4, 6, EDGE)
                box(p, d * 7 - 1, -4 + d * stride, 3, 4, "#edb584")
            panel(p, -7, -9, 15, 10, "#343746")
            box(p, -2, -8, 5, 4, "#eee9df")
            box(p, 0, -6, 2, 5, "#ba5954")
            head(p, round(2 * math.cos(r.angle)), -13, 7, math.sin(r.angle) >= 0)


class Studio(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ClassMind 2.0  ·  Исследование")
        self.setWindowIcon(icon("mark", MINT))
        self.resize(1140, 730)
        self.running = False
        self.models = [Policy("D"), Policy("E")]
        self.seed = 28
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 14)
        root.setSpacing(12)
        top = row(root)
        top.addWidget(label("ClassMind", 23, INK, True))
        top.addWidget(label("2.0", 15, MINT, True))
        top.addSpacing(20)
        self.tabs = []
        self.pages = QStackedWidget()
        for j, (name, symbol) in enumerate(
            [("Аудитория", "class"), ("Эксперимент", "lab")]
        ):
            b = button(name, lambda _, i=j: self.switch(i))
            b.setObjectName("tab")
            b.setCheckable(True)
            b.setIcon(icon(symbol))
            top.addWidget(b)
            self.tabs.append(b)
        top.addStretch()
        self.info = label("", 13, FAINT)
        top.addWidget(self.info)
        root.addWidget(self.pages, 1)
        page = QWidget()
        self.pages.addWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        line = row(layout)
        self.mode = combo(["D · Взаимное обучение", "E · Фиксированный учитель"])
        line.addWidget(self.mode)
        self.start = button("Пуск", self.toggle, True)
        self.start.setFixedWidth(116)
        line.addWidget(self.start)
        for name, fn, symbol in [
            ("Шаг", self.step, "next"),
            ("Сначала", self.reset, "reset"),
        ]:
            b = button(name, fn)
            b.setIcon(icon(symbol))
            line.addWidget(b)
        line.addStretch()
        self.speed = combo(["1×", "2×", "5×", "10×", "30×"])
        line.addWidget(self.speed)
        area = row(layout, 16)
        layout.setStretch(1, 1)
        self.board = Board()
        area.addWidget(self.board, 1)
        side = QWidget()
        side.setFixedWidth(310)
        area.addWidget(side)
        col = QVBoxLayout(side)
        col.setContentsMargins(0, 0, 0, 0)
        details = pane(col, 14)
        self.pick = combo([f"Ученик {i:02}" for i in range(1, 19)])
        details.addWidget(self.pick)
        self.pick.setCurrentIndex(self.board.index)
        self.fields = []
        for title in [
            "Действие",
            "Ответы",
            "Баллы",
            "Оценка ученика",
            "Q сам / телефон",
            "Уровень знаний",
            "Предупреждение",
        ]:
            line = row(details)
            line.addWidget(label(title, 13, FAINT))
            line.addStretch()
            value = label("", 13, INK, True)
            line.addWidget(value)
            self.fields.append(value)
        rule(details)
        self.teacher = label("", 14, GOLD, True)
        self.stats = label("", 13)
        details.addWidget(self.teacher)
        details.addWidget(self.stats)
        details.addStretch()
        log = pane(col, 14)
        log.addWidget(label("События", 16, INK, True))
        self.logs = [label("", 13, FAINT) for _ in range(4)]
        for l in self.logs:
            log.addWidget(l)
        log.addStretch()
        line = row(layout, 16)
        for name, color in [
            ("Читает / думает", FAINT),
            ("Отвечает", BLUE),
            ("Смотрит", MINT),
            ("Телефон", GOLD),
            ("Удалён", RED),
        ]:
            tag(line, name, color)
        line.addStretch()
        self.mode.currentIndexChanged.connect(self.reset)
        self.pick.currentIndexChanged.connect(self.refresh)
        self.board.picked.connect(self.pick.setCurrentIndex)
        self.build_lab()
        self.elapsed = QElapsedTimer()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(25)
        self.reset()
        self.switch(0)

    def switch(self, i):
        self.pause()
        self.pages.setCurrentIndex(i)
        for k, b in enumerate(self.tabs):
            b.setChecked(i == k)

    def pause(self):
        self.running = False
        self.start.setText("Пуск")
        self.start.setIcon(icon("play", "#10252b"))

    def reset(self):
        self.pause()
        self.board.room = Room(self.models[self.mode.currentIndex()], self.seed)
        self.board.f = 0
        self.refresh()

    def toggle(self):
        if self.running:
            return self.pause()
        if self.board.room.done:
            self.reset()
        self.running = True
        self.start.setText("Пауза")
        self.start.setIcon(icon("pause", "#10252b"))
        self.elapsed.start()

    def step(self):
        self.pause()
        self.board.f = 0
        self.board.room.step()
        self.refresh()

    def tick(self):
        if not self.running:
            return
        b = self.board
        b.f += (
            min(150, self.elapsed.restart()) * int(self.speed.currentText()[:-1]) / 1000
        )
        while b.f >= 1:
            b.room.step()
            b.f -= 1
            if b.room.done:
                self.pause()
                b.f = 0
            self.refresh()
        b.update()

    def refresh(self):
        b = self.board
        r = b.room
        b.index = self.pick.currentIndex()
        s = r.students[b.index]
        ago = r.time - s.seen
        signal = (
            "Нет данных"
            if ago > 5
            else ("Рядом" if s.near else "В стороне") + f" · {ago} с"
        )
        qa, qb = r.policy.tables[b.index].get(s.state, [0, 0])
        for l, v in zip(
            self.fields,
            [
                s.phase,
                f"{s.answered} / {COUNT}",
                str(s.score),
                signal,
                f"{qa:.2f} / {qb:.2f}" if s.state is not None else "–",
                f"{s.skill:.0%}",
                "Есть" if s.warned else "Нет",
            ],
        ):
            l.setText(v)
        self.teacher.setText(
            ("По прогнозу", "Давно не проверял", "Мало проверок")[r.strategy]
            + "  ·  "
            + (f"№ {r.checked+1:02}" if r.checked is not None and not r.done else "–")
        )
        score, _, hits, _, out = r.metrics()
        self.stats.setText(f"Средний балл  {score:.1f}     Удалено  {out}")
        for i, l in enumerate(self.logs):
            if i < len(r.events):
                time, j, event = r.events[i]
                l.setText(f"{clock(time)}    № {j+1:02}    {event}")
            else:
                l.setText("Пока нет событий" if not i else "")
        self.info.setText(f"Класс {self.seed}    ·    Обучение {r.policy.episodes} эп.")
        b.update()

    def build_lab(self):
        page = QWidget()
        self.pages.addWidget(page)
        col = QVBoxLayout(page)
        col.setSpacing(16)
        col.addWidget(label("Сравнение стратегий преподавателя", 22, INK, True))
        col.addWidget(
            label(
                "D выбирает способ проверки через Q-обучение. E всегда проверяет по прогнозу. Ученики обучаются в обоих режимах.",
                13,
                FAINT,
            )
        )
        line = row(col)
        self.inputs = []
        for title, lo, hi, val in [
            ("Класс", 1, 99999, 28),
            ("Обучение", 0, 2000, 60),
            ("Проверка", 2, 500, 20),
        ]:
            line.addWidget(label(title))
            field = spin(lo, hi, val)
            field.setFixedWidth(106)
            line.addWidget(field)
            self.inputs.append(field)
        line.addStretch()
        self.go = button("Сравнить", self.compare, True)
        line.addWidget(self.go)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setTextVisible(False)
        self.progress.setStyleSheet(
            "QProgressBar{background:#26344a;border-radius:3px}QProgressBar::chunk{background:#61e1c0;border-radius:3px}"
        )
        col.addWidget(self.progress)
        self.message = label(
            "После проверки обученные агенты появятся в аудитории.", 14, MINT
        )
        col.addWidget(self.message)
        panel_layout = pane(col, 22)
        table = QGridLayout()
        table.setVerticalSpacing(21)
        table.setHorizontalSpacing(18)
        for j in (1, 2, 3):
            table.setColumnMinimumWidth(j, 74)
        panel_layout.addLayout(table)
        self.cells = []
        for i, name in enumerate(
            [
                "В среднем за тест",
                "Балл одного ученика",
                "Попытки за класс",
                "Обнаружено",
                "Завершено без обнаружения",
                "Удалено учеников",
            ]
        ):
            table.addWidget(label(name, 15, INK if i else FAINT, True), i, 0)
            fields = []
            for j, title in enumerate(["D", "E", "D − E", "Станд. ошибка разности"]):
                l = label(title if not i else "–", 14, MINT if j == 2 else INK, True)
                l.setMinimumWidth(75 if j < 3 else 205)
                table.addWidget(l, i, j + 1, Qt.AlignmentFlag.AlignRight)
                fields.append(l)
            if i:
                self.cells.append(fields)
        col.addStretch()
        self.job = QTimer(self)
        self.job.timeout.connect(self.pair)

    def compare(self):
        if self.job.isActive():
            self.message.setText("Остановлено. В аудитории остались прежние агенты.")
            self.progress.setValue(0)
            self.unlock()
            return
        self.key, self.train, self.test = [x.value() for x in self.inputs]
        self.pending = [Policy("D"), Policy("E")]
        self.samples = []
        self.n = 0
        self.progress.setRange(0, self.train + self.test)
        self.progress.setValue(0)
        for group in self.cells:
            for l in group:
                l.setText("–")
        for x in self.inputs:
            x.setEnabled(False)
        self.go.setText("Остановить")
        self.tabs[0].setEnabled(False)
        self.job.start(1)

    def unlock(self):
        self.job.stop()
        self.tabs[0].setEnabled(True)
        self.go.setText("Сравнить")
        for x in self.inputs:
            x.setEnabled(True)

    def pair(self):
        training = self.n < self.train
        trial = self.n if training else self.n - self.train + 1
        results = [Room(p, self.key, trial, training).run() for p in self.pending]
        if not training:
            self.samples.append(results)
        self.n += 1
        self.progress.setValue(self.n)
        self.message.setText(
            f"Обучение  {self.n} / {self.train}"
            if training
            else f"Проверка  {trial} / {self.test}"
        )
        if self.n == self.train + self.test:
            self.unlock()
            self.models = self.pending
            self.seed = self.key
            self.reset()
            for i, group in enumerate(self.cells):
                d, e = zip(*[(a[i], b[i]) for a, b in self.samples])
                diff = [x - y for x, y in zip(d, e)]
                for l, v in zip(
                    group,
                    [mean(d), mean(e), mean(diff), stdev(diff) / math.sqrt(self.test)],
                ):
                    l.setText(f"{v:.2f}")
            self.message.setText(
                f"Класс {self.key}   ·   Обучение {self.train} эп.   ·   Проверка {self.test} пар   ·   В аудитории открыт отдельный тест."
            )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    w = Studio()
    w.show()
    sys.exit(app.exec())
