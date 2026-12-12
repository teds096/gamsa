// TEMPORARY (12 Dec 2026): can Cloudflare's servers read the government pages that stall GitHub's? Removed after the test.
const URLS = [
  "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people",
  "https://www.nhmrc.gov.au/health-advice/guidelines-care-trans-and-gender-diverse-people/advice-puberty-suppressants",
  "https://www.tga.gov.au/news/safety-alerts",
  "https://www.tga.gov.au/news/news",
  "https://www.tga.gov.au/feeds/alert/safety-alerts.xml",
  "https://www.tga.gov.au/feeds/article/news.xml",
  "https://www.health.gov.au/news",
];
const UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140 Safari/537.36 GAMSA-update-watch";
export async function onRequestGet() {
  const out = await Promise.all(URLS.map(async (u) => {
    const t = Date.now();
    try {
      const r = await fetch(u, { headers: { "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "en-AU,en;q=0.9" }, signal: AbortSignal.timeout(25000) });
      const txt = await r.text();
      return { u, status: r.status, bytes: txt.length, ms: Date.now() - t, server: r.headers.get("server"), title: (txt.match(/<title>([^<]{0,120})/i) || [])[1] || txt.slice(0, 80) };
    } catch (e) { return { u, error: String(e).slice(0, 200), ms: Date.now() - t }; }
  }));
  return new Response(JSON.stringify(out, null, 1), { headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
}
