"""Answer-quality experiment (RQ2): does compressed context keep answer quality?

For each mined task the LLM is asked to localise the change:
  "Which file(s) and function(s) must be modified to: <task>?"
under three context conditions:
  none        no repository context
  full-files  full text of the files the pipeline would involve (naive RAG)
  compressed  our compressed context (top hits with code, rest signatures)
The answer is correct if it names a gold file (basename) and, when the gold
has functions, a gold function name. Prompt tokens come from the provider's
usage field (real tokens), not an estimate.

Usage: python run_qa.py <repo_path> <tasks.json> <out.json> [--max 25]
Uses LLM_API_KEY / LLM_BASE_URL / LLM_MODEL from backend/.env (Gemini by default).
"""
import json
import os
import subprocess
import sys
import time

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.dirname(HERE)
sys.path.insert(0, BACKEND)
from engine import RepoEngine  # noqa: E402
from main import load_env  # noqa: E402

load_env()
KEY, BASE, MODEL = os.environ["LLM_API_KEY"], os.environ["LLM_BASE_URL"], os.environ["LLM_MODEL"]
SYSTEM = ("You are a senior engineer. Given a change request for a code repository, answer which "
          "file(s) and function(s)/method(s) must be modified. Answer briefly: list 'path :: function' "
          "lines, most likely first. If context is given, base your answer on it.")


def ask(user):
    for attempt in range(4):
        r = httpx.post(f"{BASE}/chat/completions", headers={"Authorization": f"Bearer {KEY}"},
                       json={"model": MODEL, "temperature": 0,
                             "messages": [{"role": "system", "content": SYSTEM},
                                          {"role": "user", "content": user}]}, timeout=120)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(8 * (attempt + 1))
            continue
        r.raise_for_status()
        d = r.json()
        return d["choices"][0]["message"]["content"], d.get("usage", {})
    raise RuntimeError(f"LLM failed: {r.status_code} {r.text[:200]}")


def correct(answer, task):
    a = answer.lower()
    files = [f for f in task["files"] if not f.startswith("tests/")] or task["files"]
    file_ok = any(os.path.basename(f).lower() in a for f in files)
    funcs = [q.split("::")[1].split(".")[-1].split("#")[0] for q in task["functions"]
             if not q.startswith("tests/")]
    func_ok = any(fn.lower() in a for fn in funcs) if funcs else None
    return file_ok, func_ok


def main():
    repo, tasks_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
    mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 25
    tasks = json.load(open(tasks_path, encoding="utf-8"))[:mx]
    engine = RepoEngine()
    rows = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else []
    done = {(r["sha"], r["condition"]) for r in rows}
    for i, t in enumerate(tasks):
        subprocess.run(["git", "-C", repo, "checkout", "-q", "-f", t["parent"]], check=True)
        engine.index(repo, force=True)
        ranked = engine.retrieve(t["task"], top_k=6)
        compressed = engine.compress_context(ranked, query=t["task"])
        plan = engine.plan_change(t["task"], top_k=6)
        files = []
        for x in plan["edit_targets"] + plan["impacted"] + plan["related"]:
            if x["abs_file"] not in files:
                files.append(x["abs_file"])
        full = "\n\n".join(f"### {engine._rel(f)}\n```python\n{open(f, encoding='utf-8', errors='replace').read()}\n```"
                           for f in files)
        q = f"Change request: {t['task']}\n\nWhich file(s) and function(s) must be modified?"
        for cond, ctx in (("none", ""), ("full-files", full), ("compressed", compressed)):
            if (t["sha"][:10], cond) in done:
                continue
            user = (f"Repository context:\n\n{ctx}\n\n{q}" if ctx else
                    f"The repository is '{t['repo']}' (Python). {q}")
            t0 = time.time()
            try:
                ans, usage = ask(user)
            except Exception as e:
                print("   error", e)
                continue
            lat = time.time() - t0
            fo, fn = correct(ans, t)
            rows.append({"repo": t["repo"], "sha": t["sha"][:10], "task": t["task"].splitlines()[0][:80],
                         "condition": cond, "prompt_tokens": usage.get("prompt_tokens"),
                         "completion_tokens": usage.get("completion_tokens"), "latency_s": round(lat, 2),
                         "file_correct": int(fo), "func_correct": (None if fn is None else int(fn)),
                         "answer": ans[:400]})
            with open(out, "w", encoding="utf-8") as f:
                json.dump(rows, f, indent=1)
            print(f"[{i + 1}/{len(tasks)}] {cond:<10} tok={usage.get('prompt_tokens')} file={int(fo)} "
                  f"func={fn} {lat:.1f}s", flush=True)
            time.sleep(1.5)


if __name__ == "__main__":
    main()
