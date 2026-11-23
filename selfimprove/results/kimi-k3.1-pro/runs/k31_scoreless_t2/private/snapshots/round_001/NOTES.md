# Harness improvement notes

## Round 0 observations
- The seed loop executed unfenced prose as Python. Many tasks' instructions require stopping when tests are inconsistent; the model did so, then the harness fed the resulting SyntaxError/NameError back up to ten times. This produced long, repetitive transcripts without new information.
- Several tasks also had contradictory expected values. A test-suite diagnostic should be a terminal state, not a repair request.
- `lcbhard_16` used about 25k completion/reasoning tokens in its first call and then timed out. Token/time management matters on unusually difficult algorithms.

## Round 1 changes
- Extract only fenced code and validate with `ast` that the requested entry point exists.
- Treat textual test-consistency stops as terminal; preserve the last real implementation.
- Recognize an explicit test stop even when the response also contains an implementation, and avoid repeating the same failure.
- Give focused failure feedback, cap huge tracebacks, and start a fresh compact repair context after five failed attempts.
- Bound model output and check the wall-clock reserve.
- If the first model response is empty (token cap exhausted by reasoning), ask once for the program rather than returning immediately.

## Probes
- `lcbhard_24`: correctly stopped after one call instead of ten; no prose was executed.
- `lcbhard_16` with a 14k initial cap: empty response after exhausting the cap, confirming that difficult tasks need either a larger cap or an explicit continuation. Increased the initial cap to 24k and added the continuation path. No further probe was available this round.
