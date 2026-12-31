"""ClassMind 2.0. Discrete seconds, independent learners and partial observations."""

from dataclasses import dataclass, field
from math import atan2, cos, sin, hypot, radians
from random import Random
from functools import lru_cache
from model import choose, update, exploration_rate, forecast_probability

LIMIT, COUNT = 240, 50
SEATS = [
    (94 + 106 * j + d, 94 + 77 * i)
    for i in range(3)
    for j in range(3)
    for d in (-20, 20)
]
ROUTE = (
    (200, 57),
    (147, 57),
    (147, 283),
    (253, 283),
    (253, 57),
    (359, 57),
    (359, 283),
    (41, 283),
    (41, 57),
    (200, 57),
)
RADIUS, HALF = 136, radians(34)


@lru_cache(maxsize=512)
def position(t):
    distance = t * 10
    lengths = [hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(ROUTE, ROUTE[1:])]
    distance %= sum(lengths)
    for (x, y), (u, v), length in zip(ROUTE, ROUTE[1:], lengths):
        if distance <= length:
            return x + (u - x) * distance / length, y + (v - y) * distance / length
        distance -= length


def wrap(a):
    return atan2(sin(a), cos(a))


@dataclass
class Policy:
    mode: str

    variant: int = 3
    tables: list = field(default_factory=lambda: [{} for _ in SEATS])
    teacher: dict = field(default_factory=dict)
    episodes: int = 0

    def __post_init__(self):
        if self.mode not in ("A", "B", "C", "D"):
            raise ValueError(f"Unknown classroom mode {self.mode}")


@dataclass
class Learner:
    skill: float
    speed: int
    attention: float
    nerves: float
    risk: float
    draws: list
    rng: Random
    status: str = "Пишет"
    phase: str = "Читает"
    remaining: int = 1
    answered: int = 0
    score: int = 0
    warned: bool = False
    seen: int = -100
    near: bool = False
    answers: list = field(default_factory=list)
    used_phone: bool = False
    state: tuple = None
    before: int = 0
    attempts: int = 0

    @property
    def action(self):
        return {"Отвечает": 0, "Телефон": 1, "Смотрит": 2}.get(self.phase, -1)


class Room:
    def __init__(self, policy, seed=28, trial=0, train=False):
        self.seed, self.trial = seed, trial
        self.policy = policy
        self.discounted = self.random_rate = 0.0
        self.correct = self.repeats = 0
        self.train = train
        rate = exploration_rate(policy.episodes) if train else 0
        self.student_eps = rate if policy.mode in ("B", "D") else 0
        self.teacher_eps = rate if policy.mode in ("C", "D") else 0
        self.time = self.hits = self.misses = 0
        self.angle = 1.57
        self.checked = self.target = None
        self.events = []
        self.hits_by = [0] * 18
        self.checks = [0] * 18
        self.last = [-1] * 18
        self.strategy = 0
        self.block = 0
        self.reward = 0
        self.teacher_state = None
        key = f"{seed}/{train}/{trial}"
        self.rng = Random(key + "/teacher")
        profile = Random(seed)
        tasks = Random(key)
        self.hard = [tasks.random() < 0.45 for _ in range(COUNT)]
        self.students = []
        for i in range(18):
            r = Random(f"{key}/{i}")
            s = Learner(
                profile.uniform(0.42, 0.91),
                profile.randint(1, 3),
                profile.uniform(0.35, 0.91),
                profile.random(),
                profile.random(),
                [tuple(r.random() for _ in range(4)) for _ in range(COUNT)],
                Random(f"{key}/choice/{i}"),
            )
            s.remaining = profile.randint(1, 3)
            self.students.append(s)

    @property
    def done(self):
        return self.time >= LIMIT or all(s.status != "Пишет" for s in self.students)

    def log(self, i, msg):
        self.events.insert(0, (self.time, i, msg))

    def geometry(self, i):
        x, y = position(self.time)
        u, v = SEATS[i]
        return hypot(u - x, v - y), atan2(v - y, u - x)

    def visible(self, i):
        d, a = self.geometry(i)
        return d <= RADIUS and abs(wrap(a - self.angle)) <= HALF

    def focus(self):
        active = [i for i, s in enumerate(self.students) if s.status == "Пишет"]
        dist = {i: self.geometry(i)[0] for i in active}
        pool = [i for i in active if dist[i] <= RADIUS] or [min(active, key=dist.get)]
        prob = lambda i: forecast_probability(self.hits_by[i], self.checks[i])
        if not self.policy.variant & 2:
            prob = lambda i: 0.5
        state = (self.time // 80, max(map(prob, pool)) > 0.55, len(pool) > 4)
        self.learn_teacher(max(self.policy.teacher.get(state, [0] * 3)))
        self.teacher_state = state
        self.reward = self.block = 0
        self.strategy = (
            choose(
                self.policy.teacher.get(state, [0] * 3), range(3), self.rng, self.teacher_eps
            )
            if self.policy.mode in ("C", "D") and (self.train or state in self.policy.teacher)
            else 0
        )
        criterion = (prob, lambda i: -self.last[i], lambda i: -self.checks[i])[
            self.strategy
        ]
        self.target = max(pool, key=lambda i: (criterion(i), -self.last[i], -dist[i]))

    def learn_teacher(self, future):
        if self.train and self.policy.mode in ("C", "D") and self.block:
            update(
                self.policy.teacher,
                self.teacher_state,
                self.strategy,
                self.reward,
                future,
                3,
                0.12,
                0.9**self.block,
            )

    def learn(self, i, s, future):
        if self.train and self.policy.mode in ("B", "D") and s.state is not None:
            update(
                self.policy.tables[i],
                s.state,
                int(s.used_phone),
                s.score - s.before,
                future,
                2,
                0.18,
                1,
            )

    def decide(self, i, s):
        if self.time >= LIMIT:
            return
        q = s.answered
        difficulty = self.hard[q]
        signal = int(s.near) if self.time - s.seen <= 5 else 2
        if not self.policy.variant & 1:
            signal = 2
        state = (difficulty, signal, s.warned, self.time >= 180)
        table = self.policy.tables[i]
        self.learn(i, s, max(table.get(state, [0, 0])))
        s.state = state
        s.before = s.score
        values = table.get(state, [0, 0])
        if values[0] == values[1]:
            s.used_phone = s.rng.random() < self.student_eps / 2 + (1 - self.student_eps) * (
                0.035 + 0.09 * s.risk
            )
        else:
            s.used_phone = bool(choose(values, range(2), s.rng, self.student_eps))
        if s.used_phone:
            s.phase = "Телефон"
            s.attempts += 1
            s.remaining = 3 + int(s.nerves > 0.7 and s.warned)
        else:
            s.phase = "Отвечает"
            s.remaining = 1 + int(difficulty and s.speed > 1)

    def advance(self, i, s):
        s.remaining -= 1
        if s.remaining:
            return
        q = s.answered
        roll, look, error, delay = s.draws[q]
        if s.phase == "Читает":
            s.phase = "Думает"
            s.remaining = (
                s.speed + int(self.hard[q]) + int(delay < 0.25 * self.time / LIMIT)
            )
        elif s.phase == "Думает":
            if look < s.attention * (1 - 0.5 * s.risk):
                s.phase = "Смотрит"
                s.remaining = 1
            else:
                self.decide(i, s)
        elif s.phase == "Смотрит":
            s.seen = self.time
            s.near = self.visible(i) != (error < 0.3 * (1 - s.attention))
            self.decide(i, s)
        else:
            before = s.score
            if s.used_phone:
                self.misses += 1
                s.score += 1
            else:
                chance = max(
                    0.25,
                    s.skill
                    - 0.20 * self.hard[q]
                    - 0.08 * self.time / LIMIT
                    - 0.1 * s.warned * s.nerves,
                )
                s.score += int(roll < chance)
            s.answered += 1
            s.answers.append((q + 1, s.phase, s.score - before))
            if s.answered == COUNT:
                s.phase = s.status = "Завершил"
                self.log(i, s.status)
            else:
                s.phase = "Читает"
                s.remaining = 1

    def step(self):
        if self.done:
            return
        if self.block in (0, 3):
            self.focus()
        self.time += 1
        turn = wrap(self.geometry(self.target)[1] - self.angle)
        self.angle += max(-0.85, min(0.85, turn))
        visible = [
            i
            for i, s in enumerate(self.students)
            if s.status == "Пишет" and self.visible(i)
        ]
        checked = min(
            visible,
            key=lambda i: abs(wrap(self.geometry(i)[1] - self.angle)),
            default=None,
        )
        if checked is not None:
            self.repeats += int(checked == self.checked)
            observed = self.students[checked].phase == "Телефон"
            prediction = forecast_probability(
                self.hits_by[checked], self.checks[checked]
            ) > 0.5 and bool(self.policy.variant & 2)
            self.correct += int(observed == prediction)
            self.random_rate += sum(
                self.students[j].phase == "Телефон" for j in visible
            ) / len(visible)
        self.checked = checked
        if checked is not None:
            self.checks[checked] += 1
            self.last[checked] = self.time
        old = self.hits, self.misses
        for i, s in enumerate(self.students):
            if s.status != "Пишет":
                continue
            if i == checked and s.phase == "Телефон":
                s.answers.append(
                    (
                        s.answered + 1,
                        "Удалён" if s.warned else "Замечание",
                        -s.score if s.warned else 0,
                    )
                )
                self.hits += 1
                self.hits_by[i] += 1
                if s.warned:
                    s.phase = s.status = "Удалён"
                    s.score = 0
                else:
                    s.warned = True
                    s.phase = "Читает"
                    s.remaining = 2
                self.log(i, "Предупреждение" if s.status == "Пишет" else s.status)
            else:
                self.advance(i, s)
            if s.status != "Пишет" or self.time == LIMIT:
                self.learn(i, s, 0)
                if s.status == "Пишет":
                    s.phase = s.status = "Время вышло"
        self.discounted += 0.9 ** (self.time - 1) * (
            self.hits - old[0] - 0.05 * (self.misses - old[1])
        )
        self.reward += 0.9**self.block * (
            self.hits - old[0] - 0.05 * (self.misses - old[1])
        )
        self.block += 1
        if self.done:
            self.learn_teacher(0)
            if self.train and self.policy.mode != "A":
                self.policy.episodes += 1

    def run(self):
        while not self.done:
            self.step()
        return self.metrics()

    def metrics(self):
        return (
            sum(s.score for s in self.students) / 18,
            sum(s.attempts for s in self.students),
            self.hits,
            self.misses,
            sum(s.status == "Удалён" for s in self.students),
        )
