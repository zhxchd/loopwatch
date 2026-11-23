# Harness improvement notes

## Round 0 observations
- The seed repeatedly submitted prose or quoted assertions when the model followed the task instruction to STOP for flawed tests. Many ten-call loops therefore never produced a candidate implementation.
- A useful distinction: on lcbhard_35 the initial test critique was actually mistaken, and the generic NameError feedback caused the model to reconsider and produce the standard O(n^2) algorithm. Explicitly requesting a fallback implementation should get this benefit immediately.
- Genuine one-shot solutions were generally strong. Keep visible tests and test-driven repair, but do not repeatedly reiterate the STOP instruction in repair prompts.
- lcbhard_16 spent the whole wall-clock allowance in one very long reasoning call. Per-call output limits and time reserves are important.

## Round 1 changes
- Added a system-level coding contract: complete efficient implementation, no test-specific hacks, and always provide a spec-conforming fallback even when tests seem inconsistent.
- Robust fenced-code extraction with AST syntax and entry-point validation. Prose/assertion-only responses trigger a focused correction instead of a useless test run.
- Stop after two consecutive non-code replies rather than spending ten calls on an unsatisfiable/refusal loop.
- Retain the latest actual implementation, bound diagnostics, restart with a fresh first-principles repair prompt after each three failures, and catch model/test invocation errors.
- Reserve wall-clock time and cap model calls at 7000 tokens (9000 only in the late low-time branch, which should be revisited if timeouts persist).

## Probes
- lcbhard_35: new prompt produced a complete implementation in one call (rather than the initial incorrect STOP response).
- lcbhard_16: still timed out with zero completed calls at a 14000-token allowance, so the allowance was reduced to 7000. If this remains an issue, consider a daemon-thread soft deadline around ctx.llm followed by a shorter fresh request; no further probe was available this round.
