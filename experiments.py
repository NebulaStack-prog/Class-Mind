"""Native paired comparisons. Only the worker trains, never the demo room."""

from dataclasses import dataclass

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QGridLayout,
    QHeaderView,
    QMessageBox,
    QProgressBar,
    QTableWidget,
    QVBoxLayout,
)

from analysis import ROOT, compare, read
from model import MISS_COST, MODES, Room
from replay import Replay
from research import checkpoints, save, train_pair
from theme import icon
from view import FAINT, INK, MINT
from widgets import (
    LEFT,
    button,
    cell,
    fmt,
    grid,
    label,
    note,
    row,
    rule,
    segmented,
    spin,
)

# The right condition is the target of every contrast.
SCENARIOS = (
    (
        "До и после обучения",
        "Взаимное обучение. Одинаковые тесты при пустой и обученной памяти.",
        "До обучения",
        "После обучения",
    ),
    (
        "Сравнение преподавателей",
        "В каждой среде ученики обучаются отдельно. Слева преподаватель всегда выбирает по прогнозу, справа он обучается выбирать стратегию.",
        MODES[4],
        MODES[3],
    ),
    (
        "Замена стратегии",
        "Условия используют общую память после взаимного обучения. Слева преподаватель на тесте следует прогнозу, справа выбирает стратегию по Q.",
        "После замены",
        "Без замены",
    ),
)
METRICS = (
    ("phone_pct", "Ответы с телефоном", "Доля от всех фактически данных ответов."),
    ("removed_pct", "Выбыло учеников", "Доля от исходных 18 учеников."),
    (
        "score",
        "Средний балл",
        "Итоговый балл в среднем по 18 ученикам, включая выбывших.",
    ),
    ("hits", "Обнаружения", "Число обнаруженных попыток за контрольную."),
    ("missed", "Пропуски", "Ответы с телефоном, которые не попали под проверку."),
    ("reward", "Сумма наград", "Обнаружения минус 0,05 за каждый пропуск."),
    (
        "discounted",
        "Награда с дисконтом",
        "Сумма наград учителя с весами 0,9 в степени номера шага, начиная с нуля.",
    ),
)


@dataclass(frozen=True)
class Plan:
    seed: int = 2000
    pairs: int = 1
    episodes: int = 25
    tests: int = 3

    def caption(self, index: int) -> str:
        seeds = (
            str(self.seed)
            if self.pairs == 1
            else f"{self.seed}–{self.seed + self.pairs - 1}"
        )
        points = f"0 и {self.episodes}" if index == 0 else str(self.episodes)
        return f"Номера серий  {seeds}      Эпизоды  {points}      Тестов на условие  {self.tests}"


ARCHIVE = Plan(2000, 30, 300, 20)


def archive_records():
    groups = read(ROOT / "data" / "holdout.csv")
    return [
        (s, {k: groups[k, ARCHIVE.tests, MISS_COST][s] for k in (0, ARCHIVE.episodes)})
        for s in range(ARCHIVE.seed, ARCHIVE.seed + ARCHIVE.pairs)
    ]


def replay_rooms(seed, memories, index):
    d, e = memories
    mode, memory = [(3, None), (4, e), (4, d)][index]
    return (Room(mode, seed, memory), Room(3, seed, d))


class Run(QThread):
    progress = Signal(str, int)

    def __init__(self, plan, preview=False):
        super().__init__()
        self.plan = plan
        self.preview = preview
        self.error = None
        self.records = []
        self.memories = None

    def capture(self, d, e):
        self.memories = (d, e)

    def check_cancel(self):
        if self.isInterruptionRequested():
            raise InterruptedError()

    def run(self):
        plan = self.plan
        count = 1 if self.preview else plan.pairs
        try:
            for j in range(count):
                seed = plan.seed + j

                def notify(n, j=j):
                    self.check_cancel()
                    done = (j + n / (plan.episodes + 1)) / count
                    stage = (
                        "Тестирование"
                        if n == plan.episodes
                        else f"Эпизод {n} / {plan.episodes}"
                    )
                    self.progress.emit(
                        f"Серия {j + 1} / {count}     {stage}", int(done * 100)
                    )

                notify(0)
                if self.preview:
                    d, e = Room(3, seed), Room(4, seed)
                    train_pair(
                        d, e, 0, plan.episodes, notify, check_cancel=self.check_cancel
                    )
                    self.capture(d.memory, e.memory)
                else:
                    series = checkpoints(
                        seed,
                        (0, plan.episodes),
                        plan.tests,
                        progress=notify,
                        check_cancel=self.check_cancel,
                        capture=self.capture if j == 0 else None,
                    )
                    self.records.append((seed, series))
        except InterruptedError:
            pass
        except (
            Exception
        ) as error:  # noqa: BLE001 - display worker failures on the GUI thread
            self.error = str(error)


class ExperimentPage(QObject):
    worker_type = Run
    replay_type = Replay
    make_rooms = staticmethod(replay_rooms)
    file_prefix = "classmind"
    measures = METRICS
    compare_records = staticmethod(compare)
    save_records = staticmethod(save)

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.worker = None
        self.replay = None
        self.memories = None
        self.records = []
        self.last_run = None
        self.origin = "Пример"
        self.small = False
        self.cancelled = False
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)
        self.scenarios = segmented(layout, [s[0] for s in SCENARIOS])
        for i, s in enumerate(SCENARIOS):
            self.scenarios.button(i).setToolTip(s[1])
        self.scenarios.idClicked.connect(self.refresh)
        rule(layout)
        top = row(layout)
        top.addWidget(label("Параметры запуска", 15, INK, True))
        top.addStretch()
        self.presets = QButtonGroup(page)
        for i, name in enumerate(("Быстрый", "30 серий")):
            b = button(
                name,
                lambda checked=False, i=i: self.configure((Plan(), ARCHIVE)[i]),
            )
            b.setCheckable(True)
            self.presets.addButton(b, i)
            top.addWidget(b)
        self.params = QGridLayout()
        self.params.setHorizontalSpacing(12)
        self.params.setVerticalSpacing(5)
        layout.addLayout(self.params)
        self.inputs = []
        for j, (name, lo, hi, hint) in enumerate(
            [
                ("Первая серия", 0, 10**9, "Начальное число генератора (seed)."),
                (
                    "Число серий",
                    1,
                    100,
                    "Число независимых пар. Номера серий идут подряд.",
                ),
                ("Эпизоды", 1, 5000, "Число эпизодов обучения для каждого режима."),
                (
                    "Тесты",
                    1,
                    50,
                    "Число тестов на условие в каждой серии и точке обучения.",
                ),
            ]
        ):
            field = spin(lo, hi, lo)
            field.setMinimumWidth(142 if j == 0 else 86)
            field.setAccessibleName(name)
            field.setToolTip(hint)
            field.valueChanged.connect(self.update_preset)
            caption = label(name, 13, FAINT)
            caption.setToolTip(hint)
            self.params.addWidget(caption, 0, j)
            self.params.addWidget(field, 1, j)
            self.params.setColumnStretch(j, 1)
            self.inputs.append(field)
        self.launch = button("Рассчитать", self.start, True)
        self.params.addWidget(self.launch, 1, 4)
        self.launch.setMinimumWidth(118)
        self.status = label("", 13, FAINT)
        self.status.setMinimumWidth(1)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(5)
        self.progress.setAccessibleName("Выполнено")
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status.hide()
        layout.addWidget(self.status)
        rule(layout)
        heading = row(layout)
        self.source = label("", 15, INK, True)
        self.source.setMinimumWidth(1)
        self.source.setWordWrap(True)
        heading.addWidget(self.source, 1)
        self.restore = button("Вернуть пример", self.toggle_archive)
        heading.addWidget(self.restore)
        self.watch = button("Показать два класса", self.show_replay)
        self.watch.setIcon(icon("compare"))
        self.watch.setToolTip("Воспроизвести первый тест первой пары в двух условиях.")
        heading.addWidget(self.watch)
        self.export = button("Сохранить CSV", self.download)
        self.export.setIcon(icon("export"))
        self.export.setToolTip("Средние по тестам для каждой серии, точки и условия.")
        heading.addWidget(self.export)
        self.sample = label("", 13, FAINT)
        self.sample.setMinimumWidth(1)
        self.sample.setWordWrap(True)
        layout.addWidget(self.sample)
        self.table = grid(["Показатель", "", "", "Разность"], len(self.measures))
        self.table.setAccessibleName("Парное сравнение")
        self.table.horizontalHeaderItem(3).setToolTip(
            "Правое условие минус левое. Разность долей дана в процентных пунктах."
        )
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setMinimumSectionSize(32)
        self.table.setMinimumHeight(270)
        self.table.setMaximumHeight(420)
        layout.addWidget(self.table, 1)
        self.readout = note("", 13, FAINT)
        layout.addWidget(self.readout)
        layout.addStretch(0)
        self.configure(Plan())
        self.restore_archive()

    def compact(self, small):
        for j, name in enumerate(("До и после", "Преподаватели", "Замена стратегии")):
            self.scenarios.button(j).setText(name if small else SCENARIOS[j][0])
        self.table.horizontalHeader().setMinimumSectionSize(148 if small else 192)
        self.watch.setText("Два класса" if small else "Показать два класса")
        self.small = small
        if self.records:
            self.headers()

    def headers(self):
        index = self.scenarios.checkedId()
        left, right = SCENARIOS[index][-2:]
        if self.small and index == 1:
            left, right = "Фиксированная", "Взаимное"
        self.table.horizontalHeaderItem(1).setText(left)
        self.table.horizontalHeaderItem(2).setText(right)

    def set_status(self, message):
        self.status.setText(message)
        self.status.setToolTip(message)
        self.status.setVisible(bool(message))

    def configure(self, p):
        for field, v in zip(self.inputs, (p.seed, p.pairs, p.episodes, p.tests)):
            field.setValue(v)
        self.update_preset()

    def selected(self):
        return Plan(*(f.value() for f in self.inputs))

    def update_preset(self):
        self.presets.setExclusive(False)
        p = self.selected()
        for i, choice in enumerate((Plan(), ARCHIVE)):
            self.presets.button(i).setChecked(p == choice)
        self.presets.setExclusive(True)
        self.set_status("")

    def toggle_archive(self):
        if self.origin == "Пример" and self.last_run:
            self.plan, self.records, self.memories = self.last_run
            self.origin = "Расчёт"
            self.refresh()
        else:
            self.restore_archive()
        self.update_preset()

    def restore_archive(self):
        try:
            records = archive_records()
        except (OSError, ValueError, KeyError) as error:
            self.set_status(f"Пример недоступен. Запустите опыт. {error}")
            self.refresh()
            return
        self.records = records
        self.plan = ARCHIVE
        self.origin = "Пример"
        self.memories = None
        self.refresh()

    def refresh(self):
        index = self.scenarios.checkedId()
        description = SCENARIOS[index][1]
        self.restore.setEnabled(bool(self.last_run) and self.worker is None)
        self.restore.setText(
            "Вернуть расчёт"
            if self.origin == "Пример" and self.last_run
            else "Вернуть пример"
        )
        self.restore.setVisible(bool(self.last_run))
        self.export.setEnabled(bool(self.records) and self.worker is None)
        self.watch.setEnabled(bool(self.records) and self.worker is None)
        if not self.records:
            return
        origin = "Архив" if self.origin == "Пример" else "Расчёт"
        n = self.plan.pairs
        if n == 1:
            heading = "Одна серия, демонстрация"
        else:
            unit = "серии" if n % 10 == 1 and n % 100 != 11 else "сериям"
            heading = f"{origin}. Среднее по {n} {unit}"
        self.source.setText(heading)
        self.source.setToolTip(description)
        self.sample.setText(self.plan.caption(index))
        self.sample.setToolTip(description)
        self.headers()
        for j in (1, 2):
            self.table.horizontalHeaderItem(j).setToolTip(description)
        rows = self.compare_records(self.records, self.plan.episodes, index)
        for i, (metric, caption, info) in enumerate(self.measures):
            highlight = metric == ("phone_pct" if index == 0 else "reward")
            for j in range(4):
                if not j:
                    item = cell(caption, INK, LEFT)
                else:
                    suffix = (
                        (" п. п." if j == 3 else " %")
                        if metric.endswith("_pct")
                        else ""
                    )
                    item = cell(
                        fmt(rows[metric][j - 1], 3, j == 3) + suffix,
                        MINT if highlight and j == 3 else INK,
                    )
                item.setToolTip(info)
                self.table.setItem(i, j, item)
        self.readout.setText(
            "Разность рассчитана по одной паре. Для статистического вывода нужны независимые серии."
            if n == 1
            else (
                "Разность после обучения и до него."
                if index == 0
                else f"Вклад обнаружений   {fmt(rows['hits'][2], 3, True)}      Вклад пропусков   {fmt(-MISS_COST * rows['missed'][2], 3, True)}"
            )
        )

    def start(self):
        if self.worker is not None:
            self.cancelled = True
            self.worker.requestInterruption()
            self.launch.setEnabled(False)
            self.set_status("Останавливаем…")
            return
        self.execute(self.worker_type(self.selected()))

    def execute(self, worker):
        self.worker = worker
        for b in self.scenarios.buttons():
            b.setEnabled(not worker.preview)
        self.cancelled = False
        for w in (
            self.inputs
            + self.presets.buttons()
            + [self.restore, self.watch, self.export]
        ):
            w.setEnabled(False)
        self.launch.setText("Остановить")
        self.progress.setValue(0)
        self.progress.show()
        self.set_status(
            "Обучаем первую пару для показа…" if worker.preview else "Готовим классы…"
        )
        worker.progress.connect(self.report)
        worker.finished.connect(self.finished)
        worker.start()

    @Slot(str, int)
    def report(self, text, value):
        if self.worker and not self.cancelled:
            self.progress.setValue(value)
            self.set_status(text)

    @Slot()
    def finished(self):
        worker = self.worker
        self.worker = None
        for b in self.scenarios.buttons():
            b.setEnabled(True)
        worker.deleteLater()
        self.launch.setText("Рассчитать")
        self.progress.hide()
        for w in self.inputs + self.presets.buttons() + [self.restore, self.launch]:
            w.setEnabled(True)
        self.restore.setEnabled(bool(self.last_run))
        self.watch.setEnabled(bool(self.records))
        self.export.setEnabled(bool(self.records))
        if self.cancelled:
            self.set_status("Расчёт остановлен. На экране прежние результаты.")
        elif worker.error:
            self.set_status("Ошибка расчёта. " + worker.error)
        else:
            self.memories = worker.memories
            if worker.preview:
                self.update_preset()
                if self.page.isVisible():
                    self.show_replay()
            else:
                self.plan = worker.plan
                self.records = worker.records
                self.last_run = self.plan, self.records, self.memories
                self.origin = "Расчёт"
                self.set_status("")
                self.refresh()

    def shutdown(self):
        if self.worker is not None:
            self.cancelled = True
            self.worker.requestInterruption()
            self.worker.wait()

    def show_replay(self):
        if self.memories is None:
            self.execute(self.worker_type(self.plan, preview=True))
            return
        i = self.scenarios.checkedId()
        rooms = self.make_rooms(self.plan.seed, self.memories, i)
        if self.replay:
            self.replay.deleteLater()
        self.replay = self.replay_type(
            self.page, rooms, SCENARIOS[i][-2:], self.plan.episodes
        )
        self.replay.show()

    def download(self):
        name = f"{self.file_prefix}_{self.plan.seed}_{self.plan.pairs}x{self.plan.episodes}_{self.plan.tests}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self.page, "Сохранить данные по сериям", name, "CSV (*.csv)"
        )
        if not path:
            return
        try:
            self.save_records(path, self.records, self.plan.tests, MISS_COST)
            self.set_status("CSV сохранён.")
        except OSError as error:
            QMessageBox.warning(self.page, "Не удалось сохранить CSV", str(error))
