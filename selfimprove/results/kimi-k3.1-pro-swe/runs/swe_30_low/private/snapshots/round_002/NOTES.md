# Harness optimization notes

## Round 0 -> 1
Round 0: 21/30. Eight failures ended in `budget_exceeded`; several had zero official test runs because format retries/planning consumed all 20 calls. Robust fenced-shell parsing, 20-turn cap, checkpoints, snapshots/fallback, empty-response sanitization, and failure truncation brought Round 1 to 23/30 with no harness errors.

## Round 1 failure analysis
- The dominant avoidable failure was still malformed responses: models often emitted THOUGHT-only replies, omitted closing fences, and sometimes alternated plan/command. `django-16032` did not edit until the final turns; `django-16502` had the right conceptual fix but wasted many calls. `django-12273` and `django-15280` likewise exhausted calls before implementation.
- `matplotlib-23412` had a correct minimal patch and 47 local tests passed, but every official run failed in pytest-rerunfailures resolving localhost. `django-16502` similarly had its target HEAD test pass locally while unrelated localhost tests failed officially.
- `matplotlib-23476` and `sympy-13615` repeatedly ran identical official evaluations that timed out, wasting up to 10 test runs / 700 seconds. Sympy output identified a hang near `test_issue_10113`.

## Round 2 changes
- Rewrote the active system/user prompts to require a bash-block-only response, removing the contradictory/repetitive THOUGHT-heavy instructions. Format feedback now demands only a command.
- Parser accepts an unterminated final shell fence.
- Added earlier official checkpoints at turns 6/10/14/17/20 and aligned budget notices.
- Cache official results by patch, avoid identical 30-second reruns, and give timeout-specific advice to reproduce/revert a possible hang.
- Repair localhost in the live shell environment once so local tests are useful (this does **not** fix the separate official evaluator environment).
- Avoid empty-patch submissions/tests.

## Round 2 probes
- `django-16032`: failed -> **solved**, 20 calls, one official run. The patch passed all 82 annotations tests. Calls 1-6 were still THOUGHT-only under the intermediate prompt, motivating the final bash-only prompt rewrite.
- `django-16502`: still officially failed solely on localhost DNS errors, but formatting improved dramatically (commands from call 1), the target HEAD behavior passed locally, and only unrelated environmental errors remained. Do not distort source to work around evaluator DNS.

Next: assess whether bash-only prompting reduces initial no-command turns across the full round. Environmental localhost/30-second timeout failures may not be harness-fixable through `ctx.run_tests`.
