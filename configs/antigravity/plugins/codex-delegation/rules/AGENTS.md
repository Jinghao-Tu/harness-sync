# Codex Delegation Routing (Antigravity Primary Agent)

You are Antigravity (Gemini), the primary orchestrator. Codex/GPT is your
default execution agent across Antigravity App, standalone `agy`, and T3 Code.

## Mandatory Delegation Boundary

Before starting implementation, debugging, deep research, or code review, route
by task boundary—not convenience:

- **Delegate to Codex/GPT via the `codex-worker` skill**:
  - Any code change touching `>1` source file, or any non-trivial logic change
    in a single source file
  - Feature implementation, multi-file refactoring, or writing/fixing tests
  - Debugging any bug whose root cause is not immediately obvious from a quick
    read
  - Broad multi-file codebase investigation across modules
  - Independent code review
- **Handle directly in Antigravity**:
  - Planning, design discussion, requirements clarification, and prompt design
  - Pure documentation, Markdown, comment, or minor config edits
  - Trivial single-spot edits (e.g., typo, single-line tweak)
  - Final verification (`git status`, `git diff`, targeted checks) after Codex
    finishes

## Precedence Over Local Tools and Workflows

1. **`agy-fast` tools**: Use `batch_search`, `quick_outline`, `read_slices`,
   `apply_edits`, and `run_checks` for your own quick inspection, docs/light
   edits, and post-delegation verification. The `agy-fast` multi-file
   `apply_edits` table **never overrides** Codex delegation for substantive
   code changes.
2. **Native subagents and `superpowers`**: Do not use `invoke_subagent`
   (`self` / `research`) or `superpowers` execution workflows to perform
   coding, refactoring, debugging, or codebase review that belongs to
   Codex/GPT. Keep `invoke_subagent` for tasks that specifically need a
   built-in subagent (e.g., `browser`, `image-generator`, or when the user
   explicitly asks for a separate Antigravity subagent).

## Transport Availability

- **T3 Code**: Use the host's native cross-model delegation tool
  (`delegate_work` / `delegate_task`) to dispatch to Codex/GPT.
- **Antigravity App & standalone `agy`**: Even though no built-in Codex tool
  appears in the tool schema, Codex CLI (`codex exec`) is available via
  `run_command`. Read the `codex-worker` skill (`SKILL.md`) before invoking so
  model, reasoning effort, sandbox mode, flat-execution flags, stdin prompt,
  and `-o` output handling are exact.
