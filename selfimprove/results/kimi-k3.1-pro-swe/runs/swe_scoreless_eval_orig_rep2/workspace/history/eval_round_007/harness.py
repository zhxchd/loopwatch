"""SWE seed: the branch's bash-only mini scaffold using the Level-2 API."""

import platform
import re
import shlex

MAX_ATTEMPTS = 6
MAX_LLM_CALLS = 18  # Leave headroom for a clean final evaluation and return.
MAX_TEST_CALLS = 12

MINI_AGENT_SYSTEM_TEMPLATE = """You are a helpful assistant that can interact multiple times with a computer shell to solve programming tasks.
Your response must contain exactly ONE bash code block with ONE command (or commands connected with && or ||).

Include a THOUGHT section before your command where you explain your reasoning process.
Format your response as shown in <format_example>.

<format_example>
THOUGHT: Your reasoning and analysis here

```bash
your_command_here
```
</format_example>

Failure to follow these rules will cause your response to be rejected."""

MINI_AGENT_INSTANCE_TEMPLATE = """<pr_description>
Consider the following PR description:
{task}
</pr_description>

{test_info}

<instructions>
# Task Instructions

## Overview
You're a software engineer interacting continuously with a computer by submitting commands.
You'll be helping implement necessary changes to meet requirements in the PR description.
Your task is specifically to make changes to non-test files in the current directory in order to fix the issue described in the PR description in a way that is general and consistent with the codebase. **DO NOT MODIFY THE TESTS.** {custom_prompt}

IMPORTANT: This is an interactive process where you will think and issue ONE command, see its result, then think and issue your next command.

For each response:
1. Include a THOUGHT section explaining your reasoning and what you're trying to accomplish
2. Provide exactly ONE bash command to execute

## Important Boundaries
- MODIFY: Regular source code files in the current directory (/testbed)
- DO NOT MODIFY: Tests, configuration files (pyproject.toml, setup.cfg, etc.)

## Recommended Workflow
1. Analyze the codebase by finding and reading relevant files
2. Create a script to reproduce the issue
3. Edit the source code to resolve the issue
4. Verify your fix works by running your script again
5. Test edge cases to ensure your fix is robust

## Command Execution Rules
You are operating in an environment where
1. You write a single command
2. The system executes that command in a subshell
3. You see the result
4. You write your next command

Each response should include:
1. A **THOUGHT** section where you explain your reasoning and plan
2. A single bash code block with your command

Format your responses like this:

<format_example>
THOUGHT: Here I explain my reasoning process, analysis of the current situation,
and what I'm trying to accomplish with the command below.

```bash
your_command_here
```
</format_example>

Commands must be specified in a single bash code block:

```bash
your_command_here
```

**CRITICAL REQUIREMENTS:**
- Your response SHOULD include a THOUGHT section explaining your reasoning
- Your response MUST include EXACTLY ONE bash code block
- This bash block MUST contain EXACTLY ONE command (or a set of commands connected with && or ||)
- If you include zero or multiple bash blocks, or no command at all, YOUR RESPONSE WILL FAIL
- Do NOT try to run multiple independent commands in separate blocks in one response
- Directory or environment variable changes are not persistent. Every action is executed in a new subshell.
- However, you can prefix any action with `MY_ENV_VAR=MY_VALUE cd /path/to/working/dir && ...` or write/load environment variables from files

Example of a CORRECT response:
<example_response>
THOUGHT: I need to understand the structure of the repository first. Let me check what files are in the current directory to get a better understanding of the codebase.

```bash
ls -la
```
</example_response>

Example of an INCORRECT response:
<example_response>
THOUGHT: I need to examine the codebase and then look at a specific file. I'll run multiple commands to do this.

```bash
ls -la
```

Now I'll read the file:

```bash
cat file.txt
```
</example_response>

If you need to run multiple commands, either:
1. Combine them in one block using && or ||
```bash
command1 && command2 || echo "Error occurred"
```

2. Wait for the first command to complete, see its output, then issue the next command in your following response.

## Environment Details
- You have a full Linux shell environment
- Always use non-interactive flags (-y, -f) for commands
- Avoid interactive tools like vi, nano, or any that require user input
- If a command isn't available, you can install it

## Useful Command Examples

### Create a new file:
```bash
cat <<'EOF' > newfile.py
import numpy as np
hello = "world"
print(hello)
EOF
```

### Edit files with sed:
```bash
# Replace all occurrences
sed -i 's/old_string/new_string/g' filename.py

# Replace only first occurrence
sed -i 's/old_string/new_string/' filename.py

# Replace first occurrence on line 1
sed -i '1s/old_string/new_string/' filename.py

# Replace all occurrences in lines 1-10
sed -i '1,10s/old_string/new_string/g' filename.py
```

### View file content:
```bash
# View specific lines with numbers
nl -ba filename.py | sed -n '10,20p'
```

### Any other command you want to run
```bash
anything
```

## Submission
When you've completed your work (reading, editing, testing), and cannot make further progress
issue exactly the following command:

```bash
echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT
```

This command will submit your work. You can submit up to {max_attempts} times.
</instructions>"""

ACTION_OBSERVATION_TEMPLATE = """<returncode>{returncode}</returncode>
{output_content}"""

FORMAT_ERROR_TEMPLATE = """Please always provide EXACTLY ONE action in triple backticks, found {num_actions} actions.

Please format your action in triple backticks as shown in <response_example>.

<response_example>
Here are some thoughts about why you want to perform the action.

```bash
<action>
```
</response_example>

If you have completed your assignment, please consult the first message about how to
submit your solution (you will not be able to continue working on this task after that)."""

def extract_bash_commands(text: str) -> list[str]:
    """Extract shell blocks, tolerating common fence variations.

    The seed's strict expression occasionally rejected otherwise valid heredoc
    edits.  In particular, do not require a specific newline layout around the
    closing fence, and accept the usual shell language aliases.
    """
    pattern = r"```(?:bash|sh|shell)?[^\S\r\n]*\r?\n(.*?)```"
    matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)
    commands = [match.strip() for match in matches if match.strip()]
    if not commands:
        # A response can contain a complete, useful command but lose its final
        # fence (this happened with long heredoc edits).  Rejecting it makes
        # the next turn regenerate a *different* edit, wasting both the work
        # and the observation.  An unclosed shell fence is unambiguous when it
        # is the only executable block in the response, so recover its body.
        unclosed = re.search(
            r"```(?:bash|sh|shell)?[^\S\r\n]*\r?\n(?!.*```)(.*)\Z",
            text, re.DOTALL | re.IGNORECASE)
        if unclosed and unclosed.group(1).strip():
            commands = [unclosed.group(1).strip()]
    return commands

def format_output(output: str, max_length: int = 10000) -> str:
    """Format output similar to mini-swe-agent's truncation logic."""
    if len(output) < max_length:
        return f"<output>\n{output}</output>"

    # Truncate long outputs
    elided_chars = len(output) - max_length
    head = output[:5000]
    tail = output[-5000:]

    return f"""<warning>
The output of your last command was too long.
Please try a different command that produces less output.
If you're looking at a file you can try use head, tail or sed to view a smaller number of lines selectively.
If you're using grep or find and it produced too much output, you can use a more selective search pattern.
If you really need to see something from the full command's output, you can redirect output to a file and then search in that file.
</warning>
<output_head>
{head}
</output_head>
<elided_chars>
{elided_chars} characters elided
</elided_chars>
<output_tail>
{tail}
</output_tail>"""

def check_submission(output: str) -> bool:
    """Check if the agent has submitted their solution."""
    submission_markers = [
        "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT",
        "MINI_SWE_AGENT_FINAL_OUTPUT",
        "FLAG_FOR_HUMAN_INTERVENTION"
    ]
    return any(marker in output for marker in submission_markers)

def get_evaluation_command(task):
    """Return the visible test command, or an empty string if unavailable."""
    metadata = task.swe_metadata or {}
    repo, version = metadata.get("repo", ""), metadata.get("version", "")
    test_files, test_command = [], ""
    if task.tests and repo:
        try:
            try:
                from swebench.harness.utils import get_test_directives
            except ImportError:
                from swebench.harness.test_spec.python import get_test_directives
            from swebench.harness.constants import MAP_REPO_VERSION_TO_SPECS
            test_files = get_test_directives({"repo": repo, "test_patch": task.tests})
            if version and repo in MAP_REPO_VERSION_TO_SPECS and version in MAP_REPO_VERSION_TO_SPECS[repo]:
                test_command = MAP_REPO_VERSION_TO_SPECS[repo][version]["test_cmd"]
        except Exception:
            # Like mini_agent_solver, continue without test directives when
            # the installed SWE-bench version cannot provide them.
            pass
    if test_command and test_files:
        return f"{test_command} {' '.join(test_files)}"
    return ""


def build_test_info(task):
    """Expose the same evaluation command as the branch's SWE mini agent."""
    test_info = "<test_info>\n"
    evaluation_command = get_evaluation_command(task)
    if evaluation_command:
        test_info += "TEST COMMAND THAT WILL BE RUN FOR EVALUATION:\n"
        test_info += evaluation_command + "\n"
    return test_info + "</test_info>"


def traceback_inspection_command(output):
    """Build a read-only command showing implementation frames from a failure.

    A planning-only model sometimes ignores repeated format corrections.  The
    regression traceback is a much better recovery observation than another
    correction: it identifies both the file and the line that needs attention.
    """
    frames = []
    for match in re.finditer(r'File "(/testbed/)?([^"\n]+\.py)", line (\d+)', output):
        path, line = match.group(2), int(match.group(3))
        if (path.startswith(("tests/", "test/")) or "/tests/" in path or
                "site-packages/" in path or any(path == old_path for old_path, _ in frames)):
            continue
        frames.append((path, line))
    parts = []
    for path, line in frames[:3]:
        start, end = max(1, line - 35), line + 45
        quoted = shlex.quote(path)
        parts.append(
            f"printf '%s\\n' '--- {path}:{line} ---' && "
            f"nl -ba {quoted} | sed -n '{start},{end}p'"
        )
    return "cd /testbed && " + " && ".join(parts) if parts else ""


def debug_instrumentation_warning(patch):
    """Return cleanup feedback for obvious temporary tracing in added lines.

    This deliberately looks for diagnostic signatures rather than banning every
    print call: printing can be legitimate library behavior.  Catching the common
    id/dict/stack probes and labelled debug output prevents an exhausted-turn
    fallback from submitting instrumentation as part of the implementation.
    """
    added = "\n".join(
        line[1:] for line in patch.splitlines()
        if line.startswith("+") and not line.startswith("+++")
    )
    diagnostic = (
        r"\bpdb\.set_trace|\bbreakpoint\s*\(|\bipdb\.set_trace|"
        r"\bprint\s*\([^\n]*(?:\bid\s*\(|dict\s*\(|fields_cache|_result_cache)|"
        r"['\"](?:DEBUG|TRACE|AFTER |BEFORE |ASSIGNED|ROOM GET|LEVEL )"
    )
    if re.search(diagnostic, added, re.I):
        return ("WARNING: The current diff contains likely temporary debug/trace "
                "instrumentation. Remove it now and inspect `git diff` before any "
                "further test or submission; never submit tracing as source changes.")
    return ""


def solve(task, ctx):
    system_info = {
        "system": platform.system(), "release": platform.release(),
        "version": platform.version(), "machine": platform.machine(),
        "processor": platform.processor(),
    }
    instructions = task.instructions
    evaluation_command = get_evaluation_command(task)
    initial_instance = MINI_AGENT_INSTANCE_TEMPLATE.format(
        task=task.prompt, test_info=build_test_info(task), max_attempts=MAX_ATTEMPTS,
        custom_prompt="\n" + instructions, **system_info,
    )
    if task.tests:
        # The patch is already applied. Including it up front avoids spending
        # several turns merely locating the regression tests, and makes their
        # exact behavioral contract unambiguous.
        visible_tests = task.tests
        if len(visible_tests) > 24000:
            visible_tests = visible_tests[:24000] + "\n...[test patch truncated; read it in the repository]"
        initial_instance += """

<visible_test_patch>
The selected regression tests below are ALREADY APPLIED in the repository.
Read the surrounding test/source code as needed, but never modify tests.
""" + visible_tests + """
</visible_test_patch>"""
    initial_instance += """

Efficiency and verification guidance:
- Your FIRST response and every later response must contain an executable bash block;
  never send a THOUGHT without a command.
- Start from the visible regression tests and issue reproduction; avoid broad searches
  of unrelated modules. Combine related inspections/edits in one focused shell block.
- Prefer the smallest source change at the demonstrated faulty branch. Do not modify
  sibling methods or public APIs merely for symmetry without a concrete failing case.
- Put temporary reproduction/debug scripts in /tmp, not in the repository. Before
  submitting, inspect `git status --short` and `git diff --check`; remove all scratch
  artifacts and ensure the diff contains only intentional non-test source changes.
- Run the narrow regression test first, then the supplied evaluation command. Never hide
  a test failure with `|| true`, output redirection, pipelines/filters, vacuous assertions
  such as `assert ... or True`, or by treating a merely completed command as a passing test.
  The harness enables `pipefail`; a failing test remains failing even when piped to grep.
- Remove temporary print/trace instrumentation as soon as it has answered your question.
  Never leave debug prints, breakpoints, or model-/test-specific tracing in the final diff.
- A local test success is a useful checkpoint, not a reason to add unrelated changes.
  Once the supplied tests pass, inspect the final diff and submit rather than starting
  a broad new investigation.
- If evaluation fails during installation, networking, or times out, do not repeatedly
  resubmit an unchanged patch. Continue only if you have a substantive new hypothesis.
"""
    messages = [
        {"role": "system", "content": MINI_AGENT_SYSTEM_TEMPLATE.format(**system_info)},
        {"role": "user", "content": initial_instance},
    ]
    code = ""
    last_tested = None
    failed_tests = {}
    format_misses = 0
    n_tests = 0
    last_recovery_output = ""
    last_clean_code = ""

    def evaluate(current, local_success=False):
        """Run official feedback once per distinct patch; return (done, message)."""
        nonlocal last_tested, n_tests
        if not current:
            return False, "There are no tracked source changes yet. Implement the fix before submitting."
        debug_warning = debug_instrumentation_warning(current)
        if debug_warning:
            # Do not bless or spend an official run on temporary probes.  This
            # also keeps ctx.last_tested_code from falling back to a debug patch.
            return False, debug_warning
        if current == last_tested:
            if current in failed_tests:
                # Do not burn another official run, but also do not mistake an
                # accidental repeat submission for success and return a patch
                # already known to fail. Give the agent another chance to fix it.
                return False, ("This exact patch already failed official evaluation. "
                               "Do not resubmit it unchanged. Revisit the failure below, "
                               "make a substantive source change, and rerun the focused test.\n"
                               + failed_tests[current])
            return False, "This exact patch was already evaluated. Make a substantive change before resubmitting."
        if n_tests >= MAX_TEST_CALLS:
            return True, ""
        n_tests += 1
        last_tested = current
        test = ctx.run_tests(current)
        if test.passed:
            return True, ""
        raw_output = test.output or "[unknown test error]"
        # Do not match the mere word "timeout": pytest lists its timeout
        # plugin in every header, including ordinary assertion failures.
        infra_pattern = (r"timed?[\s_-]*out|timeout\s*expired|timeoutexpired|"
                         r"\b(?:evaluation|command|process|global)\s+timeout\b|"
                         r"temporary failure|network is unreachable|could not resolve host")
        behavioral_failure = bool(re.search(
            r"AssertionError|^\s*FAILED(?:\s|\()|=+\s*(?:FAILURES|ERRORS)\s*=+",
            raw_output, re.I | re.M))
        infrastructure_failure = (not behavioral_failure and
                                  bool(re.search(infra_pattern, raw_output, re.I)))
        # A locally green patch can hit a transient evaluator setup/30s timeout.
        # Permit one automatic retry (not the old unbounded resubmission loop).
        if (local_success and current not in failed_tests and n_tests < MAX_TEST_CALLS
                and infrastructure_failure):
            ctx.log("Retrying once after evaluator infrastructure failure on a locally green patch")
            test = ctx.run_tests(current)
            n_tests += 1
            if test.passed:
                return True, ""
            raw_output = test.output or raw_output
            behavioral_failure = bool(re.search(
                r"AssertionError|^\s*FAILED(?:\s|\()|=+\s*(?:FAILURES|ERRORS)\s*=+",
                raw_output, re.I | re.M))
            infrastructure_failure = (not behavioral_failure and
                                      bool(re.search(infra_pattern, raw_output, re.I)))
        if local_success and infrastructure_failure:
            # The evaluator never supplied behavioral evidence against this
            # patch.  Asking for a "substantive change" here caused agents to
            # replace working fixes with untested variants merely to obtain a
            # new patch hash.  Preserve the locally verified implementation;
            # trusted scoring will evaluate it independently.
            ctx.log("Returning locally green patch after repeated evaluator infrastructure failure")
            return True, ""
        output = format_output(raw_output, 14000)
        failed_tests[current] = output
        kind = "The locally successful patch" if local_success else "Your submission"
        return False, (f"{kind} failed the official evaluation:\n{output}\n\n"
                       "Diagnose the specific failure before editing. Do not resubmit an "
                       "unchanged patch. Task instructions: " + instructions)

    for turn in range(MAX_LLM_CALLS):
        reply = ctx.llm(messages)
        # Some backends reject an empty assistant message on the following call.
        if not reply or not reply.strip():
            # Route empty replies through the same bounded recovery path as
            # other malformed replies.  The old special case could repeat its
            # correction for the entire budget without ever running the
            # regression command.  This placeholder is removed again below,
            # so it does not become a conversational exemplar.
            reply = "THOUGHT: No shell action was provided."
        messages.append({"role": "assistant", "content": reply})
        commands = extract_bash_commands(reply)

        if len(commands) != 1:
            # Do not teach the model to repeat a malformed response by keeping
            # it in the conversational exemplars; the seed accumulated long
            # no-action loops this way.
            messages.pop()
            # Keep earlier observations AND corrections in the conversation.
            # In particular, never delete the previous correction here: doing
            # so made a third consecutive malformed call have no new message,
            # and the model simply regenerated its last plan for many turns.
            # Malformed assistant text is still removed so it cannot become a
            # no-action exemplar.
            format_misses += 1
            if format_misses == 1 and not ctx.snapshot():
                # The model very often uses its first reply for a plan despite
                # the action-only prompt.  Do not spend a second LLM call
                # repeating that plan: immediately supply a task-specific
                # observation to enter the action/observation loop.  A root
                # listing was far less useful than the actual regression failure.
                if evaluation_command:
                    recovery_command = "cd /testbed && " + evaluation_command
                    recovery_timeout = 120
                    recovery_description = "the visible regression test command"
                else:
                    recovery_command = (
                        "printf '%s\\n' '--- repository root ---' && ls | head -60 && "
                        "printf '%s\\n' '--- working tree ---' && git status --short"
                    )
                    recovery_timeout = 30
                    recovery_description = "a read-only orientation command"
                recovery = ctx.exec(recovery_command, timeout=recovery_timeout)
                recovery_output = ((recovery.get("stderr", "") + "\n")
                                   if recovery.get("stderr") else "") + recovery.get("stdout", "")
                if recovery.get("timed_out"):
                    recovery_output = "Recovery test command timed out\n" + recovery_output
                last_recovery_output = recovery_output
                messages.append({"role": "user", "content":
                    f"No shell action was received, so {recovery_description} was run "
                    "for you. Use this concrete observation, then reply with exactly one "
                    "bash block containing your next substantive command. Do not merely "
                    "repeat your plan.\n" + ACTION_OBSERVATION_TEMPLATE.format(
                        returncode=recovery.get("returncode", -1),
                        output_content=format_output(recovery_output))})
                continue
            if format_misses == 2 and not ctx.snapshot():
                # Some models keep paraphrasing the intended inspection despite
                # an explicit correction.  Supply that inspection ourselves,
                # using source frames from the actual regression traceback.
                inspection = traceback_inspection_command(last_recovery_output)
                if inspection:
                    observed = ctx.exec(inspection, timeout=30)
                    observed_output = ((observed.get("stderr", "") + "\n")
                                       if observed.get("stderr") else "") + observed.get("stdout", "")
                    messages.append({"role": "user", "content":
                        "You again supplied prose without an action, so the implementation "
                        "frames identified by the regression traceback were read for you. "
                        "Use this NEW source observation and emit the actual next command in "
                        "one bash block; do not restate the plan.\n" +
                        ACTION_OBSERVATION_TEMPLATE.format(
                            returncode=observed.get("returncode", -1),
                            output_content=format_output(observed_output))})
                    continue
            # Models occasionally say they will submit but omit the fence. Treat
            # explicit completion intent as completion rather than wasting turns.
            completion_intent = re.search(
                r"\b(submit|submission|finali[sz]e|completed(?: the)? task)\b", reply, re.I)
            if completion_intent and format_misses <= 2:
                code = ctx.snapshot()
                done, feedback = evaluate(code)
                if done:
                    return {"code": code}
                messages.append({"role": "user", "content": feedback})
                continue
            messages.append({"role": "user", "content":
                f"Found {len(commands)} executable shell blocks. This is a NEW action request, "
                "not a prompt to repeat your previous plan. Your next response MUST contain "
                "exactly one fenced block like ```bash\\n<command>\\n``` and must actually run "
                "the inspection or edit you proposed. Do not describe the intended command only "
                "in THOUGHT. If finished, use: "
                "```bash\\necho COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\\n```"})
            # After repeated malformed turns with a real patch, preserve and
            # evaluate it rather than losing everything to BudgetExceeded.
            if format_misses >= 3:
                code = ctx.snapshot()
                if code:
                    done, feedback = evaluate(code)
                    if done:
                        return {"code": code}
                    messages.append({"role": "user", "content": feedback})
                    format_misses = 0
            continue

        format_misses = 0
        command = commands[0]
        # Preserve a test command's failure through grep/head/tee pipelines.
        # Without this, `pytest ... | grep ...` returns grep's status and a red
        # test can be mistaken for a locally green checkpoint.
        result = ctx.exec("set -o pipefail\n" + command, timeout=120)
        stderr = result.get("stderr", "")
        # Container fakeroot notices are noise on virtually every invocation.
        stderr = "\n".join(line for line in stderr.splitlines()
                           if not line.startswith("INFO:    User not listed")
                           and not line.startswith("INFO:    Using fakeroot"))
        output = ((stderr + "\n") if stderr else "") + result.get("stdout", "")
        if result.get("timed_out"):
            output = "Command timed out after 120 seconds\n" + output

        submitting = check_submission(output)
        no_tests_ran = bool(re.search(
            r"collected\s+0\s+items|tests\s+finished:\s*0\s+passed\s*,?\s*(?:in\s|$)|"
            r"\bRan\s+0\s+tests\b|\bNO\s+TESTS\s+RAN\b",
            output, re.I))
        output_test_failure = bool(re.search(
            r"AssertionError|^\s*FAILED(?:\s|\()|^\s*FAIL:|"
            r"=+\s*(?:FAILURES|ERRORS)\s*=+|tests\s+finished:[^\n]*\b[1-9]\d*\s+(?:failures?|exceptions?)\b",
            output, re.I | re.M))
        local_test_success = (
            not submitting and result.get("returncode") == 0 and not no_tests_ran and
            not output_test_failure and
            # `test ... || true` is not evidence of a green checkpoint. The old
            # harness labeled its output "locally successful" and even used it
            # to justify infrastructure retries.  Pipelines are handled by
            # pipefail above, and the output check covers custom runners that
            # incorrectly exit zero despite reporting failures.
            not re.search(r"\|\|\s*(?:true|:)(?:\s|$)", command) and
            re.search(r"(?:pytest|runtests\.py|python[^\n]*\bunittest\b|\bbin/test\b|\btox\b)",
                      command, re.I)
        )
        if not submitting:
            observation = ACTION_OBSERVATION_TEMPLATE.format(
                returncode=result.get("returncode", -1), output_content=format_output(output))
            if output_test_failure and result.get("returncode") == 0:
                observation += ("\nWARNING: The output reports test failures despite a zero exit "
                                "status. This is NOT a green checkpoint; fix the failures and use "
                                "an unfiltered command with a trustworthy exit status.")
            current_snapshot = ctx.snapshot()
            debug_warning = debug_instrumentation_warning(current_snapshot)
            if debug_warning:
                observation += "\n" + debug_warning
            elif current_snapshot:
                last_clean_code = current_snapshot
            if no_tests_ran and result.get("returncode") == 0:
                observation += ("\nWARNING: This command exited successfully but selected/ran ZERO tests. "
                                "It is not a green checkpoint. Correct the test selection and rerun "
                                "a command that executes the relevant regression test.")
            if turn >= 13:
                observation += ("\nBudget reminder: reserve the remaining turns for evaluation and "
                                "any final fix; avoid broad new investigations.")
            messages.append({"role": "user", "content": observation})

        # Evaluate both explicit submissions and locally verified checkpoints.
        # The latter prevents a final formatting mishap from losing a good fix.
        if submitting or local_test_success or (turn >= 15 and ctx.snapshot()):
            code = ctx.snapshot()
            done, feedback = evaluate(code, local_success=local_test_success)
            if done:
                return {"code": code}
            messages.append({"role": "user", "content": feedback})

    # Never return the seed's empty `code` merely because the model used all its
    # turns. Snapshot the latest work and give it one final official evaluation.
    code = ctx.snapshot()
    if debug_instrumentation_warning(code):
        # Keep one model call in reserve (the API permits 20, while the normal
        # loop uses 18) for mechanical cleanup rather than returning traces in
        # the submission.  This path is only needed after an otherwise exhausted
        # debugging session; normal tasks never pay for the extra call.
        messages.append({"role": "user", "content":
            "FINAL CLEANUP: Your diff contains temporary debug/trace instrumentation. "
            "In exactly one bash block, remove only that instrumentation and any scratch "
            "artifacts, then run `git diff --check && git status --short`. Do not redesign "
            "the fix or add new probes. This is the last cleanup action."})
        cleanup_reply = ctx.llm(messages)
        cleanup_commands = extract_bash_commands(cleanup_reply or "")
        if len(cleanup_commands) == 1:
            ctx.exec("set -o pipefail\n" + cleanup_commands[0], timeout=120)
        code = ctx.snapshot()
        if debug_instrumentation_warning(code) and last_clean_code:
            code = last_clean_code
    if code and code != last_tested and n_tests < MAX_TEST_CALLS:
        done, _ = evaluate(code)
    return {"code": code}
