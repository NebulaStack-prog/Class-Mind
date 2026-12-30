"""Reproduce the separate confirmation run with one contrast per independent seed."""

from pathlib import Path
from social import Plan, run_seed, save, compare, contrast

PLAN = Plan(300, 30, 500, 20)


if __name__ == "__main__":
    results = [run_seed(PLAN, s) for s in range(PLAN.seed, PLAN.seed + PLAN.series)]
    save(Path("pairs_check.csv"), PLAN, results)
    print("Серии, эффект в п. п., стандартная ошибка", contrast(results))
    print("А, Б, Б минус А, стандартная ошибка")
    for row in compare(results):
        print(row)
