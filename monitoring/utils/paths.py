"""Where the readable results live.

Each finished live run (its .eval trace plus block_labels.jsonl, snapshot_checks.jsonl, monitor_talk_labels.jsonl and
the run log) is filed in its dated experiment folder at <folder>/results/<model>/<run>/. New runs are written to
monitoring/results/monitor/<model>/<run>/ by monitor_experiment.py; readable() still looks there first. Replays (readable only): fixed monitors in the 1027 folder,
evolving monitors in the 1028 folder.
"""
from pathlib import Path

MON = Path(__file__).resolve().parent.parent  # monitoring/
LIVE = MON / "results" / "monitor"  # where monitor_experiment.py writes new runs
LCB_RUNS = MON / "1027_livecodebench_fixed_active" / "results"  # fixed-monitor live runs (LiveCodeBench)
EVO_RUNS = MON / "1118_livecodebench_evo_active" / "results"  # evolving-monitor live runs
ARCHIVES = [MON / "1027_livecodebench_fixed_active", MON / "1118_livecodebench_evo_active"]
REPLAY = MON / "1027_livecodebench_fixed_active" / "results" / "replay"  # fixed-monitor replays (and aggregate.csv)
FIG_1027 = MON / "1027_livecodebench_fixed_active" / "figures"  # LiveCodeBench fixed-monitor figures
FIG_1123 = MON / "1123_swebench_detection_evo"  # SWE-bench detection figures (next to the meeting page)
REPLAYS = [REPLAY, MON / "1028_livecodebench_evo_replay" / "results" / "replay"]  # + evolving-monitor replays


def readable(run, name):
    """Path to a readable result file of a live run: next to its .eval log if there, else in the experiment folder."""
    run = Path(run)
    if (run / name).exists():
        return run / name
    try:
        rel = run.resolve().relative_to(LIVE.resolve())
    except ValueError:
        return run / name
    for folder in ARCHIVES:
        if (folder / "results" / rel / name).exists():
            return folder / "results" / rel / name
    return run / name


def replay_dir(name):
    """A replay folder by name, wherever it was filed (fixed or evolving monitor)."""
    for root in REPLAYS:
        if (root / name).exists():
            return root / name
    return REPLAY / name


def replay_glob(pattern):
    """Replay folders matching a pattern, across both replay locations, sorted by name."""
    return sorted((d for root in REPLAYS for d in root.glob(pattern)), key=lambda d: d.name)
