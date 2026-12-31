#!/usr/bin/env python3
"""Build the routing pairs (A, B) for every network, seed and A type.

Usage:
    python experiments/03_build_routings.py [--config FILE] [--data-dir DIR]
                                            [--results-dir DIR] [--workers N]

One file per routing pair is written to <results-dir>/routings/. Pairs
that already exist are skipped, so the script can be restarted after an
interruption.
"""

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from msr.config import load_config
from msr.paths import add_common_arguments, routing_dir
from msr.routings import build_routings
from msr.tasks import init_worker, log, routing_jobs


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common_arguments(parser)
    parser.add_argument("--workers", type=int, default=None, help="number of worker processes")
    args = parser.parse_args()

    config = load_config(args.config)
    workers = args.workers or int(config["workers"])
    output_dir = routing_dir(args.results_dir)
    jobs = routing_jobs(config)
    log("building %d routing jobs with %d workers" % (len(jobs), workers))

    failures = 0
    with ProcessPoolExecutor(
        max_workers=workers, initializer=init_worker, initargs=(args.config,)
    ) as pool:
        futures = {}
        for job in jobs:
            future = pool.submit(build_routings, config, args.data_dir, output_dir, *job)
            futures[future] = job
        for future in as_completed(futures):
            network, seed, atype = futures[future]
            label = "%s/s%d/%s" % (network, seed, atype)
            try:
                log("%s: %s" % (label, future.result()))
            except Exception as error:
                failures += 1
                log("%s failed: %r" % (label, error))

    log("finished with %d failed jobs" % failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
