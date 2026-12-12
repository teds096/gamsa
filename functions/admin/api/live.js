// /admin/api/live (Dec 2026) — fresh figures from the site's own database for the hub (/admin/hub).
// Counts only (no names, emails or messages): what is waiting on /admin, totals, and the download/outreach counter.
// Behind the admin area's lock (functions/admin/_middleware.js).
import { json, ensureSchema } from "../../_lib/util.js";

const DAYS = 14;

export async function onRequestGet({ env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  await ensureSchema(env);
  const DB = env.DB, since = new Date(Date.now() - DAYS * 864e5).toISOString();
  const n = async (sql, ...a) => { try { return ((await DB.prepare(sql).bind(...a).first()) || {}).n || 0; } catch { return null; } };
  const waiting = {
    feedbackNew: await n("SELECT COUNT(*) AS n FROM feedback WHERE notified = 0"),
    feedback: await n("SELECT COUNT(*) AS n FROM feedback"),
    pending: await n("SELECT COUNT(*) AS n FROM pharmacists WHERE state='pending'"),
    held: await n("SELECT COUNT(*) AS n FROM pharmacy_reports r JOIN pharmacists p ON p.ahpra = r.ahpra WHERE p.state='approved' AND r.published=0 AND r.created > ?", since),
    keyless: await n("SELECT COUNT(*) AS n FROM pharmacists WHERE state='approved' AND key_hash IS NULL"),
    sightingsHeld: await n("SELECT COUNT(*) AS n FROM sightings WHERE published=0 AND created > ?", since),
  };
  const recent = {
    sightings: await n("SELECT COUNT(*) AS n FROM sightings WHERE created > ?", since),
    reports: await n("SELECT COUNT(*) AS n FROM pharmacy_reports WHERE published=1 AND created > ?", since),
    csp: await n("SELECT COALESCE(SUM(count), 0) AS n FROM csp_reports WHERE day >= ?", since.slice(0, 10)),
  };
  const totals = {
    fb: waiting.feedback,
    si: await n("SELECT COUNT(*) AS n FROM sightings"),
    pr: await n("SELECT COUNT(*) AS n FROM pharmacy_reports"),
    ph: await n("SELECT COUNT(*) AS n FROM pharmacists"),
    phWait: waiting.pending,
  };
  let counts = [];
  try {
    counts = (await DB.prepare("SELECT kind, key, SUM(n*(day>=date('now','-6 day'))) AS n, SUM(n) AS t, MAX(day) AS d " +
      "FROM counts GROUP BY kind, key ORDER BY n DESC LIMIT 500").all()).results || [];
  } catch { counts = []; }   // the counter table is made on the first download
  return json({ ok: true, at: new Date().toISOString(), days: DAYS, waiting, recent, totals, counts });
}
