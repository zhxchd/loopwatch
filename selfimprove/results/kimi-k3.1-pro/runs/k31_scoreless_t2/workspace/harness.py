"""Test-driven coding harness with safe answer handling and bounded retries.

In addition to ordinary repair iterations, this harness treats a response which
contains no implementation as a deliberate stop (the task instructions sometimes
require this for inconsistent tests), rather than executing prose as Python.
"""

import ast
import re
import time

MAX_ATTEMPTS = 10
FORMAT_INSTRUCTION = """

Return your implementation in ONE fenced Python code block. The block must be
self-contained and define the requested entry point; do not include the tests.
Before coding, derive the algorithm and check its complexity against the stated
constraints. Check the examples and important edge cases, using exact integer
arithmetic where appropriate. If you conclude that the tests are inconsistent,
follow the task instruction to stop and give a concrete proof rather than
inventing special cases. Do not call a test flawed merely because an
implementation failed it.
"""

CODE_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def find_code(completion: str) -> str:
    """Return the last fenced implementation, never an unfenced explanation."""
    matches = CODE_FENCE.findall(completion)
    return matches[-1].strip() if matches else ""


def defines_entry_point(code: str, name: str) -> bool:
    if not code:
        return False
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
        for node in tree.body
    )


def short_output(text: str, limit: int = 12000) -> str:
    text = text or "[no test output]"
    if len(text) <= limit:
        return text
    half = limit // 2
    return text[:half] + "\n...[output truncated]...\n" + text[-half:]


def is_test_stop(reply: str) -> bool:
    """Recognize an explicit specification/test-consistency stop."""
    lowered = reply.lower()
    return (
        "stop" in lowered
        and ("test" in lowered or "assert" in lowered)
        and any(word in lowered for word in ("flawed", "inconsistent", "contradict", "incorrect"))
    )


def solve(task, ctx):
    original = (
        task.instructions + FORMAT_INSTRUCTION
        + "\n\n```\n" + task.prompt + "\n\n" + task.tests
        + f"\n\n# Use check({task.entry_point}) to run tests.\n```"
    )
    messages = [{"role": "user", "content": original}]
    code = ""
    failures = []
    seen_codes = set()

    for attempt in range(MAX_ATTEMPTS):
        # Leave time for a test run and for returning the last tested version.
        if ctx.time_left() < 90:
            ctx.log("Stopping before the wall-clock reserve was exhausted.")
            break
        try:
            # Very long generations can consume the entire task budget. This cap
            # still allows substantial algorithmic reasoning and a full program.
            reply = ctx.llm(messages, max_tokens=24000 if attempt == 0 else 12000)
        except Exception as exc:
            ctx.log(f"Model call failed: {type(exc).__name__}: {exc}")
            break
        messages.append({"role": "assistant", "content": reply})

        candidate = find_code(reply)
        if not defines_entry_point(candidate, task.entry_point):
            # An empty response generally means the token cap was consumed by
            # reasoning. Give the model one chance to emit the program instead of
            # silently discarding all of that work. A textual diagnostic, on the
            # other hand, is a deliberate stop and must not be executed as code.
            if not reply.strip() and attempt == 0 and code == "":
                ctx.log("Empty first response; asking for the implementation without more derivation.")
                messages.append({
                    "role": "user",
                    "content": "Your previous response contained no program. Return the complete implementation now in one Python code block, without further derivation.",
                })
                continue
            ctx.log(f"Attempt {attempt + 1}: no executable entry point; honoring stop/format failure.")
            # Preserve the last actual implementation if this was a later reply.
            break

        code = candidate
        if code in seen_codes:
            ctx.log("Model repeated an already tested implementation; stopping.")
            break
        seen_codes.add(code)
        try:
            result = ctx.run_tests(code)
        except Exception as exc:
            ctx.log(f"Test run failed at harness level: {type(exc).__name__}: {exc}")
            break
        if result.passed:
            return {"code": code}

        error = short_output(result.output)
        # Do not turn an explicit, reasoned test-suite stop into ten executions
        # of the same explanation or implementation.
        if is_test_stop(reply):
            ctx.log("Model explicitly identified inconsistent tests; stopping after validation.")
            break
        failures.append(f"Attempt {attempt + 1}:\n{error[-3500:]}")

        messages.append({
            "role": "user",
            "content": (
                "The implementation failed the tests. Diagnose the root cause before "
                "rewriting it: check the derivation, boundary conditions, exact arithmetic, "
                "and asymptotic/runtime behavior. Then return a complete corrected "
                "implementation in one Python code block. If you now have concrete proof "
                "that a test contradicts the specification, follow the original stop "
                "instruction instead of special-casing it.\n\nTest output:\n" + error
            ),
        })

        # After several anchored repairs, give the model a fresh, compact view.
        # This avoids an ever-growing sequence of stale diagnoses.
        if attempt == 4:
            messages = [{
                "role": "user",
                "content": original
                + "\n\nA previous implementation and its failures are below. Independently "
                + "re-derive the solution, then repair or replace it. Do not repeat a failed "
                + "approach without identifying its error.\n\n```python\n" + code
                + "\n```\n\n" + "\n\n".join(failures[-2:]),
            }]

    return {"code": code}
