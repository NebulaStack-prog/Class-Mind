"""ClassMind desktop prototype. Python 3.11+ and PySide6 Essentials."""

import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QComboBox,
    QSpinBox,
    QTabWidget,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QScrollArea,
)

from model import VERSION, VARIANTS, STRATEGIES, Study, MODES, ACTIONS, SIZE, average
from view import Classroom, Chart, MINT, FAINT, INK, GOLD

STYLE = """
QWidget{background:#0b1525;color:#e7f2fe;font:14px "Segoe UI","DejaVu Sans"}
QFrame#card,QWidget#side{background:#142338;border-radius:12px}
QLabel{background:transparent}
QPushButton,QComboBox,QSpinBox{background:#20334c;border:1px solid #364b66;border-radius:7px;padding:7px 10px}
QPushButton{font-weight:600}
QPushButton:hover{background:#2c4665}
QPushButton#go{background:#61e1c0;color:#0c2430;border-color:#61e1c0}
QPushButton#go:hover{background:#8ff0d6}
QPushButton:disabled,QComboBox:disabled,QSpinBox:disabled{color:#8293ac;background:#192940}
QPushButton:focus,QComboBox:focus,QSpinBox:focus{border:2px solid #ffb56a}
QTabWidget::pane{border:0}
QTabBar::tab{padding:9px 22px;color:#91a7c3;border-bottom:2px solid #22344d}
QTabBar::tab:selected{color:#61e1c0;border-bottom:2px solid #61e1c0}
QPlainTextEdit,QTableWidget{background:#142338;border:0;border-radius:8px;selection-background-color:#355574;padding:5px}
QHeaderView::section{background:#20334c;color:#b8cde4;border:0;padding:7px}
QScrollArea{border:0}
"""


def label(s, size=14, color=INK, bold=False):
    a = QLabel(s)
    a.setStyleSheet(
        f"font-size:{size}px;color:{color};font-weight:{700 if bold else 400}"
    )
    return a


def button(name, fn, primary=False):
    b = QPushButton(name)
    if primary:
        b.setObjectName("go")
    b.clicked.connect(fn)
    return b


def spin(lo, hi, val):
    a = QSpinBox()
    a.setRange(lo, hi)
    a.setValue(val)
    return a


def combo(items):
    a = QComboBox()
    a.addItems(items)
    return a


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ClassMind  •  NESTIMS Research")
        self.setStyleSheet(STYLE)
        self.resize(1180, 820)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.train_timer = QTimer(self)
        self.train_timer.timeout.connect(self.train_batch)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setMinimumSize(995, 710)
        scroll.setWidget(body)
        shell = QVBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.addWidget(scroll)
        root = QVBoxLayout(body)
        root.setContentsMargins(22, 16, 22, 18)
        root.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(label("ClassMind", 26, MINT, True))
        top.addWidget(
            label(f"   /   NESTIMS   RESEARCH     {VERSION}", 12, FAINT, True)
        )
        top.addStretch()
        self.status = label("", 13, MINT, True)
        top.addWidget(self.status)
        self.mode = combo(MODES)
        self.mode.setAccessibleName("Эксперимент")
        self.mode.setCurrentIndex(3)
        top.addWidget(self.mode)
        root.addLayout(top)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        sim = QWidget()
        self.tabs.addTab(sim, "Аудитория")
        layout = QHBoxLayout(sim)
        layout.setContentsMargins(0, 10, 0, 0)
        left = QVBoxLayout()
        layout.addLayout(left, 1)
        self.board = Classroom()
        left.addWidget(self.board, 1)
        legend = label(
            "Синий – сам    •    Оранжевый – телефон    •    !  Предупреждение    •    ×  Выбыл",
            12,
            FAINT,
        )
        left.addWidget(legend)
        line = QHBoxLayout()
        left.addLayout(line)
        self.play = button("Старт", self.toggle, True)
        self.step = button("Один вопрос", self.single)
        self.replay = button("Сначала", self.restart)
        self.speed = combo(["×1", "×2", "×5", "×20"])
        self.speed.setAccessibleName("Скорость показа")
        self.speed.currentIndexChanged.connect(self.change_speed)
        for w in (self.play, self.step, self.replay, self.speed):
            line.addWidget(w)
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(326)
        layout.addWidget(side)
        col = QVBoxLayout(side)
        col.setContentsMargins(18, 16, 18, 16)

        def field(title, size, color):
            a = label(title, size, color, True)
            a.setWordWrap(True)
            col.addWidget(a)
            return a

        field("КЛАСС    /    18 УЧЕНИКОВ", 11, FAINT)
        self.score = field("", 19, MINT)
        field("УЧИТЕЛЬ    /    СЛЕДУЮЩАЯ ПРОВЕРКА", 11, FAINT)
        self.target = field("", 17, GOLD)
        self.prob = field("", 13, INK)
        self.latest = field("", 13, FAINT)
        self.stats = field("", 13, INK)
        field("НАБЛЮДАТЬ ЗА УЧЕНИКОМ", 11, FAINT)
        self.student = combo(
            [f"Ученик {i+1:02}   ·   парта {i//2+1}" for i in range(SIZE)]
        )
        self.student.setAccessibleName("Выбор ученика")
        col.addWidget(self.student)
        self.details = field("", 13, INK)
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setAccessibleName("Последние ответы")
        self.history.setStyleSheet(
            "background:#0f1d30;font-size:12px;border-radius:6px"
        )
        self.history.setMinimumHeight(70)
        col.addWidget(self.history, 1)
        self.board.picked.connect(self.student.setCurrentIndex)
        self.student.currentIndexChanged.connect(self.inspect)

        lab = QWidget()
        self.tabs.addTab(lab, "Лаборатория RL")
        labbox = QVBoxLayout(lab)
        line = QHBoxLayout()
        labbox.addLayout(line)
        self.episodes = spin(1, 5000, 300)
        self.train = button("Обучить B–E", self.begin, True)
        self.variant = combo(VARIANTS)
        self.variant.setCurrentIndex(3)
        self.variant.setAccessibleName("Модель для новой серии")
        self.seed = spin(0, 99999, 28)
        self.seed.setAccessibleName("Seed новой серии")
        self.episodes.setAccessibleName("Дополнительные эпизоды")
        self.reset_btn = button("Новая серия", self.new)
        self.progress = label("", 13, MINT, True)
        for w in (
            label("Эпизоды"),
            self.episodes,
            self.train,
            self.variant,
            label("Seed"),
            self.seed,
            self.reset_btn,
        ):
            line.addWidget(w)
        line.addStretch()
        line.addWidget(self.progress)
        self.explain = label(
            "A – без RL. B – учатся ученики. C – учитель. D – обе стороны. E – ученики с RL, учитель всегда выбирает по прогнозу.",
            12,
            FAINT,
        )
        self.explain.setWordWrap(True)
        labbox.addWidget(self.explain)
        self.key = label("", 13, INK)
        labbox.addWidget(self.key)
        self.chart = Chart()
        labbox.addWidget(self.chart, 1)
        self.caption = label("", 13, INK, True)
        labbox.addWidget(self.caption)
        self.behaviour = label("", 13, GOLD, True)
        labbox.addWidget(self.behaviour)
        self.audit = label("", 13, MINT, True)
        labbox.addWidget(self.audit)
        self.table = self.grid(
            [
                "Режим",
                "Награда",
                "Балл",
                "Выбыло, %",
                "Поимки, %",
                "Случайно, %",
                "Прогноз, %",
                "«Сам», %",
                "Телефон, %",
            ],
            len(MODES),
        )
        self.table.setMinimumHeight(203)
        labbox.addWidget(self.table)
        self.table.cellClicked.connect(lambda row, col: self.mode.setCurrentIndex(row))
        info = label(
            "Награда – средняя сумма наград учителя за тест. Поимки – доля проверок с телефоном. «Случайно» – ожидаемая доля при случайном выборе на тех же шагах. Прогноз – точность ответов учителя. «Сам» – постоянный прогноз самостоятельной работы. Оба столбца учитывают только проверенных учеников. Телефон – доля всех ответов с телефоном.",
            12,
            FAINT,
        )
        info.setWordWrap(True)
        labbox.addWidget(info)
        people = QWidget()
        self.tabs.addTab(people, "18 учеников")
        box = QVBoxLayout(people)
        self.summary = label("", 14, INK, True)
        box.addWidget(self.summary)
        self.people = self.grid(
            [
                "Ученик",
                "База",
                "Уверен.",
                "Смены",
                "Вопросов",
                "Сам",
                "Телефон",
                "Проверок",
                "Поимок",
                "Баллы",
                "Статус",
            ],
            SIZE,
        )
        box.addWidget(self.people)
        self.people.cellClicked.connect(self.pick)
        self.note = label("", 12, FAINT)
        root.addWidget(self.note)
        self.mode.currentIndexChanged.connect(self.restart)
        self.tabs.currentChanged.connect(self.switch_tab)
        self.variant.currentIndexChanged.connect(self.pending)
        self.seed.valueChanged.connect(self.pending)
        self.new()

    def grid(self, headers, n):
        grid = QTableWidget(n, len(headers))
        grid.setHorizontalHeaderLabels(headers)
        grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        grid.verticalHeader().hide()
        grid.setShowGrid(False)
        grid.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        grid.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        return grid

    def pending(self):
        changed = (
            self.variant.currentIndex() != self.study.variant
            or self.seed.value() != self.study.seed
        )
        self.train.setEnabled(not changed and self.study.episodes < 90000)
        self.reset_btn.setText("Применить и сбросить" if changed else "Новая серия")

    def new(self):
        self.train.setText("Обучить B–E")
        self.rows = []
        self.study = Study(self.seed.value(), self.variant.currentIndex())
        self.pending()
        self.restart()
        self.evaluate()

    def restart(self):
        self.timer.stop()
        self.room = self.study.demo(self.mode.currentIndex())
        self.board.room = self.room
        self.graph()
        self.refresh()

    def graph(self):
        m = self.mode.currentIndex()
        self.key.setText(
            f"{'ABCDE'[m]}  /  Среднее за последние ≤20 эпизодов    •    бирюзовый – балл    /    красный – выбыли, %    /    синий – поимки, %"
        )
        self.chart.lines = (
            self.lines[m] if hasattr(self, "lines") and self.study.episodes else []
        )
        self.chart.update()
        if self.rows:
            row = self.rows[m]
            self.behaviour.setText(
                f"Смены действий на ученика  {row[10]:.2f}     /     максимум проверок одного  {row[11]:.2f}     /     повтор за 3 шага  {row[12]:.1f}%     /     охват  {row[13]:.1f} из 18"
            )
            self.audit.setText(
                f"{'ABCDE'[m]}  /  Прогноз по всему классу {row[9]:.2f}%     •     всегда «сам» {100-row[8]:.2f}%     •     награда учителя {row[7]:+.2f}"
            )
        else:
            self.audit.clear()
            self.behaviour.clear()

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
        else:
            if self.room.done:
                self.restart()
            self.change_speed()
            self.timer.start()
        self.refresh()

    def change_speed(self):
        self.timer.setInterval((1500, 750, 300, 75)[self.speed.currentIndex()])
        self.board.sync(self.timer.isActive(), self.timer.interval())

    def single(self):
        self.timer.stop()
        self.tick()

    def tick(self):
        self.room.step()
        if self.room.done:
            self.timer.stop()
        self.refresh()

    def switch_tab(self):
        if self.tabs.currentIndex() != 0:
            self.timer.stop()
        self.refresh()

    def pick(self, row, column):
        self.student.setCurrentIndex(row)
        self.tabs.setCurrentIndex(0)

    def refresh(self):
        r = self.room
        self.board.sync(self.timer.isActive(), self.timer.interval())
        self.play.setText(
            "Пауза" if self.timer.isActive() else "Повторить" if r.done else "Старт"
        )
        self.step.setEnabled(not r.done)
        self.score.setText(
            f"{r.metrics()[0]:.1f} / 100   ·   выбыло {sum(s.status=='Удалён' for s in r.students)}"
        )
        p = r.prediction
        self.target.setText(
            f"Ученик {p.target+1:02}   ·   парта {p.target//2+1}"
            if p
            else "Проверки завершены"
        )
        self.prob.setText(
            f"Прогноз – {ACTIONS[int(p.probability>.5)].lower()}\nВероятность телефона {p.probability:.0%}"
            if p
            else f"Награда учителя {r.reward:+.2f}"
        )
        if p and p.strategy >= 0:
            self.prob.setText(self.prob.text() + "\nВыбор · " + STRATEGIES[p.strategy])
        if r.history:
            prev, hit, reward = r.history[-1]
            self.latest.setText(
                f"№ {r.time}   ·   ученик {prev.target+1:02}   ·   {ACTIONS[hit].lower()}\nПрогноз {'верный' if (prev.probability>.5)==bool(hit) else 'ошибочный'}   ·   награда {reward:+.2f}"
            )
        else:
            self.latest.setText(
                "Нажми «Один вопрос», чтобы увидеть результат прогноза."
            )
        self.stats.setText(
            f"Поимки {r.hits} из {r.time}   ·   верных прогнозов {r.correct}"
            if r.time
            else "Жёлтый луч – выбор учителя."
        )
        self.status.setText(f"Вопросов  {r.time}/100")
        self.note.setText(
            f"{VARIANTS[r.variant]}    /    Seed {self.study.seed}    /    {self.study.episodes} эпизодов    /    Показ без обучения. Действия за прошлый вопрос, луч – следующая проверка."
        )
        self.inspect()
        if self.tabs.currentIndex() == 2:
            self.summary.setText(
                f"Вопросов {r.time}   /   Проверено {sum(n>0 for n in r.attention)} из 18   /   Повторов за 3 шага {r.repeats}   /   Нажми на строку для перехода"
            )
            for i, s in enumerate(r.students):
                values = (
                    i + 1,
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
                    "Предупр." if s.warned and s.status == "Пишет" else s.status,
                )
                for j, v in enumerate(values):
                    self.people.setItem(i, j, QTableWidgetItem(str(v)))

    def inspect(self):
        i = self.student.currentIndex()
        self.board.index = i
        self.board.update()
        s = self.room.students[i]
        self.details.setText(
            f"{s.status}   ·   баллы {s.score}   ·   поимки {s.caught}\nСам {s.answered-s.phones}   ·   телефон {s.phones}   ·   проверок {s.checks}"
        )
        if self.room.variant & 1:
            conf = f"{self.room.confidence[i]:.0%}" if s.status == "Пишет" else "–"
            self.details.setText(
                self.details.text()
                + f"\nБаза {s.skill:.0%}   ·   уверенность {conf}\nСмен действий {s.switches}"
            )
        self.history.setPlainText(
            "\n".join(f"{n:3}   {a}   ·   {v}" for n, a, v in reversed(s.log[-10:]))
            or "Здесь появится история ответов."
        )

    def begin(self):
        if self.train_timer.isActive():
            self.finish_training()
            return
        if not self.study.episodes:
            self.lines = [[] for _ in MODES]
        self.target_count = min(90000, self.study.episodes + self.episodes.value())
        self.timer.stop()
        self.board.sync(False, 1)
        for w in (self.mode, self.reset_btn, self.seed, self.episodes, self.variant):
            w.setEnabled(False)
        for i in (0, 2):
            self.tabs.setTabEnabled(i, False)
        self.train.setText("Остановить")
        self.rows = []
        self.table.clearContents()
        self.table.setEnabled(False)
        self.caption.setText("После обучения пройдёт проверка на новых эпизодах.")
        self.graph()
        self.status.setText("Обучение")
        self.train_timer.start(1)

    def train_batch(self):
        self.study.train(min(2, self.target_count - self.study.episodes))
        for mode, curve in enumerate(self.study.curves):
            line = self.lines[mode]
            while len(line) < len(curve):
                end = len(line) + 1
                line.append(average(curve[max(0, end - 20) : end])[:3])
        self.progress.setText(f"{self.study.episodes} / {self.target_count}")
        self.chart.update()
        if self.study.episodes >= self.target_count:
            self.finish_training()

    def finish_training(self):
        self.train_timer.stop()
        for w in (self.mode, self.reset_btn, self.seed, self.episodes, self.variant):
            w.setEnabled(True)
        for i in (0, 2):
            self.tabs.setTabEnabled(i, True)
        self.train.setText("Обучить ещё")
        self.train.setEnabled(self.study.episodes < 90000)
        self.restart()
        self.evaluate()

    def evaluate(self):
        self.rows = self.study.evaluate()
        self.table.setEnabled(True)
        self.graph()
        self.progress.setText(f"Эпизодов  {self.study.episodes}")
        self.caption.setText(
            f"20 тестов  /  Seed {self.study.seed}  /  Награда D − E  {self.rows[3][7]-self.rows[4][7]:+.2f}    •    один Seed, без вывода о значимости"
        )
        for i, row in enumerate(self.rows):
            for j, value in enumerate(("ABCDE"[i], row[7], *row[:6], row[8])):
                self.table.setItem(
                    i, j, QTableWidgetItem(value if not j else f"{value:.2f}")
                )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = App()
    w.show()
    sys.exit(app.exec())
