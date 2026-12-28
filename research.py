"""Paired ClassMind experiments. The default protocol reproduces research.csv."""

import argparse
import csv
from functools import partial
from pathlib import Path
from random import Random
from statistics import mean

from model import EVAL, MISS_COST, Room, average, discounted_return

SEEDS = range(1000, 1030)
TRAIN, TEST = 300, 20
FIELDS = ["reward", "discounted", "hits", "missed", "phone_pct", "removed_pct", "score"]
POLICIES = ("D", "E", "fixed_on_D")
HEADER = ["seed", "train", "test", "policy", *FIELDS]


def evaluate(room: Room, runs: int = TEST, *, check_cancel=None) -> tuple:
    trials = []
    for i in range(runs):
        if check_cancel:
            check_cancel()
        m = room.run(EVAL + i)
        discounted = discounted_return(r for _, _, r in room.history)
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


def train_pair(d, e, start, stop, progress=None, *, check_cancel=None):
    """Continue both histories with matched episode numbers."""
    for i in range(start, stop):
        if check_cancel:
            check_cancel()
        d.run(i, True)
        e.run(i, True)
        if progress and ((i + 1) % 10 == 0 or i + 1 == stop):
            progress(i + 1)


def checkpoints(
    seed,
    steps,
    runs=TEST,
    cost=MISS_COST,
    progress=None,
    *,
    capture=None,
    check_cancel=None,
):
    """Keep training D and E. Use separate rooms for all read-only tests."""
    steps = tuple(steps)
    if (
        not steps
        or steps != tuple(sorted(set(steps)))
        or steps[0] < 0
        or steps[-1] > 90000
        or not 1 <= runs <= 90000
    ):
        raise ValueError(
            "Expected increasing checkpoints in 0..90000 and 1..90000 tests"
        )
    d, e = (Room(mode, seed, miss_cost=cost) for mode in (3, 4))
    done = 0
    results = {}
    for step in steps:
        train_pair(d, e, done, step, progress, check_cancel=check_cancel)
        done = step
        results[step] = {}
        for name, mode, memory in zip(
            POLICIES, (3, 4, 4), (d.memory, e.memory, d.memory)
        ):
            room = Room(mode, seed, memory, miss_cost=cost)
            results[step][name] = dict(
                zip(FIELDS, evaluate(room, runs, check_cancel=check_cancel))
            )
    if capture is not None:
        capture(d.memory, e.memory)
    return results


def paired(seed, train=TRAIN, runs=TEST, cost=MISS_COST, progress=None):
    return checkpoints(seed, (train,), runs, cost, progress)[train]


def interval(values):
    if not values:
        raise ValueError("Empty sample")
    rng = Random(1701)
    samples = sorted(
        sum(rng.choices(values, k=len(values))) / len(values) for _ in range(10000)
    )
    return samples[249], samples[9749]


def contrast(pairs, base="E", field="reward", target="D"):
    delta = [p[target][field] - p[base][field] for p in pairs]
    return (
        mean(delta),
        interval(delta) if len(delta) > 1 else None,
        sum(x > 1e-10 for x in delta),
    )


def report(pairs):
    for name in POLICIES:
        print(name, {k: round(mean(p[name][k] for p in pairs), 4) for k in FIELDS})
    for base in POLICIES[1:]:
        diff, bounds, wins = contrast(pairs, base)
        ci = "n/a" if bounds is None else f"[{bounds[0]:.4f}, {bounds[1]:.4f}]"
        print(
            f"D - {base}: {diff:+.4f}, 95% paired bootstrap {ci}, wins {wins}/{len(pairs)}"
        )


def save(path, records, runs, cost):
    # Keep the original file format byte-for-byte for the historical protocol.
    extra = [] if cost == MISS_COST else ["miss_cost"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(HEADER + extra)
        for seed, series in records:
            for train, pair in series.items():
                for name in POLICIES:
                    row = [seed, train, runs, name, *(pair[name][k] for k in FIELDS)]
                    writer.writerow(row + ([cost] if extra else []))


def main():
    # Multiprocessing is only used by the desktop CLI, never by Pyodide.
    from concurrent.futures import ProcessPoolExecutor

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--seed", type=int, default=SEEDS.start)
    parser.add_argument("--seeds", type=int, default=len(SEEDS))
    parser.add_argument(
        "--episodes",
        type=int,
        default=[TRAIN],
        nargs="+",
        help="Increasing checkpoints, e.g. 0 25 100 300",
    )
    parser.add_argument("--runs", type=int, default=TEST)
    parser.add_argument("--cost", type=float, default=MISS_COST)
    parser.add_argument("--out", type=Path, default=Path("replication.csv"))
    args = parser.parse_args()
    if not (
        1 <= args.seeds <= 1000
        and 1 <= args.runs <= 90000
        and 0 <= args.cost <= 1
        and 0 <= args.seed <= 10**9
        and args.episodes == sorted(set(args.episodes))
        and 0 <= args.episodes[0] <= args.episodes[-1] <= 90000
    ):
        parser.error(
            "Use 1..1000 seeds, seed 0..1e9, cost 0..1, increasing checkpoints "
            "in 0..90000 and 1..90000 tests"
        )
    seeds = range(args.seed, args.seed + args.seeds)
    run = partial(checkpoints, steps=args.episodes, runs=args.runs, cost=args.cost)
    records = []
    with ProcessPoolExecutor(args.workers) as pool:
        for seed, series in zip(seeds, pool.map(run, seeds)):
            records.append((seed, series))
            print(f"{len(records)}/{args.seeds}  seed {seed}", flush=True)
    save(args.out, records, args.runs, args.cost)
    for step in args.episodes:
        print(f"Train {step}  Test {args.runs}  Cost {args.cost}")
        report([series[step] for _, series in records])


if __name__ == "__main__":
    main()
