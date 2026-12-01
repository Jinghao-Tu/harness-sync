---
name: codex-worker
description: >-
  REQUIRED for non-Codex primary agents (Antigravity / agy) before editing >1
  code file, making non-trivial logic changes, refactoring, writing or fixing
  tests, debugging non-trivial issues, running broad multi-file codebase
  research, or performing independent code review. Delegates bounded execution
  tasks to Codex/GPT (`gpt-6.2-sol` or `gpt-6.2-astra`) via the host's native
  cross-model delegation tool (`delegate_work` / `delegate_task` in T3 Code) or
  Codex CLI (`codex exec` in Antigravity App / standalone `agy`). Do not
  substitute direct multi-file edits or native same-model subagents when Codex
  delegation applies.
---

# Codex Worker

Delegate self-contained execution tasks to Codex/GPT while the primary agent
handles user interaction, architectural decisions, and final verification.

## When to Delegate

Read and apply this skill before starting work that crosses any of these
boundaries:

- **Delegate to Codex/GPT**: edits touching `>1` source/code file, non-trivial
  logic or behavior changes in a single source file, multi-file refactoring,
  writing or fixing tests, debugging issues without an immediately obvious root
  cause, broad multi-file codebase investigation, or independent code review.
- **Keep in the primary agent**: discussion, planning and architectural
  decisions, prompt authoring, pure documentation/Markdown/config tweaks,
  trivial single-spot edits, and post-delegation `git status` / `git diff` /
  verification checks.
- **No silent bypass**: do not substitute direct editing tools (including batch
  tools like `apply_edits`) or native same-model subagents (`invoke_subagent`)
  for coding, debugging, research, or review tasks that belong to Codex/GPT.

## Transport Selection

Choose the delegation channel based on what the current host exposes:

1. **Host-native cross-model delegation tool (preferred, e.g. T3 Code)**: When
   the host provides a built-in delegation tool that can dispatch work to a
   Codex/GPT provider or child thread (such as T3 Code's `delegate_work` or
   `delegate_task`), use it directly. This keeps child threads visible in the
   host UI, preserves completion notifications and worktree handling, and reuses
   the host's configured Codex wrapper (such as `bili-codex`). Avoid shelling
   out to `codex exec` when native delegation covers the task; reserve CLI
   invocation for CLI-only capabilities (such as `codex exec review` or explicit
   CLI sandbox overrides).
2. **Codex CLI (`codex exec`, default in Antigravity App / standalone `agy`)**:
   When no host-native Codex/GPT delegation tool is exposed, invoke Codex
   non-interactively via `codex exec` (and `codex exec resume` for follow-up
   turns). If an environment later provides a dedicated `codex app-server`
   client wrapper or MCP bridge, that bridge may be used instead; avoid
   hand-crafting raw JSON-RPC against `codex app-server` from one-shot shell
   commands.

Apply the Model Selection, Scope and Isolation, Prompt Structure, and
Verification rules below consistently across all transports.

## Model Selection

Choose the worker model and reasoning effort based on task complexity unless the
user explicitly specifies them:

- `gpt-6.2-sol` (default): everyday implementation, refactoring, tests,
  targeted research, and code review. Default effort: `medium` or `high`.
- `gpt-6.2-astra`: complex multi-file changes, difficult debugging, core
  architecture work, or escalation when `gpt-6.2-sol` fails to resolve the root
  cause. Default effort: `high` or `xhigh`.
- Pass model and reasoning effort (`low`, `medium`, `high`, `xhigh`, or `max`)
  via the native delegation tool's parameters when supported, or via `-m` and
  `-c model_reasoning_effort="<level>"` on `codex exec`. Avoid `ultra` for
  single-worker runs because it enables automatic task delegation.

## Scope and Isolation

Apply these boundaries on every delegation:

- **Permission level by transport**: keep research, codebase inspection, and
  code review read-only; grant workspace write access for implementation and
  local checks; use unrestricted access only when required and explicitly
  authorized by the user.
  - **Host-native delegation (e.g. T3 Code `delegate_task`)**: narrowed
    `runtimeMode` values pause for approval rather than enforcing a read-only
    sandbox, and global Codex config may default to full access. For read-only
    tasks, set the matching `role` (`research` or `review`), state explicit
    read-only and no-side-effect rules in the prompt, and verify `git status`
    shows no unintended changes afterward. When OS-level write blocking is
    required (such as running untrusted code), fall back to `codex exec -s
    read-only`.
  - **Codex CLI (`codex exec`)**: pass `-s read-only`, `-s workspace-write`, or
    `-s danger-full-access` on every call to override global `sandbox_mode`.
- **Flat execution**: keep nested Codex subagents disabled across all
  transports so delegated workers stay single-layer. Include a no-subagent
  constraint in native delegation prompts (do not rely solely on host config),
  and always pass `-c agents.enabled=false` and `-c features.multi_agent_v2=false`
  on `codex exec`.
- **Workspace and parallel isolation**:
  - **Parallel read-only tasks**: run concurrently in the shared workspace; do
    not create extra worktrees, which add overhead and hide uncommitted edits.
  - **Shared vs. worktree for write tasks**: a worktree starts from a clean
    `HEAD` checkout and excludes uncommitted parent changes. Keep write tasks
    that depend on uncommitted edits in the shared workspace (using strictly
    disjoint file paths or running sequentially). Use `isolation: "worktree"`
    (or `codex exec --worktree`) for independent write tasks, edits touching
    shared config or lockfiles, or isolated builds/PRs.
  - **Shared resource contention**: in the shared workspace, disjoint file
    paths do not prevent contention on package installs, lockfiles, Git index
    locks, fixed test ports, local databases, or shared build directories. Keep
    parallel shared-workspace workers to lightweight isolated checks, and run
    installs, full builds, or integration tests once from the primary agent
    after consolidation.
  - **Worktree handoff**: unless explicitly authorized, workers should not
    `git push` or open PRs; the primary agent inspects diffs, merges or
    cherry-picks accepted changes, and cleans up worktrees.

## CLI Invocation (`codex exec`)

Invoke `codex exec` non-interactively, passing the prompt via stdin (`-`) to
avoid shell quoting issues and writing the final response to a file (`-o`) to
keep parent context clean.

POSIX shell:

```bash
codex exec \
  -m gpt-6.2-sol \
  -c model_reasoning_effort="medium" \
  -c agents.enabled=false \
  -c features.multi_agent_v2=false \
  -s workspace-write \
  -C <workdir> \
  -o <output_file> \
  - < <prompt_file>
```

PowerShell:

```powershell
Get-Content -Raw <prompt_file> | codex exec `
  -m gpt-6.2-sol `
  -c 'model_reasoning_effort="medium"' `
  -c 'agents.enabled=false' `
  -c 'features.multi_agent_v2=false' `
  -s workspace-write `
  -C <workdir> `
  -o <output_file> `
  -
```

Optional flags:

- `--worktree`: run the task in a new managed Git worktree.
- `--json`: stream JSONL events (useful for capturing the session ID).
- `--ephemeral`: skip persisting session files for disposable one-shot runs
  that will not be resumed.
- `codex exec review`: run a repository code review directly.

To continue the same worker session for targeted fixes, use `resume` (supports
`-m`, `-c`, `-o`, and `-` for stdin; runs in the session's existing workspace):

```bash
codex exec resume <session_id_or_--last> -o <output_file> - < <followup_file>
```

If the host environment runs terminal commands in a network-restricted sandbox
that blocks API access or `~/.codex` credentials, execute `codex` outside the
sandbox.

## Prompt Structure

Codex workers do not see the primary conversation. Keep every prompt
self-contained and proportional to task size (1–2 sentences per section for
small tasks; avoid boilerplate):

1. **Goal**: the exact outcome, behavior, or question to deliver.
2. **Context**: minimal verified starting state — relevant file paths, symbols
   or line numbers, reproduced error output, settled design decisions, and any
   unrelated uncommitted files in the workspace that must remain untouched.
3. **Scope**: files or directories allowed to inspect or modify, explicit
   out-of-bounds areas, and whether the task is read-only or write-enabled.
4. **Constraints**: repository conventions, compatibility requirements,
   non-goals, single-layer execution (no nested subagents), Git rules (default:
   leave changes uncommitted, never push or open PRs), and a **stop-and-report
   rule**: if the root cause lies outside `Scope`, requires new dependencies or
   public interface changes, or contradicts `Context`, stop editing and report
   the evidence and options instead of expanding scope.
5. **Checks / Output** (tailored by task type):
   - **Write tasks (`Checks`)**: list the exact targeted validation commands to
     run (keep verification bounded; do not add new tests unless requested or
     needed to catch a specific regression), and ask for a concise summary
     separating executed commands with observed outcomes from skipped checks
     and reasons, plus files touched and remaining risks.
   - **Read-only tasks (`Output` for research / review)**: state the specific
     questions or review baseline (such as diff or commit range), require
     `file:line` evidence distinguishing verified facts from inferences, rank
     review findings by actual impact and severity, and omit style-only noise.

## Verification and Escalation

1. Never accept a worker's summary on faith. Inspect `git status`, `git diff`,
   and relevant check output before reporting completion to the user.
2. Confirm the worker stayed within its assigned scope, preserved unrelated
   user changes, and left the workspace clean on read-only tasks.
3. On failure, retry with concrete error evidence. Escalate from `gpt-6.2-sol`
   to `gpt-6.2-astra` when deeper reasoning is needed.
4. Stop automatic retries after 2 failed attempts on the same task, then report
   the attempted paths, root-cause findings, and next options to the user.
