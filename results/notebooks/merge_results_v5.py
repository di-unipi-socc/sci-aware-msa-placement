"""Merge historical MILP trials with every trial from the v5 batch.

Run from the project root:
    uv run python results/notebooks/merge_results_v5.py
"""

import argparse
from pathlib import Path

import pandas as pd

from merge_results import merge_results


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parquets = Path(__file__).resolve().parents[1] / "parquets"
    filename = "raw-sci-aware.parquet"
    parser.add_argument("--old", type=Path, default=parquets / "network-sci-merged" / filename)
    parser.add_argument("--v5", type=Path, default=parquets / "network-sci-expanded-v5" / filename)
    parser.add_argument("--output", type=Path, default=parquets / "network-sci-merged-v5" / filename)
    args = parser.parse_args()
    if args.output.resolve() in {args.old.resolve(), args.v5.resolve()}:
        parser.error("The output must differ from every input file")

    previous = pd.read_parquet(args.old, filters=[("heuristic", "==", "optimum")])
    if previous.empty:
        parser.error("No optimum trials in the historical Parquet")
    current = pd.read_parquet(args.v5)
    baseline = current["heuristic"].eq("optimum")
    optimum = pd.concat([previous, current.loc[baseline]], ignore_index=True)
    results = merge_results(current.loc[~baseline], optimum)
    print(f"Historical MILP rows: {len(previous)}")
    print(f"All v5 rows: {len(current)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    results.to_parquet(args.output, index=False)
    heuristics = results.loc[results["heuristic"].ne("optimum")]
    successful = heuristics["success"].eq(True)
    matched = successful & heuristics["optimal_sci"].notna()
    certified = (
        results["heuristic"].eq("optimum")
        & results["success"].eq(True)
        & results["solver_status"].eq("optimal")
    )
    print(f"Saved {len(results)} rows to {args.output}")
    print(
        f"Certified optimum rows: {certified.sum()}/{results['heuristic'].eq('optimum').sum()}"
    )
    print(
        f"Successful heuristic rows with a certified reference: {matched.sum()}/{successful.sum()}"
    )
    print(
        f"Successful heuristic rows without a certified reference: {(successful & ~matched).sum()}"
    )


if __name__ == "__main__":
    main()
