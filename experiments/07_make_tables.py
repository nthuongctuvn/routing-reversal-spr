#!/usr/bin/env python3
"""Compute the tables and summary statistics of the SNDlib study.

Usage:
    python experiments/07_make_tables.py [--results-dir DIR]

Reads <results-dir>/summary.csv and writes to the same folder:
    algorithm_summary.csv   performance of the algorithms per surge bound
    reversible_share.csv    share of reversible instances per (bound, delta, beta)
    per_network.csv         optimal s* per network and surge bound
    by_beta.csv             reversibility and optimal s* per surge bound and beta
    configuration_A.csv     statistics of the two ways of building A
    tables.md               all of the above with the overall counts
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd

from msr.paths import DEFAULT_RESULTS_DIR

HEURISTICS = ["greedy", "helly3", "round_rand", "round_pair"]
CONFIG_KEYS = ["net", "seed", "atype", "rho"]


def overall_counts(frame):
    usable = frame[frame["status"] != "no_A"]
    optimal = frame[frame["status"] == "opt"]
    lines = [
        "instances: %d" % len(frame),
        "without A at the target ratio (no_A): %d" % (frame["status"] == "no_A").sum(),
        "remaining: %d" % len(usable),
        "optimal: %d" % len(optimal),
        "infeasible: %d" % (frame["status"] == "infeasible").sum(),
        "time limit or budget reached: %d" % frame["status"].isin(["time", "budget"]).sum(),
        "errors: %d" % (frame["status"] == "error").sum(),
        "largest wall time per instance (s): %.2f" % usable["wall_time"].max(),
        "total wall time (min): %.1f" % (usable["wall_time"].sum() / 60),
        "optimal instances uncongested over the whole box: %.1f%%"
        % (100 * optimal["underload"].mean()),
    ]
    return lines


def algorithm_summary(optimal):
    rows = []
    for capmode in ["uniform", "prop"]:
        part = optimal[optimal["capmode"] == capmode]
        gap = part["s_exact"] - np.ceil(part["Y"] - 1e-6)
        row = {
            "capmode": capmode,
            "optimal": len(part),
            "s_equals_ceil_Y": int((gap == 0).sum()),
            "max_s_minus_ceil_Y": int(gap.max()),
            "s_equals_Gamma": None,
            "needed_milp": int((part["n_milp"] > 0).sum()),
            "median_s_pct": round(100 * part["share_of_uncertain"].median(), 2),
            "max_s_pct": round(100 * part["share_of_uncertain"].max(), 2),
        }
        if capmode == "uniform":
            row["s_equals_Gamma"] = int((part["s_exact"] == part["Gamma_min"]).sum())
        for name in HEURISTICS:
            solved = part[part[name].notna()]
            if solved.empty:
                continue
            row[name + "_not_optimal"] = int((solved[name] > solved["s_exact"]).sum())
            row[name + "_max_ratio"] = round((solved[name] / solved["s_exact"]).max(), 2)
        rows.append(row)
    return pd.DataFrame(rows)


def reversible_share(frame):
    decided = frame[frame["status"].isin(["opt", "infeasible"])]
    decided = decided.assign(reversible=decided["status"] == "opt")
    grouped = decided.groupby(["capmode", "delta", "beta"])["reversible"]
    return grouped.agg(share="mean", n="size").reset_index()


def by_beta(frame, optimal):
    usable = frame[frame["status"] != "no_A"]
    rows = []
    for (capmode, beta), part in usable.groupby(["capmode", "beta"]):
        part_optimal = optimal[(optimal["capmode"] == capmode) & (optimal["beta"] == beta)]
        rows.append(
            {
                "capmode": capmode,
                "beta": beta,
                "instances": len(part),
                "reversible": len(part_optimal),
                "reversible_pct": round(100 * len(part_optimal) / len(part), 1),
                "networks_reversible": part_optimal["net"].nunique(),
                "median_s_pairs": part_optimal["s_exact"].median(),
                "median_s_pct": round(100 * part_optimal["share_of_uncertain"].median(), 2),
                "uncongested_pct": round(100 * part_optimal["underload"].mean(), 1),
            }
        )
    return pd.DataFrame(rows)


def per_network(frame, optimal):
    sizes = frame.groupby("net")[["n", "m", "K"]].first()
    stats = optimal.groupby(["net", "capmode"])["share_of_uncertain"].agg(["size", "median", "max"])
    stats = stats.unstack("capmode")
    stats.columns = ["%s_%s" % (stat, capmode) for stat, capmode in stats.columns]
    table = sizes.join(stats).sort_values("K")
    pct_columns = [c for c in table.columns if c.startswith(("median_", "max_"))]
    table[pct_columns] = (100 * table[pct_columns]).round(2)
    return table


def configuration_a(frame, optimal):
    usable = frame[frame["status"] != "no_A"]
    rows = []
    for atype, part in usable.groupby("atype"):
        configs = part.drop_duplicates(CONFIG_KEYS)
        part_optimal = optimal[optimal["atype"] == atype]
        rows.append(
            {
                "atype": atype,
                "configurations": len(configs),
                "instances": len(part),
                "median_rerouted": configs["A_rerouted"].median(),
                "median_rerouted_pct": round(
                    100 * (configs["A_rerouted"] / configs["K"]).median(), 1
                ),
                "median_ratio": round((configs["MLU_A"] / configs["MLU_B"]).median(), 3),
                "median_g": round(configs["g"].median(), 3),
                "reversible_pct": round(100 * (part["status"] == "opt").mean(), 1),
                "median_s_pct_uniform": round(
                    100
                    * part_optimal[part_optimal["capmode"] == "uniform"][
                        "share_of_uncertain"
                    ].median(),
                    2,
                ),
                "median_s_pct_prop": round(
                    100
                    * part_optimal[part_optimal["capmode"] == "prop"][
                        "share_of_uncertain"
                    ].median(),
                    2,
                ),
            }
        )
    return pd.DataFrame(rows)


def block(title, table):
    return ["## " + title, "", "```", table.to_string(), "```", ""]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--results-dir", default=DEFAULT_RESULTS_DIR, help="output folder of the experiment"
    )
    args = parser.parse_args()

    frame = pd.read_csv(os.path.join(args.results_dir, "summary.csv"))
    optimal = frame[frame["status"] == "opt"].copy()
    optimal["share_of_uncertain"] = optimal["s_exact"] / optimal["K_uncertain"]

    algorithms = algorithm_summary(optimal)
    share = reversible_share(frame)
    networks = per_network(frame, optimal)
    betas = by_beta(frame, optimal)
    configurations = configuration_a(frame, optimal)

    algorithms.to_csv(os.path.join(args.results_dir, "algorithm_summary.csv"), index=False)
    share.to_csv(os.path.join(args.results_dir, "reversible_share.csv"), index=False)
    networks.to_csv(os.path.join(args.results_dir, "per_network.csv"))
    betas.to_csv(os.path.join(args.results_dir, "by_beta.csv"), index=False)
    configurations.to_csv(os.path.join(args.results_dir, "configuration_A.csv"), index=False)

    share_table = share.pivot_table(index=["capmode", "delta"], columns="beta", values="share")
    lines = ["# SNDlib study", "", "## Overall", ""]
    lines += ["- " + line for line in overall_counts(frame)]
    lines += [""]
    lines += block("Algorithms on optimal instances", algorithms.set_index("capmode").T)
    lines += block("Share of reversible instances", (100 * share_table).round(1))
    lines += block("Results by surge factor beta", betas.set_index(["capmode", "beta"]).T)
    lines += block("Optimal s* per network (% of uncertain ODs)", networks)
    lines += block("Configuration A", configurations.set_index("atype").T)

    output = os.path.join(args.results_dir, "tables.md")
    with open(output, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
