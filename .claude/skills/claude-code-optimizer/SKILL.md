---
name: claude-code-optimizer
description: Audit and optimize the user's whole Claude Code setup against Anthropic's Claude Code best practices - instruction files (CLAUDE.md/AGENTS.md, rules), permissions, auto mode and hooks, skills, subagents, plugins and MCP servers, defaults, and session and automation habits - using evidence from the user's own settings and session transcripts. Interviews the user where advice depends on their situation, shows a ranked list of changes with consequences, and applies only what the user approves. Use when the user asks to optimize, tune, audit or clean up Claude Code, cut permission prompts or cost, or make Claude follow their rules more reliably.
disable-model-invocation: true
---

# Claude Code optimizer

Optimizing a Claude Code setup means Claude does the right thing with fewer approval prompts,
fewer tokens and fewer surprises. It is not a contest to make files shorter: a line that tells
Claude something it cannot find on its own is worth keeping, and a short file full of rules
Claude ignores is still broken.

The standard is Anthropic's best-practices page, condensed in `references/best-practices.md`
(dated). The docs change quickly: if WebFetch is available, re-read
https://code.claude.com/docs/en/best-practices first and note anything that differs from the
reference file. The area-by-area checks are in `references/checklist.md`.

## Ground rules

- **Show before changing.** Settings, instruction files and skills load in every session, often
  in every project, so a wrong edit quietly degrades all future work. Change nothing until the
  user has approved that specific item.
- **Evidence for every finding**: a `file:line`, a count from the transcripts, or a doc section.
  A finding without evidence is an opinion; leave it out or label it as one.
- **Deterministic vs. judgment.** What must happen every time, or must never happen, belongs in a
  hook, a deny rule or a managed setting. Everything else is guidance in instruction text, or
  nothing. Test for "must": if Claude gets it wrong once, can the user undo it?
- **Respect deliberate local conventions** (for example an AGENTS.md-only setup, a language
  choice, existing guard scripts, a sync script that owns a folder). Ask before proposing to
  overturn one, and edit the source a sync script copies from, never its mirror.
- **Secrets.** Settings, `~/.claude.json` and MCP configs can hold tokens. Read only the keys you
  need (`permissions`, `hooks`, model and effort keys, `enabledPlugins`, MCP server names) and
  never quote env values, headers or keys.
- **Personal data stays out of the answer.** Transcripts contain whatever the user worked on.
  Report counts and shortened command patterns, not file contents or names of people.

## Workflow

### 1. Interview: only what changes the advice

First extract what you can from memory, instruction files and the conversation. Then ask at most
four questions with AskUserQuestion, recommended option first, each with its consequence. Ask
only when the answer changes a recommendation. Useful topics:

- The pain: approval fatigue, cost, Claude ignoring rules, slow or drifting sessions.
- Unattended runs (scheduled `claude -p`, CI, loops): what they do and may touch.
- Who else receives the setup (shared repo settings, copies for colleagues). This decides
  personal vs. project scope for each change.
- Risk posture for irreversible actions, and whether extra tokens are acceptable for higher
  effort or an advisor model.

### 2. Inventory (read-only)

Build a table of what loads, where it comes from, and roughly how much always-loaded text it
adds. Section A of `references/checklist.md` lists where to look on Windows, macOS and Linux.
Cover settings at every scope (managed, user, project, local), instruction files and their
imports, path-scoped rules, skills (user, project, plugin, synced), subagents and their `tools`
and `model` lines, enabled plugins and any session-start text they inject, MCP servers (names
only), hooks and the scripts they call, the memory index, model, effort and advisor settings, and
scheduled or headless runs.

### 3. Evidence from the transcripts

Run the bundled script. It reads the session JSONL files and prints aggregates only:

```
python -I <skill dir>/scripts/transcript_stats.py [--projects-dir ~/.claude/projects]
```

It reports manual approvals grouped by tool, reason and command pattern, classifier blocks by
category, and the headless vs. interactive split. How to read the result:

- `source: user_temporary` is a click. `user_permanent` in an `sdk-cli` (headless) session is an
  existing allow rule matching, not a click. Answers to AskUserQuestion are not approvals.
- `safetyCheck` on a protected path (`.claude`, `.git`, `.vscode` and similar) cannot be
  pre-approved by allow rules. Some subpaths are exempt (`.claude/worktrees`, the session's own
  job tmp dir), so check the docs before blaming the user's settings.
- `workingDir` prompts are fixed with `permissions.additionalDirectories` or an absolute
  `Read(//c/path/**)` rule. `Read(*)` only covers the current directory.
- An `EnterWorktree` prompt for a path outside `.claude/worktrees` cannot be pre-approved. The
  fix is `/cd` or starting the session in that worktree.

### 4. Assess

Work through `references/checklist.md` area by area. For each candidate, write down the evidence,
the exact change (a diff or JSON fragment), its consequence (what will be different and what
could break), whether it is reversible, and the effort. Drop candidates without evidence. If
the user already has audit reports, reuse their findings instead of rediscovering them.

Before you propose any permission rule or hook, replay it against history:

```
python -I <skill dir>/scripts/replay_rules.py --rules proposal.json [--hook hook.py]
```

It lists every past call each rule or hook would have hit, split into headless and interactive.
A rule that hits legitimate work gets narrowed or dropped. An `ask` rule that hits a headless run
is a deny in disguise, because nobody is there to answer it. Write hooks as scripts that parse
the JSON input (match on the `command` field, not the whole payload), and test them with fixture
cases that should pass and cases that should block before proposing them.

### 5. Present

Show one ranked list, ordered by impact times confidence:

| # | Area | Finding (evidence) | Change | Consequence | Reversible |
|---|---|---|---|---|---|

Follow it with the items from "What you can stop doing" that apply to this user. Then ask what
to apply. Spell out every option with its consequence, never just "A/B/C". Use a multiSelect
AskUserQuestion when there are four groups or fewer; otherwise ask the user to reply with item
numbers.

### 6. Apply the approved items only

- Copy each file to a timestamped backup before editing it.
- Edit JSON programmatically, keep unrelated keys and order, and parse the result afterwards.
  `autoMode` entries go only in `~/.claude/settings.json` (project files are ignored), and every
  list keeps `"$defaults"`.
- Files in a git repository: follow that repo's rules (branch or worktree, commit, PR). Files that
  a sync script mirrors: edit the source and run the sync.
- Writes under `.claude/` prompt even in auto mode. That is expected, so say so instead of working
  around it.
- Verify: settings parse, hooks pass their fixture tests, and the replay is clean. Then tell the
  user what to check themselves: `/hooks`, `/permissions`, `/context all`.

### 7. Report

List what changed (full paths and backups), what is still pending and why, how to revert, and
when to run this skill again: after a new model release, after a large setup change, or about
once a quarter.
