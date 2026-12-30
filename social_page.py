"""Desktop controls for the paired experiment, independent of exam playback."""

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QVBoxLayout, QHeaderView, QFileDialog, QProgressBar
from widgets import row, pane, grid, button, combo, spin, label, note, cell, LEFT, RIGHT
from view import FAINT, INK, MINT, GOLD, BLUE
from social import Plan, run_seed, save, compare, contrast


class Batch(QThread):
    progress = Signal(int)

    def __init__(self, plan):
        super().__init__()
        self.plan = plan
        self.results = []
        self.error = None

    def run(self):
        p = self.plan
        length = p.train + p.tests
        try:
            for i in range(p.series):

                def advance(n):
                    if self.isInterruptionRequested():
                        raise InterruptedError
                    if n % 10 == 0 or n == length:
                        self.progress.emit(i * length + n)

                self.results.append(run_seed(p, p.seed + i, advance))
        except InterruptedError:
            self.results.clear()
        except Exception as error:
            self.error = str(error)


class SocialPage(QObject):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.worker = None
        self.results = []
        col = QVBoxLayout(page)
        col.setContentsMargins(18, 12, 18, 14)
        top = row(col)
        top.addWidget(label("Сотрудничество", 21, INK, True))
        top.addWidget(label("9 пар   ·   10 работ", 14, FAINT))
        top.addStretch()
        rules = button("Правила")
        rules.setCheckable(True)
        top.addWidget(rules)
        self.export = button("Сохранить CSV", self.download)
        self.export.setEnabled(False)
        top.addWidget(self.export)
        col.addWidget(
            note(
                "А забывает прошлое решение партнёра. Б помнит, помог ли он на предыдущей работе. Обе группы учатся на собственных баллах."
            )
        )
        info = note(
            "Перед каждой работой оба ученика одновременно выбирают, готовиться самому или объяснить тему соседу. Из 50 заданий 42 зависят от навыка. Своя подготовка даёт ещё 2 балла, объяснение от партнёра даёт 6. Пары постоянны внутри десяти работ и меняются между эпизодами. Проверка проходит без обновления Q. Ошибка разности рассчитана по независимым сериям."
        )
        info.hide()
        rules.toggled.connect(info.setVisible)
        col.addWidget(info)
        line = row(col)
        self.fields = []
        for title, lo, hi, val in [
            ("Начало", 0, 99999, 28),
            ("Серии", 1, 100, 5),
            ("Обучение", 0, 5000, 500),
            ("Тесты", 1, 100, 20),
        ]:
            line.addWidget(label(title, 13, FAINT))
            box = spin(lo, hi, val)
            box.setAccessibleName(title)
            box.setFixedWidth(91)
            self.fields.append(box)
            line.addWidget(box)
        line.addStretch()
        self.start = button("Сравнить", self.launch, True)
        line.addWidget(self.start)
        self.progress = QProgressBar()
        self.progress.hide()
        self.progress.setFixedHeight(8)
        self.progress.setTextVisible(False)
        col.addWidget(self.progress)
        self.caption = label("Нет результатов", 13, MINT)
        col.addWidget(self.caption)
        self.table = grid(
            [
                "За 10 работ",
                "А · без памяти",
                "Б · с памятью",
                "Б − А",
                "Станд. ошибка",
            ],
            7,
        )
        self.table.setAccessibleName("Итоги сравнения")
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Fixed
        )
        self.table.setColumnWidth(0, 240)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.setFixedHeight(235)
        for i, name in enumerate(
            [
                "Взаимная помощь",
                "Все решения помочь",
                "Односторонняя помощь",
                "Балл за работу",
                "Взаимность дважды подряд",
                "Помог после помощи",
                "Помог после отказа",
            ]
        ):
            self.table.setItem(i, 0, cell(name, INK, LEFT))
        for i in [5, 6]:
            self.table.item(i, 0).setToolTip(
                "Доля решений помочь при указанном предыдущем действии соседа. Учитываются серии, в которых это действие встречается в обоих режимах."
            )
        col.addWidget(self.table)
        self.effect = label("", 13, MINT, True)
        self.effect.hide()
        col.addWidget(self.effect)
        line = row(col)
        line.addWidget(label("Решения пары", 16, INK, True))
        self.selectors = []
        for title in ("Серия", "Тест", "Пара"):
            field = combo([])
            field.setAccessibleName(title)
            field.setMinimumWidth(152)
            line.addWidget(field)
            self.selectors.append(field)
        self.series, self.trial, self.pair = self.selectors
        self.series.currentIndexChanged.connect(self.replay)
        self.trial.currentIndexChanged.connect(self.replay)
        self.pair.currentIndexChanged.connect(self.inspect)
        self.find = button("Найти взаимность", self.find_mutual)
        line.addWidget(self.find)
        line.addStretch()
        self.log = grid(
            ["Работа", "А · первый", "А · второй", "Б · первый", "Б · второй"], 10
        )
        self.log.setSelectionBehavior(self.log.SelectionBehavior.SelectItems)
        self.log.verticalHeader().setDefaultSectionSize(27)
        self.log.setMinimumHeight(155)
        col.addWidget(self.log, 1)
        self.detail = label("В ячейках показаны решение и личный балл.", 13, FAINT)
        col.addWidget(self.detail)
        self.log.currentCellChanged.connect(self.explain)
        self.find.setEnabled(False)

    def launch(self):
        if self.worker:
            self.worker.requestInterruption()
            self.start.setEnabled(False)
            return
        p = Plan(*(f.value() for f in self.fields))
        self.worker = Batch(p)
        self.progress.setRange(0, p.series * (p.train + p.tests))
        self.progress.setValue(0)
        self.progress.show()
        self.start.setText("Остановить")
        self.caption.setText(
            "Идёт расчёт. Предыдущие результаты сохраняются до завершения."
        )
        for f in self.fields:
            f.setEnabled(False)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    @Slot()
    def finished(self):
        w = self.worker
        self.worker = None
        w.deleteLater()
        self.progress.hide()
        self.start.setEnabled(True)
        self.start.setText("Сравнить")
        for f in self.fields:
            f.setEnabled(True)
        if w.error or len(w.results) != w.plan.series:
            self.caption.setText(
                w.error or "Расчёт остановлен. Результаты не заменены."
            )
            return
        self.results = w.results
        self.plan = p = w.plan
        self.caption.setText(
            f"Серии {p.seed}–{p.seed+p.series-1}   ·   Обучение {p.train} эп.   ·   Проверка {p.tests} эп. на серию   ·   Разности долей в п. п."
        )
        n, gap, error = contrast(self.results)
        self.effect.setText(
            "Недостаточно наблюдений"
            if gap is None
            else f"Разница в ответной помощи   {gap:+.2f} п. п.     ·     Серий {n}"
            + (
                f"     ·     Стандартная ошибка {error:.2f} п. п."
                if error is not None
                else ""
            )
        )
        self.effect.setToolTip(
            "Для каждого режима вычитаем частоту помощи после отказа из частоты помощи после помощи. Сравниваем Б минус А."
        )
        self.effect.show()
        self.export.setEnabled(True)
        self.find.setEnabled(True)
        for i, stats in enumerate(compare(self.results)):
            for j, x in enumerate(stats):
                suffix = " %" if i != 3 and j < 2 else ""
                value = (
                    "–"
                    if x is None
                    else (f"{x:+.3f}" if j == 2 else f"{x:.3f}") + suffix
                )
                self.table.setItem(i, j + 1, cell(value, MINT if j == 2 else INK))
        self.populate(self.series, [f"Серия {r.seed}" for r in self.results])
        self.populate(self.trial, [f"Тест {i+1}" for i in range(p.tests)])
        self.replay()

    @staticmethod
    def populate(field, names):
        field.blockSignals(True)
        field.clear()
        field.addItems(names)
        field.blockSignals(False)

    def replay(self):
        self.pairs, self.trace = self.results[self.series.currentIndex()].replay(
            self.trial.currentIndex()
        )
        self.populate(self.pair, [f"№ {i+1:02} и {j+1:02}" for i, j in self.pairs])
        self.inspect()

    def find_mutual(self):
        for i, result in enumerate(self.results):
            for j, test in enumerate(result.trials):
                if not any(row[0] for row in test):
                    continue
                self.series.setCurrentIndex(i)
                self.trial.setCurrentIndex(j)
                for k, (a, b) in enumerate(self.pairs):
                    for mode in [1, 0]:
                        for t, step in enumerate(self.trace[mode]):
                            if step[a].help and step[b].help:
                                self.pair.setCurrentIndex(k)
                                self.log.setCurrentCell(t, 1 + 2 * mode)
                                self.log.scrollToItem(self.log.item(t, 1 + 2 * mode))
                                return
        self.detail.setText("В этих тестах взаимной помощи не было.")

    def inspect(self):
        ids = self.pairs[self.pair.currentIndex()]
        for t in range(10):
            self.log.setItem(t, 0, cell(f"{t+1:02}", FAINT, LEFT))
            for m, name in enumerate(("А", "Б")):
                for k, i in enumerate(ids):
                    c = 1 + m * 2 + k
                    self.log.horizontalHeaderItem(c).setText(f"{name} · № {i+1:02}")
                    d = self.trace[m][t][i]
                    self.log.setItem(
                        t,
                        c,
                        cell(
                            ("Помог" if d.help else "Сам") + f"  ·  {d.score}",
                            MINT if d.help else INK,
                        ),
                    )
        self.log.setCurrentCell(0, 3)
        self.explain()

    def explain(self, *_):
        if not self.results:
            return
        t, c = self.log.currentRow(), max(1, self.log.currentColumn())
        i = self.pairs[self.pair.currentIndex()][(c - 1) % 2]
        d = self.trace[(c - 1) // 2][t][i]
        memory = {-1: "нет данных", 0: "не помог", 1: "помог"}[d.state[1]]
        self.detail.setText(
            f"№ {i+1:02}    ·    Прошлый ход соседа в памяти – {memory}    ·    Q сам {d.values[0]:.2f}    ·    Q помочь {d.values[1]:.2f}"
        )

    def download(self):
        path, _ = QFileDialog.getSaveFileName(
            self.page, "Сохранить результаты", "pairs.csv", "CSV (*.csv)"
        )
        if path:
            try:
                save(path, self.plan, self.results)
            except OSError as error:
                self.caption.setText(str(error))

    def shutdown(self):
        if self.worker:
            self.worker.requestInterruption()
            self.worker.wait()
