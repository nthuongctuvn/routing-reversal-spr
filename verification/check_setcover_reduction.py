#!/usr/bin/env python3
"""Check the set cover construction of the arbitrary-path section in exact arithmetic.

Usage:
    python verification/check_setcover_reduction.py

For every family S_1, ..., S_n of subsets of I = {1, ..., m} with
(n, m) in {(2, 1), (2, 2), (3, 2), (2, 3)} (148 families, empty sets
included) and for nine choices of the surge bound eta and the margin
delta, the script builds the network of the construction with h padding
sets, where h and the capacity C satisfy the assumptions of the lemma.
All loads are rational numbers, so every comparison is exact.

The script checks that
* the instance is uncongested over the whole box and M_A < M_B at the
  nominal demands;
* raising a set of main pairs and q padding pairs to eta gives a
  reversal exactly when every i lies in at least h + 1 of the raised sets;
* the smallest such support equals h + tau, where tau is the size of a
  smallest set cover, and no support exists when the sets do not cover I;
* no arc of A other than the shared arc (a, b) can carry a reversal, so
  raising background pairs, which only adds load in B, cannot help.

The script stops with an AssertionError at the first violation and prints
the number of cases checked for each choice of eta and delta.
"""

import itertools
import sys
from collections import Counter
from fractions import Fraction

FAMILY_SHAPES = [(2, 1), (2, 2), (3, 2), (2, 3)]
FIXED_SETTINGS = ["delta = 0", "small delta"]
MARGIN_SETTINGS = [
    (Fraction(1, 100), Fraction(1, 10)),
    (Fraction(1, 20), Fraction(1, 10)),
    (Fraction(2, 25), Fraction(1, 10)),
    (Fraction(1, 4), Fraction(1)),
    (Fraction(1, 2), Fraction(2)),
    (Fraction(3, 4), Fraction(5)),
    (Fraction(9, 10), Fraction(15)),
]


def ceil_fraction(x):
    return -((-x.numerator) // x.denominator)


def lemma_assumptions_hold(num_sets, eta, delta, capacity, padding):
    total = num_sets + padding
    return (
        (total + 1) * (1 + eta) < capacity
        and 1 + eta <= total + 1
        and 1 + eta < total + 1 + capacity * delta
        and ceil_fraction((1 + capacity * delta) / eta) == padding + 1
    )


def parameters(setting, num_sets):
    """Return (eta, delta, capacity, padding) for a setting."""
    if setting == "delta = 0":
        eta, delta, padding = Fraction(1), Fraction(0), 0
        capacity = Fraction(4 * (num_sets + 1))
    elif setting == "small delta":
        eta, padding = Fraction(2), 0
        capacity = Fraction(4 * (num_sets + 1))
        delta = 1 / (2 * capacity)
    else:
        delta, eta = setting
        k = 1
        while True:
            padding = k * num_sets
            capacity = (eta * (padding + 1) - 1) / delta
            if capacity > 0 and lemma_assumptions_hold(num_sets, eta, delta, capacity, padding):
                break
            k += 1
    assert lemma_assumptions_hold(num_sets, eta, delta, capacity, padding)
    return eta, delta, capacity, padding


def build_routes(sets, num_items, padding):
    """Return the A and B paths of the main pairs and of the background pairs."""
    all_items = frozenset(range(num_items))
    groups = [frozenset(s) for s in sets] + [all_items] * padding
    main_a = []
    main_b = []
    for j, items in enumerate(groups):
        source = ("s", j)
        target = ("t", j)
        main_a.append([(source, "a"), ("a", "b"), ("b", target)])
        path = [(source, ("l", 0))]
        for i in range(num_items):
            if i in items:
                path += [(("l", i), ("z", i, j)), (("z", i, j), ("r", i))]
            else:
                path.append((("l", i), ("r", i)))
            if i + 1 < num_items:
                path += [(("r", i), ("o", i, j)), (("o", i, j), ("l", i + 1))]
        path.append((("r", num_items - 1), target))
        main_b.append(path)

    background_a = []
    background_b = []
    background_layer = []
    for i in range(num_items):
        degree = sum(1 for items in groups if i in items)
        for p in range(degree + 1):
            x = ("x", i, p)
            y = ("y", i, p)
            background_a.append([(x, y)])
            background_b.append([(x, ("l", i)), (("l", i), ("r", i)), (("r", i), y)])
            background_layer.append(i)
    return main_a, main_b, background_a, background_b, background_layer


def loads(paths, demands):
    total = Counter()
    for path, value in zip(paths, demands):
        for arc in path:
            total[arc] += value
    return total


def mlu(paths, demands, capacity):
    return max(loads(paths, demands).values()) / capacity


def smallest_cover(sets, num_items):
    all_items = set(range(num_items))
    for size in range(len(sets) + 1):
        for chosen in itertools.combinations(range(len(sets)), size):
            if set().union(*[sets[j] for j in chosen]) == all_items:
                return size
    return None


def peaks_while_padding(base_loads, paths, chosen, padding_pairs, eta):
    """Largest load after raising the chosen pairs and then 0, 1, ... padding pairs.

    Loads only grow, so the largest load after each step is the larger of
    the previous largest load and the new loads of the arcs just raised.
    """
    current = Counter(base_loads)
    for k in chosen:
        for arc in paths[k]:
            current[arc] += eta
    series = [max(current.values())]
    for k in padding_pairs:
        for arc in paths[k]:
            current[arc] += eta
        series.append(max(series[-1], max(current[arc] for arc in paths[k])))
    return series


def check_family(sets, num_items, setting):
    num_sets = len(sets)
    eta, delta, capacity, padding = parameters(setting, num_sets)
    main_a, main_b, back_a, back_b, _ = build_routes(sets, num_items, padding)
    paths_a = main_a + back_a
    paths_b = main_b + back_b
    num_main = len(main_a)
    nominal = [Fraction(1)] * len(paths_a)
    top = [1 + eta] * len(paths_a)

    assert mlu(paths_a, top, capacity) < 1 and mlu(paths_b, top, capacity) < 1
    assert mlu(paths_a, nominal, capacity) < mlu(paths_b, nominal, capacity)

    base_a = loads(paths_a, nominal)
    base_b = loads(paths_b, nominal)
    # A reversal can only happen on (a, b): every other arc of A carries less
    # than M_B * C + C * delta even at the top of the box. The load of (a, b)
    # does not depend on the background pairs, and raising them only adds
    # load in B, so the background pairs can stay at their nominal demand.
    top_a = loads(paths_a, top)
    other_peak = max(value for arc, value in top_a.items() if arc != ("a", "b"))
    assert other_peak < max(base_b.values()) + capacity * delta
    assert all(("a", "b") not in path for path in back_a)

    cover_size = smallest_cover(sets, num_items)
    padding_pairs = list(range(num_sets, num_main))
    cases = 0
    best = None
    for size in range(num_sets + 1):
        for chosen in itertools.combinations(range(num_sets), size):
            low = min(sum(1 for j in chosen if i in sets[j]) for i in range(num_items))
            series_a = peaks_while_padding(base_a, paths_a, chosen, padding_pairs, eta)
            series_b = peaks_while_padding(base_b, paths_b, chosen, padding_pairs, eta)
            for q, (peak_a, peak_b) in enumerate(zip(series_a, series_b)):
                reversal = peak_a >= peak_b + capacity * delta
                assert reversal == (low + q >= padding + 1), "reversal condition fails"
                if reversal and (best is None or size + q < best):
                    best = size + q
                cases += 1

    expected = None if cover_size is None else padding + cover_size
    assert best == expected, "smallest support differs from h + tau"
    return cases


def families(num_sets, num_items):
    subsets = [
        frozenset(i for i in range(num_items) if mask >> i & 1) for mask in range(1 << num_items)
    ]
    return itertools.product(subsets, repeat=num_sets)


def main():
    total_families = 0
    for setting in FIXED_SETTINGS + MARGIN_SETTINGS:
        count = 0
        cases = 0
        for num_sets, num_items in FAMILY_SHAPES:
            for sets in families(num_sets, num_items):
                cases += check_family(list(sets), num_items, setting)
                count += 1
        total_families += count
        if isinstance(setting, tuple):
            label = "delta = %s, eta = %s" % setting
        else:
            label = setting
        print("%-28s families %d, support cases %d" % (label, count, cases))
    print("all checks passed: %d (family, setting) cases" % total_families)
    return 0


if __name__ == "__main__":
    sys.exit(main())
