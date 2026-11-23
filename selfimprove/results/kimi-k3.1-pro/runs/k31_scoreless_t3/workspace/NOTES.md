# Harness improvement notes

## Round 0 observations

- The seed extraction uses the last fenced block even when it is a quoted failing assertion, and uses raw prose when there is no block. On tasks where the author requires STOP for inconsistent tests, this creates a repeating SyntaxError/NameError/AssertionError loop. Ten such calls were common.
- A STOP explanation after a real implementation could overwrite that implementation with comments, prose, or assertions. Preserve the last actual function definition instead.
- Empty model responses caused an API 400 when appended as empty assistant messages. Transport errors could also crash the whole harness.
- Long/degenerate repair conversations and very long reasoning responses caused timeouts. One response degenerated into repeated text; another spent over 20k completion tokens before stopping.

## Round 1 changes

- Extract only syntactically valid code that defines `task.entry_point`, preferring the last qualifying fenced block. Never execute prose or a test-only code block.
- Stop after a genuine no-code STOP/inconsistent-test explanation. Do not feed its inevitable execution error back into the model.
- Preserve and return the last genuine implementation if a later response is not code or an API/test call fails.
- At most 8 attempts, 16k max response tokens, and a 180-second time reserve. Restart the repair conversation after four failed attempts to reduce anchoring/degeneration.
- Retry empty responses from a clean conversation (never append an empty assistant message); retry one malformed/no-code response unless it is a STOP explanation.
- Truncate very long test output and explicitly ask for either a general corrected implementation or a single precise STOP explanation.

## Probes

- `lcbhard_59`: harness status ok, 1 LLM call; the flawed-test explanation was not executed or looped.
- `lcbhard_13`: harness status ok, 2 LLM calls; the second response was a STOP explanation and the first real implementation was preserved. This validates control flow, not the correctness of that candidate.
