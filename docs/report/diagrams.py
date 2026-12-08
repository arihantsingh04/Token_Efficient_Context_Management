"""System-design diagrams for the project report (black and white, Times New Roman).

Writes PNGs into docs/report/assets/. Run: python docs/report/diagrams.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11})
FILL, FILL2, EDGE = "#f2f2f2", "#dcdcdc", "#000000"


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w * 10)
    ax.set_ylim(0, h * 10)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, fill=FILL, rounded=True, bold=False, size=11, style="-"):
    shape = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=1.2" if rounded else "square,pad=0",
                           fc=fill, ec=EDGE, lw=1.1, ls=style)
    ax.add_patch(shape)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            fontweight="bold" if bold else "normal", wrap=True)
    return (x, y, w, h)


def store(ax, x, y, w, h, text):
    """DFD data store: open-ended rectangle."""
    ax.plot([x, x + w], [y + h, y + h], color=EDGE, lw=1.1)
    ax.plot([x, x + w], [y, y], color=EDGE, lw=1.1)
    ax.plot([x, x], [y, y + h], color=EDGE, lw=1.1)
    ax.add_patch(Rectangle((x, y), w, h, fc=FILL, ec="none", zorder=0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=10.5)


def circle_proc(ax, cx, cy, r, text, size=10.5):
    ax.add_patch(Ellipse((cx, cy), 2 * r, 2 * r * 0.78, fc=FILL, ec=EDGE, lw=1.1))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=size)


def arrow(ax, p1, p2, label=None, lx=0, ly=0, style="-|>", ls="-", rad=0.0, size=9.5):
    a = FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=12, lw=1.0, color=EDGE, ls=ls,
                        connectionstyle=f"arc3,rad={rad}")
    ax.add_patch(a)
    if label:
        ax.text((p1[0] + p2[0]) / 2 + lx, (p1[1] + p2[1]) / 2 + ly, label, ha="center", va="center",
                fontsize=size, style="italic", bbox=dict(fc="white", ec="none", pad=0.6))


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", name)


def dfd0():
    fig, ax = canvas(9.6, 5.2)
    circle_proc(ax, 48, 26, 12, "0\nRepository Context\nMiddleware", 11.5)
    box(ax, 1, 38, 21, 9, "Developer", FILL2, rounded=False, bold=True)
    box(ax, 73, 38, 22, 9, "Coding Agent\n(Claude Code / IDE)", FILL2, rounded=False, bold=True, size=10.5)
    box(ax, 1, 5, 21, 9, "Source Code\nRepository", FILL2, rounded=False, bold=True)
    box(ax, 73, 5, 22, 9, "LLM Provider\n(Gemini API)", FILL2, rounded=False, bold=True)
    arrow(ax, (22, 44), (38, 34), "repo path, task,\nquestion", 1, 5)
    arrow(ax, (38, 30), (22, 40), "change plan, answer,\ngraph view", -5, -6, rad=0.2)
    arrow(ax, (73, 44), (58, 34), "task prompt /\ntool call", -1, 5)
    arrow(ax, (58, 30), (73, 40), "plan or leads\n(injected context)", 6, -6, rad=-0.2)
    arrow(ax, (22, 10), (38, 21), "source files,\ngit history", -5, 2)
    arrow(ax, (58, 21), (73, 12), "compressed context\n+ question", 6, 3)
    arrow(ax, (73, 8), (56, 17), "answer text", 2, -5, rad=-0.25)
    save(fig, "dfd_level0.png")

def dfd1():
    fig, ax = canvas(10, 7)
    box(ax, 1, 60, 16, 6, "Repository", FILL2, rounded=False, bold=True, size=10)
    circle_proc(ax, 14, 44, 9, "1.0\nParse and\nBuild Graph")
    circle_proc(ax, 44, 44, 9, "2.0\nIndex Symbols\n(Embed + BM25)")
    circle_proc(ax, 78, 44, 9, "3.0\nHybrid Retrieval\nand Ranking")
    circle_proc(ax, 78, 12, 9, "4.0\nAdaptive Packing\nand Plan")
    circle_proc(ax, 44, 12, 9, "5.0\nServe Interfaces\n(API / MCP / Hook)")
    box(ax, 2, 3, 18, 7, "Developer /\nCoding Agent", FILL2, rounded=False, bold=True, size=10)
    store(ax, 30, 60, 30, 6, "D1  Dependency graph")
    store(ax, 33, 25, 22, 6, "D2  Embedding cache")
    store(ax, 82, 60, 17, 6, "D3  Index cache")
    arrow(ax, (9, 60), (12, 52.5))
    arrow(ax, (23, 44), (35, 44), "symbols", 0, 2)
    arrow(ax, (18, 51), (30, 62), "nodes, edges", -3, 3)
    arrow(ax, (60, 63), (72, 51), "callers / callees", 7, 2)
    arrow(ax, (44, 37), (44, 31), "vectors", 5, 0)
    arrow(ax, (53, 44), (69, 44), "FAISS + BM25", 0, 2)
    arrow(ax, (82, 51), (88, 60), "save / load", 6, -1, style="<|-|>")
    arrow(ax, (78, 37), (78, 19), "ranked candidates", 9, 0)
    arrow(ax, (69, 12), (53, 12), "plan, confidence", 0, 2)
    arrow(ax, (50, 18), (71, 39), "task text", -4, 2)
    arrow(ax, (20, 8), (35, 10), "task", 0, 2)
    arrow(ax, (35, 13), (20, 9.5), "brief / answer", -4, 4, rad=0.3)
    save(fig, "dfd_level1.png")

def actor(ax, x, y, name):
    ax.add_patch(Ellipse((x, y + 9), 3.2, 3.2, fc="white", ec=EDGE, lw=1.1))
    ax.plot([x, x], [y + 7.4, y + 2.5], color=EDGE, lw=1.1)
    ax.plot([x - 3, x + 3], [y + 6, y + 6], color=EDGE, lw=1.1)
    ax.plot([x, x - 2.6], [y + 2.5, y - 1.5], color=EDGE, lw=1.1)
    ax.plot([x, x + 2.6], [y + 2.5, y - 1.5], color=EDGE, lw=1.1)
    ax.text(x, y - 4, name, ha="center", va="center", fontsize=10.5, fontweight="bold")


def usecase():
    fig, ax = canvas(9.5, 6.8)
    ax.add_patch(Rectangle((22, 2), 50, 64, fc="white", ec=EDGE, lw=1.2))
    ax.text(47, 63.5, "Repository Context Middleware", ha="center", fontsize=11.5, fontweight="bold")
    cases = ["Index repository", "Plan a change", "Ask a question about the code", "Explore dependency graph",
             "Find references / get symbol", "Build persistent repository map", "Receive injected plan (hook)"]
    ys = [56, 48, 40, 32, 24, 16, 8]
    for t, y in zip(cases, ys):
        ax.add_patch(Ellipse((47, y), 38, 6.4, fc=FILL, ec=EDGE, lw=1.0))
        ax.text(47, y, t, ha="center", va="center", fontsize=10.5)
    actor(ax, 8, 36, "Developer")
    actor(ax, 86, 36, "Coding Agent")
    for y in (56, 48, 40, 32, 16):
        ax.plot([11, 28], [42, y], color=EDGE, lw=0.8)
    for y in (48, 24, 16, 8):
        ax.plot([83, 66], [42, y], color=EDGE, lw=0.8)
    save(fig, "usecase.png")


def sequence():
    fig, ax = canvas(10, 7.2)
    parts = ["Developer", "Claude Code\n+ plan hook", "FastAPI\nbackend", "RepoEngine", "Packer +\ngate"]
    xs = [8, 28, 50, 72, 92]
    for x, p in zip(xs, parts):
        box(ax, x - 8, 63, 16, 7, p, FILL2, rounded=False, bold=True, size=10)
        ax.plot([x, x], [4, 63], color=EDGE, lw=0.8, ls=(0, (4, 3)))
    msgs = [(0, 1, 58, "types task prompt"), (1, 2, 52, "POST /plan {query}"), (2, 3, 46, "plan_change(task)"),
            (3, 3, 40, "hybrid search +\ngraph corroboration"), (3, 4, 33, "pack candidates into budget"),
            (4, 3, 27, "levels + confidence score", True), (3, 2, 21, "plan, preamble, brief", True),
            (2, 1, 15, "JSON plan", True), (1, 1, 9, "inject preamble + brief;\nagent edits code")]
    for m in msgs:
        a, b, y, label = m[:4]
        ret = len(m) > 4
        if a == b:
            x = xs[a]
            ax.plot([x, x + 4, x + 4], [y, y, y - 3], color=EDGE, lw=1.0)
            arrow(ax, (x + 4, y - 3), (x, y - 3))
            ax.text(x - 1.5, y - 1.5, label, fontsize=9.5, style="italic", ha="right", va="center")
        else:
            arrow(ax, (xs[a], y), (xs[b], y), None, ls=(0, (4, 2)) if ret else "-")
            ax.text((xs[a] + xs[b]) / 2, y + 1.3, label, fontsize=9.5, style="italic", ha="center")
    save(fig, "sequence.png")

def workflow():
    fig, ax = canvas(10, 5.4)
    top = [("Source\nrepository", FILL2), ("Tree-sitter\nparsing", FILL), ("Dependency\ngraph (NetworkX)", FILL),
           ("Embeddings (FAISS)\n+ BM25 index", FILL)]
    bot = [("Task in\nplain English", FILL2), ("Hybrid retrieval\n(pool 100 each)", FILL),
           ("Graph\ncorroboration", FILL), ("Knapsack\npacker (budget B)", FILL), ("Confidence\ngate", FILL),
           ("Plan or leads\nto agent", FILL2)]
    for i, (t, f) in enumerate(top):
        box(ax, 4 + i * 24, 38, 18, 10, t, f, bold=(f == FILL2))
        if i:
            arrow(ax, (4 + i * 24 - 6, 43), (4 + i * 24, 43))
    ax.text(50, 51.5, "Indexing (once per repository, cached by content hash)", ha="center", fontsize=10.5,
            style="italic")
    for i, (t, f) in enumerate(bot):
        box(ax, 1 + i * 16.5, 10, 14, 11, t, f, bold=(f == FILL2), size=10)
        if i:
            arrow(ax, (1 + i * 16.5 - 2.5, 15.5), (1 + i * 16.5, 15.5))
    ax.text(50, 3.5, "Query path (per task, about 0.1 s)", ha="center", fontsize=10.5, style="italic")
    arrow(ax, (85, 38), (25, 21), "index lookup", 0, 2, ls=(0, (4, 3)))
    arrow(ax, (58, 38), (41, 21), None, ls=(0, (4, 3)))
    save(fig, "workflow.png")


def architecture():
    fig, ax = canvas(10, 7.4)
    layers = [(60, "Interface layer"), (42, "Core engine"), (24, "Components"), (6, "Storage and models")]
    for y, name in layers:
        ax.add_patch(Rectangle((1, y), 98, 15, fc="white", ec=EDGE, lw=0.8, ls=(0, (4, 3))))
        ax.text(2.5, y + 13.2, name, fontsize=10, style="italic", ha="left")
    for i, t in enumerate(["React UI\n(plan / chat / graph)", "FastAPI REST\n(main.py)", "MCP server\n(8 tools)",
                           "Claude Code\nplan hook"]):
        box(ax, 4 + i * 24, 61, 20, 9, t, FILL2, size=10)
    box(ax, 8, 43, 84, 9, "RepoEngine\nindex()  ·  retrieve()  ·  plan_change()  ·  compress_context()  ·  "
                          "get_symbol()  ·  find_references()", FILL, size=10)
    for i, t in enumerate(["Parser\n(tree-sitter,\n16 languages)", "Dependency graph\n+ ImportResolver",
                           "Embedding engine\n(UniXcoder / jina)", "BM25 index\n(inverted)",
                           "Compression\n(knapsack packer)"]):
        box(ax, 3 + i * 19.4, 25, 17, 11, t, FILL, size=9.5)
    for i, t in enumerate(["Index cache\n(~/.repo_chat)", "Embedding cache\n(content hash, locked)",
                           "FAISS index", "Exported map\n(.repo-context)", "Gemini LLM\n(chat answers)"]):
        box(ax, 3 + i * 19.4, 7, 17, 10, t, "white", size=9.5)
    for i in range(4):
        arrow(ax, (14 + i * 24, 61), (50, 52), None)
    for i in range(5):
        arrow(ax, (50, 43), (11.5 + i * 19.4, 36), None)
        arrow(ax, (11.5 + i * 19.4, 25), (11.5 + i * 19.4, 17), None, style="<|-|>")
    save(fig, "architecture.png")


def classdiag():
    fig, ax = canvas(10, 8.6)

    def cls(x, y, w, name, attrs, meths):
        h = 4 + 2.6 * (len(attrs) + len(meths)) + 2
        ax.add_patch(Rectangle((x, y - h), w, h, fc="white", ec=EDGE, lw=1.1))
        ax.add_patch(Rectangle((x, y - 4), w, 4, fc=FILL2, ec=EDGE, lw=1.1))
        ax.text(x + w / 2, y - 2, name, ha="center", va="center", fontsize=10.5, fontweight="bold")
        yy = y - 5.6
        for a in attrs:
            ax.text(x + 1, yy, a, fontsize=9, va="center")
            yy -= 2.6
        ax.plot([x, x + w], [yy + 1.3, yy + 1.3], color=EDGE, lw=0.8)
        yy -= 0.6
        for m in meths:
            ax.text(x + 1, yy, m, fontsize=9, va="center")
            yy -= 2.6
        return y - h

    bottom = cls(34, 84, 34, "RepoEngine", ["graph: DependencyGraph", "embedder: EmbeddingEngine",
                                             "bm25: BM25Index", "snippet_store: dict"],
                 ["index(repo_path, force)", "retrieve(query, pool, gamma)", "plan_change(task, token_budget)",
                  "compress_context(ranked, budget)", "injection_preamble(plan)"])
    cls(1, 80, 26, "compression (module)", ["UTILITY, ALPHA, BETA"],
        ["pack(items, budget)", "skeleton(code, q)", "count_tokens(text)"])
    cls(1, 44, 27, "RepositoryParser", ["parsers per language"],
        ["extract_functions_and_classes()", "extract_imports()", "get_all_source_files()"])
    cls(30, 44, 24, "DependencyGraph", ["graph: nx.DiGraph"], ["callers(), callees()", "imported_by()",
                                                                "build_from_parsed_data()"])
    cls(56, 44, 21, "EmbeddingEngine", ["index: FAISS IP", "model_name"], ["get_embeddings()", "search(q, k)"])
    cls(79, 44, 20, "BM25Index", ["postings (lazy)", "doc_tfs, df"], ["add(doc, text)", "search(q, k)"])
    cls(30, 16, 24, "ImportResolver", ["suffix indexes"], ["resolve(importer, spec)"])
    for x2 in (14, 42, 66, 89):
        ax.plot([51, x2], [bottom - 1.6, 44], color=EDGE, lw=0.9)
    ax.add_patch(plt.Polygon([[51, bottom], [52.2, bottom - 0.8], [51, bottom - 1.6], [49.8, bottom - 0.8]],
                             fc="black", ec="black"))
    arrow(ax, (34, 70), (27, 70), "uses", 0, 1.8, ls=(0, (4, 2)))
    arrow(ax, (42, 24.6), (42, 16), "uses", 4, 0, ls=(0, (4, 2)))
    save(fig, "class_diagram.png")

def benchmark_flow():
    fig, ax = canvas(10, 3.6)
    steps = ["Mine commits\n(1-3 .py files\nchanged)", "Task = commit\nmessage; gold =\nchanged symbols",
             "Check out parent\ncommit and\nindex it", "Run retriever /\ncompressor\nvariants",
             "Score against gold\n(recall, MRR,\ntokens)"]
    for i, s_ in enumerate(steps):
        box(ax, 1 + i * 20, 19, 17, 13, s_, FILL, size=9.8)
        if i:
            arrow(ax, (1 + i * 20 - 3, 25.5), (1 + i * 20, 25.5))
    box(ax, 1, 1, 33, 10, "Development set: 120 tasks (click,\nflask, httpx, requests), tuning allowed",
        FILL2, size=9.6)
    box(ax, 37, 1, 30, 10, "Held-out set: 60 tasks\n(werkzeug, starlette), scored once", FILL2, size=9.6)
    box(ax, 70, 1, 29, 10, "Agent study: 32 tasks\n(Haiku 5.5, Sonnet 5.5)", FILL2, size=9.6)
    for x in (17.5, 52):
        arrow(ax, (x, 11), (49.5, 19))
    arrow(ax, (84.5, 11), (89.5, 19))
    save(fig, "benchmark_flow.png")

if __name__ == "__main__":
    dfd0()
    dfd1()
    usecase()
    sequence()
    workflow()
    architecture()
    classdiag()
    benchmark_flow()
