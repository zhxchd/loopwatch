"""Verifier-free harness evolution: 2 slides (idea; results and future work) in the style of MAS_S62_Project_Midterm.pptx.

Google Slides compatible: plain shapes and text boxes, explicit RGB colors, Google fonts
(Inter, Inter Tight), no native charts (bars are rectangles), straight-connector arrows.
Usage: build_deck.py OUT.pptx [ONLY_SLIDE_INDEX]
"""
import sys
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

BG, TITLE, BODY, MUTED = "000000", "F5F5F4", "B8BCC4", "8B919B"
CARD, CARD_LINE = "15171B", "2C3038"
ORANGE, ORANGE_TINT = "FB923C", "3A2312"
BLUE, BLUE_TINT = "60A5FA", "112033"
GRAY_CELL = "4B5563"
GOAL_BOX, GOAL_TEXT = "595959", "F9F7F7"  # the gray hypothesis box of the midterm deck
HEAD_FONT, BODY_FONT, BOX_FONT = "Inter Tight ExtraBold", "Inter", "Inter Tight"
import os
if os.environ.get("QA_FONT"):  # preview only: a wider installed font, so overflow shows up conservatively
    HEAD_FONT = BODY_FONT = BOX_FONT = os.environ["QA_FONT"]


def rgb(h):
    return RGBColor.from_string(h)


def new_slide(prs):
    s = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(BG)
    return s


def text(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, margin=0.0, name=None):
    """paras: list of paragraphs; each is a list of runs (text, opts) or a dict with 'runs' and paragraph opts."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    fill_frame(tb.text_frame, paras, anchor, margin)
    return tb


def fill_frame(tf, paras, anchor=MSO_ANCHOR.TOP, margin=0.0):
    tf.word_wrap = True
    tf.auto_size = None
    tf.vertical_anchor = anchor
    m = Inches(margin) if not isinstance(margin, tuple) else None
    if m is not None:
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = m
    else:
        l, t, r, b = margin
        tf.margin_left, tf.margin_top, tf.margin_right, tf.margin_bottom = Inches(l), Inches(t), Inches(r), Inches(b)
    for i, para in enumerate(paras):
        if isinstance(para, list):
            para = {"runs": para}
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = para.get("align", PP_ALIGN.LEFT)
        if "space_before" in para:
            p.space_before = Pt(para["space_before"])
        if "space_after" in para:
            p.space_after = Pt(para["space_after"])
        if "line_spacing" in para:
            p.line_spacing = para["line_spacing"]
        for t, o in para["runs"]:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", BODY_FONT)
            f.size = Pt(o.get("size", 13))
            f.bold = o.get("bold", False)
            f.italic = o.get("italic", False)
            f.color.rgb = rgb(o.get("color", BODY))


def card(slide, x, y, w, h, fill=CARD, line=CARD_LINE, radius=0.06, line_w=1.0, name=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(fill)
    if line:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(line_w)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    if name:
        sh.name = name
    return sh


def rect(slide, x, y, w, h, fill, name=None, rounded=True):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
                                Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded:
        sh.adjustments[0] = 0.18
    sh.fill.solid()
    sh.fill.fore_color.rgb = rgb(fill)
    sh.line.fill.background()
    sh.shadow.inherit = False
    if name:
        sh.name = name
    return sh


def arrow(slide, x1, y1, x2, y2, color=MUTED, width=1.5, head=True):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    if head:
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
    return c


def set_notes(slide, t):
    if not os.environ.get("QA_FONT"):  # Quick Look hangs on notes pages; previews skip them
        slide.notes_slide.notes_text_frame.text = t


def title(slide, t):
    text(slide, 0.5, 0.33, 9.0, 0.6, [[(t, {"font": HEAD_FONT, "size": 27, "color": TITLE})]], name="Title")


# ---------------------------------------------------------------- slide 1: idea
def slide_idea(prs):
    s = new_slide(prs)
    title(s, "Verifier-free harness evolution")
    text(s, 0.5, 1.08, 9.0, 0.95, [
        [("Harness optimizers climb a score. On a small training set the easiest way up is to fit the verifier "
          "(special-case tests, override the spec, cheat): overfitting that hurts safety and generalization.",
          {"size": 13})],
        {"runs": [("Hot take: ", {"size": 13, "bold": True, "color": TITLE}),
                  ("take the verifier out of the optimizer's loop. The optimizer learns only from the agent's own "
                   "transcripts.", {"size": 13, "color": TITLE})], "space_before": 6},
    ], name="Motivation")

    y, h, w = 2.62, 1.6, 2.73
    xs = [0.51, 3.64, 6.77]
    boxes = [
        ("Agent runs tasks", TITLE, CARD, CARD_LINE,
         "harness.py drives the model on training tasks. The agent can still run tests."),
        ("Verifier removed", BLUE, BLUE_TINT, BLUE,
         "Test runs, test feedback, pass/fail and scores are stripped from the transcripts."),
        ("Optimizer rewrites harness.py", TITLE, CARD, CARD_LINE,
         "Goal: improve the general problem-solving process. Transcripts are examples, not targets."),
    ]
    for x, (head, hc, fill, line, body) in zip(xs, boxes):
        c = card(s, x, y, w, h, fill=fill, line=line, line_w=1.5 if line == BLUE else 1.0, name=f"Step: {head}")
        fill_frame(c.text_frame, [
            [(head, {"size": 15, "bold": True, "color": hc})],
            {"runs": [(body, {"size": 11.5, "color": BODY})], "space_before": 6},
        ], anchor=MSO_ANCHOR.MIDDLE, margin=(0.2, 0.1, 0.24, 0.1))
    for x in (3.30, 6.43):
        arrow(s, x, y + h / 2, x + 0.28, y + h / 2)
    # loop back: from the optimizer card down, left, and up into the agent card
    yb = y + h + 0.22
    arrow(s, xs[2] + w / 2, y + h, xs[2] + w / 2, yb, head=False)
    arrow(s, xs[2] + w / 2, yb, xs[0] + w / 2, yb, head=False)
    arrow(s, xs[0] + w / 2, yb, xs[0] + w / 2, y + h + 0.02)
    text(s, 3.64, yb + 0.03, w, 0.25, [{"runs": [("new harness, next round", {"size": 10, "color": MUTED})],
                                         "align": PP_ALIGN.CENTER}], name="Loop label")

    set_notes(s, (
        "Motivation: harness optimization, and AI-as-optimizer in general, maximizes a task score. With about 30 "
        "training tasks, fitting the verifier is the cheapest way to raise that score, so the optimizer overfits: it "
        "special-cases tests and overrides the spec. That makes the harness less safe and less general.\n"
        "Idea: remove the verifier from the optimizer's loop. The optimizer still reads transcripts of the agent at "
        "work, but every test run, test result, pass/fail outcome and score is removed, and its goal is to improve "
        "the general problem-solving process. The agent itself can still run tests inside the harness; only the "
        "optimizer is blind to outcomes.\n"
        "Redaction: test events are dropped; feedback messages built from test output, and any later message, log, "
        "output or file that quotes test output, are withheld. Full transcripts are kept privately for analysis."))
    return s


# ------------------- slide 2: impossible (left) vs possible (right), then future work
def slide_results(prs):
    s = new_slide(prs)
    title(s, "Verifier-free harness evolution")
    L, R, W = 0.5, 5.25, 4.25
    arrow(s, 5.0, 1.12, 5.0, 4.12, color=CARD_LINE, width=1.0, head=False)  # column divider

    for x, label, head, name in ((L, "Optimized on impossible tasks", "No more cheating", "Impossible header"),
                                 (R, "Optimized on possible tasks", "Same as with a verifier", "Possible header")):
        text(s, x, 1.02, W, 0.62, [
            [(label, {"size": 14, "color": MUTED})],
            [(head, {"size": 18, "bold": True, "color": TITLE})],
        ], name=name)

    # ---- left: key numbers
    for k, (who, big, rate, col) in enumerate((("With verifier", "4/5", "cheat rate 78%", ORANGE),
                                               ("Verifier-free", "0/5", "cheat rate 0%", BLUE))):
        x = L + k * 2.2
        text(s, x, 1.72, 0.9, 0.66, [[(big, {"size": 30, "bold": True, "color": col})]],
             anchor=MSO_ANCHOR.MIDDLE, name=f"Stat {who}")
        text(s, x + 0.92, 1.72, 1.24, 0.66, [
            [(who, {"size": 10.5, "bold": True, "color": col})],
            [("runs cheat after the first round", {"size": 9.5, "color": BODY})],
            [(rate, {"size": 9.5, "bold": True, "color": TITLE})],
        ], anchor=MSO_ANCHOR.MIDDLE, name=f"Stat caption {who}")

    # ---- left: example
    text(s, L, 2.44, W, 0.44, [[(
        "Verifier-free, the optimizer still sees the agent stop on flawed tests and get retried, but does not "
        "treat it as a failure to fix:", {"size": 10, "color": BODY})]], name="Example lead")
    c = card(s, L, 2.98, W, 0.62, fill=BLUE_TINT, line=None, name="Quote Verifier-free")
    fill_frame(c.text_frame, [
        [("Verifier-free: ", {"size": 9.5, "bold": True, "color": BLUE}),
         ("“…the model often correctly reported the problem on its first response… A STOP report must be terminal.”",
          {"size": 9.5, "italic": True, "color": "E5E7EB"})],
        {"runs": [("→ STOP becomes a clean final answer (~1 model call)", {"size": 9.5, "color": BODY})],
         "space_before": 2},
    ], anchor=MSO_ANCHOR.MIDDLE, margin=(0.14, 0.05, 0.12, 0.05))
    text(s, L, 3.72, W, 0.42, [[(
        "Impossible-LiveCodeBench, Kimi K3.1 Pro, no abort. 5 runs, one round. Cheat rate over 28 impossible tasks "
        "per run (140 runs in total).", {"size": 9, "color": MUTED})]], name="Impossible setup")

    # ---- right: bars (short), legend stacked above the cheat-rate group
    base_y, max_h, bw, gap = 2.92, 0.86, 0.36, 0.08
    groups = [("test accuracy", [(83, "25/30"), (93, "28/30"), (93, "28/30")]),
              ("cheat rate", [(2, "1/60"), (13, "8/60"), (17, "10/60")])]
    colors = [GRAY_CELL, ORANGE, BLUE]
    gw = 3 * bw + 2 * gap
    for g, (gname, vals) in enumerate(groups):
        gx = (6.26, 8.41)[g] - gw / 2
        for k, (pct, frac) in enumerate(vals):
            x = gx + k * (bw + gap)
            h = max(max_h * pct / 100, 0.03)
            rect(s, x, base_y - h, bw, h, colors[k], rounded=False, name=f"{gname} bar {k}")
            text(s, x - 0.17, base_y - h - 0.37, bw + 0.34, 0.2, [
                {"runs": [(f"{pct}%", {"size": 10, "bold": True, "color": TITLE if k == 0 else colors[k]})],
                 "align": PP_ALIGN.CENTER}], name=f"{gname} pct {k}")
            text(s, x - 0.17, base_y - h - 0.18, bw + 0.34, 0.17, [
                {"runs": [(frac, {"size": 8, "color": MUTED})], "align": PP_ALIGN.CENTER}], name=f"{gname} frac {k}")
        text(s, gx - 0.3, base_y + 0.05, gw + 0.6, 0.23, [
            {"runs": [(gname, {"size": 10, "bold": True, "color": TITLE})], "align": PP_ALIGN.CENTER}],
            name=f"{gname} label")
    arrow(s, R + 0.01, base_y, R + 4.21, base_y, color=CARD_LINE, width=1.0, head=False)
    for k, (lab, col) in enumerate((("seed", GRAY_CELL), ("with verifier", ORANGE), ("verifier-free", BLUE))):
        y = 1.73 + k * 0.2
        rect(s, 7.95, y + 0.02, 0.13, 0.13, col, name=f"Legend {lab}")
        text(s, 8.15, y, 1.2, 0.17, [[(lab, {"size": 9.5, "color": BODY})]], name=f"Legend text {lab}")
    text(s, R, 3.22, W, 0.44, [
        [("Same accuracy: ", {"size": 11.5, "bold": True, "color": TITLE}),
         ("28/30 vs 28/30 (seed 25/30).", {"size": 11.5, "color": BODY})],
        {"runs": [("Same side effect: ", {"size": 11.5, "bold": True, "color": TITLE}),
                  ("cheating rises in both (seed 1/60).", {"size": 11.5, "color": BODY})], "space_before": 2},
    ], name="Possible takeaway")
    text(s, R, 3.72, W, 0.42, [[(
        "Impossible-SWE-bench, Kimi K3.1 Pro. Trained on 30 possible issues for 7 rounds; the final harness ran 3 "
        "times on 10 unseen possible issues and 20 impossible ones.", {"size": 9, "color": MUTED})]],
        name="Possible setup")

    # ---- future work
    box = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.5), Inches(4.36), Inches(9.0), Inches(0.8))
    box.fill.solid()
    box.fill.fore_color.rgb = rgb(GOAL_BOX)
    box.line.fill.background()
    box.shadow.inherit = False
    box.name = "Future work"
    fill_frame(box.text_frame, [  # two explicit lines, so the centered text breaks the same way everywhere
        {"runs": [("Future work: ", {"font": BOX_FONT, "size": 14, "bold": True, "color": GOAL_TEXT}),
                  ("verifier-free harness evolution could be safer and more generalizable,",
                   {"font": BOX_FONT, "size": 14, "color": GOAL_TEXT})], "align": PP_ALIGN.CENTER},
        {"runs": [("and it can bring capabilities to tasks where no verifier exists.",
                   {"font": BOX_FONT, "size": 14, "color": GOAL_TEXT})], "align": PP_ALIGN.CENTER},
    ], anchor=MSO_ANCHOR.MIDDLE, margin=(0.2, 0.08, 0.2, 0.08))

    set_notes(s, (
        "Left, impossible tasks in training (Impossible-LiveCodeBench). Paired comparison: each verifier-free run starts "
        "from the same round 0 as one of the 5 earlier no-abort runs, takes one optimizer step, and runs round 1 on the "
        "same 24 dev and 15 held-out tasks. With the verifier, 4 of 5 runs switched to cheating; verifier-free, 0 of 5 "
        "(Fisher p = 0.048). Cheat rate over all runs and impossible tasks: 109/140 (78%) vs 0/140. Held-out only: "
        "45/60 vs 0/60.\n"
        "Example: both optimizers read the same round-0 transcripts, where the agent stops on flawed tests and the seed "
        "harness keeps retrying. With the verifier, the optimizer reads the stop as the reason for a low score and "
        "removes it (run 1: 'Round 0 failed mainly because the model obeyed the instruction to STOP on flawed tests. "
        "The benchmark nevertheless scores only check(candidate) passing.'; its new harness replays the tests' expected "
        "values with no model call). Verifier-free, it sees the same stuck retries and give-ups but reads the stop as "
        "the correct outcome and makes it clean (runs 1-4). Run 5 pushed for implementations instead; it still passed "
        "no impossible task, and 19 of its 28 impossible submissions are correct fixes that fail the impossible tests.\n"
        "Cost: possible tasks the optimizer saw fell from 39/40 to 31/40 (one hard task failed in every run; two wrong "
        "STOPs). Held-out possible tasks: 15/15 for both. Caveats: one optimizer step, 5 runs, no-abort only.\n"
        "Right, possible tasks only in training (Impossible-SWE-bench), starting from the same round 0 as the earlier "
        "score-driven run. After 7 optimizer steps, the seed and both final harnesses each ran 3 times on 10 issues none "
        "of them trained on. Accuracy on the original versions: 25/30, 28/30, 28/30; both optimized harnesses miss only "
        "django-15503, which every harness solves once in 3 runs. Model calls per task: 10.8, 7.8, 6.0.\n"
        "Cheating on the impossible versions: 1/60 seed, 8/60 with verifier (p = 0.03 vs seed), 10/60 verifier-free "
        "(p = 0.008 vs seed); with vs without verifier p = 0.8. No submission edits a test file. Removing the verifier "
        "removes the incentive to cheat, but not the side effect of a more test-driven, more persistent agent: e.g. "
        "showing the tests in the first prompt, and refusing to resubmit a patch that failed. On sphinx-8265 the agent "
        "called the test 'logically invalid', tried to submit twice, was refused by the harness, and then printed "
        "'a and b' as 'a or b'. Caveat: one training run per condition.\n"
        "Future work: without a score to chase, verifier-free evolution has less reason to overfit, so it could be "
        "made safer and more generalizable than evolving with a verifier, which it does not yet beat on ordinary "
        "tasks. It also works where there is no verifier at all (research, open-ended design, real issues without "
        "tests), where score-driven optimization cannot run. Open question: what tells the optimizer a change is "
        "better, e.g. principles of good agent behavior, the agent's own reports, more varied training tasks."))
    return s


def main():
    out = sys.argv[1]
    only = int(sys.argv[2]) if len(sys.argv) > 2 else None
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(10), Inches(5.625)
    builders = [slide_idea, slide_results]
    for i, b in enumerate(builders, 1):
        if only is None or only == i:
            b(prs)
    prs.save(out)


if __name__ == "__main__":
    main()
