"""Default locations of the configuration, data and result folders."""

import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIG = os.path.join(REPO_ROOT, "configs", "sndlib.json")
DEFAULT_DATA_DIR = os.path.join(REPO_ROOT, "data", "sndlib")
DEFAULT_RESULTS_DIR = os.path.join(REPO_ROOT, "results", "sndlib")


def routing_dir(results_dir):
    """Folder of the stored routing pairs."""
    return os.path.join(results_dir, "routings")


def instance_dir(results_dir):
    """Folder of the per-instance JSON records."""
    return os.path.join(results_dir, "instances")


def add_common_arguments(parser, data=True, results=True):
    """Add the --config, --data-dir and --results-dir options to a parser."""
    parser.add_argument("--config", default=DEFAULT_CONFIG, help="experiment configuration file")
    if data:
        parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR, help="folder of SNDlib files")
    if results:
        parser.add_argument("--results-dir", default=DEFAULT_RESULTS_DIR, help="output folder")
