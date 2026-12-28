"""ClassMind desktop application."""

import sys
import threading
import webbrowser

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from model import ACTIONS, SIZE, STRATEGIES, VARIANTS, Study, average
from theme import STYLE, icon
from view import BLUE, FAINT, GOLD, INK, MINT, RED, Chart, Classroom

NAMES = [
    "По правилам",
    "Обучение учеников",
    "Обучение учителя",
    "Взаимное обучение",
    "По прогнозу",
]


def card(parent, margin=16):
    frame = QFrame()
    frame.setObjectName("card")
    parent.addWidget(frame)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(margin, margin, margin, margin)
    layout.setSpacing(10)
    return layout


def row(parent, space=10):
    layout = QHBoxLayout()
    layout.setSpacing(space)
    parent.addLayout(layout)
    return layout


def title(parent, name, key, color=MINT):
    line = row(parent, 8)
    mark = QLabel()
    mark.setPixmap(icon(key, color).pixmap(19, 19))
    line.addWidget(mark)
    line.addWidget(label(name, 16, INK, True))
    line.addStretch()
    return line


def tag(line, text, color):
    line.addWidget(
        label(f'<span style="color:{color}">●</span> &nbsp;{text}', 12, "#c0cde0")
    )


def cell(text, color=INK):
    item = QTableWidgetItem(str(text))
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    item.setForeground(QColor(color))
    return item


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
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(fn)
    return b


def spin(lo, hi, val):
    a = QSpinBox()
    a.setRange(lo, hi)
    a.setValue(val)
    return a


class Dropdown(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(FAINT), 1.6))
            x, y = self.width() - 15, self.height() // 2
            p.drawLine(x - 4, y - 2, x, y + 2)
            p.drawLine(x, y + 2, x + 4, y - 2)

    def wheelEvent(self, event):
        if self.view().isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()


def combo(items):
    a = Dropdown()
    a.addItems(items)
    return a


class App(QWidget):
    def __init__(self):
        super().__init__()
        self.lab_server = None
        self.setWindowTitle("ClassMind")
        self.setWindowIcon(icon("mark", MINT))
        self.setStyleSheet(STYLE)
        self.resize(
            min(1200, self.screen().availableGeometry().width() - 24),
            min(834, self.screen().availableGeometry().height() - 48),
        )
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.train_timer = QTimer(self)
        self.train_timer.timeout.connect(self.train_batch)
        shell = QVBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        shell.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        root = self.root = QVBoxLayout(body)
        root.setContentsMargins(20, 14, 20, 18)
        root.setSpacing(16)
        top = row(root)
        logo = self.logo = QLabel()
        logo.setPixmap(icon("mark", MINT).pixmap(32, 32))
        top.addWidget(logo)
        top.addWidget(label("ClassMind", 23, INK, True))
        top.addStretch()
        self.tabs = QStackedWidget()
        nav = self.nav = QFrame()
        nav.setObjectName("nav")
        top.addWidget(nav)
        links = QHBoxLayout(nav)
        links.setContentsMargins(4, 4, 4, 4)
        links.setSpacing(3)
        self.group = QButtonGroup(self)
        for i, (name, key) in enumerate(
            [("Аудитория", "class"), ("Лаборатория", "lab"), ("Ученики", "people")]
        ):
            b = button(name, lambda _, i=i: self.tabs.setCurrentIndex(i))
            b.setObjectName("tab")
            b.setAccessibleName(name)
            b.setToolTip(name)
            b.setCheckable(True)
            b.setIcon(icon(key))
            b.setIconSize(QSize(18, 18))
            links.addWidget(b)
            self.group.addButton(b, i)
            self.tabs.addWidget(QWidget())
        self.group.button(0).setChecked(True)
        top.addStretch()
        self.mode = combo(NAMES)
        self.mode.setFixedWidth(224)
        self.mode.setAccessibleName("Режим эксперимента")
        self.mode.setCurrentIndex(3)
        self.mode.setToolTip(
            "Смена режима начинает показ заново. Обучение сохраняется."
        )
        top.addWidget(self.mode)
        root.addWidget(self.tabs, 1)
        self.build_room()
        self.build_lab()
        self.build_people()
        self.mode.currentIndexChanged.connect(self.restart)
        self.tabs.currentChanged.connect(self.switch_tab)
        self.variant.currentIndexChanged.connect(self.pending)
        self.seed.valueChanged.connect(self.pending)
        self.new()
        self.more_modes(False)
        self.fit_pages()

    def fit_pages(self):
        for i in range(3):
            policy = (
                QSizePolicy.Policy.Preferred
                if i == self.tabs.currentIndex()
                else QSizePolicy.Policy.Ignored
            )
            self.tabs.widget(i).setSizePolicy(policy, policy)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 960
        self.root.setContentsMargins(*((8, 8, 8, 8) if compact else (20, 14, 20, 18)))
        self.root.setSpacing(8 if compact else 16)
        for b in self.group.buttons():
            b.setText("" if compact else b.accessibleName())
            b.setFixedWidth(
                54
                if compact
                else b.fontMetrics().horizontalAdvance(b.accessibleName()) + 68
            )
        self.nav.setFixedWidth(sum(b.width() for b in self.group.buttons()) + 14)
        self.nav.layout().activate()
        self.sidebar.setFixedWidth(300 if compact else 328)
        self.legend.setSpacing(6 if compact else 16)
        self.legend.itemAt(1).widget().setText(
            '<span style="color:#8ab7ff">●</span> '
            + ("Сам" if compact else "Самостоятельно")
        )
        self.legend.itemAt(4).widget().setText(
            '<b style="color:#ffbf67">!</b> '
            + ("Предупр." if compact else "Предупреждение")
        )
        for b in (self.replay, self.step):
            b.setIconSize(QSize(0, 0) if compact else QSize(16, 16))
        self.step.setText("Шаг" if compact else "Один вопрос")

    def build_room(self):
        layout = QHBoxLayout(self.tabs.widget(0))
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(12)
        layout.addLayout(left, 1)
        self.board = Classroom()
        self.board.setMinimumSize(320, 270)
        self.board.setCursor(Qt.CursorShape.PointingHandCursor)
        self.board.setToolTip("Выберите ученика за партой, чтобы открыть его ответы.")
        left.addWidget(self.board, 1)
        controls = card(left, 13)
        legend = self.legend = row(controls, 16)
        legend.addStretch()
        tag(legend, "Самостоятельно", BLUE)
        tag(legend, "Телефон", GOLD)
        tag(legend, "Проверка", "#ffe696")
        legend.addWidget(
            label('<b style="color:#ffbf67">!</b> &nbsp;Предупреждение', 12, INK)
        )
        legend.addWidget(label('<b style="color:#ff808b">×</b> &nbsp;Выбыл', 12, INK))
        legend.addStretch()
        line = row(controls)
        self.play = button("Старт", self.toggle, True)
        self.step = button("Один вопрос", self.single)
        self.step.setIcon(icon("next"))
        self.replay = button("Сначала", self.restart)
        self.replay.setIcon(icon("reset"))
        self.replay.setToolTip("Повторить показ с теми же условиями")
        self.speed = combo(["1×", "2×", "5×", "20×"])
        self.speed.setAccessibleName("Скорость показа")
        self.speed.currentIndexChanged.connect(self.change_speed)
        for w, weight in [
            (self.play, 3),
            (self.step, 3),
            (self.replay, 2),
            (self.speed, 0),
        ]:
            line.addWidget(w, weight)
        col = QVBoxLayout()
        col.setSpacing(12)
        layout.addLayout(col)
        overview = card(col)
        self.sidebar = overview.parentWidget()
        self.sidebar.setFixedWidth(328)
        line = title(overview, "Контрольная", "class")
        self.status = label("", 14, MINT, True)
        line.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(6)
        self.bar.setAccessibleName("Завершено вопросов")
        overview.addWidget(self.bar)
        line = row(overview)
        self.numbers = []
        for name, color in [("Ср. балл", INK), ("Поимки", GOLD), ("Выбыло", RED)]:
            box = QVBoxLayout()
            box.setSpacing(2)
            line.addLayout(box, 1)
            value = label("0", 21, color, True)
            box.addWidget(value)
            box.addWidget(label(name, 12, FAINT))
            self.numbers.append(value)
        teacher = card(col)
        line = title(teacher, "Учитель", "eye", GOLD)
        self.strategy = label("", 12, FAINT)
        line.addWidget(self.strategy)
        self.target = label("", 15, "#ffe398", True)
        teacher.addWidget(self.target)
        self.prob = label("", 13, INK)
        teacher.addWidget(self.prob)
        self.latest = label("", 12, FAINT)
        self.latest.setMinimumHeight(36)
        self.latest.setWordWrap(True)
        teacher.addWidget(self.latest)
        pupil = card(col)
        col.setStretch(2, 1)
        line = title(pupil, "Ученик", "person", BLUE)
        self.state = label("", 12, MINT, True)
        line.addWidget(self.state)
        self.student = combo(
            [f"Ученик {i+1:02}   ·   парта {i//2+1}" for i in range(SIZE)]
        )
        self.student.setAccessibleName("Выбор ученика")
        pupil.addWidget(self.student)
        self.details = label("", 13, INK)
        pupil.addWidget(self.details)
        self.history = self.grid(["№", "Ответ", "Балл"], 0)
        self.history.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Fixed
        )
        self.history.setColumnWidth(0, 42)
        self.history.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Fixed
        )
        self.history.setColumnWidth(2, 54)
        self.history.setAccessibleName("Последние ответы")
        self.history.setMinimumHeight(68)
        pupil.addWidget(self.history, 1)
        self.empty = label("Здесь появятся ответы ученика", 13, FAINT)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pupil.addWidget(self.empty, 1)
        self.board.picked.connect(self.student.setCurrentIndex)
        self.student.currentIndexChanged.connect(self.inspect)

    def build_lab(self):
        lab = QVBoxLayout(self.tabs.widget(1))
        lab.setContentsMargins(0, 0, 0, 0)
        lab.setSpacing(12)
        settings = card(lab, 12)
        line = row(settings)
        self.episodes = spin(1, 5000, 300)
        self.episodes.setAccessibleName("Эпизоды обучения")
        self.train = button("Обучить", self.begin, True)
        self.train.setIcon(icon("lab", "#082a27"))
        self.progress = label("", 13, MINT, True)
        self.options = button("Настройки", self.settings_changed)
        self.options.setIcon(icon("settings"))
        self.options.setCheckable(True)
        for w in [
            label("Эпизоды", 14, INK, True),
            self.episodes,
            self.train,
            self.progress,
        ]:
            line.addWidget(w)
        line.addStretch()
        line.addWidget(self.options)
        self.extra = QWidget()
        self.extra.setStyleSheet("QWidget#extra {background:transparent}")
        self.extra.setObjectName("extra")
        settings.addWidget(self.extra)
        opts = QHBoxLayout(self.extra)
        opts.setContentsMargins(0, 0, 0, 0)
        self.variant = combo(VARIANTS)
        self.variant.setCurrentIndex(3)
        self.variant.setAccessibleName("Модель")
        self.seed = spin(0, 99999, 28)
        self.seed.setAccessibleName("Seed")
        self.reset_btn = button("Новая серия", self.new)
        self.reset_btn.setToolTip("Сбросить обучение и начать новую серию")
        self.more = button("Все режимы", self.more_modes)
        self.more.setCheckable(True)
        for w in [
            label("Модель"),
            self.variant,
            label("Seed"),
            self.seed,
            self.reset_btn,
        ]:
            opts.addWidget(w)
        opts.addStretch()
        opts.addWidget(self.more)
        self.extra.hide()
        graph = card(lab)
        lab.setStretch(1, 1)
        line = title(graph, "Динамика обучения", "lab")
        for t, c in [("Балл", MINT), ("Выбыло, %", RED), ("Поимки, %", BLUE)]:
            tag(line, t, c)
        self.chart = Chart()
        self.chart.setToolTip(
            "Скользящее среднее за последние 20 эпизодов выбранного режима"
        )
        graph.addWidget(self.chart, 1)
        self.audit = label("", 13, FAINT)
        graph.addWidget(self.audit)
        comparison = card(lab)
        line = title(comparison, "Сравнение", "class")
        self.caption = label("", 13, MINT, True)
        line.addWidget(self.caption)
        self.research_btn = button("Исследование", self.open_research)
        self.research_btn.setToolTip(
            "Парный анализ в браузере. Независим от текущей демонстрации."
        )
        line.addWidget(self.research_btn)
        self.table = self.grid(
            [
                "Стратегия",
                "Награда",
                "Балл",
                "Выбыло",
                "Поимки",
                "Случайно",
                "Прогноз",
                "Сам",
                "Телефон",
            ],
            5,
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Fixed
        )
        self.table.setColumnWidth(0, 185)
        for i, hint in enumerate(
            [
                "Нажмите на строку, чтобы выбрать режим",
                "Сумма наград учителя за тест",
                "Средний балл ученика",
                "Доля выбывших",
                "Доля проверок с телефоном",
                "Ожидаемая доля поимок при случайной проверке на тех же шагах",
                "Точность прогноза для проверенных",
                "Точность постоянного прогноза самостоятельного ответа",
                "Доля ответов с телефоном",
            ]
        ):
            self.table.horizontalHeaderItem(i).setToolTip(hint)
        comparison.addWidget(self.table)
        self.table.cellClicked.connect(lambda i, j: self.mode.setCurrentIndex(i))
        self.table.cellActivated.connect(lambda i, j: self.mode.setCurrentIndex(i))

    def open_research(self):
        from lab import server

        try:
            if self.lab_server is None:
                self.lab_server = server()
                threading.Thread(
                    target=self.lab_server.serve_forever, daemon=True
                ).start()
            if not webbrowser.open(self.lab_server.url):
                QMessageBox.information(self, "Откройте в браузере", self.lab_server.url)
        except (OSError, ValueError, webbrowser.Error) as error:
            QMessageBox.warning(self, "Не удалось открыть исследование", str(error))

    def closeEvent(self, event):
        if self.lab_server is not None:
            self.lab_server.shutdown()
            self.lab_server.server_close()
            self.lab_server = None
        super().closeEvent(event)

    def settings_changed(self, opened):
        if not opened and (
            self.variant.currentIndex() != self.study.variant
            or self.seed.value() != self.study.seed
        ):
            self.variant.setCurrentIndex(self.study.variant)
            self.seed.setValue(self.study.seed)
        self.extra.setVisible(opened)

    def more_modes(self, enabled):
        if not enabled and self.mode.currentIndex() < 3:
            self.mode.setCurrentIndex(3)
        for i in range(3):
            self.mode.model().item(i).setEnabled(enabled)
            self.mode.view().setRowHidden(i, not enabled)
            self.table.setRowHidden(i, not enabled)
        self.more.setText("Только два режима" if enabled else "Все режимы")
        self.table.setFixedHeight(
            self.table.horizontalHeader().sizeHint().height()
            + (5 if enabled else 2) * self.table.verticalHeader().defaultSectionSize()
            + 4
        )

    def build_people(self):
        page = QVBoxLayout(self.tabs.widget(2))
        page.setContentsMargins(0, 0, 0, 0)
        box = card(page)
        line = title(box, "Ученики", "people")
        self.summary = label("", 13, FAINT)
        line.addWidget(self.summary)
        self.people = self.grid(
            [
                "Ученик",
                "База",
                "Уверен.",
                "Смены",
                "Ответы",
                "Сам",
                "Телефон",
                "Проверки",
                "Поимки",
                "Балл",
                "Статус",
            ],
            SIZE,
        )
        self.people.horizontalHeader().setSectionResizeMode(
            10, QHeaderView.ResizeMode.Fixed
        )
        self.people.setColumnWidth(10, 126)
        self.people.setToolTip("Выберите строку, чтобы посмотреть ответы ученика")
        box.addWidget(self.people)
        self.people.cellClicked.connect(self.pick)
        self.people.cellActivated.connect(self.pick)

    def grid(self, headers, n):
        grid = QTableWidget(n, len(headers))
        grid.setHorizontalHeaderLabels(headers)
        grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        grid.verticalHeader().hide()
        grid.verticalHeader().setDefaultSectionSize(32)
        grid.setAlternatingRowColors(True)
        grid.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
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
        self.lines = [[] for _ in NAMES]
        self.train.setText("Обучить")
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
        self.chart.lines = self.lines[m]
        self.chart.update()
        if self.rows:
            r = self.rows[m]
            self.audit.setText(
                f"{NAMES[m]}     •     Охват {r[13]:.1f} из 18     •     Повторы {r[12]:.1f}%     •     Точность по классу {r[9]:.1f}%"
            )
            self.audit.setToolTip(
                f"Смены действий {r[10]:.2f} на ученика · максимум проверок {r[11]:.2f} · всегда сам {100-r[8]:.1f}%"
            )
            self.table.selectRow(m)
        else:
            self.audit.clear()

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
        self.fit_pages()
        self.group.button(self.tabs.currentIndex()).setChecked(True)
        if self.tabs.currentIndex() != 0:
            self.timer.stop()
        self.refresh()

    def pick(self, row, column):
        self.student.setCurrentIndex(row)
        self.tabs.setCurrentIndex(0)

    def refresh(self):
        r = self.room
        playing = self.timer.isActive()
        self.board.sync(playing, self.timer.interval())
        self.play.setText(
            "Пауза"
            if playing
            else "Повторить" if r.done else "Продолжить" if r.time else "Старт"
        )
        self.play.setIcon(icon("pause" if playing else "play", "#082a27"))
        self.step.setEnabled(not r.done)
        self.status.setText(f"{r.time} / 100")
        self.bar.setValue(r.time)
        for w, value in zip(
            self.numbers,
            [
                f"{r.metrics()[0]:.1f}",
                r.hits,
                sum(s.status == "Удалён" for s in r.students),
            ],
        ):
            w.setText(str(value))
        p = r.prediction
        self.strategy.setText(STRATEGIES[p.strategy] if p and p.strategy >= 0 else "")
        self.target.setText(
            f"Проверит ученика {p.target+1:02}" if p else "Проверки завершены"
        )
        self.prob.setText(
            f"Вероятность телефона   {p.probability:.0%}"
            if p
            else f"Награда учителя   {r.reward:+.2f}"
        )
        self.prob.setToolTip(f"Прогноз – {ACTIONS[int(p.probability>.5)]}" if p else "")
        if r.history:
            prev, hit, reward = r.history[-1]
            self.latest.setText(
                f"№ {r.time}    Ученик {prev.target+1:02} · {ACTIONS[hit].lower()}\nПрогноз {'верный' if (prev.probability>.5)==bool(hit) else 'ошибочный'}   ·   награда {reward:+.2f}"
            )
        else:
            self.latest.setText(
                "Луч показывает следующую проверку.\nНа партах видны предыдущие ответы."
            )
        self.latest.setToolTip(f"Верных прогнозов {r.correct} из {r.time}")
        self.inspect()
        if self.tabs.currentIndex() == 2:
            self.summary.setText(
                f"Проверено {sum(n>0 for n in r.attention)} из 18    ·    Повторов за три шага {r.repeats}"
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
                    "Предупрежд." if s.warned and s.status == "Пишет" else s.status,
                )
                for j, v in enumerate(values):
                    self.people.setItem(
                        i,
                        j,
                        cell(
                            v,
                            (
                                RED
                                if j == 10 and s.status == "Удалён"
                                else (
                                    GOLD
                                    if j == 10 and s.warned
                                    else MINT if j in (9, 10) else INK
                                )
                            ),
                        ),
                    )

    def inspect(self):
        i = self.student.currentIndex()
        self.board.index = i
        self.board.update()
        s = self.room.students[i]
        warned = s.warned and s.status == "Пишет"
        self.state.setText("Предупреждение" if warned else s.status)
        self.state.setStyleSheet(
            f"font-size:12px;color:{GOLD if warned else RED if s.status=='Удалён' else MINT}"
        )
        self.details.setText(
            f"Баллы  {s.score}     Проверки  {s.checks}     Поимки  {s.caught}"
        )
        c = self.room.confidence[i]
        self.details.setToolTip(
            f"База {s.skill:.0%} · смен действий {s.switches}"
            + (
                f" · уверенность {c:.0%}"
                if c is not None and s.status == "Пишет"
                else ""
            )
        )
        self.history.setVisible(bool(s.log))
        self.empty.setVisible(not s.log)
        self.history.setRowCount(min(10, len(s.log)))
        for j, (n, a, v) in enumerate(reversed(s.log[-10:])):
            for k, val in enumerate((n, a, v)):
                self.history.setItem(
                    j,
                    k,
                    cell(
                        val,
                        (
                            FAINT
                            if k == 0
                            else (
                                INK
                                if k == 2
                                else (
                                    BLUE
                                    if a == ACTIONS[0]
                                    else RED if a == "Выбыл" else GOLD
                                )
                            )
                        ),
                    ),
                )

    def begin(self):
        if self.train_timer.isActive():
            self.finish_training()
            return
        self.target_count = min(90000, self.study.episodes + self.episodes.value())
        self.timer.stop()
        self.board.sync(False, 1)
        for w in (
            self.mode,
            self.reset_btn,
            self.seed,
            self.episodes,
            self.variant,
            self.options,
            self.more,
        ):
            w.setEnabled(False)
        for i in (0, 2):
            self.group.button(i).setEnabled(False)
        self.train.setText("Остановить")
        self.rows = []
        self.table.clearContents()
        self.table.setEnabled(False)
        self.caption.setText("Обучение…")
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
        for w in (
            self.mode,
            self.reset_btn,
            self.seed,
            self.episodes,
            self.variant,
            self.options,
            self.more,
        ):
            w.setEnabled(True)
        for i in (0, 2):
            self.group.button(i).setEnabled(True)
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
            f"20 тестов    ·    Разница наград (D − E)   {self.rows[3][7]-self.rows[4][7]:+.2f}"
        )
        for i, row in enumerate(self.rows):
            for j, value in enumerate((NAMES[i], row[7], *row[:6], row[8])):
                self.table.setItem(
                    i,
                    j,
                    cell(
                        (
                            value
                            if not j
                            else f"{value:.2f}" if j < 3 else f"{value:.1f}%"
                        ),
                        MINT if j == 1 else INK,
                    ),
                )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = App()
    w.show()
    sys.exit(app.exec())
