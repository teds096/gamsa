// Incoming email (Dec 2026). Cloudflare Email Routing hands each message for enquiries@gamsa.au and
// updates@gamsa.au to this Worker (a "Send to a Worker" rule in the Cloudflare dashboard).
//   1. Normal delivery first: the message is forwarded to FORWARD_TO (Ted's inbox, a verified Email Routing
//      destination, kept as a Worker secret so the address is not in this public repository).
//   2. Then a copy goes into the site database (table "mail"), so it shows in the admin inbox at gamsa.au/admin
//      and the daily inbox check can tell Ted it is waiting. Text only: attachments stay in the forwarded email,
//      and only their names are kept. Rows older than 12 months are removed by the monthly clean-up.
// updates@ is the address to give government sites for their email alerts (TGA, Health, NHMRC). Those emails
// are filed as kind "alert"; the weekly update check lists the ones about GAMSA topics.
// If anything after the forward fails, the email has still reached Ted's inbox.
import PostalMime from "postal-mime";

const MAX_READ = 512 * 1024;    // only the first 512 KB is read for the copy: keeps the Worker inside its CPU limit
const MAX_TEXT = 20000;         // characters of text kept per email
const PER_DAY = 300;            // more than this in a day is not copied (protects the database from a flood)

export const SCHEMA = "CREATE TABLE IF NOT EXISTS mail (id INTEGER PRIMARY KEY AUTOINCREMENT, received TEXT NOT NULL, " +
  "kind TEXT NOT NULL, to_addr TEXT NOT NULL, from_addr TEXT NOT NULL, from_name TEXT, subject TEXT, body TEXT, " +
  "attachments TEXT, size INTEGER, auth TEXT, message_id TEXT UNIQUE, forwarded INTEGER NOT NULL DEFAULT 0, " +
  "status TEXT NOT NULL DEFAULT 'new', done TEXT, notified INTEGER NOT NULL DEFAULT 0)";

export function kindFor(to) {
  return /^(updates|alerts)@/i.test(String(to || "").trim()) ? "alert" : "enquiry";
}

// Cloudflare's own SPF/DKIM/DMARC verdicts: the FIRST Authentication-Results header, from mx.cloudflare.net.
export function authOf(headerValue) {
  const h = String(headerValue || "");
  if (!/^\s*mx\.cloudflare\.net\b/i.test(h)) return "";
  return ["spf", "dkim", "dmarc"].map((k) => { const m = h.match(new RegExp("\\b" + k + "=(\\w+)", "i")); return k + "=" + (m ? m[1].toLowerCase() : "none"); }).join(" ");
}

export function htmlToText(html) {
  return String(html || "")
    .replace(/<(script|style|head)\b[\s\S]*?<\/\1>/gi, " ")
    .replace(/<br\s*\/?>|<\/(p|div|li|tr|h\d)>/gi, "\n")
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'")
    .replace(/[ \t]+/g, " ").replace(/ *\n */g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}

async function readStart(stream, limit) {
  const reader = stream.getReader(), parts = [];
  let n = 0;
  while (n < limit) {
    const { value, done } = await reader.read();
    if (done) break;
    parts.push(value); n += value.byteLength;
  }
  try { await reader.cancel(); } catch { /* already finished */ }
  const out = new Uint8Array(Math.min(n, limit));
  let at = 0;
  for (const p of parts) { const take = Math.min(p.byteLength, out.length - at); out.set(p.subarray(0, take), at); at += take; if (at >= out.length) break; }
  return out;
}

export async function handleEmail(message, env) {
  const to = String(message.to || "").toLowerCase(), now = new Date().toISOString();
  let forwarded = 0, forwardError = null;
  if (env.FORWARD_TO) {
    try { await message.forward(env.FORWARD_TO); forwarded = 1; }
    catch (e) { forwardError = e; console.error("forward failed:", String((e && e.message) || e).slice(0, 200)); }
  } else {
    console.error("FORWARD_TO is not set, so this email was only filed in the admin inbox");
  }

  if (env.DB) {
    try {
      await env.DB.prepare(SCHEMA).run();
      const today = now.slice(0, 10);
      const n = ((await env.DB.prepare("SELECT COUNT(*) AS n FROM mail WHERE received >= ?").bind(today).first()) || {}).n || 0;
      if (n >= PER_DAY) { console.error("over " + PER_DAY + " emails today: not copied"); }
      else {
        const raw = await readStart(message.raw, MAX_READ);
        const e = await PostalMime.parse(raw);
        const from = (e.from && e.from.address) || String(message.from || "");
        const text = (e.text && e.text.trim()) ? e.text : htmlToText(e.html);
        const files = (e.attachments || []).map((a) => a.filename || a.mimeType || "file").filter(Boolean).slice(0, 20).join(", ");
        const cut = (message.rawSize || 0) > MAX_READ ? "\n\n[Long email: only the start is kept here. The whole email is in the inbox it was forwarded to.]" : "";
        await env.DB.prepare("INSERT OR IGNORE INTO mail (received, kind, to_addr, from_addr, from_name, subject, body, attachments, size, auth, message_id, forwarded) " +
          "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
          .bind(now, kindFor(to), to.slice(0, 200), from.toLowerCase().slice(0, 200), String((e.from && e.from.name) || "").slice(0, 200),
            String(e.subject || message.headers.get("subject") || "").slice(0, 500), (String(text || "").slice(0, MAX_TEXT) + cut),
            files || null, message.rawSize || null, authOf(message.headers.get("authentication-results")),
            String(e.messageId || message.headers.get("message-id") || "").slice(0, 300) || null, forwarded)
          .run();
      }
    } catch (err) {
      console.error("could not file the email in the admin inbox:", String((err && err.message) || err).slice(0, 300));
    }
  }
  // A failed forward is raised after the copy is filed, so it shows as an error in the Worker's logs
  // and in Email Routing's activity list, instead of passing silently.
  if (forwardError) throw forwardError;
}
