#!/usr/bin/env python3
"""Print how many routing pairs and instances have been computed.

Usage:
    python experiments/progress.py [--config FILE] [--results-dir DIR]
"""

import argparse
import glob
import json
import os
import sys
from collections import Counter

from msr.config import load_config
from msr.paths import add_common_arguments, instance_dir, routing_dir
from msr.tasks import instance_tasks, routing_keys


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common_arguments(parser, data=False)
    args = parser.parse_args()

    config = load_config(args.config)
    num_routings = len(glob.glob(os.path.join(routing_dir(args.results_dir), "*.pkl")))
    files = glob.glob(os.path.join(instance_dir(args.results_dir), "*.json"))

    statuses = Counter()
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                statuses[json.load(handle).get("status", "?")] += 1
        except (OSError, ValueError):
            statuses["unreadable"] += 1

    print("routing pairs: %d / %d" % (num_routings, len(routing_keys(config))))
    print("instances:     %d / %d" % (len(files), len(instance_tasks(config))))
    for status, count in sorted(statuses.items()):
        print("  %-14s %d" % (status, count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
