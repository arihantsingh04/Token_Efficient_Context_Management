"""Word pass: lay out the draft, fill page numbers into the TOC / LoF / LoT grids, export PDF, report counts.

Run: python docs/report/finalize_docx.py
"""
import os
import re
import sys

import win32com.client as win32

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "out", "Project_Report_P16_draft.docx")
DST = os.path.join(HERE, "out", "Project_Report_P16.docx")
PDF = os.path.join(HERE, "out", "Project_Report_P16.pdf")

ADJ, PHYS = 1, 3  # wdActiveEndAdjustedPageNumber, wdActiveEndPageNumber
FRONT = ["CERTIFICATE", "DECLARATION", "ACKNOWLEDGEMENT", "ABSTRACT", "TABLE OF CONTENTS",
         "LIST OF FIGURES", "LIST OF TABLES", "LIST OF ABBREVIATIONS"]


def roman(n):
    out = ""
    for v, s in ((10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out += s
            n -= v
    return out


def clean(t):
    return t.replace("\r", "").replace("\x07", "").replace("\x0c", "").strip()


def scan(doc):
    """Return {key: (display_page, physical_page)} for headings and captions."""
    pages = {}
    for p in doc.Paragraphs:
        txt = clean(p.Range.Text)
        if not txt:
            continue
        style = str(p.Style.NameLocal) if p.Style is not None else ""
        is_head = style.startswith("Heading") or txt in FRONT
        cap = re.match(r"^(Figure|Table) ([0-9A-Z]+\.\d+):", txt)
        if not (is_head or cap):
            continue
        r = p.Range
        sec = r.Sections(1).Index
        adj = r.Information(ADJ)
        disp = roman(adj) if sec <= 2 else str(adj)
        key = f"{cap.group(1)} {cap.group(2)}" if cap else txt
        if key not in pages:
            pages[key] = (disp, r.Information(PHYS))
    return pages


def fill(doc, pages):
    toc, lof, lot = doc.Tables(2), doc.Tables(3), doc.Tables(4)
    missing = []
    for i in range(2, toc.Rows.Count + 1):
        title = clean(toc.Cell(i, 1).Range.Text)
        key = title.upper() if title.upper() in FRONT + ["REFERENCES", "RESEARCH PAPER DETAILS", "APPENDIX"] else title
        if key in pages:
            toc.Cell(i, 2).Range.Text = pages[key][0]
        else:
            missing.append(title)
    for tbl, kind in ((lof, "Figure"), (lot, "Table")):
        for i in range(2, tbl.Rows.Count + 1):
            no = clean(tbl.Cell(i, 1).Range.Text)
            key = f"{kind} {no}"
            if key in pages:
                tbl.Cell(i, 3).Range.Text = pages[key][0]
            else:
                missing.append(key)
    return missing


def main():
    word = win32.gencache.EnsureDispatch("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    doc = word.Documents.Open(SRC)
    try:
        for _ in range(2):  # second pass in case filled numbers shifted anything
            doc.Repaginate()
            pages = scan(doc)
            missing = fill(doc, pages)
        doc.Repaginate()
        doc.SaveAs2(DST, FileFormat=16)
        doc.ExportAsFixedFormat(PDF, 17)
        total = doc.ComputeStatistics(2)
        abs_p = pages["ABSTRACT"][1]
        ref_p = pages["REFERENCES"][1]
        app_p = pages["APPENDIX"][1]
        ch = {k: v for k, v in pages.items() if k.startswith("CHAPTER")}
        print("missing:", missing)
        print("total pages:", total)
        print("abstract phys", abs_p, "| references phys", ref_p, "| appendix phys", app_p)
        print("Abstract..Ch7 pages:", ref_p - abs_p)
        keys = sorted(ch, key=lambda k: ch[k][1])
        for a, b in zip(keys, keys[1:] + ["REFERENCES"]):
            print(f"  {a[:40]:40s} start {ch[a][0]:>3}  pages {pages[b][1] - ch[a][1]}")
    finally:
        doc.Close(False)
        word.Quit()


if __name__ == "__main__":
    sys.exit(main())
