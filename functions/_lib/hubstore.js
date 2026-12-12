// The GAMSA hub's lists (Dec 2026), kept in the site's D1 database next to feedback and reports. Not a route.
//
// The hub moved here from Ted's claude.ai page ("GAMSA hub"), whose tracker kept three collections of JSON documents:
//   sections  the groups (A Must do, B Should do, Reference, Without Claude ...)
//   items     the tasks, checks and notes inside them
//   meta      a few single documents: release, status, plan, downloads, analytics, d1
// They are stored as they were, one row per document, so nothing was lost in the move:
//   hub_docs (coll, id, data JSON, version, updated)
// Every change is also written to hub_log with the document as it was before, so a mistake can be undone by hand
// (D1 console: SELECT * FROM hub_log WHERE doc = 'B-04' ORDER BY id DESC). Nothing here deletes a hub row.

// "guide" holds the parts of the handover guide that stay out of the public repo (guide/accounts: the accounts
// list). It is read and saved by /admin/api/guide and is not sent to the hub page.
export const COLLS = ["sections", "items", "meta", "guide"];
export const ID_RE = /^[A-Za-z0-9_.:-]{1,80}$/;
export const MAX_DOC = 64 * 1024;
const MAX_PER_COLL = 3000;

let ready = null;
export function ensureHubSchema(env) {
  if (!ready) ready = env.DB.batch([
    env.DB.prepare("CREATE TABLE IF NOT EXISTS hub_docs (coll TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL, " +
      "version INTEGER NOT NULL DEFAULT 1, updated TEXT NOT NULL, PRIMARY KEY (coll, id))"),
    env.DB.prepare("CREATE TABLE IF NOT EXISTS hub_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, who TEXT, " +
      "coll TEXT NOT NULL, doc TEXT NOT NULL, op TEXT NOT NULL, before TEXT, patch TEXT)"),
  ]).catch((e) => { ready = null; throw e; });
  return ready;
}

export async function readAll(env) {
  await ensureHubSchema(env);
  const { results } = await env.DB.prepare("SELECT coll, id, data, version, updated FROM hub_docs ORDER BY coll, id").all();
  const out = { sections: [], items: [], meta: [] };
  for (const r of results || []) {
    if (!out[r.coll]) continue;
    let data;
    try { data = JSON.parse(r.data); } catch { continue; }
    out[r.coll].push({ id: r.id, data, version: r.version, updated: r.updated });
  }
  return out;
}

export async function readDoc(env, coll, id) {
  await ensureHubSchema(env);
  const r = await env.DB.prepare("SELECT data, version, updated FROM hub_docs WHERE coll = ? AND id = ?").bind(coll, id).first();
  if (!r) return null;
  let data;
  try { data = JSON.parse(r.data); } catch { return null; }
  return { data, version: r.version, updated: r.updated };
}

const plainObject = (v) => !!v && typeof v === "object" && !Array.isArray(v);

// op "update": the given top-level fields replace the stored ones (as the old hub did); other fields stay.
// op "set": the whole document is replaced, or made if it is new.
export async function writeDoc(env, { op, coll, id, data }, who) {
  if (!COLLS.includes(coll)) return { error: "coll" };
  if (!ID_RE.test(String(id || ""))) return { error: "id" };
  if (op !== "update" && op !== "set") return { error: "op" };
  if (!plainObject(data)) return { error: "data" };
  await ensureHubSchema(env);
  const DB = env.DB, now = new Date().toISOString();
  for (let attempt = 0; attempt < 3; attempt++) {
    const cur = await DB.prepare("SELECT data, version FROM hub_docs WHERE coll = ? AND id = ?").bind(coll, id).first();
    if (!cur && op === "update") return { error: "not-found" };
    if (!cur) {
      const n = await DB.prepare("SELECT COUNT(*) AS n FROM hub_docs WHERE coll = ?").bind(coll).first();
      if (n && n.n >= MAX_PER_COLL) return { error: "full" };
    }
    let base = {};
    if (cur) { try { base = JSON.parse(cur.data); } catch { base = {}; } }
    const next = op === "set" ? data : Object.assign({}, base, data);
    const text = JSON.stringify(next);
    if (text.length > MAX_DOC) return { error: "size" };
    const write = cur
      ? DB.prepare("UPDATE hub_docs SET data = ?, version = version + 1, updated = ? WHERE coll = ? AND id = ? AND version = ?")
        .bind(text, now, coll, id, cur.version)
      : DB.prepare("INSERT OR IGNORE INTO hub_docs (coll, id, data, version, updated) VALUES (?, ?, ?, 1, ?)").bind(coll, id, text, now);
    // logged only if the write above changed a row (both run in one transaction)
    const log = DB.prepare("INSERT INTO hub_log (at, who, coll, doc, op, before, patch) SELECT ?, ?, ?, ?, ?, ?, ? WHERE changes() > 0")
      .bind(now, who || null, coll, id, op, cur ? cur.data : null, JSON.stringify(data).slice(0, MAX_DOC));
    const [w] = await DB.batch([write, log]);
    if (w && w.meta && w.meta.changes > 0) return { ok: true, version: cur ? cur.version + 1 : 1, updated: now };
    // someone else saved first: try again on the fresh copy
  }
  return { error: "busy" };
}
