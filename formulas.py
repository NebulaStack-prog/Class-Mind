"""Copyable formulas and isolated numerical examples for the full model."""

from PySide6.QtWidgets import QGridLayout, QVBoxLayout, QWidget, QHBoxLayout, QBoxLayout
from PySide6.QtCore import Qt

from model import (
    MISS_COST,
    STUDENT_ALPHA,
    STUDENT_GAMMA,
    TEACHER_ALPHA,
    TEACHER_GAMMA,
    confidence_signal,
    discounted_return,
    exploration_rate,
    forecast_probability,
    student_reward,
    teacher_reward,
    update,
)
from view import FAINT, INK, MINT
from widgets import (
    button,
    combo,
    decimal,
    fmt,
    label,
    note,
    row,
    rule,
    pane,
    segmented,
    selectable,
    spin,
)

# Selector, name, expression, notation and the expandable explanation.
TOPICS = [
    (
        "Q-обучение",
        "Обновление оценки действия",
        "Q(s, a) ← Q(s, a) + α · (r + γ · max Q(s′, a′) − Q(s, a))",
        "Q – оценка действия a в ситуации s.  Награда r учитывается сразу, γ задаёт вес лучшей оценки на следующем шаге.",
        "Ученик выбирает способ ответа, преподаватель при взаимном обучении – стратегию проверки. Цель обновления равна награде плюс ценность следующего состояния с дисконтом. При выбытии или в конце теста будущая ценность равна нулю. На тесте таблица не обновляется. Пример использует отдельную строку таблицы.",
    ),
    (
        "Преподаватель",
        "Награда преподавателя за вопрос",
        "r = h − λ · (n − h)",
        "h – обнаружение (0 или 1). n – число ответов с телефоном. λ – штраф за пропуск.",
        "За вопрос проверяют одного участника. При 18 активных учениках пропусков не больше 17. По умолчанию λ = 0,05. Среда сообщает награду после проверки. При положительном штрафе в ней закодировано число пропусков. Изменение λ здесь влияет только на пример.",
    ),
    (
        "Ученик",
        "Награда ученика за вопрос",
        "r = S(t + 1) − S(t)",
        "S(t) – балл до ответа. S(t + 1) – балл после ответа.",
        "Верный ответ даёт один балл. Неверный ответ и первое обнаружение оставляют балл прежним. При повторном обнаружении ученик выбывает, счёт обнуляется. Сумма всех изменений равна итоговому баллу.",
    ),
    (
        "Прогноз",
        "Вероятность ответа с телефоном",
        "p = (H + 1) / (C + 2)",
        "H – вес обнаружений. C – вес проверок того же ученика при той же сложности и статусе предупреждения.",
        "При обучении перед добавлением наблюдения в проверенном контексте оба счётчика умножаются на 0,98. Без наблюдений прогноз равен 50 %. Телефон прогнозируется строго выше 50 %. На тесте счётчики заморожены.",
    ),
    (
        "Выбор действия",
        "Вероятность случайного поиска",
        "ε(k) = max(0,05; 0,32 · exp(−k / 75))",
        "k – номер учебного эпизода с нуля. В тесте ε = 0.",
        "С вероятностью ε действие выбирается равномерно из всех допустимых, включая лучшее. В остальных случаях выбирается максимум Q. При равенстве оценок выбор между максимумами остаётся случайным и на тесте.",
    ),
    (
        "Уверенность",
        "Оценка вероятности успеха",
        "c = min(1; max(0; p + η))",
        "p – вероятность верного самостоятельного ответа. η – погрешность сигнала.",
        "Лёгкий вопрос повышает базовый шанс на 0,18, сложный снижает на столько же. Шум распределён равномерно от −0,12 до +0,12. В состояние ученика входит признак c ≥ 0,60.",
    ),
    (
        "Вес наград",
        "Дисконтированная награда преподавателя",
        "G = Σ(t = 0 … T − 1) γᵗ · r(t)",
        "t – номер шага с нуля. T – число шагов. γ = 0,9. r(t) – награда шага.",
        "Пример охватывает три вопроса. В таблице эксперимента дисконтированная награда учитывает порядок всех шагов теста. Для основной гипотезы используется сумма без дисконта, в ней все шаги имеют равный вес.",
    ),
]


class FormulaPage:
    descriptions = TOPICS
    spatial = False

    def __init__(self, page):
        self.page = page
        outer = QHBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        wrap = QWidget()
        wrap.setMaximumWidth(1100)
        outer.addWidget(wrap)
        layout = QVBoxLayout(wrap)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(14)
        names = [t[0] for t in self.descriptions]
        self.stacked = False
        self.topics = segmented(layout, names)
        self.chooser = combo(names)
        self.chooser.setAccessibleName("Выбор формулы")
        layout.addWidget(self.chooser)
        rule(layout)
        self.content = row(layout, 0)
        self.topics.idClicked.connect(self.select)
        self.chooser.activated.connect(self.select)
        self.select(0)
        layout.addStretch()

    def compact(self, small):
        self.topics.parent().setVisible(not small)
        self.chooser.setVisible(small)
        self.stacked = self.page.window().width() < 920
        self.columns.setDirection(
            QBoxLayout.Direction.TopToBottom
            if self.stacked
            else QBoxLayout.Direction.LeftToRight
        )

    def select(self, i):
        self.index = i
        self.topics.button(i).setChecked(True)
        self.chooser.setCurrentIndex(i)
        if self.content.count():
            old = self.content.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        block = QWidget()
        self.content.addWidget(block, 1)
        box = QVBoxLayout(block)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(14)
        _, heading, formula, notation, theory = self.descriptions[i]
        top = row(box)
        top.addWidget(label(heading, 18, INK, True))
        top.addStretch()
        self.reset = button("Сбросить", lambda: self.select(i))
        top.addWidget(self.reset)
        eq = pane(box, 16)
        self.equation = selectable(formula, 18)
        self.equation.setWordWrap(True)
        self.equation.setAccessibleName(formula)
        eq.addWidget(self.equation)
        self.notation = note(notation, 14)
        eq.addWidget(self.notation)
        self.columns = row(box, 14)
        if self.stacked:
            self.columns.setDirection(QBoxLayout.Direction.TopToBottom)
        inputs = pane(self.columns, 18)
        inputs.addWidget(label("Исходные значения", 16, INK, True))
        outcome = pane(self.columns, 18)
        outcome.parentWidget().setObjectName("result")
        outcome.addWidget(label("Расчёт", 16, INK, True))
        self.columns.setStretch(0, 5)
        self.columns.setStretch(1, 6)
        self.fields = {}
        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(8)
        inputs.addLayout(grid)
        inputs.addStretch()

        def field(name, caption, w):
            k = len(self.fields)
            grid.addWidget(label(caption, 14, FAINT), k, 0)
            w.setFixedWidth(228 if hasattr(w, "currentIndexChanged") else 140)
            grid.addWidget(w, k, 1, Qt.AlignmentFlag.AlignRight)
            grid.setColumnStretch(0, 1)
            w.setAccessibleName(caption)
            self.fields[name] = w
            signal = (
                w.currentIndexChanged
                if hasattr(w, "currentIndexChanged")
                else w.valueChanged
            )
            signal.connect(self.recalculate)

        if i == 0:
            field("agent", "Агент", combo(["Ученик", "Преподаватель"]))
            field("end", "После действия", combo(["Следующий шаг", "Конец эпизода"]))
            field("old", "Текущая оценка Q", decimal(-100, 100, 0.40))
            field("next", "Максимум Q на шаге s′", decimal(-100, 100, 0.80))
            field("reward", "Награда r", decimal(0, 1, 1, 1, 0))
            self.params = label("", 13, INK, True)
            grid.addWidget(self.params, 5, 0, 1, 2)
        elif i == 1:
            field("phones", "Исходы n" if self.spatial else "Попытки n", spin(0, 18, 4))
            field(
                "hit",
                "Результат проверки h",
                combo(
                    [
                        "Обнаружен телефон",
                        "Нет обнаружения" if self.spatial else "Самостоятельно",
                    ]
                ),
            )
            field("cost", "Штраф λ", decimal(0, 1, MISS_COST))
        elif i == 2:
            field("score", "Балл до ответа", spin(0, 98, 18))
            field(
                "event",
                "Событие",
                combo(
                    [
                        "Повторное обнаружение",
                        "Предупреждение",
                        "Верный ответ",
                        "Неверный ответ",
                    ]
                ),
            )
        elif i == 3:
            if self.spatial:
                field("checks", "Проверки C", spin(0, 240, 8))
                field("hits", "Обнаружения H", spin(0, 240, 2))
            else:
                field("checks", "Вес проверок C", decimal(0, 50, 8))
                field("hits", "Вес обнаружений H", decimal(0, 50, 2))
        elif i == 4:
            field("episode", "Эпизод k", spin(0, 89999, 75))
            field("phase", "Этап", combo(["Обучение", "Тест"]))
        elif i == 5:
            field("skill", "Навык", combo(["45%", "60%", "75%"]))
            field("level", "Сложность", combo(["Лёгкий", "Сложный"]))
            if self.spatial:
                field("time", "Секунда", spin(1, 240, 120))
                field("nerves", "Волнение", decimal(0, 1, 0.5))
                field("warned", "Предупреждение", combo(["Нет", "Есть"]))
            else:
                field("noise", "Погрешность η", decimal(-0.12, 0.12, -0.04, 0.01))
        else:
            for j, r in enumerate([1, -0.1, 0.85]):
                field(
                    str(j),
                    f"Награда на шаге {j + 1}",
                    decimal(-0.9 if self.spatial else -0.85, 1, r),
                )
        self.explain_result = note("", 14, INK)
        self.substitution = selectable("", 15)
        self.substitution.setWordWrap(True)
        self.detail = note("", 14, FAINT)
        self.answer = selectable("", 22, MINT)
        self.answer.setWordWrap(True)
        outcome.addWidget(self.substitution)
        outcome.addWidget(self.detail)
        outcome.addStretch()
        rule(outcome)
        outcome.addWidget(self.answer)
        outcome.addWidget(self.explain_result)
        line = row(box)
        self.more = button("Как это работает", self.set_details)
        self.more.setCheckable(True)
        line.addWidget(self.more)
        line.addStretch()
        self.explanation = note(theory, 14, INK)
        self.explanation.hide()
        box.addWidget(self.explanation)
        self.recalculate()

    def set_details(self, opened):
        self.explanation.setVisible(opened)
        self.more.setText("Скрыть" if opened else "Как это работает")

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
            if teacher and self.spatial:
                gamma = gamma**3
            self.params.setText(
                f"α = {fmt(alpha)}     γ = {fmt(gamma,3 if self.spatial else 2)}"
            )
            f["reward"].blockSignals(True)
            f["reward"].setDecimals(2 if teacher else 0)
            if self.spatial:
                adjust(
                    "reward",
                    -2.44 if teacher else (-49 if value("end") else 0),
                    2.71 if teacher else 1,
                )
            else:
                adjust("reward", -0.85 if teacher else (-98 if value("end") else 0), 1)
            f["reward"].setSingleStep(0.05 if teacher else 1)
            f["next"].setEnabled(not value("end"))
            q, r = value("old"), value("reward")
            future = 0 if value("end") else value("next")
            table = {0: [q]}
            update(table, 0, 0, r, future, 1, alpha, gamma)
            self.result = table[0][0]
            answer = f"Новое Q   {fmt(self.result, 4)}"
        elif i == 1:
            hit = 1 - value("hit")
            adjust("phones", hit, 18 if self.spatial else 17 + hit)
            n, cost = value("phones"), value("cost")
            self.result = teacher_reward(hit, n, cost)
            calculation = f"{hit} − {fmt(cost)} · ({n} − {hit})"
            answer = f"Награда   {fmt(self.result, 2, True)}"
            detail = f"Обнаружено  {hit}      Пропущено  {n - hit}      Итого штраф  {fmt(cost * (n - hit))}"
        elif i == 2:
            adjust(
                "score", 0, 49 if self.spatial else (98 if value("event") == 0 else 99)
            )
            before = value("score")
            after = (0, before, before + 1, before)[value("event")]
            self.result = student_reward(before, after)
            calculation = f"{after} − {before}"
            answer = f"Награда   {fmt(self.result, 0, True)}"
            detail = f"Балл после ответа  {after}      " + (
                "Ученик выбыл" if not value("event") else "Без выбытия"
            )
        elif i == 3:
            adjust("hits", 0, value("checks"))
            h, c = value("hits"), value("checks")
            self.result = forecast_probability(h, c)
            calculation = f"({fmt(h)} + 1) / ({fmt(c)} + 2)"
            answer = f"Прогноз   {fmt(self.result * 100, 1)}%"
            detail = (
                "Вероятнее телефон" if self.result > 0.5 else "Самостоятельный ответ"
            )
        elif i == 4:
            k = value("episode")
            self.result = 0 if value("phase") else exploration_rate(k)
            calculation = (
                "При тестировании ε = 0"
                if value("phase")
                else f"max(0,05; 0,32 · exp(−{k} / 75))"
            )
            answer = f"Случайный поиск   {fmt(self.result * 100, 2)}%"
            detail = (
                f"Выбор из максимумов без поиска    {fmt(100 * (1 - self.result), 2)}%"
            )
        elif i == 5 and self.spatial:
            skill = (0.45, 0.60, 0.75)[value("skill")]
            loss = 0.2 * value("level")
            fatigue = 0.08 * value("time") / 240
            stress = 0.1 * value("nerves") * value("warned")
            self.result = max(0.25, skill - loss - fatigue - stress)
            calculation = f"max(0,25; {fmt(skill)} − {fmt(loss)} − {fmt(fatigue,4)} − {fmt(stress,3)})"
            answer = f"Шанс верного ответа   {fmt(self.result*100,2)}%"
            detail = "Нижняя граница соответствует угадыванию из четырёх вариантов."
        elif i == 5:
            skill = (0.45, 0.60, 0.75)[value("skill")]
            p = skill + (0.18, -0.18)[value("level")]
            noise = value("noise")
            self.result = confidence_signal(p, noise)
            calculation = f"min(1; max(0; {fmt(p)} + ({fmt(noise)})))"
            answer = f"Уверенность   {fmt(self.result * 100, 0)}%"
            detail = f"Вероятность успеха {p:.0%}      Сигнал " + (
                "высокий" if self.result >= 0.6 else "низкий"
            )
        else:
            rewards = [value(str(j)) for j in range(3)]
            self.result = discounted_return(rewards)
            calculation = " + ".join(
                f"{fmt(TEACHER_GAMMA**t)} · ({fmt(r)})" for t, r in enumerate(rewards)
            )
            answer = f"С дисконтом   {fmt(self.result, 4)}"
            detail = f"Сумма за три шага без дисконта   {fmt(sum(rewards))}"
        if i == 0:
            goal = r + gamma * future
            error = goal - q
            calculation = (
                f"Цель  =  {fmt(r)} + {fmt(gamma,3 if self.spatial else 2)} × {fmt(future)}  =  {fmt(goal,3)}\n\n"
                f"Ошибка  =  {fmt(goal,3)} − ({fmt(q)})  =  {fmt(error,3)}\n\n"
                f"Поправка  =  {fmt(alpha)} × ({fmt(error,3)})  =  {fmt(alpha*error,4)}"
            )
            detail = f"Новая оценка = {fmt(q)} + ({fmt(alpha*error,4)})"
        explanations = [
            "Шаг обучения α определяет, какую долю ошибки исправит агент.",
            "Каждый пропуск уменьшает награду на величину штрафа.",
            "Ученик получает столько, на сколько изменился его балл.",
            "Без истории проверок обеим возможностям отводится по 50%.",
            "С этой вероятностью агент выбирает действие случайно.",
            "Агент учитывает, достигла ли уверенность порога 60%.",
            "Чем позже получена награда, тем меньше её вес.",
        ]
        if self.spatial:
            explanations[5] = (
                "На шанс ответа влияют сложность, прошедшее время и предупреждение."
            )
        self.explain_result.setText(explanations[i])
        self.substitution.setText(calculation)
        self.answer.setText(answer)
        self.detail.setText(detail)


class SpatialFormulas(FormulaPage):
    spatial = True
    descriptions = [
        (
            *TOPICS[0][:3],
            "У ученика γ = 1. Для полного интервала учителя γ = 0,9³. Награда r учитывает дисконт внутри интервала.",
            "Учитель выбирает стратегию каждые три секунды. За это время r = r₁ + 0,9·r₂ + 0,81·r₃. В конце теста будущая ценность равна нулю. Пример изменяет отдельную оценку.",
        ),
        (
            "Преподаватель",
            "Награда преподавателя за секунду",
            TOPICS[1][2],
            "h – обнаружение (0 или 1). n – обнаруженные и завершённые незамеченные попытки за секунду.",
            "Одна проверка за секунду. За каждую завершённую незамеченную попытку вычитается 0,05. Изменение штрафа здесь влияет только на пример.",
        ),
        TOPICS[2],
        (
            *TOPICS[3][:3],
            "H – обнаружения, C – проверки этого ученика в текущем тесте.",
            "Счётчики начинаются с нуля и обновляются после проверки, в том числе в демонстрации. Они отделены от обученной таблицы Q.",
        ),
        (
            *TOPICS[4][:4],
            "Поиск включён у учеников в B и D, у учителя в C и D. В A и на тестах ε = 0. При равных Q вне поиска вероятность телефона равна 0,035 + 0,09 × риск. На тесте в незнакомом состоянии учитель использует прогноз.",
        ),
        (
            "Верный ответ",
            "Самостоятельный ответ",
            "p = max(0,25; навык − 0,20·d − 0,08·t / 240 − 0,10·w·v)",
            "d – сложный вопрос, w – предупреждение (0 или 1). t – секунда ответа, v – волнение.",
            "Волнение учитывается после первого обнаружения. Шанс вычисляется в момент завершения ответа.",
        ),
        (
            *TOPICS[6][:4],
            "Один шаг равен секунде. Пример показывает дисконт внутри трёхсекундного интервала учителя. В эксперименте дисконт считается от начала теста.",
        ),
    ]
