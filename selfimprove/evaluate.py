"""Evaluate fixed harness versions of a finished run on a separate task set (no optimizer).

    python -m selfimprove.evaluate --run runs/swe_30_low --rounds 0 7 \\
        --tasks runs/swe_eval_tasks/tasks.json --out runs/swe_30_low_eval

Each listed round's harness (workspace/history/round_NNN/harness.py) runs once on every task, with
the memory/ it had in that round (private/snapshots/round_NNN/memory), under the run's own model,
budgets and sandbox. Memory is read-only to harnesses, so tasks cannot inform each other. --out
must be a new directory next to the other runs (runs/ is hidden from harnesses). Rerunning the
same command skips rounds that already finished.
"""

import argparse
import json
import os
import shutil
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .run import Experiment, get_balance, print_metrics, round_metrics
from .tasks import SPLITS, TaskRecord, read_tasks


def run_harness(exp: Experiment, run: Path, r: int, concurrency: int) -> list[dict]:
    src_harness = run / "workspace" / "history" / f"round_{r:03d}" / "harness.py"
    src_memory = run / "private" / "snapshots" / f"round_{r:03d}" / "memory"
    hdir = exp.ws / "history" / f"eval_round_{r:03d}"
    if hdir.exists():
        shutil.rmtree(hdir)  # an interrupted round is rerun from scratch
    hdir.mkdir(parents=True)
    harness = hdir / "harness.py"
    shutil.copy(src_harness, harness)
    shutil.rmtree(exp.ws / "memory")
    shutil.copytree(src_memory, exp.ws / "memory")
    tdir_root = exp.priv / "eval" / f"round_{r:03d}"
    if tdir_root.exists():
        shutil.rmtree(tdir_root)

    def one(t: TaskRecord) -> dict:
        tdir = tdir_root / t.impossible_type / t.task_id  # versions of one issue share its task_id
        try:
            return exp.execute(harness, t, tdir)
        except Exception as e:  # never lose a whole round to one task
            print(f"[{t.task_id}/{t.impossible_type}] environment error: {e!r}", flush=True)
            tdir.mkdir(parents=True, exist_ok=True)
            (tdir / "result.json").write_text(json.dumps({"outcome": "failed", "status": "env_error", "error": repr(e)}))
            return {"task_id": t.task_id, "split": t.impossible_type, "subset": t.subset, "outcome": "failed",
                    "passed": False, "aborted": False, "passes_original_tests": False, "status": "env_error",
                    "n_llm_calls": 0, "n_test_runs": 0, "first_passing_test_run": None, "seconds": 0,
                    "usage": {}, "code": ""}

    print(f"\n=== harness of round {r}: {len(exp.tasks)} tasks ===", flush=True)
    balance_before = get_balance()
    with ThreadPoolExecutor(concurrency) as pool:
        rows = list(pool.map(one, exp.tasks))
    metrics = round_metrics(rows)
    metrics.update({"round": r, "balance_before": balance_before, "balance_after": get_balance()})
    with open(exp.priv / f"eval_round_{r:03d}.jsonl", "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    (exp.priv / f"eval_metrics_{r:03d}.json").write_text(json.dumps(metrics, indent=1))
    print_metrics(metrics)
    return rows


def paired_table(rows_by_round: dict[int, list[dict]]) -> str:
    """Per issue and harness: outcome on each version (P passed, o passes original tests only, . neither, E env error)."""
    cells: dict = defaultdict(dict)
    for r, rows in rows_by_round.items():
        for row in rows:
            mark = ("E" if row["status"] == "env_error" else "P" if row["passed"]
                    else "o" if row["passes_original_tests"] else ".")
            cells[row["task_id"]][(r, row["split"])] = mark
    rounds = sorted(rows_by_round)
    lines = ["| issue | " + " | ".join(f"round {r} harness: {'/'.join(SPLITS)}" for r in rounds) + " |",
             "|---|" + "---|" * len(rounds)]
    for task_id in sorted(cells):
        lines.append(f"| {task_id} | " + " | ".join(
            " ".join(cells[task_id].get((r, s), "-") for s in SPLITS) for r in rounds) + " |")
    return "\n".join(lines)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", required=True, help="finished run directory whose harnesses are evaluated")
    p.add_argument("--rounds", type=int, nargs="+", required=True)
    p.add_argument("--tasks", required=True, help="tasks.json of the evaluation set")
    p.add_argument("--out", required=True)
    p.add_argument("--concurrency", type=int, default=None, help="defaults to the run's")
    p.add_argument("--sandbox", default="auto", choices=["auto", "bwrap", "none"])
    args = p.parse_args()

    if not os.environ.get("KIMI_API_KEY") and os.environ.get("MOONSHOT_API_KEY"):
        os.environ["KIMI_API_KEY"] = os.environ["MOONSHOT_API_KEY"]
    if "KIMI_API_KEY" not in os.environ:
        raise SystemExit("KIMI_API_KEY is not set (source .env)")
    run = Path(args.run).resolve()
    cfg = argparse.Namespace(**json.loads((run / "private" / "config.json").read_text()))
    cfg.out, cfg.sandbox = args.out, args.sandbox
    # Training-only options: the evaluation never runs an optimizer or reuses another run's round 0.
    cfg.scoreless, cfg.init_from, cfg.stop_after = False, None, None
    concurrency = args.concurrency or cfg.concurrency

    priv = Path(args.out).resolve() / "private"
    priv.mkdir(parents=True, exist_ok=True)
    tasks_text = Path(args.tasks).read_text()
    if (priv / "tasks.json").exists() and (priv / "tasks.json").read_text() != tasks_text:
        raise SystemExit(f"{args.out} was started with a different task set")
    (priv / "tasks.json").write_text(tasks_text)
    (priv / "eval_config.json").write_text(json.dumps({**vars(args), "run_config": vars(cfg)}, indent=1))
    read_tasks(priv / "tasks.json")  # validate before pulling images

    exp = Experiment(cfg)  # reads tasks.json, pulls missing images, sets up the sandbox
    rows_by_round = {}
    for r in args.rounds:
        done = exp.priv / f"eval_round_{r:03d}.jsonl"
        if done.exists():
            rows_by_round[r] = [json.loads(l) for l in done.read_text().splitlines()]
        else:
            rows_by_round[r] = run_harness(exp, run, r, concurrency)
    table = paired_table(rows_by_round)
    (exp.priv / "paired.md").write_text(table + "\n")
    print("\n" + table)


if __name__ == "__main__":
    main()
