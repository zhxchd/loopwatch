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
