"""Matched training, evaluation and summaries for the spatial classroom."""

from dataclasses import replace
from model import average, MISS_COST
FIELDS = ["reward", "discounted", "hits", "missed", "phone_pct", "removed_pct", "score"]

MEASURES = [*FIELDS, "attempts"]
from spatial import Room, Policy


def summary(room):
    score, attempts, hits, missed, out = room.metrics()
    checks = sum(room.checks)
    answers = sum(s.answered for s in room.students)
    return (
        score,
        100 * out / 18,
        100 * hits / max(1, checks),
        100 * room.random_rate / max(1, checks),
        100 * room.correct / max(1, checks),
        100 * (checks - hits) / max(1, checks),
        attempts,
        hits - MISS_COST * missed,
        100 * missed / max(1, answers),
        hits,
        missed,
        room.discounted,
        100 * room.repeats / max(1, checks),
        sum(n > 0 for n in room.checks),
    )


class Study:
    def __init__(self, seed=28, variant=3):
        self.seed, self.variant = seed, variant
        self.rooms = [Policy(mode, variant) for mode in "ABCD"]
        self.episodes = 0
        self.checkpoints = []

    def demo(self, mode):
        return Room(self.rooms[mode], self.seed)

    def train_cycle(self):
        for i, p in enumerate(self.rooms[1:], 1):
            r = Room(p, self.seed, self.episodes, True)
            r.run()
            if i + 1 < len(self.rooms):
                yield
        self.episodes += 1

    def test_samples(self, n):
        for trial in range(1, n + 1):
            for i, p in enumerate(self.rooms):
                r = Room(p, self.seed, trial)
                r.run()
                yield i, summary(r)


def conditions(d, b):
    return {"D": d, "B": b, "fixed_on_D": replace(d, mode="B")}


def series(
    seed, episodes, tests, notify=lambda n: None, cancel=lambda: None, preview=False
):
    d, b = Policy("D"), Policy("B")
    result = {}
    for n in range(episodes + 1):
        notify(n)
        if not preview and n in (0, episodes):
            result[n] = {}
            for name, p in conditions(d, b).items():
                samples = []
                for trial in range(1, tests + 1):
                    cancel()
                    r = Room(p, seed, trial)
                    r.run()
                    stats = summary(r)
                    samples.append(tuple(stats[j] for j in (7, 11, 9, 10, 8, 1, 0, 6)))
                result[n][name] = dict(zip(MEASURES, average(samples)))
        if n < episodes:
            for p in (d, b):
                cancel()
                Room(p, seed, n, True).run()
    return result, (d, b)


def export_csv(path, records, runs, cost):
    import csv

    with open(path, "w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, delimiter=";")
        writer.writerow(["seed", "train", "test", "policy", *MEASURES])
        for seed, points in records:
            for n, pair in points.items():
                for mode, row in pair.items():
                    writer.writerow([seed, n, runs, mode, *(row[k] for k in MEASURES)])


def load_example(path, plan):
    import csv

    rows = {}
    with open(path, encoding="utf-8-sig", newline="") as src:
        for record in csv.DictReader(src, delimiter=";"):
            if int(record["test"]) != plan.tests:
                raise ValueError("Неверное число тестов")
            # Existing spatial archives used E for the same fixed teacher as B.
            mode = "B" if record["policy"] == "E" else record["policy"]
            rows[int(record["seed"]), int(record["train"]), mode] = {
                k: float(record[k]) for k in MEASURES
            }
    return [
        (
            s,
            {
                n: {mode: rows[s, n, mode] for mode in ("D", "B", "fixed_on_D")}
                for n in (0, plan.episodes)
            },
        )
        for s in range(plan.seed, plan.seed + plan.pairs)
    ]
