"""MCP server: the repo-context middleware for coding agents.

Any MCP client (Claude Code, Claude Desktop, Cursor, Windsurf, Antigravity...)
can call these tools. The agent's own model does the reasoning/editing; we
just tell it *where to look and what to touch* so it doesn't read the whole
repo. No LLM API key is needed here.

Run standalone:  python mcp_server.py   (communicates over stdio)
"""
import json
import os
import sys

from mcp.server import MCPServer

# Everything printed to stdout would corrupt the stdio protocol; HF/torch
# progress bars go to stderr but be defensive about model-loading chatter.
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
import logging  # noqa: E402
for _name in ("httpx", "httpcore", "huggingface_hub", "transformers", "urllib3"):
    logging.getLogger(_name).setLevel(logging.WARNING)

from engine import RepoEngine  # noqa: E402  (loads the embedding model once)
from export import export_graph  # noqa: E402

INSTRUCTIONS = """Repo-context middleware. Workflow for any coding task:
1. plan_change(task, repo_path) FIRST - it returns the files/symbols to edit
   (with code + line numbers), callers that may break, and related signatures.
2. Only read files/symbols beyond that if the plan says the context is
   insufficient; prefer get_symbol / file_outline over reading whole files.
3. After editing, use find_references(symbol) to check callers.
Indexing is cached on disk; calling plan_change with repo_path re-uses the
cache when nothing changed."""

mcp = MCPServer("repo-context", instructions=INSTRUCTIONS)
engine = RepoEngine()


def _ensure_indexed(repo_path=None):
    """Index on demand so agents can call any tool directly with a repo_path."""
    if repo_path:
        rp = os.path.abspath(repo_path)
        if engine.repo_path != rp or not engine.is_indexed:
            engine.index(rp)
    if not engine.is_indexed:
        raise RuntimeError("No repository indexed. Pass repo_path or call index_repository first.")


def _fmt_index(result):
    src = "loaded from cache" if result.get("from_cache") else "built"
    langs = ", ".join(f"{k} {v}" for k, v in result.get("languages", {}).items())
    return (f"Index {src} in {result['seconds']}s: {result['files_parsed']} files ({langs}), "
            f"{result['snippets_indexed']} functions/classes, graph "
            f"{result['graph']['nodes']} nodes / {result['graph']['edges']} edges.")


@mcp.tool()
def index_repository(repo_path: str, force: bool = False) -> str:
    """Parse a repository (Python, JS/TS, Java, C/C++, C#, Go, Rust, Ruby, PHP,
    Kotlin, Swift, Dart, HTML, CSS), build its dependency graph and search index.
    Cached on disk; instant if no file changed. Other tools call this
    automatically when given repo_path, so you rarely need it explicitly.

    Args:
        repo_path: Absolute path to the repository folder.
        force: Rebuild even if the cache is fresh.
    """
    try:
        return _fmt_index(engine.index(repo_path, force=force))
    except Exception as e:
        return f"Indexing failed: {e}"


@mcp.tool()
def plan_change(task: str, repo_path: str = "", top_k: int = 6) -> str:
    """CALL THIS FIRST for any coding task. Given a plain-language task
    ("add pagination to the users endpoint", "fix the crash in build_index"),
    returns a compact change plan: files to edit, the exact functions/classes
    (with code and line numbers) to change, callers/importers that may be
    impacted, and related signatures - so you don't need to read the repo.

    Args:
        task: What the user wants done, in their own words.
        repo_path: Absolute path of the repo (indexes / loads cache if needed).
        top_k: How many semantic seeds to expand (default 6; raise for vague tasks).
    """
    try:
        _ensure_indexed(repo_path)
    except Exception as e:
        return str(e)
    plan = engine.plan_change(task, top_k=top_k)
    s = plan["token_stats"]
    return (plan["agent_brief"] +
            f"\n\n---\n[{s.get('context_tokens', 0)} tokens vs {s.get('full_files_tokens', 0)} "
            f"if you read the involved files in full - {s.get('token_reduction_percent', 0)}% saved]")


@mcp.tool()
def search_code(query: str, repo_path: str = "", top_k: int = 6) -> str:
    """Answer 'where is X / how does Y work' questions: semantic + identifier
    search expanded through the dependency graph, compressed to minimise
    tokens (top hits with code, the rest signature-only).

    Args:
        query: Natural-language question about the codebase.
        repo_path: Absolute path of the repo (indexes / loads cache if needed).
        top_k: Number of semantic seed results (default 6).
    """
    try:
        _ensure_indexed(repo_path)
    except Exception as e:
        return str(e)
    ranked = engine.retrieve(query, top_k)
    if not ranked:
        return "No relevant code found for that query."
    context = engine.compress_context(ranked, query=query)
    s = engine.token_stats(ranked, context)
    return (f"{context}\n\n---\n[{s['context_tokens']} tokens sent vs "
            f"{s['full_files_tokens']} for full files - {s['token_reduction_percent']}% reduction]")


@mcp.tool()
def get_symbol(name: str, repo_path: str = "") -> str:
    """Get the full source + file + line range of a function or class by name
    (e.g. 'build_index', 'DependencyGraph.callers', or 'main.py::chat').
    Much cheaper than reading the whole file.

    Args:
        name: Symbol name, Class.method, or 'relative/file.py::qualname'.
        repo_path: Absolute path of the repo (indexes / loads cache if needed).
    """
    try:
        _ensure_indexed(repo_path)
    except Exception as e:
        return str(e)
    hits = engine.get_symbol(name)
    if not hits:
        return f"No symbol named '{name}' in the index."
    return "\n\n".join(f"### {h['file']} :: {h['symbol']} (lines {h['lines']})\n```python\n{h['code']}\n```"
                       for h in hits)


@mcp.tool()
def find_references(name: str, repo_path: str = "") -> str:
    """Impact analysis: who calls this symbol, what it calls, and which files
    import its module. Use before/after changing a signature or behaviour.

    Args:
        name: Function/class name (or Class.method).
        repo_path: Absolute path of the repo (indexes / loads cache if needed).
    """
    try:
        _ensure_indexed(repo_path)
    except Exception as e:
        return str(e)
    refs = engine.find_references(name)
    if not refs:
        return f"No symbol named '{name}' in the index."
    out = []
    for r in refs:
        s = r["symbol"]
        out.append(f"## {s['file']} :: {s['symbol']} (lines {s['lines']})")
        out.append("Called by: " + (", ".join(f"{c['file']}::{c['symbol']} L{c['lines']}" for c in r["callers"]) or "(none)"))
        out.append("Calls: " + (", ".join(f"{c['file']}::{c['symbol']}" for c in r["callees"]) or "(none)"))
        out.append("File imported by: " + (", ".join(r["file_imported_by"]) or "(none)"))
    return "\n".join(out)


@mcp.tool()
def file_outline(file: str, repo_path: str = "") -> str:
    """Signatures + line ranges of every function/class in a file: a cheap
    way to 'read' a file before deciding which symbol to fetch.

    Args:
        file: Path relative to the repo root (or absolute).
        repo_path: Absolute path of the repo (indexes / loads cache if needed).
    """
    try:
        _ensure_indexed(repo_path)
    except Exception as e:
        return str(e)
    rows = engine.file_outline(file)
    if not rows:
        return f"No indexed symbols in '{file}'."
    return "\n".join(f"L{r['lines']:>9}  {r['signature']}" for r in rows)


@mcp.tool()
def repo_summary(repo_path: str = "") -> str:
    """High-level map of the repository: file list with symbol counts and
    import relationships. Good first call on an unfamiliar repo.

    Args:
        repo_path: Absolute path of the repo (indexes / loads cache if needed).
    """
    try:
        _ensure_indexed(repo_path)
    except Exception as e:
        return str(e)
    return json.dumps(engine.repo_summary(), indent=1)


@mcp.tool()
def build_graph(repo_path: str, write_claude_md: bool = True) -> str:
    """graphify-style: write a persistent map of the repo into
    <repo>/.repo-context/ (GRAPH_REPORT.md, graph.json, graph.html) and add a
    section to the repo's CLAUDE.md telling agents to read the report and call
    plan_change instead of exploring files. Run once per repo, and again after
    large refactors.

    Args:
        repo_path: Absolute path of the repo.
        write_claude_md: Also insert/refresh the marked section in CLAUDE.md.
    """
    try:
        _ensure_indexed(repo_path)
        r = export_graph(engine, write_claude_md=write_claude_md)
    except Exception as e:
        return f"build_graph failed: {e}"
    msg = (f"Wrote {r['report']} ({r['report_tokens']} tokens for {r['files']} files / "
           f"{r['symbols']} symbols in {r['clusters']} clusters; whole repo is ~{r['repo_tokens']} tokens), "
           f"{r['json']}, {r['html']} (open in a browser).")
    if r.get("claude_md"):
        msg += f" Updated {r['claude_md']}."
    return msg + " Read GRAPH_REPORT.md now."


if __name__ == "__main__":
    mcp.run()
