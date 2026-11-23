"""Test-driven coding harness with robust answer extraction and stopping.

The task instructions sometimes require the model to stop when the supplied tests
are inconsistent.  Such an answer is not Python and must not be executed or fed
back as a test failure.  For ordinary tasks, this harness keeps the usual
implement/test/repair loop, but retains the last genuine implementation and
occasionally restarts a stale repair conversation.
"""

import ast
import re


MAX_ATTEMPTS = 8
MAX_RESPONSE_TOKENS = 16000
MIN_TIME_RESERVE = 180.0

FORMAT_INSTRUCTION = """

Return exactly ONE ```python code block containing the complete implementation
and any helper functions it needs. Do not include unit tests, example calls, or
assertions in that block. If the tests are genuinely flawed or inconsistent,
follow the task's STOP instruction instead and give only the explanation.
"""


def _defines_entry(code, entry_point):
    """Whether *code* is syntactically valid Python defining the entry point."""
    if not code or not code.strip():
        return False
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, TypeError):
        return False
    return any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == entry_point
        for node in ast.walk(tree)
    )


def find_code(completion, entry_point=None):
    """Extract an implementation, never a later quoted test/assertion block.

    Prefer the last fenced block that parses and defines the requested function.
    Bare Python responses are accepted as a fallback.  Empty or prose responses
    return the empty string rather than being sent to the Python test runner.
    """
    blocks = re.findall(
        r"```(?:python|py)?[ \t]*\r?\n(.*?)```", completion or "", re.DOTALL | re.IGNORECASE
    )
    candidates = list(reversed(blocks))
    stripped = (completion or "").strip()
    if stripped and stripped not in [block.strip() for block in blocks]:
        candidates.append(completion)

    if entry_point is None:
        # Backwards-compatible helper behavior: return the last fenced block.
        return blocks[-1] if blocks else (completion or "")

    for code in candidates:
        if _defines_entry(code, entry_point):
            return code.strip() + "\n"
    return ""


def _looks_like_required_stop(reply):
    """Recognize an explanation invoking the task author's STOP instruction."""
    text = (reply or "").lower()
    if not text.strip():
        return False
    markers = (
        "stop", "contradict", "inconsistent", "unsatisfiable", "flawed test",
        "incorrect test", "test is incorrect", "tests are incorrect",
        "cannot satisfy", "no implementation", "not providing an implementation",
    )
    return any(marker in text for marker in markers)


def _feedback(output):
    output = output or "[test runner produced no error output]"
    # Keep both the assertion location and the end of a long traceback.
    if len(output) > 8000:
        return output[:3500] + "\n...[output truncated]...\n" + output[-4000:]
    return output


def solve(task, ctx):
    base_prompt = (
        task.instructions + FORMAT_INSTRUCTION + "\n\n```\n" + task.prompt
        + "\n\n" + task.tests
        + f"\n\n# Use check({task.entry_point}) to run tests.\n```"
    )
    messages = [{"role": "user", "content": base_prompt}]

    best_code = ""
    last_error = ""
    empty_replies = 0
    no_code_replies = 0

    for attempt in range(MAX_ATTEMPTS):
        if ctx.time_left() < MIN_TIME_RESERVE:
            ctx.log("Stopping repair loop to preserve time for final submission.")
            break

        try:
            reply = ctx.llm(messages, max_tokens=MAX_RESPONSE_TOKENS)
        except Exception as exc:
            # A transport/API failure should not discard a working candidate or
            # turn the whole task into a harness error.
            ctx.log(f"Model call failed; returning best candidate: {type(exc).__name__}")
            break

        if not (reply or "").strip():
            empty_replies += 1
            ctx.log("Model returned an empty response; not adding it to the conversation.")
            if empty_replies >= 2:
                break
            # Retry from a clean prompt rather than sending an invalid empty
            # assistant message back to the API.
            messages = [{
                "role": "user",
                "content": base_prompt + "\n\nThe previous response was empty. "
                "Provide the complete implementation now, or explain a genuinely "
                "flawed test as required by the instructions."
            }]
            continue
        empty_replies = 0

        code = find_code(reply, task.entry_point)
        if not code:
            # In particular, do not execute STOP explanations or code blocks
            # which merely quote a failing assertion.
            no_code_replies += 1
            if _looks_like_required_stop(reply) or no_code_replies >= 2:
                ctx.log("Model stopped without a new implementation; preserving best candidate.")
                break
            messages.append({"role": "assistant", "content": reply})
            messages.append({
                "role": "user",
                "content": "No valid implementation of " + task.entry_point
                + " was found. Return one Python code block defining that function, "
                "with no tests or assertions. If you are invoking the required STOP "
                "instruction for a flawed test, explicitly say STOP and explain why.",
            })
            continue

        no_code_replies = 0
        messages.append({"role": "assistant", "content": reply})
        best_code = code
        try:
            result = ctx.run_tests(code)
        except Exception as exc:
            ctx.log(f"Test call failed; preserving candidate: {type(exc).__name__}")
            break

        if result.passed:
            ctx.log(f"Tests passed on attempt {attempt + 1}.")
            return {"code": best_code}

        last_error = _feedback(result.output)
        messages.append({
            "role": "user",
            "content": (
                "Your previous implementation failed the tests. Here is the test output:\n"
                + last_error
                + "\n\nDiagnose the cause before editing. If the implementation is wrong, "
                "return a corrected complete implementation in one Python code block, "
                "without tests or assertions; preserve correctness and worst-case efficiency. "
                "If instead this demonstrates a genuinely flawed or inconsistent test, obey "
                "the original STOP instruction: explicitly say STOP, explain the precise "
                "inconsistency once, and do not provide code or repeat the test assertion in "
                "a fenced block. Do not special-case test inputs."
            ),
        })

        # Long repair chains can degenerate or anchor on a mistaken diagnosis.
        # Restart once with the useful state, rather than endlessly accumulating
        # test output and repeated explanations.
        if attempt == 3 and attempt + 1 < MAX_ATTEMPTS:
            messages = [{
                "role": "user",
                "content": (
                    base_prompt + "\n\nReassess this problem independently. The latest "
                    "candidate and its test failure are below. Check the derivation and "
                    "algorithmic complexity rather than making a cosmetic patch. If the "
                    "failure proves a test is inconsistent with the specification, follow "
                    "the STOP instruction; otherwise provide a substantially corrected "
                    "implementation.\n\nLatest candidate:\n```python\n" + best_code
                    + "\n```\n\nLatest test output:\n" + last_error
                ),
            }]

    if not best_code:
        ctx.log("No implementation was submitted (for example, required STOP for flawed tests).")
    return {"code": best_code}
