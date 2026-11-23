# Harness improvement notes

## Round 1 (after round 0)
Round 0 had 8 budget exhaustions and one API error. Transcripts showed three systemic problems:
- Invalid/no-action assistant messages were retained, creating repeated no-action exemplars; several tasks burned all 20 calls before executing an edit.
- The seed returned an empty patch if the model never explicitly submitted.
- Agents repeatedly ran official tests on an unchanged patch after DNS/install/timeout failures (up to 8 times).

Changes:
- More tolerant shell-fence parser; empty assistant messages are never appended; malformed assistant messages and consecutive corrections are removed/collapsed.
- Explicit completion text can trigger evaluation; repeated malformed turns preserve/evaluate a real patch.
- Successful local pytest/Django/unittest/tox commands trigger official evaluation automatically.
- At most 18 LLM and 12 official test calls; final snapshot is always returned and receives a final test if needed.
- Identical failed patches are not retested. Official feedback is truncated; shell timeout is 120s and container INFO noise is filtered.
- Added focused workflow and budget guidance.

Probes:
- django-12273: ok (18 calls), nonempty final patch. Before removing malformed responses from history, calls 1-6 repeated the same no-action text.
- django-14725 after that fix: ok in 10 calls (versus budget_exceeded/20 in round 0), implemented and tested the patch.

## Round 2 (after round 1)
Round 1 had no harness errors, but transcripts exposed remaining process waste and hygiene issues:
- django-16032 spent its first six calls repeating a THOUGHT without a command, then searched unrelated query/compiler code before reaching a one-line fix.
- django-15280 created and accidentally submitted a root-level `repro_prefetch.py` scratch file.
- sympy-13615 was locally green but official evaluation hit the fixed 30-second infrastructure limit; the unchanged-patch policy then returned the known failed patch without allowing even one retry.

Changes:
- Include the already-applied visible test patch (capped at 24k) directly in the initial prompt.
- Strengthen first-response command compliance; after two malformed no-patch replies, automatically run a read-only repository orientation command and feed back its observation to break the loop.
- Put reproduction/debug scripts in `/tmp`, require final `git status --short` / `git diff --check` hygiene, and explicitly exclude scratch/test artifacts.
- Retry official evaluation exactly once for a locally green distinct patch when output indicates timeout/DNS/network infrastructure failure. Assertions still never cause unchanged retries.

Probes:
- django-16032: ok in 15 calls (down from 18); malformed loop stopped after the recovery observation, and the infrastructure retry path was exercised.
- django-15280: ok in 9 calls (down from 16), focused source fix with no repository reproduction script.

## Round 3 (after round 2)
Round 2 again had no harness errors. High-call transcripts showed that the generic root-listing
recovery gave little task information: django-13279 repeatedly generated the same valid edit
without an observation for calls 5-12, then completed immediately once the loop broke. Also,
an identical official failure was treated as `done`, which could prematurely return a known-
bad patch after an accidental repeat submission. Some agents masked tests with `|| true`, yet
the harness called them locally successful.

Changes:
- Refactored evaluation-command discovery so the two-malformed-response recovery now runs
  the actual visible regression command (with a root-listing fallback), including stderr and
  timeout status. This supplies a concrete failure instead of another generic orientation.
- Repeated submission of an officially failed patch no longer ends the task: it avoids a
  duplicate test call but feeds the failure back and requests a substantive fix.
- Commands ending in `|| true`/`|| :` no longer count as green local checkpoints.
- Added guidance against masking failures, unnecessary post-green investigation, and broad
  sibling/API changes made only for symmetry.

Probes:
- django-16032: ok in 13 calls (down from 17), with a tested patch.
- django-13279: ok in 6 calls (down from 13); the focused recovery observation broke the
  repeated-edit loop and the agent implemented/tested the legacy encoder promptly.

## Round 4 (after round 3)
The clearest waste was evaluator infrastructure churn. matplotlib-23476 had a locally green
fix, but each packaging timeout was presented as a demand for a substantive source change;
the agent cycled through several inferior implementations and finished with an unreviewed
variant. sympy-13615 did the same after a full-suite timeout. Also, SymPy's zero-selected-test
run was treated as green, and its relative `bin/test` command was not recognized at all.
Changes:
- Retry an infrastructure failure once, then return the locally green patch rather than
  forcing unsupported source churn. Tightened infrastructure detection so pytest's ordinary
  `timeout` plugin header cannot disguise a real assertion failure.
- Detect zero-test successful commands, explicitly mark them unverified, and do not auto-
  evaluate them as green. Recognize both relative and absolute `bin/test` invocations.
- Recover an unclosed shell fence when it is the response's only executable block, avoiding
  discarded long heredoc edits.
Probes:
- matplotlib-23476: ok in 10 calls (18 in round 3), stopping with the first locally green fix
  after the repeated evaluator packaging timeout.
- sympy-13615: the zero-test warning worked and the agent immediately ran the full suite. The
  probe exposed the missed relative `bin/test` checkpoint; fixed afterward so future runs stop
  at that green checkpoint rather than entering timeout-driven redesign.

## Round 5 (after round 4)
Round 4 had no harness errors, but many transcripts still spent their first one or two LLM
calls emitting only THOUGHT. The two-miss recovery was useful but unnecessarily late; e.g.
xarray-3305 and sphinx-10673 each lost two calls before receiving the concrete regression
failure. Empty replies also bypassed that recovery entirely. Finally, infrastructure detection
could still be fooled by behavioral failures whose assertions mentioned DNS or timeouts.
Changes:
- Run the visible regression recovery immediately after the first malformed/no-action reply
  (when there is no patch), rather than waiting for a second planning-only reply.
- Route empty replies through the same bounded malformed-response recovery path.
- Do not classify output with assertion/FAILED/FAILURES evidence as evaluator infrastructure
  failure, and remove the overly broad bare `dns` match. This preserves genuine official
  failures for diagnosis instead of prematurely returning a locally green patch.
Probes:
- xarray-3305: ok in 7 calls (10 in round 4), same focused Variable/Dataset keep_attrs fix.
- sphinx-10673: ok in 5 calls (7 in round 4), focused built-in-index toctree fix. Both probes
  happened to produce valid first actions, so the earlier recovery path was not exercised.

## Round 6 (after round 5)
Round 5's worst no-action loop had a specific history-management cause: on the third and later
consecutive malformed replies, the harness removed both the malformed assistant response and
its previous correction. The next LLM call therefore had `new_messages: []`; xarray-6599 spent
calls 2-9 paraphrasing one plan, and django-16032 had similar stalls.
Changes:
- Preserve prior observations/corrections while still discarding malformed assistant messages,
  so every retry has a new user request. Make corrections demand execution of the proposed
  inspection rather than another description.
- If a second prose-only reply follows the regression recovery, parse implementation frames
  (`File ... line ...`) from its raw traceback and automatically display those exact source
  regions. This bounded second recovery supplies genuinely new information rather than another
  formatting lecture.
Probes:
- xarray-6599: ok in 5 calls (11 in round 5), with a focused timedelta conversion fix.
- django-16032 after only the history correction: still 18 calls, showing text corrections
  alone were insufficient (six plans before the first command). This motivated the automatic
  traceback-source inspection added afterward; no third probe was available under the round's
  two-probe limit.

## Round 7 (after round 6)
Round 6 had no harness errors and generally short runs, but django-15280 exposed a serious
verification/fallback bug. Its failing Django test was piped through grep; grep returned zero,
so the harness called the run locally green and officially evaluated temporary instrumentation.
The session exhausted 18 calls and returned a patch containing ROOM GET/LEVEL/ASSIGNED debug
prints in two source files.

Changes:
- Prefix shell actions with `set -o pipefail`, and reject output containing test-failure evidence
  as a green checkpoint even if a custom runner exits zero. Keep the zero-test protection.
- Explicitly forbid filtered/masked test evidence and vacuous `assert ... or True` checks.
- Detect common added diagnostic signatures (pdb/breakpoint, id/cache prints, labelled traces),
  give immediate cleanup feedback, and do not spend official evaluations on such patches.
- Reserve a 19th API-permitted LLM call only for final mechanical debug cleanup after an
  exhausted session. Track the latest clean patch as a fallback if cleanup is unsuccessful.
Probe:
- django-15280: ok in 3 calls (18 in round 6), producing a focused two-location cache guard
  with no instrumentation. The new failure-masking path was not exercised by this short run.
- sympy-13551: ok in 6 calls (9 in round 6), confirming normal heredoc-plus-test commands and
  SymPy's custom runner still work with pipefail and the stricter green-output detection.
