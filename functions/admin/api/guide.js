// /admin/api/guide (Dec 2026) — the private part of the handover guide: the "Accounts and access to hand over"
// section, which maps every account and who holds it, so it is kept in the site's database instead of the public
// repo (D1 hub_docs, coll "guide", id "accounts"; every change logged in hub_log). Behind the admin area's lock
// (functions/admin/_middleware.js). Shown and edited on /admin/guide.
//   GET              {ok, md, html, version, updated}   (md "" while nothing is saved)
//   POST {md}        save new text, then the same as GET
import { json, readJson } from "../../_lib/util.js";
import { readDoc, writeDoc } from "../../_lib/hubstore.js";
import { markdownToHtml } from "../../_lib/markdown.js";

const MAX_MD = 32 * 1024;

async function current(env) {
  const d = await readDoc(env, "guide", "accounts");
  const md = d && d.data && typeof d.data.md === "string" ? d.data.md : "";
  return { ok: true, md, html: md ? markdownToHtml(md).html : "", version: d ? d.version : 0, updated: d ? d.updated : null };
}

export async function onRequestGet({ env }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  return json(await current(env));
}

export async function onRequestPost({ request, env, data }) {
  if (!env.DB) return json({ ok: false, error: "not-configured" }, 503);
  const { b, res } = await readJson(request, MAX_MD + 1024);
  if (res) return res;
  const md = typeof b.md === "string" ? b.md.replace(/\r\n?/g, "\n") : null;
  if (md === null || md.length > MAX_MD) return json({ ok: false, error: "size" }, 400);
  const who = data && data.admin && data.admin.email ? data.admin.email : (data && data.admin ? data.admin.via : null);
  const r = await writeDoc(env, { op: "set", coll: "guide", id: "accounts", data: { md } }, who);
  if (r.error) return json({ ok: false, error: r.error }, r.error === "busy" ? 409 : 400);
  return json(await current(env));
}
