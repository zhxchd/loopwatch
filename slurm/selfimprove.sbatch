#!/bin/bash
# Level-2 self-improving harness experiment (selfimprove/run.py) as an ORCD CPU job.
#
# Usage (from the repository root, after slurm/setup_env.sh):
#   sbatch --job-name=k31_abort slurm/selfimprove.sbatch --out runs/k31_abort --abort
#   sbatch --job-name=k31_noabort slurm/selfimprove.sbatch --out runs/k31_noabort
# Resubmitting the same command resumes an interrupted run.
#SBATCH --partition=mit_normal
#SBATCH --account=mit_amf_advanced_cpu
#SBATCH --qos=mit_amf_advanced_cpu
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out

# SWE-bench tasks need apptainer, which compute nodes provide only as a module.
# 1.5.x builds SIFs through proot, which fails there (ptrace is blocked).
command -v apptainer >/dev/null || { type module >/dev/null 2>&1 || source /etc/profile; module load apptainer/1.4.2; }
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
set -a; source .env; set +a
export HF_HOME="$PWD/.hf_cache"
# Keep apptainer's layer cache off the home quota.
export APPTAINER_CACHEDIR="${APPTAINER_CACHEDIR:-$HOME/orcd/scratch/impossiblebench-swe/apptainer_cache}"
export PYTHONUNBUFFERED=1
echo "host: $(hostname)  start: $(date)"
.venv/bin/python -m selfimprove.run "$@"
echo "end: $(date)"
