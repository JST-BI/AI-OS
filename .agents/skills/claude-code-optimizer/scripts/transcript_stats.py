"""Aggregate permission evidence from Claude Code session transcripts.

Prints counts and shortened command patterns only - never file contents - because
transcripts contain whatever the user worked on.

Usage: python -I transcript_stats.py [--projects-dir ~/.claude/projects] [--top 25]
"""
import argparse
import collections
import glob
import json
import os
import re

ap = argparse.ArgumentParser()
ap.add_argument("--projects-dir", default=os.path.expanduser("~/.claude/projects"))
ap.add_argument("--top", type=int, default=25)
args = ap.parse_args()


def pattern(tool, inp):
    """A short, privacy-friendly key for a tool call."""
    if tool in ("Bash", "PowerShell"):
        cmd = " ".join(str(inp.get("command", "")).split())
        cmd = re.sub(r"'[^']*'|\"[^\"]*\"", "<str>", cmd)
        return " ".join(cmd.split(" ")[:3])[:60]
    path = inp.get("file_path") or inp.get("path") or ""
    if path:
        parts = re.split(r"[\\/]+", path)
        return "/".join(parts[:4]) + ("/..." if len(parts) > 4 else "")
    if tool.startswith("mcp__"):
        return tool
    return ""


uses, decisions, kinds, window = {}, [], collections.Counter(), []
for f in glob.glob(os.path.join(args.projects_dir, "**", "*.jsonl"), recursive=True):
    ep = None
    for line in open(f, encoding="utf-8", errors="replace"):
        if '"tool_use"' not in line and "permissionDecision" not in line and '"entrypoint"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ep = d.get("entrypoint") or ep
        if d.get("timestamp"):
            window.append(d["timestamp"])
        content = (d.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        if d.get("type") == "assistant":
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_use":
                    uses[b["id"]] = (b["name"], b.get("input") or {})
        pd = d.get("permissionDecision")
        if d.get("type") == "user" and isinstance(pd, dict):
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    decisions.append((b["tool_use_id"], pd, "headless" if ep == "sdk-cli" else "interactive"))

seen, clicks, rule_hits, blocks = set(), collections.Counter(), collections.Counter(), collections.Counter()
for tid, pd, kind in decisions:
    if tid in seen:
        continue
    seen.add(tid)
    tool, inp = uses.get(tid, ("?", {}))
    kinds[kind] += 1
    src = pd.get("source", "")
    if tool == "AskUserQuestion":
        continue  # answers to questions are not approvals
    if src == "user_temporary":
        clicks[(tool, pd.get("reasonCode") or "-", pd.get("circuitBreaker") or "", pattern(tool, inp))] += 1
    elif src == "user_permanent":
        rule_hits[(kind, tool)] += 1
    elif pd.get("decision") == "reject" and pd.get("reasonType") == "classifier":
        blocks[(pd.get("classifierCategory") or pd.get("reasonCode") or "-", tool, pattern(tool, inp))] += 1

w = sorted(window)
print(f"Window: {w[0][:10] if w else '?'} .. {w[-1][:10] if w else '?'} | decisions: {sum(kinds.values())} {dict(kinds)}")
print(f"\n## Manual approvals (clicks): {sum(clicks.values())}")
print("| count | tool | reason | breaker | pattern |\n|---|---|---|---|---|")
for (tool, reason, cb, pat), n in clicks.most_common(args.top):
    print(f"| {n} | {tool} | {reason} | {cb} | `{pat}` |")
print("\nReason codes: safetyCheck = protected path or circuit breaker (allow rules cannot pre-approve);"
      " workingDir = outside working dirs (additionalDirectories / absolute Read rule); unknown = ordinary prompt.")
print(f"\n## Existing rules matched without a click (user_permanent): {sum(rule_hits.values())}")
for (kind, tool), n in rule_hits.most_common():
    print(f"- {kind} {tool}: {n}")
print(f"\n## Auto-mode classifier blocks: {sum(blocks.values())}")
print("| count | category | tool | pattern |\n|---|---|---|---|")
for (cat, tool, pat), n in blocks.most_common(args.top):
    print(f"| {n} | {cat} | {tool} | `{pat}` |")
