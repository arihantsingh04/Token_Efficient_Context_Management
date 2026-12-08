"""Claude Code UserPromptSubmit hook: inject the DepContext change plan into every prompt.

Claude Code runs this before each prompt is sent, passing JSON on stdin
({"prompt": ..., "cwd": ..., ...}). We ask the local DepContext backend
(backend/main.py, http://127.0.0.1:8000) for a change plan for the prompt and
return it as additional context, so the agent starts every task with the files,
functions, line numbers and callers already in front of it. Nothing is
injected for short prompts, questions, or when the backend is not running, and
the hook never blocks the prompt.

Setup (once):
  1. start the backend:  cd backend && venv\\Scripts\\python.exe main.py
  2. add to <repo>/.claude/settings.json  (or ~/.claude/settings.json):
     {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command",
        "command": "python D:/Context_Aware_Repo_Chat/integrations/claude-code/hooks/plan_hook.py"}]}]}}
Env: DEPCONTEXT_URL (default http://127.0.0.1:8000), DEPCONTEXT_MIN_WORDS (default 4),
     DEPCONTEXT_TOP_K (default 6).
"""
import json
import os
import re
import sys
import urllib.request

URL = os.environ.get("DEPCONTEXT_URL", "http://127.0.0.1:8000")
MIN_WORDS = int(os.environ.get("DEPCONTEXT_MIN_WORDS", "4"))
TOP_K = int(os.environ.get("DEPCONTEXT_TOP_K", "6"))
SKIP = re.compile(r"^\s*(/|hi\b|hello\b|thanks|ok\b|yes\b|no\b|why\b|what is\b|explain\b)", re.I)


def call(path, payload=None, timeout=60):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(URL + path, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    try:
        inp = json.load(sys.stdin)
    except Exception as e:
        if os.environ.get("DEPCONTEXT_DEBUG"):
            print(f"plan_hook: bad input: {e}", file=sys.stderr)
        return
    prompt = (inp.get("prompt") or "").strip()
    cwd = os.path.abspath(inp.get("cwd") or os.getcwd())
    if len(prompt.split()) < MIN_WORDS or SKIP.match(prompt) or "plan_change" in prompt:
        return
    try:
        status = call("/", timeout=3)
        indexed = status.get("indexed_repo")
        if not indexed or os.path.abspath(indexed).lower() != cwd.lower():
            call("/build_index", {"repo_path": cwd}, timeout=900)      # cached: seconds after the first time
        plan = call("/plan", {"query": prompt, "top_k": TOP_K}, timeout=60)
    except Exception as e:
        if os.environ.get("DEPCONTEXT_DEBUG"):
            print(f"plan_hook: {type(e).__name__}: {e}", file=sys.stderr)
        return  # backend not running or repo not indexable: stay silent, never block the prompt
    if not plan.get("edit_targets"):
        return
    brief = plan["agent_brief"]
    st = plan.get("token_stats", {})
    # Directive wording only for a confident plan; a low-confidence plan arrives
    # as a short list of leads so a wrong guess does not stop the agent exploring.
    preamble = plan.get("preamble") or ("Edit the listed symbols directly; read other files only if the plan "
                                        "is clearly insufficient.")
    kind = "change plan" if plan.get("confident", True) else "low-confidence leads"
    ctx = (f"DepContext {kind} for this request (auto-generated from the repository's dependency graph; "
           f"{st.get('context_tokens', '?')} tokens instead of {st.get('full_files_tokens', '?')} for the files in full). "
           f"{preamble} Ignore it if the request is not a code change.\n\n" + brief)
    files = plan.get("files_to_edit", [])
    # visible trace for the user: a status line in the conversation and a file they can open
    msg = (f"DepContext: {kind} injected - {len(plan['edit_targets'])} edit target(s) in "
           f"{', '.join(files[:3])}{' ...' if len(files) > 3 else ''}; "
           f"{st.get('context_tokens', '?')} tokens instead of {st.get('full_files_tokens', '?')} "
           f"({st.get('token_reduction_percent', '?')}% less). Full plan: .repo-context/last_plan.md")
    try:
        os.makedirs(os.path.join(cwd, ".repo-context"), exist_ok=True)
        with open(os.path.join(cwd, ".repo-context", "last_plan.md"), "w", encoding="utf-8") as f:
            f.write(f"<!-- injected by plan_hook.py for prompt: {prompt[:200]} -->\n\n{brief}\n")
    except OSError:
        pass
    print(json.dumps({"systemMessage": msg,
                      "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}}))


if __name__ == "__main__":
    main()
