"""Fixed protocol for ClassMind 0.7. No Qt or third-party dependencies."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from random import Random
from statistics import mean
from model import EVAL, TEACHER_GAMMA, Room, average

SEEDS = range(1000, 1030)
TRAIN, TEST = 300, 20
FIELDS = "reward discounted hits missed phone_pct removed_pct score".split()


def evaluate(room, runs=TEST):
    trials = []
    for i in range(runs):
        m = room.run(EVAL + i)
        discounted = sum(
            TEACHER_GAMMA**t * r for t, (_, _, r) in enumerate(room.history)
        )
        trials.append(
            (
                room.reward,
                discounted,
                room.hits,
                room.attempts - room.hits,
                m[8],
                m[1],
                m[0],
            )
        )
    return average(trials)


def paired(seed, train=TRAIN, runs=TEST):
    d, e = Room(3, seed), Room(4, seed)
    for i in range(train):
        d.run(i, True)
        e.run(i, True)
    # Share the frozen pupils AND forecast counts. Only the selection policy changes.
    fixed_on_d = Room(4, seed, memory=d.memory)
    return {
        name: dict(zip(FIELDS, evaluate(room, runs)))
        for name, room in [("D", d), ("E", e), ("fixed_on_D", fixed_on_d)]
    }


def interval(values):
    rng = Random(1701)
    samples = sorted(
        sum(rng.choices(values, k=len(values))) / len(values) for _ in range(10000)
    )
    return samples[249], samples[9749]


def report(pairs):
    for name in ("D", "E", "fixed_on_D"):
        print(name, {k: round(mean(p[name][k] for p in pairs), 4) for k in FIELDS})
    for base in ("E", "fixed_on_D"):
        delta = [p["D"]["reward"] - p[base]["reward"] for p in pairs]
        low, high = interval(delta)
        print(
            f"D - {base}: {mean(delta):+.4f}, 95% paired bootstrap [{low:.4f}, {high:.4f}], wins {sum(x>0 for x in delta)}/{len(delta)}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--out", default="replication.csv")
    args = parser.parse_args()
    with ProcessPoolExecutor(args.workers) as pool:
        pairs = list(pool.map(paired, SEEDS))
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["seed", "train", "test", "policy", *FIELDS])
        for seed, pair in zip(SEEDS, pairs):
            for name, data in pair.items():
                writer.writerow([seed, TRAIN, TEST, name, *data.values()])
    report(pairs)


if __name__ == "__main__":
    main()
