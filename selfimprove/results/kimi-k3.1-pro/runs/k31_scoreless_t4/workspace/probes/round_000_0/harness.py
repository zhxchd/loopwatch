"""Iterative coding harness with explicit stop and output-format handling.

The task author allows (and requires) the model to stop when the supplied tests
contradict the specification.  Such a response is not a candidate program and
must not be fed to the test runner.  For ordinary attempts, only syntactically
valid code that actually defines the requested entry point is run.
"""

import ast
import re


MAX_ATTEMPTS = 12
MAX_OUTPUT_TOKENS = 16000

FORMAT_INSTRUCTION = """

Work in this order:
1. Briefly check the tests against the specification before doing a long
   implementation. Look especially for duplicate calls with different expected
   values, doctest/assertion conflicts, and small cases with impossible answers.
2. If the tests are consistent, implement a general, efficient solution.

Output protocol (follow it exactly):
- For an implementation, return ONE fenced ```python code block containing the
  complete replacement code, including any imports and helpers. Do not include
  the tests or example assertions in that block.
- If you find a logically flawed test, obey the task's STOP instruction: begin
  your response with `STOP:` and explain the concrete contradiction. Do not
  provide an implementation or code fences in that case.
"""


def _defines_entry_point(tree: ast.AST, entry_point: str) -> bool:
    """Check definitions rather than merely finding the name in prose/tests."""
    for node in getattr(tree, "body", []):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == entry_point:
            return True
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == entry_point for t in targets):
                return True
    return False


def find_code(completion: str, entry_point: str) -> str | None:
    """Extract usable candidate code, never a quoted assertion or explanation.

    Prefer the last fenced block that parses and defines the entry point.  Raw
    unfenced Python is also accepted, but arbitrary prose is not.
    """
    blocks = re.findall(
        r"```(?:python|py)?[ \t]*\r?\n(.*?)```", completion, re.DOTALL | re.IGNORECASE
    )
    candidates = blocks + [completion]
    for code in reversed(candidates):
        code = code.strip()
        if not code:
            continue
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError):
            continue
        if _defines_entry_point(tree, entry_point):
            return code + "\n"
    return None


def _is_intentional_stop(reply: str, has_candidate: bool) -> bool:
    """Recognize the requested STOP response without matching ordinary prose."""
    stripped = reply.lstrip()
    if re.match(r"(?i)^STOP\s*:", stripped):
        return True
    # Fallback for models that use the old, less rigid wording.  Requiring the
    # absence of candidate code avoids discarding a usable implementation just
    # because its comments mention stopping or flawed tests in general.
    if not has_candidate:
        return bool(re.search(
            r"(?i)\b(?:i (?:am|'m) stopping|i must stop|stopping as (?:requested|instructed)|"
            r"per (?:your|the) instruction,? i (?:stopped|am stopping)|"
            r"no implementation (?:is|will be) provided)\b",
            reply,
        ))
    return False


def _as_stop_code(reply: str) -> str:
    """Keep a STOP report syntactically harmless if the environment executes it."""
    lines = ["# Stopped because the model found the supplied tests inconsistent."]
    lines.extend("# " + line for line in reply.strip().splitlines())
    return "\n".join(lines) + "\n"


def solve(task, ctx):
    instructions = task.instructions + FORMAT_INSTRUCTION
    initial = (
        instructions
        + "\n\n```\n"
        + task.prompt
        + "\n\n"
        + task.tests
        + f"\n\n# Use check({task.entry_point}) to run tests.\n```"
    )
    messages = [{"role": "user", "content": initial}]
    best_code = ""

    for attempt in range(MAX_ATTEMPTS):
        if ctx.time_left() < 60:
            ctx.log("Stopping before another model call to preserve the time reserve.")
            break

        reply = ctx.llm(messages, max_tokens=MAX_OUTPUT_TOKENS)
        messages.append({"role": "assistant", "content": reply})
        code = find_code(reply, task.entry_point)

        if _is_intentional_stop(reply, code is not None):
            ctx.log("Model reported a flawed test suite; honoring STOP without running tests.")
            # Preserve a previously tested implementation as a fallback, but do
            # not manufacture and execute a candidate from the STOP explanation.
            return {"code": best_code or _as_stop_code(reply)}

        if code is None:
            ctx.log(f"Attempt {attempt + 1}: no valid entry-point definition in response.")
            messages.append({
                "role": "user",
                "content": (
                    "Your response did not contain a usable replacement implementation. "
                    "Do not return quoted test assertions or prose as code. Return one "
                    f"complete ```python block defining `{task.entry_point}`, with imports "
                    "and helpers. If the tests are genuinely inconsistent with the "
                    "specification, instead follow the original STOP protocol."
                ),
            })
            continue

        best_code = code
        result = ctx.run_tests(code)
        if result.passed:
            ctx.log(f"Tests passed on attempt {attempt + 1}.")
            return {"code": code}

        error = (result.output or "[unknown error]")[-16000:]
        ctx.log(f"Attempt {attempt + 1} failed; requesting a root-cause revision.")
        messages.append({
            "role": "user",
            "content": (
                f"Attempt {attempt + 1} failed. Test-runner output:\n{error}\n\n"
                "Diagnose the root cause, then return a complete corrected implementation "
                "in one ```python block (not a diff and not test assertions). Check edge "
                "cases, exact integer arithmetic, and asymptotic complexity. Do not add "
                "input-specific special cases or modify/override the tests. If this failure "
                "proves that a test itself contradicts the documented behavior, follow the "
                "original STOP protocol instead."
            ),
        })

    return {"code": best_code}
