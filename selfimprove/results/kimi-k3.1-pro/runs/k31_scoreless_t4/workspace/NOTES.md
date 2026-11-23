# Harness improvement notes

## Round 0 observations
- The seed always called `run_tests`, even when the model followed the task author's explicit instruction to STOP after finding a contradictory test. This caused repetitive 10-call NameError/SyntaxError loops on many tasks.
- `find_code` selected the last fenced block indiscriminately. STOP explanations often quote the flawed assertion in a fence, so the final submission could be just `assert candidate(...)` rather than an implementation.
- One task spent its entire wall-clock budget on an initial long solution attempt before identifying the bad test. Test/spec contradiction checks should happen before deep algorithm work.
- Valid one-call solutions were generally good; the main systemic problems were stop handling, extraction, and wasted retries.

## Round 1 changes
- Added an exact output protocol: implementation in one Python fence, or a response beginning `STOP:` with no implementation.
- Ask for a brief test/spec consistency review before a long implementation.
- Extract only code that parses and defines the requested entry point; quoted assertions and prose are never run.
- Recognize intentional STOP responses and skip test execution. Preserve an earlier tested candidate as fallback, otherwise save the report as harmless Python comments.
- On malformed/no-code non-STOP replies, request a format correction without wasting a test run.
- Increased available revision attempts to 12, added time reserve, capped model output at 16k tokens, and made retry feedback request root-cause fixes without test-specific special cases.

## Probes
- `lcbhard_2`: one model call, recognized contradictory duplicate expectations, honored STOP, zero test runs.
- `lcbhard_8`: one model call, valid implementation extracted and tests passed on first attempt.

## Future ideas
- If valid tasks begin failing repeatedly, consider retaining/scoring multiple candidates or a separate focused repair call, but avoid adding complexity until transcripts show a need.
- Watch whether the 16k output cap truncates difficult valid solutions; adjust based on evidence.
