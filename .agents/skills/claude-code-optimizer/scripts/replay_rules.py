"""Replay proposed permission rules (and optionally a PreToolUse hook) against past tool calls.

Shows which historical calls each deny/ask rule or the hook would have hit, split into headless
(sdk-cli) and interactive sessions. An ask rule that hits a headless run acts as a deny there.

Usage:
  python -I replay_rules.py --rules proposal.json [--hook hook.py] [--projects-dir ~/.claude/projects]

proposal.json: {"permissions": {"deny": [...], "ask": [...]}}  (allow is ignored)
Matching is an approximation of Claude Code's: shell patterns are matched with fnmatch against
each subcommand (split on && || ; | and newlines); path rules use //c/... absolute form, and
** is treated as *. The hook is run as a subprocess with the PreToolUse JSON on stdin
(exit 2 = deny, "ask" in stdout = ask). Output: counts and shortened commands only.
"""
import argparse
import collections
import concurrent.futures
import fnmatch
import glob
import json
import os
import re
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("--rules", required=True)
ap.add_argument("--hook")
ap.add_argument("--projects-dir", default=os.path.expanduser("~/.claude/projects"))
ap.add_argument("--examples", type=int, default=3)
args = ap.parse_args()

rules = json.load(open(args.rules, encoding="utf-8"))["permissions"]

calls, seen = [], set()
for f in glob.glob(os.path.join(args.projects_dir, "**", "*.jsonl"), recursive=True):
    ep, rows = None, []
    for line in open(f, encoding="utf-8", errors="replace"):
        if '"tool_use"' not in line and '"entrypoint"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ep = d.get("entrypoint") or ep
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "assistant" and isinstance(content, list):
            rows += [(b["id"], b["name"], b.get("input") or {}) for b in content
                     if isinstance(b, dict) and b.get("type") == "tool_use"]
    kind = "headless" if ep == "sdk-cli" else "interactive"
    for tid, name, inp in rows:
        if tid not in seen:
            seen.add(tid)
            calls.append((kind, name, inp))


def parse(rule):
    m = re.match(r"^(\w+)\((.*)\)$", rule)
    return (m.group(1), m.group(2)) if m else (rule, None)


def norm_path(p):
    p = p.replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", p)
    return "//" + m.group(1).lower() + "/" + m.group(2) if m else p


def matches(rule, tool, inp):
    rtool, pat = parse(rule)
    if pat is None:
        return tool == rtool or tool.startswith(rtool + "__")
    if rtool != tool and not (rtool == "Read" and tool in ("Grep", "Glob")):
        return False
    if tool in ("Bash", "PowerShell"):
        parts = [s.strip() for s in re.split(r"&&|\|\||;|\||\n", inp.get("command", "")) if s.strip()]
        return any(fnmatch.fnmatchcase(s, pat) for s in parts)
    path = norm_path(inp.get("file_path") or inp.get("path") or "")
    return fnmatch.fnmatchcase(path, pat.replace("**", "*"))


def short(inp):
    return " ".join(str(inp.get("command") or inp.get("file_path") or inp.get("path") or "").split())[:100]


hits = collections.defaultdict(list)
for kind, tool, inp in calls:
    for cat in ("deny", "ask"):
        for r in rules.get(cat, []):
            if matches(r, tool, inp):
                hits[(cat, r, kind)].append(short(inp))

if args.hook:
    todo = [(k, t, i) for k, t, i in calls if t in ("Bash", "PowerShell", "Write", "Edit")]

    def run(item):
        kind, tool, inp = item
        r = subprocess.run([sys.executable, "-I", args.hook], capture_output=True, text=True,
                           input=json.dumps({"tool_name": tool, "tool_input": inp}))
        got = "deny" if r.returncode == 2 else ("ask" if '"ask"' in r.stdout else None)
        return got, (r.stderr or r.stdout).strip()[:60], kind, short(inp)

    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for got, why, kind, txt in ex.map(run, todo):
            if got:
                hits[("hook-" + got, why, kind)].append(txt)

print(f"Calls replayed: {len(calls)} ({collections.Counter(k for k, _, _ in calls)})")
headless = [k for k in hits if k[2] == "headless"]
print(f"Rules or hook hits in headless runs: {len(headless)}"
      + ("  <- an ask here is a deny; check these first" if headless else ""))
for (cat, rule, kind), ex in sorted(hits.items(), key=lambda kv: (kv[0][2] != "headless", kv[0][0], kv[0][1])):
    print(f"\n[{cat}] {rule}  ({kind}) x{len(ex)}")
    for e in ex[:args.examples]:
        print("    ", e)
