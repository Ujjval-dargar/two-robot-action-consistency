"""Run one example or reproduce the report's 840 missions."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from statistics import mean

from mrac.simulation import CASES, METHODS, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=[*CASES, "all"], default="A")
    parser.add_argument("--seeds", type=int, choices=range(1, 21), default=1)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    cases = CASES if args.case == "all" else [args.case]
    seeds = range(30, 30 + args.seeds)
    tasks = list(product(cases, METHODS, seeds))
    print("Case  Method          Not-AC     COMM  Readings  Seconds")
    with ProcessPoolExecutor(args.workers) as pool:
        rows = pool.map(run, *zip(*tasks))
        for case, method in product(cases, METHODS):
            values = [next(rows) for _ in seeds]
            errors, packets, readings, seconds = map(mean, zip(*values))
            print(f"{case:5} {METHODS[method]:14} {errors:7.2f} {packets:8.2f} "
                  f"{readings:9.2f} {seconds:8.3f}", flush=True)


if __name__ == "__main__":
    main()
