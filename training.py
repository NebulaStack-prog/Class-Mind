"""Training controls, live rolling means and a separate frozen evaluation."""

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QGridLayout, QHeaderView, QVBoxLayout, QWidget

from model import VARIANTS, Study, average
from research import TEST
from theme import icon
from view import BLUE, FAINT, INK, MINT, RED, Chart
from widgets import LEFT, button, cell, combo, fmt, grid, label, pane, row, spin, tag

# Indices in Room.metrics(). Only rate columns use a percent sign.
COLUMNS = (
    ("Награда", 7, "Средняя сумма наград преподавателя за тест без дисконта."),
    ("Балл", 0, "Средний балл всех 18 учеников, включая выбывших."),
    ("Выбыло", 1, "Доля выбывших среди всех учеников."),
    ("На проверках", 2, "Доля проверок, при которых обнаружен телефон."),
    (
        "Случайно",
        3,
        "Средняя по шагам доля телефонов среди активных учеников. Ориентир случайной проверки при тех же действиях.",
    ),
    ("Прогноз", 4, "Доля верных прогнозов для проверенных учеников."),
    (
        "Всегда сам",
        5,
        "Точность постоянного прогноза самостоятельного ответа у проверенных учеников.",
    ),
    ("Телефон", 8, "Доля ответов с телефоном среди всех данных ответов."),
)


class TrainingPage(QObject):
    study_type = Study
    legacy_options = True
    changed = Signal()
    busy = Signal(bool)

    def __init__(self, page, mode, open_lab):
        super().__init__(page)
        self.mode = mode
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.running = False
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        top = row(layout)
        top.addWidget(label("Эпизоды"))
        self.episodes = spin(1, 5000, 300)
        self.episodes.setAccessibleName("Число дополнительных эпизодов")
        self.episodes.setFixedWidth(96)
        top.addWidget(self.episodes)
        self.train = button("Обучить", self.begin, True)
        self.train.setFixedWidth(116)
        top.addWidget(self.train)
        self.progress = label("", 13, FAINT)
        top.addWidget(self.progress)
        top.addStretch()
        self.options = button("Настройки", self.settings_changed)
        self.options.setIcon(icon("settings"))
        self.options.setCheckable(True)
        top.addWidget(self.options)
        self.extra = QWidget()
        layout.addWidget(self.extra)
        self.opts = opts = QGridLayout(self.extra)
        opts.setContentsMargins(0, 0, 0, 0)
        self.variant = None
        if self.legacy_options:
            self.variant = combo(VARIANTS)
            self.variant.setCurrentIndex(3)
            self.variant.setAccessibleName("Модель")
        self.seed = spin(0, 99999, 28)
        self.seed.setAccessibleName("Начальное число")
        self.seed.setToolTip("Начальное число генератора (seed)")
        self.seed.setFixedWidth(100)
        self.reset_btn = button("Сбросить", self.new)
        self.reset_btn.setFixedWidth(114)
        self.reset_btn.setToolTip("Применить параметры и начать серию без обучения.")
        if self.legacy_options:
            self.more = button("Все режимы", self.more_modes)
            self.more.setCheckable(True)
            self.more.setFixedWidth(126)
        self.research_btn = button("В браузере", open_lab)
        self.research_btn.setToolTip("Открыть отдельную лабораторию в браузере.")
        self.settings = [label("Номер серии"), self.seed, self.reset_btn, self.research_btn]
        if self.legacy_options:
            self.settings[:0] = [label("Модель"), self.variant]
            self.settings.insert(-1, self.more)
        self.narrow = None
        self.compact(False)
        self.extra.hide()
        graph = pane(layout)
        layout.setStretch(2, 1)
        line = row(graph)
        self.window = label("Обучение", 15, INK, True)
        line.addWidget(self.window)
        line.addStretch()
        self.graph_header = line
        self.legend = []
        for name, c in [
            ("Балл", MINT),
            ("Выбыло, %", RED),
            ("Телефон на проверках, %", BLUE),
        ]:
            tag(line, name, c)
            self.legend.append(line.itemAt(line.count()-1).widget())
        self.chart = Chart()
        self.chart.setToolTip(
            "Скользящее среднее за последние 20 эпизодов. На старте берутся все доступные эпизоды."
        )
        graph.addWidget(self.chart, 1)
        line = row(layout)
        self.caption = label("", 14, INK, True)
        line.addWidget(self.caption)
        line.addStretch()
        self.audit = label("", 13, FAINT)
        line.addWidget(self.audit)
        self.table = grid(["Режим", *[c[0] for c in COLUMNS]], mode.count())
        self.table.setAccessibleName("Оценка на отдельных тестах")
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 201)
        header.setMinimumSectionSize(94)
        for j, (name, _, tip) in enumerate(COLUMNS, 1):
            self.table.horizontalHeaderItem(j).setToolTip(tip)
            if name in ("На проверках", "Всегда сам"):
                header.setSectionResizeMode(j, QHeaderView.ResizeMode.Fixed)
                self.table.setColumnWidth(j, 118 if j == 4 else 100)
        self.table.cellClicked.connect(self.pick)
        self.table.cellActivated.connect(self.pick)
        layout.addWidget(self.table)
        self.mode.currentIndexChanged.connect(self.graph)
        if self.variant is not None:
            self.variant.currentIndexChanged.connect(self.pending)
        self.seed.valueChanged.connect(self.pending)
        if self.legacy_options:
            self.more_modes(False)
        else:
            self.size_table(mode.count())
        self.new()

    def compact(self, small):
        if self.narrow == small:
            return
        self.narrow = small
        while self.opts.count():
            self.opts.takeAt(0)
        for i, w in enumerate(self.settings):
            if small and i >= 4:
                self.opts.addWidget(w, 1, i - 4)
            else:
                self.opts.addWidget(w, 0, i)
        self.opts.setColumnStretch(7, 1)

    def pick(self, index, column):
        self.mode.setCurrentIndex(index)

    def settings_changed(self, opened):
        if not opened:
            if self.variant is not None:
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
        self.more.setText("Два режима" if enabled else "Все режимы")
        self.size_table(5 if enabled else 2)

    def size_table(self, rows):
        self.table.setFixedHeight(
            self.table.horizontalHeader().sizeHint().height()
            + rows * self.table.verticalHeader().defaultSectionSize()
            + 14
        )

    def pending(self):
        changed = (
            (self.variant is not None and self.variant.currentIndex() != self.study.variant)
            or self.seed.value() != self.study.seed
        )
        self.train.setEnabled(not changed and self.study.episodes < 90000)
        self.reset_btn.setText("Применить" if changed else "Сбросить")

    def new(self):
        self.study = (
            self.study_type(self.seed.value(), self.variant.currentIndex())
            if self.variant is not None else self.study_type(self.seed.value())
        )
        self.lines = [[] for _ in self.study.rooms]
        self.changed.emit()
        self.pending()
        self.evaluate()

    def graph(self):
        m = self.mode.currentIndex()
        self.chart.lines = self.lines[m]
        self.chart.update()
        n = min(20, self.study.episodes)
        self.window.setText(f"Среднее за {n} эп." if n else "Обучение")
        if self.rows:
            r = self.rows[m]
            self.audit.setText(f"Охват  {fmt(r[13])} из 18     Повторы  {fmt(r[12])}%")
            self.audit.setToolTip(
                f"Точность по классу {fmt(r[9])}%. Среднее число смен действия {fmt(r[10])}."
            )
            self.table.selectRow(m)
        else:
            self.audit.clear()

    def clear_results(self, caption):
        self.rows = []
        self.table.clearContents()
        self.table.setEnabled(False)
        self.caption.setText(caption)
        self.graph()

    def begin(self):
        if self.running:
            self.stopping = True
            self.train.setEnabled(False)
            return
        self.target = min(90000, self.study.episodes + self.episodes.value())
        self.stopping = False
        self.running = True
        self.cycle = None
        self.busy.emit(True)
        self.episodes.setEnabled(False)
        self.options.setEnabled(False)
        self.extra.setEnabled(False)
        self.progress.setText(f"{self.study.episodes} / {self.target}")
        self.train.setText("Остановить")
        self.clear_results("Обучение")
        self.timer.start(1)

    def advance(self):
        # One room at a time. Stop only at a complete, matched episode boundary.
        if self.running:
            if self.cycle is None:
                if self.stopping:
                    self.finish()
                    return
                self.cycle = self.study.train_cycle()
            try:
                next(self.cycle)
                return
            except StopIteration:
                self.cycle = None
            for line, curve in zip(self.lines, self.study.curves):
                line.append(average(curve[-20:])[:3])
            self.progress.setText(f"{self.study.episodes} / {self.target}")
            self.graph()
            if self.stopping or self.study.episodes >= self.target:
                self.finish()
            return
        try:
            mode, sample = next(self.tests)
            self.samples[mode].append(sample)
        except StopIteration:
            self.timer.stop()
            self.rows = [average(samples) for samples in self.samples]
            self.show_results()

    def finish(self):
        self.running = False
        self.busy.emit(False)
        self.episodes.setEnabled(True)
        self.options.setEnabled(True)
        self.extra.setEnabled(True)
        self.train.setText("Обучить")
        self.pending()
        self.changed.emit()
        self.evaluate()

    def evaluate(self):
        self.samples = [[] for _ in self.study.rooms]
        self.tests = self.study.test_samples(TEST)
        self.progress.setText(f"Пройдено   {self.study.episodes}")
        self.clear_results("Оценка на тестах…")
        self.timer.start(1)

    def show_results(self):
        self.caption.setText(f"Одна серия, среднее по {TEST} тестам")
        self.table.setEnabled(True)
        for i, metrics in enumerate(self.rows):
            self.table.setItem(i, 0, cell(self.mode.itemText(i), INK, LEFT))
            for j, (_, k, tip) in enumerate(COLUMNS, 1):
                value = fmt(metrics[k], 3) + (" %" if k not in (0, 7) else "")
                item = cell(value)
                item.setToolTip(tip)
                self.table.setItem(i, j, item)
        self.graph()

    def shutdown(self):
        self.timer.stop()
