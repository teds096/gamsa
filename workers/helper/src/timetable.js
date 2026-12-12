// What the helper starts, and when (Dec 2026). The Worker's timer fires every 15 minutes (wrangler.toml);
// due(time) lists the GitHub workflows to start at that moment. Times in Adelaide follow daylight saving by
// themselves. GitHub's own schedules stay in each workflow as a back-up: a late GitHub run sees that the
// on-time run already happened and stops (the "gate" job at the top of those workflows).
//
// To change a time, edit the line here and push to main; Cloudflare redeploys the Worker by itself.
export const ADELAIDE = "Australia/Adelaide";

export const JOBS = [
  // workflow file          zone       when                                                      extra inputs
  ["uptime.yml",            "UTC",     () => true],                                             // every 15 minutes
  ["refresh.yml",           "UTC",     (t) => t.hh === 19 && t.mm === 0,                         { kind: "daily" }],
  ["refresh.yml",           "UTC",     (t) => t.d === 1 && t.hh === 19 && t.mm === 30,           { kind: "monthly" }],
  ["d1-backup.yml",         ADELAIDE,  (t) => t.d === 2 && t.hh === 3 && t.mm === 15],
  ["monthly-check.yml",     ADELAIDE,  (t) => t.d === 2 && t.hh === 9 && t.mm === 0],
  ["browsers.yml",          "UTC",     (t) => t.d === 3 && t.hh === 19 && t.mm === 45],
  ["weekly-digest.yml",     ADELAIDE,  (t) => t.wd === "Mon" && t.hh === 9 && t.mm === 0],
  ["expiry.yml",            ADELAIDE,  (t) => t.wd === "Mon" && t.hh === 9 && t.mm === 15,     { token_expires: "?" }],
  ["analytics.yml",         ADELAIDE,  (t) => t.wd === "Mon" && t.hh === 13 && t.mm === 15],
];

const fmt = {};
export function clock(date, timeZone) {
  fmt[timeZone] = fmt[timeZone] || new Intl.DateTimeFormat("en-US", { timeZone, year: "numeric", month: "numeric", day: "numeric",
    hour: "numeric", minute: "numeric", weekday: "short", hourCycle: "h23" });
  const p = Object.fromEntries(fmt[timeZone].formatToParts(date).map((x) => [x.type, x.value]));
  return { y: +p.year, m: +p.month, d: +p.day, hh: +p.hour % 24, mm: +p.minute, wd: p.weekday };
}

// The timer's own time, rounded to the minute, so a tick that starts a few seconds late still counts.
export function due(date) {
  const t = new Date(Math.round(date.getTime() / 60e3) * 60e3);
  return JOBS.filter(([, zone, when]) => when(clock(t, zone))).map(([file, , , inputs]) => ({ file, inputs: { ...(inputs || {}) } }));
}
