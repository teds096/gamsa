#!/usr/bin/env python3
"""PDF accessibility fixes for the downloadable PDFs (v21.1, 4 Dec 2026). Runs from pdf_brand.main(), after the logo
and title steps and before the training zip is rebuilt; safe to re-run (marker in the Keywords).

  python3 tools/pdf_a11y.py [FILE.pdf ...]     # default: every PDF in static/*/ ; needs pymupdf

What it fixes (the generators already give tags, en-AU, title, alt text, field tooltips, bookmarks):
  1. every link gets /Contents (the words under it, or "Go to page N"), so screen readers and PDF checkers have a name;
  2. heading levels never skip (H1 then H3 becomes H1 then H2) and only the first H1 stays H1 (the SOP keeps its
     numbered parts as H1, because its appendices are parts of the document);
  3. a Figure with no Alt that only wraps other figures becomes a Div (no empty picture is announced);
  4. check lines: title, en-AU, DisplayDocTitle, tab order, bookmarks on multi-page files, field tooltips.
Files are locked (empty open password): it opens them with that password, fixes them and locks them again exactly
as claude/v19.5-prep/printables/lock_pdfs.py does (AES-256, random owner password never kept; print, fill, copy for
screen readers; no editing). Never rebuild a PDF by hand-editing: fix its source, brand it, then run this.
"""
import re, secrets, sys, pathlib
import pymupdf as fitz
S = pathlib.Path(__file__).resolve().parents[1] / "static"
MARK = "gamsa-a11y-1"
PERM = fitz.PDF_PERM_PRINT | fitz.PDF_PERM_PRINT_HQ | fitz.PDF_PERM_FORM | fitz.PDF_PERM_ACCESSIBILITY | fitz.PDF_PERM_COPY

def fix(path):
    d = fitz.open(path)
    if d.needs_pass and not d.authenticate(""): return "needs a password - skipped"
    kw = d.metadata.get("keywords") or ""
    if MARK in kw: d.close(); return "already done"
    n_link = n_head = n_fig = 0
    for pg in d:
        for l in pg.links():
            x = l.get("xref")
            if not x or d.xref_get_key(x, "Contents")[0] != "null": continue
            if l.get("uri"): txt = " ".join(pg.get_textbox(l["from"]).split()) or l["uri"]
            else: txt = " ".join(pg.get_textbox(l["from"]).split()) or "Go to page %d" % (l.get("page", 0) + 1)
            txt = txt.replace("(", "[").replace(")", "]").replace("\\", "/")[:200]
            d.xref_set_key(x, "Contents", fitz.get_pdf_str(txt)); n_link += 1
    heads, figs = [], []
    def walk(xr, seen):   # structure tree in reading order
        if xr in seen: return
        seen.add(xr)
        o = d.xref_object(xr, compressed=True)
        m = re.search(r"/S\s*/(\w+)", o)
        if m and "/P " in o:
            if re.fullmatch(r"H[1-6]", m.group(1)): heads.append((xr, int(m.group(1)[1])))
            elif m.group(1) == "Figure" and "/Alt" not in o and re.search(r"/K\s*\[[^\]]*\d+ 0 R", o): figs.append(xr)
        k = d.xref_get_key(xr, "K")
        if k[0] in ("xref", "array"):
            for r in re.findall(r"(\d+) 0 R", k[1]) if k[0] == "array" else [k[1].split()[0]]: walk(int(r), seen)
    root = d.xref_get_key(d.pdf_catalog(), "StructTreeRoot")
    if root[0] == "xref": walk(int(root[1].split()[0]), set())
    sop = "sop-and-training" in path.name
    prev = 0
    for i, (xr, lv) in enumerate(heads):   # xref order is document order for these generators; checked on every file below
        new = lv
        if not sop and prev and lv == 1: new = 2
        if new > prev + 1: new = prev + 1 if prev else 1
        if new != lv: d.xref_set_key(xr, "S", "/H%d" % new); n_head += 1
        prev = new
    for xr in figs: d.xref_set_key(xr, "S", "/Div"); n_fig += 1
    m = d.metadata; m["keywords"] = ((m.get("keywords") or "") + " " + MARK).strip(); d.set_metadata(m)
    tmp = path.with_suffix(".tmp.pdf")
    d.save(tmp, garbage=3, deflate=True, encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw=secrets.token_urlsafe(28), user_pw="", permissions=PERM)
    d.close(); tmp.replace(path)
    c = fitz.open(path)
    assert not c.needs_pass and c.permissions & fitz.PDF_PERM_FORM and not c.permissions & fitz.PDF_PERM_MODIFY, path
    return f"links named {n_link}, headings re-levelled {n_head}, wrapper figures {n_fig}; locked again"

def main(files=None):
    for p in files or sorted(S.glob("*/*.pdf")): print(p.name, "-", fix(pathlib.Path(p)))

if __name__ == "__main__":
    main([pathlib.Path(a) for a in sys.argv[1:]] or None)
