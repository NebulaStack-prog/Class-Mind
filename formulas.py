"""Interactive, offline guide to the full classroom model."""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget

from model import (
    MISS_COST,
    STUDENT_ALPHA,
    STUDENT_GAMMA,
    TEACHER_ALPHA,
    TEACHER_GAMMA,
    confidence_signal,
    exploration_rate,
    forecast_probability,
    teacher_reward,
    update,
)
from research import discounted_return
from theme import icon
from view import FAINT, INK, MINT
from widgets import (
    VIOLET,
    button,
    card,
    combo,
    decimal,
    fmt,
    label,
    note,
    row,
    segmented,
    spin,
    title,
)

# Tab, artwork, title, accessible math, code location, key concepts.
TOPICS = [
    (
        "Q-обучение",
        "update",
        "Как агент меняет оценку действия",
        "Q новое = Q + α × (награда + γ × максимум следующего Q − Q)",
        "model.py  /  update",
        [
            (
                "s, a  ·  Состояние и действие",
                "Ученик выбирает способ ответа. В режиме D учитель выбирает одну из трёх стратегий проверки.",
            ),
            (
                "α  ·  Скорость обучения",
                "Доля ошибки, на которую меняем Q. У ученика 0,18, у учителя 0,12.",
            ),
            (
                "γ  ·  Вес будущего",
                "У ученика 1, у учителя 0,9. В конце эпизода будущее равно нулю. На тесте Q не меняется.",
            ),
        ],
    ),
    (
        "Учитель",
        "teacher",
        "Сколько получает учитель за один вопрос",
        "Награда учителя = h − λ × (n − h)",
        "model.py  /  teacher_reward",
        [
            (
                "n  ·  Попытки",
                "Число ответов с телефоном за этот шаг среди всех активных учеников.",
            ),
            (
                "h  ·  Обнаружение",
                "За шаг проверяют одного ученика. При обнаружении h = 1, иначе h = 0.",
            ),
            (
                "λ  ·  Цена пропуска",
                "Среда вычитает по 0,05 за каждый пропуск. Учитель получает число, личности пропущенных ему неизвестны.",
            ),
        ],
    ),
    (
        "Ученик",
        "pupil",
        "Почему накопленные баллы влияют на риск",
        "Награда ученика = балл после − балл до",
        "model.py  /  Room.step",
        [
            (
                "S  ·  Балл ученика",
                "Верный ответ даёт один балл, неверный оставляет счёт прежним.",
            ),
            (
                "Первая поимка",
                "Ученик получает предупреждение. Балл не меняется, награда равна нулю.",
            ),
            (
                "Вторая поимка",
                "Ученик выбывает, счёт обнуляется. Награда равна потере всех накопленных баллов.",
            ),
        ],
    ),
    (
        "Прогноз",
        "forecast",
        "Как из проверок получается вероятность",
        "Вероятность = (H + 1) / (C + 2)",
        "model.py  /  Room.forecast",
        [
            (
                "H и C  ·  Взвешенные счётчики",
                "H — обнаружения, C — проверки одного ученика при той же сложности и том же статусе предупреждения.",
            ),
            (
                "Сглаживание",
                "Когда проверок ещё нет, вероятность равна 1/2. Класс «телефон» выбирается строго выше 50%.",
            ),
            (
                "Память",
                "При обучении перед новой проверкой оба счётчика этого контекста умножаются на 0,98. Затем добавляется наблюдение.",
            ),
        ],
    ),
    (
        "Поиск ε",
        "epsilon",
        "Когда агент пробует случайное действие",
        "ε = максимум из 0,05 и 0,32 × exp(−k / 75)",
        "model.py  /  exploration_rate",
        [
            (
                "k  ·  Номер эпизода",
                "Нумерация с нуля. На старте агент выбирает случайное действие с вероятностью 32%.",
            ),
            (
                "Во время обучения",
                "С вероятностью ε агент выбирает из всех допустимых действий, иначе берёт действие с максимальным Q.",
            ),
            (
                "В тесте",
                "Случайный поиск отключён. Если несколько действий делят максимум Q, выбор между ними остаётся случайным.",
            ),
        ],
    ),
    (
        "Уверенность",
        "signal",
        "Что ученик знает перед ответом",
        "Уверенность = минимум из 1 и максимума из 0 и (p + η)",
        "model.py  /  Room.question",
        [
            (
                "p  ·  Вероятность успеха",
                "К базовому навыку прибавляется 0,18 на лёгком вопросе и вычитается 0,18 на сложном.",
            ),
            (
                "η  ·  Шум",
                "Для каждого ученика среда равномерно выбирает погрешность от −0,12 до +0,12.",
            ),
            (
                "c  ·  Сигнал",
                "Значение ограничено от 0 до 1. В Q-таблицу попадает только признак «уверенность не ниже 60%».",
            ),
        ],
    ),
    (
        "Дисконт",
        "return",
        "Чем ценность будущего отличается от суммы наград",
        "G = сумма γ в степени t, умноженной на награду шага t",
        "research.py  /  discounted_return",
        [
            (
                "t  ·  Номер шага",
                "В формуле t начинается с 0. T — фактическое число вопросов до конца теста.",
            ),
            (
                "γ  ·  Дисконт",
                "Для учителя γ = 0,9. Награда первого шага входит полностью, второго с весом 0,9, третьего с весом 0,81.",
            ),
            (
                "В таблице результатов",
                "Столбец discounted учитывает время. Столбец reward складывает все награды с одинаковым весом.",
            ),
        ],
    ),
]


class Equation(QWidget):
    """Vector equation on a dark dotted field. No fonts or network needed."""

    def __init__(self, parent):
        super().__init__(parent)
        self.svg = QSvgRenderer(self)
        self.setMinimumHeight(100)
        self.setMaximumHeight(210)

    def set_topic(self, key, description):
        self.svg.load(str(Path(__file__).parent / "equations" / f"{key}.svg"))
        self.setAccessibleName(description)
        self.setToolTip(description)
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            gradient = QLinearGradient(0, 0, w, h)
            for x, c in [(0, "#202d42"), (0.55, "#22233e"), (1, "#342c55")]:
                gradient.setColorAt(x, QColor(c))
            p.setPen(QColor("#46466b"))
            p.setBrush(gradient)
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 14, 14)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#46506e"))
            for x in range(16, min(160, w // 5), 16):
                for y in range(16, h - 8, 16):
                    if x + y < h:
                        p.drawEllipse(x, y, 2, 2)
                        p.drawEllipse(w - x, h - y, 2, 2)
            bounds = self.svg.viewBoxF()
            if bounds.isEmpty():
                p.setPen(QColor(INK))
                p.drawText(
                    self.rect(), Qt.AlignmentFlag.AlignCenter, self.accessibleName()
                )
                return
            scale = min(1.38, (w - 54) / bounds.width(), (h - 28) / bounds.height())
            a, b = bounds.width() * scale, bounds.height() * scale
            self.svg.render(p, QRectF((w - a) / 2, (h - b) / 2, a, b))


class FormulaPage:
    def __init__(self, page):
        self.page = page
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        self.topics = segmented(layout, [t[0] for t in TOPICS])
        top = row(layout)
        self.heading = label("", 18, INK, True)
        top.addWidget(self.heading)
        top.addStretch()
        self.source = label("", 12, VIOLET, True)
        top.addWidget(self.source)
        self.equation = Equation(page)
        layout.addWidget(self.equation, 2)
        self.columns = row(layout, 14)
        layout.setStretch(3, 3)
        self.topics.idClicked.connect(self.select)
        self.select(0)

    def select(self, i):
        self.index = i
        self.topics.button(i).setChecked(True)
        _, key, heading, math, location, tips = TOPICS[i]
        self.heading.setText(heading)
        self.source.setText(location)
        self.equation.set_topic(key, math)
        while self.columns.count():
            old = self.columns.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        box = card(self.columns, 18)
        line = title(box, "Пример расчёта", "settings")
        reset = button("Сбросить", lambda: self.select(i))
        reset.setIcon(icon("reset"))
        line.addWidget(reset)
        self.fields = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(6)
        box.addLayout(grid)

        def field(name, caption, w):
            k = len(self.fields)
            j, l = divmod(k, 2)
            grid.addWidget(label(caption, 13, FAINT), 2 * j, l)
            grid.addWidget(w, 2 * j + 1, l)
            grid.setColumnStretch(l, 1)
            w.setAccessibleName(caption)
            self.fields[name] = w
            signal = (
                w.currentIndexChanged
                if hasattr(w, "currentIndexChanged")
                else w.valueChanged
            )
            signal.connect(self.recalculate)

        if i == 0:
            field("agent", "Кто учится", combo(["Ученик", "Учитель"]))
            field("end", "После действия", combo(["Следующий шаг", "Конец эпизода"]))
            field("old", "Текущая оценка Q", decimal(-100, 100, 0.40))
            field("next", "Максимум Q на шаге s′", decimal(-100, 100, 0.80))
            field("reward", "Награда r", decimal(0, 1, 1, 1, 0))
            self.params = label("", 13, VIOLET, True)
            grid.addWidget(self.params, 5, 1)
        elif i == 1:
            field("phones", "Попытки n", spin(0, 18, 4))
            field(
                "hit",
                "Результат проверки h",
                combo(["Обнаружен телефон", "Самостоятельно"]),
            )
            field("cost", "Штраф λ", decimal(0, 1, MISS_COST))
        elif i == 2:
            field("score", "Балл до ответа", spin(0, 99, 18))
            field(
                "event",
                "Событие",
                combo(
                    [
                        "Вторая поимка",
                        "Предупреждение",
                        "Верный ответ",
                        "Неверный ответ",
                    ]
                ),
            )
        elif i == 3:
            field("checks", "Вес проверок C", decimal(0, 50, 8))
            field("hits", "Вес обнаружений H", decimal(0, 50, 2))
        elif i == 4:
            field("episode", "Эпизод k", spin(0, 89999, 75))
            field("phase", "Этап", combo(["Обучение", "Тест"]))
        elif i == 5:
            field("skill", "Навык", combo(["45%", "60%", "75%"]))
            field("level", "Сложность", combo(["Лёгкий", "Сложный"]))
            field("noise", "Погрешность η", decimal(-0.12, 0.12, -0.04, 0.01))
        else:
            for j, r in enumerate([1, -0.1, 0.85]):
                field(str(j), f"Награда на шаге {j + 1}", decimal(-0.85, 1, r))
        box.addStretch()
        self.substitution = note("", 14, INK)
        self.answer = label("", 23, MINT, True)
        self.detail = note("", 13, FAINT)
        box.addWidget(self.substitution)
        box.addWidget(self.answer)
        box.addWidget(self.detail)
        guide = card(self.columns, 18)
        title(guide, "Как читать формулу", "book", VIOLET)
        for caption, body in tips:
            guide.addWidget(label(caption, 14, VIOLET, True))
            guide.addWidget(note(body, 14, INK))
            guide.addStretch()
        self.columns.setStretch(0, 11)
        self.columns.setStretch(1, 10)
        self.recalculate()

    def recalculate(self):
        f = self.fields

        def value(key):
            w = f[key]
            return w.currentIndex() if hasattr(w, "currentIndex") else w.value()

        def adjust(key, low, high):
            w = f[key]
            w.blockSignals(True)
            w.setRange(low, high)
            w.blockSignals(False)

        i = self.index
        if i == 0:
            teacher = value("agent")
            alpha, gamma = (
                (TEACHER_ALPHA, TEACHER_GAMMA)
                if teacher
                else (STUDENT_ALPHA, STUDENT_GAMMA)
            )
            self.params.setText(f"α = {fmt(alpha)}     γ = {fmt(gamma)}")
            f["reward"].blockSignals(True)
            f["reward"].setDecimals(2 if teacher else 0)
            adjust("reward", -0.85 if teacher else (-98 if value("end") else 0), 1)
            f["reward"].setSingleStep(0.05 if teacher else 1)
            f["next"].setEnabled(not value("end"))
            q, r = value("old"), value("reward")
            future = 0 if value("end") else value("next")
            table = {0: [q]}
            update(table, 0, 0, r, future, 1, alpha, gamma)
            self.result = table[0][0]
            calculation = f"{fmt(q)} + {fmt(alpha)} × ({fmt(r)} + {fmt(gamma)} × {fmt(future)} − ({fmt(q)}))"
            answer = f"Новое Q   {fmt(self.result, 4)}"
            detail = f"Цель  {fmt(r + gamma * future, 3)}     ·     Изменение Q  {fmt(self.result - q, 4, True)}"
        elif i == 1:
            hit = 1 - value("hit")
            adjust("phones", hit, 17 + hit)
            n, cost = value("phones"), value("cost")
            self.result = teacher_reward(hit, n, cost)
            calculation = f"{hit} − {fmt(cost)} × ({n} − {hit})"
            answer = f"Награда   {fmt(self.result, 2, True)}"
            detail = f"Обнаружено  {hit}     ·     Пропущено  {n - hit}     ·     Итого штраф  {fmt(cost * (n - hit))}"
        elif i == 2:
            before = value("score")
            after = (0, before, before + 1, before)[value("event")]
            self.result = after - before
            calculation = f"{after} − {before}"
            answer = f"Награда   {fmt(self.result, 0, True)}"
            detail = f"Балл после ответа  {after}     ·     " + (
                "Ученик выбыл" if not value("event") else "Ученик остаётся в классе"
            )
        elif i == 3:
            adjust("hits", 0, value("checks"))
            h, c = value("hits"), value("checks")
            self.result = forecast_probability(h, c)
            calculation = f"({fmt(h)} + 1) / ({fmt(c)} + 2)"
            answer = f"Прогноз   {fmt(self.result * 100, 1)}%"
            detail = (
                "Вероятнее телефон"
                if self.result > 0.5
                else "Прогноз модели — самостоятельный ответ"
            )
        elif i == 4:
            k = value("episode")
            self.result = 0 if value("phase") else exploration_rate(k)
            calculation = (
                "При тестировании ε = 0"
                if value("phase")
                else f"max(0,05 и 0,32 × exp(−{k}/75))"
            )
            answer = f"Случайный поиск   {fmt(self.result * 100, 2)}%"
            detail = f"Вероятность выбрать по максимуму Q — {fmt(100 * (1 - self.result), 2)}%"
        elif i == 5:
            skill = (0.45, 0.60, 0.75)[value("skill")]
            p = skill + (0.18, -0.18)[value("level")]
            noise = value("noise")
            self.result = confidence_signal(p, noise)
            calculation = f"Ограничиваем {fmt(p)} + ({fmt(noise)}) диапазоном от 0 до 1"
            answer = f"Уверенность   {fmt(self.result * 100, 0)}%"
            detail = f"Вероятность успеха {p:.0%}     ·     Сигнал " + (
                "высокий" if self.result >= 0.6 else "низкий"
            )
        else:
            rewards = [value(str(j)) for j in range(3)]
            self.result = discounted_return(rewards)
            calculation = " + ".join(
                f"{fmt(TEACHER_GAMMA**t)} × ({fmt(r)})" for t, r in enumerate(rewards)
            )
            answer = f"С дисконтом   {fmt(self.result, 4)}"
            detail = f"Сумма за три шага без дисконта   {fmt(sum(rewards))}"
        self.substitution.setText(calculation)
        self.answer.setText(answer)
        self.detail.setText(detail)
