"""Persistent graph artifacts (graphify-style) so a coding agent can read a
small map of the repo instead of exploring it.

Writes into <repo>/.repo-context/:
  graph.json        nodes + edges (relative paths) for tooling
  GRAPH_REPORT.md   compact human/agent-readable map: file clusters, hubs,
                    entry points, import structure - a few k tokens
  graph.html        self-contained interactive visualisation (no CDN)

Optionally appends a marked section to the repo's CLAUDE.md telling agents
to read the report / call plan_change before reading files.
"""
import json
import os
import time

import networkx as nx

OUT_DIR_NAME = ".repo-context"
MARK_START = "<!-- repo-context:start -->"
MARK_END = "<!-- repo-context:end -->"


def _file_graph(engine):
    """Collapse the symbol graph to a file-level undirected weighted graph."""
    g = engine.graph.graph
    fg = nx.Graph()
    for n, d in g.nodes(data=True):
        if d.get("type") == "file":
            fg.add_node(n)
    for s, t, d in g.edges(data=True):
        if d.get("type") == "imports":
            fs, ft = s, t
        elif d.get("type") == "calls":
            fs, ft = g.nodes[s].get("file"), g.nodes[t].get("file")
        else:
            continue
        if fs and ft and fs != ft:
            w = fg[fs][ft]["weight"] + 1 if fg.has_edge(fs, ft) else 1
            fg.add_edge(fs, ft, weight=w)
    return fg


def analyse(engine):
    g = engine.graph.graph
    rel = engine._rel
    fg = _file_graph(engine)

    # Communities = clusters of files that import/call each other.
    comms = []
    if fg.number_of_edges():
        for c in nx.community.greedy_modularity_communities(fg, weight="weight"):
            comms.append(sorted(c, key=lambda f: -fg.degree(f, weight="weight")))
    isolated = [f for f in fg.nodes if fg.degree(f) == 0]
    if isolated:
        comms.append(isolated)
    comms.sort(key=len, reverse=True)

    # Hubs: symbols most called; files most imported.
    sym_callers = []
    for n, d in g.nodes(data=True):
        if d.get("type") != "file":
            k = len(engine.graph.callers(n))
            if k:
                sym_callers.append((k, n))
    sym_callers.sort(reverse=True)
    file_importers = sorted(((len(engine.graph.imported_by(f)), f) for f in fg.nodes), reverse=True)

    # Entry points: functions nobody calls, in files nobody imports (mains, CLI, routes).
    entries = []
    for n, d in g.nodes(data=True):
        if d.get("type") == "function_definition" and "." not in d.get("qualname", "") \
                and not engine.graph.callers(n) and not engine.graph.imported_by(d["file"]):
            entries.append(n)

    return {"file_graph": fg, "communities": comms, "hub_symbols": sym_callers[:15],
            "hub_files": [(k, f) for k, f in file_importers if k][:10], "entry_points": entries[:20]}


def write_graph_json(engine, out_dir):
    g = engine.graph.graph
    rel = engine._rel
    nodes, links = [], []
    for n, d in g.nodes(data=True):
        if d.get("type") == "file":
            nodes.append({"id": rel(n).replace(os.sep, "/"), "type": "file", "symbols": len(engine.graph.contains(n)),
                          "lang": d.get("lang", "")})
        else:
            nodes.append({"id": engine._label(n).replace(os.sep, "/"), "type": d["type"].replace("_definition", ""),
                          "file": rel(d["file"]).replace(os.sep, "/"), "lines": [d.get("start_line"), d.get("end_line")],
                          "signature": d.get("signature", ""), "doc": (d.get("docstring") or "")[:300],
                          "lang": d.get("lang", "")})
    lab = lambda n: (rel(n) if g.nodes[n].get("type") == "file" else engine._label(n)).replace(os.sep, "/")
    for s, t, d in g.edges(data=True):
        links.append({"source": lab(s), "target": lab(t), "type": d.get("type")})
    data = {"repo": engine.repo_path, "generated": time.strftime("%Y-%m-%d %H:%M"),
            "nodes": nodes, "links": links}
    with open(os.path.join(out_dir, "graph.json"), "w", encoding="utf-8") as f:
        json.dump(data, f)
    return data


def write_report(engine, out_dir, a):
    rel, g = engine._rel, engine.graph.graph
    lines = [f"# Repository map: {os.path.basename(engine.repo_path)}",
             f"_Generated {time.strftime('%Y-%m-%d %H:%M')} by repo-context. "
             f"{len(a['file_graph'])} files, {len(engine.snippet_store)} symbols, "
             f"{g.number_of_edges()} edges._", "",
             "Read this instead of exploring. For a task, call the `repo-context` MCP tool "
             "`plan_change(task)`; for one symbol use `get_symbol(name)`.", ""]

    lines.append("## Clusters (files that import / call each other)")
    for i, c in enumerate(a["communities"], 1):
        lines.append(f"### Cluster {i} ({len(c)} files)")
        for f in c[:25]:
            syms = engine.graph.contains(f)
            top = [g.nodes[s]["qualname"] for s in sorted(syms, key=lambda s: -len(engine.graph.callers(s)))[:6]]
            imp = [rel(x) for x in engine.graph.imports(f)][:6]
            row = f"- `{rel(f)}` ({len(syms)} symbols)"
            if top:
                row += ": " + ", ".join(top)
            if imp:
                row += f"  → imports {', '.join(imp)}"
            lines.append(row)
        if len(c) > 25:
            lines.append(f"- … {len(c) - 25} more")
        lines.append("")

    if a["hub_symbols"]:
        lines.append("## Hub symbols (most called - changing these has wide impact)")
        for k, n in a["hub_symbols"]:
            d = g.nodes[n]
            lines.append(f"- `{engine._label(n)}` L{d.get('start_line')}-{d.get('end_line')} - {k} callers - `{d.get('signature', '')}`")
        lines.append("")
    if a["hub_files"]:
        lines.append("## Most imported files")
        lines += [f"- `{rel(f)}` - imported by {k} files" for k, f in a["hub_files"]]
        lines.append("")
    if a["entry_points"]:
        lines.append("## Likely entry points (uncalled top-level functions in un-imported files)")
        lines += [f"- `{engine._label(n)}` - `{g.nodes[n].get('signature', '')}`" for n in a["entry_points"]]
        lines.append("")

    text = "\n".join(lines)
    with open(os.path.join(out_dir, "GRAPH_REPORT.md"), "w", encoding="utf-8") as f:
        f.write(text)
    return text


def write_html(engine, out_dir, data, a):
    from graph_html import TEMPLATE
    cluster_of = {}
    for i, c in enumerate(a["communities"]):
        for f in c:
            cluster_of[engine._rel(f).replace(os.sep, "/")] = i
    for n in data["nodes"]:
        if n["type"] == "file":
            n["cluster"] = cluster_of.get(n["id"], 0)
    lab = lambda n: engine._label(n).replace(os.sep, "/")
    data = dict(data, hubs=[lab(n) for _, n in a["hub_symbols"]], entry_points=[lab(n) for n in a["entry_points"]])
    n_imp = sum(1 for l in data["links"] if l["type"] == "imports")
    n_calls = sum(1 for l in data["links"] if l["type"] == "calls")
    n_clusters = len({n.get("cluster", 0) for n in data["nodes"] if n["type"] == "file"})
    stats = (f"{len(a['file_graph'])} files · {len(engine.snippet_store)} symbols · {n_imp} import edges · "
             f"{n_calls} call edges · {n_clusters} clusters")
    html = TEMPLATE.replace("__TITLE__", os.path.basename(engine.repo_path)).replace("__STATS__", stats) \
                   .replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    with open(os.path.join(out_dir, "graph.html"), "w", encoding="utf-8") as f:
        f.write(html)


def claude_md_section(repo_path, report_rel):
    return f"""{MARK_START}
## Repo context (auto-generated - do not edit inside markers)
Before reading files for any task in this repo:
1. Read `{report_rel}` (a few k tokens) for the file map, clusters and hub symbols.
2. Call the `repo-context` MCP tool `plan_change(task, repo_path="{repo_path}")` - it returns
   the exact files/functions/lines to edit plus impacted callers.
3. Use `get_symbol` / `file_outline` instead of reading whole files; `find_references`
   before changing a signature. Fall back to Read/Grep only if those are insufficient.
Regenerate with the MCP tool `build_graph` (or `/repo-context`) after large refactors.
{MARK_END}"""


def update_agent_instructions(repo_path, report_rel, filename="CLAUDE.md"):
    """Idempotently insert/replace the marked section in <repo>/CLAUDE.md."""
    path = os.path.join(repo_path, filename)
    section = claude_md_section(repo_path, report_rel)
    existing = ""
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            existing = f.read()
    if MARK_START in existing and MARK_END in existing:
        pre = existing[:existing.index(MARK_START)]
        post = existing[existing.index(MARK_END) + len(MARK_END):]
        new = pre + section + post
    else:
        new = (existing.rstrip() + "\n\n" if existing.strip() else "") + section + "\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(new)
    return path


def export_graph(engine, out_dir=None, write_claude_md=True):
    if not engine.is_indexed:
        raise RuntimeError("Index a repository first.")
    out_dir = out_dir or os.path.join(engine.repo_path, OUT_DIR_NAME)
    os.makedirs(out_dir, exist_ok=True)
    a = analyse(engine)
    data = write_graph_json(engine, out_dir)
    report = write_report(engine, out_dir, a)
    write_html(engine, out_dir, data, a)
    report_abs = os.path.join(out_dir, "GRAPH_REPORT.md")
    try:
        report_rel = os.path.relpath(report_abs, engine.repo_path).replace(os.sep, "/")
    except ValueError:  # different drive on Windows
        report_rel = report_abs
    result = {"out_dir": out_dir, "report": os.path.join(out_dir, "GRAPH_REPORT.md"),
              "html": os.path.join(out_dir, "graph.html"), "json": os.path.join(out_dir, "graph.json"),
              "files": len(a["file_graph"]), "symbols": len(engine.snippet_store),
              "clusters": len(a["communities"]), "report_tokens": max(1, len(report) // 4),
              "repo_tokens": sum(engine.file_sizes.values()) // 4}
    if write_claude_md:
        result["claude_md"] = update_agent_instructions(engine.repo_path, report_rel)
    return result
