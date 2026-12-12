// /admin/api/review (Dec 2026) — the lists and buttons of the admin page (/admin): feedback, pharmacists, held
// reports, sightings and blocked-content reports. The same code as /api/admin (functions/api/admin.js), but behind
// the admin area's lock (functions/admin/_middleware.js: email login, or the admin key until that is set up).
// Only the page's own buttons are allowed here; the robots' "ack", "mailack" and "tidy" stay on /api/admin.
import { json, readJson, ensureSchema } from "../../_lib/util.js";
import { reviewGet, reviewPost } from "../../api/admin.js";

const PAGE_ACTIONS = new Set(["delete", "publish", "approve", "block", "newkey", "done"]);   // done: Dec 2026, feedback and emails

export async function onRequestGet({ request, env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  await ensureSchema(env);
  return reviewGet(request, env);
}

export async function onRequestPost({ request, env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  const { b, res } = await readJson(request, 8192);
  if (res) return res;
  if (!PAGE_ACTIONS.has(String(b.action || ""))) return json({ ok: false, error: "action" }, 400);
  await ensureSchema(env);
  return reviewPost(env, b);
}
