# gamsa-helper (Cloudflare Worker)

A small program that runs on Cloudflare, next to the website. It does two jobs, and needs no computer of yours.

1. **Starts the checks on time.** GitHub's own timer runs scheduled jobs hours late (in Dec 2026 the "every
   15 minutes" uptime check ran 2 or 3 times a day, and the daily refresh started 9 to 14 hours late). Every
   15 minutes this Worker tells GitHub which jobs are due, and GitHub starts them straight away. Those runs are
   named "On time: ..." in the Actions tab. GitHub's own timer stays as a back-up: if this Worker stops, the jobs
   still run, just late, and an issue labelled `ontime` opens to say so.
2. **Files emails in the admin inbox.** Email to enquiries@gamsa.au (and updates@gamsa.au, the address used for
   government email alerts) comes here first. It is forwarded to the usual inbox exactly as before, and a copy
   goes into the site's database, so it shows in gamsa.au/admin and the daily inbox check can say it is waiting.

The timetable is in `src/timetable.js` (Adelaide times follow daylight saving). The email part is in `src/mail.js`.
Cloudflare redeploys the Worker by itself whenever this folder changes on main.

## The two secrets

Set in Cloudflare: **Workers & Pages > gamsa-helper > Settings > Variables and Secrets**. Never put them in this
repository (it is public).

| Name | What it is |
|---|---|
| `GITHUB_TOKEN` | A GitHub token that may only start workflows in this repository. Lasts a year; the weekly renewal check opens a `renewal` issue a month before it runs out. |
| `FORWARD_TO` | The inbox that enquiries are forwarded to. It must be a verified destination in Cloudflare Email Routing. |

### Making (or renewing) the GitHub token

1. Open this link (signed in to GitHub as the repository owner). The name, expiry and permission are filled in:
   <https://github.com/settings/personal-access-tokens/new?name=gamsa-helper+on-time+starter&description=Lets+the+gamsa-helper+Cloudflare+Worker+start+the+gamsa+workflows+on+time&target_name=teds096&expires_in=366&actions=write>
2. Under **Repository access**, choose **Only select repositories** and pick **gamsa**.
3. Press **Generate token**, then copy it.
4. In Cloudflare, open gamsa-helper > Settings > Variables and Secrets, and add (or edit) the secret
   `GITHUB_TOKEN`, pasting the token as its value. Save.

The next quarter-hour shows an "On time: uptime check" run in GitHub's Actions tab.

## Setting it up from nothing

1. Cloudflare dashboard > **Workers & Pages > Create > Import a repository** > teds096/gamsa. Name: `gamsa-helper`.
   Root directory: `workers/helper`. Deploy command: `npx wrangler deploy`. Leave the rest as it is.
2. Add the two secrets above.
3. **Email Routing** (gamsa.au > Email > Email Routing > Routing rules): create the address `updates@gamsa.au` with
   the action **Send to a Worker > gamsa-helper**. Send it a test email and check it arrives in your inbox and in
   gamsa.au/admin. Then change the `enquiries@gamsa.au` rule to **Send to a Worker > gamsa-helper** too.

## Turning it off

- Emails: change the Email Routing rules back to **Send to an email** (your inbox). Nothing else changes.
- On-time starts: in gamsa-helper > Settings > Trigger events, delete the cron trigger. GitHub's own late timer
  carries on as before.

## Checking it is working

- GitHub > Actions: "On time: uptime check" every 15 minutes; "On time: daily refresh" at 19:00 UTC
  (05:30 Adelaide in summer, 04:30 in winter).
- Cloudflare > gamsa-helper > Logs: each start says `started <workflow>`; a problem says `could not start`.
- Tests (for whoever edits the code): `npm install && npm test` in this folder.
