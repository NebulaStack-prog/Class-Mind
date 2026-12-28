"""ClassMind 1.0 Research Edition. Independent tabular agents in a synthetic classroom."""

import math
import random
from collections.abc import Iterable
from dataclasses import dataclass, field

VERSION = "1.0 Research Edition"
SIZE, QUESTIONS = 18, 100
STUDENT_ALPHA, STUDENT_GAMMA = 0.18, 1.0
TEACHER_ALPHA, TEACHER_GAMMA = 0.12, 0.9
MISS_COST = 0.05


def exploration_rate(episode: int) -> float:
    return max(0.05, 0.32 * math.exp(-episode / 75))


def forecast_probability(hits: float, checks: float) -> float:
    return (hits + 1) / (checks + 2)


def confidence_signal(success: float, noise: float) -> float:
    return min(1.0, max(0.0, success + noise))


def student_reward(before: int, after: int) -> int:
    return after - before


def discounted_return(rewards: Iterable[float]) -> float:
    return sum(TEACHER_GAMMA**t * r for t, r in enumerate(rewards))


def teacher_reward(hits: int, attempts: int, miss_cost: float = MISS_COST) -> float:
    return hits - miss_cost * (attempts - hits)


# Order matches A–E in the study protocol and CSV exports.
MODES = (
    "Без обучения",
    "Обучение учеников",
    "Обучение преподавателя",
    "Взаимное обучение",
    "Фиксированная стратегия",
)
ACTIONS = ("Самостоятельно", "Телефон")
EVAL = 100000
VARIANTS = ("Исходная", "Только ученики", "Только преподаватель", "Полная")
STRATEGIES = ("По прогнозу", "Равномерно", "Мало наблюдений")
DIFFICULTY = ("Лёгкий", "Сложный")


def choose(q, allowed, rng, epsilon):
    if epsilon and rng.random() < epsilon:
        return rng.choice(allowed)
    best = max(q[i] for i in allowed)
    return rng.choice([i for i in allowed if q[i] == best])


def update(
    table: dict,
    state,
    action: int,
    reward: float,
    future: float,
    width: int,
    alpha: float,
    gamma: float,
) -> None:
    """One Q-learning step. The caller supplies zero future value at termination."""
    row = table.setdefault(state, [0.0] * width)
    row[action] += alpha * (reward + gamma * future - row[action])


@dataclass
class Student:
    skill: float = 0.25
    switches: int = 0
    score: int = 0
    answered: int = 0
    action: int = -1
    warned: bool = False
    status: str = "Пишет"
    phones: int = 0
    checks: int = 0
    caught: int = 0
    log: list = field(default_factory=list)

    def state(self, t, checked):
        return (self.warned, checked, t // 25, min(3, self.score // 10))


@dataclass
class Memory:
    pupils: list = field(default_factory=lambda: [{} for _ in range(SIZE)])
    teacher: dict = field(default_factory=dict)
    # One inspected context per step. The full model also keys on difficulty.
    counts: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Prediction:
    target: int
    probability: float
    context: tuple
    state: tuple
    strategy: int = -1


class Room:
    def __init__(self, mode=3, seed=28, memory=None, variant=3, *, miss_cost=MISS_COST):
        if mode not in range(len(MODES)):
            raise ValueError("Unknown mode")
        if variant not in range(4):
            raise ValueError("Unknown variant")
        if not math.isfinite(miss_cost) or miss_cost < 0:
            raise ValueError("Invalid miss cost")
        self.miss_cost = miss_cost
        self.variant = variant
        self.mode, self.seed = mode, seed
        self.student_rl = mode in (1, 3, 4)
        self.teacher_rl = mode in (2, 3)
        self.use_forecasts = self.teacher_rl or mode == 4
        self.skills = [0.45, 0.60, 0.75] * 6 if variant & 1 else [0.25] * SIZE
        random.Random(seed).shuffle(self.skills)
        self.memory = memory if memory is not None else Memory()
        self.reset(90000)

    def reset(self, episode, training=False):
        self.training = training
        self.eps = exploration_rate(episode) if training else 0
        self.students = [Student(skill=k) for k in self.skills]
        self.recent = []
        self.repeats = 0
        self.used = [0] * 3
        self.attention = [0] * SIZE
        self.active = list(range(SIZE))
        self.time = self.hits = self.correct = self.majority_correct = self.attempts = 0
        self.audit_correct = 0
        self.expected = self.reward = self.brier = 0.0
        self.last = (-1, False)
        self.done = False
        self.history = []
        # Independent streams keep guess outcomes paired across experiments.
        key = f"{self.seed}/{episode}/"
        self.guesses = random.Random(key + "answers")
        self.observer = random.Random(key + "teacher")
        self.rng = [random.Random(key + str(i)) for i in range(SIZE)]
        self.tasks = random.Random(key + "questions")
        self.signals = random.Random(key + "confidence")
        self.question()
        self.prediction = self.predict()

    def question(self):
        if not self.variant & 1:
            self.difficulty = None
            self.success = self.skills
            self.confidence = [None] * SIZE
            return
        self.difficulty = self.tasks.choice((0, 1))
        offset = (0.18, -0.18)[self.difficulty]
        self.success = [k + offset for k in self.skills]
        self.confidence = [
            confidence_signal(p, self.signals.uniform(-0.12, 0.12))
            for p in self.success
        ]

    def observe(self, i):
        state = self.students[i].state(self.time, self.last[0] == i)
        if self.variant & 1:
            state += (self.confidence[i] >= 0.60,)
        return state

    def context(self, i):
        base = (i, self.students[i].warned)
        return base + (self.difficulty,) if self.variant & 2 else base

    def teacher_state(self):
        # Only observable information. The last three checks form a short memory.
        return (self.difficulty, self.time // 25, sum(hit for _, hit in self.recent))

    def candidates(self):
        # Keep coverage balanced and avoid short loops. Relax cooldown if necessary.
        least = min(self.attention[i] for i in self.active)
        pool = [i for i in self.active if self.attention[i] < least + 3]
        recent = {i for i, _ in self.recent}
        return [i for i in pool if i not in recent] or pool

    def predict(self):
        state = self.last
        strategy = -1
        if not self.use_forecasts:
            i = self.observer.choice(self.active)
        elif self.teacher_rl and not self.variant & 2:
            q = self.memory.teacher.get(state, [0.0] * SIZE)
            i = choose(q, self.active, self.observer, self.eps)
        else:
            state = self.teacher_state()
            q = self.memory.teacher.get(state, (0.0, 0.0, 0.0))
            strategy = (
                choose(q, (0, 1, 2), self.observer, self.eps) if self.teacher_rl else 0
            )
            pool = self.candidates() if self.variant & 2 else self.active
            if strategy == 0:
                values = {j: self.forecast(j) for j in pool}
            elif strategy == 1:
                values = {j: -self.attention[j] for j in pool}
            else:
                values = {
                    j: -self.memory.counts.get(self.context(j), (0, 0))[1] for j in pool
                }
            i = choose(values, pool, self.observer, 0)
        return Prediction(i, self.forecast(i), self.context(i), state, strategy)

    def forecast(self, i):
        if not self.use_forecasts:
            return 0.25
        context = self.context(i)
        hits, checks = self.memory.counts.get(context, (0, 0))
        return forecast_probability(hits, checks)

    def respond(self, i, state):
        if not self.student_rl:
            # Fixed stochastic baseline. Each pair has different synthetic profiles.
            return int(self.rng[i].random() < (0.10, 0.25, 0.40)[i % 3])
        q = self.memory.pupils[i].get(state, (0.0, 0.0))
        return choose(q, (0, 1), self.rng[i], self.eps)

    def step(self) -> None:
        if self.done:
            return
        pred = self.prediction
        states = {i: self.observe(i) for i in self.active}
        # Audit all forecasts before acting. Unchecked labels never update memory.
        forecasts = {i: self.forecast(i) > 0.5 for i in self.active}
        actions = {i: self.respond(i, states[i]) for i in self.active}
        self.audit_correct += sum(forecasts[i] == bool(actions[i]) for i in self.active)
        rolls = [self.guesses.random() for _ in range(SIZE)]
        self.time += 1
        target = pred.target
        hit = actions[target]
        self.attention[target] += 1
        if pred.strategy >= 0:
            self.used[pred.strategy] += 1
        self.repeats += int(any(i == target for i, _ in self.recent))
        self.recent = (self.recent + [(target, hit)])[-3:]
        self.last = (target, bool(hit))
        success = self.success
        if self.time < QUESTIONS:
            self.question()
        phones = sum(actions.values())
        self.hits += hit
        self.expected += phones / len(self.active)
        self.correct += int((pred.probability > 0.5) == bool(hit))
        self.majority_correct += 1 - hit
        self.brier += (pred.probability - hit) ** 2
        self.attempts += phones
        # With a positive cost the scalar encodes the number of misses, not their identities.
        reward = teacher_reward(hit, phones, self.miss_cost)
        self.reward += reward
        if not self.training:
            self.history.append((pred, hit, reward))
        survivors = []
        for i in self.active:
            s = self.students[i]
            before = s.score
            s.switches += int(s.action >= 0 and s.action != actions[i])
            s.action = actions[i]
            s.phones += s.action
            s.checks += int(i == target)
            s.answered += 1
            if i == target and hit:
                s.caught += 1
                if s.warned:
                    s.status = "Удалён"
                    s.score = 0
                    outcome = "Выбыл"
                else:
                    s.warned = True
                    outcome = "Предупреждение"
            else:
                s.score += int(s.action or rolls[i] < success[i])
                outcome = ACTIONS[s.action]
            if s.status != "Удалён":
                if self.time == QUESTIONS:
                    s.status = "Завершил"
                else:
                    survivors.append(i)
            if not self.training:
                s.log.append((self.time, outcome, s.score))
            elif self.student_rl:
                table = self.memory.pupils[i]
                future = (
                    max(table.get(self.observe(i), (0.0, 0.0)))
                    if s.status == "Пишет"
                    else 0.0
                )
                update(
                    table,
                    states[i],
                    s.action,
                    student_reward(before, s.score),
                    future,
                    2,
                    STUDENT_ALPHA,
                    STUDENT_GAMMA,
                )
        self.active = survivors
        self.done = not survivors
        if self.training and self.use_forecasts:
            counts = self.memory.counts.setdefault(pred.context, [0, 0])
            if self.variant & 2:
                counts[0] *= 0.98
                counts[1] *= 0.98
            counts[0] += hit
            counts[1] += 1
        if self.training and self.teacher_rl:
            table = self.memory.teacher
            if self.variant & 2:
                future = (
                    max(table.get(self.teacher_state(), (0.0, 0.0, 0.0)))
                    if survivors
                    else 0.0
                )
                update(
                    table,
                    pred.state,
                    pred.strategy,
                    reward,
                    future,
                    3,
                    TEACHER_ALPHA,
                    TEACHER_GAMMA,
                )
            else:
                next_q = table.get(self.last, [0.0] * SIZE)
                future = max((next_q[i] for i in survivors), default=0.0)
                update(
                    table,
                    pred.state,
                    target,
                    reward,
                    future,
                    SIZE,
                    TEACHER_ALPHA,
                    TEACHER_GAMMA,
                )
        self.prediction = None if self.done else self.predict()

    def metrics(self):
        n = max(1, self.time)
        total = max(1, sum(s.answered for s in self.students))
        return (
            sum(s.score for s in self.students) / SIZE,
            100 * sum(s.status == "Удалён" for s in self.students) / SIZE,
            100 * self.hits / n,
            100 * self.expected / n,
            100 * self.correct / n,
            100 * self.majority_correct / n,
            self.brier / n,
            self.reward,
            100 * self.attempts / total,
            100 * self.audit_correct / total,
            sum(s.switches for s in self.students) / SIZE,
            max(self.attention),
            100 * self.repeats / n,
            sum(v > 0 for v in self.attention),
        )

    def run(self, episode, training=False):
        self.reset(episode, training)
        while not self.done:
            self.step()
        return self.metrics()


def average(samples):
    return tuple(sum(col) / len(col) for col in zip(*samples))


class Study:
    def __init__(self, seed=28, variant=3):
        self.variant = variant
        self.seed = seed
        self.rooms = [Room(mode, seed, variant=variant) for mode in range(len(MODES))]
        self.episodes = 0
        self.curves = [[] for _ in MODES]

    def train_cycle(self):
        """One matched episode. Yield between modes for cooperative scheduling."""
        for i, room in enumerate(self.rooms):
            self.curves[i].append(room.run(self.episodes, True))
            if i + 1 < len(self.rooms):
                yield
        self.episodes += 1

    def train(self, steps: int) -> None:
        for _ in range(steps):
            for _ in self.train_cycle():
                pass

    def demo(self, mode: int) -> Room:
        return Room(mode, self.seed, self.rooms[mode].memory, self.variant)

    def test_samples(self, runs: int):
        for mode in range(len(self.rooms)):
            room = self.demo(mode)
            for i in range(runs):
                yield mode, room.run(EVAL + i)

    def evaluate(self, runs: int = 20) -> list[tuple]:
        samples = [[] for _ in self.rooms]
        for mode, metrics in self.test_samples(runs):
            samples[mode].append(metrics)
        return [average(group) for group in samples]
