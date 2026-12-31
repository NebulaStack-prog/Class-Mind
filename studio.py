"""Desktop viewer and paired experiment for ClassMind 2.0."""

import sys
import math
from main import App
from social_page import SocialPage
from classroom import ClassroomPage
from training import TrainingPage
from research import TEST
from model import average
from experiments import ExperimentPage, Run, Plan, ROOT, METRICS
from replay import Replay
from spatial_study import Study, series, summary, conditions, load_example, export_csv
from widgets import cell, LEFT, RIGHT, fmt, button, tag
from statistics import mean, stdev
from formulas import SpatialFormulas
from PySide6.QtCore import Qt, QPointF, QRectF, QElapsedTimer, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPen, QColor
from PySide6.QtWidgets import QApplication, QWidget
from theme import icon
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
                    look=(x - u, y - v) if s.phase == "Смотрит" else None,
                )
                if s.phase == "Смотрит":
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
            dx, dy = heading(t)
            if dy > 0:
                box(p, -2, -8, 5, 4, "#eee9df")
                box(p, 0, -6, 2, 5, "#ba5954")
            elif dy < 0:
                box(p, -5, -5, 11, 1, "#484958")
                box(p, 0, -4, 1, 4, "#29293b")
            else:
                box(p, dx * 5, -6, 2, 5, "#ba5954")
            head(p, dx, -13, 7, dy > 0, side=dx)


def heading(t):
    x, y = position(t)
    u, v = position(t + 0.001)
    if abs(u - x) > abs(v - y):
        return (1 if u > x else -1), 0
    return 0, (1 if v > y else -1)


STRATEGIES = ("По прогнозу", "Давность проверки", "Число проверок")


class Audience(ClassroomPage):
    board_type = Board
    inline_details = True

    def __init__(self, page, people):
        self.elapsed = QElapsedTimer()
        super().__init__(page, people)
        self.info.itemAt(0).layout().itemAt(0).widget().setText("Осталось")
        self.bar.setRange(0, LIMIT)
        self.bar.setAccessibleName("Прошло секунд")
        self.board.setToolTip(
            "Выберите ученика. Сектор показывает обзор, рамка – последнюю проверку."
        )
        self.speed.addItem("30×")
        self.step.setToolTip("Одна секунда   Ctrl+→")
        self.step.setAccessibleName("Следующая секунда")
        self.people.horizontalHeaderItem(2).setText("Внимание")
        self.people.horizontalHeaderItem(2).setToolTip("Внимательность ученика")
        self.people.horizontalHeaderItem(3).setText("Попытки")
        self.people.horizontalHeaderItem(3).setToolTip("Все обращения к телефону")
        self.history.setMinimumHeight(76)
        self.history.verticalHeader().setDefaultSectionSize(25)
        self.side.widget().layout().setSpacing(8)
        self.observation.setToolTip("Последнее наблюдение ученика. Через пять секунд оно устаревает.")
        self.pupil_stats[0].setToolTip("Сколько раз преподаватель проверил этого ученика")
        self.history.horizontalHeaderItem(1).setText("Действие")

    def compact(self, small):
        super().compact(small)
        self.step.setText("Шаг" if small else "Секунда")
        height = self.layout.parentWidget().window().height()
        compact = height < 720
        pad = 7 if compact else 11
        column = self.side.widget().layout()
        for index in range(3):
            block = column.itemAt(index).widget().layout()
            block.setContentsMargins(pad, pad, pad, pad)
            block.setSpacing(4 if compact else 7)
        self.history.setMinimumHeight(56 if height < 610 else 76)
        self.history.setMaximumHeight(min(235, max(130, height - 540)))

    def change_speed(self):
        self.timer.setInterval(25)

    def reset(self):
        self.board.f = 0
        super().reset()

    def toggle(self):
        self.elapsed.start()
        super().toggle()

    def single(self):
        self.timer.stop()
        self.board.f = 0
        self.room.step()
        self.refresh()

    def tick(self):
        self.board.f += (
            min(self.elapsed.restart(), 160) * int(self.speed.currentText()[:-1]) / 1000
        )
        if self.board.f >= 1:
            while self.board.f >= 1:
                self.room.step()
                self.board.f -= 1
                if self.room.done:
                    self.timer.stop()
                    self.board.f = 0
            self.refresh()
        self.board.update()

    def refresh(self):
        r = self.room
        running = self.timer.isActive()
        self.play.setText(
            "Пауза"
            if running
            else "Повторить" if r.done else "Продолжить" if r.time else "Старт"
        )
        self.play.setAccessibleName(self.play.text())
        self.play.setIcon(icon("pause" if running else "play", "#092a24"))
        self.step.setEnabled(not r.done)
        self.status.setText("Завершено" if r.done else clock(LIMIT - r.time))
        self.bar.setValue(r.time)
        score, attempts, hits, missed, out = r.metrics()
        for l, v in zip(self.numbers, [f"{score:.1f}", str(hits), str(out)]):
            l.setText(v)
        who = "–" if r.checked is None else f"№ {r.checked+1:02}"
        self.target.setText(
            f"{STRATEGIES[r.strategy]}   ·   {who}" if r.time else "До первой проверки"
        )
        q = r.policy.teacher.get(r.teacher_state, [0] * 3)
        self.target.setToolTip(
            "Q по стратегиям   " + " / ".join(f"{v:.2f}" for v in q)
            if r.policy.mode in "CD" else "Фиксированная стратегия"
        )
        self.teacher_stats[0].setText(str(sum(r.checks)))
        self.teacher_stats[1].setText(str(missed))
        self.teacher_stats[2].setText(f"{hits - .05 * missed:.2f}")
        self.inspect()

    def inspect(self):
        i = self.student.currentIndex()
        r = self.room
        self.board.index = i
        self.board.update()
        s = r.students[i]
        self.state.setText(
            s.phase + ("  !" if s.warned and s.status == "Пишет" else "")
        )
        self.score.setText(f"{s.score} б.  ·  {s.answered}/{COUNT}")
        q = r.policy.tables[i].get(s.state, [0, 0])
        ago = r.time - s.seen
        signal = (
            "Нет наблюдения"
            if ago > 5
            else ("В секторе" if s.near else "Вне сектора") + f" · {ago} с назад"
        )
        self.observation.setText("Взгляд  ·  " + signal)
        self.pupil_stats[0].setText(str(r.checks[i]))
        self.pupil_stats[1].setText(f"{s.skill:.0%}")
        self.pupil_stats[2].setText(f"{s.risk:.0%}")
        self.state.setToolTip(f"Q сам / телефон   {q[0]:.2f} / {q[1]:.2f}")
        self.history.setRowCount(len(s.answers))
        for row, (n, action, points) in enumerate(reversed(s.answers)):
            for j, v in enumerate(
                [
                    n,
                    "Сам" if action == "Отвечает" else action,
                    f"{points:+}" if points else "0",
                ]
            ):
                self.history.setItem(
                    row,
                    j,
                    cell(
                        v,
                        (
                            BLUE
                            if action == "Отвечает"
                            else GOLD if action == "Телефон" else RED
                        ),
                        LEFT if j == 1 else RIGHT,
                    ),
                )

    def fill_people(self):
        r = self.room
        for i, s in enumerate(r.students):
            phones = sum(a == "Телефон" for _, a, _ in s.answers)
            data = [
                f"{i+1:02}",
                f"{s.skill:.0%}",
                f"{s.attention:.0%}",
                s.attempts,
                s.answered,
                s.answered - phones,
                phones,
                r.checks[i],
                r.hits_by[i],
                s.score,
                s.phase,
            ]
            for j, v in enumerate(data):
                self.people.setItem(
                    i,
                    j,
                    cell(
                        v,
                        self.status_color(s) if j == 10 else INK,
                        LEFT if j in (0, 10) else RIGHT,
                    ),
                )
        self.people.selectRow(self.student.currentIndex())


class Training(TrainingPage):
    study_type = Study
    legacy_options = False

    def __init__(self, page, mode, open_lab):
        super().__init__(page, mode, open_lab)
        self.episodes.setValue(60)
        page.layout().setSpacing(9)
        self.comparison_tags = []
        for name, color in zip("ABCD", (MINT, RED, BLUE, GOLD)):
            tag(self.graph_header, name, color)
            self.comparison_tags.append(self.graph_header.itemAt(self.graph_header.count()-1).widget())
        self.compare = button("Сравнить A–D", self.graph)
        self.compare.setCheckable(True)
        self.graph_header.addWidget(self.compare)
        self.graph()
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(82)
        self.table.setColumnWidth(0, 174)
        self.table.setStyleSheet(
            "QTableWidget, QHeaderView::section {font-size:13px}"
            "QHeaderView::section {padding:4px}"
        )
        self.research_btn.setText("Web версия")
        self.research_btn.setStyleSheet(
            "QPushButton {color:#b4d2ff;background:#21334d;border-color:#3c567c}"
            "QPushButton:hover {background:#2c4363}"
            "QPushButton:focus {border-color:#95b9ef}"
            "QPushButton:disabled {color:#8393ae}"
        )
        self.research_btn.setToolTip(
            "Исторический веб-протокол 1.0. Для 2.0 откройте «Эксперименты»."
        )
        self.table.horizontalHeaderItem(4).setToolTip(
            "Ожидаемая доля телефонов при случайной проверке внутри сектора."
        )

    def evaluate(self):
        if not self.study.checkpoints:
            self.misses = []
        self.chart.episodes = self.study.checkpoints
        self.chart.setToolTip(
            f"Среднее по {TEST} одинаковым тестам без обучения. "
            "Замеры до старта, каждые 50 эпизодов и при остановке."
        )
        super().evaluate()

    def checkpoint(self):
        samples = [[] for _ in self.study.rooms]
        self.progress.setText(f"Оценка · {self.study.episodes}")
        for mode, sample in self.study.test_samples(TEST):
            samples[mode].append(sample)
            yield
        self.record([average(group) for group in samples])

    def record(self, rows):
        points = self.study.checkpoints
        if not points or points[-1] != self.study.episodes:
            points.append(self.study.episodes)
            self.misses.append(tuple(metrics[10] for metrics in rows))
            for line, metrics in zip(self.lines, rows):
                line.append(metrics[:3])

    def show_results(self):
        self.record(self.rows)
        super().show_results()

    def training_steps(self):
        # A click during the initial evaluation must not lose the baseline.
        if not self.study.checkpoints:
            yield from self.checkpoint()
            self.graph()
        while not self.stopping and self.study.episodes < self.target:
            yield from self.study.train_cycle()
            n = self.study.episodes
            self.progress.setText(f"{n} / {self.target}")
            yield
            if n % 50 == 0 and n < self.target and not self.stopping:
                yield from self.checkpoint()
                self.graph()
                yield

    def advance(self):
        if not self.running:
            return super().advance()
        if self.cycle is None:
            self.cycle = self.training_steps()
        try:
            next(self.cycle)
        except StopIteration:
            self.cycle = None
            self.finish()

    def clear_results(self, caption):
        super().clear_results(caption)
        # Keep the graph selectable while the four policies are being trained.
        for i in range(self.mode.count()):
            self.table.setItem(i, 0, cell(self.mode.itemText(i), INK, LEFT))
        self.table.setEnabled(True)
        self.table.selectRow(self.mode.currentIndex())

    def graph(self):
        super().graph()
        self.window.setText(f"{self.mode.currentText()}   ·   {TEST} тестов")
        if hasattr(self, "compare"):
            comparing = self.compare.isChecked()
            self.compare.setText(f"К графику {self.mode.currentText()[0]}" if comparing else "Сравнить A–D")
            for widget in self.legend:
                widget.setVisible(not comparing)
            for widget in self.comparison_tags:
                widget.setVisible(comparing)
            self.chart.compare = comparing
            self.chart.setAccessibleName("Пропуски по режимам A–D" if comparing else
                                         "Балл, доля выбывших и доля проверок с телефоном")
            if comparing:
                self.window.setText(f"Пропуски на класс   ·   {TEST} тестов")
                self.chart.lines = self.misses
            self.chart.update()
        if self.rows:
            self.audit.setToolTip(
                "Охват – число проверенных учеников. Повторы – доля проверок того же места на соседних секундах."
            )


class PairReplay(Replay):
    board_type = Board
    length = LIMIT
    step_title = "Секунда"
    position_title = "Прошло секунд"

    def render(self, t):
        for r, (board, state, latest, nums) in zip(self.rooms, self.views):
            if t < r.time:
                r.reset()
            while r.time < t and not r.done:
                r.step()
            board.update()
            m = summary(r)
            state.setText(f"Обнаружено  {r.hits}     Выбыло  {r.metrics()[-1]}")
            latest.setText(STRATEGIES[r.strategy] if r.time else "До первой проверки")
            for l, v in zip(
                nums, [f"{m[8]:.1f}%", r.misses, f"{m[7]:.2f}", f"{m[0]:.2f}"]
            ):
                l.setText(str(v))
        done = all(r.done for r in self.rooms)
        self.step.setEnabled(not done)
        self.count.setText(clock(t))
        if done:
            self.pause()


class ReplayRoom(Room):
    def reset(self, *_):
        self.__init__(self.policy, self.seed, self.trial)


class Worker(Run):
    def run(self):
        p = self.plan
        count = 1 if self.preview else p.pairs
        try:
            for j in range(count):

                def report(n):
                    self.check_cancel()
                    self.progress.emit(
                        f"Серия {j+1} / {count}    Эпизод {n} / {p.episodes}",
                        int(100 * (j + n / (p.episodes + 1)) / count),
                    )

                data, pair = series(
                    p.seed + j,
                    p.episodes,
                    p.tests,
                    report,
                    self.check_cancel,
                    self.preview,
                )
                if j == 0:
                    self.memories = pair
                self.records.append((p.seed + j, data))
        except InterruptedError:
            pass
        except Exception as error:
            self.error = str(error)


class Experiments(ExperimentPage):
    example = Plan(2000, 3, 10, 4)
    worker_type = Worker
    replay_type = PairReplay
    file_prefix = "classmind2"
    measures = (
        *METRICS,
        ("attempts", "Попытки", "Все обращения к телефону, включая незавершённые."),
    )
    save_records = staticmethod(export_csv)

    def compare_records(self, records, n, index):
        before, base = [(0, "D"), (n, "B"), (n, "fixed_on_D")][index]
        result = {}
        for metric, _, _ in self.measures:
            left = [r[before][base][metric] for _, r in records]
            right = [r[n]["D"][metric] for _, r in records]
            diffs = [b - a for a, b in zip(left, right)]
            result[metric] = mean(left), mean(right), mean(diffs)
        return result

    def refresh(self):
        super().refresh()
        if len(self.records) < 2:
            return
        index = self.scenarios.checkedId()
        pairs = [
            self.compare_records([pair], self.plan.episodes, index)
            for pair in self.records
        ]
        for i, (metric, _, _) in enumerate(self.measures):
            error = stdev(row[metric][2] for row in pairs) / math.sqrt(len(pairs))
            item = self.table.item(i, 3)
            item.setToolTip(
                item.toolTip()
                + f"\nСтандартная ошибка разности по сериям   {error:.3f}"
            )

    def restore_archive(self):
        try:
            p = self.example
            self.records = load_example(ROOT / "data" / "spatial.csv", p)
        except (OSError, ValueError, KeyError) as error:
            self.set_status(str(error))
            self.refresh()
            return
        self.plan = p
        self.origin = "Пример"
        self.memories = None
        self.refresh()

    @staticmethod
    def make_rooms(seed, memories, index):
        options = conditions(*memories)
        return tuple(
            ReplayRoom(p, seed, 1)
            for p in (
                [Policy("D"), options["B"], options["fixed_on_D"]][index],
                options["D"],
            )
        )


class Studio(App):
    additional_tabs = ("Пары",)
    mode_tabs = (0,)
    modes = ("A · Без обучения", "B · Учатся ученики", "C · Учится учитель", "D · Учатся все")

    def __init__(self):
        super().__init__()
        self.social = SocialPage(self.pages[5])

    def closeEvent(self, event):
        self.social.shutdown()
        super().closeEvent(event)

    formula_page = SpatialFormulas
    version = "2.0"
    room_page = Audience
    training_page = Training
    experiment_page = Experiments


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = Studio()
    w.show()
    sys.exit(app.exec())
