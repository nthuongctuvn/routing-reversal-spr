# Minimum support reversal of routing comparisons

Code and results of the computational study on the SNDlib networks.

Two unsplittable routing configurations A and B are compared by their
maximum link utilization (MLU) on a nominal traffic matrix, with A better
than B. The quantity of interest is s*, the smallest number of OD demands
that must increase, each within its surge bound, so that the MLU of A
exceeds that of B by at least a margin δ. The code builds pairs (A, B) on
SNDlib networks, generates the uncertainty instances, computes s* exactly
and evaluates the approximation algorithms.

## Repository layout

```
configs/
    sndlib.json              configuration of the full study
    smoke.json               small configuration for a quick test
setup/
    setup_conda.sh           create the conda environment "msr"
    setup_venv.sh            create a virtual environment in .venv
    install_gurobi.sh        optional: install gurobipy and check the licence
msr/                         Python package
    sndlib.py                download and parsing of SNDlib files
    network.py               network model, shortest paths, OSPF local search
    routings.py              construction of the routing pairs (A, B)
    instances.py             uncertainty instances and their result records
    cover.py                 per-arc covering problems, exact and heuristic algorithms
    solvers.py               LP/MILP interface to Gurobi or HiGHS
    config.py, paths.py, tasks.py
experiments/
    01_fetch_data.py         download the networks
    02_check_environment.py  check packages, solver and data
    03_build_routings.py     build the routing pairs
    04_solve_instances.py    solve all instances
    05_aggregate_results.py  collect the results into summary.csv
    06_make_figure.py        figure of the study
    07_make_tables.py        tables and summary statistics
    progress.py              progress of steps 03 and 04
verification/                checks of the statements on small instances
    check_shortest_path_lemmas.py  contiguity, strong Helly number 3, trace degree 2
    check_setcover_reduction.py    set cover construction, exact arithmetic
    check_hardness_reduction.py    reduction from independent set
    check_cover_formulation.py     per-arc covering formulation of s*
    graphs.py                      shortest-path helpers
results/sndlib/              results of the full study
data/sndlib/                 SNDlib network files (downloaded by step 01)
```

## Installation

Python 3.9 or later is required. Create an environment with conda:

```bash
bash setup/setup_conda.sh
conda activate msr
```

or with a virtual environment:

```bash
bash setup/setup_venv.sh
source .venv/bin/activate
```

Both scripts install the `msr` package in editable mode, so the
experiment scripts can be run from the repository root.

### Solver

The linear and integer programs are solved with Gurobi when `gurobipy` is
installed and with HiGHS (through SciPy) otherwise. The results in
`results/sndlib/` were obtained with Gurobi 14.0. To use Gurobi, a
licence file is needed:

```bash
bash setup/install_gurobi.sh /path/to/gurobi.lic
export GRB_LICENSE_FILE=/path/to/gurobi.lic
```

The key `"solver"` in the configuration selects `"auto"`, `"gurobi"` or
`"highs"`.

## Running the experiments

Run the steps in order from the repository root. Every script accepts
`--help`; the default configuration is `configs/sndlib.json`.

```bash
python experiments/01_fetch_data.py
python experiments/02_check_environment.py
python experiments/03_build_routings.py
python experiments/04_solve_instances.py
python experiments/05_aggregate_results.py
python experiments/06_make_figure.py
python experiments/07_make_tables.py
```

If the SNDlib server cannot be reached, download the native files
(`<network>.txt`) of the networks listed in the configuration and place
them in `data/sndlib/`.

Steps 03 and 04 write one file per routing pair and per instance and skip
files that already exist, so they can be interrupted and restarted. For
long runs on a remote machine, start them under `nohup`, `tmux` or
`screen`, and check their progress with

```bash
python experiments/progress.py
```

The number of worker processes and solver threads is set by `workers`
and `threads_per_worker` in the configuration; `--workers` overrides the
former. To test the installation quickly, use the small configuration:

```bash
python experiments/03_build_routings.py --config configs/smoke.json --results-dir results/smoke
python experiments/04_solve_instances.py --config configs/smoke.json --results-dir results/smoke
```

## Experimental design

* Networks: abilene, polska, nobel-us, atlanta, nobel-germany, geant,
  france, janos-us, cost266, germany50, ta2, with their nominal demands.
* B routes every OD pair on its unique hop-count shortest path.
* A is built for the target ratios ρ0 ∈ {0.95, 0.9, 0.8} of MLU(A) to
  MLU(B), either by local search on symmetric OSPF weights (`ospf`) or by
  a MILP that reroutes as few OD pairs as possible (`milp`).
* All links have the same capacity, chosen so that MLU(B) = 0.4.
* Surge bounds: the common bound gives β times the median demand to every
  pair whose demand is at least the median; the proportional bound gives
  β times its own demand to every pair. β ∈ {0.5, 1, 2, 4} and
  δ ∈ {0, 0.01, 0.02}.
* Two seeds, which gives 3168 instances.

For every instance the program computes the LP bound Y, the exact s* (per
arc integer programs pruned by the LP bound), the greedy algorithm, the
round algorithm for the common bound, LP rounding with random signs and
with pairing, and the smallest total surge volume.

## Results

`results/sndlib/` contains

* `instances.zip`: one record per instance, zipped;
* `summary.csv`: one row per instance;
* `algorithm_summary.csv`, `reversible_share.csv`, `by_beta.csv`,
  `per_network.csv`, `configuration_A.csv` and `tables.md`: tables
  produced by step 07;
* `fig_sndlib.png`: figure produced by step 06;
* `logs/run.log`: log of the run that produced these results, with time
  stamps. The run started at 01:08:49 and finished at 01:10:22, about
  1.5 minutes of wall-clock time with 7 worker processes; the sum of the
  per-instance times in `summary.csv` is 4.4 minutes. The log was written
  by an earlier single-file version of the code with the same algorithms,
  so its messages are in Vietnamese.

Steps 05 to 07 can be rerun without solving the instances again. First
unpack the instance records from the repository root:

```bash
cd results/sndlib && unzip instances.zip && cd ../..
```

Then run

```bash
python experiments/05_aggregate_results.py
python experiments/06_make_figure.py
python experiments/07_make_tables.py
```

## Verification of the statements

The scripts in `verification/` test the lemmas and reductions of the
paper on small instances. They do not replace the proofs. Each script
stops with an `AssertionError` at the first violation and prints a short
summary when all checks pass. They need only NumPy, SciPy and NetworkX
(the integer programs are solved with HiGHS) and run in a few seconds.
Run them from the repository root:

```bash
python verification/check_shortest_path_lemmas.py
python verification/check_setcover_reduction.py
python verification/check_hardness_reduction.py
python verification/check_cover_formulation.py
```

* `check_shortest_path_lemmas.py`: on 60 random networks with 8 to 43
  nodes and unique shortest paths for symmetric weights, checks the
  contiguity of common arcs, the strong Helly number 3 and the trace
  degree 2 of the shortest paths, and the example in which three paths
  are needed.
* `check_setcover_reduction.py`: checks the set cover construction of
  the arbitrary-path section in exact rational arithmetic on 1332 cases
  (148 set families times 9 choices of the surge bound and the margin).
* `check_hardness_reduction.py`: builds 22 networks of the reduction from
  independent set (C3 and K4 with subdivided edges, several values of
  beta and delta) and checks unique routes, the absence of congestion and
  the value of s*.
* `check_cover_formulation.py`: on 109 random networks with arbitrary
  shortest-path routings, checks that the per-arc covering formulation
  gives the same s* as a general mixed-integer program.

## License

MIT; see `LICENSE`.
