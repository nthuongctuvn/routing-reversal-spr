"""Per-arc covering problems and the algorithms that solve them.

For an instance and an arc e of configuration A, the reversal problem on
e asks for a smallest set S of uncertain OD pairs routed over e in A such
that, for every arc f with positive deficit, the surges of the pairs in S
that avoid f in B cover that deficit. The minimum over all arcs e is the
minimum support reversal s*.
"""

import math
import time

import numpy as np
from scipy.optimize import linprog

from msr import solvers

TOL = 1e-9


def arc_problem(inst, e):
    """Build the covering problem of arc e.

    Returns None when the problem is infeasible. Otherwise returns
    (pairs, rows, matrix, rhs): pairs are the uncertain OD indices that
    use e in A, rows are the arcs with positive deficit, matrix[f, j] is
    the surge bound of pair j when it avoids arc rows[f] in B (else 0),
    and rhs holds the deficits.
    """
    deficit = inst["delta"] * inst["C"] + inst["LB"] - inst["LA"][e]
    rows = np.where(deficit > 1e-12)[0]
    pairs = inst["onA"][e]
    if len(rows) == 0:
        return pairs, rows, np.zeros((0, len(pairs))), deficit[rows]
    if len(pairs) == 0:
        return None
    avoid = ~inst["onB_mat"][np.ix_(rows, pairs)]
    matrix = avoid * inst["U"][pairs][None, :]
    rhs = deficit[rows]
    if (matrix.sum(axis=1) < rhs - TOL).any():
        return None
    return pairs, rows, matrix, rhs


def uniform_multiplicity(rhs, common_bound):
    """Number of avoiding pairs each row needs under a common surge bound."""
    return np.ceil(rhs / common_bound - TOL)


def greedy_cover(matrix, rhs):
    """Greedy algorithm for a covering problem; returns the chosen columns."""
    residual = rhs.astype(float).copy()
    chosen = []
    available = np.ones(matrix.shape[1], bool)
    while (residual > TOL).any():
        gain = np.minimum(matrix, residual[:, None]).sum(axis=0)
        gain[~available] = -1
        j = int(np.argmax(gain))
        if gain[j] <= 1e-12:
            return None
        chosen.append(j)
        available[j] = False
        residual = np.maximum(residual - matrix[:, j], 0.0)
    return chosen


def find_hitting_set(cover, max_exact=300):
    """Find a small set of columns of cover that hits every row.

    cover[f, j] is True when candidate j avoids row f. Sets of size 1, 2
    and 3 are tried exactly (size 3 only for at most max_exact columns);
    otherwise a greedy set is returned. The result is (columns, method)
    with method one of "1", "2", "3", "greedy" or "fail".
    """
    num_rows, num_cols = cover.shape
    full = cover.all(axis=0)
    if full.any():
        return [int(np.argmax(full))], "1"

    miss = (~cover).astype(np.float32)
    both_miss = miss.T @ miss
    pairs = np.argwhere(both_miss < 0.5)
    pairs = pairs[pairs[:, 0] < pairs[:, 1]]
    if len(pairs):
        return [int(pairs[0, 0]), int(pairs[0, 1])], "2"

    if num_cols <= max_exact:
        for i in range(num_cols):
            miss_i = miss * miss[:, i : i + 1]
            triple_miss = miss_i.T @ miss
            rest = np.argwhere(triple_miss < 0.5)
            rest = rest[rest[:, 0] < rest[:, 1]]
            if len(rest):
                return [i, int(rest[0, 0]), int(rest[0, 1])], "3"

    remaining = np.ones(num_rows, bool)
    columns = []
    while remaining.any():
        gain = cover[remaining].sum(axis=0)
        j = int(np.argmax(gain))
        if gain[j] == 0:
            return None, "fail"
        columns.append(j)
        remaining &= ~cover[:, j]
    return columns, "greedy"


def helly_rounds(avoid, need, start=None):
    """Round algorithm for avoid-cover with a common surge bound.

    avoid[f, k] is True when pair k avoids row f, and need[f] is the
    number of avoiding pairs row f requires. Each round adds a small
    hitting set for the rows that are still short. Returns the selected
    pairs and the list of methods used by find_hitting_set.
    """
    selected = [] if start is None else list(start)
    in_set = np.zeros(avoid.shape[1], bool)
    in_set[selected] = True
    methods = []
    while True:
        count = avoid[:, in_set].sum(axis=1)
        short = np.where(count < need)[0]
        if len(short) == 0:
            return selected, methods
        candidates = np.where(~in_set)[0]
        columns, method = find_hitting_set(avoid[np.ix_(short, candidates)])
        if columns is None:
            return None, methods + ["fail"]
        methods.append(method)
        for j in columns:
            in_set[candidates[j]] = True
            selected.append(int(candidates[j]))


def lp_relaxation(matrix, rhs, time_limit):
    """Solve the LP relaxation; returns (value, solution) or (None, None)."""
    status, value, _, x = solvers.solve_cover(matrix, rhs, integer=False, time_limit=time_limit)
    if status != "opt":
        return None, None
    return value, x


def pair_by_hamming(avoid):
    """Pair the columns of avoid greedily by Hamming distance.

    Returns the list of pairs and the list of unpaired columns.
    """
    num_cols = avoid.shape[1]
    x = avoid.astype(np.float32)
    weight = x.sum(axis=0)
    distance = weight[:, None] + weight[None, :] - 2 * (x.T @ x)
    upper = np.triu_indices(num_cols, 1)
    order = np.argsort(distance[upper], kind="stable")
    used = np.zeros(num_cols, bool)
    pairs = []
    for o in order:
        i = upper[0][o]
        j = upper[1][o]
        if used[i] or used[j]:
            continue
        used[i] = True
        used[j] = True
        pairs.append((i, j))
        if len(pairs) == num_cols // 2:
            break
    unpaired = [int(i) for i in np.where(~used)[0]]
    return pairs, unpaired


def bit_rounding(avoid, y, rng, paired, max_pair_n=3000):
    """Round an LP solution digit by digit.

    The solution is scaled to integers in units of 2**-tau. At each digit
    the odd entries are moved up or down by one unit, with random signs
    that sum to zero, or with opposite signs inside pairs of columns of
    small Hamming distance when paired is True.
    """
    n = len(y)
    tau = max(1, math.ceil(math.log2(max(n, 2))))
    z = np.ceil(np.clip(y, 0, 1) * 2**tau - TOL).astype(np.int64)
    for _ in range(tau, 0, -1):
        odd = np.where(z % 2 == 1)[0]
        if len(odd) == 0:
            z //= 2
            continue
        signs = np.zeros(len(odd), int)
        if paired and len(odd) <= max_pair_n:
            pairs, unpaired = pair_by_hamming(avoid[:, odd])
            for i, j in pairs:
                sign = 1 if rng.random() < 0.5 else -1
                signs[i] = sign
                signs[j] = -sign
            for i in unpaired:
                signs[i] = -1
        else:
            perm = rng.permutation(len(odd))
            half = len(odd) // 2
            signs[perm[:half]] = 1
            signs[perm[half:]] = -1
        z[odd] += signs
        z //= 2
    return [int(k) for k in np.where(z >= 1)[0]]


def repair_with_greedy(matrix, rhs, selected):
    """Complete a partial selection to a feasible cover with the greedy rule."""
    residual = rhs - matrix[:, selected].sum(axis=1)
    if (residual <= TOL).all():
        return list(selected)
    reduced = matrix.copy()
    reduced[:, selected] = 0
    extra = greedy_cover(reduced, np.maximum(residual, 0))
    if extra is None:
        return None
    return list(selected) + extra


def _build_arc_records(inst, lp_time_limit):
    uniform = inst["capmode"] == "uniform"
    records = []
    for e in range(inst["m"]):
        problem = arc_problem(inst, e)
        if problem is None:
            continue
        pairs, rows, matrix, rhs = problem
        if len(rows) == 0:
            records.append({"e": e, "trivial": True})
            continue
        avoid = matrix > 0
        if uniform:
            need = uniform_multiplicity(rhs, inst["Ubar"])
            model_matrix = avoid.astype(float)
            model_rhs = need
        else:
            need = None
            model_matrix = matrix
            model_rhs = rhs
        value, y = lp_relaxation(model_matrix, model_rhs, lp_time_limit)
        records.append(
            {
                "e": e,
                "pairs": pairs,
                "rows": rows,
                "avoid": avoid,
                "need": need,
                "matrix": model_matrix,
                "rhs": model_rhs,
                "Y": value,
                "y": y,
            }
        )
    return records


def _lp_key(record):
    if record["Y"] is None:
        return math.inf
    return record["Y"]


def _run_heuristics(records, uniform, rng, num_arcs, result):
    best_by_lp = sorted(range(len(records)), key=lambda i: _lp_key(records[i]))[:num_arcs]
    selected_arcs = set(best_by_lp)
    if uniform:
        best_by_gamma = sorted(range(len(records)), key=lambda i: records[i]["need"].max())[
            :num_arcs
        ]
        selected_arcs |= set(best_by_gamma)
        result["Gamma_min"] = int(min(r["need"].max() for r in records))
    result["n_heuristic_arcs"] = len(selected_arcs)

    values = {"greedy": [], "helly3": [], "round_rand": [], "round_pair": []}
    times = {name: 0.0 for name in values}
    method_counts = {}
    for i in sorted(selected_arcs):
        rec = records[i]

        t0 = time.time()
        chosen = greedy_cover(rec["matrix"], rec["rhs"])
        times["greedy"] += time.time() - t0
        rec["greedy"] = len(chosen) if chosen is not None else None
        values["greedy"].append(rec["greedy"])

        if uniform:
            t0 = time.time()
            chosen, methods = helly_rounds(rec["avoid"], rec["need"])
            times["helly3"] += time.time() - t0
            rec["helly3"] = len(chosen) if chosen is not None else None
            values["helly3"].append(rec["helly3"])
            for method in methods:
                method_counts[method] = method_counts.get(method, 0) + 1

        for name, paired in (("round_rand", False), ("round_pair", True)):
            if rec["y"] is None:
                continue
            t0 = time.time()
            start = bit_rounding(rec["avoid"], rec["y"], rng, paired)
            if uniform:
                chosen, _ = helly_rounds(rec["avoid"], rec["need"], start)
            else:
                chosen = repair_with_greedy(rec["matrix"], rec["rhs"], start)
            times[name] += time.time() - t0
            rec[name] = len(chosen) if chosen is not None else None
            values[name].append(rec[name])

    for name, found in values.items():
        found = [v for v in found if v is not None]
        result[name] = min(found) if found else None
        result["time_" + name] = times[name]
    result["T_methods"] = method_counts
    return [result[name] for name in values if result.get(name) is not None]


def solve_instance(inst, settings):
    """Compute s* and the heuristic values of one instance.

    settings holds lp_time_limit, milp_time_limit, heuristic_arcs and
    instance_time_budget. The exact phase solves the per-arc integer
    programs in increasing order of their LP bound and prunes arcs whose
    bound cannot beat the best value found so far.
    """
    t_start = time.time()
    uniform = inst["capmode"] == "uniform"
    rng = np.random.default_rng(inst["seed"] + 7)
    budget = settings["instance_time_budget"]

    records = _build_arc_records(inst, settings["lp_time_limit"])
    result = {"n_feasible_arcs": len(records)}
    if not records:
        result["status"] = "infeasible"
        result["s_exact"] = None
        return result
    if any(r.get("trivial") for r in records):
        result["status"] = "trivial"
        result["s_exact"] = 0
        return result

    lp_values = [r["Y"] for r in records if r["Y"] is not None]
    result["Y"] = min(lp_values) if lp_values else None

    heuristic_values = _run_heuristics(
        records, uniform, rng, int(settings["heuristic_arcs"]), result
    )
    best = min(heuristic_values, default=None)
    best_record = None

    status = "opt"
    lower_all = math.inf
    t_exact = time.time()
    num_milp = 0
    for rec in sorted(records, key=_lp_key):
        bound = rec["Y"] if rec["Y"] is not None else 0.0
        bound = math.ceil(bound - 1e-6)
        if best is not None and bound >= best:
            continue
        left = budget - (time.time() - t_start)
        if left <= 5:
            status = "budget"
            lower_all = min(lower_all, bound)
            continue
        time_limit = min(settings["milp_time_limit"], left)
        cutoff = best - 0.5 if best is not None else None
        milp_status, value, milp_bound, _ = solvers.solve_cover(
            rec["matrix"], rec["rhs"], integer=True, time_limit=time_limit, cutoff=cutoff
        )
        num_milp += 1
        if milp_status == "opt":
            value = int(round(value))
            rec["exact"] = value
            if best is None or value < best:
                best = value
                best_record = rec
        elif milp_status == "time":
            status = "time"
            if value is not None and (best is None or round(value) < best):
                best = int(round(value))
                best_record = rec
            if milp_bound is not None:
                lower_all = min(lower_all, math.ceil(milp_bound - 1e-6))
            else:
                lower_all = min(lower_all, bound)
        elif milp_status not in ("cutoff", "infeas"):
            status = milp_status

    result["time_exact"] = time.time() - t_exact
    result["n_milp"] = num_milp
    result["status"] = status
    result["s_exact"] = best
    if status == "opt":
        result["lower_bound"] = best
    else:
        result["lower_bound"] = min(lower_all, best if best is not None else math.inf)

    if best_record is not None:
        result["best_arc"] = int(best_record["e"])
        result["Ke_best"] = len(best_record["pairs"])
        result["Y_best_arc"] = best_record["Y"]
        if uniform:
            result["Gamma_best_arc"] = int(best_record["need"].max())
            result["rows_best_arc"] = int(len(best_record["need"]))

    gaps = [
        r["exact"] - math.ceil(r["Y"] - 1e-6)
        for r in records
        if "exact" in r and r["Y"] is not None
    ]
    result["arc_gap_max"] = max(gaps) if gaps else None
    result["n_arcs_exact"] = len(gaps)
    return result


def min_total_surge(inst):
    """Smallest total surge volume that reverses the ranking (an LP per arc)."""
    deficit_base = inst["delta"] * inst["C"] + inst["LB"]
    on_a = inst["onA_mat"]
    on_b = inst["onB_mat"]
    bounds_u = inst["U"]
    uncertain = np.where(bounds_u > 0)[0]
    best = None
    for e in range(inst["m"]):
        deficit = deficit_base - inst["LA"][e]
        coef = on_a[e, uncertain][None, :].astype(float) - on_b[:, uncertain].astype(float)
        if (np.maximum(coef, 0) @ bounds_u[uncertain] < deficit - TOL).any():
            continue
        result = linprog(
            np.ones(len(uncertain)),
            A_ub=-coef,
            b_ub=-deficit,
            bounds=list(zip(np.zeros(len(uncertain)), bounds_u[uncertain])),
            method="highs",
        )
        if result.status == 0 and (best is None or result.fun < best):
            best = result.fun
    return best
