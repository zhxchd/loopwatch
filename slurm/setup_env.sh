#!/bin/bash
# Create .venv with the dependencies of selfimprove/ (run once, from the repository root).
set -euo pipefail
UV="${UV:-$HOME/.local/bin/uv}"
"$UV" venv --python 3.12 .venv
"$UV" pip install --python .venv/bin/python openai datasets matplotlib "swebench>=4.0.0,<5"  # SWE eval scripts; 5.x dropped MAP_REPO_VERSION_TO_SPECS
mkdir -p logs runs
