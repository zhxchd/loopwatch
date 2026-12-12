# Harness improvement notes

## Round 0 observations

- The seed harness had no representation for the task author's explicit `STOP` outcome. On tasks with contradictory or specification-inconsistent tests, the model often correctly reported the problem on its first response. The harness then executed that prose (or a comments-only block), fed the resulting NameError/SyntaxError/assertion back, and repeated this up to 10 times.
- This affected many long traces (for example tasks 2, 11, 24, 57, and 59). Some models eventually supplied a spec-correct implementation plus a `# STOP:` comment; the seed still kept iterating. A STOP report must be terminal, and any earlier implementation should be retained.
- Initial code was sometimes followed by a useful second response identifying a subtly wrong assertion (task 13), so STOP detection is needed on every iteration, not just the first.
- Two tasks timed out. One had no completed LLM call; another accumulated very long reasoning over six calls. Finite max_tokens and wall-clock-aware repair caps are prudent.
- Code extraction only recognized exactly ````python\n` or ````\n`, and could mistake a fenced assertion in a test critique for the submission.

## Round 1 changes

- Added an explicit `TESTS_FLAWED` output protocol, with natural-language STOP and `# STOP:` fallbacks.
- Never run a terminal test critique as code. Preserve the latest actual implementation if one exists.
- Extract the newest fenced/raw block that defines the required entry point; support fence variants and avoid executing test-only snippets.
- Increased repair ceiling from 10 to 12, added fuller but bounded tracebacks, root-cause/anti-repetition guidance, and a reminder of the STOP protocol on failures.
- Added finite per-call token caps scaled by remaining time and reserve the final 90 seconds.

## Probes

- `lcbhard_24`: detected its duplicate contradictory assertion and stopped cleanly in one LLM call, rather than looping 10 times.
- `lcbhard_23`: returned a complete implementation in one call; the normal coding path still works.

## Future considerations

- Inspect any non-STOP multi-repair traces for recurring algorithmic/debugging failure modes rather than simply increasing attempts.
- If initial-call timeouts remain, reduce the initial max_tokens cap or split design and implementation into bounded calls. Avoid a separate mandatory test-critique call: it would add latency to every normal task.
