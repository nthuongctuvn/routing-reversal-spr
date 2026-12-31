#!/usr/bin/env bash
# Install gurobipy into the active Python environment and check the licence.
#
# Gurobi is optional: without it the experiments use HiGHS through SciPy.
# A valid licence file is required. Pass its path as the first argument or
# set GRB_LICENSE_FILE before running the script.
#
# Usage (with the environment activated):
#     bash setup/install_gurobi.sh /path/to/gurobi.lic

set -euo pipefail

if [[ $# -ge 1 ]]; then
    export GRB_LICENSE_FILE="$1"
fi

if [[ -z "${GRB_LICENSE_FILE:-}" || ! -f "${GRB_LICENSE_FILE}" ]]; then
    echo "Licence file not found. Pass its path or set GRB_LICENSE_FILE." >&2
    exit 1
fi

python -m pip install "gurobipy>=11"

python - <<'EOF'
import gurobipy as gp

env = gp.Env(empty=True)
env.setParam("OutputFlag", 0)
env.start()
model = gp.Model(env=env)
x = model.addVars(3000, vtype=gp.GRB.BINARY)
model.addConstr(x.sum() >= 2)
model.setObjective(x.sum())
model.optimize()
print("gurobipy", gp.gurobi.version(), "status", model.Status, "objective", model.ObjVal)
EOF

echo "Add the following line to your shell profile to keep the licence setting:"
echo "    export GRB_LICENSE_FILE=\"${GRB_LICENSE_FILE}\""
