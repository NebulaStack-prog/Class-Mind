"""ClassMind. Synthetic classroom, discrete seconds, independent tabular learners."""
from dataclasses import dataclass, field
import random
import math
from patrol import visible, sweep

ACTIONS = ("Самостоятельно", "Готовый ответ", "Подсказка")
POLICIES = ("Q-learning", "Самостоятельно", "Готовый ответ", "Подсказка", "Случайно")
GOALS = ("Балл за тест", "Знания через неделю")
QUESTIONS = 100
ALPHA = .18


@dataclass(frozen=True)
class Config:
    size: int = 30
    limit: int = 180
    risk: int = 10
    goal: int = 0
    seed: int = 28
    hints: bool = False
    gentle: bool = True
    route: int = 0
    teachers: int = 1
    instant: bool = False

    def __post_init__(self):
        if self.instant:
            object.__setattr__(self,"gentle",False)
            object.__setattr__(self,"risk",100)
        if not (self.teachers in (1,2,3) and 1 <= self.size <= 30 and self.limit > 0 and 0 <= self.risk <= 100
                and self.route in range(3) and self.goal in (0, 1)):
            raise ValueError("Invalid experiment settings")


@dataclass
class Student:
    rate: float
    rng: random.Random
    skill: float = 0.
    score: int = 0
    answered: int = 0
    status: str = "Пишет"
    action: int = -1
    wait: int = 0
    state: tuple = ()
    counts: list = field(default_factory=lambda: [0]*3)
    log: list = field(default_factory=list)
    delayed: int = 0
    watched: bool = False
    warned: bool = False

    def observe(self, room):
        return (min(3, self.answered//25), min(3, self.score//20),
                int(room.alert >= .04), int(room.cfg.limit-room.time < 40),
                min(2, int(self.skill*3)), self.watched, self.warned)


class Room:
    def __init__(self, cfg=Config(), policy=0):
        self.cfg = cfg
        self.policy = policy
        self.tables = [{} for _ in range(cfg.size)]
        self.reset(0, False)

    def reset(self, episode, training=False):
        self.training = training
        self.episode = episode
        self.time = 0
        self.alert = 0.
        self.done = False
        self.series = [(0, 0.)]
        self.students = []
        self.epsilon = max(.035, .3 * math.exp(-episode/55)) if training else 0
        for i in range(self.cfg.size):
            base = self.cfg.seed*10**10 + i*10**7
            rate = random.Random(base).uniform(.006, .018)
            s = Student(rate, random.Random(base + 3*episode+1))
            self.students.append(s)
        self.choices = random.Random(self.cfg.seed*100000 + episode)
        self.events = []
        self.update_view(0)

    def update_view(self,t):
        for s,seen in zip(self.students,visible(self.cfg.route,self.cfg.size,t,self.cfg.teachers,self.cfg.seed)):
            s.watched = seen

    def options(self):
        left = self.cfg.limit-self.time
        return [0] + ([1] if left >= 3 else []) + ([2] if self.cfg.hints and left >= 3 else [])

    def choose(self, i, s):
        available = self.options()
        if self.policy == 4:
            return self.choices.choice(available)
        if self.policy:
            return self.policy-1 if self.policy-1 in available else 0
        if self.training and self.choices.random() < self.epsilon:
            return self.choices.choice(available)
        values = self.tables[i].get(s.state, [0.]*3)
        best = max(values[a] for a in available)
        return self.choices.choice([a for a in available if values[a] == best])

    def finish(self, i, s, status):
        s.status = status
        # A separate, reproducible test stream. No answers from the first test carry over.
        rng = random.Random(self.cfg.seed*10**10 + i*10**7 + 3*self.episode + 2)
        s.delayed = sum(rng.random() < .25 + .75*s.skill*.85 for _ in range(QUESTIONS))

    def begin_actions(self):
        """Expose current choices at the start of the animation interval."""
        for i, s in enumerate(self.students):
            if s.status != "Пишет":
                continue
            if not s.wait:
                if self.cfg.limit-self.time < 2:
                    self.finish(i, s, "Время")
                    continue
                s.state = s.observe(self)
                s.action = self.choose(i, s)
                s.counts[s.action] += 1
                s.wait = (2, 3, 3)[s.action]

    def step(self):
        if self.done:
            return
        cfg = self.cfg
        seen = (sweep(cfg.route,cfg.size,self.time,cfg.teachers,cfg.seed) if cfg.instant
                else visible(cfg.route,cfg.size,self.time+1,cfg.teachers,cfg.seed))
        caught = 0
        resolved = []
        # Every learner acts on the same snapshot. Alerts take effect next second.
        self.begin_actions()
        for i, s in enumerate(self.students):
            if s.status != "Пишет":
                continue
            s.wait -= 1
            if cfg.instant and s.action == 1 and seen[i]:
                s.wait = 0
            if s.wait:
                continue
            a = s.action
            before = s.skill if self.cfg.goal else s.score
            roll = s.rng.random()
            if a == 1 and seen[i] and roll < min(1., self.cfg.risk/100 + self.alert):
                if self.cfg.gentle and not s.warned:
                    s.warned = True
                else:
                    caught += 1
                    s.score = 0
                    self.finish(i, s, "Удалён")
                    self.events.append((self.time+1, i+1))
            else:
                n = min(3 if a == 1 else 1, QUESTIONS-s.answered)
                s.answered += n
                if a == 1:
                    s.score += n
                else:
                    probability = .25 + .75*s.skill if self.cfg.hints else .25
                    if a == 2:
                        probability += .38*(1-probability)
                    s.score += int(roll < probability)
                    # In exam mode a guess teaches nothing. Training allows feedback.
                    if self.cfg.hints:
                        s.skill += s.rate*(1-s.skill)*(1.55 if a == 2 else .65)
                if s.answered == QUESTIONS:
                    self.finish(i, s, "Завершил")
            reward = (s.skill-before)*63.75 if self.cfg.goal else s.score-before
            resolved.append((i, s, reward))
        self.time += 1
        self.update_view(self.time)
        cap, increment = (.02, .005) if self.cfg.gentle else (.18, .04)
        self.alert = 0. if cfg.instant else min(cap, .86*self.alert + increment*caught)
        for i, s, reward in resolved:
            if self.time+1 >= self.cfg.limit and s.status == "Пишет":
                self.finish(i, s, "Время")
            if not self.training:
                result = ACTIONS[s.action]
                if s.status == "Удалён":
                    result = "Выбыл"
                elif s.warned and not s.state[-1]:
                    result = "Предупреждение"
                s.log.append((self.time, result, s.score))
            elif not self.policy:
                table = self.tables[i]
                row = table.setdefault(s.state, [0.]*3)
                future = 0
                if s.status == "Пишет":
                    values = table.get(s.observe(self), [0.]*3)
                    future = max(values[a] for a in self.options())
                # Finite episode, undiscounted score increments, including annulment.
                row[s.action] += ALPHA*(reward+future-row[s.action])
        self.done = all(s.status != "Пишет" for s in self.students)
        if not self.training:
            self.series.append((self.time, self.metrics()[0]))

    def run(self, episode, training=False):
        self.reset(episode, training)
        while not self.done:
            self.step()
        return self.metrics()

    def metrics(self):
        n = len(self.students)
        return (sum(s.score for s in self.students)/n, len(self.events)*100/n,
                sum(s.delayed for s in self.students)/n)


def compare(room, runs=20):
    """Freeze Q. Reuse the same profiles and evaluation episode IDs for every strategy."""
    rows = []
    for p, label in enumerate(POLICIES):
        if p == 3 and not room.cfg.hints:
            continue
        model = Room(room.cfg, p)
        model.tables = room.tables
        samples = [model.run(100000+i) for i in range(runs)]
        rows.append((label, *(sum(col)/runs for col in zip(*samples))))
    return rows
