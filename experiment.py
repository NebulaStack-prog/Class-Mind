"""Reproduce all three experiments without Qt."""
import argparse
import csv
from model import Config, Room, compare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=300)
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=28)
    parser.add_argument("--size", type=int, default=30)
    parser.add_argument("--risk", type=int, default=10)
    parser.add_argument("--route",type=int,choices=(0,1,2),default=0)
    parser.add_argument("--teachers",type=int,choices=(1,2,3),default=1)
    rules = parser.add_mutually_exclusive_group()
    rules.add_argument("--strict", action="store_true")
    rules.add_argument("--instant", action="store_true")
    parser.add_argument("--limit", type=int, default=180)
    parser.add_argument("--out", default="results.csv")
    args = parser.parse_args()
    if not (0 <= args.episodes <= 90000 and 1 <= args.runs <= 90000):
        parser.error("Use 0–90000 episodes and 1–90000 runs")
    with open(args.out, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow("scenario route teachers instant gentle seed size risk seconds episodes runs policy score removed_pct delayed".split())
        for name, hints, goal in (("exam", False, 0), ("practice_score", True, 0),
                                  ("practice_retention", True, 1)):
            cfg = Config(args.size, args.limit, args.risk, goal, args.seed, hints, not args.strict, args.route, args.teachers, args.instant)
            room = Room(cfg)
            for i in range(args.episodes):
                room.run(i, True)
            for policy, score, removed, delayed in compare(room, args.runs):
                writer.writerow([name, cfg.route, cfg.teachers, cfg.instant, cfg.gentle, cfg.seed, cfg.size, cfg.risk, cfg.limit,
                                 args.episodes, args.runs, policy, round(score, 4),
                                 round(removed, 4), round(delayed, 4) if hints else ""])
            stream.flush()
    print(args.out)


if __name__ == "__main__":
    main()
