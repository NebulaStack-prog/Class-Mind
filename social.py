"""Paired social-memory experiment. One episode is ten tests in fixed pairs."""

import csv
import math
from dataclasses import dataclass
from random import Random
from statistics import mean, stdev
from spatial import Room, Policy
from model import update

ROUNDS, SIZE = 10, 18
ALPHA, GAMMA = 0.12, 0.95
METRICS = ("mutual_pct", "help_pct", "one_way_pct", "mean_score", "repeat_pct")


@dataclass(frozen=True)
class Plan:
    seed: int = 28
    series: int = 5
    train: int = 500
    tests: int = 20


@dataclass(frozen=True)
class Decision:
    state: tuple
    values: tuple
    help: int
    score: int


@dataclass
class Result:
    seed: int
    trials: list
    tables: list
    skills: list

    def replay(self, trial):
        pairs, draws = schedule(self.seed, self.skills, trial, False)
        return pairs, [
            episode(self.tables[m], self.skills, pairs, draws, m, False, record=True)[1]
            for m in (0, 1)
        ]

    def metrics(self, mode):
        return tuple(map(mean, zip(*(test[mode] for test in self.trials))))


def schedule(seed, skills, trial, training):
    rng = Random(f"pairs/{seed}/{int(training)}/{trial}")
    order = list(range(SIZE))
    rng.shuffle(order)
    pairs = list(zip(order[::2], order[1::2]))
    # Fixed number of draws, shared across both treatments regardless of actions.
    draws = [
        [
            (
                sum(rng.random() < skill for _ in range(42)),
                rng.random(),
                rng.randrange(2),
            )
            for skill in skills
        ]
        for _ in range(ROUNDS)
    ]
    return pairs, draws


def score(base, action, partner):
    return base + 2 * (1 - action) + 6 * partner


def episode(tables, skills, pairs, draws, memory, training, epsilon=0, record=False):
    received = returned = other = 0
    previous = [-1] * SIZE
    trace = []
    mutual = helps = total = repeated = one_way = 0
    last = set()
    for t, noise in enumerate(draws):
        actions = []
        states = []
        values = []
        for i, (base, explore, coin) in enumerate(noise):
            state = (t, previous[i] if memory else -1)
            states.append(state)
            # Same initial return for both choices, based on solo preparation.
            initial = (42 * skills[i] + 2) * (1 - GAMMA ** (ROUNDS - t)) / (1 - GAMMA)
            q = tables[i].get(state, (initial, initial))
            if training and state not in tables[i]:
                tables[i][state] = list(q)
            values.append(tuple(q))
            actions.append(
                coin if explore < epsilon or q[0] == q[1] else int(q[1] > q[0])
            )
        # Resolve all choices simultaneously. No access to a partner's current move.
        if t and not training:
            for prior, action in zip(previous, actions):
                if prior:
                    received += 1
                    returned += action
                else:
                    other += action
        now = set()
        for a, b in pairs:
            previous[a], previous[b] = actions[b], actions[a]
            if actions[a] and actions[b]:
                now.add(a)
            one_way += actions[a] != actions[b]
        repeated += len(last & now)
        last = now
        mutual += len(now)
        helps += sum(actions)
        decisions = []
        for i, action in enumerate(actions):
            reward = score(noise[i][0], action, previous[i])
            total += reward
            if record:
                decisions.append(Decision(states[i], values[i], action, reward))
            if training:
                future = 0
                if t + 1 < ROUNDS:
                    nxt = (t + 1, previous[i] if memory else -1)
                    prior = (
                        (42 * skills[i] + 2)
                        * (1 - GAMMA ** (ROUNDS - t - 1))
                        / (1 - GAMMA)
                    )
                    future = max(tables[i].get(nxt, (prior, prior)))
                update(tables[i], states[i], action, reward, future, 2, ALPHA, GAMMA)
        if record:
            trace.append(decisions)
    n = ROUNDS * len(pairs)
    return (
        100 * mutual / n,
        100 * helps / (2 * n),
        100 * one_way / n,
        total / (2 * n),
        100 * repeated / (n - len(pairs)),
        received,
        returned,
        other,
    ), trace


def run_seed(plan, seed, progress=lambda n: None):
    skills = [s.skill for s in Room(Policy("A"), seed).students]
    tables = [[{} for _ in skills] for _ in range(2)]
    trials = []
    for n in range(plan.train + plan.tests):
        training = n < plan.train
        trial = n if training else n - plan.train
        pairs, draws = schedule(seed, skills, trial, training)
        epsilon = max(0.05, 0.35 * math.exp(-n / 150)) if training else 0
        outputs = [
            episode(tables[m], skills, pairs, draws, m, training, epsilon)
            for m in (0, 1)
        ]
        if not training:
            trials.append(tuple(x[0] for x in outputs))

        progress(n + 1)
    return Result(seed, trials, tables, skills)


def compare(results):
    rows = []
    pairs = [(r.metrics(0), r.metrics(1)) for r in results]
    for i in range(len(METRICS)):
        a, b = zip(*((a[i], b[i]) for a, b in pairs))
        d = [y - x for x, y in zip(a, b)]
        rows.append(
            (
                mean(a),
                mean(b),
                mean(d),
                stdev(d) / math.sqrt(len(d)) if len(d) > 1 else None,
            )
        )
    for flag in [True, False]:
        deltas = []
        for pair in pairs:
            denom = [m[5] if flag else SIZE * (ROUNDS - 1) - m[5] for m in pair]
            if min(denom) > 0:
                deltas.append(
                    tuple(100 * m[6 if flag else 7] / n for m, n in zip(pair, denom))
                )
        if not deltas:
            rows.append((None,) * 4)
            continue
        a, b = zip(*deltas)
        delta = [y - x for x, y in deltas]
        rows.append(
            (
                mean(a),
                mean(b),
                mean(delta),
                stdev(delta) / math.sqrt(len(delta)) if len(delta) > 1 else None,
            )
        )
    return rows


def save(path, plan, results):
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(
            [
                "seed",
                "train",
                "test",
                "mode",
                *METRICS,
                "received",
                "returned",
                "help_after_no",
            ]
        )
        for r in results:
            for j, test in enumerate(r.trials, 1):
                for mode, row in zip("AB", test):
                    writer.writerow([r.seed, plan.train, j, mode, *row])


def response_gap(result, mode):
    values = result.metrics(mode)
    received, returned, other = values[5:]
    possible = SIZE * (ROUNDS - 1)
    if received == 0 or received == possible:
        return None
    return 100 * (returned / received - other / (possible - received))


def contrast(results):
    diffs = []
    for result in results:
        a, b = [response_gap(result, m) for m in (0, 1)]
        if a is not None and b is not None:
            diffs.append(b - a)
    return (
        len(diffs),
        mean(diffs) if diffs else None,
        stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else None,
    )
