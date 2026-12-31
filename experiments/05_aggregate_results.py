#!/usr/bin/env python3
"""Collect the per-instance JSON records into one CSV file.

Usage:
    python experiments/05_aggregate_results.py [--results-dir DIR]

Reads <results-dir>/instances/*.json and writes <results-dir>/summary.csv
with one row per instance.
"""

import argparse
import glob
import json
import os
import sys

import pandas as pd

from msr.paths import DEFAULT_RESULTS_DIR, instance_dir

COLUMNS = [
    "id",
    "net",
    "seed",
    "atype",
    "rho",
    "capmode",
    "beta",
    "delta",
    "n",
    "m",
    "K",
    "K_uncertain",
    "MLU_A",
    "MLU_B",
    "g",
    "MLU_A_top",
    "MLU_B_top",
    "underload",
    "status",
    "s_exact",
    "lower_bound",
    "Y",
    "Gamma_min",
    "greedy",
    "helly3",
    "round_rand",
    "round_pair",
    "phi_star",
    "time_exact",
    "time_greedy",
    "time_helly3",
    "time_round_rand",
    "time_round_pair",
    "time_phi",
    "n_milp",
    "n_feasible_arcs",
    "n_heuristic_arcs",
    "arc_gap_max",
    "n_arcs_exact",
    "Ke_best",
    "Gamma_best_arc",
    "rows_best_arc",
    "wall_time",
    "solver",
    "error",
]
SORT_KEYS = ["net", "seed", "atype", "rho", "capmode", "beta", "delta"]


def load_records(folder):
    rows = []
    for path in sorted(glob.glob(os.path.join(folder, "*.json"))):
        with open(path, encoding="utf-8") as handle:
            record = json.load(handle)
        routing_info = record.get("routing_info") or {}
        row = {column: record.get(column) for column in COLUMNS}
        row["T_methods"] = json.dumps(record.get("T_methods", {}))
        row["A_ratio_actual"] = routing_info.get("MLU_ratio")
        row["A_rerouted"] = routing_info.get("n_rerouted")
        row["A_reached"] = routing_info.get("reached")
        rows.append(row)
    return pd.DataFrame(rows)


def split_id(frame):
    """Fill the identifying columns of records that only carry an id."""
    parts = frame["id"].str.split("__", expand=True)
    frame["net"] = frame["net"].fillna(parts[0])
    frame["seed"] = frame["seed"].fillna(parts[1].str[1:].astype(int))
    frame["atype"] = frame["atype"].fillna(parts[2])
    frame["rho"] = frame["rho"].fillna(parts[3].str[1:].astype(float))
    frame["capmode"] = frame["capmode"].fillna(parts[4])
    frame["beta"] = frame["beta"].fillna(parts[5].str[1:].astype(float))
    frame["delta"] = frame["delta"].fillna(parts[6].str[1:].astype(float))
    return frame


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--results-dir", default=DEFAULT_RESULTS_DIR, help="output folder of the experiment"
    )
    args = parser.parse_args()

    frame = load_records(instance_dir(args.results_dir))
    if frame.empty:
        print("no instance results found")
        return 1
    frame = split_id(frame).sort_values(SORT_KEYS)
    output = os.path.join(args.results_dir, "summary.csv")
    frame.to_csv(output, index=False)
    print("wrote %s (%d instances)" % (output, len(frame)))
    print(frame["status"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
