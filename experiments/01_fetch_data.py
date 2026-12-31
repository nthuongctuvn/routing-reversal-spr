#!/usr/bin/env python3
"""Download the SNDlib networks listed in the configuration.

Usage:
    python experiments/01_fetch_data.py [--config FILE] [--data-dir DIR]

If the download fails, place the native SNDlib files (<name>.txt) in the
data folder by hand.
"""

import argparse
import sys

from msr.config import load_config
from msr.paths import add_common_arguments
from msr.sndlib import download_networks
from msr.tasks import log


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    add_common_arguments(parser, results=False)
    args = parser.parse_args()

    config = load_config(args.config)
    missing = download_networks(args.data_dir, config["networks"], log=log)
    if missing:
        log("missing networks: " + ", ".join(missing))
        log("download the native files manually into " + args.data_dir)
        return 1
    log("all networks are available in " + args.data_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
