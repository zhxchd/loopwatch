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
