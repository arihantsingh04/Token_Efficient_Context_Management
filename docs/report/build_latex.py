"""Build the LaTeX version of the project report from the same content as the .docx.

Layout follows the department guidelines and the Word template: A4, margins L 1.5in / T,B,R 1in, Times,
12pt body at 1.5 spacing, 16/14/12pt bold headings, centred chapter headings on new pages, captions bold and
centred (figures below, tables above), tables 11pt single-spaced with a shaded header row, code in 10pt
Courier, front matter in roman page numbers and Arabic numbering from Chapter 1. The table of contents and
the lists of figures and tables are the template's bordered grids, with page numbers from \\pageref.

Run: python docs/report/build_latex.py   (writes out_tex/Project_Report_P16.tex and compiles it twice)
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content_a as A  # noqa: E402
import content_b as B  # noqa: E402
import content_c as C  # noqa: E402
from numbering import number_everything  # noqa: E402

TEXDIR = os.path.join(HERE, "out_tex")
TEX = os.path.join(TEXDIR, "Project_Report_P16.tex")
CHAPTERS = A.CH1 + A.CH2 + A.CH3 + B.CH4 + B.CH5 + C.CH6 + C.CH7
NUM = number_everything(CHAPTERS, C.APPENDIX, C.REFERENCES)
HEADER = "ABES Engineering College, Ghaziabad $|$ Dept. of Information Technology $|$ Major Project Report"

# ----------------------------------------------------------------------------- text escaping
UNI = {
    "≥": r"$\geq$", "≤": r"$\leq$", "×": r"$\times$", "→": r"$\rightarrow$", "←": r"$\leftarrow$",
    "−": r"$-$", "γ": r"$\gamma$", "Σ": r"$\Sigma$", "ᵢ": r"$_i$", "₁": r"$_1$", "′": r"$'$",
    "·": r"$\cdot$", "∈": r"$\in$", "ˆ": "", "≈": r"$\approx$", "±": r"$\pm$", "✓": r"$\checkmark$",
    " ": r"\quad ", " ": "~", "…": r"\ldots{}", "°": r"$^\circ$", "µ": r"$\mu$", "α": r"$\alpha$",
    "β": r"$\beta$", "λ": r"$\lambda$", "Δ": r"$\Delta$", "∼": r"$\sim$", "∞": r"$\infty$",
}
SPECIAL = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
URL = re.compile(r"(https?://[^\s)]+?)([.,;:]?(?:\s|$|\)))")


def esc(s):
    out = []
    for ch in s:
        if ch in SPECIAL:
            out.append(SPECIAL[ch])
        elif ch in UNI:
            out.append(UNI[ch])
        else:
            out.append(ch)
    return "".join(out)


def esc_url(s):
    """Escape plain text but keep URLs breakable with \\url."""
    parts, last = [], 0
    for m in URL.finditer(s):
        parts.append(esc(s[last:m.start()]))
        parts.append(r"\url{" + m.group(1) + "}")
        parts.append(esc(m.group(2)))
        last = m.end()
    parts.append(esc(s[last:]))
    return "".join(parts)


TOKEN = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*|\^\S+)")


def inline(text):
    text = NUM.resolve(text)
    out = []
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            out.append(r"\textbf{" + inline_plain(part[2:-2]) + "}")
        elif part.startswith("`") and part.endswith("`"):
            out.append(r"\texttt{\small " + esc(part[1:-1]) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append(r"\textit{" + esc(part[1:-1]) + "}")
        elif part.startswith("^"):
            out.append(r"\textsuperscript{" + esc(part[1:]) + "}")
        else:
            out.append(esc_url(part))
    return "".join(out)


def inline_plain(t):
    # bold runs may contain italics / code
    return "".join(
        (r"\textit{" + esc(p[1:-1]) + "}") if (p.startswith("*") and p.endswith("*") and len(p) > 2)
        else (r"\texttt{\small " + esc(p[1:-1]) + "}") if (p.startswith("`") and p.endswith("`"))
        else esc_url(p)
        for p in TOKEN.split(t) if p)


# ----------------------------------------------------------------------------- blocks
LABELS = []  # toc entries: (kind, text, label)


def short(s):
    s = str(s)
    return len(s) <= 14 and bool(re.match(r"^[\s\d.,%+\-<>/()*a-zA-Z]*$", s)) and any(c.isdigit() for c in s)


def table_tex(head, rows, widths, header=True, first_bold=False):
    f = min(1.0, 5.77 / sum(widths))
    cols = "|" + "|".join(f"p{{{w * f - 0.125:.2f}in}}" for w in widths) + "|"
    ncol = len(rows[0]) if rows else 0
    centre = {ci for ci in range(ncol) if all(len(str(r[ci])) <= 12 or short(r[ci]) for r in rows)} if header else set()
    L = [r"\begin{tablefont}", r"\begin{longtable}{" + cols + "}", r"\hline"]
    if header:
        L.append(r"\rowcolor{hdr}" + " & ".join(r"\centering\arraybackslash\textbf{" + inline(h) + "}"
                                                for h in head) + r" \\ \hline")
        L.append(r"\endfirsthead")
        L.append(r"\hline \rowcolor{hdr}" + " & ".join(r"\centering\arraybackslash\textbf{" + inline(h) + "}"
                                                       for h in head) + r" \\ \hline")
        L.append(r"\endhead")
    for row in rows:
        cells = []
        for ci, v in enumerate(row):
            v = str(v)
            body = inline(v)
            if first_bold and ci == 0:
                body = r"\textbf{" + body + "}"
            centred = ci in centre
            cells.append((r"\centering\arraybackslash " if centred else r"\raggedright\arraybackslash ") + body)
        L.append(" & ".join(cells) + r" \\ \hline")
    L += [r"\end{longtable}", r"\end{tablefont}"]
    return "\n".join(L)


def rel(path):
    return os.path.relpath(os.path.join(HERE, path), TEXDIR).replace("\\", "/")


def heading1(text, label):
    return (r"\chapterhead{" + esc(text) + "}{" + label + "}")


def render(blocks):
    out = []
    for blk in blocks:
        k = blk[0]
        if k == "h1":
            lab = f"toc:{len(LABELS)}"
            LABELS.append(("chapter", blk[1], lab))
            out.append(heading1(blk[1], lab))
        elif k in ("h2", "h3"):
            lab = f"toc:{len(LABELS)}"
            LABELS.append(("section" if k == "h2" else "sub", blk[1], lab))
            out.append((r"\hsec{" if k == "h2" else r"\hsub{") + esc(blk[1]) + "}{" + lab + "}")
        elif k == "p":
            out.append(inline(blk[1]) + "\n")
        elif k == "note":
            out.append(r"{\fontsize{10}{12}\selectfont\itshape " + inline(blk[1]) + "}\n")
        elif k in ("ul", "ol"):
            out.append(r"\begin{itemize}")
            out += [r"\item " + inline(it) for it in blk[1]]
            out.append(r"\end{itemize}")
        elif k == "fig":
            _, path, cap, width, label = blk
            out.append(r"\figblock{" + rel(path) + "}{" + f"{min(width, 5.77)}in" + "}{Figure " + NUM.fig[label]
                       + ": " + inline(cap) + "}{fig:" + label + "}")
        elif k == "table":
            _, cap, head, rows, widths, label = blk
            out.append(r"\tabcap{Table " + NUM.tab[label] + ": " + inline(cap) + "}{tab:" + label + "}")
            out.append(table_tex(head, rows, widths))
        elif k == "code":
            out.append(r"\begin{codeblock}" + "\n" + blk[1] + "\n" + r"\end{codeblock}")
        elif k == "eq":
            _, _, num, tex = blk
            out.append(r"\begin{equation*}" + tex + r"\tag{" + num + r"}\end{equation*}")
        elif k == "gantt":
            cols = "|p{1.6in}|" + "|".join(["p{0.55in}"] * 6) + "|"
            L = [r"\begin{tablefont}", r"\begin{longtable}{" + cols + "}", r"\hline",
                 r"\rowcolor{hdr}" + " & ".join(r"\centering\arraybackslash\textbf{" + esc(h) + "}"
                                                for h in C.GANTT_HEAD) + r" \\ \hline"]
            for act, marks in C.GANTT:
                L.append(esc(act) + " & " + " & ".join(r"\cellcolor[gray]{0.5}" if m else "" for m in marks)
                         + r" \\ \hline")
            L += [r"\end{longtable}", r"\end{tablefont}"]
            out.append("\n".join(L))
        else:
            raise ValueError(k)
    return "\n\n".join(out)


# ----------------------------------------------------------------------------- front matter
def cover():
    stu = "\\\\\n".join(f"{esc(n)} ({r})" for n, r in A.STUDENTS)
    return rf"""
\newgeometry{{left=1in,right=1in,top=0.59in,bottom=1in}}
\thispagestyle{{empty}}
\begin{{center}}
\singlespacing
\vspace*{{0.5\baselineskip}}
{{\fontsize{{14}}{{17}}\selectfont\bfseries Project Report\\[4pt] On\\[6pt]}}
{{\fontsize{{18}}{{27}}\selectfont\bfseries {esc(A.TITLE)}\par}}
\vspace{{8pt}}
{{\fontsize{{14}}{{17}}\selectfont\bfseries Submitted in partial fulfilment of the requirement for the degree of\\[4pt]
BACHELOR OF TECHNOLOGY\\[4pt] in\\[4pt] Information Technology\\[4pt] Session-{A.SESSION}\par}}
\vspace{{10pt}}
{{\fontsize{{16}}{{24}}\selectfont\bfseries Submitted by:\par}}
\vspace{{4pt}}
{{\fontsize{{14}}{{17}}\selectfont\bfseries {stu}\par}}
\vspace{{18pt}}
{{\fontsize{{14}}{{17}}\selectfont\bfseries Under the Supervision of:\\ {esc(A.GUIDE)}\\ {esc(A.GUIDE_DESIG)}\par}}
\vspace{{18pt}}
{{\fontsize{{16}}{{32}}\selectfont\bfseries Department of Information Technology\par}}
\vspace{{6pt}}
\includegraphics[width=66.35pt,height=86.4pt]{{{rel('out/cover_logo.png')}}}\par
\vspace{{8pt}}
{{\fontsize{{16}}{{19}}\selectfont\bfseries ABES Engineering College\par}}
\vspace{{12pt}}
{{\fontsize{{16}}{{19}}\selectfont\bfseries 19th Km Stone, NH-09, Ghaziabad (U.P)\par}}
\end{{center}}
\restoregeometry
\clearpage
"""


def sig_block():
    rows = []
    for (l, r) in ((A.STUDENTS[0], A.STUDENTS[1]), (A.STUDENTS[2], A.STUDENTS[3])):
        rows.append(rf"""\noindent\begin{{tabular}}{{@{{}}p{{3.0in}}p{{2.6in}}@{{}}}}
\textit{{Signature:}} & \textit{{Signature:}}\\
\textit{{Name: {esc(l[0])}}} & \textit{{Name: {esc(r[0])}}}\\
\textit{{Roll number: {l[1]}}} & \textit{{Roll number: {r[1]}}}
\end{{tabular}}\par\vspace{{24pt}}""")
    return "\n".join(rows)


def front_head(text):
    lab = f"toc:{len(LABELS)}"
    LABELS.append(("front", text.title() if text != "LIST OF ABBREVIATIONS" else "List of Abbreviations", lab))
    return r"\fronthead{" + text + "}{" + lab + "}"


def front():
    studs = ", ".join(f"{esc(n)} ({r})" for n, r in A.STUDENTS[:-1]) + \
        f" and {esc(A.STUDENTS[-1][0])} ({A.STUDENTS[-1][1]})"
    t = esc(A.TITLE)
    parts = [r"\pagenumbering{roman}\setcounter{page}{1}\pagestyle{front}"]
    parts.append(front_head("CERTIFICATE") + rf"""
This is to certify that the Major Project Report entitled ``{t}'' submitted by {studs} in partial fulfilment of
the requirements for the award of the degree of Bachelor of Technology in Information Technology of Dr. A.P.J.
Abdul Kalam Technical University, Lucknow, is a record of the students' own work carried out under my
supervision during the academic session {A.SESSION}.

\vspace{{1.4in}}
\noindent\begin{{tabular}}{{@{{}}p{{2.9in}}@{{}}r@{{}}}}
\textbf{{{esc(A.GUIDE)}}} & \textbf{{{esc(A.HOD)}}}\\
Project Guide & Head of Department
\end{{tabular}}

\vspace{{0.9in}}
\noindent Date: \rule{{1in}}{{0.4pt}}\hspace{{0.6in}}Place: Ghaziabad
""")
    parts.append(front_head("DECLARATION") + rf"""
We hereby declare that the work presented in this Major Project Report entitled ``{t}'', submitted to the
Department of Information Technology, ABES Engineering College, Ghaziabad, is an authentic record of our own
work carried out under the guidance of {esc(A.GUIDE)}.

We further declare that this report has not been copied from any other source, and wherever the work or words
of others have been used, they have been properly cited and referenced. The plagiarism percentage of this
report is [\_\_]\%.

\vspace{{0.6in}}
{sig_block()}

\vspace{{0.3in}}
\noindent Date: \rule{{1in}}{{0.4pt}}\hspace{{0.6in}}Place: Ghaziabad
""")
    parts.append(front_head("ACKNOWLEDGEMENT") + rf"""
We express our sincere gratitude to our project guide, {esc(A.GUIDE)}, for the valuable guidance, constant
encouragement and support throughout the course of this project.

We are thankful to {esc(A.HOD)}, Head of the Department, and the faculty members of the department for providing
the facilities and a supportive environment. We also thank the Project Evaluation Panel for their constructive
feedback during the reviews.

Finally, we thank our parents and friends for their constant motivation and support.

\vspace{{0.6in}}
{sig_block()}
""")
    parts.append(front_head("ABSTRACT") + "\n" + inline(A.ABSTRACT) + "\n\n" +
                 r"\noindent\textbf{Keywords:} " + esc(", ".join(A.KEYWORDS)) + "\n")
    return parts


def toc_and_lists():
    """Grids identical to the template's; page numbers via \\pageref (needs two runs)."""
    rows = []
    for kind, text, lab in LABELS_TOC:
        cell = esc(text)
        if kind in ("front", "chapter", "back"):
            cell = r"\textbf{" + cell + "}"
        elif kind == "section":
            cell = r"\hspace*{0.3in}" + cell
        else:
            cell = r"\hspace*{0.6in}" + cell
        rows.append(cell + r" & \centering\arraybackslash \pageref{" + lab + r"} \\ \hline")
    toc = (r"\fronthead{TABLE OF CONTENTS}{toc:toc}" + "\n" + r"\begin{tocfont}\begin{longtable}{|p{4.63in}|p{0.86in}|}"
           + "\n\\hline\\rowcolor{hdr}\\textbf{Title} & \\centering\\arraybackslash\\textbf{Page No.} \\\\ \\hline\\endfirsthead\n"
           + "\\hline\\rowcolor{hdr}\\textbf{Title} & \\centering\\arraybackslash\\textbf{Page No.} \\\\ \\hline\\endhead\n"
           + "\n".join(rows) + "\n\\end{longtable}\\end{tocfont}")

    def lst(title, head, items, prefix, toclab):
        r = [(r"\centering\arraybackslash " + no + " & " + inline(cap) + r" & \centering\arraybackslash \pageref{"
              + prefix + lab + r"} \\ \hline") for no, cap, lab in items]
        return (r"\fronthead{" + title + "}{" + toclab + "}\n" + r"\begin{tablefont}\begin{longtable}{|p{0.86in}|p{3.70in}|p{0.86in}|}"
                + "\n\\hline\\rowcolor{hdr}" + " & ".join(r"\centering\arraybackslash\textbf{" + h + "}" for h in head)
                + " \\\\ \\hline\\endhead\n" + "\n".join(r) + "\n\\end{longtable}\\end{tablefont}")

    figs = [(no, cap, lab) for lab, no in NUM.fig.items() for (n2, cap) in NUM.fig_list if n2 == no]
    tabs = [(no, cap, lab) for lab, no in NUM.tab.items() for (n2, cap) in NUM.tab_list if n2 == no]
    lof = lst("LIST OF FIGURES", ["Figure No.", "Title of the Figure", "Page No."], figs, "fig:", "toc:lof")
    lot = lst("LIST OF TABLES", ["Table No.", "Title of the Table", "Page No."], tabs, "tab:", "toc:lot")
    loa_rows = "\n".join(esc(a) + " & " + esc(f) + r" \\ \hline" for a, f in A.ABBREVIATIONS)
    loa = (r"\fronthead{LIST OF ABBREVIATIONS}{toc:loa}" + "\n" + r"\begin{tablefont}\begin{longtable}{|p{1.6in}|p{3.89in}|}"
           + "\n\\hline\\rowcolor{hdr}\\centering\\arraybackslash\\textbf{Abbreviation} & "
           + "\\centering\\arraybackslash\\textbf{Full Form} \\\\ \\hline\\endhead\n" + loa_rows
           + "\n\\end{longtable}\\end{tablefont}")
    return toc, lof, lot, loa


# ----------------------------------------------------------------------------- back matter
def back():
    out = []
    lab = f"toc:{len(LABELS)}"
    LABELS.append(("back", "References", lab))
    out.append(heading1("REFERENCES", lab))
    out.append(r"\begin{refs}")
    out += [r"\item[{[" + str(i) + "]}] " + esc_url(ref) for i, (_, ref) in enumerate(NUM.ref_list, start=1)]
    out.append(r"\end{refs}")
    lab = f"toc:{len(LABELS)}"
    LABELS.append(("back", "Research Paper Details", lab))
    out.append(heading1("RESEARCH PAPER DETAILS", lab))
    out.append(r"\hsec{Paper Information}{rp:info}")
    out.append(table_tex(None, C.PAPER_ROWS, [2.6, 3.17], header=False, first_bold=True))
    for h, body in C.PAPER_SECTIONS:
        out.append(r"\hsec{" + esc(h) + "}{rp:" + h[0] + "}")
        out.append(esc(body))
    # appendix: its H1 goes into the TOC as back matter
    app = list(C.APPENDIX)
    lab = f"toc:{len(LABELS)}"
    LABELS.append(("back", "Appendix", lab))
    out.append(heading1("APPENDIX", lab))
    n_before = len(LABELS)
    out.append(render(app[1:]))
    del LABELS[n_before:]          # appendix sub-headings are not listed in the template TOC
    return "\n\n".join(out)


PREAMBLE = r"""\documentclass[12pt,a4paper]{report}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{newtxtext,newtxmath}
\renewcommand{\ttdefault}{pcr}
\usepackage[a4paper,left=1.5in,right=1in,top=1in,bottom=1in,headheight=14pt,headsep=12pt]{geometry}
\usepackage{setspace}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{array,longtable,colortbl}
\usepackage[table]{xcolor}
\usepackage{fancyhdr}
\usepackage{enumitem}
\usepackage{fancyvrb}
\usepackage{needspace}
\usepackage{ragged2e}
\usepackage[hidelinks]{hyperref}
\usepackage{xurl}
\definecolor{hdr}{HTML}{D9E2F3}
\definecolor{hdrgrey}{HTML}{595959}
\setstretch{1.42}% Word's 1.5 lines for 12pt Times (20.7pt)
\setlength{\parindent}{0pt}
\setlength{\parskip}{6pt}
\setlength{\JustifyingParindent}{0pt}\AtBeginDocument{\justifying}
\setlength{\emergencystretch}{2em}
\setlist[itemize]{label=\textbullet,leftmargin=0.5in,itemsep=1pt,topsep=2pt}
\setlength{\tabcolsep}{4pt}\setlength{\LTpre}{2pt}\setlength{\LTpost}{8pt}
\renewcommand{\arraystretch}{1.15}
\newenvironment{tablefont}{\par\singlespacing\fontsize{11}{13}\selectfont}{\par}
\newenvironment{tocfont}{\par\singlespacing\fontsize{12}{14}\selectfont}{\par}
\DefineVerbatimEnvironment{codeblock}{Verbatim}{fontsize=\fontsize{10}{11.5}\selectfont,xleftmargin=0.25in,baselinestretch=1}
\fancypagestyle{front}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}\fancyfoot[C]{\fontsize{11}{13}\selectfont\thepage}}
\fancypagestyle{main}{\fancyhf{}%
  \fancyhead[R]{\fontsize{9}{11}\selectfont\color{hdrgrey}HEADERTEXT}%
  \renewcommand{\headrulewidth}{0.4pt}\renewcommand{\headrule}{{\color{hdrgrey!60}\hrule width\headwidth height\headrulewidth}}%
  \fancyfoot[C]{\fontsize{11}{13}\selectfont\thepage}}
\newcommand{\chapterhead}[2]{\clearpage\phantomsection\label{#2}%
  \begin{center}\fontsize{16}{19}\selectfont\bfseries #1\end{center}\vspace{9pt}}
\newcommand{\fronthead}[2]{\clearpage\phantomsection\label{#2}%
  \begin{center}\fontsize{16}{19}\selectfont\bfseries #1\end{center}\vspace{9pt}}
\newcommand{\hsec}[2]{\Needspace{4\baselineskip}\vspace{6pt}\phantomsection\label{#2}%
  {\fontsize{14}{17}\selectfont\bfseries #1\par}\vspace{0pt}}
\newcommand{\hsub}[2]{\Needspace{3\baselineskip}\vspace{3pt}\phantomsection\label{#2}%
  {\fontsize{12}{15}\selectfont\bfseries #1\par}\vspace{-2pt}}
\newcommand{\figblock}[4]{\par\Needspace{6\baselineskip}\noindent\begin{minipage}{\linewidth}\centering
  \includegraphics[width=#2]{#1}\par\vspace{4pt}{\bfseries #3\par}\phantomsection\label{#4}\end{minipage}\par\vspace{6pt}}
\newcommand{\tabcap}[2]{\par\Needspace{6\baselineskip}\phantomsection\label{#2}{\centering\bfseries #1\par}\nopagebreak}
\newenvironment{refs}{\begin{list}{}{\leftmargin=0.45in\labelwidth=0.4in\labelsep=0.05in\itemsep=4pt\parsep=0pt}\justifying}{\end{list}}
\begin{document}
"""


def main():
    global LABELS_TOC
    os.makedirs(TEXDIR, exist_ok=True)
    if not os.path.exists(os.path.join(HERE, "out", "cover_logo.png")):
        raise SystemExit("run build_docx.py first (it extracts the cover logo)")
    fm = front()                                      # registers CERTIFICATE .. ABSTRACT labels
    # placeholder entries for the lists (registered now so the TOC order matches the template)
    LABELS.append(("front", "List of Figures", "toc:lof"))
    LABELS.append(("front", "List of Tables", "toc:lot"))
    LABELS.append(("front", "List of Abbreviations", "toc:loa"))
    body = render(CHAPTERS)
    bk = back()
    LABELS_TOC = list(LABELS)
    toc, lof, lot, loa = toc_and_lists()
    doc = (PREAMBLE.replace("HEADERTEXT", HEADER) + r"\pagenumbering{gobble}" + cover()
           + "\n\n".join(fm) + "\n\n" + toc + "\n\n" + lof + "\n\n" + lot + "\n\n" + loa + "\n\n"
           + r"\clearpage\pagenumbering{arabic}\setcounter{page}{1}\pagestyle{main}" + "\n\n" + body
           + "\n\n" + bk + "\n\n\\end{document}\n")
    bad = sorted({ch for ch in doc if ord(ch) > 127 and ch not in "“”‘’–—" and not ch.isalpha()})
    if bad:
        print("WARNING non-ASCII symbols left:", bad)
    open(TEX, "w", encoding="utf-8").write(doc)
    print("wrote", TEX)
    for _ in range(2):
        r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", os.path.basename(TEX)],
                           cwd=TEXDIR, capture_output=True, text=True, encoding="utf-8", errors="replace")
    log = r.stdout
    if r.returncode != 0:
        print(log[-3000:])
        raise SystemExit("pdflatex failed")
    m = re.search(r"Output written on .*\((\d+) pages", log)
    print("compiled:", m.group(0) if m else "?")
    print("overfull boxes:", log.count("Overfull \\hbox"))


LABELS_TOC = []

if __name__ == "__main__":
    main()
