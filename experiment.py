"""Run five matched synthetic experiments without Qt."""

import argparse
import csv

from model import EVAL, Room, Study, average


def results(seed, args):
    if args.compare:
        for variant in range(4):
            room = Room(3, seed, variant=variant)
            for i in range(args.episodes):
                room.run(i, True)
            yield "D", average([room.run(EVAL + i) for i in range(args.runs)]), variant
    else:
        study = Study(seed, args.variant)
        study.train(args.episodes)
        for mode, row in zip("ABCDE", study.evaluate(args.runs)):
            yield mode, row, args.variant


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=300)
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=28)
    parser.add_argument(
        "--seeds", type=int, default=1, help="Number of consecutive seeds"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--compare",
        action="store_true",
        help="Compare all four model variants in mode D",
    )
    group.add_argument(
        "--variant",
        type=int,
        choices=range(4),
        default=3,
        help="0 legacy, 1 students only, 2 teacher only, 3 both",
    )
    parser.add_argument("--out", default="results.csv")
    args = parser.parse_args()
    if not (
        1 <= args.seeds <= 1000
        and 0 <= args.episodes <= 90000
        and 1 <= args.runs <= 90000
    ):
        parser.error("Use 1–1000 seeds, 0–90000 episodes and 1–90000 runs")
    with open(args.out, "w", newline="", encoding="utf-8-sig") as file:
        out = csv.writer(file, delimiter=";")
        out.writerow(
            [
                "seed",
                "episodes",
                "runs",
                "mode",
                "score",
                "removed_pct",
                "hits_pct",
                "random_expected_pct",
                "forecast_accuracy_pct",
                "always_self_pct",
                "brier",
                "teacher_return",
                "phone_pct",
                "class_accuracy_pct",
                "switches",
                "max_checks",
                "recent_repeat_pct",
                "coverage",
                "variant",
            ]
        )
        for seed in range(args.seed, args.seed + args.seeds):
            for mode, row, variant in results(seed, args):
                out.writerow(
                    [
                        seed,
                        args.episodes,
                        args.runs,
                        mode,
                        *[round(x, 5) for x in row],
                        variant,
                    ]
                )


if __name__ == "__main__":
    main()
