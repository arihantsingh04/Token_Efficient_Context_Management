"""Figure / table / citation numbering shared by the .docx and LaTeX builders.

Figures and tables are numbered per chapter (Figure 4.2, Table 6.3) and per appendix letter in the
appendix (Table B.1, Figure C.1). Citations are numbered in order of first appearance (IEEE).
"""
import re

CITE = re.compile(r"\[@([^\]]+)\]")
XREF = re.compile(r"\{(fig|tab):([a-z0-9_]+)\}")


def _texts(blk):
    kind = blk[0]
    if kind in ("p", "note", "h1", "h2", "h3"):
        return [blk[1]]
    if kind in ("ul", "ol"):
        return list(blk[1])
    if kind == "fig":
        return [blk[2]]
    if kind == "table":
        out = [blk[1]] + list(blk[2])
        for row in blk[3]:
            out += [str(c) for c in row]
        return out
    return []


class Numbers:
    def __init__(self):
        self.fig, self.tab = {}, {}
        self.fig_list, self.tab_list = [], []
        self.cite_order = []
        self.ref_list = []

    def cite_nums(self, keys):
        return [self.cite_order.index(k) + 1 for k in keys]

    def resolve(self, text):
        """Replace [@a, @b] with [1], [2] and {fig:x} with Figure 4.1 (plain text)."""
        def cite(m):
            keys = [k.strip().lstrip("@") for k in m.group(1).split(",")]
            nums = sorted(self.cite_nums(keys))
            # compress runs: [3]-[5]
            parts, i = [], 0
            while i < len(nums):
                j = i
                while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
                    j += 1
                parts.append(f"[{nums[i]}]-[{nums[j]}]" if j - i >= 2 else ", ".join(f"[{n}]" for n in nums[i:j + 1]))
                i = j + 1
            return ", ".join(parts)

        def xref(m):
            kind, label = m.groups()
            return ("Figure " + self.fig[label]) if kind == "fig" else ("Table " + self.tab[label])

        return XREF.sub(xref, CITE.sub(cite, text))


def number_everything(chapters, appendix, references):
    n = Numbers()
    chap, appx, f_i, t_i = 0, None, 0, 0
    for blk in list(chapters) + list(appendix):
        kind = blk[0]
        if kind == "h1":
            m = re.match(r"CHAPTER (\d+)", blk[1])
            if m:
                chap, f_i, t_i = int(m.group(1)), 0, 0
        elif kind == "h2" and blk[1].startswith("Appendix "):
            appx, f_i, t_i = blk[1].split()[1].rstrip(":"), 0, 0
        prefix = appx if appx else str(chap)
        if kind == "fig":
            f_i += 1
            n.fig[blk[4]] = f"{prefix}.{f_i}"
            n.fig_list.append((f"{prefix}.{f_i}", blk[2]))
        elif kind == "table":
            t_i += 1
            n.tab[blk[5]] = f"{prefix}.{t_i}"
            n.tab_list.append((f"{prefix}.{t_i}", blk[1]))
        for txt in _texts(blk):
            for m in CITE.finditer(txt):
                for k in m.group(1).split(","):
                    k = k.strip().lstrip("@")
                    if k not in references:
                        raise KeyError(f"unknown citation {k}")
                    if k not in n.cite_order:
                        n.cite_order.append(k)
    unused = [k for k in references if k not in n.cite_order]
    if unused:
        print("WARNING uncited references (left out):", unused)
    n.ref_list = [(k, references[k]) for k in n.cite_order]
    return n
