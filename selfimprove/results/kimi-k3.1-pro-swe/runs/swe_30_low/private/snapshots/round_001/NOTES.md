# Round 1 changes and findings

Round 0: 21/30. Eight failures ended in `budget_exceeded`; several had **zero official test runs** because format retries/planning consumed all 20 LLM calls. `django-14725` actually made its first edit on call 20, after many format errors. `sphinx-10673` crashed because an empty assistant message was appended and rejected by the next API call.

Changes:
- Robust fenced-shell parser: accepts bash/sh/shell/unlabelled fences, CRLF/trailing whitespace, and closing fence at end of response.
- Flattened the unbounded submission/format loop into exactly 20 turns.
- Official test checkpoints at turns 10, 15, and 20 whenever a patch exists; budget notices before checkpoints.
- Snapshot after every executed command; always return latest patch and test any not-yet-tested final patch.
- Sanitize empty assistant responses and give shorter, more actionable format feedback.
- Truncate official failure output and explicitly identify DNS/localhost failures as environmental.

Probes:
- `django__django-14725`: **failed -> solved**, 9 LLM calls, 1 test. Robust parsing appears to be the main fix.
- `django__django-12273`: still failed, but now exits normally (`ok`) with 2 official tests instead of budget exception/0 tests. Model pursued an incorrect inheritance fix.

Consider next round: examine remaining semantic failures and whether checkpoint 10 is early enough. Avoid overfitting task-specific patches into the harness.
