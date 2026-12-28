"""Native paired comparisons. Only the worker trains, never the demo room."""

from dataclasses import dataclass
from statistics import mean

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QGridLayout,
    QMessageBox,
    QProgressBar,
    QVBoxLayout,
)

from analysis import ROOT, read
from model import MISS_COST, Room
from replay import Replay
from research import checkpoints, save, train_pair
from theme import icon
from view import FAINT, INK, MINT
from widgets import VIOLET, button, card, fmt, label, note, row, segmented, spin, title

# The right condition is the target of every contrast.
SCENARIOS = (
    (
        "01    До и после",
        "Как обучение меняет поведение класса?",
        "В режиме D учатся обе стороны. Сравните тот же класс до и после обучения на одинаковых тестах. Следите за долей ответов с телефоном и выбыванием.",
        "D до обучения",
        "D после обучения",
    ),
    (
        "02    Два учителя",
        "Что даёт совместное обучение?",
        "В E учитель всегда следует прогнозу. В D он учится выбирать из трёх стратегий. В каждом режиме ученики обучаются заново. Сравните награду, поимки и пропуски.",
        "E  ·  Прогноз",
        "D  ·  Обучение",
    ),
    (
        "03    Замена стратегии",
        "Важен ли выбор учителя на самом тесте?",
        "Сохраняем учеников и статистику проверок из D. Только в контроле заменяем выбор по Q на максимальный прогноз. Сравните разницу наград с опытом 02.",
        "Контроль",
        "D  ·  Обучение",
    ),
)
METRICS = (
    ("phone_pct", "С телефоном", "Доля от всех фактически данных ответов."),
    ("removed_pct", "Выбыло учеников", "Доля от исходных 18 учеников."),
    (
        "score",
        "Средний балл",
        "Итоговый балл в среднем по 18 ученикам, включая выбывших.",
    ),
    ("hits", "Обнаружено", "Число обнаруженных попыток за контрольную."),
    ("missed", "Пропущено", "Ответы с телефоном, которые не попали под проверку."),
    ("reward", "Награда учителя", "Обнаружения минус 0,05 за каждый пропуск."),
    (
        "discounted",
        "С дисконтом",
        "Сумма наград учителя с весами 0,9 в степени номера шага, начиная с нуля.",
    ),
)


@dataclass(frozen=True)
class Plan:
    seed: int = 2000
    pairs: int = 1
    episodes: int = 25
    tests: int = 3

    def caption(self):
        seeds = (
            str(self.seed)
            if self.pairs == 1
            else f"{self.seed}–{self.seed + self.pairs - 1}"
        )
        return f"Seed {seeds}   ·   0 и {self.episodes} эп.   ·   Тестов {self.tests}"


ARCHIVE = Plan(2000, 30, 300, 20)


def archive_records():
    groups = read(ROOT / "data" / "holdout.csv")
    return [
        (s, {k: groups[k, ARCHIVE.tests, MISS_COST][s] for k in (0, ARCHIVE.episodes)})
        for s in range(ARCHIVE.seed, ARCHIVE.seed + ARCHIVE.pairs)
    ]


def compare(records, episodes, index):
    before, base = [(0, "D"), (episodes, "E"), (episodes, "fixed_on_D")][index]
    rows = {}
    for metric, *_ in METRICS:
        left = mean(series[before][base][metric] for _, series in records)
        right = mean(series[episodes]["D"][metric] for _, series in records)
        rows[metric] = (left, right, right - left)
    return rows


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

    def run(self):
        plan = self.plan
        count = 1 if self.preview else plan.pairs
        try:
            for j in range(count):
                seed = plan.seed + j

                def notify(n, j=j):
                    if self.isInterruptionRequested():
                        raise InterruptedError()
                    done = (j + n / (plan.episodes + 1)) / count
                    stage = (
                        "Тестирование"
                        if n == plan.episodes
                        else f"Эпизод {n} / {plan.episodes}"
                    )
                    self.progress.emit(
                        f"Серия {j + 1} / {count}   ·   {stage}", int(done * 100)
                    )

                notify(0)
                if self.preview:
                    d, e = Room(3, seed), Room(4, seed)
                    train_pair(d, e, 0, plan.episodes, notify)
                    self.capture(d.memory, e.memory)
                else:
                    series = checkpoints(
                        seed,
                        (0, plan.episodes),
                        plan.tests,
                        progress=notify,
                        capture=self.capture if j == 0 else None,
                    )
                    self.records.append((seed, series))
        except InterruptedError:
            pass
        except Exception as error:  # noqa: BLE001 - display worker failures on the GUI thread
            self.error = str(error)


class ExperimentPage(QObject):
    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.worker = None
        self.replay = None
        self.memories = None
        self.records = []
        self.origin = "Пример"
        self.cancelled = False
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self.scenarios = segmented(layout, [s[0] for s in SCENARIOS])
        self.scenarios.idClicked.connect(self.refresh)
        case = card(layout, 15)
        case.setSpacing(6)
        self.question = label("", 19, INK, True)
        case.addWidget(self.question)
        self.description = note("", 14, "#c0cbe4")
        case.addWidget(self.description)
        bottom = row(layout, 14)
        layout.setStretch(2, 1)
        results = card(bottom)
        bottom.setStretch(0, 1)
        line = title(results, "Результаты", "chart", MINT)
        self.export = button("CSV", self.download)
        self.export.setToolTip("Сохранить данные всех трёх опытов по сериям")
        self.export.setIcon(icon("export"))
        self.watch = button("Два класса", self.show_replay)
        self.watch.setIcon(icon("compare", VIOLET))
        self.watch.setToolTip("Показать первый тест первой серии в обоих условиях")
        line.addWidget(self.watch)
        line.addWidget(self.export)
        self.source = label("", 12, FAINT)
        results.addWidget(self.source)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(5)
        grid.setVerticalSpacing(3)
        results.addLayout(grid, 1)
        self.headers = []
        self.values = {}
        for j, (name, color) in enumerate(
            zip(("Среднее за тест", "", "", "Разница"), (FAINT, VIOLET, MINT, INK))
        ):
            h = label(name, 12, color, True)
            h.setContentsMargins(4, 0, 4, 0)
            h.setAlignment(
                Qt.AlignmentFlag.AlignVCenter
                | (Qt.AlignmentFlag.AlignRight if j else Qt.AlignmentFlag.AlignLeft)
            )
            self.headers.append(h)
            grid.addWidget(h, 0, j)
            grid.setColumnStretch(j, 4 if j == 0 else 3)
        self.headers[3].setToolTip(
            "Правый столбец минус левый. Для долей — процентные пункты."
        )
        for n, (name, caption, info) in enumerate(METRICS, 1):
            self.values[name] = []
            for j in range(4):
                item = label(
                    caption if not j else "", 14, (INK, VIOLET, MINT, INK)[j], j == 3
                )
                item.setAlignment(
                    Qt.AlignmentFlag.AlignVCenter
                    | (Qt.AlignmentFlag.AlignRight if j else Qt.AlignmentFlag.AlignLeft)
                )
                item.setMinimumHeight(24)
                item.setContentsMargins(5, 0, 5, 0)
                item.setToolTip(info)
                grid.addWidget(item, n, j)
                self.values[name].append(item)
        self.readout = note("", 13, INK)
        self.readout.setStyleSheet(
            "font-size:13px;color:#dad6ff;background:#272741;border-radius:9px;padding:9px"
        )
        results.addWidget(self.readout)
        self.caution = note("", 12, FAINT)
        results.addWidget(self.caution)
        cfg = card(bottom, 15)
        cfg.parentWidget().setFixedWidth(292)
        cfg.setSpacing(10)
        title(cfg, "Новый запуск", "settings", VIOLET)
        self.presets = QButtonGroup(page)
        line = row(cfg, 6)
        for i, name in enumerate(("Быстрый", "30 серий")):
            b = button(
                name, lambda checked=False, i=i: self.configure((Plan(), ARCHIVE)[i])
            )
            b.setCheckable(True)
            self.presets.addButton(b, i)
            line.addWidget(b, 1)
        self.inputs = []
        grid = QGridLayout()
        grid.setVerticalSpacing(5)
        grid.setHorizontalSpacing(9)
        cfg.addLayout(grid)
        for j, (name, lo, hi, hint) in enumerate(
            [
                (
                    "Первый seed",
                    0,
                    10**9,
                    "Начальный номер для генерации класса и тестов.",
                ),
                (
                    "Серии",
                    1,
                    100,
                    "Число независимых классов с последовательными seed.",
                ),
                ("Эпизоды", 1, 5000, "Контрольная точка после обучения в D и E."),
                ("Тесты", 1, 50, "Число тестов на каждый режим, серию и точку."),
            ]
        ):
            field = spin(lo, hi, lo)
            field.setAccessibleName(name)
            field.setToolTip(hint)
            field.valueChanged.connect(self.update_preset)
            grid.addWidget(label(name, 12, FAINT), 2 * (j // 2), j % 2)
            grid.addWidget(field, 2 * (j // 2) + 1, j % 2)
            self.inputs.append(field)
        self.launch = button("Запустить", self.start, True)
        cfg.addWidget(self.launch)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(6)
        self.progress.setAccessibleName("Выполнено")
        self.progress.setTextVisible(False)
        self.progress.hide()
        cfg.addWidget(self.progress)
        self.status = note("", 12, FAINT)
        cfg.addWidget(self.status)
        cfg.addStretch()
        self.last_run = None
        self.restore = button("Вернуть пример", self.toggle_archive)
        self.restore.setIcon(icon("reset"))
        cfg.addWidget(self.restore)
        self.configure(Plan())
        self.restore_archive()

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
        self.status.setText(
            "Один запуск для трёх сравнений. Для вывода используйте несколько серий."
            if p.pairs * (p.episodes + 3 * p.tests) < 1000
            else "Большой расчёт займёт время. Можно переключать вкладки или остановить запуск."
        )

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
            self.status.setText(f"Пример недоступен. Запустите опыт. {error}")
            self.refresh()
            return
        self.records = records
        self.plan = ARCHIVE
        self.origin = "Пример"
        self.memories = None
        self.refresh()

    def refresh(self):
        index = self.scenarios.checkedId()
        _, question, description, left, right = SCENARIOS[index]
        self.question.setText(question)
        self.description.setText(description)
        self.headers[1].setText(left)
        self.headers[2].setText(right)
        self.restore.setEnabled(bool(self.last_run) and self.worker is None)
        self.restore.setText(
            "Вернуть расчёт"
            if self.origin == "Пример" and self.last_run
            else "Вернуть пример"
        )
        self.export.setEnabled(bool(self.records) and self.worker is None)
        self.watch.setEnabled(bool(self.records) and self.worker is None)
        if not self.records:
            return
        self.source.setText(f"{self.origin}   /   {self.plan.caption()}")
        self.source.setToolTip(
            "Средние по сериям из data/holdout.csv"
            if self.origin == "Пример"
            else "Средние по завершённым сериям текущего расчёта"
        )
        rows = compare(self.records, self.plan.episodes, index)
        highlight = ("phone_pct", "reward", "reward")[index]
        for metric, values in rows.items():
            items = self.values[metric]
            for j, item in enumerate(items):
                color = (INK, VIOLET, MINT, INK)[j]
                item.setStyleSheet(
                    f"font-size:14px;color:{color};font-weight:{700 if j == 3 or metric == highlight else 400};"
                    + (
                        "background:#263449;border-radius:5px"
                        if metric == highlight
                        else ""
                    )
                )
                if j:
                    suffix = (
                        (" п.п." if j == 3 else "%") if metric.endswith("_pct") else ""
                    )
                    item.setText(
                        fmt(values[j - 1], 3 if metric == "reward" else 2, j == 3)
                        + suffix
                    )
        if index == 0:
            text = f"Изменение доли ответов с телефоном {fmt(rows['phone_pct'][2], 2, True)} п.п., среднего балла {fmt(rows['score'][2], 2, True)}."
        else:
            text = f"Разница наград  {fmt(rows['reward'][2], 3, True)}. Вклад поимок  {fmt(rows['hits'][2], 3, True)}, вклад пропусков  {fmt(-MISS_COST * rows['missed'][2], 3, True)}."
        self.readout.setText(text)
        self.caution.setText(
            "Одна серия — пример. Разница = справа минус слева. Для вывода нужны разные seed."
            if self.plan.pairs == 1
            else f"Синтетические данные, серий {self.plan.pairs}. Разница = справа минус слева, для долей — в процентных пунктах."
        )

    def start(self):
        if self.worker is not None:
            self.cancelled = True
            self.worker.requestInterruption()
            self.launch.setEnabled(False)
            self.status.setText("Останавливаем…")
            return
        self.execute(Run(self.selected()))

    def execute(self, worker):
        self.worker = worker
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
        self.status.setText(
            "Обучаем первую пару для показа…" if worker.preview else "Готовим классы…"
        )
        worker.progress.connect(self.report)
        worker.finished.connect(self.finished)
        worker.start()

    @Slot(str, int)
    def report(self, text, value):
        if self.worker and not self.cancelled:
            self.progress.setValue(value)
            self.status.setText(text)

    @Slot()
    def finished(self):
        worker = self.worker
        self.worker = None
        worker.deleteLater()
        self.launch.setText("Запустить")
        self.progress.hide()
        for w in self.inputs + self.presets.buttons() + [self.restore, self.launch]:
            w.setEnabled(True)
        self.restore.setEnabled(bool(self.last_run))
        self.watch.setEnabled(bool(self.records))
        self.export.setEnabled(bool(self.records))
        if self.cancelled:
            self.status.setText("Расчёт остановлен. Предыдущие результаты сохранены.")
        elif worker.error:
            self.status.setText("Ошибка расчёта. " + worker.error)
        else:
            self.memories = worker.memories
            if worker.preview:
                self.update_preset()
                self.show_replay()
            else:
                self.plan = worker.plan
                self.records = worker.records
                self.last_run = self.plan, self.records, self.memories
                self.origin = "Расчёт"
                self.status.setText(
                    "Готово. Переключайте опыты или сохраните таблицу CSV."
                )
                self.refresh()

    def shutdown(self):
        if self.worker is not None:
            self.cancelled = True
            self.worker.requestInterruption()
            self.worker.wait()

    def show_replay(self):
        if self.memories is None:
            self.execute(Run(self.plan, preview=True))
            return
        i = self.scenarios.checkedId()
        rooms = replay_rooms(self.plan.seed, self.memories, i)
        if self.replay:
            self.replay.deleteLater()
        self.replay = Replay(self.page, rooms, SCENARIOS[i][-2:], self.plan.episodes)
        self.replay.show()

    def download(self):
        name = f"classmind_{self.plan.seed}_{self.plan.pairs}x{self.plan.episodes}_{self.plan.tests}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self.page, "Сохранить данные по сериям", name, "CSV (*.csv)"
        )
        if not path:
            return
        try:
            save(path, self.records, self.plan.tests, MISS_COST)
            self.status.setText(
                "CSV сохранён. Каждая строка — среднее по тестам одного условия и серии."
            )
        except OSError as error:
            QMessageBox.warning(self.page, "Не удалось сохранить CSV", str(error))
