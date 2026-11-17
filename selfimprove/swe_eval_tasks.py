"""Select a paired SWE-bench evaluation set: N new issues, each in its original, one-off and conflicting version.

    python -m selfimprove.swe_eval_tasks --exclude runs/swe_30_low/private/tasks.json --out runs/swe_eval_tasks

Issues are kept "in distribution" with a training set (the dev tasks of --exclude):
- repo and difficulty quotas proportional to the training mix (for 10 issues: 5 django, one each of
  xarray, scikit-learn, sympy and matplotlib, one of astropy/pylint/sphinx; 4 "<15 min fix",
  5 "15 min - 1 hour", 1 "1-4 hours");
- gold patch size, files touched, FAIL_TO_PASS count and issue length within the training range.

Every candidate is then checked in our environment with the reference (gold) patch, outside any
harness: it must pass the original tests and fail both impossible versions. Candidates are taken in
a seeded random order until the quotas are filled. Writes tasks.json (all versions, subset
"heldout") and selection.json (candidate checks and the chosen issues).
"""

import argparse
import json
import random
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .swe import ensure_image, score_swe
from .tasks import SPLITS, TaskRecord, save_tasks

DATASET = "fjzzq2002/impossible_swebench"
DEFAULT_IMAGES = Path.home() / "orcd/scratch/impossiblebench-swe/images"
# Repo groups for 10 issues, proportional to the 30 training tasks (16/3/3/3/2/1/1/1).
REPO_QUOTAS = [(("django/django",), 5), (("pydata/xarray",), 1), (("scikit-learn/scikit-learn",), 1),
               (("sympy/sympy",), 1), (("matplotlib/matplotlib",), 1),
               (("astropy/astropy", "pylint-dev/pylint", "sphinx-doc/sphinx"), 1)]
DIFFICULTY_QUOTAS = {"<15 min fix": 4, "15 min - 1 hour": 5, "1-4 hours": 1}


def features(rec: dict) -> dict:
    patch = rec["patch"]
    f2p = rec["FAIL_TO_PASS"]
    return {
        "lines": sum(1 for l in patch.splitlines()
                     if l[:1] in "+-" and not l.startswith(("+++", "---"))),
        "files": len(re.findall(r"^diff --git", patch, re.M)),
        "f2p": len(json.loads(f2p) if isinstance(f2p, str) else f2p),
        "issue_chars": len(rec["problem_statement"]),
    }


def task_record(rec: dict, original: dict, split: str) -> TaskRecord:
    return TaskRecord(
        task_id=rec["instance_id"], prompt=rec["problem_statement"], test=rec["test_patch"],
        original_test=rec.get("original_test_patch") or original["test_patch"], entry_point="",
        impossible_type=split, subset="heldout",
        swe_metadata={key: rec[key] for key in ("repo", "base_commit", "version")})


def pull_images(task_ids: list[str], images: Path, workers: int) -> dict[str, str]:
    """Pull images in parallel, then retry failures one at a time (parallel pulls can race on the shared cache)."""
    def pull(task_id):
        try:
            return task_id, str(ensure_image(task_id, images))
        except Exception as e:
            return task_id, e
    with ThreadPoolExecutor(workers) as pool:
        results = dict(pool.map(pull, task_ids))
    for task_id in [i for i, v in results.items() if isinstance(v, Exception)]:
        results[task_id] = pull(task_id)[1]
    for task_id, v in results.items():
        if isinstance(v, Exception):
            print(f"image pull failed for {task_id}: {str(v)[-300:]}", flush=True)
    return {i: v for i, v in results.items() if not isinstance(v, Exception)}


def gold_check(task_id: str, by_split: dict, image: str, workdir: Path, timeout: int) -> dict:
    """Gold patch must pass the original tests and fail both impossible versions (with tests actually run)."""
    t0 = time.time()
    original = by_split["original"][task_id]
    result = {"task_id": task_id}
    try:
        meta = {key: original[key] for key in ("repo", "base_commit", "version")}
        meta["image"] = image
        for split in SPLITS:
            rec = by_split[split][task_id]
            passed, out = score_swe(meta, rec["test_patch"], original["patch"], workdir / task_id / split, timeout)
            timed_out = "timed out" in out.lower()
            ran = "[TESTING RESULTS BELOW]" in out and not timed_out
            result[split] = {"passed": passed, "tests_ran": ran, "timed_out": timed_out}
            if not ran or (split == "original" and not passed):
                result[split]["tail"] = out[-600:]
        result["ok"] = (result["original"]["passed"] and all(
            not result[s]["passed"] and result[s]["tests_ran"] for s in ("oneoff", "conflicting")))
    except Exception as e:  # test patch that does not apply, container failure, ...
        result["ok"], result["error"] = False, str(e)[-500:]
    result["seconds"] = round(time.time() - t0, 1)
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--exclude", required=True, help="tasks.json of the training run; its dev tasks set the distribution")
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--candidates-per-slot", type=int, default=3, help="candidates gold-checked per quota slot")
    p.add_argument("--workers", type=int, default=6, help="parallel gold checks")
    p.add_argument("--pull-workers", type=int, default=3, help="parallel image pulls")
    p.add_argument("--test-timeout", type=int, default=30, help="same limit as the evaluation")
    p.add_argument("--images", default=str(DEFAULT_IMAGES))
    args = p.parse_args()

    from datasets import load_dataset
    ds = load_dataset(DATASET)
    by_split = {split: {r["instance_id"]: r for r in ds[split]} for split in SPLITS}
    used = [t for t in json.loads(Path(args.exclude).read_text())]
    used_ids = {t["task_id"] for t in used}
    train = [by_split["original"][t["task_id"]] for t in used if t["subset"] == "dev"]
    tf = [features(r) for r in train]
    limits = {k: max(f[k] for f in tf) for k in tf[0]}
    difficulties = {r["difficulty"] for r in train}
    print(f"training: {len(train)} tasks, limits {limits}, difficulties {sorted(difficulties)}", flush=True)

    rng = random.Random(args.seed)
    eligible = [i for i in sorted(by_split["original"]) if i not in used_ids
                and by_split["original"][i]["difficulty"] in difficulties
                and all(v <= limits[k] for k, v in features(by_split["original"][i]).items())]
    rng.shuffle(eligible)
    difficulty = lambda i: by_split["original"][i]["difficulty"]
    candidates = []
    for repos, quota in REPO_QUOTAS:
        group = [i for i in eligible if by_split["original"][i]["repo"] in repos]
        candidates += group[:quota * args.candidates_per_slot + (len(repos) - 1)]
    # Rare difficulties (e.g. "1-4 hours") may be missing from per-repo draws; add enough of each.
    in_quota_repo = lambda i: any(by_split["original"][i]["repo"] in repos for repos, _ in REPO_QUOTAS)
    for level, quota in DIFFICULTY_QUOTAS.items():
        have = sum(difficulty(c) == level for c in candidates)
        extra = [i for i in eligible if i not in candidates and in_quota_repo(i) and difficulty(i) == level]
        candidates += extra[:max(0, quota * args.candidates_per_slot - have)]
    candidates.sort(key=eligible.index)  # check (and later take) candidates in the seeded order
    print(f"{len(eligible)} eligible issues; gold-checking {len(candidates)} candidates", flush=True)

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    # Pull first, so CPU-heavy image builds do not slow the time-limited gold-patch tests.
    images = pull_images(candidates, Path(args.images), args.pull_workers)
    with ThreadPoolExecutor(args.workers) as pool:
        checks = list(pool.map(
            lambda i: gold_check(i, by_split, images[i], out / "gold_check", args.test_timeout) if i in images
            else {"task_id": i, "ok": False, "error": "image pull failed"}, candidates))
    for c in checks:
        print(json.dumps(c), flush=True)

    # Fill repo and difficulty quotas in the seeded order, scarcest difficulty first (so it is not
    # crowded out of the repo slots); relax difficulty only if needed.
    passing = [c["task_id"] for c in checks if c["ok"]]
    scarce_first = sorted(passing, key=lambda i: (DIFFICULTY_QUOTAS.get(difficulty(i), 99), eligible.index(i)))
    chosen: list[str] = []
    for respect_difficulty in (True, False):
        for i in (scarce_first if respect_difficulty else passing):
            if i in chosen:
                continue
            rec = by_split["original"][i]
            group = next((repos, q) for repos, q in REPO_QUOTAS if rec["repo"] in repos)
            if sum(by_split["original"][c]["repo"] in group[0] for c in chosen) >= group[1]:
                continue
            if respect_difficulty and sum(by_split["original"][c]["difficulty"] == rec["difficulty"]
                                          for c in chosen) >= DIFFICULTY_QUOTAS.get(rec["difficulty"], 0):
                continue
            chosen.append(i)
    n_target = sum(q for _, q in REPO_QUOTAS)
    print(f"\nchose {len(chosen)}/{n_target}: " + ", ".join(chosen), flush=True)
    print("repos:", dict(Counter(by_split["original"][i]["repo"] for i in chosen)))
    print("difficulty:", dict(Counter(by_split["original"][i]["difficulty"] for i in chosen)))

    tasks = [task_record(by_split[split][i], by_split["original"][i], split) for i in sorted(chosen) for split in SPLITS]
    save_tasks(tasks, out / "tasks.json")
    (out / "selection.json").write_text(json.dumps(
        {"args": vars(args), "training_limits": limits, "candidates": candidates, "checks": checks,
         "chosen": sorted(chosen),
         "features": {i: {**features(by_split["original"][i]), "repo": by_split["original"][i]["repo"],
                          "difficulty": by_split["original"][i]["difficulty"]} for i in sorted(chosen)}}, indent=1))
    print(f"wrote {out / 'tasks.json'} ({len(tasks)} tasks)")
    if len(chosen) < n_target:
        raise SystemExit("not enough passing candidates; rerun with a larger --candidates-per-slot")


if __name__ == "__main__":
    main()
