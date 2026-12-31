#!/usr/bin/env python3
"""Draw the figure of the SNDlib study from summary.csv.

Usage:
    python experiments/06_make_figure.py [--results-dir DIR] [--output FILE]

Panels (a) and (b) show the share of reversible instances against the
surge factor beta for each margin delta, under the common and the
proportional surge bound. Panel (c) shows the optimal s* as a percentage
of the uncertain OD pairs for every network; networks are ordered by
their number of OD pairs, each dot is one optimal instance and the bar is
the median.
"""

import argparse
import os
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from msr.paths import DEFAULT_RESULTS_DIR

BETAS = [0.5, 1, 2, 4]
DELTAS = [0.0, 0.01, 0.02]
DELTA_COLORS = {0.0: "#1f1f1f", 0.01: "#5a5a5a", 0.02: "#8c8c8c"}
DELTA_MARKERS = {0.0: "o", 0.01: "s", 0.02: "^"}
BOUND_STYLES = [
    ("uniform", -0.17, "#b2182b", "o", "Common bound"),
    ("prop", 0.17, "#2166ac", "D", "Proportional bound"),
]


def apply_style():
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 9,
            "axes.labelsize": 9,
            "legend.fontsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titlelocation": "left",
            "legend.frameon": False,
            "xtick.direction": "out",
            "ytick.direction": "out",
            "savefig.dpi": 400,
            "savefig.bbox": "tight",
            "pdf.fonttype": 42,
        }
    )


def panel_letter(ax, letter, dx=-0.18, dy=1.02):
    ax.text(
        dx,
        dy,
        letter,
        transform=ax.transAxes,
        fontsize=10,
        fontweight="bold",
        va="bottom",
        ha="left",
    )


def reversible_share(frame):
    decided = frame[frame["status"].isin(["opt", "infeasible"])]
    decided = decided.assign(reversible=decided["status"] == "opt")
    grouped = decided.groupby(["capmode", "delta", "beta"])["reversible"]
    return grouped.agg(["mean", "size"]).reset_index()


def draw_share(ax, share, capmode, title):
    for delta in DELTAS:
        rows = share[(share["capmode"] == capmode) & (share["delta"] == delta)].sort_values("beta")
        ax.plot(
            rows["beta"],
            rows["mean"] * 100,
            marker=DELTA_MARKERS[delta],
            color=DELTA_COLORS[delta],
            lw=1.2,
            ms=4,
            label="δ = %g" % delta,
        )
    ax.set_xscale("log", base=2)
    ax.set_xticks(BETAS)
    ax.set_xticklabels(["0.5", "1", "2", "4"])
    ax.set_xlabel("Surge factor β")
    ax.set_title(title)
    ax.set_ylim(0, 105)
    ax.margins(x=0.08)


def draw_strip(ax, optimal, order):
    rng = np.random.default_rng(0)
    for capmode, offset, color, marker, label in BOUND_STYLES:
        for i, network in enumerate(order):
            rows = optimal[(optimal["net"] == network) & (optimal["capmode"] == capmode)]
            values = rows["share_of_uncertain"].to_numpy() * 100
            if len(values) == 0:
                ax.text(
                    i + offset, 0.045, "–", ha="center", va="bottom", fontsize=7, color="#6B6B6B"
                )
                continue
            jitter = rng.uniform(-0.07, 0.07, len(values))
            ax.scatter(
                i + offset + jitter, values, s=4, color=color, alpha=0.25, lw=0, marker=marker
            )
            median = np.median(values)
            ax.plot([i + offset - 0.13, i + offset + 0.13], [median, median], color=color, lw=2)
        ax.scatter([], [], color=color, marker=marker, s=12, label=label)
    ax.set_yscale("log")
    ax.set_ylim(0.04, 30)
    ax.set_yticks([0.1, 1, 10])
    ax.set_yticklabels(["0.1", "1", "10"])
    ax.set_xticks(np.arange(len(order)))
    ax.set_xticklabels(order, rotation=45, ha="right")
    ax.set_ylabel("$s^*$ (% of uncertain ODs)")
    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0, 1.0),
        ncols=2,
        handletextpad=0.2,
        columnspacing=1.0,
        borderaxespad=0.2,
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--results-dir", default=DEFAULT_RESULTS_DIR, help="output folder of the experiment"
    )
    parser.add_argument(
        "--output", default=None, help="image file (default: <results-dir>/fig_sndlib.png)"
    )
    args = parser.parse_args()

    frame = pd.read_csv(os.path.join(args.results_dir, "summary.csv"))
    optimal = frame[frame["status"] == "opt"].copy()
    optimal["share_of_uncertain"] = optimal["s_exact"] / optimal["K_uncertain"]
    order = list(frame.groupby("net")["K"].first().sort_values().index)
    share = reversible_share(frame)

    plt.switch_backend("Agg")
    apply_style()
    fig = plt.figure(figsize=(7.2, 2.8), layout="constrained")
    grid = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.6])
    ax_a = fig.add_subplot(grid[0])
    ax_b = fig.add_subplot(grid[1], sharey=ax_a)
    ax_c = fig.add_subplot(grid[2])

    draw_share(ax_a, share, "uniform", "Common bound")
    draw_share(ax_b, share, "prop", "Proportional bound")
    ax_a.set_ylabel("Reversible instances (%)")
    ax_a.set_yticks([0, 20, 40, 60, 80, 100])
    plt.setp(ax_b.get_yticklabels(), visible=False)
    ax_a.legend(loc="upper left", handlelength=1.6)
    draw_strip(ax_c, optimal, order)

    panel_letter(ax_a, "a")
    panel_letter(ax_b, "b")
    panel_letter(ax_c, "c", dx=-0.12, dy=1.08)

    output = args.output or os.path.join(args.results_dir, "fig_sndlib.png")
    fig.savefig(output)
    plt.close(fig)
    print("wrote " + output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
