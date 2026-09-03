# Using repo-context inside coding agents

The backend ships an MCP server (`backend/mcp_server.py`). The agent's own model does the
thinking; our tools tell it *where to look* so it stops reading the whole repo.

Two layers of token saving:

| Layer | What | When |
|---|---|---|
| **Persistent map** (`build_graph`) | writes `.repo-context/GRAPH_REPORT.md` (~1-3k tokens), `graph.json`, `graph.html` and a marked section in `CLAUDE.md` | once per repo (re-run after big refactors) |
| **Per-task plan** (`plan_change`) | task → files/functions/lines to edit + impacted callers | every task |

## Claude Code

```powershell
# 1. register the MCP server (once, any directory)
claude mcp add repo-context -- D:\Context_Aware_Repo_Chat\backend\venv\Scripts\python.exe D:\Context_Aware_Repo_Chat\backend\mcp_server.py

# 2. install the /repo-context skill (once)
#    user-wide:
xcopy /E /I integrations\claude-code\skills\repo-context %USERPROFILE%\.claude\skills\repo-context
#    or per project: copy it to <repo>\.claude\skills\repo-context
```

Then inside any repo: `/repo-context` → builds the map, updates `CLAUDE.md`. Subsequent sessions
read `.repo-context/GRAPH_REPORT.md` and call `plan_change` first (the CLAUDE.md section tells them to).

Without the skill, just ask: *"build the repo graph with the repo-context tool"*.

## Antigravity / Cursor / Windsurf / Claude Desktop

MCP config (Antigravity: **Agent → MCP servers → Manage → Raw config**; Cursor: `.cursor/mcp.json`;
Claude Desktop: `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "repo-context": {
      "command": "D:\\Context_Aware_Repo_Chat\\backend\\venv\\Scripts\\python.exe",
      "args": ["D:\\Context_Aware_Repo_Chat\\backend\\mcp_server.py"]
    }
  }
}
```

Then ask the agent once: *"call build_graph on this repo"*. It writes `.repo-context/` and
`CLAUDE.md`. Antigravity and Cursor read rules from their own files, so also add this to
`.cursor/rules/repo-context.mdc` / Antigravity's workspace rules (`.agent/rules/` or the Rules panel):

```markdown
Before reading files for any task: read .repo-context/GRAPH_REPORT.md, then call the
repo-context MCP tool plan_change(task, repo_path=<absolute repo path>) and edit the symbols
it returns. Prefer get_symbol / file_outline over reading whole files; run find_references
before changing a signature. Fall back to reading/grepping only if the plan is insufficient.
```

## What the agent sees

`build_graph` → *"Wrote .repo-context/GRAPH_REPORT.md (1227 tokens for 9 files / 110 symbols in
2 clusters; whole repo is ~17865 tokens) … Read GRAPH_REPORT.md now."*

`plan_change("add a force flag to the index endpoint")` → files to edit, each target function with
code + line range and *why*, impacted callers/importers, related signatures, and
*"2006 tokens vs 13887 if you read the involved files in full - 85.6% saved"*.

## Notes

- Python repositories only for now.
- First start downloads `microsoft/unixcoder-base` (~500 MB) once; indexes are cached in `~/.repo_chat/`.
- Commit `.repo-context/` if you want teammates' agents to benefit without re-indexing; otherwise add it to `.gitignore`.

## Automatic plan injection (recommended)

The measured saving came from having the plan *in the prompt*, not from offering it as a tool. A Claude Code
`UserPromptSubmit` hook does that for every prompt without you typing anything:

1. Keep the backend running: `cd backend && venv\Scripts\python.exe main.py` (it indexes the current repo on
   the first prompt, seconds after the first time thanks to the embedding cache).
2. Copy `integrations/claude-code/hooks/settings.example.json` into `<repo>/.claude/settings.json` (per project)
   or merge it into `~/.claude/settings.json` (all projects). Fix the path to `plan_hook.py`.
3. That is all. On each prompt of four or more words the hook asks the backend for a change plan and attaches it
   as context: files to edit, code with line numbers, impacted callers, related signatures. Short prompts,
   questions and slash commands get nothing. If the backend is down the hook stays silent and never blocks.

Tune with `DEPCONTEXT_MIN_WORDS`, `DEPCONTEXT_TOP_K`, `DEPCONTEXT_URL`. Cursor and Windsurf have no prompt hook;
there, keep the rules file below and paste the brief from the UI's *Copy agent brief* button.
