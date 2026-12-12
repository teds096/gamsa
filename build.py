#!/usr/bin/env python3
"""Render template.html + data + content into index.html."""
import json, re, pathlib
R = pathlib.Path(__file__).parent
KEEP = ("id","genericName","brand","brands","form","strengthLabel","category","status","statusLabel","expectedReturn","sourceUrl")
meds = json.loads((R/"data/medicines.json").read_text())
# Supply and shortage lists (Ted, 6 Nov 2026): newest first (latest date in "since"), then A-Z; rows with no date go last, A-Z.
def _since(m):
    import datetime
    ds = []
    for d, mo, y in re.findall(r"(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})", str(m.get("since", ""))):
        ds.append(datetime.datetime.strptime(f"{d} {mo} {y}", "%d %b %Y").toordinal())
    return max(ds) if ds else 0
def _nat(t): return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", str(t or ""))]
meds["medicines"].sort(key=lambda m: (-_since(m), (m.get("genericName") or m.get("brand") or "").lower(), (m.get("brand") or "").lower(), _nat(m.get("strengthLabel"))))
payload = {"generatedAt": meds["generatedAt"],
           "medicines": [{k:m[k] for k in KEEP if k in m} for m in meds["medicines"]]}
NEW_PAGES = True    # v19.6 switch: set True to ship /parents and /starting-hormones (menus, footer, sitemap, pages) once Ted approves; text is in content/parents.json, content/startinghormones.json and the Easy Read guide 'parents' (from claude/v19.6-prep/new-pages-draft.md)
NEWP = ("/parents", "/starting-hormones")
content = {k: json.loads((R/f"content/{k}.json").read_text()) for k in ("dosing","administration","costs","easyread","pharmacy","clinicians","allies","resources","privacy","accessibility","disclaimer","addons","monitoring","related","downloads")}
if NEW_PAGES: content.update({k: json.loads((R/f"content/{k}.json").read_text()) for k in ("parents","startinghormones")})
else: content["easyread"]["guides"] = [g for g in content["easyread"]["guides"] if g["id"] != "parents"]; content["easyread"]["wordlist"] = [w for w in content["easyread"]["wordlist"] if w["w"] != "Referral"]   # v19.6: the /easy/parents guide (and its word) ship with /parents
content["terminology"] = json.loads((R/"content/terminology.json").read_text())   # v19.9: /terminology (Words and terms)
content["wheretostart"] = json.loads((R/"content/wheretostart.json").read_text())   # v19.9 (Ted, 23 Nov): /where-to-start for people starting hormones
content["diyhormones"] = json.loads((R/"content/diyhormones.json").read_text())   # v20.0 (Ted, 24 Nov): /diy-hormones harm-reduction page
content["searchsyn"] = json.loads((R/"content/search-synonyms.json").read_text())   # v21.0 item 14
for _k in ("healthchecks","travel","lowdose","stopping"): content[_k] = json.loads((R/f"content/{_k}.json").read_text())   # v21.0 (26 Nov): /health-checks /travel /low-dose /stopping
# v19.9 (22 Nov 2026): /using is a short hub with choice cards; each form of medicine has its own page (/using/<slug>).
# The sections are moved out of content/administration.json in memory (the file is unchanged, so Easy Read sources still match); references are renumbered per page.
USPLIT = [("patches", "Estradiol patches", [1], "Estradot, Estraderm MX and other estradiol patches: putting on and changing a patch.", "Using estradiol patches",
           "How to use an estradiol patch in Australia: choosing your change days, where to stick it, rotating sites, showering and disposal."),
          ("gel", "Hormone gel and cream", [2], "Estrogel, Sandrena, Testogel, Testavan and AndroForte cream: applying gel or cream, and keeping it off other people.", "Using hormone gel and cream",
           "How to apply hormone gel or cream in Australia: when to use it, letting it dry, and keeping it off partners, children and pets."),
          ("clinic-injection", "Long-acting testosterone injection (at the clinic)", [3, 4], "Testosterone undecanoate (Reandron): finding the right spot, and what happens at the appointment.", "Long-acting testosterone injection",
           "What to expect with a long-acting testosterone injection in Australia: the hip injection site, the appointment, the wait afterwards and your next doses."),
          ("injecting-at-home", "Injecting testosterone at home", [5, 6], "Testosterone you inject yourself: learning to inject, doing the injection, and what to watch for.", "Injecting testosterone at home",
           "How to inject testosterone at home in Australia: step by step, choosing sites, rotating them, and what soreness or lumps to expect."),
          ("tablets-and-implants", "Tablets, capsules and implants", [7, 8], "Estradiol, progesterone and spironolactone tablets and capsules, and estradiol or testosterone implants.", "Tablets, capsules and implants",
           "How to take hormone tablets and capsules, and what to expect when an implant is put in, for gender-affirming care in Australia.")]
_KORD = {"h": 0, "body": 1, "downloads": 2, "listh": 3, "list": 4, "after": 5, "table": 6, "read": 7, "clin": 8, "figure": 9, "note": 10}
_CIT = re.compile(r"\[(\d+(?:\s*,[^\]\[<>]*)*)\]")
def _renum(secs, refs, route="/using"):
    order = []
    def walk(x):
        if isinstance(x, str):
            for g in _CIT.findall(x):   # [4] and lists such as [13, 14] or [4, p33] (as cite() in template.html reads them)
                for n in (y.strip() for y in g.split(",")):
                    if n.isdigit() and int(n) not in order: order.append(int(n))
        elif isinstance(x, dict):
            for k in sorted(x, key=lambda k: _KORD.get(k, 50)): walk(x[k])
        elif isinstance(x, list):
            for y in x: walk(y)
    walk(secs)
    byn = {r["n"]: r for r in refs}
    missing = [n for n in order if n not in byn]
    if missing: raise SystemExit(f"FAIL: {route} split cites missing references {missing}")
    m = {o: i + 1 for i, o in enumerate(order)}
    def sub(x):
        if isinstance(x, str): return _CIT.sub(lambda g: "[" + ",".join((y[:len(y) - len(y.lstrip())] + str(m[int(y.strip())]) + y[len(y.rstrip()):]) if y.strip().isdigit() else y for y in g.group(1).split(",")) + "]", x)
        if isinstance(x, dict): return {k: sub(v) for k, v in x.items()}
        if isinstance(x, list): return [sub(v) for v in x]
        return x
    return sub(secs), [dict(byn[o], n=m[o]) for o in order]
# v20.1 (Ted, 26 Nov 2026): the same "starting page with cards, one page per topic" layout for /doses, /costs and /monitoring.
# _split() does every split from one table; SPL (passed to the page script as CONTENT.splits) feeds the routes, titles,
# old-address forwarding, menu highlight, breadcrumbs, Previous/Next and search, so template.html has no per-page lists.
SPL = {}
def _split(route, key, name, kids, keep, tiles_h, tiles_id, tiles_at, more_h, lede, label, title=None):
    """kids: (slug, card title, [section indices], card line, page title, meta description); keep: the sections that stay
    on the starting page (they keep their old ids); the cards go in at position tiles_at among them."""
    C = content[key]; S = C["sections"]; v = route[1:]
    intro = f"Part of [{name}](#{route})." + (" " + lede if lede else "")
    more = {"h": more_h, "nav": more_h, "list": [f"[Back to {name}](#{route})"] + [f"[{S[i]['h']}](#{route}#sec-{v}-{i})" for i in keep]}
    fwd, kl = {}, []
    for slug, t, ix, d, pt, md in kids:
        ss, rr = _renum([S[i] for i in ix], C["references"], route)
        ck = v + "_" + slug.replace("-", "_")
        content[ck] = {"kicker": name, "title": pt, "intro": intro, "sections": ss + [more], "references": rr}
        for n, i in enumerate(ix): fwd[f"sec-{v}-{i}"] = [f"{route}/{slug}", f"sec-{v}-{slug}-{n}"]
        kl.append([f"{route}/{slug}", pt, f"v-{v}-{slug}", ck, md])
    hub = [dict(S[i], idx=i) for i in keep]
    hub.insert(tiles_at, {"h": tiles_h, "nav": tiles_h, "idx": tiles_id, "tiles": [{"t": t, "h": f"#{route}/{slug}", "d": d} for slug, t, ix, d, pt, md in kids]})
    hs, hr = _renum(hub, C["references"], route)
    content[key] = dict(C, title=title or C["title"], sections=hs, references=hr)
    SPL[route] = {"key": key, "label": label, "kids": [k[:4] for k in kl], "fwd": fwd, "_md": [k[4] for k in kl]}
_split("/using", "administration", "How to use your medicine", USPLIT, [0, 9, 10, 11, 12], "Choose your medicine", "forms", 1,
       "More on using your medicine", "Your prescriber’s and pharmacist’s instructions, and your product leaflet, always come first.",
       "How-to-use guide", title="How to use your medicine")   # one page name everywhere (Ted, 22 Nov 2026)
medinfo = json.loads((R/"content/medicines.json").read_text())
# v19.5 R5b (7 Nov 2026): search titles, descriptions and extra FAQ questions per medicine page live in content/seo.json
# (so medicines.json and the Easy Read sources stay as they are). seoTitle is copied in so the app keeps the same title.
SEO = json.loads((R/"content/seo.json").read_text()).get("medicines", {}) if (R/"content/seo.json").exists() else {}
for _m in medinfo["medicines"]:
    if SEO.get(_m["id"], {}).get("title"): _m["seoTitle"] = SEO[_m["id"]]["title"]
# B-36 (v19.5, 7 Nov 2026): each Easy Read guide lists the content it summarises ("sources") and a fingerprint from the day it
# was last checked ("synced"); see easy_sync.py. A changed source is a WARN here and a FAIL in tools/site_check.py and quick_check.py.
import easy_sync
for _m in easy_sync.stale(content["easyread"]["guides"]): print("WARN Easy Read out of step: " + _m + " (update the guide, then python3 easy_sync.py --sync ID)")
for _g in content["easyread"]["guides"]: _g.pop("sources", None); _g["checked"] = (_g.pop("synced", None) or {}).get("date", "")

# B-14 (24 Oct 2026): ONE list of dated changes, content/changes.json: [{"date","version","pages":[...],"text"}].
# It feeds the "Updated <date>: ..." note at the top of each page and the What's changed page (/changes).
# Entries other helpers drop in ../claude/changes-entries-*.json (same shape) are merged in and written back to
# content/changes.json, so the file shipped in the release holds everything. Same date + same words = one entry.
def _changes():
    f = R/"content/changes.json"
    cur = json.loads(f.read_text()) if f.exists() else []
    norm = lambda e: (e.get("date", ""), re.sub(r"\s+", " ", e.get("text", "")).strip().lower())
    out, seen = [], {}
    extra = sorted((R.parent/"claude").glob("changes-entries-*.json")) if (R.parent/"claude").is_dir() else []
    for src in [cur] + [json.loads(x.read_text()) for x in extra]:
        for e in (src if isinstance(src, list) else []):
            if not (isinstance(e, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(e.get("date", ""))) and e.get("text")): continue
            k = norm(e)
            if k in seen:
                for p in e.get("pages", []):
                    if p not in seen[k]["pages"]: seen[k]["pages"].append(p)
                continue
            e = {"date": e["date"], "version": e.get("version", ""), "pages": list(e.get("pages", [])), "text": e["text"].strip()}
            seen[k] = e; out.append(e)
    out.sort(key=lambda e: e["date"], reverse=True)   # stable: same-day entries keep their order
    if out != cur:
        f.write_text("[\n" + ",\n".join(" " + json.dumps(e, ensure_ascii=False) for e in out) + "\n]\n")
    return out
content["changes"] = [e for e in _changes() if NEW_PAGES or not set(e["pages"]) & set(NEWP)]   # v19.6: the two new-page lines show only with the switch on (the file keeps them)
# B-09 (24 Oct 2026): the About page, content/about.json {"title","intro":[...],"updated","sections":[{"h","paras","bullets"}]}.
# Optional: with no file (or a file that does not parse yet) the build skips /about and /about keeps redirecting to /disclaimer.
try: content["about"] = json.loads((R/"content/about.json").read_text())
except (FileNotFoundError, ValueError): pass
# B-20 (24 Oct 2026): "Sources and copyright" on the Disclaimer page, added here unless the page already has that section.
# No licence is named yet (Ted to choose). The footer line "© 2026 GAMSA" links to this section ({{COPYRIGHT_SEC}}).
_disc = content["disclaimer"]["sections"]
if not any(s.get("h") == "Sources and copyright" for s in _disc):
    _disc.append({"h": "Sources and copyright", "body": [
        "The words, pictures and figures on this site are © 2026 GAMSA, unless a page says otherwise. All rights reserved.",
        "The Product Information (PI) and Consumer Medicine Information (CMI) for each medicine belong to the company that supplies that medicine in Australia (the sponsor). This site does not copy them: it puts what they say into plain words, and each medicine page links to the full documents.",
        "Supply status comes from the Therapeutic Goods Administration (TGA). Prices and PBS listings come from the Pharmaceutical Benefits Scheme (PBS) Schedule, www.pbs.gov.au; that material is © Commonwealth of Australia, reproduced with permission of the Department of Health, Disability and Ageing, and is not GAMSA's own: it is shown unaltered, marked \"PBS information\", with the date it was extracted. The PBS Schedule in force on the day governs. Each page names its sources, with the date they were checked, and links to them.",
        "To ask about using something from this site, [send feedback](#/feedback)."]})
COPYRIGHT_SEC = "sec-disclaimer-" + str(next(i for i, s in enumerate(_disc) if s.get("h") == "Sources and copyright"))
# /clinicians (and /allies) downloads: file type and size from the files themselves, e.g. "PDF, 182 KB" (24 Oct 2026)
def _files():
    out = {}
    for f in sorted((R/"static").glob("*/*")):
        if f.parent.name in ("clinicians", "allies", "guides") and f.suffix.lower() in (".pdf", ".zip"):
            n = f.stat().st_size
            size = f"{n/1e6:.1f} MB" if n >= 1e6 else f"{max(1, round(n/1e3))} KB"
            out[f"/{f.parent.name}/{f.name}"] = {"type": f.suffix[1:].upper(), "size": size}
            if f.suffix.lower() == ".pdf":   # real page count from the file itself (7 Nov 2026), never typed
                try:
                    import fitz
                    out[f"/{f.parent.name}/{f.name}"]["pages"] = len(fitz.open(f))
                except Exception: pass
    return out
FILES = _files()
# R4 (Ted, 7 Nov 2026): /downloads lists every file GAMSA made. Groups come from content/downloads.json; any PDF or zip in
# static/ that no group names is added at the end ("More downloads", title from the PDF itself), so a new file shows up by itself.
def _dl_listed(secs):
    for s in secs:
        for x in s.get("downloads", []):
            if x.get("u"): yield x["u"]
            for y in x.get("items", []): yield y["u"]
def _dl_auto():
    have, extra = set(_dl_listed(content["downloads"]["sections"])), []
    for u in sorted(FILES):
        if u in have: continue
        t = u.rsplit("/", 1)[1].rsplit(".", 1)[0].replace("-", " ").capitalize()
        try:
            import fitz
            t = (fitz.open(R/("static" + u)).metadata.get("title") or t).split(" — ")[0]
        except Exception: pass
        extra.append({"t": t, "u": u})
    if extra: content["downloads"]["sections"].append({"h": "More downloads", "downloads": extra})
_dl_auto()
CFG = json.loads((R/"site-config.json").read_text()) if (R/"site-config.json").exists() else {}
def _np(s):
    """With NEW_PAGES off, drop every trace of the two new routes from template text."""
    if NEW_PAGES: return s
    s = re.sub(r'  <div class="view" id="v-(?:parents|starting-hormones)"></div>\n', "", s)
    s = re.sub(r'\n\s*"v-(?:parents|starting-hormones)": function\(\)\{[^\n]*\},?(?=\n)', "", s)
    s = re.sub(r'\n\s*\{t:"[^"\n]*", h:"#/(?:parents|starting-hormones)", d:"[^\n]*?"\},?(?=\n)', "", s)
    s = re.sub(r',(?:parents|startinghormones):\["/(?:parents|starting-hormones)","[^"]*"\]', "", s)
    s = re.sub(r'\s*<li><a href="#/(?:parents|starting-hormones)" data-link>[^<]*</a></li>', "", s)
    s = re.sub(r'\{t:"[^"]*", h:"#/(?:parents|starting-hormones)"\}, ?', "", s)
    s = re.sub(r',"/(?:parents|starting-hormones)":"[^"]*"', "", s)
    return s
_tpl = _np((R/"template.html").read_text())
try:   # smaller pages when the minifiers are installed (pip install rjsmin rcssmin); fine without
    import rjsmin, rcssmin, re as _re
    _tpl = _re.sub(r"<style>(.*?)</style>", lambda m: "<style>" + rcssmin.cssmin(m.group(1)) + "</style>", _tpl, count=1, flags=_re.S)
    _tpl = _re.sub(r"<script>(.*?)</script>", lambda m: "<script>" + rjsmin.jsmin(m.group(1)) + "</script>", _tpl, count=1, flags=_re.S)
except ImportError:
    pass
_prem = json.loads((R/"data/premiums.json").read_text())
_dates = {"{{PBS_CHECKED}}": content["costs"].get("pbsFigures", {}).get("checkedAt", "recently"),
          "{{PREMIUMS_CHECKED}}": _prem.get("checkedAt", "recently"),
          "{{SUPPLY_CHECKED}}": meds["generatedAt"],
          "{{REVIEWED}}": medinfo.get("reviewed", "October 2026")}
_AUTO_REFS = [  # sources the scrapers fetch: their "Accessed" date is stamped with that check's date
    (re.compile(r"pbs\.gov\.au/(medicine/item/|browse/brand-premium)"), _dates["{{PREMIUMS_CHECKED}}"]),
    (re.compile(r"pbs\.gov\.au/healthpro/explanatory-notes/front/fee"), _dates["{{PBS_CHECKED}}"]),
    (re.compile(r"apps\.tga\.gov\.au/(shortages|prod/msi)|tga\.gov\.au/safety/shortages-and-supply-disruptions/medicine-shortages$"), _dates["{{SUPPLY_CHECKED}}"]),
]
_MONTHS = {"Jan":"January","Feb":"February","Mar":"March","Apr":"April","Jun":"June","Jul":"July","Aug":"August","Sep":"September","Oct":"October","Nov":"November","Dec":"December"}
def _longdate(d):
    p = d.split(); return " ".join(_MONTHS.get(x, x) for x in p)
def _stamp_refs(obj):
    if isinstance(obj, dict):
        url, text = obj.get("url", ""), obj.get("text", "")
        if url and isinstance(text, str) and "Accessed" in text:
            for rx, d in _AUTO_REFS:
                if rx.search(url):
                    obj["text"] = re.sub(r"Accessed [^.]*\.?$", "Accessed " + _longdate(d) + ".", text.strip()); break
        for v in obj.values(): _stamp_refs(v)
    elif isinstance(obj, list):
        for v in obj: _stamp_refs(v)
    return obj
# D-03 (v19.4, 6 Nov 2026): PBS amounts in content/*.json are written as {{PBS:field}} and filled from
# content/costs.json "pbsFigures", which the monthly scraper/costs.py updates, so a new PBS year needs no text edits.
# Fields: general_copay, conc_copay, sn_general, sn_conc (numbers without "$", e.g. "25.00"; write "$" before the
# placeholder), checkedAt ("9 Oct 2026") and checkedAtLong ("9 October 2026"). An unknown field stops the build, and the
# build fails if any {{NAME}} placeholder is left anywhere in dist/ (check at the end of this file).
_PBS = content["costs"].get("pbsFigures", {})
_PBS_RX = re.compile(r"\{\{PBS:([A-Za-z_]+)\}\}")
def _pbs_val(m):
    k = m.group(1)
    if k == "checkedAtLong" and _PBS.get("checkedAt"): return _longdate(_PBS["checkedAt"])
    if isinstance(_PBS.get(k), str) and _PBS[k]: return _PBS[k]
    raise SystemExit(f"FAIL: {{{{PBS:{k}}}}} has no value in content/costs.json pbsFigures (fields: {', '.join(sorted(_PBS))}, checkedAtLong)")
def _tok(obj):
    s = json.dumps(obj, ensure_ascii=False)
    for k, v in _dates.items(): s = s.replace(k, v)
    s = _PBS_RX.sub(_pbs_val, s)
    return _stamp_refs(json.loads(s))
content = _tok(content); medinfo = _tok(medinfo)
# B-34 (v19.5, 7 Nov 2026): blood-test tables on /monitoring and the "Blood tests" box on medicine pages come from
# content/monitoring-levels.json (see levels.py); reference numbers are worked out here, never typed.
import levels
levels.apply(content["monitoring"], medinfo, json.loads((R/"content/monitoring-levels.json").read_text()))
import figures   # figure definitions in content/*.json -> HTML + inline SVG (page view + Easy Read view); see figures.py
def _premium_example(costs, prem):
    """B-11 (24 Oct 2026): figure F10 "What a brand premium adds" is drawn from the monthly PBS brand-premium data
    (data/premiums.json) and the PBS co-payment (content/costs.json pbsFigures), not fixed text. Example: one script
    (one pack) of spironolactone 25 mg if it carries a premium, else the first single-pack premium on the list; the
    no-premium bar is a benchmark brand without its own premium on that strength (as template.html premiumList() does).
    With no usable row the figure keeps its written example."""
    sec = next((x for x in costs.get("sections", []) if (x.get("figure") or {}).get("id") == "brand-premium"), None)
    rows = (prem or {}).get("rows", [])
    strength = lambda pr: re.sub(r",\s*\d+\s*$", "", pr or "")
    own = {}
    for r in rows: own.setdefault(strength(r.get("product")), set()).add(r.get("brand"))
    ok = [r for r in rows if r.get("packs") == "1" and r.get("premium")
          and [b for b in r.get("benchmark", []) if b not in own.get(strength(r.get("product")), ())]]
    if not sec or not ok:
        print("NOTE: brand-premium figure keeps its written example (no usable row in data/premiums.json)"); return
    r = next((x for x in ok if x["product"].startswith("spironolactone 25 mg")), ok[0])
    bench = [b for b in r["benchmark"] if b not in own[strength(r["product"])]][0]
    cp, pr = costs["pbsFigures"]["conc_copay"], "%.2f" % float(r["premium"])
    to = max(15, 5 * -(-(float(cp) + float(pr)) // 5))
    f = sec["figure"]
    f["sub"] = f"Example only: one script of {strength(r['product'])}, with a concession card (PBS list checked {prem.get('checkedAt', 'monthly')})"
    f["axis"]["to"] = int(to)
    f["long"] = (f"Two bars on one dollar scale from $0 to ${int(to)}. {bench}, a brand with no premium, costs the ${cp} co-payment. "
                 f"{r['brand']} costs the same co-payment plus a ${pr} brand premium, {{t2}} in all; the premium part is hatched.")
    f["rows"] = [
        {"label": bench + ":", "segs": [{"k": "bar", "v": "$" + cp}], "text": f"**${cp}**, the co-payment. No premium: it is a benchmark brand."},
        {"label": r["brand"] + ":", "segs": [{"k": "bar", "v": "$" + cp}, {"k": "acc", "v": "$" + pr}],
         "text": f"${cp} co-payment + **${pr}** brand premium = **{{total}}**."}]
_premium_example(content["costs"], _prem)
# v20.1 splits: after levels.apply (monitoring tables and references) and the brand-premium example (costs), before figures render
_split("/doses", "dosing", "Doses and formulations", [
    ("oestrogen", "Oestrogen (estradiol)", [1], "Estradiol tablets, patches and gel: the forms, and the dose ranges prescribers work within.", "Oestrogen (estradiol) doses",
     "Estradiol doses for gender-affirming hormone therapy in Australia: tablets, patches and gel, and the dose ranges prescribers work within."),
    ("androgen-blockers", "Androgen blockers", [2], "Spironolactone and cyproterone acetate: what they do and how they are dosed.", "Androgen blocker doses",
     "Androgen blocker doses for gender-affirming care in Australia: spironolactone and cyproterone acetate, what they do and how they are used."),
    ("progestogens", "Progestogens", [3], "Micronised progesterone and other progestogens some people take with oestrogen.", "Progestogen doses",
     "Progestogens in gender-affirming hormone therapy in Australia: micronised progesterone, when it is used and what the evidence says."),
    ("testosterone", "Testosterone", [4], "Long-acting and shorter-acting injections, gel and cream: the forms and dose ranges.", "Testosterone doses and forms",
     "Testosterone doses for gender-affirming care in Australia: the long-acting injection, shorter-acting injections, daily gel and cream."),
    ("puberty-blockers", "Puberty blockers", [5], "Medicines that pause puberty, given as an implant or injection under specialist care.", "Puberty blockers (GnRH analogues)",
     "Puberty blockers (GnRH analogues) in Australia: goserelin, leuprorelin and triptorelin, given under specialist care as an implant or injection.")],
    [0, 6, 7], "Choose a medicine", "medicines", 1, "More on doses", "The dose is yours, and only your prescriber sets it.", "Doses and formulations")
_split("/costs", "costs", "Costs and the PBS", [
    ("at-the-counter", "What you pay at the counter", [1], "PBS co-payments with and without a concession card, and private prices.", "What you pay at the counter",
     "What gender-affirming hormones cost at the pharmacy counter in South Australia: PBS co-payments for general patients and concession card holders."),
    ("paying-less", "Ways to pay less", [2, 3, 4], "The PBS Safety Net, Closing the Gap and 60-day prescriptions.", "Ways to pay less for your medicine",
     "Ways to pay less for medicines in Australia: the PBS Safety Net, Closing the Gap for Aboriginal and Torres Strait Islander people, and 60-day scripts."),
    ("pbs-medicines", "Which medicines the PBS covers", [5, 8], "Which gender-affirming medicines are subsidised, and what a private script costs.", "Which medicines the PBS covers",
     "Which gender-affirming medicines the PBS subsidises in Australia, which need a private script, and what a private script costs."),
    ("authority", "Testosterone and PBS Authority", [6, 7], "The Authority pathway for testosterone, and the wording that does not describe you.", "Testosterone and PBS Authority scripts",
     "How testosterone is subsidised on the PBS in Australia: the Authority prescription pathway, and the androgen deficiency wording it uses."),
    ("brands", "Brands, generics and premiums", [9, 10], "What is different between brands, and the brand premiums some of them carry.", "Brands, generics and brand premiums",
     "Brands and generics of gender-affirming medicines in Australia: what is actually different, and the PBS brand premiums some brands carry.")],
    [0, 11, 12], "Choose a topic", "topics", 1, "More on costs and the PBS", "", "Costs guide")
_split("/monitoring", "monitoring", "Blood tests and monitoring", [
    ("estradiol", "Estradiol", [2, 3, 4, 5, 6], "Blood tests for estradiol tablets, patches, gel, implants and injections.", "Blood tests for estradiol",
     "Blood tests for estradiol in gender-affirming care in Australia: what is checked for tablets, patches, gel, implants and injections, and when."),
    ("blockers-and-progesterone", "Androgen blockers and progesterone", [7, 8, 9, 10], "Blood tests for spironolactone, cyproterone acetate, bicalutamide and micronised progesterone.", "Blood tests for blockers and progesterone",
     "Blood tests for spironolactone, cyproterone acetate, bicalutamide and micronised progesterone in gender-affirming care in Australia."),
    ("testosterone", "Testosterone", [11, 12, 13, 14], "Blood tests for testosterone injections, gel and cream.", "Blood tests for testosterone",
     "Blood tests for testosterone in gender-affirming care in Australia: long-acting and short-acting injections, gel and cream, and when to test."),
    ("other-medicines", "Puberty blockers and other medicines", [15, 16], "Blood tests for GnRH analogues and for medicines used alongside hormones.", "Blood tests for puberty blockers and other medicines",
     "Blood tests for GnRH analogues (puberty blockers) and for other medicines used alongside gender-affirming hormones in Australia."),
    ("timing", "Timing your blood test", [17], "When to have the sample taken for your medicine.", "Timing your blood test",
     "Getting the timing of a blood test right for gender-affirming hormones in Australia: when to have the sample taken for your medicine."),
    ("results", "Reading your results", [18], "How to read your blood test numbers, and what to check first.", "Reading your blood test results",
     "Reading blood test results for gender-affirming hormones in Australia: what the numbers mean, and what to check first if one looks wrong.")],
    [0, 1], "Choose a topic", "topics", 2, "More on blood tests", "", "Blood tests guide")
# links to a section that moved go straight to its new page (content files are already updated; this also covers links that are
# made in the build, such as the medicine pages' "Blood tests" box from levels.py). PDFs and old bookmarks use the forwarding in route().
_FWD = {f"#{r}#{a}": f"#{b[0]}#{b[1]}" for r, x in SPL.items() for a, b in x["fwd"].items()}
_FWD_RX = re.compile(r"#/(?:using|doses|costs|monitoring)#sec-[a-z-]+-\d+(?![\w-])")
def _relink(o):
    if isinstance(o, str): return _FWD_RX.sub(lambda m: _FWD.get(m.group(0), m.group(0)), o)
    if isinstance(o, list): return [_relink(x) for x in o]
    if isinstance(o, dict): return {k: _relink(x) for k, x in o.items()}
    return o
content = _relink(content); medinfo = _relink(medinfo)
content["splits"] = {r: {k: x[k] for k in ("key", "label", "kids", "fwd")} for r, x in SPL.items()}
_FIGS = figures.render_content(content)
for _pg in content.values():   # v21 (Ted, 26 Nov 2026, look B): "listpics" = one pictogram name per list item -> inline SVG for the page script
    for _s in (_pg.get("sections", []) if isinstance(_pg, dict) else []):
        if _s.get("listpics") and not _s["listpics"][0].startswith("<svg"):
            if len(_s["listpics"]) != len(_s.get("list") or []): raise SystemExit(f"listpics: {_s.get('h')!r} has {len(_s['listpics'])} pictures for {len(_s.get('list') or [])} list items")
            _s["listpics"] = [figures.picto(_n) for _n in _s["listpics"]]
# v21.0 item 11: one review line per guide page. "Last reviewed" only where content/review-dates.json holds a dated check for the page (or its starting page);
# every other page says "Last updated" with the newest content/changes.json entry that names it, never today's date.
import datetime
_RD = json.loads((R/"content/review-dates.json").read_text())["reviewed"]
_KID_PARENT = {_k[0]: _r for _r, _x in SPL.items() for _k in _x["kids"]}
REVIEW_PAGES = {"/doses", "/monitoring", "/related-care", "/add-on-therapies", "/using", "/pharmacy", "/costs", "/clinician-guide", "/ally-guide", "/parents", "/starting-hormones",
                "/where-to-start", "/diy-hormones", "/health-checks", "/travel", "/low-dose", "/stopping"}   # v19.7 B4: same foot line as medicine pages; v21.0 adds the patient guides
REVIEW_PAGES |= set(_KID_PARENT)   # v19.9 using split, v20.1 splits
REVIEW_TXT, REVIEW_ISO = {}, {}
for _p in sorted(REVIEW_PAGES):
    _b = _KID_PARENT.get(_p, _p); _rv = _RD.get(_b)
    if _rv:
        REVIEW_ISO[_p] = _rv["date"]
        REVIEW_TXT[_p] = "Written and reviewed by Theodore South, BPharm (Hons), registered pharmacist. Last reviewed " + datetime.date.fromisoformat(_rv["date"]).strftime("%-d %B %Y") + "."
    else:
        _u = max([e["date"] for e in content["changes"] if _p in e["pages"] or _b in e["pages"]] or [""])
        REVIEW_TXT[_p] = "Written by Theodore South, BPharm (Hons), registered pharmacist." + (" Last updated " + datetime.date.fromisoformat(_u).strftime("%-d %B %Y") + "." if _u else "")
content["reviewlines"] = {_p[1:].replace("/", "-"): _t for _p, _t in REVIEW_TXT.items()}
# v21.5 (Ted, 9 Dec 2026, option C "cards at the end"): every guide page and medicine page ends with "Keep going" cards to the
# related pages, plus "Other pages in ..." pills on split sub-pages. ONE table (KG) says which pages belong to each hormone group
# (content/medicines.json "category"); everything else comes from data that already exists: the medicines' forms (-> their
# /using page), the Easy Read guides' "sources" (-> the pages each guide summarises), the site menu (NAVCFG) and the hub cards
# in template.html. Card words are reused only (hub card lines, split card lines, medicine summaries, Easy Read subtitles).
# Added after the Easy Read sync check and the splits, so no guide goes out of step and no reference is renumbered.
KG = {   # category: (words after "Keep going with", pages its medicine pages link to, pages that also belong to the group)
    "testosterone": ("testosterone", ["/doses/testosterone", "/monitoring/testosterone", "/costs/authority"], []),
    "oestrogen": ("oestrogen", ["/doses/oestrogen", "/monitoring/estradiol"], []),
    "anti-androgen": ("androgen blockers", ["/doses/androgen-blockers", "/monitoring/blockers-and-progesterone"], []),
    "progestogen": ("progestogens", ["/doses/progestogens", "/monitoring/blockers-and-progesterone"], []),
    "gnrh-analogue": ("puberty blockers", ["/doses/puberty-blockers", "/monitoring/other-medicines", "/parents"], []),
    "adjunct": ("add-on therapies", ["/add-on-therapies"], ["/monitoring/other-medicines"])}
_KFORM = [("clinic-injection", "deep intramuscular"), ("injecting-at-home", "intramuscular injection"), ("patches", "patch"),
          ("gel", "gel"), ("gel", "cream"), ("tablets-and-implants", "tablet"), ("tablets-and-implants", "capsule")]   # first words of "forms" -> /using page
def _keep():
    src = _np((R/"template.html").read_text()); u = lambda s: json.loads('"' + s + '"')
    TD, MENU, KEY = {}, {}, {}   # href -> (title, line); audience -> [[hrefs] per menu column]; content key -> route
    for _k, _it in re.findall(r'(trans|clinicians|allies): \{kicker:"[^"]*", title:"[^"]*", lede:"[^"]*",\s*items:\[(.*?)\]\}', src, re.S):
        for t, h, d in re.findall(r'\{t:"([^"]*)", h:"([^"]*)", d:"([^"]*)"', _it): TD.setdefault(h, (u(t), u(d)))
    _nv, _aud = re.search(r"var NAVCFG = \{\n(.*?)\n  \};", src, re.S).group(1), None
    for _l in _nv.split("\n"):
        if re.match(r"\s{4}(\w+): \[$", _l): _aud = _l.split(":")[0].strip(); MENU[_aud] = []
        elif _aud and re.match(r'\s*\{h:"', _l):
            MENU[_aud].append([h for t, h in re.findall(r'\{t:"([^"]*)", h:"([^"]*)"', _l) if re.fullmatch(r"#/[a-z-]+", h)])
            for t, h in re.findall(r'\{t:"([^"]*)", h:"([^"]*)"', _l): TD.setdefault(h, (u(t), ""))
    for r, k in re.findall(r'"v-([a-z-]+)":\s*function\(\)\{ renderContent\("v-[a-z-]+", CONTENT\.([a-z]+)\)', src): KEY[k] = "/" + r
    TOP = {"#/trans", "#/allies", "#/clinicians"}   # the "Start here" pages are one tap away in the menu and breadcrumb
    for r, x in SPL.items():
        for s in content[x["key"]]["sections"]:
            for t in s.get("tiles") or []: TD["#" + t["h"][1:]] = (content[next(k[3] for k in x["kids"] if "#" + k[0] == t["h"])]["title"], t["d"])
    MEDS = medinfo["medicines"]; BYC = {}
    def first(t):
        t = re.sub(r"\*\*|`", "", re.sub(r"\s*\[\d+(?:[,\s]*\d+)*\]", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t))).strip()
        t = (re.match(r"(.+?[.!?])(?:\s|$)", t) or [t, t])[1]
        return t if len(t) <= 158 else t[:158].rsplit(" ", 1)[0].rstrip(",;:- ") + "\u2026"   # as sentence(), defined further down
    for m in MEDS:
        TD["#/med/" + m["id"]] = (m["name"], first(m.get("summary", ""))); BYC.setdefault(m["category"], []).append(m)
    single = lambda m: "+" not in m.get("generic", "")   # combined products (estradiol + a progestogen) stay in "Related medicines"
    def use(m):   # the /using page for a medicine's form, from the first words of "forms"
        if m["category"] not in ("oestrogen", "testosterone", "anti-androgen", "progestogen"): return None
        f = re.split(r"[.,—]", m.get("forms", ""))[0].lower()
        return next(("#/using/" + s for s, w in _KFORM if w in f), None)
    G = content["easyread"]["guides"]; AUD = {g["id"]: g.get("audience", "you") for g in G}; GID = [g["id"] for g in G]
    for g in G: TD["#/easy/" + g["id"]] = (g["title"] + " (Easy Read)", g.get("subtitle", ""))
    EASY, _orig = {}, {}   # page href -> Easy Read guides that summarise it (each guide's "sources", read from the file: the sync check dropped them)
    for g in json.loads((R/"content/easyread.json").read_text())["guides"]:
        for s in g.get("sources") or []:
            f, _, h = s.partition("#"); k = f.split("/")[-1][:-5]; hs = []
            if f == "content/medicines.json" and h: hs = ["#/med/" + h]
            elif k in KEY:
                r = KEY[k]; i = None
                if h:
                    _orig.setdefault(k, [x.get("h") for x in json.loads((R/f).read_text())["sections"]])
                    i = _orig[k].index(h) if h in _orig[k] else None
                hs = ["#" + (SPL[r]["fwd"].get(f"sec-{r[1:]}-{i}", [r])[0] if r in SPL else r)]
            for x in hs:
                if g["id"] not in EASY.setdefault(x, []): EASY[x].append(g["id"])
    for x in EASY.values(): x.sort(key=GID.index)   # the order of the guides on /easy
    KID = {"#" + k[0]: r for r, x in SPL.items() for k in x["kids"]}
    TILE = {t["h"]: t["t"] for x in SPL.values() for s in content[x["key"]]["sections"] for t in s.get("tiles") or []}   # short card titles
    PAGE_G = {}   # split sub-page href -> the hormone groups it belongs to
    for c, (w, ps, more) in KG.items():
        for p in ps + more:
            if "#" + p in KID: PAGE_G.setdefault("#" + p, []).append(c)
    for c, ms in BYC.items():
        for m in ms:
            if use(m) and c not in PAGE_G.setdefault(use(m), []): PAGE_G[use(m)].append(c)
    def pills(p):
        r = KID.get(p)
        return r and {"h": "Other pages in " + content[SPL[r]["key"]]["title"], "l": [{"t": TILE["#" + k[0]], "h": "#" + k[0]} for k in SPL[r]["kids"] if "#" + k[0] != p]}
    def pack(p, h, cards, pl, n=8):
        out, seen = [], {p} | {x["h"] for x in (pl or {}).get("l", [])}
        for c in cards:
            if c and c not in seen and c not in TOP: seen.add(c); out.append(c)
        bad = [c for c in out if c not in TD]
        if bad: raise SystemExit(f"build.py Keep going: {p} links to {bad}, which have no card title")
        sec = {"h": h, "nav": "Keep going", "kg": 1, "tiles": [{"t": TD[c][0], "h": c, "d": TD[c][1]} for c in out[:n]]}
        if pl and pl["l"]: sec["pills"] = pl
        return sec
    ez = lambda p, aud="you": ["#/easy/" + i for i in EASY.get(p, []) if AUD[i] == aud]
    uniq = lambda L: [x for i, x in enumerate(L) if x not in L[:i]]
    PAGES = {}
    for p, gs in PAGE_G.items():   # hormone pages: the group's medicines, then its other pages, how-to-use pages and Easy Read
        mine = [m for m in MEDS if use(m) == p] if p.startswith("#/using/") else [m for c in gs for m in BYC[c] if len([y for y in BYC[c] if single(y)]) <= 4]
        gp = uniq(["#" + x for c in gs for x in KG[c][1]])
        gp = sorted(gp, key=lambda x: 0 if x.startswith("#/doses") else 1 if x.startswith("#/monitoring") else 2)
        us = uniq([use(m) for c in gs for m in BYC[c] if use(m)])   # in the order of the group's medicines
        ge = [e for x in gp + ([] if p.startswith("#/using/") else us) + ["#/med/" + m["id"] for m in (mine if p.startswith("#/using/") else [m for c in gs for m in BYC[c]])] for e in ez(x)]
        t = TILE[p]; h = "Keep going with " + (KG[gs[0]][0] if len(gs) == 1 else t[0].lower() + t[1:])
        PAGES[p] = pack(p, h, ["#/med/" + m["id"] for m in mine if single(m)] + ez(p) + gp + us + ge, pills(p))
    for m in MEDS:   # medicine pages: the group's pages and the form's how-to-use page, then medicines of the same kind; the rest as pills
        c = m["category"]; p = "#/med/" + m["id"]; sib = [y for y in BYC[c] if y["id"] != m["id"]]
        cards = uniq(["#" + x for x in KG[c][1]] + [use(m)] + ez(p) + ez(use(m) or ""))
        cards = [x for x in cards if x] 
        cards = (cards + ["#/med/" + y["id"] for y in sib if single(y) == single(m)])[:8]
        rest = [{"t": y["name"].split(" (")[0], "h": "#/med/" + y["id"]} for y in sib if "#/med/" + y["id"] not in cards]
        m["keep"] = pack(p, "Keep going with " + KG[c][0], cards, {"h": "Related medicines", "l": rest})
    ALLY = re.findall(r'h:"(#/[a-z-]+)"', re.search(r"allies: \{kicker:.*?items:\[(.*?)\]\}", src, re.S).group(1))
    ROUTES = {"#" + r for r in KEY.values()}
    for aud in ("tgd", "allies", "clin"):   # other guide pages: neighbours in the same menu, then the rest of that menu
        cols = MENU[aud]; flat = [h for col in cols for h in col]
        for col in cols:
            for p in col:
                if p in TOP or p not in ROUTES or p in PAGES: continue
                same = [x for x in col if x != p and x not in TOP]
                i = flat.index(p); rest = ALLY if aud == "allies" else flat[i + 1:] + flat[:i]   # the allies menu's second column is drawn by the script: use the allies hub cards
                nb = (same + [x for x in rest if x not in col and x not in TOP and x != p])[:max(4, min(len(same), 6))]
                PAGES[p] = pack(p, "Keep going", nb + ((ez(p, "allies") + ez(p)) if aud == "allies" else ez(p))[:2] + ([] if aud == "allies" else ["#/medicines"]), None)
                for k in SPL.get(p[1:], {}).get("kids", []):   # split sub-pages with no hormone group: their starting page's neighbours
                    q = "#" + k[0]
                    if q not in PAGES: PAGES[q] = pack(q, "Keep going", nb + ez(q)[:2] + ["#/medicines"], pills(q))
    return PAGES, KEY
KEEP, _KEY = _keep()
_CK = dict({"#" + r: k for k, r in _KEY.items()}, **{"#" + k[0]: k[3] for x in SPL.values() for k in x["kids"]})
for _p, _sec in KEEP.items():   # one last section per guide page, drawn by renderContent like the other cards (medicine pages: m["keep"])
    content[_CK[_p]]["sections"].append(dict(_sec, idx="keep"))
def _jp(x):
    """CWV (9 Nov 2026): data goes into the script as JSON.parse("...") not a JS object literal; V8 parses a JSON string
    several times faster than the same text as code, which was the main-thread cost of every page. Same data, same result."""
    j = json.dumps(x, separators=(",",":"))   # ASCII only (ensure_ascii), so no line separators; single quotes mean the many " need no escape
    return "JSON.parse('" + j.replace("\\", "\\\\").replace("'", "\\'") + "')"
# sub-pages share their starting page's styles: in the stylesheet lists of view ids (side column reserved from first paint, reading
# measure, figures), "#v-doses" also names every /doses sub-page, so nothing jumps sideways when the script runs (desktop CLS)
_tpl = re.sub(r"<style>.*?</style>", lambda m: re.sub(r"#v-(using|doses|costs|monitoring)(?=[,)])", lambda g: ",".join(["#v-" + g.group(1)] + ["#" + k[2] for k in SPL["/" + g.group(1)]["kids"]]), m.group(0)), _tpl, flags=re.S)
for _r, _x in SPL.items():   # one view element per sub-page, after its starting page's
    _vd = f'<div class="view" id="v-{_r[1:]}"></div>'
    if _vd not in _tpl: raise SystemExit(f"build.py: template.html has no {_vd}")
    _tpl = _tpl.replace(_vd, _vd + "".join(f'\n  <div class="view" id="{_k[2]}"></div>' for _k in _x["kids"]), 1)
# v21.5 speed (Ted, 11 Dec 2026, "include the speed change"; lab test claude/v21.5-prep/cwv-pertext/results.md): on the hosted
# site app.js keeps the code, the small shared parts (change notes, splits, review lines, search words, Easy Read) and one short
# row per medicine. Each page's own words (and any figure it borrows from another page) are a small file /js/t/<page>.<hash>.js
# that its own page loads just before app.js; the script fetches the file of the page asked for on an in-site move (early, when a
# finger touches or a mouse rests on a link). /js/t/all.<hash>.js holds every page's words: search, and every page while offline
# once the first page is idle, as before. preview.html and index.html keep everything inline (file:// cannot fetch).
_SHARED = {"changes", "splits", "reviewlines", "searchsyn", "easyread"}
_MEDROW = ("id", "name", "generic", "brands", "category", "forms", "supplyIds", "summary", "seoTitle")   # what other pages read
def _stub(k, c):   # what other pages read from a page's text: its title (About: menu, title), the PBS date (/costs cards)
    s = {"_s": 1}
    if isinstance(c, dict) and c.get("title"): s["title"] = c["title"]
    if isinstance(c, dict) and (c.get("pbsFigures") or {}).get("checkedAt"): s["pbsFigures"] = {"checkedAt": c["pbsFigures"]["checkedAt"]}
    return s
_CONTENT_D = {k: (v if k in _SHARED else _stub(k, v)) for k, v in content.items()}
_MEDINFO_D = dict(medinfo, medicines=[dict({k: m[k] for k in _MEDROW if k in m}, _s=1) for m in medinfo["medicines"]])
_RKEY = {r[1:]: k for r, k in _CK.items()}   # route -> content key, from the LAZY table and the splits (as _keep() reads them)
if "about" in content: _RKEY["/about"] = "about"
_FIGT = json.loads(re.search(r"var FIGS = (\{\n.*?\n  \});", _np((R/"template.html").read_text()), re.S).group(1))   # figure -> medicine pages
_FIGA = {s["fig"]["id"]: s["fig"] for k, v in content.items() if isinstance(v, dict) and k not in _SHARED for s in (v.get("sections") or []) if isinstance(s, dict) and s.get("fig")}
TXT = {r: {"r": r, "c": {k: content[k]}} for r, k in _RKEY.items() if k in content and k not in _SHARED}
for _m in medinfo["medicines"]:
    _f = {i: _FIGA[i] for i, x in _FIGT.items() if _m["id"] in x[1] and i in _FIGA}
    TXT["/med/" + _m["id"]] = dict({"r": "/med/" + _m["id"], "m": [_m]}, **({"f": _f} if _f else {}))
for _g in content["easyread"]["guides"]:
    _f = {s["figure"]: _FIGA[s["figure"]] for s in _g.get("sections", []) if s.get("figure")}
    if any(s.get("figure") and s["figure"] not in _FIGA for s in _g.get("sections", [])): raise SystemExit(f"build.py: Easy Read guide {_g['id']} names a figure no page has")
    if _f: TXT["/easy/" + _g["id"]] = {"r": "/easy/" + _g["id"], "f": _f}
TXT["all"] = {"r": "all", "c": {k: v for k, v in content.items() if k not in _SHARED}, "m": medinfo["medicines"]}
_txslug = lambda r: "all" if r == "all" else r[1:].replace("/", "-")
if len({_txslug(r) for r in TXT}) != len(TXT): raise SystemExit("build.py: two pages share a /js/t/ file name")
TXTJS = {r: "(self.GTX=self.GTX||[]).push(" + _jp(x) + ");" for r, x in TXT.items()}
import hashlib
TXH = {r: hashlib.sha256(s.encode()).hexdigest()[:10] for r, s in TXTJS.items()}
TXURL = {r: f"/js/t/{_txslug(r)}.{TXH[r]}.js" for r in TXT}
def _fill(c, mi, txh):
    return _tpl.replace("{{REVIEWED}}", _dates["{{REVIEWED}}"]).replace("__TURNSTILE_SITEKEY__", CFG.get("turnstileSiteKey", "")) \
        .replace("{{COPYRIGHT_SEC}}", COPYRIGHT_SEC).replace("__FILES__", _jp(FILES)) \
        .replace("__MEDS__", _jp(payload)) \
        .replace("__TXH__", json.dumps(txh, separators=(",", ":"))) \
        .replace("__CONTENT__", _jp(c)) \
        .replace("__MEDINFO__", _jp(mi)) \
        .replace("__PREMIUMS__", _jp(json.loads((R/"data/premiums.json").read_text())))
html = _fill(content, medinfo, {})   # preview.html, index.html: every page's text inline
html_d = _fill(_CONTENT_D, _MEDINFO_D, TXH)   # dist: shared text only
def _dl_sizes(x):
    """Static markup: <a href="/clinicians/x.pdf">Card (PDF, 1 page)</a> -> "Card (PDF, 1 page, 182 KB)".
    template.html fileLabel() does the same for the links the script draws."""
    def f(m):
        meta, t = FILES.get(m.group(2)), m.group(3)
        if meta and meta.get("pages"): t = re.sub(r"\b\d+ pages?\b", f'{meta["pages"]} page' + ("" if meta["pages"] == 1 else "s"), t)
        if not meta or meta["size"] in t: return m.group(0) if t == m.group(3) else m.group(1) + t + "</a>"
        p = re.search(r"\s*\(([^()]*)\)\s*$", t)
        if p and p.group(1).upper().startswith(meta["type"]):
            t = t[:p.start()] + f' <span class="dl-meta">({p.group(1)}, {meta["size"]})</span>'
        else:
            t += f' <span class="dl-meta">({meta["type"]}, {meta["size"]})</span>'
        return m.group(1) + t + "</a>"
    return re.sub(r'(<a [^>]*href="(/(?:clinicians|allies|guides)/[^"#]+)"[^>]*>)([^<]*)</a>', f, x)
def _post_fill(html):
    _m = re.search(r"<script>(.*?)</script>", html, re.S)
    html = _dl_sizes(html[:_m.start()]) + _m.group(0) + _dl_sizes(html[_m.end():])
    if "about" not in content: html = re.sub(r'\s*<li class="ft-about">.*?</li>', "", html)   # no about.json: no footer link
    return html
html, html_d = _post_fill(html), _post_fill(html_d)
# artifact.html: fragment form, for publishing inside claude.ai (skeleton added there)
(R/"index.html").write_text(html)  # fragment: for previewing as a claude.ai artifact

# ---------------------------------------------------------------------------
# preview.html: one self-contained file using #/ routes, for viewing locally.
# dist/: the hosted site. One real HTML page per route (so search engines can
# index each page), sharing one cached script, plus sitemap, robots and headers.
# ---------------------------------------------------------------------------
import re, hashlib, html as H, shutil, datetime, base64

SITE = "https://gamsa.au"
BASE_DESC = ("Independent, referenced information on gender-affirming medicines in South Australia: "
             "supply and shortages, PBS costs, doses and how to use each form.")
REVIEWED_ISO = datetime.datetime.strptime(medinfo.get("reviewed", "3 October 2026"), "%d %B %Y").date().isoformat()
AUTHOR = {"@type": "Person", "name": "Theodore South", "jobTitle": "Registered pharmacist",
          "hasCredential": "BPharm (Hons)"}
ORG = {"@type": "Organization", "name": "Gender-Affirming Medicines South Australia",
       "alternateName": "GAMSA", "url": SITE + "/", "logo": SITE + "/og-image.png",
       "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "email": "enquiries@gamsa.au", "availableLanguage": "en-AU"}}

def head(title, desc, path, extra=""):
    url = SITE + path
    t, d = H.escape(title, quote=True), H.escape(desc, quote=True)
    _og = (R/"static/og"/((path.strip("/").replace("/", "-") or "home") + ".jpg"))
    og = f"{SITE}/og/{_og.name}" if _og.exists() else f"{SITE}/og-image.png"
    return ('<!doctype html>\n<html lang="en-AU" class="rb-b3"__ROUTING__>\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<meta name="description" content="{d}">\n'
            '<meta name="theme-color" content="#0B5D7A" media="(prefers-color-scheme: light)">\n<meta name="theme-color" content="#0A2E3C" media="(prefers-color-scheme: dark)">\n'
            f'<link rel="canonical" href="{url}">\n'
            '<meta property="og:type" content="website">\n'
            '<meta property="og:site_name" content="GAMSA — Gender-Affirming Medicines South Australia">\n'
            f'<meta property="og:title" content="{t}">\n<meta property="og:description" content="{d}">\n'
            f'<meta property="og:url" content="{url}">\n<meta property="og:image" content="{og}">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            '<meta property="og:locale" content="en_AU">\n<meta name="twitter:card" content="summary_large_image">\n'
            + extra)

def shell(top, body_html):
    i = body_html.index("</style>") + len("</style>")
    return top + body_html[:i] + "\n</head>\n<body>\n" + body_html[i:] + "\n</body>\n</html>\n"

# 1. single-file preview (hash routes, inline script) -----------------------
_prev = re.sub(r'@font-face\{[^}]*\}', '', re.sub(r'<link rel="preload"[^>]*woff2[^>]*>\n?', '', html))  # file:// cannot load /fonts/; system fonts are fine locally
# v19.8: file:// cannot load /flags/ either; the preview carries the Torres Strait Islander flag inline (same image, unaltered)
_prev = _prev.replace('src="/flags/torres-strait-islander-flag.webp"', 'src="data:image/webp;base64,' + base64.b64encode((R/"static/flags/torres-strait-islander-flag.webp").read_bytes()).decode() + '"')
(R/"preview.html").write_text(shell(head("Gender-Affirming Medicines South Australia", BASE_DESC, "/").replace("__ROUTING__", ""), _prev))

# 2. hosted site ------------------------------------------------------------
D = R/"dist"
if D.exists(): shutil.rmtree(D)
D.mkdir(parents=True)
# B-15 (24 Oct 2026): the site script (code, guides, every medicine) is one file, /js/app.<hash>.js, shared by every page and
# cached for a year (_headers below); a new build gives it a new name, so nobody gets an old copy. Each page keeps only its
# own HTML and stylesheet, plus its own words in a <noscript> block (search engines and readers without JavaScript).
# Measured before the change (claude/perf-plan-2026-10-24.md): every page carried the whole 199 KB (gzip) script inline,
# so each new page cost about 238 KB; now a page is about 40-60 KB and the script downloads once.
script = re.search(r"<script>(.*?)</script>", html_d, re.S).group(1)   # v21.5: the shared-text script
import base64
APP = "js/app." + hashlib.sha256(script.encode()).hexdigest()[:12] + ".js"
_th = re.search(r'<script id="th">(.*?)</script>', html, re.S).group(1)
SCRIPT_HASH = "'sha256-" + base64.b64encode(hashlib.sha256(_th.encode()).digest()).decode() + "'"   # the only inline script left
# rewrite #/ links in the static markup only (the script fixes the links it draws itself)
_pre, _post = html_d.split("<script>" + script + "</script>")
def _paths(x):
    x = x.replace('href="#/pharmacy-reports#prForm"', 'href="/pharmacy-reports#prForm"').replace('href="#/med/', 'href="/medicines/').replace('href="#/"', 'href="/"')
    return re.sub(r'href="#(/[a-z0-9-]+)(#[a-z0-9-]+)?"', r'href="\1\2"', x)
page = _paths(_pre) + f'<script src="/{APP}"></script>' + _paths(_post)
(D/"js").mkdir(); (D/APP).write_text(script)
(D/"js/t").mkdir()   # v21.5 speed: each page's own words (and all of them in one file, for search and offline)
for _r, _s in TXTJS.items(): (D/TXURL[_r][1:]).write_text(_s)
page = re.sub(r'(<title>)[^<]*(</title>)', r'\1__TITLE__\2', page, count=1)
PRELOAD = f'<link rel="preload" href="/{APP}" as="script">\n'   # starts the script download before the stylesheet is read

def sentence(t, n=158):
    t = re.sub(r"\s*\[\d+\]", "", re.sub(r"<[^>]+>", "", t)).strip()
    if len(t) <= n: return t
    cut = t[:n].rsplit(" ", 1)[0].rstrip(",;:—- ")
    return cut + "…"

# B-28 (23 Oct 2026): every title and meta description says what the site is and where. Titles keep the page or
# medicine name first and stay within 60 characters where they can; template.html fullTitle() is the same rule for
# in-app navigation, so the title does not change once the script runs.
def full_title(name):
    if "South Australia" in name: return "GAMSA \u00b7 " + name
    for t in (name + " \u00b7 Gender-affirming medicines, South Australia \u00b7 GAMSA",
              name + " \u00b7 Gender-Affirming Medicines South Australia",
              name + " \u00b7 GAMSA, South Australia"):
        if len(t) <= 60: return t
    return name + " \u00b7 GAMSA"

WHERE = "GAMSA (Gender-Affirming Medicines South Australia): "
def where_desc(d, n=158):
    if "gender-affirming" in d.lower() and "south australia" in d.lower(): return d
    return WHERE + sentence(d, n - len(WHERE))

VIEWDESC = {
 "/downloads": "Every free GAMSA guide, checklist, log and form to download and print: blood test guides, pharmacy checklists and clinic injection documents.",
 "/": BASE_DESC,
 "/costs": "What gender-affirming hormones cost at the pharmacy in South Australia: PBS co-payments, private prices, the Safety Net and PBS Authority scripts.",
 "/doses": "Gender-affirming hormone doses compared: estradiol patches, gel and tablets, testosterone gel and injections, and blockers, as used in South Australia.",
 "/supply": "Which gender-affirming hormone medicines are in short supply in Australia right now, checked daily against TGA records, and what to do about it.",
 "/medicines": "Every medicine used in gender-affirming hormone therapy in Australia, with a page for each: how it is used, cost, monitoring and current supply.",
 "/sightings": "Reports from the public of gender-affirming medicines seen in stock at South Australian pharmacies.",
 "/pharmacy-reports": "Stock reports for gender-affirming medicines posted by registered pharmacists.",
 "/feedback": "Report a mistake, something missing or an accessibility problem on GAMSA.",
 "/search": "Search every page, medicine and Easy Read guide on GAMSA. The search runs in your browser.",
 "/alerts": "Gender-affirming medicines under a current TGA shortage notice, with an RSS feed for prescribers and pharmacists.",
 "/trans": "Gender-affirming medicines in plain language for trans and gender diverse South Australians: supply, costs, doses, how to use each one, and your pharmacy.",
 "/clinicians": "For prescribers, nurses and pharmacists: an injection training package, pharmacist stock register, monitoring schedule and PBS Authority wording card.",
 "/allies": "GAMSA for family, friends and allies of trans and gender diverse people: what the medicines are, what goes wrong, and how to help at the pharmacy.",
 "/easy": "Easy Read guides to gender-affirming hormone medicines: getting your medicine, shortages, costs, doses and using it safely, in short sentences with pictures.",
 "/changes": "Dated changes to the information on GAMSA, newest first: doses, costs, supply, safety points and downloads for gender-affirming medicines in South Australia.",
}
if NEW_PAGES: VIEWDESC.update({"/parents": "Gender-affirming care for under-18s in South Australia: first steps for parents and carers, the WCH service, consent and where to get support.",
    "/starting-hormones": "A GP guide to starting gender-affirming hormones for adults in Australia: assessment, baseline tests, doses, PBS Authority and monitoring."})
CVIEW = {"/downloads": "downloads", "/doses": "dosing", "/using": "administration", "/costs": "costs", "/pharmacy": "pharmacy", "/clinician-guide": "clinicians", "/ally-guide": "allies", "/resources": "resources", "/add-on-therapies": "addons", "/monitoring": "monitoring", "/related-care": "related", "/privacy": "privacy", "/accessibility": "accessibility", "/disclaimer": "disclaimer", "/about": "about"}
TITLES = {"/": "Gender-Affirming Medicines South Australia", "/supply": "Supply & shortages",
          "/medicines": "Medicines A–Z", "/sightings": "Stock seen by the community", "/easy": "Easy Read guides",
          "/doses": "Doses and formulations", "/monitoring": "Blood tests and monitoring", "/related-care": "Fertility, PrEP and surgery", "/add-on-therapies": "Add-on therapies", "/using": "How to use your medicine",
          "/pharmacy": "Working with your pharmacy", "/costs": "Costs and the PBS", "/feedback": "Contact and feedback", "/pharmacy-reports": "Pharmacy stock reports",
          "/trans": "Your medicines: start here", "/clinicians": "Clinicians: start here", "/allies": "Family & carers: start here",
          "/clinician-guide": "Clinician reference", "/ally-guide": "Helping an adult with their medicines", "/resources": "Other services and links", "/downloads": "Guides to print", "/alerts": "Shortage alerts", "/changes": "What’s changed", "/privacy": "Privacy", "/accessibility": "Accessibility", "/disclaimer": "Disclaimer", "/search": "Search"}
if NEW_PAGES: CVIEW.update({"/parents": "parents", "/starting-hormones": "startinghormones"})
CVIEW["/terminology"] = "terminology"; TITLES["/terminology"] = "Words and terms"; VIEWDESC["/terminology"] = "Plain-language Australian guide to words about gender and trans people, for family, friends and anyone new to them."
if NEW_PAGES: TITLES.update({"/parents": "Parents and carers of under-18s", "/starting-hormones": "Starting hormones: a GP guide"})
if "about" in content: TITLES["/about"] = content["about"].get("title") or "About GAMSA"   # B-09: only with content/about.json
# v19.6: search titles for /costs and /doses (how Australians search); template.html SEOT is identical. Both within 60 characters.
SEOT = {"/costs": "Hormone costs and the PBS \u00b7 GAMSA, South Australia", "/doses": "Hormone doses and formulations \u00b7 GAMSA, South Australia"}
VIEWID = {"/": "v-home", "/supply": "v-supply", "/medicines": "v-medicines", "/sightings": "v-sightings",
          "/easy": "v-easy", "/doses": "v-doses", "/monitoring": "v-monitoring", "/related-care": "v-related-care", "/add-on-therapies": "v-add-on-therapies", "/using": "v-using", "/pharmacy": "v-pharmacy",
          "/costs": "v-costs", "/feedback": "v-feedback", "/pharmacy-reports": "v-pharmacy-reports",
          "/trans": "v-trans", "/clinicians": "v-clinicians", "/allies": "v-allies", "/clinician-guide": "v-clinician-guide", "/ally-guide": "v-ally-guide", "/resources": "v-resources", "/downloads": "v-downloads", "/alerts": "v-alerts", "/changes": "v-changes", "/about": "v-about", "/privacy": "v-privacy", "/accessibility": "v-accessibility", "/disclaimer": "v-disclaimer", "/search": "v-search"}
if NEW_PAGES: VIEWID.update({"/parents": "v-parents", "/starting-hormones": "v-starting-hormones"})
VIEWID["/terminology"] = "v-terminology"
CVIEW["/where-to-start"] = "wheretostart"; TITLES["/where-to-start"] = "Where to start with hormones"; VIEWID["/where-to-start"] = "v-where-to-start"
VIEWDESC["/where-to-start"] = "First steps for adults starting gender-affirming hormones in Australia: finding a GP, the first visit, fertility, scripts and check-ups."
CVIEW["/diy-hormones"] = "diyhormones"; TITLES["/diy-hormones"] = "Harm reduction for DIY hormones"; VIEWID["/diy-hormones"] = "v-diy-hormones"
VIEWDESC["/diy-hormones"] = "Harm reduction for trans people using hormones without a prescription in South Australia: risks, blood tests, clean needles, sharps disposal and support."
for _r, _k, _t, _d in (("/health-checks", "healthchecks", "Health checks and screening on hormones", "Which cancer screening, bone and heart checks apply to you on hormones, based on the body parts you have, and how to get them in South Australia."),
                       ("/travel", "travel", "Travelling with hormones", "How to travel with gender-affirming hormones: doctor's letters, needles and gels on planes, PBS medicine overseas, customs, time zones and storage."),
                       ("/low-dose", "lowdose", "Low-dose and non-binary hormone goals", "Lower-dose and non-binary hormone goals: what a low dose can and cannot do, permanent changes, bone health and check-ups, and where evidence is thin."),
                       ("/stopping", "stopping", "Stopping or pausing hormones", "Thinking of stopping or pausing hormones? What goes back and what stays, surgery, fertility, bone health, and planning it with your prescriber.")):   # v21.0
    CVIEW[_r] = _k; TITLES[_r] = _t; VIEWID[_r] = "v-" + _r[1:]; VIEWDESC[_r] = _d
for _r, _x in SPL.items():   # v19.9 using split, v20.1 doses, costs and monitoring splits
    for (_pp, _pt, _vid, _ck), _md in zip(_x["kids"], _x["_md"]): CVIEW[_pp] = _ck; TITLES[_pp] = _pt; VIEWID[_pp] = _vid; VIEWDESC[_pp] = _md

def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>\n"

# B-15: each page's own words as plain HTML in a <noscript> block inside its view, for search engines and readers without
# JavaScript (with JavaScript on, browsers ignore it and the script draws the full page as before).
_hp = lambda h: ("/medicines/" + h[6:] if h.startswith("#/med/") else h[1:]) if h.startswith("#/") else h   # "#/med/x" -> "/medicines/x"
def _md(t):
    s = H.escape(re.sub(r"\s*\[\d+(?:[,\s]*\d+)*\]", "", str(t)))
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    def a(m):
        u = m.group(2)
        u = _hp(u)
        return f'<a href="{u}">{m.group(1)}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", a, s)
_PBS_LINE = re.compile(r"^PBS information \(not GAMSA[’']s own\):\s*")
_PBS_LONG = re.compile(r"^(.*?)\.?\s*Source: Pharmaceutical Benefits Scheme \(PBS\) Schedule, reproduced with permission of the Australian Government "
                       r"Department of Health, Disability and Ageing\. Extracted from www\.pbs\.gov\.au on (.+?)\.?\s*$", re.S)
_PBS_REST = " The rest of this section is GAMSA’s own explanation."
_PBS_SAID = [False]   # "Pharmaceutical Benefits Scheme" spelled out once per page, as pbsName() does
def _nj_p(b):   # PBS permission (6 Nov 2026), short form (R4, 7 Nov 2026): same text as pbsP() on the JS page
    m = _PBS_LINE.match(b)
    if not m:
        if "Pharmaceutical Benefits Scheme" in b: _PBS_SAID[0] = True
        return f"<p>{_md(b)}</p>"
    b = b[m.end():]; L = _PBS_LONG.match(b)
    nm = "PBS Schedule" if _PBS_SAID[0] else "Pharmaceutical Benefits Scheme (PBS) Schedule"; _PBS_SAID[0] = True
    if not L: return f'<p class="pbs-src"><strong>From the PBS:</strong> {_md(b)}{_PBS_REST}</p>'
    return (f'<p class="pbs-src"><strong>From the PBS:</strong> {_md(L.group(1))}. Source: {nm}, www.pbs.gov.au, extracted {_md(L.group(2))}; '
            f"reproduced with permission of the Australian Government Department of Health, Disability and Ageing.{_PBS_REST}</p>")
def _nj_secs(secs):
    o = ""
    for s in secs:
        o += f"<h2>{H.escape(s.get('h', ''))}</h2>"
        bd = [b for b in (s.get("body") or s.get("paras") or []) if isinstance(b, str)]
        at = len(bd) if s.get("listAt") is None else s["listAt"]   # v21.0: medicine pages put urgent signs straight under their lead-in
        li = s.get("list") or s.get("bullets") or []
        o += "".join(_nj_p(b) for b in bd[:at])
        if li and s.get("listAt") is not None: o += "<ul>" + "".join(f"<li>{_md(x)}</li>" for x in li if isinstance(x, str)) + "</ul>" + (f"<p>{_md(s['note'])}</p>" if s.get("note") else "")
        o += "".join(_nj_p(b) for b in bd[at:])
        for x in s.get("downloads", []):   # R4: group cards list each file; a "link" entry is a plain link to another page
            if x.get("u"): o += f'<p><a href="{H.escape(x["u"])}">{H.escape(x["t"])} ({x["u"].rsplit(".", 1)[1].upper()})</a></p>'
            elif x.get("items"):
                o += f'<p>{H.escape(x["t"])} (PDF):</p><ul>' + "".join(f'<li><a href="{H.escape(y["u"])}">{H.escape(y["t"])}</a></li>' for y in x["items"]) + "</ul>"  # r5c: a pill ends its block
            elif x.get("link"): o += f'<p><a href="{H.escape(_hp(x["link"]))}">{H.escape(x["t"])}</a></p>'
        if s.get("tiles"): o += "<ul>" + "".join(f'<li><a href="{H.escape(_hp(t["h"]))}">{H.escape(t["t"])}</a>' + (f': {H.escape(t["d"])}' if t.get("d") else "") + '</li>' for t in s["tiles"]) + "</ul>"   # v19.9: the /using choice cards as plain links
        if s.get("pills"): o += f'<h3>{H.escape(s["pills"]["h"])}</h3><ul>' + "".join(f'<li><a href="{H.escape(_hp(x["h"]))}">{H.escape(x["t"])}</a></li>' for x in s["pills"]["l"]) + "</ul>"   # v21.5 "Other pages in ..." pills
        if li and s.get("listAt") is None: o += "<ul>" + "".join(f"<li>{_md(x)}</li>" for x in li if isinstance(x, str)) + "</ul>"
        o += "".join(_nj_p(b) for b in (s.get("after") or []) if isinstance(b, str))   # v19.6: paragraphs shown after the list
        tb = s.get("table")
        if tb: o += ("<table><tr>" + "".join(f"<th>{_md(h)}</th>" for h in tb["head"]) + "</tr>" +
                     "".join("<tr>" + "".join(f"<td>{_md(c)}</td>" for c in r) + "</tr>" for r in tb["rows"]) + "</table>")
        rd = s.get("read")   # v19.5 R3: the "Reading your results" points for this medicine
        if rd: o += ("<h3>Reading your results</h3>" + ("<ul>" + "".join(f"<li>{_md(x)}</li>" for x in rd["points"]) + "</ul>" if rd["points"] else "") +
                     (f"<p>{H.escape(rd['listh'])}</p><ul>" + "".join(f"<li>{_md(x)}</li>" for x in rd["wrong"]) + "</ul>" if rd["wrong"] else ""))
        if s.get("clin"): o += "<h3>For clinicians</h3><ul>" + "".join(f"<li><strong>{H.escape(c['t'])}:</strong> {_md(c['x'])}</li>" for c in s["clin"]) + "</ul>"
        if (s.get("fig") or {}).get("cap"): o += f"<p>{_md(s['fig']['cap'])}</p>"
        if s.get("note") and s.get("listAt") is None: o += f"<p>{_md(s['note'])}</p>"
    return o
def _nj_refs(refs):
    if not refs: return ""
    return "<h2>References</h2><ol>" + "".join(f"<li>{_md(r.get('text', ''))}" + (f' <a href="{H.escape(r["url"])}">{H.escape(r["url"])}</a>' if r.get("url") else "") + "</li>" for r in refs) + "</ol>"
def _nj_content(c):
    intro = c.get("intro", ""); _PBS_SAID[0] = "Pharmaceutical Benefits Scheme" in str(intro)
    return (f"<h1>{H.escape(c.get('title', ''))}</h1>" + "".join(f"<p>{_md(p)}</p>" for p in (intro if isinstance(intro, list) else [intro])) +
            _nj_secs(c.get("sections", [])) + _nj_refs(c.get("references", [])) +
            (f"<p>Last reviewed {datetime.date.fromisoformat(c['updated']).strftime('%-d %B %Y')}.</p>" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(c.get("updated", ""))) else ""))
def _nj_med(m):
    bt = m.get("bloodTests"); _PBS_SAID[0] = "Pharmaceutical Benefits Scheme" in m.get("summary", "")
    box = ("<h2>Blood tests</h2><ul>" + "".join(f"<li><strong>{H.escape(r['t'])}.</strong> When: {_md(r['w'])}" + (f" Aim: {_md(r['a'])}" if r['a'] else "") + "</li>" for r in bt["rows"]) +
           "".join(f'<p><a href="{H.escape(x["u"])}">{H.escape(x["t"])} (PDF)</a></p>' for x in bt.get("dl", [])) +
           f'<p><a href="{_hp(bt["href"].split("#sec")[0])}">Blood tests and monitoring: every medicine</a></p>') if bt else ""
    secs = m.get("sections", [])
    k = next((i for i, x in enumerate(secs) if x.get("h") == "What is monitored"), len(secs))  # box sits where the page shows it
    return (f"<h1>{H.escape(m['name'])}</h1><p>{_md(m.get('summary', ''))}</p>" + _nj_secs(secs[:k]) + box + _nj_secs(secs[k:]) +
            ("<h2>Links and resources</h2><ul>" + "".join(f'<li><a href="{H.escape(l["url"])}">{H.escape(l["label"])}</a></li>' for l in m["links"]) + "</ul>" if m.get("links") else "") +
            (_nj_secs([m["keep"]]) if m.get("keep") else "") + _nj_refs(m.get("references", [])))   # v21.5: Keep going cards and Related medicines
def _nj_easy(g):
    o = f"<h1>{H.escape(g['title'])}</h1><p>{H.escape(g.get('subtitle', ''))}</p>"
    for sec in g.get("sections", []):
        o += f"<h2>{H.escape(sec.get('h', ''))}</h2>"
        for b in sec.get("blocks", []):
            ul = False
            for l in b.get("lines", []):
                x = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", H.escape(l[2:] if l.startswith("- ") else l))
                if l.startswith("- ") and not ul: o += "<ul>"; ul = True
                if not l.startswith("- ") and ul: o += "</ul>"; ul = False
                o += f"<li>{x}</li>" if l.startswith("- ") else f"<p>{x}</p>"
            if ul: o += "</ul>"
    return o
def _nj_hubs():
    src, out = _np((R/"template.html").read_text()), {}
    u = lambda s: json.loads('"' + s + '"')
    for k, kick, tit, lede, items in re.findall(r'(trans|clinicians|allies): \{kicker:"([^"]*)", title:"([^"]*)", lede:"([^"]*)",\s*items:\[(.*?)\]\}', src, re.S):
        li = "".join((f'<li>{H.escape(u(d))} <a href="{_hp(h)}">{H.escape(u(t))} (PDF)</a></li>' if re.search(r"\.(pdf|zip)$", h) else  # r5c: a file link ends its item
                      f'<li><a href="{_hp(h)}">{H.escape(u(t))}</a>: {H.escape(u(d))}</li>')
                     for t, h, d in re.findall(r'\{t:"([^"]*)", h:"([^"]*)", d:"([^"]*)"', items))
        out["/" + k] = f"<h1>{H.escape(u(tit))}</h1><p>{H.escape(u(lede))}</p><ul>{li}</ul>"
        HEAD["/" + k] = _hd(u(kick), H.escape(u(tit)), H.escape(u(lede)))   # CWV r2: hub page head in the HTML
    return out
def _nj_changes(L):
    days, o = {}, "<h1>What’s changed</h1><p>Dated changes to the information on this site, newest first.</p>"
    for e in L: days.setdefault(e["date"], []).append(e)
    for d, es in days.items():
        o += f"<h2>{datetime.date.fromisoformat(d).strftime('%-d %B %Y')}</h2><ul>" + "".join(
            "<li>" + H.escape(e["text"]) + ("" if not e["pages"] else " (" + ", ".join(f'<a href="{H.escape(p)}">{H.escape(p)}</a>' for p in e["pages"]) + ")") + "</li>" for e in es) + "</ul>"
    return o
# CWV round 2 (10 Nov 2026): every script-drawn view's page head (kicker, h1, lede; medicines add the stamp, status line and
# print/listen buttons; Easy Read guides use their cover) is written into the built HTML, with the same markup and classes the
# script draws, so the largest text paints with the HTML (LCP ~0.5 s) instead of after app.js (~2.2 s on a throttled phone).
# The script redraws the whole view on load (same size, same place: the breadcrumb's 56 px row is reserved in the CSS until then).
# The <noscript> copy that follows drops its own h1 and intro, which the head now carries.
HEAD = {}
def _hd(kicker, title, lede, extra=""):   # title and lede arrive escaped (title may carry &shy;)
    return ('<div class="page-head">' + (f'<p class="kicker">{H.escape(kicker)}</p>' if kicker else "") +
            f'<h1 tabindex="-1">{title}</h1><p class="lede">{lede}</p>{extra}</div>')
def _ct(t, v=""):   # text as the script's C(): esc + ilink (bold, code, links) + cite ([n] -> superscript reference links)
    s = H.escape(str(t))
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`<]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\[(?!\d[\d,\s]*\])([^\]]+)\]\((https://[^\s)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    s = re.sub(r"\[(?!\d[\d,\s]*\])([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{_hp(m.group(2))}">{m.group(1)}</a>', s)
    p = v + "-" if v else ""
    L = lambda n: f'<a href="#ref-{p}{n}" aria-label="Reference {n}">{n}</a>'
    s = re.sub(r"\s*\[(\d+)\]", lambda m: f'<sup><a href="#ref-{p}{m.group(1)}" aria-label="Reference {m.group(1)}">[{m.group(1)}]</a></sup>', s)
    return re.sub(r"\s*\[(\d+(?:\s*,[^\]\[<>]*)+)\]", lambda m: "<sup>[" + ",".join((q.group(1) + L(q.group(2)) + q.group(3)) if (q := re.fullmatch(r"(\s*)(\d+)(\s*)", x)) else x for x in m.group(1).split(",")) + "]</sup>", s)
_PRTOOLS = ('<div class="pr-tools"><button type="button" class="pr-btn" data-print><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M7 8.5V3.5h10v5M7 17.5H5a1.5 1.5 0 0 1-1.5-1.5v-6A1.5 1.5 0 0 1 5 8.5h14a1.5 1.5 0 0 1 1.5 1.5v6a1.5 1.5 0 0 1-1.5 1.5h-2M7 14h10v6.5H7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>Print or save as PDF</button>'
            '<button type="button" class="pr-btn" data-listen><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.8 7.8 0 0 1 0 11" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>Read aloud</button></div>')
_STL = {"shortage": ("t-red", "Short supply"), "limited": ("t-amber", "Limited supply"), "delisting": ("t-amber", "Funding change"), "discontinued": ("t-stop", "Discontinued"),
        "in_supply": ("t-green", "Available"), "unverified": ("t-grey", "Supply not confirmed")}
_HIT = {"shortage", "limited", "delisting", "discontinued"}
def _hd_med(m):   # as renderMedPage() + availLine() in template.html
    e = H.escape; GEN = e(str(meds.get("generatedAt", "")))
    rows = [r for sid in m.get("supplyIds", []) for r in meds["medicines"] if r.get("id") == sid]
    rows = [r for r in rows if r.get("status") != "discontinued"] or rows
    rank = {"discontinued": 4, "shortage": 3, "limited": 2, "delisting": 2, "unverified": 1, "in_supply": 0}
    r = sorted(rows, key=lambda x: -rank.get(x.get("status"), 0))[0] if rows else None
    def exp(x):
        q = re.search(r"shortage is expected from (.+)$", x.get("statusLabel") or "")
        return ("Shortage expected from " + q.group(1) + (" to " + x["expectedReturn"] if x.get("expectedReturn") and x["expectedReturn"] != "—" else "") + ".") if q else ""
    ex = next((y for y in (exp(x) for x in rows) if y), "")
    if r:
        c, l = _STL.get(r.get("status"), _STL["unverified"]); some = r.get("status") in _HIT and any(x.get("status") not in _HIT for x in rows)
        sl = (f'<span class="tag {c}">{e(l)}</span><span class="sl-d">{"Not every brand or strength. " if some else ""}{f"<b>{e(ex)}</b> " if ex else ""}TGA records checked {GEN}.</span>'
              '<a href="/supply">See supply detail</a>')
    else: sl = f'<span class="sl-d">Not in the daily TGA check (last run {GEN}). Ask your pharmacist.</span><a href="/supply">Supply &amp; shortages</a>'
    stamp = f'<p class="stamp">{e(m["generic"])} · sold as {e(", ".join(m["brands"]))}</p>' if m.get("brands") else ""
    return '<a class="backlink" href="/medicines">\u2190 Back to all medicines</a>' + _hd("", e(m["name"]).replace("Medroxyprogesterone", "Medroxy&shy;progesterone"), _ct(m.get("summary", ""), "med-" + m["id"]),
               stamp + f'<p class="statusline"><span class="sl-h">Available in Australia?</span>{sl}</p>' + _PRTOOLS)
_ERACT = ('<div class="er-actions"><button type="button" class="er-listen" aria-pressed="false">▶ Listen to this guide</button><button type="button" class="er-print">Print or save as PDF</button>'
          '<a class="er-back" href="/easy" data-link>All Easy Read guides</a><a class="er-back" href="/" data-link>Main website</a></div>')
def _nice(s):
    q = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s or "")
    return f'{int(q.group(3))} {["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][int(q.group(2))-1]} {q.group(1)}' if q else (s or "")
def _hd_easy(g, sub, upd=None, act=True):   # as renderEasyGuide() / renderEasyRead(): the Easy Read cover
    e = H.escape; D = content["easyread"]
    return (f'<div class="er-cover"><p class="er-kick">{e(D.get("kicker", ""))}</p><h1>{e(g["title"])}</h1><p class="er-sub">{e(sub)}</p>' +
            (f'<p class="er-upd">Last checked {e(_nice(upd))}</p>' if upd else "") + (_ERACT if act else "") + "</div>")
_ju = lambda s: re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
for _p, _k in CVIEW.items():
    if _k == "about" and "about" in content:
        _a = content["about"]; _in = list(_a.get("intro") or []) if isinstance(_a.get("intro"), list) else [_a.get("intro") or ""]
        HEAD[_p] = _hd("About this site", H.escape(_a.get("title") or "About GAMSA"), _ct(_in[0] if _in else "", "about"), "".join(f"<p>{_ct(x, 'about')}</p>" for x in _in[1:]))
    elif _k in content:
        _c = content[_k]; _i = _c.get("intro", ""); HEAD[_p] = _hd(_c.get("kicker") or "Overview guide", H.escape(_c.get("title", "")), _ct(" ".join(_i) if isinstance(_i, list) else _i, _p[1:]))
# v19.7 speed (13 Nov 2026): the first body section's heading and opening paragraphs go in the HTML too ("block pre"), so the
# largest paragraph paints with the HTML on desktop (was ~2.1 s, after app.js). setView() keeps it by id and patches it in place;
# under 1100 px the CSS hides it until then (the contents box above it arrives with the script); no-JS readers get the noscript copy.
def _pre(v, s, key="body", C=None, i=0):   # -> (html, whole section written?)
    if not isinstance(s, dict) or s.get("premiums") or s.get("pro"): return "", False
    ps, L = [], s.get(key) or []
    for b in L:
        if not isinstance(b, str) or re.match(r"^PBS information \(not GAMSA(’|')s own\):", b): break
        ps.append(f"<p>{C(b)}</p>")
    whole = len(ps) == len(L) and set(s) <= {"h", key, "nav"}
    return ((f'<section class="block pre" id="sec-{v}-{i}" tabindex="-1"><h2>{H.escape(s.get("h", ""))}</h2>' + "".join(ps) + "</section>") if ps else ""), whole and bool(ps)
for _p, _k in CVIEW.items():
    if _p not in HEAD or _k not in content: continue
    _c, _v = content[_k], VIEWID[_p][2:]
    if _k != "about" and not _c.get("kicker"): HEAD[_p] += '<p class="quick pre"><a href="/medicines">Looking for one medicine? See the A\u2013Z \u2192</a></p>'   # as renderContent()
    _C = (lambda t: _ct(t, "")) if _k == "about" else (lambda t, v=_v: _ct(t, v))
    for _i, _s in enumerate((_c.get("sections") or [])[:2]):   # the second section only after a whole first one (nothing above it can still grow)
        _h, _w = _pre(_v, _s, "paras" if _k == "about" else "body", _C, _s.get("idx", _i) if isinstance(_s, dict) else _i); HEAD[_p] += _h   # v20.1: a starting page keeps its sections' old ids
        if not _w: break
HEAD["/easy"] = _hd_easy({"title": content["easyread"].get("title", "Easy Read guides")}, "Short guides in easy to read words, with pictures. Pick the one you need.", act=False)
for _s in re.findall(r"'(<div class=\"page-head\"><p class=\"kicker\">About this site</p><h1 tabindex=\"-1\">What’s changed</h1>[^']*</div>)'", html): HEAD["/changes"] = _ju(_s)
# v19.7 speed2 (16 Nov 2026): /alerts head and its first section ("How to subscribe") from renderAlerts' own strings, so the
# largest paragraph paints with the HTML (was ~2.2 s, after the data). No contents box arrives above it, so it shows on phones too.
_al = [re.search(r"'(<div class=\"page-head\"><p class=\"kicker\">Clinicians</p><h1 tabindex=\"-1\">Shortage alerts</h1>[^']*</div>)'", html),
       re.search(r"'(<section class=\"block\" id=\"al-how\"[^']*)'\+\s*'(<p class=\"note\">[^']*</section>)'", html)]
if not all(_al): raise SystemExit("build.py: renderAlerts head/al-how strings not found (alerts prerender)")
HEAD["/alerts"] = _ju(_al[0].group(1) + (_al[1].group(1) + _al[1].group(2)).replace('class="block"', 'class="block pre"', 1))
VIEWGRP = json.loads("{" + re.search(r"var VIEWGRP=\{(.*?)\};", html, re.S).group(1) + "}")   # the view's colour group class, as route() adds it
for _r, _x in SPL.items(): VIEWGRP.update({_k[0]: VIEWGRP[_r] for _k in _x["kids"]})   # sub-pages take their starting page's group, as route() does
def _nj_trim(nj):   # the head carries the h1 and intro; the noscript copy keeps the rest
    return re.sub(r"^<h1>.*?</h1>(?:<p>(?:(?!<p>).)*?</p>)*", "", nj, count=1, flags=re.S)

NOJS = {p: _nj_content(content[k]) + (f"<p>{H.escape(REVIEW_TXT[p])}</p>" if p in REVIEW_PAGES else "") for p, k in CVIEW.items() if k in content}
NOJS.update(_nj_hubs())
NOJS["/changes"] = _nj_changes(content["changes"])
NOJS["/easy"] = (f"<h1>{H.escape(content['easyread'].get('title', 'Easy Read guides'))}</h1><ul>" +
                 "".join(f'<li><a href="/easy/{g["id"]}">{H.escape(g["title"])}</a>: {H.escape(g.get("subtitle", ""))}</li>' for g in content["easyread"]["guides"]) + "</ul>")
NOJS["/medicines"] = ("<h1>Medicines A–Z</h1><ul>" + "".join(f'<li><a href="/medicines/{m["id"]}">{H.escape(m["name"])}</a>: {_md(sentence(m.get("summary", "")))}</li>'
                      for m in sorted(medinfo["medicines"], key=lambda m: m["name"].lower())) + "</ul>")
NOJS["/alerts"] = ("<h1>Shortage alerts</h1><p>Medicines under a current TGA shortage notice, checked " + H.escape(str(meds.get("generatedAt", ""))) +
                   '. Feed: <a href="/feed.xml">gamsa.au/feed.xml</a>. With JavaScript turned on, this page can also make a feed for only the medicines you choose.</p><ul>' + "".join(f'<li>{H.escape(r.get("brand", ""))} {H.escape(r.get("strengthLabel", ""))}: {H.escape(r.get("statusLabel") or str(r.get("status")))}</li>'
                   for r in meds["medicines"] if r.get("status") not in (None, "in_supply", "unverified")) + "</ul>")

# v19.5 R5 (7 Nov 2026, layout shift): the "Updated" note under a page's heading is also written into the static page, as
# chgNote() in template.html draws it, so it is on screen from the first paint instead of pushing the page down when the
# script runs (/sightings CLS 0.18 on phones). chgNote() still redraws it (same node, same place) and drops it after 3 months.
def _upd_static(body, view, path, hd=None):
    _m = re.search(r'<div class="view on[^"]*" id="' + re.escape(view) + '">', body)   # v19.7: the view may carry group classes (acc c-...)
    if not _m: return body
    start = _m.start()
    nxt = body.find('<div class="view', start + 10)
    ph = body.find('<div class="page-head">', start)
    if ph < 0 or (nxt > -1 and ph > nxt): ph = body.find('<div class="er-cover">', start)   # CWV r2: Easy Read covers too (chgNote does)
    if ph < 0 or (nxt > -1 and ph > nxt): return body
    i, depth = ph, 0
    for m in re.finditer(r"<div\b|</div>", body[ph:]):
        depth += 1 if m.group(0) != "</div>" else -1
        if depth == 0: i = ph + m.end(); break
    else: return body
    today = datetime.date.today()
    L = sorted([c for c in content["changes"] if path in (c.get("pages") or [])
                and (today - datetime.date.fromisoformat(c["date"])).days <= 92], key=lambda c: c["date"], reverse=True)
    if not L: return body
    c = L[0]; y, mo, d = c["date"].split("-")
    short = f'{int(d)} {["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][int(mo)-1]} {y}'
    _us = " upd-s" if hd and body.startswith('<div class="page-head"', ph) else ""
    note = (f'<aside class="upd upd-b{_us}" aria-label="Recent change">Updated {short} · '   # Ted, 30 Nov 2026: small pill, date and link only
            f'<a href="/changes">What’s changed</a></aside>')
    return body[:i] + note + body[i:]


# v19.6 (review item 9): shortage cards, the checked date and the home "Supply today" strip are in the page HTML at build
# time; the script still redraws them from the same data on load (template.html renderMeds / renderStats / the stamp).
_S2M = {sid: m["id"] for m in medinfo["medicines"] for sid in m.get("supplyIds", [])}
_ST = {"shortage": ("t-red", "Short supply", "In short supply across Australia. Your pharmacy may need to order it in, or supply an approved alternative."),
       "limited": ("t-amber", "Limited supply", "Supply of this one is limited. It is worth speaking with your pharmacist early so they can track down stock for you, rather than leaving it to the last day."),
       "delisting": ("t-amber", "Funding change", "Still made, but how it is subsidised is changing. Ask your prescriber what that means for what you pay."),
       "discontinued": ("t-stop", "Discontinued", "No longer supplied in Australia. You will need a different brand or medicine \u2014 speak with your prescriber.")}
def _ssr_supply():
    e = H.escape; GEN = str(meds.get("generatedAt", ""))
    hit = [m for m in meds["medicines"] if m.get("status") in _ST]
    def back(m): return m.get("status") in ("shortage", "limited") and m.get("expectedReturn") and m["expectedReturn"] != "\u2014"
    def due(m):
        try: return datetime.datetime.strptime(m["expectedReturn"], "%d %B %Y").timestamp() if back(m) else float("inf")
        except Exception:
            try: return datetime.datetime.fromisoformat(m["expectedReturn"]).timestamp() if back(m) else float("inf")
            except Exception: return float("inf")
    groups, gi = [], {}
    for m in hit:
        k = "|".join([m.get("genericName") or m.get("brand") or "", m.get("strengthLabel") or "", m.get("form") or ""]).lower()
        if k not in gi: gi[k] = len(groups); groups.append([])
        groups[gi[k]].append(m)
    rank = {"discontinued": 4, "shortage": 3, "limited": 2, "delisting": 2, "unverified": 1}
    def link(m, label):
        mid = _S2M.get(m["id"], "")
        return f'<a href="/medicines/{e(mid)}">{label}</a>' if mid else label
    out = []
    for g in groups:
        g = sorted(g, key=lambda m: (due(m), str(m.get("brand"))))
        top = sorted(g, key=lambda m: -rank.get(m["status"], 0))[0]; c, l, say = _ST[top["status"]]
        mid = _S2M.get(g[0]["id"], ""); name = top.get("genericName") or top.get("brand")
        head = (f'<li class="med{" med-group" if len(g) > 1 else ""}"' + (f' data-href="#/med/{e(mid)}"' if mid else "") +
                f'><div class="med-top"><div><div class="med-name">{link(g[0], e(name))}' +
                (f' <span class="dose">{e(top["strengthLabel"])}</span>' if top.get("strengthLabel") else "") + "</div>")
        if len(g) > 1:
            head += f'<p class="med-brands">{len(g)} brands affected</p></div><span class="tag {c}">{l}</span></div><p class="med-say">{e(say)}</p><ul class="med-bl">'
            for m in g:
                n = (m.get("brands") or [m.get("brand")])[0]
                head += f"<li><b>{e(n)}</b>" + (f", back around {e(m['expectedReturn'])}" if back(m) else "") + "</li>"
            out.append(head + "</ul></li>")
        else:
            m = g[0]; b = ", ".join(m.get("brands") or [])
            head += (f'<p class="med-brands">Sold as <b>{e(b)}</b></p>' if b else "") + f'</div><span class="tag {c}">{l}</span></div><p class="med-say">{e(say)}</p>'
            if back(m): head += f'<p class="med-meta">Expected back in full supply around {e(m["expectedReturn"])}.</p>'
            if m.get("sourceUrl"): head += f'<p class="med-meta"><a href="{e(m["sourceUrl"])}" target="_blank" rel="noopener">Official record</a></p>'
            out.append(head + "</li>")
    seen = {_S2M.get(m["id"], m["id"]) for m in hit}; n, p = len(seen), len(hit)
    strip = f'<span class="dot"></span><span><b>{n} medicine{"" if n == 1 else "s"}</b>' + (f" ({p} product{'' if p == 1 else 's'})" if p != n else "") + f" under a TGA shortage notice \u00b7 checked {e(GEN)} \u2192</span>"
    return "".join(out), f"Checked against TGA records on {e(GEN)}.", strip
def _ssr(body):
    cards, stamp, strip = _ssr_supply()
    body = body.replace('<span class="stamp" id="stamp"></span>', f'<span class="stamp" id="stamp">{stamp}</span>', 1)
    body = body.replace('<ul class="plain" id="affected" aria-live="polite"></ul>', f'<ul class="plain" id="affected" aria-live="polite">{cards}</ul>', 1)
    return body.replace('id="homeLive" href="/supply" data-link>Medicine supply updates</a>', f'id="homeLive" href="/supply" data-link>{strip}</a>', 1)

_NONE = ""; _NJPRE, _PREMARK = "<style>#main>.view>.pre{display:none}#main>.view>.upd-s{display:flex!important}</style>", "<"   # v19.7 speed: no-JS readers see the noscript copy only
def write(path, title, desc, view, schema, noindex=False, nojs=None, full=None, hd=None):
    full = full or full_title(title)   # home too: the same title the app sets after in-app navigation (B-28, 23 Oct 2026)
    extra = ld(schema) + ('<meta name="robots" content="noindex">\n' if noindex else "")
    tx = TXURL.get(re.sub(r"^/medicines/", "/med/", path))   # v21.5 speed: this page's own words, loaded just before app.js
    top = head(full, desc, path, PRELOAD + (f'<link rel="preload" href="{tx}" as="script">\n' if tx else "") + extra).replace("__ROUTING__", ' data-routing="path"')
    nj = NOJS.get(path) if nojs is None else nojs
    hd = HEAD.get(path) if hd is None else hd   # CWV r2: the page head in the HTML, before the noscript copy
    grp = VIEWGRP.get({"v-med": "/med", "v-easy-guide": "/easy-guide"}.get(view, path)) if hd else None   # only with a built head (static /supply measured a 0.03 shift with it)
    cls = "view on" + (f" acc c-{grp}" if grp else "") + (" hubv" if view in ("v-trans", "v-clinicians", "v-allies") else "")
    body = page.replace("__TITLE__", H.escape(full), 1) \
               .replace(f'<div class="view" id="{view}">', f'<div class="{cls}" id="{view}">' + (hd or "") + (f"<noscript>{_NJPRE if hd and _PREMARK in hd else _NONE}{_dl_sizes((re.sub(r'^<h1>.*?</h1>', '', nj, 1) if path == '/alerts' else _nj_trim(nj)) if hd else nj)}</noscript>" if nj else ""), 1)
    if tx: body = body.replace(f'<script src="/{APP}">', f'<script src="{tx}"></script><script src="/{APP}">', 1)
    body = _upd_static(body, view, path, hd)   # v19.7: upd-s = hidden on phones until the script keeps it (the text under it arrives with the script)
    if view in ("v-supply", "v-home"): body = _ssr(body)
    # Cloudflare Pages serves /costs from costs.html (and /costs/ needs a redirect if it were a folder)
    out = D/"index.html" if path == "/" else D/(path.strip("/") + ".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(shell(top, body))

_cv = {p for p, k in CVIEW.items() if k in content and k not in _SHARED}
if _cv != {r for r in TXT if not r.startswith(("/med/", "/easy/")) and r != "all"}:   # v21.5: CVIEW and the LAZY table must agree
    raise SystemExit(f"build.py: page text files and CVIEW differ: {sorted(_cv ^ {r for r in TXT if not r.startswith(('/med/', '/easy/')) and r != 'all'})}")
urls = []
for path, title in TITLES.items():
    _in = content[CVIEW[path]]["intro"] if path in CVIEW else ""
    desc = where_desc(VIEWDESC.get(path) or sentence(" ".join(_in) if isinstance(_in, list) else _in))
    if path == "/":
        schema = {"@context": "https://schema.org", "@graph": [ORG,
                  {"@type": "WebSite", "name": ORG["name"], "url": SITE + "/", "inLanguage": "en-AU",
                   "publisher": {"@id": SITE + "/#org"}}]}
        schema["@graph"][0]["@id"] = SITE + "/#org"
    else:
        schema = {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": title,
                  "url": SITE + path, "description": desc, "inLanguage": "en-AU",
                  "author": AUTHOR, "publisher": ORG}
        _rd = REVIEW_ISO.get(path, REVIEWED_ISO)   # v19.7 B4; v21.1 1a
        schema.update({"reviewedBy": AUTHOR, "lastReviewed": _rd, "dateModified": _rd})
    write(path, title, desc, VIEWID[path], schema, noindex=(path == "/search"), full=SEOT.get(path))
    if path != "/search": urls.append(path)   # /sightings and /feedback indexed too (v18.1.1, Ted 15 Oct); /search stays noindex

for m in medinfo["medicines"]:
    path = "/medicines/" + m["id"]
    short = m["name"].split(" (")[0]
    title = short   # B-28: the site and place now follow the name (full_title), in place of ": doses, cost and supply"
    seo = SEO.get(m["id"], {})
    desc = seo.get("description") or where_desc(sentence(m.get("summary", "")))
    page_ld = {"@type": "MedicalWebPage", "name": m["name"],
              "url": SITE + path, "description": desc, "inLanguage": "en-AU",
              "about": {"@type": "Substance", "name": m["name"], "activeIngredient": m["generic"]},   # B-16: not "Drug" (a Product type: Google then wants offers/reviews)
              "author": AUTHOR, "reviewedBy": AUTHOR, "publisher": ORG,
              "lastReviewed": datetime.datetime.strptime(m["reviewed"], "%d %B %Y").date().isoformat() if m.get("reviewed") else REVIEWED_ISO}   # per-page review date when the page has one
    nm = short[0].lower() + short[1:] if short.split()[0].lower() in m["generic"].lower() else short
    pl = short.split()[-1].endswith("s") and not short.endswith("ss")
    qa = [(f"What {'are' if pl else 'is'} {nm}?", "What it is"),
          (f"How {'are' if pl else 'is'} {nm} used?", "How it is used"),
          (f"How much {'do' if pl else 'does'} {nm} cost on the PBS?", "Cost and PBS"),
          (f"How should {nm} be stored?", "Storage and disposal")]
    faq = []
    for q, h in qa:
        sec = next((x for x in m["sections"] if x.get("h") == h), None)
        txt = " ".join(b for b in (sec or {}).get("body", []) if isinstance(b, str))
        txt = re.sub(r"\s*\[\d+(?:[,\s]*\d+)*\]", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", txt)).strip()
        if len(txt) > 900:   # v19.9: cut at the last full sentence (it used to cut mid-word at 900 characters, before the links were removed)
            txt = txt[:900]; _e = max(txt.rfind(". "), txt.rfind("? "), txt.rfind("! "))
            txt = txt[:_e + 1] if _e > 300 else txt.rsplit(" ", 1)[0] + "\u2026"
        if txt: faq.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": txt}})
    for x in seo.get("faq", []):   # v19.5 R5b: questions people search for, answered from facts already on the page
        faq.append({"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}})
    page_ld["dateModified"] = page_ld["lastReviewed"]   # v21.1 1a
    schema = {"@context": "https://schema.org", "@graph": [page_ld] + ([{"@type": "FAQPage", "mainEntity": faq}] if faq else [])}
    _s0 = (m.get("sections") or [None])[0]
    _pr = "" if not _s0 or (_s0.get("h") == "What is monitored" and m.get("bloodTests")) else _pre("med", _s0, C=lambda t: _ct(t, "med-" + m["id"]))[0]
    write(path, title, desc, "v-med", schema, nojs=_nj_med(m), full=seo.get("title"), hd=_hd_med(m) + _pr)
    urls.append(path)

for g in content["easyread"]["guides"]:
    path = "/easy/" + g["id"]
    desc = where_desc(g["title"] + " — " + g["subtitle"] + ". An Easy Read guide in short sentences with pictures.")
    write(path, g["title"] + " (Easy Read)", desc, "v-easy-guide",
          {"@context": "https://schema.org", "@type": "MedicalWebPage", "name": g["title"] + " (Easy Read)",
           "url": SITE + path, "description": desc, "inLanguage": "en-AU", "author": AUTHOR, "publisher": ORG,
           "dateModified": REVIEWED_ISO, "lastReviewed": REVIEWED_ISO, "reviewedBy": AUTHOR}, nojs=_nj_easy(g),
          hd=_hd_easy(g, g.get("subtitle", ""), g.get("checked") or g.get("updated")))
    urls.append(path)

# unknown paths: the home page, marked noindex
write("/", TITLES["/"], BASE_DESC, "v-home", {"@context": "https://schema.org", "@type": "WebPage"}, noindex=True)
shutil.move(D/"index.html", D/"404.html")
write("/", TITLES["/"], BASE_DESC, "v-home",
      {"@context": "https://schema.org", "@graph": [dict(ORG, **{"@id": SITE + "/#org"}),
       {"@type": "WebSite", "name": ORG["name"], "url": SITE + "/", "inLanguage": "en-AU",
        "publisher": {"@id": SITE + "/#org"}}]})

today = datetime.date.today().isoformat()
(D/"sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    "".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
_S2M = {sid: m["id"] for m in medinfo["medicines"] for sid in (m.get("supplyIds") or [])}
# v19.7: names for the "Make your own feed" titles (functions/feed.js). Names only: the filter itself works on any slug.
_fns = "// Written by build.py from content/medicines.json (v19.7). Do not edit by hand.\nexport const FEED_NAMES = " + json.dumps({m["id"]: m["name"] for m in medinfo["medicines"]}, indent=1, sort_keys=True, ensure_ascii=False) + ";\n"
_fnf = R/"functions/_lib/feed_names.js"
if not _fnf.exists() or _fnf.read_text() != _fns: _fnf.write_text(_fns)
def _rss():
    import email.utils, datetime
    items = []
    for r in meds["medicines"]:
        if r.get("status") in (None, "in_supply", "unverified"): continue
        name = r.get("brand", "") + (" (" + r["strengthLabel"] + ")" if r.get("strengthLabel") else "")
        st = r.get("statusLabel") or str(r.get("status")).replace("_", " ").title()
        d = r.get("lastVerified") or meds.get("generatedAt", "")
        try: dt = datetime.datetime.fromisoformat(str(d)[:10]).replace(tzinfo=datetime.timezone.utc)
        except Exception: dt = datetime.datetime.now(datetime.timezone.utc)
        link = SITE + "/supply"
        slug = _S2M.get(r.get("id"), "")   # v19.7: each item names its medicine page, so /feed?m=... (functions/feed.js) can pick items
        items.append("<item><title>" + H.escape(f"{st}: {name}") + "</title><link>" + link + "</link>" + (f'<category domain="{SITE}/medicines">{slug}</category>' if slug else "") + "<guid isPermaLink=\"false\">" + H.escape(f"gamsa-{r.get('id', name)}-{r.get('status')}") + "</guid><pubDate>" + email.utils.format_datetime(dt) + "</pubDate><description>" + H.escape((r.get("note") or st) + (" Not returning" if "not returning" in str(r.get("expectedReturn", "")).lower() else " Expected return: " + str(r.get("expectedReturn", "—"))) + ". TGA status as checked " + str(meds.get("generatedAt", "")) + ".") + "</description></item>")
    (D/"feed.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>GAMSA shortage alerts</title><link>' + SITE + '/supply</link><description>Gender-affirming medicines in Australia under a current TGA shortage notice. Rebuilt daily.</description><language>en-au</language>' + "".join(items) + "</channel></rss>\n")
_rss()
(D/"robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
if (R/"static").exists():
    shutil.copytree(R/"static", D, dirs_exist_ok=True)
if "/about" in TITLES and (D/"_redirects").exists():   # B-09: the About page takes over /about (static/_redirects sends it to /disclaimer otherwise)
    (D/"_redirects").write_text("".join(l for l in (D/"_redirects").read_text().splitlines(True) if l.split()[:1] != ["/about"]))
# v19.5: the download counter (functions/_lib/download.js) answers /guides|clinicians|allies/<file>, where _redirects may not
# reach, so the old file names there are copied into a small module it reads.
if (D/"_redirects").exists():
    _fr = {p[0]: p[1] for p in (l.split() for l in (D/"_redirects").read_text().splitlines())
           if len(p) >= 2 and re.match(r"^/(guides|clinicians|allies)/[^/]+\.(pdf|zip)$", p[0], re.I)}
    _frs = "// Written by build.py from static/_redirects (v19.5). Do not edit by hand.\nexport const FILE_REDIRECTS = " + json.dumps(_fr, indent=1, sort_keys=True) + ";\n"
    _frf = R/"functions/_lib/file_redirects.js"
    if not _frf.exists() or _frf.read_text() != _frs: _frf.write_text(_frs)

# Dec 2026: the handover guide (docs/handover-guide.md) is shown behind the admin area's email login at /admin/guide
# (functions/admin/guide.js). Its text is copied into a small module that page reads, so editing the .md file on
# GitHub updates the page with the next build.
# The module is always written (the admin pages fail to load without it), even if the .md file has gone missing.
_gm = R/"docs/handover-guide.md"
_gmt = _gm.read_text(encoding="utf-8") if _gm.exists() else "# GAMSA handover guide\n\nThe file docs/handover-guide.md is missing from the repository.\n"
# The guide's pictures (docs/handover-pictures/*.svg) go into the same module, to be drawn inside the page so they
# use the site's fonts. Each picture's ids get its own prefix (several pictures share one page), and a picture with
# anything that could run or fetch something (a script, an event attribute, an outside link or image) is left out.
def _guide_pic(name, svg):
    if re.search(r"<script|<foreignObject|<iframe|<image\b|<use\b|\son[a-z]+\s*=|javascript:|xlink:href|href\s*=\s*\"(?!#)|url\(\s*['\"]?(?!#)|@import", svg, re.I):
        print("guide picture left out (unsafe content):", name); return None
    svg = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<metadata\b.*?</metadata>\s*", "", svg, flags=re.S)   # content-credential data: not drawn
    p = "p" + re.sub(r"[^a-z0-9]", "", name.lower()) + "-"
    svg = re.sub(r'\bid="([^"]+)"', lambda m: f'id="{p}{m.group(1)}"', svg)
    svg = re.sub(r"url\(#([^)\s]+)\)", lambda m: f"url(#{p}{m.group(1)})", svg)
    svg = re.sub(r'href="#([^"]+)"', lambda m: f'href="#{p}{m.group(1)}"', svg)
    svg = re.sub(r'aria-(labelledby|describedby)="([^"]+)"', lambda m: f'aria-{m.group(1)}="' + " ".join(p + t for t in m.group(2).split()) + '"', svg)
    svg = re.sub(r"<svg\b([^>]*)>", lambda m: "<svg" + re.sub(r'\s(width|height|xmlns:[a-z0-9]+)="[^"]*"', "", m.group(1)) + ' focusable="false">', svg, count=1)
    return svg.strip()
_gp = {}
for _f in sorted((R/"docs/handover-pictures").glob("*.svg")) if (R/"docs/handover-pictures").is_dir() else []:
    _x = _guide_pic(_f.name, _f.read_text(encoding="utf-8"))
    if _x: _gp[_f.name] = _x
_gms = ("// Written by build.py from docs/handover-guide.md and docs/handover-pictures/ (Dec 2026). Do not edit by hand.\n"
        "export const GUIDE_MD = " + json.dumps(_gmt, ensure_ascii=False) + ";\n"
        "export const GUIDE_PICS = " + json.dumps(_gp, ensure_ascii=False) + ";\n")
_gmf = R/"functions/_lib/guide_md.js"
if not _gmf.exists() or _gmf.read_text(encoding="utf-8") != _gms: _gmf.write_text(_gms, encoding="utf-8")

# v19 security (24 Oct 2026). Browsers report anything this policy blocks to /api/csp-report (functions/api/csp-report.js);
# Ted reads the totals on /admin -> "Blocked-content reports". 'unsafe-inline' stays in style-src because the pages and
# their script use many style="" attributes. The Report-Only trial checks whether the <style> blocks could be locked to
# this build's own hashes (style="" attributes still allowed): if /admin shows no "style-src-elem" lines for a few weeks,
# that rule can be moved into the enforced policy.
CSP_BASE = [
    "default-src 'self'",
    "script-src 'self' " + SCRIPT_HASH + " https://static.cloudflareinsights.com https://challenges.cloudflare.com",
    "frame-src https://challenges.cloudflare.com",
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self'",
    "img-src 'self' data:",
    "connect-src 'self' https://cloudflareinsights.com",
    "frame-ancestors 'none'", "base-uri 'self'", "form-action 'self'", "object-src 'none'",
    "upgrade-insecure-requests",
]
CSP_REPORT = ["report-uri /api/csp-report"]   # report-uri: sent at once by Chrome, Safari and Firefox (report-to was not delivered in tests)
_STYLE_HASHES = sorted({"'sha256-" + base64.b64encode(hashlib.sha256(_s.encode()).digest()).decode() + "'"
                        for _f in D.rglob("*.html") for _s in re.findall(r"<style[^>]*>(.*?)</style>", _f.read_text(), re.S)})
csp = "; ".join(CSP_BASE + CSP_REPORT)
csp_trial = "; ".join([d for d in CSP_BASE if d != "upgrade-insecure-requests"] +   # not allowed in a Report-Only policy
                      ["style-src-elem 'self' " + " ".join(_STYLE_HASHES), "style-src-attr 'unsafe-inline'"] + CSP_REPORT)
(D/"_headers").write_text("\n".join([
    "/*",
    "  Content-Security-Policy: " + csp,
    "  Content-Security-Policy-Report-Only: " + csp_trial,
    "  Strict-Transport-Security: max-age=31536000; includeSubDomains",
    "  X-Content-Type-Options: nosniff",
    "  X-Frame-Options: DENY",
    "  Referrer-Policy: strict-origin-when-cross-origin",
    "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "  Cross-Origin-Opener-Policy: same-origin",
    # B-15 (24 Oct 2026): the site script has its content hash in its name, so it can be cached for a year and never revalidated;
    # the fonts keep their names, so they get a year without "immutable" (a reload still checks them)
    "/js/*",
    "  Cache-Control: public, max-age=31536000, immutable",
    "/fonts/*",
    "  Cache-Control: public, max-age=31536000",
    "",
]))
n = sum(1 for _ in D.rglob("*.html")) - 1
# D-03: nothing like {{NAME}} or {{PBS:field}} may reach the published files
_left = [str(f) for f in [R/"index.html", R/"preview.html"] + sorted(D.rglob("*"))
         if f.is_file() and f.suffix in (".html", ".js", ".xml", ".json", ".txt", ".css")
         and re.search(r"\{\{[A-Za-z_][A-Za-z0-9_:]*\}\}", f.read_text(errors="ignore"))]
if _left: raise SystemExit("FAIL: unreplaced {{...}} placeholder in: " + ", ".join(_left[:10]))
print(f"Built dist/: {n} pages, sitemap with {len(urls)} URLs, {len(_FIGS)} figures; preview.html for local viewing")
