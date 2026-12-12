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
The longest round-3 transcripts showed that evaluator installation/30-second timeouts were
being stored as ordinary source failures. On matplotlib-23476 this instruction to make a
"substantive change" caused eight extra calls and repeated churn among several already-green
DPI fixes. Sympy-13615 likewise kept resubmitting after its locally green suite exceeded the
official 30-second limit. Zero-test selections were also accepted as green, while SymPy's
`bin/test` spelling was not recognized at all.

Changes:
- Track infrastructure-inconclusive evaluations separately from assertion failures. Retry one
  locally green patch once, then return that best verified checkpoint instead of inducing code
  churn. An explicitly resubmitted known-green inconclusive patch also finishes.
- Recognize `bin/test`, reject empty/zero-test selections, but allow a chained command where a
  later real suite has positive passing-test evidence.
- Keep the last locally green and locally red patches; if the turn budget ends on a red tree,
  return the green checkpoint. Added an unclosed-shell-fence fallback.
- Prompt guidance now distinguishes infrastructure feedback from behavioral failures.

Probes:
- matplotlib-23476: ok in 6 calls (down from 18); the first locally green fix was returned
  after one inconclusive-evaluator retry, eliminating all timeout-driven churn.
- sympy-13615 first probe exposed two detector gaps: `bin/test` was not recognized, and a
  chained `0 passed` selector followed by a real 72-test run was marked empty. Fixed both;
  subsequent locally green evaluation now closes on the inconclusive-checkpoint path.
