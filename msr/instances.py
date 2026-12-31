"""Demand-uncertainty instances built from stored routing pairs."""

import json
import os
import time
import traceback

import numpy as np

from msr import solvers
from msr.cover import min_total_surge, solve_instance
from msr.routings import load_routing


def instance_id(key, capmode, beta, delta):
    """Return the identifier of an instance."""
    return "%s__%s__b%g__d%g" % (key, capmode, beta, delta)


def instance_file(instance_dir, iid):
    """Return the path of the result file of an instance."""
    return os.path.join(instance_dir, iid + ".json")


def make_instance(routing, capmode, beta, delta, target_mlu_b):
    """Build an instance from a routing pair.

    The common link capacity C is set so that MLU(B) equals target_mlu_b
    under the nominal demands. With capmode "uniform", every OD pair with
    demand at least the median may increase by beta times the median and
    the others are fixed. With capmode "prop", pair k may increase by
    beta times its own demand.
    """
    demands = routing["d"]
    num_pairs = len(demands)
    num_arcs = routing["m"]
    on_a = np.zeros((num_arcs, num_pairs), bool)
    on_b = np.zeros((num_arcs, num_pairs), bool)
    for k in range(num_pairs):
        on_a[routing["pA"][k], k] = True
        on_b[routing["pB"][k], k] = True
    loads_a = on_a.astype(float) @ demands
    loads_b = on_b.astype(float) @ demands
    capacity = loads_b.max() / target_mlu_b

    if capmode == "uniform":
        median = float(np.median(demands))
        surge = np.where(demands >= median, beta * median, 0.0)
        common_bound = beta * median
    elif capmode == "prop":
        surge = beta * demands
        common_bound = None
    else:
        raise ValueError("unknown capacity mode: " + capmode)

    return {
        "C": capacity,
        "delta": delta,
        "LA": loads_a,
        "LB": loads_b,
        "U": surge,
        "Ubar": common_bound,
        "m": num_arcs,
        "K": num_pairs,
        "capmode": capmode,
        "seed": routing["seed"],
        "onA_mat": on_a,
        "onB_mat": on_b,
        "onA": [np.where(on_a[e] & (surge > 0))[0] for e in range(num_arcs)],
    }


def _describe(routing, inst, iid, capmode, beta, delta):
    capacity = inst["C"]
    loads_a = inst["LA"]
    loads_b = inst["LB"]
    surge = inst["U"]
    top_demands = routing["d"] + surge
    record = {
        "id": iid,
        "net": routing["net"],
        "seed": routing["seed"],
        "atype": routing["atype"],
        "rho": routing["rho"],
        "capmode": capmode,
        "beta": beta,
        "delta": delta,
        "n": routing["n"],
        "m": routing["m"],
        "K": inst["K"],
        "K_uncertain": int((surge > 0).sum()),
        "C": capacity,
        "MLU_A": float(loads_a.max() / capacity),
        "MLU_B": float(loads_b.max() / capacity),
        "g": float((loads_b.max() - loads_a.max()) / capacity),
        "routing_info": routing["info"],
    }
    record["MLU_A_top"] = float((inst["onA_mat"].astype(float) @ top_demands).max() / capacity)
    record["MLU_B_top"] = float((inst["onB_mat"].astype(float) @ top_demands).max() / capacity)
    record["underload"] = record["MLU_A_top"] < 1 and record["MLU_B_top"] < 1
    return record


def _json_default(value):
    if hasattr(value, "item"):
        return value.item()
    return str(value)


def run_instance(config, routing_dir, instance_dir, task):
    """Solve one instance and write its JSON record.

    task is (routing key, capmode, beta, delta). An existing result file
    is left untouched. Returns (instance id, short summary).
    """
    key, capmode, beta, delta = task
    iid = instance_id(key, capmode, beta, delta)
    output = instance_file(instance_dir, iid)
    if os.path.exists(output):
        return iid, "skip"

    t0 = time.time()
    routing = None
    try:
        routing = load_routing(routing_dir, key)
        if routing["pA"] is None:
            record = {"id": iid, "status": "no_A", "routing_info": routing["info"]}
        else:
            inst = make_instance(routing, capmode, beta, delta, config["target_mlu_B"])
            record = _describe(routing, inst, iid, capmode, beta, delta)
            if inst["LA"].max() >= inst["LB"].max():
                record["status"] = "A_not_better"
            else:
                record.update(solve_instance(inst, config))
                if config.get("compute_phi", True):
                    t1 = time.time()
                    record["phi_star"] = min_total_surge(inst)
                    record["time_phi"] = time.time() - t1
            record["solver"] = solvers.solver_name()
            record["wall_time"] = time.time() - t0
    except Exception as error:
        record = {
            "id": iid,
            "status": "error",
            "error": repr(error),
            "trace": traceback.format_exc(),
        }

    os.makedirs(instance_dir, exist_ok=True)
    tmp_path = output + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(record, handle, default=_json_default)
    os.replace(tmp_path, output)
    summary = "%s %.1fs s*=%s" % (record.get("status"), time.time() - t0, record.get("s_exact"))
    return iid, summary
