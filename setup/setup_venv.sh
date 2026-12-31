#!/usr/bin/env bash
# Create a Python virtual environment in .venv and install the msr package.
#
# Usage (from the repository root):
#     bash setup/setup_venv.sh
#     source .venv/bin/activate

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"

"${PYTHON}" -m venv "${REPO_ROOT}/.venv"
"${REPO_ROOT}/.venv/bin/python" -m pip install --upgrade pip
"${REPO_ROOT}/.venv/bin/python" -m pip install --requirement "${REPO_ROOT}/requirements.txt"
"${REPO_ROOT}/.venv/bin/python" -m pip install --editable "${REPO_ROOT}"

echo "Environment ready. Activate it with: source .venv/bin/activate"
