"""Render real console output (captured from the project's own scripts) as report figures."""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

TESTS = """> venv\\Scripts\\python.exe test_engine.py
ok  bm25 inverted index == full scan (200 queries, 3000 docs)
ok  shared embedding cache keeps all 400 entries from 4 concurrent writers
ok  import suffix index == full scan (137 keys over 29 files)
ok  packer never exceeds the budget and keeps the signature floor (300 random cases)

> venv\\Scripts\\python.exe test_languages.py
35 files, graph {'nodes': 92, 'edges': 102}, 16 languages
OK: definitions, import edges and call edges verified for all languages"""

DEMO = """> venv\\Scripts\\python.exe benchmark\\demo_panel.py werkzeug 20
TASK (werkzeug, a real commit): deprecate `FormDataParser`
PLAN: 2,831 tokens (repo .py files: about 320,217); confidence 0.8063 -> directive plan

=== Claude Code: task only ...
    18 turns, 9 reads/searches, 55.7 s, $0.0186
=== Claude Code: with plan ...
    13 turns, 6 reads/searches, 40.8 s, $0.0108

                           task only   with plan
turns                             18          13
reads/searches                     9           6
wall time (s)                   55.7        40.8
cost (USD)                    0.0186      0.0108
edited gold function             yes         yes

Study average for this task (3 runs each): turns 17.0 -> 8.7, reads 9.0 -> 4.3
All 32 tasks, paired: turns -25%, reads -34%, input tokens -17% (p<=0.0003)"""


def render(text, name, width=10.5):
    lines = text.split("\n")
    fig = plt.figure(figsize=(width, 0.22 * len(lines) + 0.35))
    fig.patch.set_facecolor("white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0.005, 0.01), 0.99, 0.98, fill=False, lw=1.0, transform=ax.transAxes))
    for i, ln in enumerate(lines):
        ax.text(0.015, 1 - (i + 0.9) / (len(lines) + 0.6), ln, family="Courier New", fontsize=9.5,
                va="center", ha="left", transform=ax.transAxes)
    fig.savefig(os.path.join(OUT, name), dpi=220, facecolor="white")
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    render(TESTS, "console_tests.png")
    render(DEMO, "console_demo.png")
