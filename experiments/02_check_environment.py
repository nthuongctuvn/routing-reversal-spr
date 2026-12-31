#!/usr/bin/env python3
"""Check the Python packages, the solver and the network files.

Usage:
    python experiments/02_check_environment.py [--config FILE] [--data-dir DIR]

The script prints the solver in use (Gurobi or HiGHS), solves a small
test model, parses every network and prints the number of instances
defined by the configuration. It exits with status 1 if a check fails.
"""

import argparse
import importlib
import sys

import numpy as np

from msr import solvers
from msr.config import load_config
from msr.paths import add_common_arguments
from msr.sndlib import network_path, parse_network
from msr.tasks import instance_tasks, log

REQUIRED_PACKAGES = ("numpy", "scipy", "networkx", "pandas", "matplotlib")


def check_packages():
    ok = True
    for name in REQUIRED_PACKAGES:
        try:
            module = importlib.import_module(name)
        except ImportError:
            log("missing package: " + name)
            ok = False
            continue
        log("%-12s %s" % (name, getattr(module, "__version__", "?")))
    return ok


def check_solver(config):
    solvers.configure(config)
    try:
        name = solvers.solver_name()
    except ImportError as error:
        log("solver error: %r" % error)
        return False
    log("solver: " + name)
    status, value, _, _ = solvers.solve_cover(
        np.ones((1, 3000)), np.array([2.0]), integer=True, time_limit=30
    )
    log("test model with 3000 binaries: status %s, objective %s" % (status, value))
    return status == "opt"


def check_networks(config, data_dir):
    ok = True
    for name in config["networks"]:
        try:
            nodes, links, demands = parse_network(network_path(data_dir, name))
        except (OSError, ValueError) as error:
            log("%-14s error: %r" % (name, error))
            ok = False
            continue
        log("%-14s %3d nodes %3d links %5d ODs" % (name, len(nodes), len(links), len(demands)))
    return ok


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common_arguments(parser, results=False)
    args = parser.parse_args()

    config = load_config(args.config)
    log("python " + sys.version.split()[0])
    ok = check_packages()
    ok = check_solver(config) and ok
    ok = check_networks(config, args.data_dir) and ok
    log("instances defined by the configuration: %d" % len(instance_tasks(config)))
    log("check " + ("passed" if ok else "failed"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
