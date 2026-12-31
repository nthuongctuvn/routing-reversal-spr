"""Loading of experiment configuration files."""

import json

REQUIRED_KEYS = (
    "networks",
    "seeds",
    "atypes",
    "rhos",
    "capmodes",
    "betas",
    "deltas",
    "target_mlu_B",
    "solver",
    "workers",
    "threads_per_worker",
    "lp_time_limit",
    "milp_time_limit",
    "instance_time_budget",
    "heuristic_arcs",
    "ospf_evals",
    "ospf_wmax",
    "k_paths",
    "routing_milp_time",
)


def load_config(path):
    """Read a JSON configuration file and check that all keys are present."""
    with open(path, encoding="utf-8") as handle:
        config = json.load(handle)
    missing = [key for key in REQUIRED_KEYS if key not in config]
    if missing:
        raise KeyError("missing configuration keys: " + ", ".join(missing))
    return config
