// /admin/api/hub (Dec 2026) — the hub's lists (sections, items, meta) for /admin/hub. Behind the admin area's lock
// (functions/admin/_middleware.js). Storage and rules: functions/_lib/hubstore.js.
//   GET                                  every document: {ok, sections:[{id,data,version,updated}], items, meta}
//   POST {op:"update"|"set", coll, id, data}   save one document (update = change only the fields given)
// There is no delete: the page never removes a row, it marks it done or moves it.
import { json, readJson } from "../../_lib/util.js";
import { readAll, writeDoc, MAX_DOC } from "../../_lib/hubstore.js";

export async function onRequestGet({ env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  const all = await readAll(env);
  return json({ ok: true, at: new Date().toISOString(), ...all });
}

export async function onRequestPost({ request, env, data }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  const { b, res } = await readJson(request, MAX_DOC + 2048);
  if (res) return res;
  const who = data && data.admin && data.admin.email ? data.admin.email : (data && data.admin ? data.admin.via : null);
  const r = await writeDoc(env, { op: String(b.op || ""), coll: String(b.coll || ""), id: String(b.id || ""), data: b.data }, who);
  if (r.error) return json({ ok: false, error: r.error }, r.error === "not-found" ? 404 : r.error === "busy" ? 409 : 400);
  return json({ ok: true, ...r });
}
