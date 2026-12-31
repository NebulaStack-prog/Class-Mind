"""Fixed protocol. Print paired estimates and save one row per held-out test."""
import csv
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor
from statistics import mean, stdev
from pathlib import Path

from spatial import Room
from spatial_study import Study, summary

SEEDS = range(100, 116)
TRIALS = range(10001, 10021)
EPISODES = 150
FIELDS = ("missed", "score", "removed_pct", "attempts", "detections")


def run_seed(seed):
    study = Study(seed)
    for _ in range(EPISODES):
        list(study.train_cycle())
    fixed = replace(study.rooms[3], mode="B")
    rows = []
    for trial in TRIALS:
        for policy in [*study.rooms, fixed]:
            room = Room(policy, seed, trial)
            room.run()
            values = summary(room)
            mode = "fixed_on_D" if policy is fixed else policy.mode
            rows.append((seed, trial, mode, *(values[i] for i in (10, 0, 1, 6, 9))))
    return rows


def report(rows):
    for j, field in enumerate(FIELDS, 3):
        groups = {m: [mean(row[j] for row in rows if row[0] == seed and row[2] == m)
                      for seed in SEEDS] for m in (*"ABCD", "fixed_on_D")}
        print(field, {m: round(mean(v), 4) for m, v in groups.items()})
        for a, b in ("DB", "CA", "BA", "DC", ("D", "fixed_on_D")):
            diff = [x-y for x, y in zip(groups[a], groups[b])]
            # Two-sided Student t interval across 16 independent class seeds.
            assert len(diff) == 16
            half = 2.13145 * stdev(diff) / len(diff)**0.5
            d = mean(diff)
            print(f"{a}-{b} {d:.4f} [{d-half:.4f}, {d+half:.4f}]")


if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=6) as pool:
        rows = [row for batch in pool.map(run_seed, SEEDS) for row in batch]
    path = Path(__file__).with_name("data") / "spatial_holdout.csv"
    with path.open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("seed", "trial", "mode", *FIELDS))
        writer.writerows(rows)
    report(rows)
