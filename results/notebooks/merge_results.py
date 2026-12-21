"""Combine separate heuristic and MILP Parquets and recompute optimality gaps.

Run with the default paths from the project root:
    uv run python results/notebooks/merge_results.py

Or specify different paths:
    uv run python results/notebooks/merge_results.py \
        --heuristics results/parquets/network-sci-heuristics-v3/raw-sci-aware.parquet \
        --optimum results/parquets/network-sci-optimum-v1/raw-sci-aware.parquet \
        --output results/parquets/network-sci-merged/raw-sci-aware.parquet

Use --inputs previous.parquet additional.parquet --output merged.parquet
to combine any number of mixed heuristic and MILP batches.

Inputs must use the same generators and global experimental parameters.
Service orders remain distinct and reuse the same certified MILP references.
Both scopes remain distinct. Failed or uncertified MILP rows remain available
but never used as optimum references. Unmatched configurations have null gaps.
"""

import argparse
from pathlib import Path

import pandas as pd

from sci_aware_msa_placement.main import (
    CONFIG_COLUMNS,
    SCI_COLUMNS,
    attach_optima,
    with_heuristic_metadata,
)


def merge_results(heuristics: pd.DataFrame, optimum: pd.DataFrame) -> pd.DataFrame:
    """Keep both runs and attach certified optima by the full configuration."""
    heuristics = with_heuristic_metadata(heuristics)
    optimum = with_heuristic_metadata(optimum)
    keys = list(CONFIG_COLUMNS.values())
    required = {*keys, *SCI_COLUMNS, "success", "solver_status", "placement"}
    for name, frame in (("heuristics", heuristics), ("optimum", optimum)):
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(f"{name}: missing columns {sorted(missing)}")
        if frame[[key for key in keys if key != "service_order"]].isna().any().any():
            raise ValueError(f"{name}: configuration contains null values")
        if frame.duplicated(keys).any():
            raise ValueError(f"{name}: duplicate trial configurations")
    if heuristics["heuristic"].eq("optimum").any():
        raise ValueError("The heuristics input must not contain optimum trials")
    if not optimum["heuristic"].eq("optimum").all():
        raise ValueError("The optimum input must contain only optimum trials")

    combined = pd.concat([heuristics, optimum], ignore_index=True)
    derived = [
        column
        for column in combined.columns
        if column.startswith("optimal_")
        or column in {"optimality_ratio", "optimality_gap_pct", "absolute_gap_sci"}
    ]
    return attach_optima(combined.drop(columns=derived))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parquets = Path(__file__).resolve().parents[1] / "parquets"
    parser.add_argument(
        "--heuristics",
        type=Path,
        default=parquets / "network-sci-heuristics-v3" / "raw-sci-aware.parquet",
    )
    parser.add_argument(
        "--optimum",
        type=Path,
        default=parquets / "network-sci-optimum-v2" / "raw-sci-aware.parquet",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=parquets / "network-sci-merged" / "raw-sci-aware.parquet",
    )
    parser.add_argument("--inputs", nargs="+", type=Path, help="Mixed batches to merge")
    args = parser.parse_args()
    inputs = args.inputs or [args.heuristics, args.optimum]
    if args.output.resolve() in {path.resolve() for path in inputs}:
        parser.error("The output must differ from every input file")

    if args.inputs:
        combined = pd.concat(
            [with_heuristic_metadata(pd.read_parquet(path)) for path in inputs],
            ignore_index=True,
        )
        baseline = combined["heuristic"].eq("optimum")
        results = merge_results(combined.loc[~baseline], combined.loc[baseline])
    else:
        results = merge_results(pd.read_parquet(args.heuristics), pd.read_parquet(args.optimum))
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
