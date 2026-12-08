"""Evaluation: naive full-file RAG vs. graph-augmented retrieval + compression.

Usage:
    python evaluate.py <repo_path> [questions...]

For each question we compare:
  - Naive baseline: send the FULL text of every file containing a top-k
    semantic hit (what simple RAG systems do).
  - Ours: semantic top-k + dependency expansion + ranking + compression.

Reports tokens, reduction %, retrieval latency, and how many extra relevant
nodes the dependency graph contributed beyond pure semantic search.
"""
import sys
import time

from engine import RepoEngine

engine = RepoEngine()

DEFAULT_QUESTIONS = [
    "Where is the semantic similarity search implemented?",
    "How is the dependency graph built from parsed files?",
    "Where are functions and classes extracted from source code?",
    "How does the system compress context before sending it to the LLM?",
    "Where is the API endpoint for indexing a repository?",
]

def evaluate(repo_path, questions):
    print(f"Indexing {repo_path} ...")
    t0 = time.time()
    result = engine.index(repo_path)
    print(f"  {result['files_parsed']} files, {result['snippets_indexed']} snippets, "
          f"graph {result['graph']} ({time.time() - t0:.1f}s)\n")

    rows = []
    for q in questions:
        t0 = time.time()
        ranked = engine.retrieve(q, top_k=5)
        context = engine.compress_context(ranked, query=q)
        latency_ms = (time.time() - t0) * 1000

        stats = engine.token_stats(ranked, context)
        graph_nodes = sum(1 for _, m in ranked if m["source"] != "retrieval")

        rows.append({
            "question": q,
            "naive_tokens": stats["full_files_tokens"],
            "our_tokens": stats["context_tokens"],
            "reduction": stats["token_reduction_percent"],
            "latency_ms": latency_ms,
            "semantic_nodes": len(ranked) - graph_nodes,
            "graph_nodes": graph_nodes,
        })

    print(f"{'Question':<55} {'Naive':>7} {'Ours':>6} {'Saved':>7} {'ms':>6} {'+graph':>7}")
    print("-" * 95)
    for r in rows:
        print(f"{r['question'][:53]:<55} {r['naive_tokens']:>7} {r['our_tokens']:>6} "
              f"{r['reduction']:>6.1f}% {r['latency_ms']:>6.0f} {r['graph_nodes']:>7}")

    avg_naive = sum(r["naive_tokens"] for r in rows) / len(rows)
    avg_ours = sum(r["our_tokens"] for r in rows) / len(rows)
    avg_red = 100 * (1 - avg_ours / avg_naive) if avg_naive else 0
    avg_lat = sum(r["latency_ms"] for r in rows) / len(rows)
    print("-" * 95)
    print(f"{'AVERAGE':<55} {avg_naive:>7.0f} {avg_ours:>6.0f} {avg_red:>6.1f}% {avg_lat:>6.0f}")
    print(f"\nAverage token reduction vs naive full-file RAG: {avg_red:.1f}%")
    print("'+graph' = relevant nodes found only through dependency edges "
          "(imports/calls), which pure semantic search would have missed.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python evaluate.py <repo_path> [questions...]")
        sys.exit(1)
    questions = sys.argv[2:] or DEFAULT_QUESTIONS
    evaluate(sys.argv[1], questions)
