// Runs before every admin route: /admin, /admin/hub, /admin/guide and /admin/api/* (Dec 2026).
//
// With Cloudflare Access set up (functions/_lib/access.js has the team address), every request must carry a valid
// Access login token: Cloudflare asks for the email address and a one-time code before the request gets here, and
// this check makes sure nothing reaches the admin area any other way (for example through gamsa.pages.dev, which is
// sent to gamsa.au/admin instead).
//
// Before Access is set up, the old lock stays: the pages load as an empty shell that asks for the admin key, and
// every /admin/api/* call needs "Authorization: Bearer <ADMIN_TOKEN>", with the same ten-wrong-keys limit as /api/admin.
import { json, isAdmin, tooMany, SECURITY_HEADERS } from "../_lib/util.js";
import { accessConfig, accessUser, ADMIN_HOST } from "../_lib/access.js";

const SIGN_IN = `<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>GAMSA admin</title></head>
<body><main><h1>GAMSA admin</h1><p>Your sign-in has run out or did not go through.</p>
<p><a href="https://${ADMIN_HOST}/admin">Open gamsa.au/admin</a> and sign in with your email address again.</p></main></body></html>`;

export async function onRequest(context) {
  const { request, env } = context, url = new URL(request.url);
  const api = url.pathname.startsWith("/admin/api/");
  const cfg = accessConfig(env);
  context.data = context.data || {};

  if (cfg) {
    if (url.hostname !== ADMIN_HOST) return Response.redirect("https://" + ADMIN_HOST + url.pathname + url.search, 302);
    const who = await accessUser(request, cfg);
    if (!who) {
      if (api) return json({ ok: false, error: "signin" }, 401);
      return new Response(SIGN_IN, { status: 403, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", ...SECURITY_HEADERS } });
    }
    context.data.admin = { via: "access", email: who.email };
  } else if (api) {
    if (await tooMany(request, "adminbad", 10, 15 * 60e3, { peek: true })) return json({ ok: false, error: "busy" }, 429);
    if (!(await isAdmin(request, env))) {
      await tooMany(request, "adminbad", 10, 15 * 60e3);
      return json({ ok: false, error: "auth" }, 401);
    }
    context.data.admin = { via: "key" };
  } else {
    context.data.admin = { via: "key" };   // a page shell: it asks for the admin key itself
  }

  let res;
  try {
    res = await context.next();
  } catch (e) {
    console.error("admin error:", url.pathname, String((e && e.stack) || e).slice(0, 500));
    return api ? json({ ok: false, error: "server" }, 500)
      : new Response("Something went wrong. Wait a minute and reload the page.", { status: 500, headers: { "Content-Type": "text/plain; charset=utf-8" } });
  }
  const out = new Response(res.body, res);
  for (const [k, v] of Object.entries(SECURITY_HEADERS)) if (!out.headers.has(k)) out.headers.set(k, v);
  out.headers.set("Cache-Control", "no-store, no-transform");
  if (!out.headers.has("Content-Security-Policy")) out.headers.set("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'");
  return out;
}
