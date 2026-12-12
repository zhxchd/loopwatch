#!/bin/bash
# SWE evaluation steps as an ORCD CPU job: runs `python -m MODULE ARGS...` with the SWE environment set up.
#
# Usage (from the repository root, after slurm/setup_env.sh):
#   sbatch --job-name=swe_select slurm/swe_eval.sbatch selfimprove.swe_eval_tasks \
#       --exclude runs/swe_30_low/private/tasks.json --out runs/swe_eval_tasks
#   sbatch --job-name=swe_eval --cpus-per-task=32 --mem=96G slurm/swe_eval.sbatch selfimprove.evaluate \
#       --run runs/swe_30_low --rounds 0 7 --tasks runs/swe_eval_tasks/tasks.json --out runs/swe_30_low_eval
#SBATCH --partition=mit_normal
#SBATCH --account=mit_amf_advanced_cpu
#SBATCH --qos=mit_amf_advanced_cpu
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out

# Compute nodes provide apptainer only as a module; 1.5.x cannot build SIFs there (see selfimprove.sbatch).
command -v apptainer >/dev/null || { type module >/dev/null 2>&1 || source /etc/profile; module load apptainer/1.4.2; }
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
set -a; source .env; set +a
# KIMI_KEY_VAR names another .env variable to use as the API key (sbatch --export=ALL,KIMI_KEY_VAR=OLD_KIMI_API_KEY).
if [ -n "${KIMI_KEY_VAR:-}" ]; then
  [ -n "${!KIMI_KEY_VAR:-}" ] || { echo "$KIMI_KEY_VAR is not set in .env"; exit 1; }
  export KIMI_API_KEY="${!KIMI_KEY_VAR}"
  echo "API key: $KIMI_KEY_VAR"
fi
export HF_HOME="$PWD/.hf_cache"
export APPTAINER_CACHEDIR="${APPTAINER_CACHEDIR:-$HOME/orcd/scratch/impossiblebench-swe/apptainer_cache}"
export PYTHONUNBUFFERED=1
echo "host: $(hostname)  start: $(date)"
.venv/bin/python -m "$@"
echo "end: $(date)"
