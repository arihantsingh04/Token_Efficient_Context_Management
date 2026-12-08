"""Adaptive, token-budgeted context compression.

The old rule ("top 3 snippets in full, the rest signature-only") has no
budget and ignores how *big* each snippet is: one 300-line function can eat
the context while several small, likely-relevant ones are cut to a signature.

Here every candidate symbol can be shown at one of four levels

    0 omitted      cost 0
    1 signature    "file :: name  lines a-b - `def f(x)`"
    2 skeleton     signature + docstring line + the lines that mention the
                   query's identifiers, gaps collapsed to "..."
    3 full code

and gets value  relevance(i) * utility(level).  Packing is a multiple-choice
knapsack solved greedily: repeatedly apply the upgrade (any item, any higher
level) with the best value gained per token spent until the budget is full.
Relevance is a rank prior (measured: the chance that rank r holds a gold
symbol falls like r^-0.8); cost is the real token count of each rendering,
so the budget goes to likely *and* cheap code first. Callers give the top
candidates a signature floor: pointers are cheap and keep breadth.

Parameters were tuned leave-one-repo-out on the 120 development tasks
(backend/benchmark/run_compression.py) and frozen before the held-out repos
were scored. A score-confidence term (BETA > 0) did not help and is off.
"""
from lexical import tokenize

UTILITY = (0.0, 0.3, 0.4, 1.0)    # omitted, signature, skeleton, full
LEVELS = ("omitted", "signature", "skeleton", "full")
ALPHA, BETA = 0.8, 0.0            # rank-prior decay, score-confidence exponent (off)


def count_tokens(text):
    """cl100k tokens when tiktoken is installed, else ~4 chars per token."""
    global _ENC
    if _ENC is None:
        try:
            import tiktoken
            _ENC = tiktoken.get_encoding("cl100k_base")
        except Exception:
            _ENC = False
    if _ENC:
        return len(_ENC.encode(text, disallowed_special=()))
    return max(1, len(text) // 4)


_ENC = None


def skeleton(code, query, max_lines=24):
    """Query-focused skeleton: header (signature lines), first docstring line,
    and every line sharing an identifier token with the query."""
    lines = code.split("\n")
    if len(lines) <= 6:
        return code
    q = set(tokenize(query))
    keep = set()
    # header: up to the line that closes the signature (Python ':' / C-like '{')
    for i, ln in enumerate(lines[:8]):
        keep.add(i)
        if ln.rstrip().endswith((":", "{", "=>")):
            break
    head_end = max(keep)
    # first docstring / comment line after the header
    for i in range(head_end + 1, min(head_end + 4, len(lines))):
        s = lines[i].strip()
        if s.startswith(('"""', "'''", "#", "//", "/*", "*")) and len(s) > 3:
            keep.add(i)
            break
    hits = [i for i, ln in enumerate(lines) if i > head_end and q & set(tokenize(ln))]
    for i in hits[:max_lines]:
        keep.add(i)
    out, prev = [], -1
    for i in sorted(keep):
        if i != prev + 1:
            indent = len(lines[i]) - len(lines[i].lstrip())
            out.append(" " * indent + "...")
        out.append(lines[i])
        prev = i
    if prev < len(lines) - 1:
        out.append("    ...")
    return "\n".join(out)


def relevance(scores, alpha=ALPHA, beta=BETA):
    """Estimated chance that each ranked item is one the task needs.

    Fused retrieval scores are flat (most candidates sit at 0.4-0.9), so on
    their own they say little about how likely rank 8 is to matter. Across
    the benchmark the share of gold symbols at rank r falls off like
    r^-0.8; that rank prior can be multiplied by (score / best) ** beta
    (a confidence term, off by default). Items must be in rank order."""
    top = max(scores) if scores else 0
    if top <= 0:
        return [0.0 for _ in scores]
    return [(r + 1) ** -alpha * (max(s, 0) / top) ** beta for r, s in enumerate(scores)]


def pack(items, budget, alpha=ALPHA, beta=BETA, utility=UTILITY, min_level=None, costs=None):
    """Choose a rendering level per item under a token budget.

    items: [{"score": float, "renders": [sig_text, skeleton_text, full_text]}]
           in rank order (renders for levels 1..3; skeleton may equal full
           for short code)
    min_level: optional {index: level} floors (e.g. edit targets get at least
               a signature) applied first if they fit.
    costs: optional precomputed [[0, sig, skeleton, full], ...] token counts.
    Returns (levels list, tokens used).
    """
    w = relevance([it["score"] for it in items], alpha, beta)
    cost = costs or [[0] + [count_tokens(r) for r in it["renders"]] for it in items]
    level = [0] * len(items)
    used = 0
    for i, lv in (min_level or {}).items():
        if used + cost[i][lv] <= budget:
            level[i], used = lv, used + cost[i][lv]
    while True:
        best, best_ratio = None, 0.0
        for i in range(len(items)):
            cur = level[i]
            for nxt in range(cur + 1, 4):
                d_cost = cost[i][nxt] - cost[i][cur]
                if used + d_cost > budget:
                    continue
                gain = w[i] * (utility[nxt] - utility[cur])
                ratio = gain / max(d_cost, 1)
                if ratio > best_ratio:
                    best, best_ratio = (i, nxt, d_cost), ratio
        if best is None:
            return level, used
        i, nxt, d_cost = best
        level[i], used = nxt, used + d_cost
