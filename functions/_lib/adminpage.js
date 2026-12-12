// Serves an admin-area page (Dec 2026) with its own strict headers: a fresh nonce-only Content-Security-Policy,
// no caching, no indexing, no referrer, no framing. Not a route.
import { SECURITY_HEADERS } from "./util.js";

export const attr = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// page: HTML with {{nonce}}, {{mode}}, {{who}} and {{signout}} placeholders. connect: extra hosts the page may fetch.
export function servePage(page, admin, { connect = [] } = {}) {
  const nonce = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(16))));
  const a = admin || { via: "key" }, access = a.via === "access";
  const csp = ["default-src 'none'", "script-src 'nonce-" + nonce + "'", "style-src 'nonce-" + nonce + "'",
    "connect-src 'self'" + (connect.length ? " " + connect.join(" ") : ""), "img-src 'self' data:", "font-src 'self'",
    "base-uri 'none'", "form-action 'none'", "frame-ancestors 'none'", "report-uri /api/csp-report"].join("; ");
  const html = page.split("{{nonce}}").join(nonce)
    .split("{{mode}}").join(access ? "access" : "key")
    .split("{{who}}").join(attr(a.email))
    .split("{{signout}}").join(access ? '<a href="/cdn-cgi/access/logout">Sign out</a>' : "");
  return new Response(html, {
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store, no-transform",
      "Content-Security-Policy": csp,
      ...SECURITY_HEADERS,
      "Cross-Origin-Opener-Policy": "same-origin",
      "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    },
  });
}
