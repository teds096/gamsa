// /admin/hub (Dec 2026) — the GAMSA hub: tasks, repeating checks, handover notes, history, and "How the site is doing".
// The page itself is in functions/_lib/hub_page.js; its data comes from /admin/api/hub and /admin/api/live, and the
// GitHub figures (open issues, last runs, supply data date, last change) from GitHub's public addresses.
import { servePage } from "../_lib/adminpage.js";
import { HUB_PAGE } from "../_lib/hub_page.js";

export function onRequestGet({ data }) {
  return servePage(HUB_PAGE, data && data.admin, { connect: ["https://api.github.com", "https://raw.githubusercontent.com"] });
}
