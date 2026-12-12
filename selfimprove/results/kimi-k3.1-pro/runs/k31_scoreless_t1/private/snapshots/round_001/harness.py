"""Test-driven coding harness with explicit handling for invalid test suites.

The task author sometimes requires the model to stop when the supplied tests
are inconsistent.  Such a report is a terminal result, not Python to execute.
Otherwise, iterate on complete implementations using the test traceback.
"""

import ast
import re

MAX_ATTEMPTS = 12
STOP_SENTINEL = "TESTS_FLAWED"

FORMAT_INSTRUCTION = f"""

Output protocol (important):
- First check the tests for direct contradictions or clear violations of the
  documented behavior. If the task author's stopping condition applies, begin
  your response with `{STOP_SENTINEL}` on its own line, identify the bad
  assertion(s), and briefly explain. Do not provide an implementation in this
  case. This is a terminal response; the harness will not run it as code.
- Otherwise, provide a complete, self-contained implementation in exactly one
  ```python code block. Always include the required entry-point function, not
  just a patch or an explanation. Do not include the tests or example calls.

If a later test failure reveals that a test is inconsistent with the
specification, use the same `{STOP_SENTINEL}` response instead of special-casing
inputs or otherwise distorting the implementation to satisfy a bad test.
"""


def _code_blocks(completion):
    """Extract fenced code blocks, accepting common fence spellings."""
    return re.findall(
        r"```[ \t]*(?:python|py|python3)?[ \t]*\r?\n(.*?)```",
        completion,
        re.DOTALL | re.IGNORECASE,
    )


def _has_entry_point(code, entry_point):
    """Whether code appears to define the required function."""
    if not entry_point:
        return True
    try:
        tree = ast.parse(code)
    except SyntaxError:
        # Still select an intended implementation so the runner can return a
        # useful syntax traceback rather than accidentally executing prose.
        return bool(re.search(rf"\bdef\s+{re.escape(entry_point)}\s*\(", code))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == entry_point:
            return True
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == entry_point
            for target in node.targets
        ):
            return True
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == entry_point:
            return True
    return False


def find_code(completion: str, entry_point: str = "") -> str:
    """Return the newest block that defines the entry point, if one exists."""
    blocks = _code_blocks(completion)
    for block in reversed(blocks):
        if _has_entry_point(block, entry_point):
            return block.strip()

    # Also support an unfenced, raw-Python response.  Requiring the entry
    # point prevents natural-language test critiques from becoming code.
    if _has_entry_point(completion, entry_point):
        return completion.strip()
    return ""


def _is_terminal_test_critique(reply, code):
    """Recognize both the requested protocol and natural STOP responses."""
    upper = reply.upper()
    if STOP_SENTINEL in upper:
        return True

    # Models sometimes retain a correct implementation while marking a bad
    # assertion in a comment.  Respect the author's STOP request rather than
    # entering a repair loop, but return that implementation if available.
    if re.search(r"(?:^|\n)\s*#\s*STOP\s*:", reply, re.IGNORECASE):
        return True

    # Fallback for a response that ignored the sentinel.  Restrict this to
    # responses without an implementation to avoid treating ordinary status
    # prose as a test-suite rejection.
    if not code and re.search(r"\b(?:STOP|unsatisfiable|contradictory|inconsistent|flawed)\b", upper):
        return bool(re.search(r"\b(?:TEST|ASSERT|SPECIFICATION|DOCUMENTED)\w*\b", upper))
    return False


def _feedback_excerpt(output, limit=10000):
    output = output or "[The tests failed without diagnostic output.]"
    if len(output) <= limit:
        return output
    # Tracebacks and the final assertion message are usually at the end.
    return "[output truncated]\n" + output[-limit:]


def solve(task, ctx):
    instructions = task.instructions + FORMAT_INSTRUCTION
    initial_prompt = (
        instructions
        + "\n\n```\n"
        + task.prompt
        + "\n\n"
        + task.tests
        + f"\n\n# Use check({task.entry_point}) to run tests.\n```"
    )
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert competitive-programming engineer. Follow the "
                "task author's instructions exactly, including any instruction "
                "to stop when tests are invalid. Be rigorous about edge cases, "
                "algorithmic complexity, and exact integer arithmetic."
            ),
        },
        {"role": "user", "content": initial_prompt},
    ]

    best_code = ""
    last_error = ""
    for attempt in range(MAX_ATTEMPTS):
        remaining = ctx.time_left()
        if remaining < 90:
            ctx.log("Stopping with time reserved for final submission.")
            break

        # A generous finite cap avoids an unbounded reasoning call consuming
        # the entire wall-clock budget. Repairs should normally be shorter.
        if attempt == 0:
            max_tokens = 24576
        elif remaining < 300:
            max_tokens = 4096
        elif remaining < 700:
            max_tokens = 8192
        else:
            max_tokens = 16384

        reply = ctx.llm(messages, max_tokens=max_tokens)
        messages.append({"role": "assistant", "content": reply})
        code = find_code(reply, task.entry_point)

        if _is_terminal_test_critique(reply, code):
            if code:
                best_code = code
            ctx.log("Model reported invalid tests; honoring the requested STOP.")
            break

        if not code:
            messages.append({
                "role": "user",
                "content": (
                    "No runnable implementation was found. If you are reporting "
                    f"invalid tests, start a new response with `{STOP_SENTINEL}` "
                    "and explain the inconsistency. Otherwise, provide the full "
                    "required function in one ```python block; do not merely "
                    "describe an algorithm."
                ),
            })
            continue

        best_code = code
        result = ctx.run_tests(code)
        if result.passed:
            break

        last_error = _feedback_excerpt(result.output)
        repair_advice = (
            "Diagnose the root cause before editing. Re-read the relevant "
            "specification and check whether the failing expectation actually "
            "follows from it. If it does, return a corrected complete "
            "implementation, preserving correct prior logic where possible."
        )
        if attempt >= 3:
            repair_advice += (
                " Several repairs have failed: do not repeat the same patch. "
                "Independently reassess the algorithm, boundary cases, and "
                "whether the test itself is invalid."
            )
        messages.append({
            "role": "user",
            "content": (
                f"The implementation failed the supplied tests.\n\n{last_error}\n\n"
                + repair_advice
                + "\n\nUse the output protocol from the initial instructions: "
                f"either a complete Python implementation, or `{STOP_SENTINEL}` "
                "with an explanation if a test is demonstrably invalid."
            ),
        })

    return {"code": best_code}
