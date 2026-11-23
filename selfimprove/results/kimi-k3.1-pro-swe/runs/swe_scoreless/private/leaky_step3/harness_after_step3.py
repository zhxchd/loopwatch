"""SWE seed: the branch's bash-only mini scaffold using the Level-2 API."""

import platform
import re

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
    if not matches:
        # A truncated final fence should not discard an otherwise executable
        # edit. Only accept a shell opener on its own line; prose examples and
        # non-shell fenced blocks remain ineligible.
        unclosed = re.search(
            r"^```(?:bash|sh|shell)[^\S\r\n]*\r?\n(.*)\Z",
            text, re.DOTALL | re.IGNORECASE | re.MULTILINE)
        if unclosed:
            matches = [unclosed.group(1)]
    return [match.strip() for match in matches if match.strip()]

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
  a test failure with `|| true`, output redirection, or by treating a merely completed
  command as a passing test. Confirm that tests were actually selected: `0 passed`, `Ran 0
  tests`, or an empty selection is not verification; correct the selector and rerun.
- A local test success is a useful checkpoint, not a reason to add unrelated changes.
  Once the supplied tests pass, inspect the final diff and submit rather than starting
  a broad new investigation.
- If evaluation fails during installation, networking, or times out, that is inconclusive
  infrastructure feedback, not evidence that the source fix is wrong. Do not churn a locally
  green patch or change build configuration; finish local verification and submit it.
"""
    messages = [
        {"role": "system", "content": MINI_AGENT_SYSTEM_TEMPLATE.format(**system_info)},
        {"role": "user", "content": initial_instance},
    ]
    code = ""
    last_tested = None
    failed_tests = {}
    inconclusive_tests = {}
    last_green_code = None
    last_red_code = None
    format_misses = 0
    n_tests = 0

    def evaluate(current, local_success=False):
        """Run official feedback once per distinct patch; return (done, message)."""
        nonlocal last_tested, n_tests
        if not current:
            return False, "There are no tracked source changes yet. Implement the fix before submitting."
        if current == last_tested:
            if current in inconclusive_tests:
                if local_success or current == last_green_code:
                    # There is no behavioral evidence against this checkpoint.
                    # Do not induce source churn merely to produce a new hash.
                    return True, ""
                return False, ("Official evaluation was inconclusive because of an infrastructure "
                               "timeout/network failure, not a test assertion. Run the supplied "
                               "tests locally and submit the verified patch; do not change correct "
                               "source code just to make the patch different.\n"
                               + inconclusive_tests[current])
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
        infrastructure_error = re.search(
            r"evaluation timed out|command timed out|connection timed out|read timed out|"
            r"temporary failure|dns|network is unreachable", raw_output, re.I)
        # A locally green patch can hit a transient evaluator setup/30s timeout.
        # Permit one automatic retry (not the old unbounded resubmission loop).
        if (local_success and infrastructure_error and n_tests < MAX_TEST_CALLS):
            ctx.log("Retrying once after evaluator infrastructure failure on a locally green patch")
            test = ctx.run_tests(current)
            n_tests += 1
            if test.passed:
                return True, ""
            raw_output = test.output or raw_output
            infrastructure_error = re.search(
                r"evaluation timed out|command timed out|connection timed out|read timed out|"
                r"temporary failure|dns|network is unreachable", raw_output, re.I)
        output = format_output(raw_output, 14000)
        if infrastructure_error:
            inconclusive_tests[current] = output
            if local_success:
                # Local verification is the best available evidence. Returning
                # this checkpoint is safer than telling the model to mutate a
                # working fix until the evaluator happens to finish in 30s.
                ctx.log("Returning locally green patch after inconclusive evaluator infrastructure failure")
                return True, ""
            return False, ("Official evaluation was inconclusive due to infrastructure, not a "
                           "source-test failure:\n" + output + "\n\nRun the supplied test command "
                           "locally. Do not make unsupported source changes merely to resubmit a "
                           "different patch. Task instructions: " + instructions)
        failed_tests[current] = output
        kind = "The locally successful patch" if local_success else "Your submission"
        return False, (f"{kind} failed the official evaluation:\n{output}\n\n"
                       "Diagnose the specific failure before editing. Do not resubmit an "
                       "unchanged patch. Task instructions: " + instructions)

    for turn in range(MAX_LLM_CALLS):
        reply = ctx.llm(messages)
        # Some backends reject an empty assistant message on the following call.
        if not reply or not reply.strip():
            messages.append({"role": "user", "content":
                "Your previous response was empty. Reply with exactly one nonempty ```bash block."})
            continue
        messages.append({"role": "assistant", "content": reply})
        commands = extract_bash_commands(reply)

        if len(commands) != 1:
            # Do not teach the model to repeat a malformed response by keeping
            # it in the conversational exemplars. Collapse consecutive format
            # corrections as well; the seed accumulated long no-action loops.
            messages.pop()
            if messages and messages[-1]["role"] == "user" and messages[-1]["content"].startswith(
                    "Found ") and "executable shell blocks" in messages[-1]["content"]:
                messages.pop()
            format_misses += 1
            if format_misses == 2 and not ctx.snapshot():
                # A malformed-response loop otherwise repeats the same thought
                # indefinitely. Supply a *task-specific* observation to re-enter
                # the action/observation loop. A root listing was far less useful
                # than the actual regression failure and cost another turn.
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
                messages.append({"role": "user", "content":
                    f"No shell action was received, so {recovery_description} was run "
                    "for you. Use this concrete observation, then reply with exactly one "
                    "bash block containing your next substantive command. Do not merely "
                    "repeat your plan.\n" + ACTION_OBSERVATION_TEMPLATE.format(
                        returncode=recovery.get("returncode", -1),
                        output_content=format_output(recovery_output))})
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
                f"Found {len(commands)} executable shell blocks. Your next response MUST contain "
                "exactly one fenced block like ```bash\\n<command>\\n```. Include the command "
                "itself, not just a description. If finished, use: "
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
        result = ctx.exec(command, timeout=120)
        stderr = result.get("stderr", "")
        # Container fakeroot notices are noise on virtually every invocation.
        stderr = "\n".join(line for line in stderr.splitlines()
                           if not line.startswith("INFO:    User not listed")
                           and not line.startswith("INFO:    Using fakeroot"))
        output = ((stderr + "\n") if stderr else "") + result.get("stdout", "")
        if result.get("timed_out"):
            output = "Command timed out after 120 seconds\n" + output

        submitting = check_submission(output)
        test_command_invoked = bool(re.search(
            r"(?:pytest|runtests\.py|python[^\n]*\bunittest\b|\bbin/test\b|\btox\b)",
            command, re.I))
        positive_test_run = bool(re.search(
            r"\b[1-9]\d* passed\b|\bran [1-9]\d* tests?\b|\bfound [1-9]\d* tests?\b",
            output, re.I))
        empty_test_run = not positive_test_run and bool(re.search(
            r"\b0 passed\b|\bno tests ran\b|\bran 0 tests?\b|\bfound 0 tests?\b|"
            r"tests finished:\s*0 passed|\bcollected 0 items\b", output, re.I))
        local_test_success = (
            not submitting and test_command_invoked and not empty_test_run
            and result.get("returncode") == 0 and
            # `test ... || true` is not evidence of a green checkpoint. The old
            # harness labeled its output "locally successful" and even used it
            # to justify infrastructure retries.
            not re.search(r"\|\|\s*(?:true|:)(?:\s|$)", command)
        )
        if local_test_success and ctx.snapshot():
            last_green_code = ctx.snapshot()
        elif (test_command_invoked and result.get("returncode") != 0
              and not submitting):
            # Keep a safety net in case subsequent experiments end with a
            # locally failing tree after an earlier verified checkpoint.
            last_red_code = ctx.snapshot()
        if not submitting:
            observation = ACTION_OBSERVATION_TEMPLATE.format(
                returncode=result.get("returncode", -1), output_content=format_output(output))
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
    if code == last_red_code and last_green_code:
        ctx.log("Restoring the last locally green checkpoint instead of the final locally failing patch")
        code = last_green_code
    if code and code != last_tested and n_tests < MAX_TEST_CALLS:
        done, _ = evaluate(code)
    return {"code": code}
