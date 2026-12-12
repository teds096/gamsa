// npm test   (run from workers/helper)
import test from "node:test";
import assert from "node:assert/strict";
import { due, clock } from "../src/timetable.js";
import { kindFor, authOf, htmlToText } from "../src/mail.js";

const files = (iso) => due(new Date(iso)).map((j) => j.file + (j.inputs.kind ? ":" + j.inputs.kind : ""));

test("uptime every 15 minutes, nothing else at a quiet time", () => {
  assert.deepEqual(files("2026-12-12T07:15:00Z"), ["uptime.yml"]);
  assert.deepEqual(files("2026-12-12T07:14:58Z"), ["uptime.yml"]);   // a tick a little early still rounds to 07:15
});

test("daily refresh at 19:00 UTC, monthly on the 1st at 19:30 UTC", () => {
  assert.deepEqual(files("2026-12-12T19:00:00Z"), ["uptime.yml", "refresh.yml:daily"]);
  assert.deepEqual(files("2027-01-01T19:30:00Z"), ["uptime.yml", "refresh.yml:monthly"]);
  assert.deepEqual(files("2027-01-01T19:00:00Z"), ["uptime.yml", "refresh.yml:daily"]);
});

test("Adelaide times follow daylight saving", () => {
  // Monday 14 Dec 2026 09:00 ACDT (UTC+10:30) = Sunday 13 Dec 22:30 UTC
  assert.deepEqual(files("2026-12-13T22:30:00Z"), ["uptime.yml", "weekly-digest.yml"]);
  // Monday 15 Jun 2026 09:00 ACST (UTC+9:30) = Sunday 14 Jun 23:30 UTC
  assert.deepEqual(files("2026-06-14T23:30:00Z"), ["uptime.yml", "weekly-digest.yml"]);
  // 2 Jan 2027 03:15 ACDT = 1 Jan 16:45 UTC backup; 09:00 ACDT = 1 Jan 22:30 UTC monthly check
  assert.deepEqual(files("2027-01-01T16:45:00Z"), ["uptime.yml", "d1-backup.yml"]);
  assert.deepEqual(files("2027-01-01T22:30:00Z"), ["uptime.yml", "monthly-check.yml"]);
  // 2 Jul 2027 09:00 ACST = 1 Jul 23:30 UTC
  assert.deepEqual(files("2027-07-01T23:30:00Z"), ["uptime.yml", "monthly-check.yml"]);
});

test("expiry check asks for the token date; analytics Monday afternoon", () => {
  const j = due(new Date("2026-12-13T22:45:00Z"));   // Mon 14 Dec 09:15 ACDT
  assert.deepEqual(j.map((x) => x.file), ["uptime.yml", "expiry.yml"]);
  assert.equal(j[1].inputs.token_expires, "?");
  assert.deepEqual(files("2026-12-14T02:45:00Z"), ["uptime.yml", "analytics.yml"]);   // 13:15 ACDT
});

test("every job fires exactly once over a year (except uptime)", () => {
  const n = {};
  for (let t = Date.parse("2027-01-01T00:00:00Z"); t < Date.parse("2028-01-01T00:00:00Z"); t += 15 * 60e3)
    for (const j of due(new Date(t))) { const k = j.file + (j.inputs.kind || ""); n[k] = (n[k] || 0) + 1; }
  assert.equal(n["refresh.ymldaily"], 365);
  assert.equal(n["refresh.ymlmonthly"], 12);
  assert.equal(n["d1-backup.yml"], 12);
  assert.equal(n["monthly-check.yml"], 12);
  assert.equal(n["browsers.yml"], 12);
  assert.equal(n["weekly-digest.yml"], 52);
  assert.equal(n["expiry.yml"], 52);
  assert.equal(n["analytics.yml"], 52);
});

test("clock gives 24-hour time", () => {
  assert.equal(clock(new Date("2026-12-12T00:05:00Z"), "UTC").hh, 0);
});

test("mail kinds, Cloudflare auth verdicts, html to text", () => {
  assert.equal(kindFor("updates@gamsa.au"), "alert");
  assert.equal(kindFor("enquiries@gamsa.au"), "enquiry");
  assert.equal(authOf("mx.cloudflare.net; spf=pass smtp.mailfrom=x; dkim=pass header.d=x; dmarc=pass header.from=x"), "spf=pass dkim=pass dmarc=pass");
  assert.equal(authOf("evil.example; spf=pass"), "");
  assert.equal(htmlToText("<p>Hi&nbsp;there</p><script>x</script><p>Bye</p>"), "Hi there\nBye");
});

test("the Worker and the site create the same mail table", async () => {
  const { SCHEMA } = await import("../src/mail.js");
  const { MAIL_TABLE } = await import("../../../functions/_lib/util.js");
  assert.equal(SCHEMA, MAIL_TABLE);
});
