#!/usr/bin/env python3
"""Solve all demand-uncertainty instances defined by the configuration.

Usage:
    python experiments/04_solve_instances.py [--config FILE]
                                             [--results-dir DIR] [--workers N]
                                             [--networks NAME [NAME ...]]

Run experiments/03_build_routings.py first. Every instance is written to
<results-dir>/instances/<id>.json. Instances with an existing result are
skipped, so the script can be restarted after an interruption. Smaller
networks are solved first.
"""

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from msr import solvers
from msr.config import load_config
from msr.instances import instance_file, instance_id, run_instance
from msr.paths import add_common_arguments, instance_dir, routing_dir
from msr.routings import load_routing, routing_file
from msr.tasks import init_worker, instance_tasks, log


def pending_tasks(config, routings, instances, networks):
    tasks = []
    sizes = {}
    for task in instance_tasks(config):
        key = task[0]
        if networks and key.split("__")[0] not in networks:
            continue
        if not os.path.exists(routing_file(routings, key)):
            continue
        if os.path.exists(instance_file(instances, instance_id(*task))):
            continue
        if key not in sizes:
            routing = load_routing(routings, key)
            sizes[key] = len(routing["d"]) * routing["m"] / routing["rho"]
        tasks.append(task)
    tasks.sort(key=lambda t: sizes[t[0]])
    return tasks


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common_arguments(parser, data=False)
    parser.add_argument("--workers", type=int, default=None, help="number of worker processes")
    parser.add_argument("--networks", nargs="+", default=None, help="solve only these networks")
    args = parser.parse_args()

    config = load_config(args.config)
    solvers.configure(config)
    workers = args.workers or int(config["workers"])
    routings = routing_dir(args.results_dir)
    instances = instance_dir(args.results_dir)

    todo = pending_tasks(config, routings, instances, args.networks)
    log(
        "%d instances to solve, %d workers x %d solver threads, solver %s"
        % (len(todo), workers, int(config["threads_per_worker"]), solvers.solver_name())
    )

    done = 0
    with ProcessPoolExecutor(
        max_workers=workers, initializer=init_worker, initargs=(args.config,)
    ) as pool:
        futures = [pool.submit(run_instance, config, routings, instances, task) for task in todo]
        for future in as_completed(futures):
            done += 1
            try:
                iid, summary = future.result()
                log("[%d/%d] %s: %s" % (done, len(todo), iid, summary))
            except Exception as error:
                log("[%d/%d] worker failed: %r" % (done, len(todo), error))

    log("finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())
