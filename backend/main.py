"""HTTP API over the RepoEngine (see engine.py).

Endpoints:
  POST /build_index   {repo_path, force?}          -> index (cached if unchanged)
  POST /plan          {query, top_k?}              -> change plan for a task  <-- the middleware endpoint
  POST /retrieve      {query, top_k?}              -> ranked nodes (debug)
  POST /chat          {query, top_k?}              -> LLM answer grounded in compressed context
  GET  /symbol?name=  | /references?name= | /outline?file= | /summary
  GET  /demo_repos                                 -> one-click demo repositories + sample tasks
  GET  /app/                                       -> the web UI (frontend/build), when it has been built
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
import uvicorn
import os
import time
from fastapi.staticfiles import StaticFiles

from engine import RepoEngine
from export import export_graph
from fastapi.responses import HTMLResponse, PlainTextResponse


# ---------------------------------------------------------------------------
# Config: LLM provider (any OpenAI-compatible endpoint; default Gemini).
# Put your key in backend/.env — see .env.example
# ---------------------------------------------------------------------------
def load_env(path=".env"):
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, value = line.partition("=")
                    os.environ.setdefault(key.strip(), value.strip())

load_env()

LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai")
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-2.5-flash-lite")

app = FastAPI(title="Graph-Augmented Repo Context API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

engine = RepoEngine()


class ParseRequest(BaseModel):
    repo_path: str
    force: bool = False


class ExportRequest(BaseModel):
    write_claude_md: bool = True


class QueryRequest(BaseModel):
    query: str
    top_k: int = 6


def _require_index():
    if not engine.is_indexed:
        raise HTTPException(status_code=400, detail="No repository indexed yet. Call /build_index first.")


@app.get("/")
def read_root():
    return {"status": "Backend is running.", "llm_configured": bool(LLM_API_KEY),
            "llm_model": LLM_MODEL, "indexed_repo": engine.repo_path,
            "embed_model": engine.embedder.model_name}


@app.post("/build_index")
def build_index(request: ParseRequest):
    """Parses a repo, builds the dependency graph, and generates embeddings."""
    try:
        return engine.index(request.repo_path, force=request.force)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/plan")
def plan(request: QueryRequest):
    """Middleware endpoint: task description -> which files/symbols to edit,
    where, why, and what else is impacted. Send `agent_brief` to your agent."""
    _require_index()
    t0 = time.perf_counter()
    result = engine.plan_change(request.query, top_k=request.top_k)
    # extra numbers for the web UI's X-ray card (whole-repo size, latency)
    result["elapsed_ms"] = round(1000 * (time.perf_counter() - t0))
    result["repo_tokens"] = sum(engine.file_sizes.values()) // 4
    result["repo_files"] = len(engine.file_sizes)
    return result


# ---------------------------------------------------------------------------
# Demo helpers: one-click repositories and sample tasks for the web UI, so a
# demo needs no typing. The project itself is always available; the benchmark
# repositories are offered when they exist (DEMO_REPOS_DIR, default D:\repo_bench).
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO_REPOS_DIR = os.environ.get("DEMO_REPOS_DIR", r"D:\repo_bench")
DEMO_REPOS = [
    {"name": "This project", "path": PROJECT_ROOT,
     "about": "our own code: about 50 Python files (first index takes a few minutes, then under a second)",
     "tasks": ["make the BM25 search return scores between 0 and 1",
               "change how many edit targets a change plan can have",
               "add a force flag to the index endpoint"]},
    {"name": "Flask", "path": os.path.join(DEMO_REPOS_DIR, "flask"),
     "about": "the popular web framework: about 100 files and 1,600 functions",
     "tasks": ["change how the session cookie is signed",
               "make the redirect helper accept a custom response class",
               "add an option to disable sorting of JSON keys",
               "fix the bug users reported last week"]},
    {"name": "Click", "path": os.path.join(DEMO_REPOS_DIR, "click"),
     "about": "a command-line toolkit: about 60 files",
     "tasks": ["show the default value in the help text of an option",
               "add a hidden flag to commands"]},
]


@app.get("/demo_repos")
def demo_repos():
    return [r for r in DEMO_REPOS if os.path.isdir(r["path"])]


@app.post("/retrieve")
def retrieve_context(request: QueryRequest):
    """Retrieval only (no LLM): useful for debugging and evaluation."""
    _require_index()
    ranked = engine.retrieve(request.query, request.top_k)
    return {"query": request.query,
            "retrieved_nodes": {engine._label(n): m for n, m in ranked}}


@app.get("/symbol")
def symbol(name: str):
    _require_index()
    return engine.get_symbol(name)


@app.get("/references")
def references(name: str):
    _require_index()
    return engine.find_references(name)


@app.get("/outline")
def outline(file: str):
    _require_index()
    return engine.file_outline(file)


@app.get("/summary")
def summary():
    _require_index()
    return engine.repo_summary()


@app.post("/export_graph")
def export_graph_endpoint(request: ExportRequest):
    """graphify-style persistent artifacts in <repo>/.repo-context/ + CLAUDE.md hook."""
    _require_index()
    return export_graph(engine, write_claude_md=request.write_claude_md)


@app.get("/graph_html", response_class=HTMLResponse)
def graph_html():
    _require_index()
    p = os.path.join(engine.repo_path, ".repo-context", "graph.html")
    if not os.path.exists(p):
        export_graph(engine, write_claude_md=False)
    return open(p, encoding="utf-8").read()


@app.get("/graph_report", response_class=PlainTextResponse)
def graph_report():
    _require_index()
    p = os.path.join(engine.repo_path, ".repo-context", "GRAPH_REPORT.md")
    if not os.path.exists(p):
        export_graph(engine, write_claude_md=False)
    return open(p, encoding="utf-8").read()


def call_llm(system_prompt, user_prompt):
    if not LLM_API_KEY:
        return None
    response = httpx.post(
        f"{LLM_BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {LLM_API_KEY}"},
        json={"model": LLM_MODEL,
              "messages": [{"role": "system", "content": system_prompt},
                           {"role": "user", "content": user_prompt}]},
        timeout=90.0)
    if response.status_code >= 400:
        # Surface the provider's own message (401 bad key, 404 bad model, etc.)
        raise HTTPException(status_code=502,
                            detail=f"LLM provider returned {response.status_code} from "
                                   f"{LLM_BASE_URL} (model={LLM_MODEL}): {response.text[:300]}")
    return response.json()["choices"][0]["message"]["content"]


@app.post("/chat")
def chat(request: QueryRequest):
    """Full pipeline: retrieve -> expand -> rank -> compress -> LLM -> answer.
    Works for general questions too: with no repo indexed it just asks the LLM."""
    context, ranked, stats = "", [], {}
    if engine.is_indexed:
        ranked = engine.retrieve(request.query, request.top_k)
        context = engine.compress_context(ranked, query=request.query)
        stats = engine.token_stats(ranked, context)

    if not LLM_API_KEY:
        return {"query": request.query,
                "answer": "(LLM key not configured - set LLM_API_KEY in backend/.env. "
                          "Showing retrieved context only.)",
                "context": context,
                "retrieved_nodes": {engine._label(n): m for n, m in ranked},
                "token_stats": stats}

    if context:
        system_prompt = ("You are a senior engineer helping with a code repository. Answer using the "
                         "provided code context first; cite file, function and line numbers. If the "
                         "context is insufficient say what is missing, then answer from general knowledge.")
        user_prompt = f"Code context:\n\n{context}\n\nQuestion: {request.query}"
    else:
        system_prompt = "You are a helpful senior software engineer."
        user_prompt = request.query

    try:
        answer = call_llm(system_prompt, user_prompt)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM request failed: {e}")

    return {"query": request.query, "answer": answer, "context": context,
            "retrieved_nodes": {engine._label(n): m for n, m in ranked},
            "token_stats": stats}


# The built web UI (frontend/build) is served at /app, so the demo needs only
# this one process: no Node.js, no second terminal.
_UI_BUILD = os.path.join(PROJECT_ROOT, "frontend", "build")
if os.path.isdir(_UI_BUILD):
    app.mount("/app", StaticFiles(directory=_UI_BUILD, html=True), name="ui")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
