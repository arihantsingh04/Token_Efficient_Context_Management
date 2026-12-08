"""Copy the LaTeX report into a self-contained folder (tex + images/) that compiles anywhere, e.g. Overleaf.

Run after build_latex.py: python docs/report/package_latex.py
"""
import os
import re
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "out_tex", "Project_Report_P16.tex")
DST = os.path.join(HERE, "out", "Project_Report_P16_LaTeX")

shutil.rmtree(os.path.join(DST, "images"), ignore_errors=True)
os.makedirs(os.path.join(DST, "images"))
tex = open(SRC, encoding="utf-8").read()


def relink(m):
    path = os.path.normpath(os.path.join(HERE, "out_tex", m.group(2)))
    name = os.path.basename(path)
    shutil.copy(path, os.path.join(DST, "images", name))
    return m.group(1) + "{images/" + name + "}"


tex = re.sub(r"(\\includegraphics\[[^\]]*\]|\\figblock)\{([^}]+\.png)\}", relink, tex)
open(os.path.join(DST, "Project_Report_P16.tex"), "w", encoding="utf-8").write(tex)
print(len(os.listdir(os.path.join(DST, "images"))), "images copied")
for _ in range(2):
    r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "Project_Report_P16.tex"], cwd=DST,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
m = re.search(r"Output written on .*\((\d+) pages", r.stdout)
print(m.group(0) if m else r.stdout[-2000:])
for ext in (".aux", ".log", ".out"):
    p = os.path.join(DST, "Project_Report_P16" + ext)
    if os.path.exists(p):
        os.remove(p)
