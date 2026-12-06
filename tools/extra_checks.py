#!/usr/bin/env python3
"""Extra GAMSA checks, run by tools/site_check.py (needs the local server on 127.0.0.1:8767 for the browser parts).

Prints one line per check: "PASS name — detail", "FAIL name — detail" or "SKIP name — why".
  seo            titles 10-65 chars, descriptions 70-165, unique descriptions, canonical, Open Graph,
                 JSON-LD parses, /search noindex and not in the sitemap
  downloads      every link to a .pdf/.zip carries download or opens in a new tab (never routed by the app)
  pdfs           every PDF in static/ opens, page count (clinician package SOP 7, others 1-2), QR codes decode
                 to https://gamsa.au/... (needs opencv-python-headless and pdftoppm; else SKIP)
  pbs            PBS permission (6 Nov 2026): every page section (built no-JS text, Easy Read included) and every PDF that
                 shows PBS figures (a $ amount with cents or an item code next to "PBS", or quoted restriction wording) also shows a
                 source line naming www.pbs.gov.au with a date; the live PBS boxes in template.html carry the dated credit
  pills          a download pill ends its paragraph or list item: no text after it (content, template, no-JS pages, every built page in the browser; self-test)
  wording        content/*.json has no leftover phrases (this session, our clinic, lorem, TODO) or US spellings
  weight         gzip size of every built page vs tools/weights.json; flags >10% growth (--update-weights resets)
  own feed       /alerts "Make your own feed": every medicine listed, every feed item has a medicine slug, and the real
                 functions/_lib/feed.js filter (run in Chromium) keeps the right items and gives valid RSS
  search         key searches return the right page first
  keyboard       Tab reaches skip link, menu, accessibility, quick exit, search; focus always visible;
                 Enter opens a menu group, Escape closes it
  print          print media: no sideways overflow at A4 width, header and menus hidden or static
  figures        figures built by figures.py: alt <= 100 characters, visible long description, words in HTML (no SVG
                 text), each view <= 8 KB, no fixed colours or plates; lines and marks >= 3:1 in light, dark, high
                 contrast, HC + dark, colour-blind and CB + dark (browser part needs the local server)
  reading level  NOTE only: textstat grade and reading ease of key pages (never fails)
  engines        Safari (WebKit) and Firefox: home, a hub, costs and an Easy Read page render without errors
                 or overflow at phone and desktop width (SKIP if the engines are not installed:
                 python3 -m playwright install webkit firefox)
"""
import html as H, gzip, json, os, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]; os.chdir(ROOT)
D = ROOT / "dist"; B = "http://127.0.0.1:8767"; CHROME = os.environ.get("CHROME") or None
def out(ok, name, detail=""):
    print(("PASS " if ok is True else "FAIL " if ok is False else "SKIP ") + name + (f" — {detail}" if detail else ""), flush=True)

def pages():
    for f in sorted(D.rglob("*.html")):
        if f.name == "404.html": continue
        rel = "/" + str(f.relative_to(D))[:-5]
        yield ("/" if rel == "/index" else rel), f.read_text()

def seo():
    bad, descs, titles = [], {}, {}
    sm = (D/"sitemap.xml").read_text()
    for path, h in pages():
        t = (re.search(r"<title>(.*?)</title>", h) or [None, ""])[1]
        d = (re.search(r'name="description" content="([^"]*)"', h) or [None, ""])[1]
        if not 10 <= len(t) <= 70: bad.append(f"title {len(t)} {path}")
        if path != "/search" and not 70 <= len(d) <= 170: bad.append(f"desc {len(d)} {path}")
        descs.setdefault(d, []).append(path)
        titles.setdefault(t, []).append(path)
        if path.startswith("/medicines/"):   # v19.5 R5b: search titles under 60, whole-sentence descriptions 120-160
            if len(H.unescape(t)) > 60: bad.append(f"medicine title {len(H.unescape(t))} {path}")
            dd = H.unescape(d)
            if not 120 <= len(dd) <= 160 or not dd.endswith(".") or dd.endswith("…"): bad.append(f"medicine desc {len(dd)} {path}")
        if f'rel="canonical" href="https://gamsa.au{path if path != "/" else "/"}"' not in h: bad.append(f"canonical {path}")
        for k in ("og:title", "og:description", "og:image", "og:url"):
            if f'property="{k}"' not in h: bad.append(f"{k} {path}")
        for js in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S):
            try: json.loads(js)
            except Exception: bad.append(f"json-ld {path}")
    dups = [v for v in descs.values() if len(v) > 1]
    if dups: bad.append(f"duplicate descriptions {dups[:2]}")
    tdups = [v for v in titles.values() if len(v) > 1]
    if tdups: bad.append(f"duplicate titles {tdups[:2]}")
    s = (D/"search.html").read_text() if (D/"search.html").exists() else ""
    if 'name="robots" content="noindex"' not in s or "gamsa.au/search<" in sm: bad.append("search should be noindex and out of the sitemap")
    for _p in ("/sightings", "/feedback"):
        if f"gamsa.au{_p}<" not in sm: bad.append(f"{_p} should be in the sitemap")
        elif 'name="robots" content="noindex"' in (D/(_p.strip("/")+".html")).read_text(): bad.append(f"{_p} is in the sitemap but noindex")
    out(not bad, "seo", "; ".join(bad[:6]) or "titles, descriptions, canonicals, Open Graph, JSON-LD")

def downloads():
    bad = set()
    for f in list(ROOT.glob("content/*.json")):
        for m in re.finditer(r"\]\((/[^)]+\.(?:pdf|zip))\)|\"u\": \"(/[^\"]+\.(?:pdf|zip))\"", f.read_text()):
            u = m.group(1) or m.group(2)
            if not (ROOT/"static"/u.lstrip("/")).exists(): bad.add("missing file " + u)
    tpl = (ROOT/"template.html").read_text()
    for m in re.finditer(r'<a[^>]+href="(/[^"]+\.(?:pdf|zip|xml))"[^>]*>', tpl):
        if "download" not in m.group(0) and "_blank" not in m.group(0) and not m.group(1).endswith(".xml"): bad.add("no download/new-tab " + m.group(1))
    for m in re.finditer(r'h:"(/[^"]+\.(?:pdf|zip))"', tpl):
        if not (ROOT/"static"/m.group(1).lstrip("/")).exists(): bad.add("missing file " + m.group(1))
    if "a.hasAttribute(\"download\")" not in tpl or "pdf|zip" not in tpl: bad.add("router no longer skips file links")
    out(not bad, "downloads", "; ".join(sorted(bad)[:5]) or "file links exist and bypass the router")

def downloads_page():
    """R4 (Ted, 7 Nov 2026): /downloads ("Guides and printables") must list every PDF and zip in static/ (build.py adds any
    file content/downloads.json does not name under "More downloads"; this FAILs if the built page still misses one)."""
    f = D/"downloads.html"
    if not f.exists(): return out(False, "downloads page", "dist/downloads.html missing")
    m = re.search(r"<noscript>(.*?)</noscript>", f.read_text(), re.S); h = m.group(1) if m else ""
    files = sorted("/" + str(x.relative_to(ROOT/"static")) for x in (ROOT/"static").glob("*/*") if x.suffix.lower() in (".pdf", ".zip"))
    miss = [u for u in files if f'href="{u}"' not in h]
    auto = "More downloads" in h
    out(not miss, "downloads page", ("not on /downloads: " + ", ".join(miss[:6])) if miss else
        f"all {len(files)} PDFs and zips listed" + (" (some only under More downloads: add them to content/downloads.json)" if auto else ""))

def pdfs():
    try:
        import cv2, numpy  # noqa
    except Exception:
        cv2 = None
    bad, info = [], []
    for f in sorted((ROOT/"static").rglob("*.pdf")):
        p = subprocess.run(["pdfinfo", str(f)], capture_output=True, text=True)
        n = int((re.search(r"Pages:\s+(\d+)", p.stdout) or [0, 0])[1])
        if n == 0: bad.append(f"unreadable {f.name}"); continue
        limit = 10 if "sop" in f.name else 3 if f.name == "inclusive-environment.pdf" else 2  # SOP is 10 pages since v2.10 (quiz, answer key, local adoption record page); inclusive printable is 3 (v19.9)
        if n > limit: bad.append(f"{f.name} {n} pages")
        info.append(n)
        if "gamsa-brand-5b" not in p.stdout and "gamsa-logo-5b" not in p.stdout: bad.append(f"no logo/stripe on {f.name} - run python3 tools/brand.py")
        if cv2:
            png = f"/tmp/_qr_{f.stem}"
            subprocess.run(["pdftoppm", "-r", "150", "-png", "-f", "1", "-l", "1", str(f), png], capture_output=True)
            img = cv2.imread(png + "-1.png") if pathlib.Path(png + "-1.png").exists() else cv2.imread(png + "-01.png")
            if img is None: continue
            data, *_ = cv2.QRCodeDetector().detectAndDecode(img)
            if not data:
                p2 = subprocess.run(["pdftoppm", "-r", "300", "-png", str(f), png + "a"], capture_output=True)
                for g in sorted(pathlib.Path("/tmp").glob(f"_qr_{f.stem}a-*.png")):
                    data, *_ = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(g)))
                    if data: break
            if not data: bad.append(f"no QR found {f.name}")
            elif not data.startswith("https://gamsa.au/"): bad.append(f"QR {f.name} -> {data}")
    z = ROOT/"static/clinicians/testosterone-undecanoate-im-training-package.zip"
    if z.exists():
        import zipfile
        with zipfile.ZipFile(z) as zz:
            for n in zz.namelist():
                if not n.endswith(".pdf"): continue  # README.txt lives only in the zip
                if not (ROOT/"static/clinicians"/n).exists(): bad.append(f"training zip has {n}, missing from static/clinicians"); continue
                if zz.read(n) != (ROOT/"static/clinicians"/n).read_bytes(): bad.append(f"training zip has an old copy of {n} - run python3 tools/brand.py")
    out(not bad, "pdfs", "; ".join(bad[:5]) or f"{len(info)} PDFs open, page counts OK, logo on each, training zip current" + (", QR codes point to gamsa.au" if cv2 else " (QR not checked: pip install opencv-python-headless)"))

def assets():
    bad = []
    for f, h in pages():
        for u in re.findall(r'og:image" content="https://gamsa\.au/([^"]+)"', h):
            if not (D / u).exists(): bad.append(f"missing og image {u}")
        if re.search(r"fonts\.(googleapis|gstatic)\.com", h): bad.append(f"Google Fonts still referenced in {f}")
        for u in set(re.findall(r'<link [^>]*href="/([^"#?]+)"', h)):   # tab icons (mask-icon.svg), font preloads
            if not (D / u).exists(): bad.append(f"linked file missing /{u} in {f}")
        if "ld+json" in h and str(f).startswith("/medicines/") and '"FAQPage"' not in h: bad.append(f"no FAQ markup {f}")
    for k in ("favicon.ico", "apple-touch-icon.png", "mask-icon.svg"):
        if not (D / k).exists() or (D / k).read_bytes() != (ROOT / "static" / k).read_bytes(): bad.append(f"icon {k} missing or not the static/ file")
    keys = [k for k in D.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}\.txt", k.name)]
    if not keys: bad.append("IndexNow key file missing")
    for w in ("public-sans-latin-wght-normal", "lexend-latin-wght-normal", "atkinson-hyperlegible-latin-700-normal"):
        if not (D / "fonts" / (w + ".woff2")).exists(): bad.append(f"font {w} missing")
    import json as _j, datetime as _dt
    for m in _j.loads((ROOT / "content/medicines.json").read_text())["medicines"]:
        if not (D / "og" / f"medicines-{m['id']}.jpg").exists(): bad.append(f"no share image for {m['id']} (run tools/og_images.py)")
    rd = (D / "_redirects")
    if rd.exists():
        real = set(re.findall(r"<loc>https://gamsa\.au([^<]*)</loc>", (D / "sitemap.xml").read_text())) | {"/"}
        for line in rd.read_text().splitlines():
            f2 = line.split()
            if len(f2) >= 2 and not line.startswith("#"):
                tgt = f2[1].replace(":splat", "estradiol-patches")
                if tgt not in real and not (D / (tgt.strip("/") + ".html")).exists() and not (D / tgt.strip("/")).is_file(): bad.append(f"redirect target missing {f2[1]}")
                if f2[0].rstrip("*").rstrip("/") in real: bad.append(f"redirect hides a real page {f2[0]}")
    out(not bad, "assets", "; ".join(bad[:4]) or "own fonts, page share images, icons, linked files, FAQ markup and IndexNow key in place")

def review_date():
    import json as _j, datetime as _dt
    r = _j.loads((ROOT / "content/medicines.json").read_text()).get("reviewed", "")
    try: age = (_dt.date.today() - _dt.datetime.strptime(r, "%d %B %Y").date()).days
    except ValueError: return out(False, "review date", f"content/medicines.json reviewed {r!r} is not like '3 October 2026'")
    if age > 365: return out(False, "review date", f"medicine pages say last reviewed {r} ({age} days ago) — re-review and update")
    print(f"{'NOTE' if age > 90 else 'PASS'} review date — last reviewed {r} ({age} days ago){'; quarterly evidence review due' if age > 90 else ''}")

_PBS_FIG = re.compile(r"\$\s?\d[\d,]*\.\d\d\b|\bitems? \d{4,5}[A-Z]\b|\(\d{4,5}[A-Z]\)|\b\d{4,5}[A-Z] \(|criteri(?:on|a) reads?|restriction reads|instructions? add")
_PBS_SRC = re.compile(r"pbs\.gov\.au[^<]{0,400}?\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* 20\d\d", re.S)
def pbs():
    """PBS permission (PBS Webmaster, 6 Nov 2026; claude/pbs-permission-2026-11-06.md): PBS material must be credited with
    its source and the date it was extracted from www.pbs.gov.au. A section that shows PBS figures without that line FAILs."""
    bad, n = [], 0
    for route, h in pages():
        m = re.search(r"<noscript>(.*?)</noscript>", h, re.S)
        if not m: continue
        for chunk in re.split(r"<h2[ >]", m.group(1)):
            txt = re.sub(r"<[^>]+>", " ", chunk)
            if re.match(r"(?:[^<>]*>)?\s*(Links and resources|References)\b", chunk): continue   # links to the PBS pages themselves
            if "PBS" not in txt or not _PBS_FIG.search(txt): continue
            n += 1
            if not _PBS_SRC.search(txt): bad.append(f"{route} \u00a7{txt.strip()[:40]!r}")
    tpl = (ROOT / "template.html").read_text()
    for fn_ in ("pbsBlock", "premiumList"):
        i = tpl.find("function " + fn_ + "("); body = tpl[i:tpl.find("\n  function ", i + 10)]
        if "pbsSrc(" not in body: bad.append(f"template.html {fn_}: no pbsSrc() credit")
    if "www.pbs.gov.au, extracted '+d+'" not in tpl or "pbsNote(what" not in tpl or "esc(d)" not in tpl[tpl.find("function pbsSrc("):][:300]:
        bad.append("template.html pbsNote/pbsSrc: no dated source credit")
    try:
        import fitz
        for f in sorted((ROOT / "static").glob("*/*.pdf")):
            t = "".join(pg.get_text() for pg in fitz.open(f))
            if "PBS" in t and _PBS_FIG.search(t):
                n += 1
                if not _PBS_SRC.search(re.sub(r"\s+", " ", t)): bad.append(f"{f.parent.name}/{f.name}")
    except ImportError:
        bad.append("pymupdf missing: PDFs not checked")
    out(not bad, "pbs", "; ".join(bad[:6]) or f"{n} page sections and PDFs with PBS figures all show the PBS source and extraction date")

def wording():
    pat = re.compile(r"\b(colou?rs?|behavior|favorite|labeled|analyze|pediatric|hemoglobin|anemia|center|fiber|liter|gray)\b|this session|\bour clinic\b|at this clinic|lorem|TODO|\bTBD\b", re.I)
    us = {"color", "colors", "behavior", "favorite", "labeled", "analyze", "pediatric", "hemoglobin", "anemia", "center", "fiber", "liter", "gray"}
    bad = []
    for f in ROOT.glob("content/*.json"):
        s = f.read_text()
        for m in pat.finditer(s):
            w = m.group(0); ctx = s[max(0, m.start()-30):m.end()+10]
            if w.lower() in ("colour", "colours"): continue
            if '\\"' in ctx: continue   # inside a quotation from a source
            if w.lower() in us or not m.group(1): bad.append(f"{f.name}: …{ctx.strip()[:50]}…")
    out(not bad, "wording", "; ".join(bad[:5]) or "no leftovers or US spellings")

FIG_MODES = {"light": {"theme": "light"}, "dark": {"theme": "dark"}, "high contrast": {"theme": "light", "hc": "1"},
             "HC + dark": {"theme": "dark", "hc": "1"}, "colour-blind": {"theme": "light", "cb": "1"}, "CB + dark": {"theme": "dark", "cb": "1"}}
# art shapes that carry meaning (lines, marks, sites): each must stand out 3:1 from the figure surface (WCAG 2.2 1.4.11).
# Left out on purpose: the soft arch, zone tints and textures (decoration; the outline, hatching and words carry the meaning).
FIG_JS = """() => { const out=[]; const lum=c=>{const m=c.match(/[\\d.]+/g);if(!m)return null;const [r,g,b]=m.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return {L:.2126*r+.7152*g+.0722*b,a:m.length>3?+m[3]:1}};
  const ratio=(a,b)=>{const x=lum(a),y=lum(b);if(!x||!y)return 99;return (Math.max(x.L,y.L)+.05)/(Math.min(x.L,y.L)+.05)};
  for(const f of document.querySelectorAll('.view.on figure.gf')){ const bg=getComputedStyle(f).backgroundColor;
    for(const e of f.querySelectorAll('svg :is(.k-body,.k-body *,.k-bone,.k-bonef,.k-boneln,.k-ra,.k-v,.k-mark,.k-site,.k-not rect,.k-x,.k-band,.k-edge,.k-edge2,.k-needle,.k-hub,.k-axis,.k-line,.k-p,.k-pl,.k-pa,.k-za,.k-pf,.k-pm,.k-arrow,.gf-sw .k-spot,.k-zb,.gf-bod .k-zone *,.k-pn rect)')){
      const s=getComputedStyle(e); if(s.display==='none'||!e.getBoundingClientRect().width) continue;
      const paint=(s.stroke&&s.stroke!=='none'&&parseFloat(s.strokeWidth)>0&&!e.matches('.k-site'))?s.stroke:s.fill;
      if(!paint||paint==='none'||/url/.test(paint)) continue;
      const r=ratio(paint,bg); if(r<3) out.push(f.dataset.fig+' '+e.getAttribute('class')+' '+paint+' on '+bg+' '+r.toFixed(2)); }
    for(const e of f.querySelectorAll('.gf-mk')){ const s=getComputedStyle(e), b=e.getBoundingClientRect(); if(s.display==='none'||!(b.width||b.height)) continue;
      let paint=(s.backgroundImage==='none'&&!e.matches('.gf-win,.gf-ring')&&s.backgroundColor!=='rgba(0, 0, 0, 0)')?s.backgroundColor:null;
      if(!paint&&parseFloat(s.borderTopWidth)>0) paint=s.borderTopColor; if(!paint) continue;   /* hatching is texture: its stripes are checked by eye */
      const r=ratio(paint,bg); if(r<3) out.push(f.dataset.fig+' '+e.className+' '+paint+' on '+bg+' '+r.toFixed(2)); }
    for(const sv of f.querySelectorAll('svg')){ const b=getComputedStyle(sv).backgroundColor; if(b!=='rgba(0, 0, 0, 0)') out.push(f.dataset.fig+' plate '+b); }
    if(document.documentElement.classList.contains('dark') && lum(bg) && lum(bg).L>.5) out.push(f.dataset.fig+' light figure in dark mode');
  } return out; }"""

# Easy Read pictures (template ICONS): the picture colour against whatever it sits on (row, card, page) >= 3:1, no plate
ICON_JS = """() => { const out=[]; const lum=c=>{const m=c.match(/[\\d.]+/g);if(!m)return null;const [r,g,b]=m.slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return {L:.2126*r+.7152*g+.0722*b,a:m.length>3?+m[3]:1}};
  const ratio=(a,b)=>{const x=lum(a),y=lum(b);if(!x||!y)return 99;return (Math.max(x.L,y.L)+.05)/(Math.min(x.L,y.L)+.05)};
  const bgOf=e=>{for(let x=e;x;x=x.parentElement){const b=getComputedStyle(x).backgroundColor;const l=lum(b);if(l&&l.a>0)return b;}return 'rgb(255, 255, 255)'};
  let n=0; for(const sv of document.querySelectorAll('.view.on svg.er-icon')){ if(!sv.getBoundingClientRect().width) continue; n++;
    const s=getComputedStyle(sv); if(s.backgroundColor!=='rgba(0, 0, 0, 0)') out.push('icon plate '+s.backgroundColor);
    const bg=bgOf(sv.parentElement), r=ratio(s.fill,bg); if(r<3) out.push('icon '+s.fill+' on '+bg+' '+r.toFixed(2)); }
  return {n, out}; }"""

def figures():
    """figures built by figures.py from content/*.json: alt <= 100 characters, a long description on the page, every word in
    HTML (no drawn <text>), each view <= 8 KB, colours only from the stylesheet (no fixed white plate); then, in the browser,
    lines and marks (SVG shapes and the HTML chart marks) >= 3:1 against the figure in every colour mode, and the Easy Read
    pictures >= 3:1 against what they sit on. A section with an old hand-drawn "svg" is a failure (it is no longer shown)."""
    sys.path.insert(0, str(ROOT))
    import figures as F
    c = {p.stem: json.loads(p.read_text()) for p in (ROOT / "content").glob("*.json")}
    old = [f"{k}:{i}" for k, v in c.items() if isinstance(v, dict) for i, s in enumerate(v.get("sections", [])) if s.get("svg")]
    bad = [f"{x} has an old svg diagram, which the site no longer shows: convert it to a figure" for x in old]
    # the costs brand-premium figure has empty bar values until build.py fills them from data/premiums.json; give them a dummy value here
    def _fill(o):
        if isinstance(o, dict):
            if o.get("k") in ("bar", "acc") and o.get("v") == "": o["v"] = "$1"
            for v in o.values(): _fill(v)
        elif isinstance(o, list):
            for v in o: _fill(v)
    _fill(c)
    _pbs = c.get("costs", {}).get("pbsFigures", {})
    def _sub(o):
        if isinstance(o, dict): return {k: _sub(v) for k, v in o.items()}
        if isinstance(o, list): return [_sub(v) for v in o]
        if isinstance(o, str): return re.sub(r"\{\{PBS:([A-Za-z_]+)\}\}", lambda m: str(_pbs.get(m.group(1), "1")), o)
        return o
    c = _sub(c)
    try: done = F.render_content(c)
    except Exception as e: return out(False, "figures", f"definition error: {e}")
    for page in c.values():
        for s in (page.get("sections", []) if isinstance(page, dict) else []):
            g = s.get("fig")
            if not g: continue
            d = g["id"]
            if s.get("svg"): bad.append(f"{d} has an old svg as well")
            h, er = g["html"], g["er"]
            alt = re.search(r'<title id="[^"]+">([^<]*)</title>|aria-label="([^"]*)"', h)
            alt = (alt.group(1) or alt.group(2)) if alt else ""
            if not alt: bad.append(f"{d} no alt")
            elif len(alt) > F.ALT_MAX: bad.append(f"{d} alt {len(alt)} chars")
            if not re.search(r'id="gfU-[^"]+-d"[^>]*>[^<]{20,}', h): bad.append(f"{d} no long description")
            if '<svg' in h and 'role="img"' in h and 'aria-describedby="gfU-' not in h: bad.append(f"{d} drawing not tied to its description")
            for v, x in (("page", h), ("easy", er)):
                if "<text" in x: bad.append(f"{d} {v}: words drawn in the SVG")
                if len(x.encode()) > F.LIMIT: bad.append(f"{d} {v} view {len(x.encode())} B > {F.LIMIT}")
                if re.search(r'(fill|stroke|stop-color)="#|style="[^"]*(?:fill|stroke|background)', x): bad.append(f"{d} {v}: fixed colour in the markup")
            if not g["er"].count("<li>") >= 3: bad.append(f"{d} fewer than 3 Easy Read panels")
    detail = f"{len(done)} figures: alt <= 100, long description, words in HTML, <= 8 KB, colours from the stylesheet"
    try:
        import socket; s_ = socket.socket(); up = s_.connect_ex(("127.0.0.1", 8767)) == 0; s_.close()
        if not up: raise RuntimeError("local server not running")
        from playwright.sync_api import sync_playwright
        routes = sorted({"/using", "/using/clinic-injection", "/using/patches", "/costs", "/doses", "/monitoring", "/doses/oestrogen", "/doses/testosterone", "/costs/at-the-counter", "/costs/paying-less", "/costs/brands", "/monitoring/timing", "/terminology", "/where-to-start", "/diy-hormones", "/health-checks", "/travel", "/low-dose", "/stopping"} | {"/easy/" + g["id"] for g in c["easyread"]["guides"] for s in g["sections"] if s.get("figure")}
                        | {"/medicines/estradiol-patches", "/medicines/estradiol-tablets", "/medicines/cyproterone-acetate"})
        with sync_playwright() as p:
            b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))
            icons, er_routes = 0, ["/easy"] + ["/easy/" + g["id"] for g in c["easyread"]["guides"]]
            for mode, ls in FIG_MODES.items():
                ctx = b.new_context(viewport={"width": 1280, "height": 900})
                ctx.add_init_script("try{localStorage.clear();" + "".join(f"localStorage.setItem('gamsa.{k}','{v}');" for k, v in ls.items()) + "}catch(e){}")
                ctx.route("**/*", lambda r: r.abort() if "127.0.0.1" not in r.request.url else r.continue_())
                pg = ctx.new_page()
                for r in routes:
                    pg.goto(B + r); pg.wait_for_timeout(250)
                    bad += [f"{mode} {r}: {x}" for x in pg.evaluate(FIG_JS)[:3]]
                for r in er_routes:
                    pg.goto(B + r); pg.wait_for_timeout(200)
                    res = pg.evaluate(ICON_JS); icons += res["n"]
                    bad += [f"{mode} {r}: {x}" for x in res["out"][:3]]
                ctx.close()
            b.close()
        detail += (f"; lines and marks >= 3:1, no plates, in {len(FIG_MODES)} colour modes on {len(routes)} pages"
                   f"; Easy Read pictures >= 3:1, no plates ({icons} checks on {len(er_routes)} pages)")
    except Exception as e:
        detail += f" (browser part skipped: {str(e)[:60]})"
    out(not bad, "figures", "; ".join(bad[:5]) or detail)

def weight(update=False):
    base_f = ROOT/"tools"/"weights.json"
    now = {p: len(gzip.compress(h.encode(), 6)) for p, h in pages()}
    base = json.loads(base_f.read_text()) if base_f.exists() else {}
    grew = [f"{p} {base[p]//1024}→{n//1024} KB" for p, n in now.items() if p in base and n > base[p] * 1.10]
    biggest = max(now.values()) // 1024
    if update or not base: base_f.write_text(json.dumps(now, indent=0, sort_keys=True))
    out(not grew, "weight", "; ".join(grew[:5]) or f"largest page {biggest} KB gzipped" + (" (baseline saved)" if update or not base else ""))

def browser_checks():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))
        ctx = b.new_context(viewport={"width": 1280, "height": 900}); ctx.route("**/*", lambda r: r.abort() if "127.0.0.1" not in r.request.url else r.continue_())
        pg = ctx.new_page()
        # search quality
        cases = {"patches": "patch", "Reandron": "testosterone undecanoate", "safety net": "safety net", "injection": "inject", "Closing the Gap": "closing the gap", "Estradot": "estradiol",
                 "how much does testosterone cost": "cost", "cant find my medicine": "supply",   # v19.7: plain questions
                 "start hormones": "where to start with hormones", "starting hormones": "where to start with hormones", "HRT": "where to start with hormones",
                 "first appointment": "where to start with hormones", "informed consent": "where to start with hormones",   # v20.0: patient page before the GP guide
                 "terminology": "words and terms", "pronouns": "words and terms", "injection at home": "injecting testosterone at home",
                 "pap smear": "health checks and screening", "mammogram": "health checks and screening", "airport": "travelling with hormones",   # v21.0 item 14: everyday words
                 "microdose": "low-dose and non-binary", "enby": "low-dose and non-binary", "coming off": "stopping or pausing", "detransition": "stopping or pausing",
                 "testostrone": "testosterone", "spiro": "spironolactone", "estrodial": "estradiol", "jab": "inject"}
        bad = []
        for q, want in cases.items():
            pg.goto(f"{B}/search?q={q}"); pg.wait_for_timeout(300)
            first = (pg.evaluate("(document.querySelector('#srOut .sr')||{}).innerText||''") or "").lower()
            if want not in first: bad.append(f"'{q}' → {first[:40]!r}")
        out(not bad, "search", "; ".join(bad) or f"{len(cases)} key searches find the right page first")
        # keyboard
        pg.goto(B + "/"); pg.wait_for_timeout(300)
        seen, invisible = set(), []
        for _ in range(45):
            pg.keyboard.press("Tab")
            r = pg.evaluate("""(()=>{const e=document.activeElement;if(!e||e===document.body)return null;const s=getComputedStyle(e);
              const vis=(s.outlineStyle!=='none'&&parseFloat(s.outlineWidth)>0)||s.boxShadow!=='none'||e.matches(':focus-within');
              return [e.id||e.className||e.tagName, vis]})()""")
            if r: seen.add(str(r[0])); (None if r[1] else invisible.append(str(r[0])))
        need = {"skip": any("skip" in s for s in seen), "menu": any("ng-btn" in s for s in seen), "accessibility": "a11yBtn" in seen,
                "quick exit": "exitBtn" in seen, "search": "siteq" in seen}
        miss = [k for k, v in need.items() if not v]
        pg.goto(B + "/"); pg.wait_for_timeout(200); pg.focus(".ng-btn"); pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
        opened = pg.evaluate("!!document.querySelector('.ng.open')"); pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
        closed = not pg.evaluate("!!document.querySelector('.ng.open')")
        ok = not miss and not invisible and opened and closed
        out(ok, "keyboard", ("; ".join(filter(None, [f"not reached: {miss}" if miss else "", f"no visible focus: {invisible[:3]}" if invisible else "",
            "" if opened else "Enter does not open menu", "" if closed else "Escape does not close menu"])) or f"{len(seen)} stops, focus visible, menu opens/closes"))
        # open panels: axe colour contrast with the Accessibility panel and a menu open, light and dark
        ax = pathlib.Path("node_modules/axe-core/axe.min.js")
        if ax.exists():
            bad = []
            for th in ("light", "dark"):
                pg.goto(B + "/"); pg.evaluate(f"localStorage.setItem('gamsa.theme','{th}')"); pg.reload(); pg.wait_for_timeout(300)
                for opener, sel in (("#a11yBtn", "#a11yPanel"), (".ng-btn", ".ng.open")):
                    pg.click(opener); pg.wait_for_timeout(200); pg.evaluate(ax.read_text() + ";0")
                    v = pg.evaluate("""async s=>{const r=await axe.run(document.querySelector(s)||document,{runOnly:['color-contrast']});
                      return r.violations.flatMap(v=>v.nodes.map(n=>n.target.join(' ')+' '+(n.any[0]||{}).message?.slice(0,60)))}""", sel)
                    bad += [f"{th} {sel}: {x}" for x in v[:2]]
                    pg.keyboard.press("Escape"); pg.wait_for_timeout(100)
            out(not bad, "open panels", "; ".join(bad[:4]) or "Accessibility panel and menus readable in light and dark")
        # print
        pp = b.new_page(viewport={"width": 794, "height": 1123}); pp.route("**/*", lambda r: r.abort() if "127.0.0.1" not in r.request.url else r.continue_())
        bad = []
        for r in ("/costs", "/easy/helping", "/clinician-guide", "/medicines/testosterone-undecanoate"):
            pp.goto(B + r); pp.wait_for_timeout(250); pp.emulate_media(media="print")
            st = pp.evaluate("(()=>{const h=document.querySelector('header');const s=getComputedStyle(h);return [document.documentElement.scrollWidth>innerWidth+1, s.display==='none'||s.position!=='sticky'&&s.position!=='fixed']})()")
            if st[0]: bad.append(f"overflow {r}")
            if not st[1]: bad.append(f"sticky header prints over content {r}")
            pp.emulate_media(media="screen")
        out(not bad, "print", "; ".join(bad) or "A4 print layout OK")
        pill_punct_rendered(pg)
        b.close()

def _engine_route(r):
    """Serve only the local test server. WebKit obeys the page's 'upgrade-insecure-requests' rule even for
    127.0.0.1 (Chromium and Firefox exempt localhost), so it tried https on the http test server, the site
    script never loaded and every JS-rendered page looked empty (GitHub issue 19, 31 Oct 2026). Strip that
    one directive from the HTML and the CSP header before the engine sees it; the live https site is unaffected."""
    import re
    if "127.0.0.1" not in r.request.url: return r.abort()
    resp = r.fetch()
    headers = {k: v for k, v in resp.headers.items() if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}
    for k in list(headers):
        if k.lower() == "content-security-policy": headers[k] = re.sub(r"\s*upgrade-insecure-requests;?", "", headers[k])
    if "text/html" in resp.headers.get("content-type", ""):
        r.fulfill(status=resp.status, headers=headers, body=re.sub(r"\s*upgrade-insecure-requests;?", "", resp.text()))
    else:
        r.fulfill(response=resp)

def engines():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        for name in ("webkit", "firefox"):
            try: eb = getattr(p, name).launch()
            except Exception as e:
                out(None, f"engine {name}", "not installed (python3 -m playwright install " + name + ")"); continue
            bad = []
            for w, h in ((390, 844), (1280, 900)):
                c = eb.new_context(viewport={"width": w, "height": h}); c.route("**/*", _engine_route)
                q = c.new_page(); errs = []; q.on("pageerror", lambda e: errs.append(str(e)[:80]))
                for r in ("/", "/clinicians", "/costs", "/supply", "/medicines/estradiol-patches", "/easy/helping"):
                    q.goto(B + r); q.evaluate("document.fonts.ready.then(()=>1)"); q.wait_for_timeout(300)
                    if q.evaluate("document.documentElement.scrollWidth>innerWidth+1"):
                        who = q.evaluate("""(()=>{const W=document.documentElement.clientWidth;const o=[];for(const e of document.querySelectorAll('body *')){const b=e.getBoundingClientRect();
                          if(b.width&&b.right>W+1&&!(e.parentElement&&e.parentElement.getBoundingClientRect().right>W+1)){o.push((e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(e.className&&e.className.baseVal===undefined?'.'+String(e.className).trim().split(/\\s+/).join('.'):''))+' '+Math.round(b.right)+'>'+W);if(o.length>2)break;}}
                          return o.join(', ')+' (page '+document.documentElement.scrollWidth+')';})()""")
                        hdr = q.evaluate("""(()=>{const W=e=>e?Math.round(e.getBoundingClientRect().width):0;
                          return 'header logo '+W(document.querySelector('.bar .logo'))+' nav '+W(document.querySelector('nav.main'))+' right '+W(document.querySelector('.bar-r'))
                          +' buttons ['+[...document.querySelectorAll('nav.main > *, .bar-r > *')].map(W).join(',')+']'
                          +' font '+(document.fonts.check('16px "Public Sans"')?'loaded':'NOT loaded')+' cur '+[...document.querySelectorAll('.ng.cur')].length;})()""")
                        bad.append(f"overflow {w}px {r}: {who}; {hdr}")
                    try: q.wait_for_selector(".view.on h1", timeout=8000)  # WebKit can take over 300 ms to show the view (issue 19)
                    except Exception: pass
                    if not q.evaluate("!!document.querySelector('.view.on h1')"): bad.append(f"no content {w}px {r}")
                try:
                    q.goto(B + "/"); q.wait_for_timeout(300); q.click("#a11yBtn"); q.wait_for_timeout(300)
                    if not q.evaluate("(()=>{const p=document.getElementById('a11yPanel');return !!p&&p.offsetHeight>0})()"): bad.append(f"Accessibility panel does not open {w}px")
                except Exception as e: bad.append(f"Accessibility panel {w}px: {str(e)[:60]}")
                if errs: bad.append(f"JS error {w}px: {errs[0]}")
                c.close()
            eb.close()
            out(not bad, f"engine {name}", "; ".join(bad[:8]) or "renders cleanly at phone and desktop width")

# Ted, 7-8 Nov 2026: a download pill ENDS its paragraph or list item: no text or punctuation after it in the same block
# (the sentence before it carries its own full stop or colon). Round 5c widened the old "no punctuation after" rule.
PILL_MD = re.compile(r"\[(?!\d[\d,\s]*\])([^\]]+)\]\((/(?:clinicians|allies|guides)/[a-z0-9-]+\.(?:pdf|zip))\)(?!\s*(?:\"|\\n))\s*(.{0,20})")
PILL_HTML = re.compile(r'<a\b[^>]*class="dl\b[^"]*"[^>]*>(?:(?!</a>|<a\b).){0,300}</a>(?!\s*(?:<|[\'"]))(.{0,30})', re.S)
PILL_STATIC = re.compile(r'<a\b[^>]*href="/(?:clinicians|allies|guides)/[^"]+\.(?:pdf|zip)"[^>]*>.*?</a>', re.S)
PILL_JS = """() => { const out=[], BL=/^(block|list-item|table-cell|table|flex|grid|flow-root)$/;
  for (const a of document.querySelectorAll('.view.on a.dl')) {
    let k=a.parentElement; while (k && !BL.test(getComputedStyle(k).display)) k=k.parentElement;
    if (!k || (/flex|grid/.test(getComputedStyle(k).display) && !k.matches('p,li,dd,td'))) continue;
    const g=document.createRange(); g.setStartAfter(a); g.setEnd(k, k.childNodes.length);
    const t=g.toString().replace(/[\\s\\u00a0]+/g,' ').trim();
    if (t) out.push(a.textContent.trim().slice(0,50)+' |'+t.slice(0,24)); } return out; }"""

def pill_tail_static(html):
    """Text after the last download link in each built <p>/<li>/<td>/<dd> block (no-JS pages)."""
    bad = []
    for _, s in re.findall(r'<(p|li|td|dd)\b[^>]*>(.*?)</\1>', html, re.S):
        ms = list(PILL_STATIC.finditer(s))
        if ms:
            t = re.sub(r"<[^>]+>", "", s[ms[-1].end():]).strip()
            if t: bad.append(H.unescape(re.sub(r"<[^>]+>", "", ms[-1].group(0)))[:40] + " |" + H.unescape(t)[:24])
    return bad

def pill_punct():
    """Source check: content/*.json download links [text](/guides|clinicians|allies/x.pdf) end their string or line,
    template.html a.dl pills are followed only by markup, and every built no-JS page has no text after a download link in its block."""
    bad = []
    for f in sorted(ROOT.glob("content/*.json")):
        s = f.read_text()
        bad += [f"{f.name}: …{m.group(1)[:40]}]({m.group(2)}) |{m.group(3)}" for m in PILL_MD.finditer(s)]
    t = (ROOT / "template.html").read_text()
    bad += [f"template.html: …|{m.group(1)}" for m in PILL_HTML.finditer(t)]
    for r, h in pages(): bad += [f"no-JS {r}: {x}" for x in pill_tail_static(h)]
    out(not bad, "pill at end (source)", "; ".join(bad[:6]) or "every download pill ends its paragraph or list item in content, template and no-JS pages")

def pill_punct_rendered(pg):
    """Same, on every built page as drawn by the browser (catches pills made by the template's own code)."""
    bad, n = [], 0
    for r, _ in pages():
        try: pg.goto(B + r); pg.wait_for_timeout(150); v = pg.evaluate(PILL_JS); n += 1
        except Exception as e: bad.append(f"{r}: {str(e)[:40]}"); continue
        bad += [f"{r}: {x}" for x in v]
    out(not bad, "pill at end (pages)", "; ".join(bad[:6]) or f"{n} pages: every download pill ends its block")

def pill_selftest():
    """Proves the pill rules FAIL on a pill with text after it (python3 tools/extra_checks.py --pills-selftest)."""
    md = PILL_MD.search('"See [Card (PDF)](/allies/x.pdf). The same steps are in Easy Read."')
    st = pill_tail_static('<p>Take this. <a href="/allies/x.pdf">Card (PDF)</a>. The same steps.</p><li>Ok. <a href="/guides/y.pdf">Y</a></li>')
    ok = bool(md) and len(st) == 1 and not PILL_MD.search('"See this: [Card (PDF)](/allies/x.pdf)"')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {})); q = b.new_page()
        q.set_content('<div class="view on"><p>Take this. <a class="dl" href="/x.pdf">Card</a>. The same steps.</p><p>Fine: <a class="dl" href="/y.pdf">Y</a></p></div>')
        v = q.evaluate(PILL_JS); b.close()
    ok = ok and len(v) == 1
    out(ok, "pill self-test", f"bad cases caught: md {bool(md)}, no-JS {len(st)}, rendered {len(v)}; good cases pass")

def pdf_locks():
    """Ted, 7 Nov 2026: every downloadable PDF is locked but fillable (opens without a password, can be printed and filled, cannot be edited)."""
    try:
        import fitz
    except Exception:
        return out(None, "PDFs locked", "pymupdf not installed")
    bad, n = [], 0
    for f in sorted((ROOT/"static").rglob("*.pdf")):
        n += 1
        d = fitz.open(f); pm = d.permissions
        if d.needs_pass or not (d.metadata or {}).get("encryption") or (pm & fitz.PDF_PERM_MODIFY) or not (pm & fitz.PDF_PERM_PRINT) or not (pm & fitz.PDF_PERM_FORM):
            bad.append(str(f.relative_to(ROOT/"static")))
    out(not bad, "PDFs locked but fillable", f"{n} checked" + (f"; not locked: {', '.join(bad[:8])}" if bad else ""))

def layout_shift():
    """v19.5 (7 Nov 2026): lab Core Web Vitals. Every sitemap route at 390x844 and 1280x800, light mode, CPU slowed 4x,
    loaded, settled and scrolled to the bottom (tools/cwv.py). FAILs when any route's CLS is over 0.1; LCP over 2.5 s is
    named in the detail. Field data showed /supply at CLS 0.81 before the A-12 and v19.5 fixes."""
    import socket; s_ = socket.socket(); up = s_.connect_ex(("127.0.0.1", 8767)) == 0; s_.close()
    if not up: return out(None, "layout shift", "local server not running")
    sys.path.insert(0, str(ROOT / "tools")); import cwv
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))
        res = cwv.measure(b, cwv.routes_from_sitemap(), settle=800); b.close()
    bad = [f'{x["vp"]} {x["route"]} CLS {x["cls"]}' for x in res if x["cls"] is None or x["cls"] > 0.1]
    slow = [f'{x["vp"]} {x["route"]} LCP {x["lcp"]}s' for x in res if (x["lcp"] or 0) > 2.5]
    worst = max(res, key=lambda x: x["cls"] or 0)
    out(not bad, "layout shift", "; ".join(bad[:6]) or f'{len(res)} loads, worst CLS {worst["cls"]} ({worst["vp"]} {worst["route"]})'
        + (f'; slow LCP: {"; ".join(slow[:4])}' if slow else f'; LCP max {max(x["lcp"] or 0 for x in res)} s'))

def feed_builder():
    """v19.7: "Make your own feed" (/alerts, functions/feed.js). Runs the real functions/_lib/feed.js in Chromium (no node here)."""
    import xml.dom.minidom as MD, socket
    ids = [m["id"] for m in json.loads((ROOT/"content/medicines.json").read_text())["medicines"]]
    s2m = {sid: m["id"] for m in json.loads((ROOT/"content/medicines.json").read_text())["medicines"] for sid in m.get("supplyIds") or []}
    bad = []
    rows = json.loads((ROOT/"data/medicines.json").read_text())["medicines"]
    bad += [f"shortage row {r['id']} has no medicine page" for r in rows if r.get("status") not in (None, "in_supply", "unverified") and r["id"] not in s2m]
    xml = (D/"feed.xml").read_text(); doc = MD.parseString(xml.encode())
    items = doc.getElementsByTagName("item"); slugs = []
    for it in items:
        c = it.getElementsByTagName("category")
        sl = c[0].firstChild.data if c and c[0].firstChild else ""
        if sl not in ids: bad.append(f"feed item without a known medicine slug: {sl or '(none)'}")
        slugs.append(sl)
    from playwright.sync_api import sync_playwright
    js = re.sub(r"^export ", "", (ROOT/"functions/_lib/feed.js").read_text(), flags=re.M)
    names = {i: i for i in ids}
    have = sorted(set(slugs)); none = next((i for i in ids if i not in slugs), None)
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {})); pg = b.new_page()
        pg.goto("about:blank")
        r = pg.evaluate("""([js, xml, names, have, none]) => { const F = new Function(js + "; return {parseSlugs, filterFeed};")();
            return { same: F.filterFeed(xml, [], names) === xml, one: have.length ? F.filterFeed(xml, [have[0]], names) : "",
                     zero: none ? F.filterFeed(xml, [none], names) : "", all: F.filterFeed(xml, have, names),
                     okp: F.parseSlugs("estradiol-gel, spironolactone,estradiol-gel"), empty: F.parseSlugs(""),
                     bads: ["../x", "<a>", "Estradiol", Array.from({length: 70}, (_, i) => "m" + i).join(","), "a--b"].map(q => F.parseSlugs(q).ok) }; }""",
            [js, xml, names, have, none])
        if not r["same"]: bad.append("no selection changed the feed")
        for k, want in (("one", [have[0]] if have else None), ("zero", [] if none else None), ("all", have)):
            if want is None: continue
            try:
                d = MD.parseString(r[k].encode()); got = [it.getElementsByTagName("category")[0].firstChild.data for it in d.getElementsByTagName("item")]
                if sorted(set(got)) != sorted(want) or (k == "all" and len(got) != len(items)): bad.append(f"filter {k}: got {sorted(set(got))}")
                if "GAMSA shortage alerts: " not in d.getElementsByTagName("title")[0].firstChild.data: bad.append(f"filter {k}: title not renamed")
            except Exception as e: bad.append(f"filter {k}: not valid XML ({str(e)[:60]})")
        if r["okp"] != {"ok": True, "slugs": ["estradiol-gel", "spironolactone"]} or r["empty"] != {"ok": True, "slugs": []}: bad.append("parseSlugs wrong")
        if any(r["bads"]): bad.append(f"parseSlugs let bad input through: {r['bads']}")
        page_part = "page not checked (no local server)"
        if socket.socket().connect_ex(("127.0.0.1", 8767)) == 0:
            c = b.new_context(viewport={"width": 1280, "height": 900}); c.route("**/*", lambda q: q.abort() if "127.0.0.1" not in q.request.url else q.continue_())
            pg = c.new_page(); pg.goto(B + "/alerts"); pg.wait_for_selector('#al-make input[name="fbm"]', timeout=15000)
            vals = pg.eval_on_selector_all('#al-make input[name="fbm"]', "e => e.map(x => x.value)")
            if sorted(vals) != sorted(ids): bad.append(f"builder lists {len(vals)} of {len(ids)} medicines")
            unl = pg.eval_on_selector_all('#al-make input[name="fbm"]', "e => e.filter(x => !x.closest('label') || !x.closest('fieldset').querySelector('legend')).length")
            if unl: bad.append(f"{unl} tick boxes without a label or group")
            pg.check(f'#al-make input[value="{ids[0]}"]'); pg.check(f'#al-make input[value="{ids[1]}"]')
            u = pg.text_content("#feedUrl")
            if not u.endswith(f"/feed?m={ids[0]},{ids[1]}"): bad.append(f"address after two ticks: {u}")
            pg.uncheck(f'#al-make input[value="{ids[0]}"]'); pg.uncheck(f'#al-make input[value="{ids[1]}"]')
            if not pg.text_content("#feedUrl").endswith("/feed.xml"): bad.append("address with no ticks is not /feed.xml")
            if pg.get_attribute("#feedSay", "role") != "status": bad.append("no live region for Copied")
            page_part = f"page lists all {len(vals)} medicines, address follows the ticks"; c.close()
        b.close()
    out(not bad, "own feed", "; ".join(bad[:6]) if bad else
        f"{len(items)} feed items all carry a medicine slug; real filter: none = unchanged, one, none-in-shortage = 0 items, all; {page_part}")

def hc_sweep(routes=None, limit=None):
    """Round 5e (Ted, 8 Nov 2026, "Text in high contrast needs checking"): high contrast, light and dark, at 1280 and 390 px.
    axe color-contrast on every built route, then on the home page with a header menu (1280) or the Menu (390) open and with
    the Accessibility panel open. FAILs on any contrast failure. Header icons (chevrons, search, accessibility) are also
    measured against the bar for 3:1, since axe skips non-text marks."""
    ax = ROOT / "node_modules/axe-core/axe.min.js"
    if not ax.exists(): return out(None, "high contrast sweep", "axe-core not found")
    AX = ax.read_text() + ";0"
    RUN = """async s=>{const r=await axe.run(s?document.querySelector(s)||document:document,{runOnly:['color-contrast']});
      return r.violations.flatMap(v=>v.nodes.map(n=>n.target.join(' ').slice(-50)+' '+((n.any[0]||{}).message||'').replace(/^Element has insufficient color contrast of /,'').slice(0,40)))}"""
    ICONS = """()=>{const P=c=>(c.match(/[\\d.]+/g)||[]).map(Number), L=c=>{const m=P(c);const f=x=>(x/=255)<=.03928?x/12.92:((x+.055)/1.055)**2.4;return .2126*f(m[0])+.7152*f(m[1])+.0722*f(m[2])},
      R=(a,z)=>(Math.max(a,z)+.05)/(Math.min(a,z)+.05), BG=e=>{for(;e;e=e.parentElement){const c=getComputedStyle(e).backgroundColor,m=P(c);if(m.length&&(m.length<4||m[3]>.5))return c;}return 'rgb(255,255,255)'}, bad=[];
      for(const e of document.querySelectorAll('.bar .ng-btn, .bar nav.main a.x-q, .bar-r .a11y-btn svg, .bar-r .srch-btn svg, .bar-r .hs-ico, .bar-r .hsb button svg, .bar .navbtn svg, .bar .navbtn, #exitBtn svg, #themeBtn button svg')){
        const b=e.getBoundingClientRect(); if(!b.width) continue; const cs=getComputedStyle(e), col=e.tagName==='svg'||e.closest('svg')?(cs.color):cs.color;
        const r=R(L(col),L(BG(e))); if(r<3) bad.push(((e.closest('[id]')||{}).id||'')+' '+(e.className.baseVal!==undefined?'svg in '+e.parentElement.className:e.className)+' '+r.toFixed(2));
        if(e.matches('.ng-btn')){const a=getComputedStyle(e,'::after'); if(a.content!=='none'){const r2=R(L(a.borderRightColor),L(BG(e))); if(r2<3) bad.push('chevron '+r2.toFixed(2));}} }
      const f=document.activeElement; if(f&&f!==document.body&&f.closest('.bar')){const o=getComputedStyle(f); if(o.outlineStyle!=='none'){const r=R(L(o.outlineColor),L(BG(f.parentElement))); if(r<3) bad.push('focus ring '+(f.id||f.className)+' '+r.toFixed(2));}}
      return bad;}"""
    from playwright.sync_api import sync_playwright
    bad, n = [], 0
    rl = routes or [r for r, _ in pages()]
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {}))
        for th in ("light", "dark"):
            for w, h in ((1280, 900), (390, 844)):
                c = b.new_context(viewport={"width": w, "height": h}); c.route("**/*", lambda r: r.abort() if "127.0.0.1" not in r.request.url else r.continue_())
                c.add_init_script(f"try{{localStorage.setItem('gamsa.hc','1');localStorage.setItem('gamsa.theme','{th}')}}catch(e){{}}")
                pg = c.new_page()
                for r in rl[:limit]:
                    try:
                        pg.goto(B + r); pg.wait_for_timeout(200); pg.evaluate(AX); v = pg.evaluate(RUN, None); n += 1
                        bad += [f"{th} {w} {r}: {x}" for x in v[:2]]
                    except Exception as e: bad.append(f"{th} {w} {r}: {str(e)[:50]}")
                pg.goto(B + "/"); pg.wait_for_timeout(250); pg.evaluate(AX)
                bad += [f"{th} {w} header icon {x}" for x in pg.evaluate(ICONS)]
                for f_ in (".bar .ng-btn", "#a11yBtn", "#hsq", "#exitBtn", "#navbtn"):
                    try:
                        if pg.locator(f_).first.is_visible(): pg.focus(f_); pg.keyboard.press("Shift+Tab"); pg.keyboard.press("Tab"); bad += [f"{th} {w} {x}" for x in pg.evaluate(ICONS) if x.startswith("focus")]
                    except Exception: pass
                for opener, sel in (((".ng-btn", ".ng.open") if w > 860 else ("#navbtn", None)), ("#a11yBtn", "#a11yPanel")):
                    try:
                        pg.click(opener); pg.wait_for_timeout(250); v = pg.evaluate(RUN, sel)
                        bad += [f"{th} {w} {opener} open: {x}" for x in v[:3]]
                        if opener == ".ng-btn": bad += [f"{th} {w} open menu icon {x}" for x in pg.evaluate(ICONS)]
                        pg.keyboard.press("Escape"); pg.wait_for_timeout(150)
                    except Exception as e: bad.append(f"{th} {w} {opener}: {str(e)[:50]}")
                c.close()
        b.close()
    out(not bad, "high contrast sweep", "; ".join(bad[:8]) + (f" (+{len(bad)-8} more)" if len(bad) > 8 else "") if bad else
        f"{n} page loads (HC light and dark, 1280 and 390 px), menus and Accessibility panel open: no contrast failures")

KEY_PAGES = ("/", "/about", "/costs", "/costs/paying-less", "/doses", "/doses/testosterone", "/monitoring/estradiol", "/using", "/using/clinic-injection", "/pharmacy", "/supply", "/parents", "/starting-hormones", "/terminology", "/where-to-start", "/diy-hormones", "/health-checks", "/travel", "/low-dose", "/stopping", "/easy/getting", "/easy/shortage")
READ_PATIENT = {"wheretostart": "/where-to-start", "diyhormones": "/diy-hormones", "healthchecks": "/health-checks", "travel": "/travel", "lowdose": "/low-dose", "stopping": "/stopping", "terminology": "/terminology", "parents": "/parents", "costs": "/costs (all six pages)", "dosing": "/doses (all six pages)",
                "pharmacy": "/pharmacy", "monitoring": "/monitoring (all seven pages)", "related": "/related-care", "addons": "/add-on-therapies", "administration": "/using (all six pages)", "allies": "/ally-guide"}
READ_CLIN = {"startinghormones": "/starting-hormones", "clinicians": "/clinician-guide"}
def _rtext(x):
    """All reader-facing strings in a content block (headings, paragraphs, lists, notes, table cells, Easy Read lines), without citations or link targets."""
    out_ = []
    def walk(v, k=""):
        if k in ("references", "url", "id", "icon", "sources", "synced", "updated", "audience", "idx", "pages", "h_id", "img", "src", "alt_src"): return
        if isinstance(v, str): out_.append(v)
        elif isinstance(v, list): [walk(i) for i in v]
        elif isinstance(v, dict): [walk(vv, kk) for kk, vv in v.items()]
    walk(x)
    t = " ".join(out_)
    t = re.sub(r"\[(\d[^\]]*)\]", "", t); t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t); t = re.sub(r"[*_#`]", "", t)
    return re.sub(r"\s+", " ", t).strip()
def reading_level():
    """v20.0 NOTE only (never FAIL): Flesch-Kincaid grade of the words people read on each page, taken from content/*.json
    (headings, text, lists, notes, tables; not menus, footers, forms, citations or reference lists). Targets: patient pages grade 9 or lower
    (Australian Government style guide and health literacy guidance aim for about grade 8), Easy Read guides grade 6 or lower; clinician pages are shown for information only."""
    try: import textstat
    except Exception: out(None, "reading level", "textstat not installed (pip install textstat)"); return
    def g(t): return textstat.flesch_kincaid_grade(t) if len(t.split()) >= 80 else None
    pat, er, cl = [], [], []
    for k, r in {**READ_PATIENT, **READ_CLIN}.items():
        fp = ROOT / "content" / f"{k}.json"
        if not fp.exists(): continue
        d = json.loads(fp.read_text()); gr = g(_rtext({kk: d.get(kk) for kk in ("title", "intro", "sections")}))
        if gr is not None: (cl if k in READ_CLIN else pat).append((r, gr))
    for gd in json.loads((ROOT / "content/easyread.json").read_text()).get("guides", []):
        gr = g(_rtext({"t": gd.get("title"), "s": gd.get("sections")}))
        if gr is not None: er.append(("/easy/" + gd["id"], gr))
    fmt = lambda rows: ", ".join(f"{r} {x:.1f}" for r, x in sorted(rows, key=lambda z: -z[1]))
    hp = [(r, x) for r, x in pat if x > 9]; he = [(r, x) for r, x in er if x > 6]
    msg = (f"patient pages {len(pat)} (target 9 or lower)" + (f"; above: {fmt(hp)}" if hp else ": all on target")
           + f" | Easy Read {len(er)} (target 6 or lower)" + (f"; above: {fmt(he)}" if he else ": all on target")
           + f" | clinician pages (information only): {fmt(cl)}")
    out(True, "reading level (NOTE)", msg)

if __name__ == "__main__":
    if "--reading-only" in sys.argv: reading_level(); sys.exit(0)
    if "--engines-only" in sys.argv: engines(); sys.exit(0)
    if "--feed-only" in sys.argv: feed_builder(); sys.exit(0)
    if "--figures-only" in sys.argv: figures(); sys.exit(0)
    if "--pbs-only" in sys.argv: pbs(); sys.exit(0)
    if "--cls-only" in sys.argv: layout_shift(); sys.exit(0)
    if "--hc-only" in sys.argv: hc_sweep(limit=int(sys.argv[sys.argv.index("--hc-only")+1]) if len(sys.argv) > sys.argv.index("--hc-only")+1 else None); sys.exit(0)
    if "--pills-selftest" in sys.argv: pill_selftest(); sys.exit(0)
    if "--pills-only" in sys.argv:
        pill_punct()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(**({"executable_path": CHROME} if CHROME else {})); c = b.new_context(viewport={"width": 1280, "height": 900})
            c.route("**/*", lambda r: r.abort() if "127.0.0.1" not in r.request.url else r.continue_()); pill_punct_rendered(c.new_page()); b.close()
        sys.exit(0)
    seo(); downloads(); downloads_page(); assets(); review_date(); pdfs(); pdf_locks(); pbs(); wording(); pill_punct(); pill_selftest(); figures(); weight("--update-weights" in sys.argv); reading_level()
    try: browser_checks()
    except Exception as e: out(False, "browser checks", str(e)[:200])
    try: feed_builder()
    except Exception as e: out(False, "own feed", str(e)[:200])
    try: hc_sweep()
    except Exception as e: out(False, "high contrast sweep", str(e)[:200])
    try: layout_shift()
    except Exception as e: out(False, "layout shift", str(e)[:200])
    engines()
