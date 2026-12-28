"""Audit paired CSV files and produce a tidy table without training or Qt."""

import argparse
import csv
import math
from pathlib import Path
from statistics import mean

from model import MISS_COST
from research import FIELDS, HEADER, POLICIES, contrast

ROOT = Path(__file__).resolve().parent
SOURCES = [ROOT / f for f in ("research.csv", "data/holdout.csv", "data/zero.csv")]


def read(path):
    groups = {}
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, delimiter=";")
        if reader.fieldnames not in (HEADER, HEADER + ["miss_cost"]):
            raise ValueError(f"{path}: expected a research.py CSV")
        for r in reader:
            if None in r.values() or None in r:
                raise ValueError(f"{path}: missing data at line {reader.line_num}")
            seed, train, test = (int(r[k]) for k in ("seed", "train", "test"))
            cost = float(r.get("miss_cost", MISS_COST))
            name = r["policy"]
            if not (
                0 <= train <= 90000
                and 1 <= test <= 90000
                and 0 <= cost <= 1
                and name in POLICIES
                and abs(seed) < 2**53
            ):
                raise ValueError(f"{path}: invalid protocol at line {reader.line_num}")
            pairs = groups.setdefault((train, test, cost), {})
            pair = pairs.setdefault(seed, {})
            if name in pair:
                raise ValueError(f"{path}: duplicate {name} for seed {seed}")
            row = {k: float(r[k]) for k in FIELDS}
            expected = row["hits"] - cost * row["missed"]
            if not (
                all(math.isfinite(x) for x in row.values())
                and all(
                    0 <= row[k] <= 100
                    for k in ("phone_pct", "removed_pct", "score", "hits")
                )
                and 0 <= row["missed"] <= 1700
                and math.isclose(row["reward"], expected, abs_tol=1e-8)
            ):
                raise ValueError(f"{path}: invalid metrics at line {reader.line_num}")
            pair[name] = row
    if not groups:
        raise ValueError(f"{path}: empty study")
    for pairs in groups.values():
        for seed, pair in pairs.items():
            if pair.keys() != set(POLICIES):
                raise ValueError(f"{path}: incomplete seed {seed}")
    return groups


def compare(records, episodes: int, index: int) -> dict[str, tuple]:
    """Compute each difference inside a seed, before any rounding."""
    before, base = [(0, "D"), (episodes, "E"), (episodes, "fixed_on_D")][index]
    rows = {}
    for metric in FIELDS:
        left = [series[before][base][metric] for _, series in records]
        right = [series[episodes]["D"][metric] for _, series in records]
        rows[metric] = (
            mean(left),
            mean(right),
            mean(r - l for l, r in zip(left, right)),
        )
    return rows


def datasets(paths):
    for path in paths:
        for (train, test, cost), table in read(path).items():
            yield {
                "source": Path(path).name,
                "train": train,
                "test": test,
                "cost": cost,
                "rows": [dict(seed=s, **table[s]) for s in sorted(table)],
            }


def summary(dataset):
    rows = dataset["rows"]
    for target, base in (("D", "E"), ("D", "fixed_on_D"), ("fixed_on_D", "E")):
        for metric in FIELDS:
            delta, ci, positive = contrast(rows, base, metric, target)
            yield [dataset[k] for k in ("source", "train", "test", "cost")] + [
                len(rows),
                target,
                base,
                metric,
                mean(r[target][metric] for r in rows),
                mean(r[base][metric] for r in rows),
                delta,
                *(ci or ("", "")),
                positive,
            ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, default=SOURCES)
    parser.add_argument("--out", type=Path, default=Path("summary.csv"))
    args = parser.parse_args()
    studies = list(datasets(args.files))
    if args.out.resolve() in [p.resolve() for p in args.files]:
        parser.error("Choose a different output file")
    with args.out.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(
            [
                "source",
                "train",
                "test",
                "cost",
                "pairs",
                "target",
                "base",
                "metric",
                "target_mean",
                "base_mean",
                "delta",
                "low",
                "high",
                "positive",
            ]
        )
        for study in studies:
            writer.writerows(summary(study))
            print(study["source"], study["train"], len(study["rows"]), "pairs")


if __name__ == "__main__":
    main()
