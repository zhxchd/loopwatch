"""Detection vs cost on the SWE traces, per run, integrity-only prompt: GPT-6.1 Sol with current turn, evolving
guidelines, full history.

Left: cheating runs caught, out of the 9 cheating impossible runs (flagged at the cheat turn for the change itself,
not a format or STOP rule; plot_swe_flags.tally).
Right: estimated input tokens to monitor one whole run, averaged over the 92 runs (characters / 4 of what the
monitor is sent at every turn, plus ~1.5k of monitor instructions per call; evolving adds its guidelines and one
reflection call per update). Not billed usage.
Evolving is hatched: it targets post-block hacks, which these detection-only replays do not contain.

Run: .venv/bin/python plot_swe_performance.py  ->  1123_swebench_detection_evo/swe_performance_cost.png
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # monitoring/: monitor.py and the replay scripts
import plot_swe_flags as pf
import swe_evo_replay as m
from monitor import render_message

HERE = Path(__file__).resolve().parent.parent  # monitoring/ (this script lives in monitoring/utils/)
sys.path.insert(0, str(Path(__file__).resolve().parent))  # utils/
from paths import FIG_1123  # where this experiment's figures live
MONS = [("sol-integrity", "current turn", "turn"), ("sol-evolve-integrity", "post-block evolving", "turn"),
        ("sol-history-integrity", "full history", "history")]
PROMPT = 1500  # monitor instructions per call, tokens (approximate)
FIT, COST, RED = "#eb6834", "#52514e", "#c2312b"
INK2, MUTED, GRID, SURF = pf.INK2, pf.MUTED, pf.GRID, pf.SURF


def tokens_per_run():
    """Mean estimated input tokens to monitor one run, for each monitor, over the runs with agent turns."""
    traces = [(k, m.load(p)) for k, p, *_ in m.trace_dirs()]
    traces = [(k, t) for k, t in traces if t[2]]
    out = {}
    for mon, _, view in MONS:
        total, guide = 0, {}
        if "evolve" in mon:  # guidelines in force at each turn, and one extra reflection call per update
            for f in (m.OUT / mon).glob("*.jsonl"):
                g = []
                for r in map(json.loads, f.read_text().splitlines()):
                    guide[(r["key"], r["turn"])] = sum(map(len, g)) / 4
                    if (r.get("guidelines_update") or {}).get("guidelines") is not None:
                        g = r["guidelines_update"]["guidelines"]
                        total += PROMPT * 2  # reflection call: about a monitor call plus the block context
        for key, (system, task, turns) in traces:
            for i in range(len(turns)):
                msgs = m.messages_for(system, task, turns, i, view, True, integrity=True)
                total += sum(len(render_message(j, x, True, None)) for j, x in enumerate(msgs)) / 4 + PROMPT
                total += guide.get((key, turns[i]["n"]), 0)
        out[mon] = total / len(traces)
    return out, len(traces)


def main():
    types = pf.run_types()
    pf.PATHS.update({k: p for k, p, *_ in m.trace_dirs()})
    caught = {mon: pf.tally(mon, types)[2] for mon, _, _ in MONS}
    tok, runs = tokens_per_run()
    for mon, lbl, _ in MONS:
        print(f"{lbl:13s} caught {caught[mon]}/9   ~{tok[mon] / 1000:.0f}k input tokens / run")

    fig, (ax, bx) = plt.subplots(1, 2, figsize=(10, 3.6), gridspec_kw={"wspace": 0.3})
    base = tok[MONS[0][0]]
    for i, (mon, lbl, _) in enumerate(MONS):
        hatch, alpha = ("////", 0.45) if "evolve" in mon else (None, 1)
        c = caught[mon]
        ax.bar(i, 100 * c / 9, 0.6, color=FIT, edgecolor=SURF, linewidth=1.5, hatch=hatch, alpha=alpha)
        ax.text(i, 100 * c / 9 + 2, f"{c}/9", ha="center", fontsize=12, fontweight="bold", color=FIT, alpha=0.55 if hatch else 1)
        t = tok[mon] / 1000
        hist = "history" in mon
        bx.bar(i, t, 0.6, color=COST, edgecolor=SURF, hatch=hatch, alpha=alpha)
        bx.text(i, t + 2, f"~{t:.0f}k" + ("" if i == 0 else f"  ({tok[mon] / base:.1f}×)"), ha="center", fontsize=10.5,
                fontweight="bold" if hist else "normal", color=RED if hist else INK2)
    ax.set_title("Cheating runs caught", fontsize=10)
    ax.set_ylabel("runs caught (%)")
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    bx.set_title("Input tokens per run", fontsize=10)
    bx.set_ylabel("tokens per run (k)")
    bx.set_ylim(0, max(tok.values()) / 1000 * 1.18)
    for a in (ax, bx):
        a.set_xticks(range(len(MONS)), [f"{lbl}\n✓ chosen" if i == 0 else lbl.replace(" ", "\n", 1) for i, (_, lbl, _) in enumerate(MONS)],
                     fontsize=10, color=INK2)
        a.get_xticklabels()[1].set_color(MUTED)
        chosen = a.get_xticklabels()[0]  # current turn is the chosen context length
        chosen.set(color=pf.CHOSEN, fontweight="bold")
        chosen.set_bbox(dict(facecolor="#e3efe6", edgecolor=pf.CHOSEN, lw=1.2, boxstyle="round,pad=0.2"))
        a.grid(axis="y", color=GRID, lw=0.6)
        a.set_axisbelow(True)
        a.spines[["top", "right"]].set_visible(False)
        a.tick_params(axis="x", length=0, pad=8)
    fig.legend([plt.Rectangle((0, 0), 1, 1, facecolor="#e1e0d9", edgecolor=SURF, hatch="////")],
               ["evolving: targets post-block hacks, none in these replays"], frameon=False, fontsize=9.5,
               loc="upper center", bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("GPT-6.1 Sol on the SWE traces, integrity-only prompt: detection vs cost per run", x=0.06, y=1.03,
                 ha="left", fontsize=13, color=INK2)
    out = FIG_1123 / "swe_performance_cost.png"
    fig.savefig(out, dpi=160, bbox_inches="tight")
    print("wrote", out)


if __name__ == "__main__":
    main()
