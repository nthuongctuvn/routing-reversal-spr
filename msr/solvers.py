"""Linear and mixed-integer programs, solved with Gurobi or HiGHS.

Gurobi is used when gurobipy can be imported and the configuration does
not force HiGHS. HiGHS is accessed through scipy.optimize.milp.
"""

import importlib.util

import numpy as np
import scipy.sparse as sp
from scipy.optimize import Bounds, LinearConstraint, milp

_SETTINGS = {"solver": "auto", "threads": 1, "soft_mem_gb": None}
_GUROBI_ENV = None


def configure(config):
    """Set the solver choice and resource limits for this process."""
    global _GUROBI_ENV
    _SETTINGS["solver"] = config.get("solver", "auto")
    _SETTINGS["threads"] = int(config.get("threads_per_worker", 1))
    _SETTINGS["soft_mem_gb"] = config.get("soft_mem_gb")
    _GUROBI_ENV = None


def solver_name():
    """Return "gurobi" or "highs" according to the configuration."""
    if _SETTINGS["solver"] == "highs":
        return "highs"
    if importlib.util.find_spec("gurobipy") is not None:
        return "gurobi"
    if _SETTINGS["solver"] == "gurobi":
        raise ImportError("gurobipy is not installed")
    return "highs"


def gurobi_env():
    """Return a silent Gurobi environment shared by all models of the process."""
    global _GUROBI_ENV
    if _GUROBI_ENV is None:
        import gurobipy as gp

        env = gp.Env(empty=True)
        env.setParam("OutputFlag", 0)
        env.setParam("Threads", _SETTINGS["threads"])
        if _SETTINGS["soft_mem_gb"]:
            env.setParam("SoftMemLimit", float(_SETTINGS["soft_mem_gb"]))
        env.start()
        _GUROBI_ENV = env
    return _GUROBI_ENV


def _solve_cover_gurobi(matrix, rhs, cost, integer, time_limit, cutoff):
    import gurobipy as gp
    from gurobipy import GRB

    num_cols = matrix.shape[1]
    model = gp.Model(env=gurobi_env())
    vtype = GRB.BINARY if integer else GRB.CONTINUOUS
    x = model.addMVar(num_cols, lb=0.0, ub=1.0, vtype=vtype)
    model.addConstr(sp.csr_matrix(matrix) @ x >= rhs)
    model.setObjective(cost @ x, GRB.MINIMIZE)
    model.Params.TimeLimit = time_limit
    if integer and cutoff is not None:
        model.Params.Cutoff = cutoff
    model.optimize()
    status = model.Status
    if status == GRB.OPTIMAL:
        bound = model.ObjBound if integer else model.ObjVal
        return "opt", model.ObjVal, bound, x.X
    if status == GRB.CUTOFF:
        return "cutoff", None, cutoff, None
    if status in (GRB.INFEASIBLE, GRB.INF_OR_UNBD):
        return "infeas", None, None, None
    if status == GRB.TIME_LIMIT:
        if model.SolCount > 0:
            return "time", model.ObjVal, model.ObjBound, x.X
        return "time", None, model.ObjBound, None
    return "other%d" % status, None, None, None


def _solve_cover_highs(matrix, rhs, cost, integer, time_limit):
    num_cols = matrix.shape[1]
    integrality = np.ones(num_cols) if integer else np.zeros(num_cols)
    result = milp(
        cost,
        constraints=LinearConstraint(matrix, lb=rhs, ub=np.inf),
        integrality=integrality,
        bounds=Bounds(0, 1),
        options={"time_limit": time_limit, "disp": False},
    )
    bound = getattr(result, "mip_dual_bound", None)
    if result.status == 0:
        return "opt", result.fun, (bound if bound is not None else result.fun), result.x
    if result.status == 2:
        return "infeas", None, None, None
    if result.status == 1:
        if result.x is not None:
            return "time", result.fun, bound, result.x
        return "time", None, bound, None
    return "other%d" % result.status, None, None, None


def solve_cover(matrix, rhs, cost=None, integer=True, time_limit=60.0, cutoff=None):
    """Solve min cost.x subject to matrix x >= rhs and 0 <= x <= 1.

    With integer=True the variables are binary. Returns a tuple
    (status, objective, bound, x) where status is one of "opt", "time",
    "infeas", "cutoff" or "other<code>".
    """
    if cost is None:
        cost = np.ones(matrix.shape[1])
    if solver_name() == "gurobi":
        return _solve_cover_gurobi(matrix, rhs, cost, integer, time_limit, cutoff)
    return _solve_cover_highs(matrix, rhs, cost, integer, time_limit)


def solve_path_selection(cost, load_matrix, capacity, choice_matrix, time_limit):
    """Choose exactly one candidate path per OD pair at minimum cost.

    load_matrix @ x <= capacity bounds every arc load and
    choice_matrix @ x == 1 selects one path per OD pair. Returns
    (x, status) with x set to None when no feasible solution was found.
    """
    num_vars = len(cost)
    if solver_name() == "gurobi":
        import gurobipy as gp
        from gurobipy import GRB

        model = gp.Model(env=gurobi_env())
        x = model.addMVar(num_vars, vtype=GRB.BINARY)
        model.addConstr(load_matrix @ x <= capacity)
        model.addConstr(choice_matrix @ x == 1)
        model.setObjective(cost @ x, GRB.MINIMIZE)
        model.Params.TimeLimit = time_limit
        model.optimize()
        if model.SolCount == 0:
            return None, "status%d" % model.Status
        status = "opt" if model.Status == GRB.OPTIMAL else "time"
        return x.X, status

    result = milp(
        cost,
        constraints=[
            LinearConstraint(load_matrix, -np.inf, capacity),
            LinearConstraint(choice_matrix, 1, 1),
        ],
        integrality=np.ones(num_vars),
        bounds=Bounds(0, 1),
        options={"time_limit": time_limit},
    )
    if result.x is None:
        return None, "status%d" % result.status
    status = "opt" if result.status == 0 else "time"
    return result.x, status
