# Claude Code best practices (condensed)

Source: https://code.claude.com/docs/en/best-practices, read in full on 2026-12-10 and condensed
here. Re-read the live page when you can; where the two differ, the live page wins.

## Contents
1. Deterministic vs. non-deterministic instructions
2. Tell Claude what it can't see
3. Give Claude a check to run
4. Enforce the rules that can't have exceptions
5. Change a default
6. Steer the session
7. Let Claude run without you
8. What you can stop doing

## 1. Deterministic vs. non-deterministic

- Non-deterministic: prompts, CLAUDE.md and skills. Claude reads them and decides.
- Deterministic: hooks, deny rules and managed settings. The harness applies them every time.
- Leave most things to Claude's judgment, and enforce only what must always or never happen.
- If a line keeps getting more emphasis in CLAUDE.md and Claude still misses it, move it to a hook.
- If a hook only enforces a preference, delete the hook.

## 2. Tell Claude what it can't see

**What belongs in instructions.** Before writing anything down, ask: could Claude find this by
reading the code, and would it actually go and look? If both answers are yes, leave it out.

Write down what the repo does not contain:
- decisions made in meetings
- a deploy process that lives in one person's head
- environment variables that the tests need

**Prompts.**
- Specific prompts name the file, describe the symptom and say what "fixed" looks like.
- State your preference when there are several reasonable approaches.
- Hand over the actual artifacts: `@file`, screenshots, piped logs (`cat error.log | claude -p ...`).
- "Think step by step" and "be thorough" are ordinary text, not switches. Effort is the real
  control. "Be ambitious" does widen the scope.
- Vague prompts are fine for exploring.

**Brainstorming.** Have Claude interview you and write a SPEC.md, then build from it in a fresh
session.

**CLAUDE.md.** It loads every session, so every line costs attention on every task.
- Keep:
  - the exact test, typecheck and lint commands, and how to run a single test
  - misleading spots in the code (old patterns not to copy, folders that look unused but aren't)
  - decisions that are not in the repo
  - anything you have had to correct twice
- Size: the memory guide recommends staying under 200 lines.
- Check that it loaded with `/context all`.
- `/init` drafts a first version; delete lines from it.
- `/doctor` suggests cuts; `/doctor prompt-audit` flags outdated instructions, missing files and
  contradictions.
- Personal preferences go in CLAUDE.local.md, which is gitignored.
- If Claude ignores a line, IMPORTANT will not fix it. Either the file is too long, or the rule
  needs a hook.

**Path-scoped rules.** Rules that apply to one part of the codebase go in
`.claude/rules/*.md` with a `paths:` frontmatter filter.

**Skills.** Team procedures go in skills (`.claude/skills/<name>/SKILL.md`). Only the name and
description are always visible; the body is read when it is relevant. For workflows with side
effects, set `disable-model-invocation: true` so that only the user can start them.

**Tools.** Prefer CLIs (`gh`; point Claude at `--help` for unfamiliar ones) and use MCP for the
rest. Every connected MCP server adds tool names and instructions to the context, so disable the
ones you don't use. For typed languages, use a code intelligence plugin.

## 3. Give Claude a check to run

Claude stops when the work looks done, so give it a check that passes or fails: tests, a build
exit code, a linter, a diff against a fixture, or a screenshot compared with a mockup. The most
valuable single line in CLAUDE.md is the command that runs that check.

Ways to apply a check, from least to most enforced:
1. Say it in the prompt: "run the tests and keep going until they pass".
2. `/goal` with a condition, which a separate model checks after every turn.
3. A Stop hook: exit code 2 blocks the stop and stderr is fed back to Claude. After eight
   consecutive blocks without a tool call, Claude Code overrides the block
   (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`).
4. `/code-review` in a fresh subagent.

Always ask for evidence: the command and its output, or a screenshot. `/verify` builds and runs the
app after Claude says it is done.

When reviewing against a spec, ask for "gaps that affect correctness, skip style". A reviewer asked
to find problems will always find something.

## 4. Enforce the rules that can't have exceptions

"If something has to happen every time, make it a hook, a deny rule, or a managed setting.
CLAUDE.md is for guidelines."

**Hooks.**
- Hook types: command, http, mcp_tool, and prompt/agent. Prompt and agent hooks let a model
  decide, so they are not deterministic.
- For real enforcement use command, http or mcp_tool with `onFailure: "block"`, so that a crashed
  or timed-out guard still blocks (example: a secret scanner).
- PreToolUse hooks block an action (exit 2). PostToolUse hooks do follow-up work such as running a
  formatter.
- Keep the enforced set small: "If you ever find yourself at forty of them, most are probably
  preferences."

**Permission rules.**
- `deny` holds in every mode, including auto and bypassPermissions.
- Example of the three lists: allow `Bash(pnpm tsc --noEmit)`, ask `Bash(git push *)`, deny
  `Read(./.env)`.
- A Read deny also applies to some Bash commands (`cat .env`), but not to a script that opens the
  file.
- A WebFetch domain deny does not stop `curl` unless the sandbox is on.

**Sandbox.** `/sandbox` confines shell commands on macOS, Linux and WSL2, and picks up Read-deny
and WebFetch domain rules. In strict mode Claude cannot ask to retry outside the sandbox.

**Auto mode.** Auto mode is a classifier and can be wrong, so "never" rules belong in deny rules
or hooks.

**Scope.**
- Personal: `~/.claude/settings.json` and `.claude/settings.local.json`. "Yes, and don't ask
  again" saves to the local file.
- Shared: `.claude/settings.json` and its hooks, via the repo. Deny rules apply immediately;
  allow rules wait for the workspace-trust dialog.
- Managed settings are set by the organisation and override personal settings.

## 5. Change a default

**Defaults.** The terminal and VS Code start in auto mode. The model is Opus 5.5 at medium effort
on most plans. Claude delegates to subagents when useful, and context compacts automatically.
`/usage` shows where the cost went.

**Permission modes.**
- Manual is safe but causes approval fatigue.
- bypassPermissions only belongs in a disposable container.
- Auto's classifier concentrates on:
  - `curl | bash`
  - production deploys and migrations
  - force pushes over other people's work
  - sensitive data sent outside
  - actions driven by content Claude has read
- Blocked actions are listed in `/permissions` under "Recently blocked". Auto pauses after three
  blocks in a row or twenty in total.
- "Don't push until I've reviewed" said in conversation can be lost at compaction, so use a deny
  rule for anything that matters.

**Fewer routine approvals.**
- Add entries to `autoMode.allow`, or describe trusted infrastructure in plain English in
  `autoMode.environment`. `/auto-mode-setup` drafts them.
- Always keep `"$defaults"` in each list.
- The block works only in `~/.claude/settings.json`.
- `/fewer-permission-prompts` adds read-only calls from your transcripts to the allowlist.

**Effort.** Use `/effort`:
- high or xhigh for subtle bugs, flaky tests and schema changes with many readers
- low for fast back-and-forth, brainstorming and renames
- max only for hard problems run unattended, because it overthinks ordinary tasks
- `ultrathink` for deep reasoning in a single turn

Haiku is good for simple subagent jobs.

**Subagents.** They pay off for parallel work, for keeping noisy output out of the main context,
for a fresh reviewer and for limiting tools. They cost tokens. To keep cost down:
- `model: haiku` for simple work
- ask for short summaries
- give reviewers `tools: Read, Grep, Glob`
- check `/usage` per subagent type

**Context and cost.**
- Every request re-sends the whole conversation; while the cache is warm it costs less.
  Subscriptions keep the cache for about an hour; API keys and cloud providers for five minutes;
  subagents for five minutes.
- Use `/clear` between unrelated tasks (`/clear <name>` names the session you leave).
- Use `/compact <focus>` to keep what matters, though on a long session it is a large request
  itself.
- Background loops, goal checks and subagents keep sending requests while you type.

## 6. Steer the session

- Watch the first minute and press Esc the moment Claude drifts. After two failed corrections,
  run `/clear` and write a better prompt instead of making a third correction.
- `/rewind` (or Esc twice on an empty prompt) rolls back code, conversation or both.
- Checkpoints cover only files that Claude edited with its own file tools in the main
  conversation; a file changed only through Bash is not restored.
- `/btw` asks a side question without adding it to the history.
- `/rename <name>` followed by `claude --resume <name>` picks a session up again;
  `claude --continue` resumes the latest one.

## 7. Let Claude run without you

**Before any unattended run, answer five questions:**
1. Does it know what "done" looks like?
2. Can it check its own work?
3. What may it touch (deny rules, `dontAsk`, sandbox, worktree, one branch)?
4. What stops it (`--max-turns`, `--max-budget-usd`, a spend limit)?
5. Where does the result go, and who signs off on it?

**Scripted runs.**
- `claude -p` runs once and exits.
- `--bare` skips hooks, skills, MCP and CLAUDE.md, and needs an API key.
- Pre-approve with `--allowedTools`, and use `--permission-mode dontAsk` to refuse everything else.
- Auto mode with `-p`: a block denies that action, and the run continues.
- Test on a few items before running at scale.

**Starting runs.** Claude cannot start itself:
- `/loop` repeats a prompt inside a session (avoid it in long conversations).
- `/schedule` creates cloud scheduled tasks; protect `main` with a GitHub branch rule first.

**Parallel sessions.**
- `claude -w <name>` creates a worktree.
- Worktrees lack gitignored files; list the ones you need in `.worktreeinclude`, or use
  `worktree.symlinkDirectories`.
- Worktrees created by `-p --worktree` must be removed by hand.
- `/batch` splits work into units, each with its own worktree and PR.
- For an independent review, use a second session that did not write the code.

## 8. What you can stop doing

| Old habit | Now |
|---|---|
| Treating the context window as the main constraint | 1M-token windows and automatic compaction; `/clear` between tasks is still worthwhile |
| IMPORTANT and ALL CAPS | They cause over-application; use a hook or deny rule, or shorten the file |
| Subagents to protect context | Still useful for parallel work, noisy output and review, but they cost tokens |
| Delegating for a better answer | Delegation alone doesn't improve the answer; a fresh reviewer does |
| "think hard", "be thorough" | Use effort; `ultrathink` for one turn |
| "keep going, don't be lazy" | Usually unnecessary; say "continue", or use `/goal` or a Stop hook for unattended runs |
| Describing architecture and file layout in CLAUDE.md | Claude reads the repo itself |
