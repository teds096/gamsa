// Cloudflare Access (email login) for the admin area: /admin, /admin/hub, /admin/guide and /admin/api/*.
// Not a route: it exports no onRequest handler.
//
// How the lock works (Dec 2026):
//   1. Cloudflare Access (Zero Trust, free plan) guards gamsa.au/admin and everything under it. Anyone who opens it
//      must sign in first. Today the only sign-in method is a Cloudflare account login, so the person needs their
//      own Cloudflare account under an email on the policy. Only addresses on the Access policy get in. To let
//      someone in or out: Cloudflare dashboard > Zero Trust > Access controls > Policies > edit the GAMSA admin
//      policy > Emails. Nothing in this repo has to change. (An emailed one-time code can be added as a sign-in
//      method under Zero Trust > Settings > Authentication, but that also changes the account's other Access apps.)
//   2. As a second check, the Functions verify the signed login token Access adds to every request
//      (Cf-Access-Jwt-Assertion header, or the CF_Authorization cookie): the signature against the team's public
//      keys, the issuer, the audience (AUD) tag, and the expiry. A request that did not come through Access,
//      such as one sent to gamsa.pages.dev, is refused.
//
// ACCESS_TEAM and ACCESS_AUD below are filled in once the Access application exists. They are not secrets: the
// team address is public and the AUD tag is printed inside every login token. While ACCESS_TEAM is empty, the
// admin pages keep the old lock instead: paste the admin key (ADMIN_TOKEN) once per tab.
// Both can also be set as Cloudflare Pages variables of the same names, which win over the values here.

// Set up 12 Dec 2026: Zero Trust team "dry-recipe-12a8", Access application "GAMSA admin" (gamsa.au/admin).
// If the application is ever made again, copy its new AUD tag here (Access > Applications > GAMSA admin >
// Additional settings > Application Audience (AUD) Tag), or nobody can get into the admin pages.
export const ACCESS_TEAM = "https://dry-recipe-12a8.cloudflareaccess.com";
export const ACCESS_AUD = "b2ad636d2761e3782595537f3ab58b5dff4857412b5584b8a3f62b06a303e0b4";
export const ADMIN_HOST = "gamsa.au";

export function accessConfig(env = {}) {
  const team = String(env.ACCESS_TEAM || ACCESS_TEAM || "").trim().replace(/\/+$/, "");
  const aud = String(env.ACCESS_AUD || ACCESS_AUD || "").trim();
  if (!/^https:\/\/[a-z0-9-]+\.cloudflareaccess\.com$/.test(team)) return null;
  return { team, aud };
}

// ---------- base64url ----------
function b64urlBytes(s) {
  s = String(s).replace(/-/g, "+").replace(/_/g, "/");
  while (s.length % 4) s += "=";
  const bin = atob(s), out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
const b64urlJson = (s) => JSON.parse(new TextDecoder().decode(b64urlBytes(s)));

// ---------- the team's public keys, cached in this server instance for an hour ----------
let certCache = { team: "", at: 0, keys: new Map() };
async function teamKeys(team, fresh) {
  if (!fresh && certCache.team === team && Date.now() - certCache.at < 3600e3 && certCache.keys.size) return certCache.keys;
  const r = await fetch(team + "/cdn-cgi/access/certs", { cf: { cacheTtl: 300 } });
  if (!r.ok) throw new Error("certs " + r.status);
  const j = await r.json(), keys = new Map();
  for (const k of (j && Array.isArray(j.keys)) ? j.keys : []) {
    if (!k || k.kty !== "RSA" || !k.kid) continue;
    keys.set(k.kid, await crypto.subtle.importKey("jwk", { kty: "RSA", n: k.n, e: k.e, alg: "RS256", ext: true },
      { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]));
  }
  certCache = { team, at: Date.now(), keys };
  return keys;
}

// Returns the token's claims if it is a valid Access login for this team and application, otherwise null.
export async function verifyAccessToken(token, cfg, now = Date.now()) {
  if (!cfg || typeof token !== "string" || token.length > 8192) return null;
  const parts = token.split(".");
  if (parts.length !== 3) return null;
  let head, body;
  try { head = b64urlJson(parts[0]); body = b64urlJson(parts[1]); } catch { return null; }
  if (!head || head.alg !== "RS256" || !head.kid || !body || typeof body !== "object") return null;
  let keys;
  try {
    keys = await teamKeys(cfg.team, false);
    if (!keys.has(head.kid)) keys = await teamKeys(cfg.team, true);   // keys are rotated now and then
  } catch { return null; }
  const key = keys.get(head.kid);
  if (!key) return null;
  let ok = false;
  try {
    ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64urlBytes(parts[2]),
      new TextEncoder().encode(parts[0] + "." + parts[1]));
  } catch { ok = false; }
  if (!ok) return null;
  const t = Math.floor(now / 1000), skew = 60;
  if (body.iss !== cfg.team) return null;
  const aud = Array.isArray(body.aud) ? body.aud : [body.aud];
  if (cfg.aud ? !aud.includes(cfg.aud) : !aud.some((a) => typeof a === "string" && a)) return null;
  if (typeof body.exp !== "number" || body.exp < t - skew) return null;
  if (typeof body.nbf === "number" && body.nbf > t + skew) return null;
  return body;
}

export function accessTokenOf(request) {
  const h = request.headers.get("Cf-Access-Jwt-Assertion");
  if (h) return h.trim();
  const m = /(?:^|;\s*)CF_Authorization=([^;]+)/.exec(request.headers.get("Cookie") || "");
  return m ? m[1].trim() : "";
}

// Who is signed in, or null.
export async function accessUser(request, cfg) {
  const claims = await verifyAccessToken(accessTokenOf(request), cfg);
  if (!claims) return null;
  return { email: String(claims.email || claims.common_name || "signed in").slice(0, 200) };
}
