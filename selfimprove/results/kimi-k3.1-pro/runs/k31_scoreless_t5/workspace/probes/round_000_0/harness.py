"""Test-driven coding harness with robust code extraction and bounded retries.

The visible tests occasionally contradict the specification or themselves.  Such a
response is useful analysis, but it is not a submission: we always ask for a
specification-conforming fallback implementation and never resort to test-specific
hacks.  Genuine failures are fed back to the model, with periodic fresh restarts so
that a mistaken algorithm or a long conversation does not dominate all attempts.
"""

import ast
import re
import time

MAX_ATTEMPTS = 12
MAX_NO_CODE = 2
MAX_TOKENS = 14000
ERROR_LIMIT = 8000

SYSTEM = """You are an expert competitive-programming and software engineering agent.
Develop a correct, efficient Python 3.12 implementation from the specification and
visible tests. Reason carefully about the algorithm, edge cases, and asymptotic
complexity before answering, but keep the final response concise.

Return exactly one ```python code block containing all needed imports and the complete
requested function. Do not include tests or call check(). Never special-case particular
test inputs, modify tests, or make a deterministic function depend on call history.

The harness needs executable code even when a test appears wrong. If tests are flawed
or contradictory, do not merely stop with an explanation and do not contort the code to
pass them: still return your best specification-conforming implementation as a fallback.
"""

FORMAT_INSTRUCTION = """

After considering the task instructions above, provide the implementation in exactly one
Python code block. The code will be appended after the original stub, so redefine the
requested entry point completely. Do not include the test suite in your answer."""


def _defines_entry_point(code: str, name: str) -> bool:
    """Check syntax and avoid mistaking quoted assertions/prose for a submission."""
    if not code.strip() or len(code) > 200_000:
        return False
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, MemoryError):
        return False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return True
        if isinstance(node, ast.ClassDef) and node.name == name:
            return True
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                return True
    return False


def find_code(completion: str, entry_point: str) -> str:
    """Extract the last usable fenced implementation, or a bare implementation."""
    blocks = re.findall(
        r"```(?:python|py)?[ \t]*\r?\n(.*?)```",
        completion,
        flags=re.DOTALL | re.IGNORECASE,
    )
    for block in reversed(blocks):
        if _defines_entry_point(block, entry_point):
            return block.strip() + "\n"
    # Accept an unfenced answer only when it is actually a complete definition.
    if _defines_entry_point(completion, entry_point):
        return completion.strip() + "\n"
    return ""


def _base_messages(task):
    user = (
        (task.instructions or "Implement the requested function.")
        + FORMAT_INSTRUCTION
        + "\n\nTask specification and visible tests:\n```python\n"
        + task.prompt
        + "\n\n"
        + task.tests
        + f"\n\n# The harness runs check({task.entry_point}).\n```"
    )
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def _fresh_repair_messages(task, code, error):
    """A bounded-context prompt used when incremental repair has stopped helping."""
    messages = _base_messages(task)
    messages.extend([
        {"role": "assistant", "content": "```python\n" + code + "\n```"},
        {"role": "user", "content": (
            "This implementation failed with the following diagnostic:\n"
            + error
            + "\n\nReconsider the problem from first principles rather than assuming the "
            "current algorithm is correct. Identify the root cause and return a complete "
            "revised implementation in one Python code block. If the diagnostic instead "
            "demonstrates a bad test, retain the correct general algorithm; never add an "
            "input-specific workaround."
        )},
    ])
    return messages


def solve(task, ctx):
    messages = _base_messages(task)
    code = ""
    failures = []
    no_code_count = 0
    llm_errors = 0

    for attempt in range(MAX_ATTEMPTS):
        try:
            if ctx.time_left() < 100:
                ctx.log("Stopping with the best available code to reserve submission time.")
                break
        except Exception:
            pass

        # Long unconstrained reasoning can consume the entire task time limit.
        try:
            remaining = ctx.time_left()
            max_tokens = 9000 if remaining < 600 else MAX_TOKENS
        except Exception:
            max_tokens = MAX_TOKENS

        try:
            reply = ctx.llm(messages, max_tokens=max_tokens)
            llm_errors = 0
        except Exception as exc:
            llm_errors += 1
            ctx.log(f"Model call failed ({type(exc).__name__}); preserving best code.")
            if code or llm_errors >= 2:
                break
            time.sleep(3)
            continue

        messages.append({"role": "assistant", "content": reply})
        new_code = find_code(reply, task.entry_point)
        if not new_code:
            no_code_count += 1
            ctx.log(f"Response {attempt + 1} contained no usable implementation.")
            if no_code_count >= MAX_NO_CODE:
                break
            messages.append({"role": "user", "content": (
                "Your response did not contain a usable definition of "
                f"`{task.entry_point}`. Quoted assertions and explanations are not code. "
                "Now provide the complete specification-conforming implementation in one "
                "Python code block, even if you believe some visible tests are incorrect."
            )})
            continue

        no_code_count = 0
        code = new_code
        try:
            result = ctx.run_tests(code)
        except Exception as exc:
            ctx.log(f"Test invocation failed ({type(exc).__name__}); returning latest code.")
            break
        if result.passed:
            return {"code": code}

        error = (result.output or "[unknown test failure]").strip()
        if len(error) > ERROR_LIMIT:
            error = error[:ERROR_LIMIT] + "\n[diagnostic truncated]"
        failures.append(error)
        ctx.log(f"Attempt {attempt + 1} failed; feeding diagnostic back for repair.")

        # Restart after a few unsuccessful repairs. This bounds context growth and
        # encourages an algorithmic rethink instead of repeated superficial patches.
        if len(failures) % 3 == 0:
            recent = "\n\n".join(failures[-3:])
            messages = _fresh_repair_messages(task, code, recent)
        else:
            messages.append({"role": "user", "content": (
                "The previous implementation failed. Diagnostic:\n"
                + error
                + "\n\nDiagnose the underlying issue, check relevant edge cases and "
                "complexity, then return the complete corrected implementation in one "
                "Python code block. Do not submit an explanation in place of code and "
                "do not special-case the failing input."
            )})

    return {"code": code}
