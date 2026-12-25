"""ClassMind 0.5. Independent tabular agents in a synthetic classroom."""

from dataclasses import dataclass, field
import math
import random

SIZE, QUESTIONS = 18, 100
MODES = (
    "A · Оба по правилам",
    "B · Учатся ученики",
    "C · Учится учитель",
    "D · Учатся обе стороны",
)
ACTIONS = ("Самостоятельно", "Телефон")
EVAL = 100000


def choose(q, allowed, rng, epsilon):
    if epsilon and rng.random() < epsilon:
        return rng.choice(allowed)
    best = max(q[i] for i in allowed)
    return rng.choice([i for i in allowed if q[i] == best])


def update(table, state, action, reward, future, width, alpha, gamma):
    row = table.setdefault(state, [0.0] * width)
    row[action] += alpha * (reward + gamma * future - row[action])


@dataclass
class Student:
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
    # Empirical forecasts use only inspected actions, grouped by pupil and warning.
    counts: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Prediction:
    target: int
    probability: float
    context: tuple
    state: tuple


class Room:
    def __init__(self, mode=3, seed=28, memory=None):
        if mode not in range(4):
            raise ValueError("Unknown mode")
        self.mode, self.seed = mode, seed
        self.memory = memory if memory is not None else Memory()
        self.reset(90000)

    def reset(self, episode, training=False):
        self.training = training
        self.eps = max(0.05, 0.32 * math.exp(-episode / 75)) if training else 0
        self.students = [Student() for _ in range(SIZE)]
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
        self.prediction = self.predict()

    def predict(self):
        # No access to current actions or pupil Q values. Choose before responses.
        if self.mode & 2:
            q = self.memory.teacher.get(self.last, [0.0] * SIZE)
            i = choose(q, self.active, self.observer, self.eps)
        else:
            i = self.observer.choice(self.active)
        context = (i, self.students[i].warned)
        return Prediction(i, self.forecast(i), context, self.last)

    def forecast(self, i):
        if not self.mode & 2:
            return 0.25
        context = (i, self.students[i].warned)
        hits, checks = self.memory.counts.get(context, (0, 0))
        return (hits + 1) / (checks + 2)

    def respond(self, i, state):
        if not self.mode & 1:
            # Fixed stochastic baseline. Each pair has different synthetic profiles.
            return int(self.rng[i].random() < (0.10, 0.25, 0.40)[i % 3])
        q = self.memory.pupils[i].get(state, (0.0, 0.0))
        return choose(q, (0, 1), self.rng[i], self.eps)

    def step(self):
        if self.done:
            return
        pred = self.prediction
        states = {
            i: self.students[i].state(self.time, self.last[0] == i) for i in self.active
        }
        # Audit all forecasts before acting. Unchecked labels never update memory.
        forecasts = {i: self.forecast(i) > 0.5 for i in self.active}
        actions = {i: self.respond(i, states[i]) for i in self.active}
        self.audit_correct += sum(forecasts[i] == bool(actions[i]) for i in self.active)
        rolls = [self.guesses.random() for _ in range(SIZE)]
        self.time += 1
        target = pred.target
        hit = actions[target]
        phones = sum(actions.values())
        self.hits += hit
        self.expected += phones / len(self.active)
        self.correct += int((pred.probability > 0.5) == bool(hit))
        self.majority_correct += 1 - hit
        self.brier += (pred.probability - hit) ** 2
        self.attempts += phones
        # The simulator computes this scalar after the step. No identities of misses.
        reward = hit - 0.05 * (phones - hit)
        self.reward += reward
        if not self.training:
            self.history.append((pred, hit, reward))
        survivors = []
        for i in self.active:
            s = self.students[i]
            before = s.score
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
                s.score += int(s.action or rolls[i] < 0.25)
                outcome = ACTIONS[s.action]
            if s.status != "Удалён":
                if self.time == QUESTIONS:
                    s.status = "Завершил"
                else:
                    survivors.append(i)
            if not self.training:
                s.log.append((self.time, outcome, s.score))
            elif self.mode & 1:
                table = self.memory.pupils[i]
                future = (
                    max(table.get(s.state(self.time, i == target), (0.0, 0.0)))
                    if s.status == "Пишет"
                    else 0.0
                )
                update(
                    table, states[i], s.action, s.score - before, future, 2, 0.18, 1.0
                )
        self.last = (target, bool(hit))
        self.active = survivors
        self.done = not survivors
        if self.training and self.mode & 2:
            counts = self.memory.counts.setdefault(pred.context, [0, 0])
            counts[0] += hit
            counts[1] += 1
            table = self.memory.teacher
            next_q = table.get(self.last, [0.0] * SIZE)
            future = max((next_q[i] for i in survivors), default=0.0)
            update(table, pred.state, target, reward, future, SIZE, 0.12, 0.9)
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
        )

    def run(self, episode, training=False):
        self.reset(episode, training)
        while not self.done:
            self.step()
        return self.metrics()


def average(samples):
    return tuple(sum(col) / len(col) for col in zip(*samples))


class Study:
    def __init__(self, seed=28):
        self.seed = seed
        self.rooms = [Room(mode, seed) for mode in range(4)]
        self.episodes = 0
        self.curves = [[] for _ in MODES]

    def train(self, steps):
        for _ in range(steps):
            for i, room in enumerate(self.rooms):
                self.curves[i].append(room.run(self.episodes, True))
            self.episodes += 1

    def demo(self, mode):
        return Room(mode, self.seed, self.rooms[mode].memory)

    def evaluate(self, runs=20):
        results = []
        for mode in range(4):
            room = self.demo(mode)
            results.append(average([room.run(EVAL + i) for i in range(runs)]))
        return results
