# Optimization checklist

Work area by area. Each check names where the evidence comes from. A check without evidence in
this setup is skipped, not reported.

## A. Where things live

| What | Where |
|---|---|
| User settings | `~/.claude/settings.json` (Windows: `C:\Users\<you>\.claude\settings.json`) |
| Project settings | `<repo>/.claude/settings.json` (shared), `<repo>/.claude/settings.local.json` (personal) |
| Managed settings | Windows `C:\Program Files\ClaudeCode\`, macOS `/Library/Application Support/ClaudeCode/`, Linux `/etc/claude-code/` |
| Instruction files | `CLAUDE.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md` from the cwd upward, plus nested ones loaded on demand. `AGENTS.md` when the setup reads it. `@imports`. `.claude/rules/*.md` |
| Skills | `~/.claude/skills/`, `<repo>/.claude/skills/`, plugin skills, synced claude.ai skills |
| Subagents | `~/.claude/agents/`, `<repo>/.claude/agents/` (check for symlinks and junctions) |
| Plugins | `enabledPlugins` in settings; `~/.claude/plugins/cache/` |
| MCP servers | `/mcp`; names only from `~/.claude.json` and `.mcp.json`, because those files can hold secrets |
| Memory | `~/.claude/projects/<project>/memory/MEMORY.md` |
| Transcripts | `~/.claude/projects/<project>/*.jsonl` (subagents in subfolders) |
| Scheduled runs | Windows Task Scheduler, cron, CI; transcripts with `entrypoint: sdk-cli` |

## B. Instruction files

- Size of always-loaded text per project: lines and roughly 4 characters per token. A file over
  about 200 lines is a candidate for moving detail into referenced files or skills.
- For each line, apply the content test: could Claude find this by reading the code, and would it
  look? If both answers are yes, the line is a removal candidate.
- Architecture and file-layout descriptions are removal candidates.
- What should be there:
  - the exact check commands (test, lint, typecheck, build, how to run one test)
  - gotchas and misleading spots
  - decisions that are not in the repo
  - things the user has corrected twice
- Emphasis (IMPORTANT, ALWAYS, NEVER, ALL CAPS): either the rule needs a hook or deny rule, or the
  file is too long. It should not get more emphasis.
- Contradictions between files on the same point; stale paths, counts and commands, checked
  against the repo; history narratives (incident dates, PR numbers) that a rule does not need.
- Rules that apply to one subtree belong in a path-scoped rule file.
- Personal preferences belong in CLAUDE.local.md or user-level files.
- For model-specific cruft, suggest `/doctor prompt-audit`. Suggest `/context all` to confirm
  what loads.

## C. Enforcement: hooks, deny rules, managed settings

- Collect every "never / don't / must / make sure" rule from instruction files and skills, and
  classify each one:
  - **Irreversible or outward-facing** (sending mail or messages, pushing or force-pushing,
    deleting outside git, publishing personal data, writing to shared drives or external
    systems): a deny rule, an ask rule or a hook.
  - **Reversible**: guidance. Rewrite it plainly, with the reason.
- Prefix rules miss `git -C <path> ...`, `git -c k=v ...`, scripts, and UNC paths. Close those
  gaps with a PreToolUse hook that parses the JSON input and matches the `command` field one
  subcommand at a time. Quoted strings and here-strings are not flags; PowerShell's `-f` is a
  format operator. A guard hook gets `onFailure: "block"`.
- In headless runs nobody can answer an `ask`, so it works as a deny. Replay every rule against
  the history first (`scripts/replay_rules.py`).
- A Stop hook or `/goal` for projects that have a check command and long or unattended runs.
- Hooks that only enforce a preference should be removed. Keep the enforced set small.
- Existing hooks: what they match, whether they are tested, and whether they can be bypassed.

## D. Permissions and auto mode

- Manual approvals from `scripts/transcript_stats.py`:
  - recurring read-only patterns: narrow allow rules, or `/fewer-permission-prompts`
  - `workingDir` prompts: `additionalDirectories` or absolute Read rules
  - protected-path prompts: explain them, because rules cannot fix them
- Broad allow rules (`Bash(*)`, `PowerShell(*)`) are dropped in auto mode but are fully active in
  headless and non-auto runs. Check what they allow there, and add the deny rules that must still
  hold.
- Stale or one-off allow rules, such as scripts with side effects that were approved for a single
  job: propose removing them.
- Recurring classifier blocks on infrastructure the user trusts: an `autoMode.environment` or
  `autoMode.allow` entry in plain English. User settings only, keep `"$defaults"`.
- Connector tools that act outward (mail send, calendar invites, file sharing): deny or ask them
  if the user's rules forbid the action.
- Settings that are shipped to other people must not carry rules that only make sense on this
  machine.

## E. Skills, subagents, plugins, MCP

- Always-loaded cost: every skill and agent description, every enabled plugin (including text it
  injects at session start), and every MCP server's instructions. Unused items: disable them.
- Skills with side effects: `disable-model-invocation: true`.
- Skills and agents that overlap or duplicate each other, and descriptions that do not say when to
  use them.
- Subagents:
  - the `tools` line versus the agent's own prohibitions (a "never edits" agent with
    Write/Edit/Bash)
  - reviewers limited to Read, Grep and Glob where possible
  - `model:` fit (haiku or sonnet for simple work)
  - claims about tools or files the agent does not have
- Mirrors and sync scripts: edit the source, never the copy.
- `/usage` per skill, subagent, plugin and MCP server, if the user can share it.

## F. Defaults: model, effort, cost

- Model and effort settings against the work. Medium is the default; high or xhigh for subtle
  debugging; max only for unattended hard problems. Check the advisor or fast-mode settings and
  any per-model effort overrides.
- Signs of waste: very long sessions without `/clear`, frequent cache misses, background loops.

## G. Verification

- Does each active project name its check commands? Do unattended or long runs have a Stop hook
  or `/goal`? Is review done by a fresh agent, skipping style?

## H. Session habits

Low priority unless the user reports pain:
- Esc early, and `/clear` after two failed corrections
- `/rewind`
- `/btw`
- `/rename` and `--resume`
- checkpoints don't cover files changed only through Bash

## I. Unattended and parallel runs

- For each scheduled or headless run, answer the five questions: what "done" means, how it checks
  its work, what it may touch, what stops it, where the result goes.
- Prefer `--allowedTools` with `--permission-mode dontAsk` over allow-all settings, and set
  `--max-turns` or a budget.
- Worktrees: `.worktreeinclude` for needed gitignored files, cleanup of `-p --worktree` runs.
- Protect `main` with a GitHub branch rule before any cloud or scheduled task can push.
