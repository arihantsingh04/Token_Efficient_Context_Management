"""Build the project report .docx on the official template.

Reads the two templates from the pr 5 folder, fills the front matter, prepends the outer cover page,
removes guidance boxes and template placeholders, and writes Chapters 1-7, References, Research Paper
Details and the Appendix from content_*.py. Page numbers in the TOC / list tables are filled afterwards
by finalize_docx.py (Word does the layout).

Run: python docs/report/build_docx.py
"""
import copy
import os
import re
import sys

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import content_a as A  # noqa: E402
import content_b as B  # noqa: E402
import content_c as C  # noqa: E402
from numbering import number_everything  # noqa: E402

TPL_DIR = r"C:\Users\ariha\Desktop\pr 5"
REPORT_TPL = os.path.join(TPL_DIR, "2 Project Report Format 7th Sem.docx")
COVER_TPL = os.path.join(TPL_DIR, "1 Outer Cover Page-IT.docx")
OUT = os.path.join(HERE, "out", "Project_Report_P16_draft.docx")

CHAPTERS = A.CH1 + A.CH2 + A.CH3 + B.CH4 + B.CH5 + C.CH6 + C.CH7
NUM = number_everything(CHAPTERS, C.APPENDIX, C.REFERENCES)

HEADER_FILL = "D9E2F3"   # template table header shading
TEXT_W = 5.77            # inches between the template's margins


# ----------------------------------------------------------------------------- inline text
TOKEN = re.compile(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*|\[@[^\]]+\]|\{(?:fig|tab):[a-z0-9_]+\}|\^\S+)")


def add_runs(par, text, size=None, bold=None, italic=None, font=None):
    """Write text into par, handling **bold**, *italic*, `code`, [@cite], {fig:x}, ^sup."""
    text = NUM.resolve(text)
    for part in TOKEN.split(text):
        if not part:
            continue
        b, it, f, sup = bold, italic, font, False
        if part.startswith("**") and part.endswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("`") and part.endswith("`"):
            part, f = part[1:-1], "Courier New"
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            part, it = part[1:-1], True
        elif part.startswith("^"):
            part, sup = part[1:], True
        r = par.add_run(part)
        if b is not None:
            r.bold = b
        if it is not None:
            r.italic = it
        if f:
            r.font.name = f
            r._element.rPr.rFonts.set(qn("w:hAnsi"), f)
            r.font.size = Pt(11 if size is None else max(size - 1, 9))
        elif size:
            r.font.size = Pt(size)
        if sup:
            r.font.superscript = True
    return par


def pformat(par, align=WD_ALIGN_PARAGRAPH.JUSTIFY, ls=1.5, sb=None, sa=6, keep_next=False):
    pf = par.paragraph_format
    par.alignment = align
    pf.line_spacing = ls
    if sb is not None:
        pf.space_before = Pt(sb)
    pf.space_after = Pt(sa)
    if keep_next:
        pf.keep_with_next = True
    return par


def set_numbering(par, num_id=2):
    pPr = par._p.get_or_add_pPr()
    numPr = OxmlElement("w:numPr")
    ilvl = OxmlElement("w:ilvl")
    ilvl.set(qn("w:val"), "0")
    nid = OxmlElement("w:numId")
    nid.set(qn("w:val"), str(num_id))
    numPr.append(ilvl)
    numPr.append(nid)
    pPr.insert(1, numPr)


# ----------------------------------------------------------------------------- tables
def _border_el(tag, sz=4):
    el = OxmlElement(f"w:{tag}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(sz))
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), "000000")
    return el


def style_table(tbl, widths, header=True):
    t = tbl._tbl
    tblPr = t.tblPr
    for old in tblPr.findall(qn("w:tblStyle")):
        tblPr.remove(old)
    w = OxmlElement("w:tblW")
    w.set(qn("w:w"), str(int(sum(widths) * 1440)))
    w.set(qn("w:type"), "dxa")
    tblPr.append(w)
    borders = OxmlElement("w:tblBorders")
    for tag in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(_border_el(tag))
    tblPr.append(borders)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    grid = t.tblGrid
    for gc, wd in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(wd * 1440)))
    for ri, row in enumerate(tbl.rows):
        if ri == 0 and header:
            trPr = row._tr.get_or_add_trPr()
            th = OxmlElement("w:tblHeader")
            trPr.append(th)
        for ci, cell in enumerate(row.cells):
            cell.width = Inches(widths[ci])
            tcPr = cell._tc.get_or_add_tcPr()
            mar = OxmlElement("w:tcMar")
            for side, val in (("top", 60), ("left", 100), ("bottom", 60), ("right", 100)):
                m = OxmlElement(f"w:{side}")
                m.set(qn("w:w"), str(val))
                m.set(qn("w:type"), "dxa")
                mar.append(m)
            tcPr.append(mar)
            va = OxmlElement("w:vAlign")
            va.set(qn("w:val"), "center")
            tcPr.append(va)
            if ri == 0 and header:
                shd = OxmlElement("w:shd")
                shd.set(qn("w:val"), "clear")
                shd.set(qn("w:color"), "auto")
                shd.set(qn("w:fill"), HEADER_FILL)
                tcPr.append(shd)


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def fill_cell(cell, text, bold=False, align=None, size=11):
    par = cell.paragraphs[0]
    for r in list(par.runs):
        r._r.getparent().remove(r._r)
    add_runs(par, str(text), size=size, bold=bold if bold else None)
    pf = par.paragraph_format
    pf.line_spacing = 1.0
    pf.space_after = Pt(0)
    pf.space_before = Pt(0)
    if align is not None:
        par.alignment = align


def is_short(s):
    s = str(s)
    return len(s) <= 14 and bool(re.match(r"^[\s\d.,%+\-<>/()*a-zA-Z]*$", s)) and any(ch.isdigit() for ch in s)


def center_columns(rows):
    """Columns whose every cell is short (Yes/No, numbers, ids) are centred."""
    n = len(rows[0]) if rows else 0
    return {ci for ci in range(n) if all(len(str(r[ci])) <= 12 or is_short(r[ci]) for r in rows)}


def fit(widths):
    f = min(1.0, TEXT_W / sum(widths))
    return [w * f for w in widths]


def add_table(doc, head, rows, widths, center_cols=None):
    widths = fit(widths)
    center_cols = center_columns(rows) if center_cols is None else center_cols
    tbl = doc.add_table(rows=len(rows) + 1, cols=len(head))
    style_table(tbl, widths)
    for ci, h in enumerate(head):
        fill_cell(tbl.cell(0, ci), h, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    for ri, row in enumerate(rows, start=1):
        for ci, val in enumerate(row):
            center = ci in center_cols
            fill_cell(tbl.cell(ri, ci), val, align=WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT)
    return tbl


def caption(doc, text, keep_next=False):
    par = doc.add_paragraph()
    pformat(par, align=WD_ALIGN_PARAGRAPH.CENTER, ls=1.5, sb=4, sa=6, keep_next=keep_next)
    add_runs(par, text, bold=True)
    return par


_XSL = None


def omml(tex):
    """LaTeX -> MathML -> native Word equation (Office's own MML2OMML stylesheet)."""
    global _XSL
    import latex2mathml.converter
    from lxml import etree
    if _XSL is None:
        _XSL = etree.XSLT(etree.parse(r"C:/Program Files/Microsoft Office/root/Office16/MML2OMML.XSL"))
    tex = tex.replace("\\bigl(", "\\left(").replace("\\bigr)", "\\right)")
    tex = tex.replace(r"\widehat{\mathrm{BM25}}", r"\mathrm{BM25}_{\mathrm{norm}}")
    # latex2mathml drops spacing commands: use placeholder words, swapped for real spaces below
    tex = tex.replace(r"\text{s.t.}", r"\mathrm{QST}")
    tex = tex.replace(r"\qquad", r"\mathrm{QQ}").replace(r"\quad", r"\mathrm{QQ}").replace("\\ ", r"\mathrm{QQ}")
    om = _XSL(etree.fromstring(latex2mathml.converter.convert(tex))).getroot()
    om = docx.oxml.parse_xml(etree.tostring(om))
    for t in om.iter("{http://schemas.openxmlformats.org/officeDocument/2006/math}t"):
        if t.text in ("QQ", "QST"):
            t.text = " " if t.text == "QQ" else "subject to"
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    return om


# ----------------------------------------------------------------------------- blocks
def render(doc, blocks):
    for blk in blocks:
        kind = blk[0]
        if kind == "h1":
            par = doc.add_paragraph(style="Heading 1")
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            par.paragraph_format.page_break_before = True
            par.add_run(blk[1])
        elif kind == "h2":
            par = doc.add_paragraph(style="Heading 2")
            par.add_run(blk[1])
        elif kind == "h3":
            par = doc.add_paragraph(style="Heading 3")
            par.add_run(blk[1])
        elif kind == "p":
            add_runs(pformat(doc.add_paragraph()), blk[1])
        elif kind == "note":
            par = pformat(doc.add_paragraph())
            add_runs(par, blk[1], size=10, italic=True)
        elif kind in ("ul", "ol"):
            for item in blk[1]:
                par = doc.add_paragraph(style="List Paragraph")
                pformat(par, ls=1.5, sa=3)
                set_numbering(par)
                add_runs(par, item)
        elif kind == "fig":
            _, path, cap, width, label = blk
            par = doc.add_paragraph()
            pformat(par, align=WD_ALIGN_PARAGRAPH.CENTER, ls=1.0, sb=6, sa=2, keep_next=True)
            par.add_run().add_picture(os.path.join(HERE, path), width=Inches(min(width, TEXT_W)))
            caption(doc, f"Figure {NUM.fig[label]}: {cap}")
        elif kind == "table":
            _, cap, head, rows, widths, label = blk
            caption(doc, f"Table {NUM.tab[label]}: {cap}", keep_next=True)
            add_table(doc, head, rows, widths)
            spacer = doc.add_paragraph()
            pformat(spacer, ls=1.0, sa=2)
        elif kind == "code":
            for i, line in enumerate(blk[1].split("\n")):
                par = doc.add_paragraph()
                pf = par.paragraph_format
                par.alignment = WD_ALIGN_PARAGRAPH.LEFT
                pf.line_spacing = 1.0
                pf.space_after = Pt(0)
                pf.space_before = Pt(6 if i == 0 else 0)
                pf.left_indent = Inches(0.3)
                r = par.add_run(line if line else " ")
                r.font.name = "Courier New"
                r._element.rPr.rFonts.set(qn("w:hAnsi"), "Courier New")
                r.font.size = Pt(10)
            pformat(doc.add_paragraph(), ls=1.0, sa=2)
        elif kind == "eq":
            _, text, num, _tex = blk
            par = doc.add_paragraph()
            pf = par.paragraph_format
            pf.line_spacing = 1.5
            pf.space_before = Pt(4)
            pf.space_after = Pt(6)
            pf.tab_stops.add_tab_stop(Inches(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
            pf.tab_stops.add_tab_stop(Inches(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
            par.add_run("\t")
            par._p.append(omml(_tex))
            par.add_run(f"\t({num})")
        elif kind == "gantt":
            tbl = doc.add_table(rows=len(C.GANTT) + 1, cols=len(C.GANTT_HEAD))
            widths = [1.75] + [0.67] * 6
            style_table(tbl, widths)
            for ci, h in enumerate(C.GANTT_HEAD):
                fill_cell(tbl.cell(0, ci), h, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
            for ri, (act, marks) in enumerate(C.GANTT, start=1):
                fill_cell(tbl.cell(ri, 0), act)
                for ci, m in enumerate(marks, start=1):
                    fill_cell(tbl.cell(ri, ci), "")
                    if m:
                        shade(tbl.cell(ri, ci), "808080")
        else:
            raise ValueError(kind)


# ----------------------------------------------------------------------------- front matter
def para_by_text(doc, needle):
    for p in doc.paragraphs:
        if needle in p.text:
            return p
    raise KeyError(needle)


def set_text(par, text, keep_first_run=True):
    runs = par.runs
    for r in runs[1:]:
        r._r.getparent().remove(r._r)
    if runs:
        runs[0].text = text
    else:
        par.add_run(text)


def remove(el):
    el.getparent().remove(el)


def signature_lines(doc, first_needle, students):
    """Rewrite the template's 2x2 signature blocks with names and roll numbers, tab-aligned."""
    labels = ["Signature:", "Name:", "Roll number:"]
    pars = doc.paragraphs
    start = next(i for i, p in enumerate(pars) if p.text.startswith("Signature:") and i > first_needle)
    blocks = [start, next(i for i in range(start + 3, len(pars)) if pars[i].text.startswith("Signature:"))]
    pairs = [(students[0], students[1]), (students[2], students[3])]
    for bi, (left, right) in zip(blocks, pairs):
        for k, label in enumerate(labels):
            par = pars[bi + k]
            par.paragraph_format.tab_stops.add_tab_stop(Inches(3.3), WD_TAB_ALIGNMENT.LEFT)
            if k == 0:
                txt = f"{label}\t{label}"
            elif k == 1:
                txt = f"{label} {left[0]}\t{label} {right[0]}"
            else:
                txt = f"{label} {left[1]}\t{label} {right[1]}"
            set_text(par, txt)
            par.runs[0].italic = True
    return blocks[-1] + 3


def fill_front(doc):
    title = A.TITLE
    p = para_by_text(doc, "This is to certify")
    t = p.text.replace("[Project Title]", title)
    t = re.sub(r"submitted by .*? in partial", "submitted by " + ", ".join(
        f"{n} ({r})" for n, r in A.STUDENTS[:-1]) + f" and {A.STUDENTS[-1][0]} ({A.STUDENTS[-1][1]}) in partial", t)
    set_text(p, t)
    sig = doc.tables[0]
    for cell in sig.rows[0].cells:
        for par in cell.paragraphs:
            for r in par.runs:
                r.text = r.text.replace("[Guide Name]", A.GUIDE).replace("[HOD Name]", A.HOD)
    p = para_by_text(doc, "We hereby declare")
    set_text(p, p.text.replace("[Project Title]", title).replace("[Guide Name]", A.GUIDE))
    idx = next(i for i, q in enumerate(doc.paragraphs) if q.text.startswith("We further declare"))
    after = signature_lines(doc, idx, A.STUDENTS)
    p = para_by_text(doc, "We express our sincere gratitude")
    set_text(p, p.text.replace("[Guide Name]", A.GUIDE))
    p = para_by_text(doc, "We are thankful to Dr. [HOD Name]")
    set_text(p, p.text.replace("Dr. [HOD Name]", A.HOD))
    idx = next(i for i, q in enumerate(doc.paragraphs) if q.text.startswith("Finally, we thank"))
    signature_lines(doc, idx, A.STUDENTS)
    # abstract and keywords
    p = para_by_text(doc, "[Write abstract here.]")
    set_text(p, A.ABSTRACT)
    p = para_by_text(doc, "Keywords:")
    p.runs[1].text = ", ".join(A.KEYWORDS)
    # guidance boxes in the front matter
    for q in list(doc.paragraphs):
        if q.text.startswith("Guidance (delete before submission)"):
            remove(q._p)


def rebuild_lists(doc):
    """TOC grid, list of figures, list of tables, abbreviations (page numbers filled later)."""
    body = doc.element.body
    toc_head = para_by_text(doc, "TABLE OF CONTENTS")
    lof_head = para_by_text(doc, "LIST OF FIGURES")
    # drop the template's TOC material between the TOC heading and LIST OF FIGURES
    el = toc_head._p.getnext()
    while el is not None and el is not lof_head._p:
        nxt = el.getnext()
        remove(el)
        el = nxt
    # new TOC grid, styled like the template's bordered grid
    entries = toc_entries()
    tbl = doc.add_table(rows=len(entries) + 1, cols=2)
    style_table(tbl, [4.77, 1.0])
    fill_cell(tbl.cell(0, 0), "Title", bold=True, size=12)
    fill_cell(tbl.cell(0, 1), "Page No.", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    for ri, (kind, text, _key) in enumerate(entries, start=1):
        bold = kind in ("front", "chapter", "back")
        indent = {"section": 0.3, "sub": 0.6}.get(kind, 0)
        fill_cell(tbl.cell(ri, 0), text, bold=bold, size=12)
        if indent:
            tbl.cell(ri, 0).paragraphs[0].paragraph_format.left_indent = Inches(indent)
        fill_cell(tbl.cell(ri, 1), "", size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    toc_head._p.addnext(tbl._tbl)
    # list of figures / tables: reuse the template tables (header style kept), resize rows
    for head_text, items in (("LIST OF FIGURES", NUM.fig_list), ("LIST OF TABLES", NUM.tab_list)):
        head = para_by_text(doc, head_text)
        t_el = head._p.getnext()
        while t_el.tag != qn("w:tbl"):
            t_el = t_el.getnext()
        tbl = docx.table.Table(t_el, doc._body)
        proto = copy.deepcopy(tbl.rows[1]._tr)
        for r in list(tbl.rows)[1:]:
            remove(r._tr)
        for no, cap in items:
            tr = copy.deepcopy(proto)
            tbl._tbl.append(tr)
            row = tbl.rows[-1]
            fill_cell(row.cells[0], no, align=WD_ALIGN_PARAGRAPH.CENTER)
            fill_cell(row.cells[1], cap)
            fill_cell(row.cells[2], "", align=WD_ALIGN_PARAGRAPH.CENTER)
    head = para_by_text(doc, "LIST OF ABBREVIATIONS")
    t_el = head._p.getnext()
    tbl = docx.table.Table(t_el, doc._body)
    proto = copy.deepcopy(tbl.rows[1]._tr)
    for r in list(tbl.rows)[1:]:
        remove(r._tr)
    for ab, full in A.ABBREVIATIONS:
        tbl._tbl.append(copy.deepcopy(proto))
        row = tbl.rows[-1]
        fill_cell(row.cells[0], ab)
        fill_cell(row.cells[1], full)


def toc_entries():
    out = [("front", "Certificate", "CERTIFICATE"), ("front", "Declaration", "DECLARATION"),
           ("front", "Acknowledgement", "ACKNOWLEDGEMENT"), ("front", "Abstract", "ABSTRACT"),
           ("front", "List of Figures", "LIST OF FIGURES"), ("front", "List of Tables", "LIST OF TABLES"),
           ("front", "List of Abbreviations", "LIST OF ABBREVIATIONS")]
    for blk in CHAPTERS:
        if blk[0] == "h1":
            out.append(("chapter", blk[1], blk[1]))
        elif blk[0] == "h2":
            out.append(("section", blk[1], blk[1]))
        elif blk[0] == "h3":
            out.append(("sub", blk[1], blk[1]))
    out += [("back", "References", "REFERENCES"), ("back", "Research Paper Details", "RESEARCH PAPER DETAILS"),
            ("back", "Appendix", "APPENDIX")]
    return out


# ----------------------------------------------------------------------------- back matter
def render_back(doc):
    par = doc.add_paragraph(style="Heading 1")
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.page_break_before = True
    par.add_run("REFERENCES")
    for i, (key, ref) in enumerate(NUM.ref_list, start=1):
        p = doc.add_paragraph()
        pformat(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, ls=1.5, sa=6)
        p.paragraph_format.left_indent = Inches(0.45)
        p.paragraph_format.first_line_indent = Inches(-0.45)
        p.add_run(f"[{i}]\t{ref}")
        p.paragraph_format.tab_stops.add_tab_stop(Inches(0.45))
    par = doc.add_paragraph(style="Heading 1")
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.page_break_before = True
    par.add_run("RESEARCH PAPER DETAILS")
    doc.add_paragraph(style="Heading 2").add_run("Paper Information")
    tbl = doc.add_table(rows=len(C.PAPER_ROWS), cols=2)
    style_table(tbl, [2.6, 3.17], header=False)
    for ri, (k, v) in enumerate(C.PAPER_ROWS):
        fill_cell(tbl.cell(ri, 0), k, bold=True)
        fill_cell(tbl.cell(ri, 1), v)
    for head, body in C.PAPER_SECTIONS:
        doc.add_paragraph(style="Heading 2").add_run(head)
        pformat(doc.add_paragraph(), sa=6).add_run(body)
    render(doc, C.APPENDIX)


# ----------------------------------------------------------------------------- cover page
def prepend_cover(doc):
    cover = docx.Document(COVER_TPL)
    body = doc.element.body
    first = body[0]
    # the cover logo is an embedded OLE (Paintbrush) object; re-insert its preview image as a plain picture
    logo = None
    for rel in cover.part.rels.values():
        if rel.reltype.endswith("/image"):
            logo = os.path.join(HERE, "out", "cover_logo" + os.path.splitext(rel.target_ref)[1])
            open(logo, "wb").write(rel.target_part.blob)
    fills = {"[PROJECT TITLE]": A.TITLE, "Session-2026-27": "Session-2026-27"}
    students = [f"{n} ({r})" for n, r in A.STUDENTS]
    s_i = 0
    for p_el in [c for c in cover.element.body if c.tag == qn("w:p")]:
        new = copy.deepcopy(p_el)
        par = docx.text.paragraph.Paragraph(new, doc._body)
        objs = list(new.iter(qn("w:object")))
        if objs:
            for o in objs:
                run = o.getparent()
                run.getparent().remove(run)
            par.add_run().add_picture(logo, width=Pt(66.35), height=Pt(86.4))
        txt = par.text.strip()
        if txt in fills:
            set_text(par, fills[txt])
        elif re.match(r"Student\s*\d", txt):
            set_text(par, students[s_i])
            s_i += 1
        elif txt == "Dr./Mr./Ms. Supervisor Name":
            set_text(par, A.GUIDE)
        elif txt == "Designation":
            set_text(par, A.GUIDE_DESIG)
        first.addprevious(new)
        last = new
    # the last cover paragraph carries the cover's own page setup (no header / footer, no page number)
    sect = copy.deepcopy(cover.element.body.sectPr)
    for ref in sect.findall(qn("w:headerReference")) + sect.findall(qn("w:footerReference")):
        sect.remove(ref)
    last.get_or_add_pPr().append(sect)


# ----------------------------------------------------------------------------- schema order
ORDER = {
    "tblPr": ["tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
              "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar", "tblLook"],
    "tcPr": ["cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap", "tcMar",
             "textDirection", "tcFitText", "vAlign", "hideMark"],
    "trPr": ["cnfStyle", "divId", "gridBefore", "gridAfter", "wBefore", "wAfter", "cantSplit", "trHeight",
             "tblHeader", "tblCellSpacing", "jc", "hidden"],
    "pPr": ["pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
            "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
            "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd", "snapToGrid",
            "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc", "textDirection",
            "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr", "sectPr", "pPrChange"],
}


def normalize(doc):
    """Sort property children into schema order and drop duplicates (Word refuses out-of-order XML)."""
    for tag, order in ORDER.items():
        rank = {name: i for i, name in enumerate(order)}
        for el in doc.element.body.iter(qn(f"w:{tag}")):
            kids = list(el)
            seen, keep = set(), []
            for k in reversed(kids):          # last one written wins
                name = k.tag.split("}")[1]
                if name in seen:
                    continue
                seen.add(name)
                keep.append(k)
            keep.reverse()
            for k in kids:
                el.remove(k)
            for k in sorted(keep, key=lambda k: rank.get(k.tag.split("}")[1], 99)):
                el.append(k)


# ----------------------------------------------------------------------------- main
def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc = docx.Document(REPORT_TPL)
    fill_front(doc)
    rebuild_lists(doc)
    # remove the template body from Chapter 1 to the end (keep the section break before it)
    body = doc.element.body
    ch1 = para_by_text(doc, "CHAPTER 1: INTRODUCTION")._p
    el = ch1
    while el is not None and el.tag != qn("w:sectPr"):
        nxt = el.getnext()
        remove(el)
        el = nxt
    render(doc, CHAPTERS)
    render_back(doc)
    prepend_cover(doc)
    normalize(doc)
    doc.save(OUT)
    print("wrote", OUT, "| figures", len(NUM.fig_list), "| tables", len(NUM.tab_list), "| refs", len(NUM.ref_list))


if __name__ == "__main__":
    main()
