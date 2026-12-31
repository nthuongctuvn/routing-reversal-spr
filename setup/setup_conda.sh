#!/usr/bin/env bash
# Create the conda environment "msr" and install the msr package into it.
#
# Usage (from the repository root):
#     bash setup/setup_conda.sh
#     conda activate msr

set -euo pipefail

ENV_NAME="msr"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if conda env list | awk '{print $1}' | grep -qx "${ENV_NAME}"; then
    conda env update --name "${ENV_NAME}" --file "${REPO_ROOT}/environment.yml"
else
    conda env create --name "${ENV_NAME}" --file "${REPO_ROOT}/environment.yml"
fi

conda run --name "${ENV_NAME}" python -m pip install --editable "${REPO_ROOT}"

echo "Environment ready. Activate it with: conda activate ${ENV_NAME}"
