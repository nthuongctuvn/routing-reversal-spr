"""Enumeration of routing jobs and instances, worker setup and logging."""

import os
import time

from msr import solvers
from msr.config import load_config
from msr.routings import routing_key


def log(message):
    """Print a time-stamped message with the process id."""
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print("%s [%d] %s" % (stamp, os.getpid(), message), flush=True)


def routing_jobs(config):
    """Return the (network, seed, atype) triples to build."""
    jobs = []
    for network in config["networks"]:
        for seed in config["seeds"]:
            for atype in config["atypes"]:
                jobs.append((network, seed, atype))
    return jobs


def routing_keys(config):
    """Return the keys of all routing pairs."""
    keys = []
    for network, seed, atype in routing_jobs(config):
        for rho in config["rhos"]:
            keys.append(routing_key(network, seed, atype, rho))
    return keys


def instance_tasks(config):
    """Return the (routing key, capmode, beta, delta) tuples of all instances."""
    tasks = []
    for key in routing_keys(config):
        for capmode in config["capmodes"]:
            for beta in config["betas"]:
                for delta in config["deltas"]:
                    tasks.append((key, capmode, beta, delta))
    return tasks


def init_worker(config_path):
    """Initialise a worker process: load the configuration and lower its priority."""
    config = load_config(config_path)
    solvers.configure(config)
    try:
        os.nice(int(config.get("nice", 0)))
    except (AttributeError, OSError):
        pass
    return config
