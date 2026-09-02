"""Mine ground-truth localisation tasks from a git repository.

For each non-merge commit that modifies 1-3 existing Python files:
  task      = commit subject (+ body excerpt)   -> what a developer would ask
  files     = the .py files the commit modified -> gold files
  functions = functions/classes (in the PARENT version) whose line range
              overlaps the commit's diff hunks   -> gold symbols
This is the same protocol as "file/function localisation" evaluations in
SWE-bench-style work: the commit is the answer key for its own message.

Usage: python mine_tasks.py <repo_path> <out.json> [--max 40]
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from parser import RepositoryParser  # noqa: E402

SKIP_MSG = re.compile(r"\b(typo|version|changelog|bump|release|merge|lint|black|isort|flake8|"
                      r"pre-commit|readme|docs?|documentation|license|copyright|spelling|"
                      r"formatting|whitespace|coverage|ci|mypy|pyupgrade|ruff)\b", re.I)
SKIP_PATH = re.compile(r"(^|/)(docs?|examples?|scripts?|setup\.py|conftest\.py|__init__\.py|versioneer)",
                       re.I)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def hunks(repo, parent, sha, path):
    """Old-side line ranges touched by the commit in `path`."""
    out = git(repo, "diff", "-U0", parent, sha, "--", path)
    ranges, total = [], 0
    for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", out, re.M):
        a, b = int(m.group(1)), int(m.group(2) or 1)
        d = int(m.group(4) or 1)
        total += b + d
        ranges.append((a, a + max(b, 1) - 1))
    return ranges, total


def gold_symbols(parser, repo, parent, path, ranges):
    src = git(repo, "show", f"{parent}:{path}")
    if not src:
        return []
    tmp = os.path.join(os.environ.get("TEMP", "."), "mine_tmp_" + os.path.basename(path))
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(src)
    try:
        items = parser.extract_functions_and_classes(tmp)
    finally:
        os.remove(tmp)
    hit = []
    for it in items:
        if it["type"] == "chunk":
            continue
        for a, b in ranges:
            if it["start_line"] <= b and a <= it["end_line"]:
                hit.append(it)
                break
    # prefer innermost symbols: drop a class if one of its methods is hit
    names = {h["qualname"] for h in hit}
    return sorted({h["qualname"] for h in hit
                   if not any(n != h["qualname"] and n.startswith(h["qualname"] + ".") for n in names)})


def mine(repo, max_tasks=40, lookback=600):
    parser = RepositoryParser()
    log = git(repo, "log", "--no-merges", f"-n{lookback}", "--format=%H%x00%P%x00%s%x00%b%x1e")
    tasks = []
    for rec in log.split("\x1e"):
        rec = rec.strip()
        if not rec:
            continue
        sha, parents, subject, body = (rec.split("\x00") + ["", "", ""])[:4]
        parent = parents.split()[0] if parents.strip() else None
        if not parent or len(subject) < 15 or SKIP_MSG.search(subject):
            continue
        status = git(repo, "diff-tree", "--no-commit-id", "-r", "--name-status", sha)
        modified = [l.split("\t", 1)[1] for l in status.splitlines()
                    if l.startswith("M\t") and l.endswith(".py")]
        others = [l for l in status.splitlines() if not l.endswith(".py")]
        if not 1 <= len(modified) <= 3 or len(others) > 3:
            continue
        code_files = [f for f in modified if not SKIP_PATH.search(f) and "/tests/" not in f
                      and not f.startswith("tests/")]
        if not code_files:
            continue
        gold_files, gold_funcs, changed = [], [], 0
        for f in modified:
            rng, n = hunks(repo, parent, sha, f)
            changed += n
            if not rng:
                continue
            gold_files.append(f)
            gold_funcs += [f"{f}::{q}" for q in gold_symbols(parser, repo, parent, f, rng)]
        if not gold_files or changed > 300 or changed < 2:
            continue
        body = re.sub(r"\s+", " ", body).strip()
        body = re.sub(r"(Signed-off-by|Co-authored-by|Fixes #|Closes #).*", "", body).strip()
        task = subject.strip() + (("\n" + body[:300]) if body else "")
        tasks.append({"repo": os.path.basename(os.path.abspath(repo)), "sha": sha, "parent": parent,
                      "task": task, "files": gold_files, "functions": gold_funcs,
                      "changed_lines": changed})
        if len(tasks) >= max_tasks:
            break
    return tasks


if __name__ == "__main__":
    repo, out = sys.argv[1], sys.argv[2]
    mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 40
    tasks = mine(repo, mx)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=1)
    nf = sum(1 for t in tasks if t["functions"])
    print(f"{repo}: {len(tasks)} tasks, {nf} with function-level gold, "
          f"avg files {sum(len(t['files']) for t in tasks) / max(len(tasks), 1):.2f}")
