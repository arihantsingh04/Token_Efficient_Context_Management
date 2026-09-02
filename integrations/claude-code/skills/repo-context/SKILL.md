---
name: repo-context
description: Build a persistent dependency-graph map of this repository (.repo-context/GRAPH_REPORT.md, graph.json, graph.html) and hook it into CLAUDE.md so future sessions read the map and call plan_change instead of exploring files. Use when the user says /repo-context, "graphify this repo", "build the repo graph", or at the start of work on an unfamiliar repo.
---

# repo-context

Requires the `repo-context` MCP server (see integrations/README.md).

1. Determine the absolute path of the current repository root (`git rev-parse --show-toplevel`, or the working directory).
2. Call the MCP tool `build_graph(repo_path=<that path>, write_claude_md=true)`.
3. Read `.repo-context/GRAPH_REPORT.md` (it is small) and give the user a 5-line summary: clusters, hub symbols, entry points, and the token size of the report vs. the repo.
4. Tell the user they can open `.repo-context/graph.html` in a browser for the interactive graph.

From now on in this repo, for any coding task:
- call `plan_change(task, repo_path)` first and edit the symbols it lists;
- use `get_symbol` / `file_outline` instead of reading whole files;
- run `find_references(name)` before changing a function signature;
- only use Read/Grep when the plan says context is insufficient.
