#!/usr/bin/env python3
"""Weekly: has anything new appeared on the clinical, policy or supply pages GAMSA relies on?

Added in v19.8 (Ted, 17 Nov 2026: "a news, guidelines, reference scraper for any clinical updates").
For each source page below it collects the link texts, headings and sentences that mention a GAMSA topic
(KEYWORDS), and compares them with data/watch-state.json. Anything not seen before is listed in /tmp/watch.md
and the script prints WATCH_NEW, so the workflow adds it to the open "watch" issue (GitHub emails Ted).
The first run for a page only records a baseline. Pages that do not load are skipped and tried next week.
It never changes the site: a person reads the item and decides whether a page needs updating.
Same manners as pi_check.py: one request at a time, a pause between pages, a time budget. Always exits 0.

Dec 2026 (Ted: "fix the weekly check"): NHMRC, the TGA and the Health Department stall or reset requests from
GitHub's servers (and Cloudflare's), so on 7 Dec only 5 of 10 sites were read. Now:
  - a page that will not load directly is read through the Internet Archive: the script asks the Archive to save
    a fresh copy (its "Save Page Now" service, which those sites let in) and reads that copy, if it is under 8 days old;
  - the TGA is read through its RSS feeds (its old safety alerts page moved), and its shortage alerts are added;
  - government alert emails sent to updates@gamsa.au (filed in the admin inbox by the gamsa-helper Worker) are
    checked for GAMSA topics too, when ADMIN_TOKEN is set;
  - a site that cannot be read either way is listed in /tmp/watch-unread.md and the script prints WATCH_UNREAD,
    so the workflow opens a "watchfail" issue (it closes itself once a later week reads every site).
"""
import datetime as dt, hashlib, html, json, os, pathlib, re, sys, time, urllib.parse
import requests

R = pathlib.Path(__file__).resolve().parents[1]
STATE = R / "data/watch-state.json"
BUDGET = 600  # seconds (Dec 2026: was 300; reading through the Internet Archive takes up to a minute a page)
SITE = "https://gamsa.au"
FRESH_DAYS = 8   # an Internet Archive copy older than this does not count as this week's reading
ARCHIVE_UA = {"User-Agent": "GAMSA-update-watch (+https://gamsa.au; weekly check of public health pages)"}
# A plain browser User-Agent with a GAMSA tag: NHMRC times out bot-style agents (17 Nov 2026).
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36 GAMSA-update-watch"}

SOURCES = [  # (name, url): listing or guideline pages, Australian sources first
    ("NHMRC under-18 guidelines", "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people"),
    ("NHMRC puberty suppressant advice", "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people/advice-puberty-suppressants"),
    ("AusPATH standards of care", "https://auspath.org.au/standards-of-care/"),
    # Dec 2026: the TGA's RSS feeds (its safety alerts page moved); every item has a title and a link
    ("TGA safety alerts", "https://www.tga.gov.au/feeds/alert/safety-alerts.xml"),
    ("TGA medicine shortage alerts", "https://www.tga.gov.au/feeds/alert/medicine-shortage-alerts.xml"),
    ("TGA news", "https://www.tga.gov.au/feeds/article/news.xml"),
    ("PBS news", "https://www.pbs.gov.au/info/news"),
    ("Australian Government health news", "https://www.health.gov.au/news"),
    ("Queensland Government statements", "https://statements.qld.gov.au/"),
    ("RCH gender service", "https://www.rch.org.au/adolescent-medicine/gender-service/"),
    ("UK PATHWAYS trial updates", "https://www.hra.nhs.uk/about-us/news-updates/"),
]

KEYWORDS = re.compile(
    r"puberty|gender|\btrans\b|transgender|non-binary|testosteron|estradiol|oestradiol|estrogen|oestrogen|"
    r"progesteron|spironolacton|cyproterone|androcur|bicalutamide|finasteride|dutasteride|gnrh|goserelin|"
    r"zoladex|leuprorelin|lucrin|eligard|triptorelin|reandron|testogel|androforte|primoteston|estradot|"
    r"estraderm|climara|sandrena|estrogel|progynova|zumenon|shortage|auspath|hormone", re.I)

# Shortage alerts name every medicine in short supply: only GAMSA's own medicines count there, not the word "shortage".
MEDICINES = re.compile(KEYWORDS.pattern.replace("shortage|auspath|hormone", "auspath"), re.I)
STRICT = {"https://www.tga.gov.au/feeds/alert/medicine-shortage-alerts.xml"}
# Alert emails are only listed (in the public issue) when they come from these senders and pass Cloudflare's DMARC check.
ALERT_SENDERS = ("tga.gov.au", "health.gov.au", "nhmrc.gov.au", "pbs.gov.au", "govdelivery.com")


def clean(s):
    s = re.sub(r"(?s)<!\[CDATA\[(.*?)\]\]>", r"\1", str(s or ""))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s)))).strip()


def feed_items(url, text, words=KEYWORDS):
    """Keyword items in an RSS or Atom feed: each item's title, matched on title and summary."""
    out = {}
    for block in re.findall(r"(?is)<(?:item|entry)\b.*?</(?:item|entry)>", text):
        def tag(name):
            m = re.search(rf"(?is)<{name}\b[^>]*>(.*?)</{name}>", block)
            return clean(m.group(1)) if m else ""
        title = tag("title")
        link = tag("link") or (re.search(r'(?is)<link\b[^>]*href="([^"]+)"', block) or [None, ""])[1]
        if 12 <= len(title) <= 400 and words.search(title + " " + tag("description") + " " + tag("summary")):
            out[hashlib.sha1(title.lower().encode()).hexdigest()[:16]] = (title[:300], urllib.parse.urljoin(url, html.unescape(link)) if link else url)
    return out


def items(url, text):
    """Keyword items on a page: {hash: (short text, link or page url)}."""
    if re.search(r"(?is)^\s*(<\?xml[^>]*>\s*)?<(rss|feed|rdf:RDF)\b", text):
        return feed_items(url, text, MEDICINES if url in STRICT else KEYWORDS)
    t = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", text)
    out = {}
    def add(s, link):
        s = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
        if 12 <= len(s) <= 400 and KEYWORDS.search(s):
            out[hashlib.sha1(s.lower().encode()).hexdigest()[:16]] = (s[:300], link)
    for href, a in re.findall(r'(?is)<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', t):
        add(a, urllib.parse.urljoin(url, html.unescape(href)))
    for h in re.findall(r"(?is)<h[1-4]\b[^>]*>(.*?)</h[1-4]>", t):
        add(h, url)
    body = re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(nav|header|footer)\b.*?</\1>", " ", t))
    for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", html.unescape(body))):
        add(s, url)
    return out

def fetch(url):
    """(page text, how it was read). Direct first; if the site turns GitHub's servers away, read a fresh Internet
    Archive copy instead (Dec 2026). Raises when neither works."""
    try:
        r = requests.get(url, headers=UA, timeout=15)
        r.raise_for_status()
        return r.text, ""
    except Exception as e:
        return archive_copy(url, f"the site turned GitHub away ({type(e).__name__})")


def archive_copy(url, why):
    """Ask the Internet Archive to save the page now ("Save Page Now", which these sites let in), then read that copy.
    If the save does not say where its copy is, use the newest good copy the Archive has, if it is under FRESH_DAYS old."""
    ts = None
    try:
        r = requests.get("https://web.archive.org/save/" + url, headers=ARCHIVE_UA, timeout=120, allow_redirects=False)
        m = re.search(r"/web/(\d{14})", r.headers.get("Location", "") + " " + r.headers.get("Content-Location", ""))
        ts = m.group(1) if m else None
    except Exception:
        pass
    for attempt in range(3):
        if ts:
            break
        try:
            rows = requests.get("https://web.archive.org/cdx/search/cdx", headers=ARCHIVE_UA, timeout=60, params={
                "url": url, "filter": "statuscode:200", "limit": "-1", "output": "json", "fastLatest": "true"}).json()
            ts = rows[-1][1] if len(rows) > 1 else None
            break
        except Exception:
            time.sleep(20)
    if not ts:
        raise RuntimeError(f"{why}, and the Internet Archive has no copy")
    when = dt.datetime.strptime(ts, "%Y%m%d%H%M%S").replace(tzinfo=dt.timezone.utc)
    if (dt.datetime.now(dt.timezone.utc) - when).days > FRESH_DAYS:
        raise RuntimeError(f"{why}, and the newest Internet Archive copy is from {when:%d %b %Y}")
    err = None
    for attempt in range(3):
        try:
            r = requests.get(f"https://web.archive.org/web/{ts}id_/{url}", headers=ARCHIVE_UA, timeout=60)
            r.raise_for_status()
            return r.text, f"via an Internet Archive copy of {when:%d %b}"
        except Exception as e:
            err = e; time.sleep(20)
    raise RuntimeError(f"{why}, and the Internet Archive copy would not load ({type(err).__name__})")


def alert_emails():
    """New government alert emails sent to updates@gamsa.au, as (source, subject, link) for those about GAMSA topics.
    Every new alert email is then marked as reported. Subjects only: the issue is public."""
    token = os.environ.get("ADMIN_TOKEN", "").strip()
    if not token:
        return []
    auth = {"Authorization": f"Bearer {token}"}
    try:
        r = requests.get(f"{SITE}/api/admin", params={"list": "mail", "kind": "alert", "new": "1"}, headers=auth, timeout=30)
        if r.status_code == 400:
            return []   # this site version has no mail list yet
        r.raise_for_status()
        rows = r.json().get("mail", [])
    except Exception as e:
        print(f"watch: could not read alert emails ({type(e).__name__})"); return []
    out = []
    for m in rows:
        dom = str(m.get("from_addr", "")).rsplit("@", 1)[-1].lower()
        trusted = any(dom == d or dom.endswith("." + d) for d in ALERT_SENDERS) and "dmarc=pass" in str(m.get("auth") or "")
        subject = clean(m.get("subject"))
        if trusted and subject and KEYWORDS.search(subject + " " + str(m.get("body") or "")[:5000]):
            out.append((f"Email alert from {dom}", subject[:300], f"{SITE}/admin?show=mail"))
    if rows:
        try:
            requests.post(f"{SITE}/api/admin", json={"action": "mailack", "ids": [int(m["id"]) for m in rows]}, headers=auth, timeout=30)
        except Exception as e:
            print(f"watch: could not mark alert emails as reported ({type(e).__name__})")
    return out


def main():
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    start, new, skipped, via = time.time(), [], [], []
    for name, url in sorted(SOURCES, key=lambda s: state.get(s[1], {}).get("checked", "")):
        if time.time() - start > BUDGET:
            skipped.append((name, url, "out of time")); continue
        try:
            text, how = fetch(url)
        except Exception as e:
            skipped.append((name, url, str(e)[:160] or type(e).__name__)); time.sleep(2); continue
        if how:
            via.append(f"{name} ({how})")
        found = items(url, text)
        old = state.get(url)
        if old is not None:
            seen = set(old.get("seen", []))
            for k, (s, link) in found.items():
                if k not in seen:
                    new.append((name, s, link))
            seen |= set(found)
        else:
            seen = set(found)
        state[url] = {"name": name, "checked": time.strftime("%Y-%m-%d"), "seen": sorted(seen)[-3000:]}
        STATE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
        time.sleep(3)
    new += alert_emails()
    lines = []
    if new:
        lines += [f"New items on pages GAMSA watches ({time.strftime('%d %b %Y')}). Read each and decide whether a page needs updating:", ""]
        for name, s, link in new[:60]:
            lines.append(f"- **{name}**: {s} ({link})")
        if len(new) > 60: lines.append(f"- ...and {len(new) - 60} more")
    if via:
        lines += ["", "Read through the Internet Archive (the site turns GitHub's servers away): " + "; ".join(via)]
    if skipped:
        lines += ["", "Not checked this time (tried again next week): " + "; ".join(f"{n} ({why})" for n, _, why in skipped)]
    pathlib.Path("/tmp/watch.md").write_text("\n".join(lines) + "\n")
    print(f"watch: {len(new)} new, {len(via)} read through the Internet Archive, {len(skipped)} not read")
    for n, _, why in skipped: print(f"watch: not read: {n}: {why}")
    if new: print("WATCH_NEW")
    if skipped:
        pathlib.Path("/tmp/watch-unread.md").write_text("\n".join([
            f"The weekly update check ({time.strftime('%d %b %Y')}) could not read these sites, directly or through the Internet Archive:", "",
            *[f"- **{n}**: {why}. Look at it by hand: {u}" for n, u, why in skipped], "",
            "Their email alerts (sent to updates@gamsa.au) still reach the admin inbox if you are subscribed. "
            "This issue closes itself when a later weekly check reads every site."]) + "\n")
        print("WATCH_UNREAD")

if __name__ == "__main__":
    try: main()
    except Exception as e: print("watch failed:", e)
    sys.exit(0)
