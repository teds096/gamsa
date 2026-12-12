# GAMSA handover guide

Last updated 12 Dec 2026 · Ted South

*This file is the GAMSA handover guide. It is also shown, behind the admin email login, at gamsa.au/admin/guide. To change it, edit this file on GitHub (pencil button): the admin page updates a few minutes later. It is public, like the rest of this repository, so it never holds passwords, keys or private addresses, and its list of accounts is kept behind the admin login only.*

## Start here

GAMSA mostly runs itself. Without AI, a successor needs about an hour a week for routine checks, plus extra time whenever page wording changes. **\[check: this time estimate is a guess\]**

**What gamsa.au is.** A free information site about gender-affirming medicines in South Australia: supply and shortages, PBS costs, doses, how to use each form, an Easy Read version, and downloads for clinics. Ted South, a registered pharmacist, writes and checks it. There are no cookies, ads or log-ins.

**How it works, in five parts.**

1. **The files** live on GitHub, in the repository `teds096/gamsa`. Page wording is in the `content` folder, the page design is `template.html`, and `build.py` turns them into the website.
2. **Cloudflare Pages** watches that repository. Every change saved to it is built and live on gamsa.au within a few minutes. There is no separate "publish" button.
3. **Robots on GitHub** (called Actions) run on a timetable: a daily shortage refresh, uptime checks, monthly PBS and link checks, a weekly digest and a monthly backup. When something needs a person, they open a GitHub "issue", and GitHub emails it to the account owner.
4. **Three forms** (feedback, pharmacist stock reports, patient sightings) save entries in a Cloudflare database. You review them at gamsa.au/admin, after signing in with your Cloudflare account. The hub (to-do lists, checks and notes) is at gamsa.au/admin/hub, and this guide is at gamsa.au/admin/guide.
5. **Site-down alerts** also come by email from UptimeRobot, a free outside service.

![How GAMSA fits together: you change files on GitHub, Cloudflare builds and publishes gamsa.au within about 5 minutes, robots on GitHub check the site and data every day and email you GitHub issues, form entries go into the database and are reviewed at gamsa.au/admin, and the hub at gamsa.au/admin/hub shows what needs doing.](handover-pictures/1-how-it-fits.svg)
**Words used in this guide.** *Repo* means the GitHub repository. *Issue* means a GitHub note that the robots open and GitHub emails to you. *Release* means a batch of changed files saved to the repo. **\[check\]** marks a guess that Ted should confirm.

**Other papers.** The *GAMSA handover pack* (23 Oct 2026, in the GAMSA folder on Ted's Mac) covers emergencies: freezing the site, taking it offline, and moving it to an organisation. This guide covers the day-to-day work.

## Every recurring job

There are 20 recurring jobs. Most start with an email from GitHub, so the main habit is reading those emails and the Monday digest. Steps for each are in the next section.

![Your GAMSA calendar. Every day, the data refresh, site rebuild and uptime checks run by themselves; a person glances at GitHub alert emails and answers GAMSA email. Every week, the Monday digest and visitor totals run by themselves; a person reads the digest, deals with open issues and reads clinical and policy news. Every month, PBS prices, outside links, medicine leaflets, the monthly check, backup and the Safari and Firefox check run by themselves; a person reads the monthly emails, downloads the backup and accepts robot updates. Every year, a person adds new PBS figures in January, changes the admin key and checks two-factor in July, renews gamsa.au by about 25 September, and reviews every page against its sources. Whenever it comes up: form entries, page changes, site-down emails, and a failed check that does not fix itself in a day.](handover-pictures/2-calendar.svg)
| # | Job | What starts it | How often | Done now by |
| --- | --- | --- | --- | --- |
| 1 | Read alert emails | A GitHub issue email | A few a month | Claude reads them daily; Ted closes them |
| 2 | Read the weekly digest | "Weekly digest" issue, Monday about 9 am Adelaide | Weekly | Robot writes it; Claude reads it |
| 3 | Answer form entries (feedback, pharmacists, sightings) | "inbox" issue from the daily check | When they come (about 1 or 2 a month so far) | Claude sorts and drafts; Ted approves and sends |
| 4 | Answer GAMSA email | New mail to the GAMSA mailbox | Look daily | Claude sorts and drafts in Gmail; Ted sends |
| 5 | Site is down | UptimeRobot email or "down" issue | Rare (once, Oct 2026) | Robots spot it; Ted acts |
| 6 | Shortage data stopped updating | "scraper" issue | A few times a year, usually the TGA site being down | Claude re-runs or fixes |
| 7 | A page broke after a change | "live" or "browsers" issue | Rare, after a change | Claude fixes |
| 8 | PBS prices or listings changed | "pbs" issue, after the 1st | Most months | Claude drafts wording; Ted checks |
| 9 | Outside links broken | "links" issue, after the 1st | Most months | Claude fixes |
| 10 | Medicine leaflet (product information) revised | "pi" issue, after the 1st | Some months | Claude re-reads pages; Ted checks |
| 11 | Monthly check | "monthly" issue on the 2nd | Monthly | Robot, plus Claude's monthly check on Ted's Mac |
| 12 | Clinical and policy news | Claude's Monday check from Ted's Mac | Weekly | Claude |
| 13 | Change page wording (a release) | Ted, a reader, or jobs 6 to 12 | As needed, often weekly lately | Claude builds, checks and uploads; Ted approves clinical wording |
| 14 | Accept robot updates | Pull request from Dependabot | About monthly | Claude checks; Ted merges |
| 15 | Keep a backup | "Monthly backup" run on the 2nd | Monthly | Robot (site files; the database part needs two secrets added) |
| 16 | New PBS figures | 1 January | Yearly | Claude (hub item D-03) |
| 17 | New admin key and two-factor check | July | Yearly | Ted (hub item D-04) |
| 18 | Renew gamsa.au | About 25 Sep 2027 (auto-renew is on) | Yearly | Ted |
| 19 | Clinical review of every page | Review dates on each page (last 7 Dec 2026) | Yearly **\[check cycle\]** | Ted, with Claude's checks |
| 20 | Keep the hub up to date | Any of the above | Weekly | Claude (moving onto gamsa.au, see section 4) |

**Dates coming up.**

- 31 Dec 2026: Estradot is due back. Check the Supply page note.
- 2 Jan 2027: new PBS figures (job 16).
- 18 Jan 2027: the NHMRC consultation closes. Take the link off the Parents page after that.
- 28 Feb 2027: the patch substitution end date. Check it is still right.
- When BlaQ replies: the Aboriginal and Torres Strait Islander page is built but held. It goes live only after Ted approves.
- 1 Jul 2027: job 17. About 25 Sep 2027: job 18.

### New on 12 Dec 2026: more jobs that do themselves

These came in with [PR 46](https://github.com/teds096/gamsa/pull/46) on 12 Dec 2026 and are all live.

- **On-time checks.** A Cloudflare Worker called "gamsa-helper" starts the scheduled GitHub checks on time, every 15 minutes (running since 12 Dec 2026). GitHub's own timers stay as a back-up, and a late copy stops itself. If the Worker stops, an "ontime" issue opens. Its GitHub key is kept only in Cloudflare, as the Worker secret GITHUB\_TOKEN, and runs out on 12 Dec 2027. A "renewal" issue warns a month before. Instructions are in workers/helper/README.md in the repo.
- **GAMSA email.** Mail to updates@, enquiries@ and info@gamsa.au goes to the Worker, which forwards it to the GAMSA Gmail and files a copy in the Emails screen at gamsa.au/admin, with a Mark done button. Use updates@gamsa.au for news alert sign-ups (job 12). To undo, change the rule in Cloudflare Email Routing back to "Send to an email" with the GAMSA Gmail. Feedback gets Mark done too.
- **Issues that close themselves.** The inbox, monthly check, "watchfail", "renewal" and "ontime" issues close after the next clean run.
- **Renewal reminders.** A weekly job opens a "renewal" issue a month before gamsa.au, the Cloudflare backup token or the Worker's GitHub key runs out, and 14 days before a website certificate ends. The gamsa.au date is kept by hand in tools/renewals.json: update it after each renewal (job 18).
- **Previews.** Push a change to a branch whose name starts with preview- and a "Preview ready" issue gives private test links. It closes when the change reaches main.

## How GAMSA spots clinical updates

Robots on GitHub check for news that could make a page out of date. They never change clinical wording themselves. Each one opens a GitHub issue, which GitHub emails to you, and a person decides what to do.

| When | What the robot checks | What you get |
| --- | --- | --- |
| Every day | TGA medicine shortage data for the Supply page, and that this data still matches the medicine pages | A "scraper" issue, only if it fails |
| Every Sunday (the email comes Monday morning) | Guideline, regulator and news sources, looking for new items that mention a GAMSA medicine or gender care: NHMRC guidelines and puberty suppressant advice, AusPATH standards of care, TGA safety alerts, TGA news, PBS news, Health Department news, Queensland Government statements, the RCH gender service, UK HRA news (PATHWAYS trial), TGA's RSS feeds, and government alert emails sent to updates@gamsa.au | A "watch" issue, "Clinical and policy updates to read", listing each new item with its link |
| 1st of each month | PBS prices and Safety Net figures (the site updates these by itself), brand premiums and listings, revised product information and consumer leaflets, and broken outside links | "pbs", "pi" and "links" issues, when something changed |
| 2nd of each month | The whole live site, and whether the daily robots are running | A "monthly" issue with a report |
| Every Monday | Nothing new: it rolls up the week | The Monday digest email, listing every open issue and failed check |

**Sites that block robots.** NHMRC, TGA and the Health Department turn away GitHub's and Cloudflare's servers. Since 12 Dec 2026 the weekly check reads them through a fresh Internet Archive copy, and TGA through its RSS feeds. In a test that day it read all 11 sources, 6 of them through the archive. If a source can't be read, a "watchfail" issue opens. It also reads government alert emails sent to updates@gamsa.au, but only from government senders that pass the sender check.

**Who reads the flags after handover:** someone with clinical knowledge, ideally a registered pharmacist, because a flag can mean a change to a dose, a warning or who can get a medicine.

1. Open the issue from the email and read each item it lists, following its link.
2. Decide whether any GAMSA page now says something out of date or wrong. Most weeks the answer is no.
3. If a page needs changing, update it (job 13), with a source for every clinical fact.
4. Close the issue with a one-line comment: what you changed, or "Read, nothing to change".

## How to do each job by hand

Each job below needs only a web browser and the accounts in section 5. None of it needs Claude. Rough times are guesses.

### Jobs 1 and 2: alert emails and the Monday digest (10 minutes a week)

![What to do when GitHub emails you. Each label in the email title has a card showing how urgent it is (do it now, this week, this month, or just read it) and which job in this guide covers it: down, live, inbox, scraper, browsers, backup, renewal, pbs, links, pi, monthly, watchfail, ontime, digest, Dependabot and Preview ready.](handover-pictures/3-when-github-emails.svg)
1. GitHub emails you each new issue. The label in the title says what it is: `scraper`, `down`, `live`, `browsers`, `inbox`, `pbs`, `links`, `pi`, `backup`, `monthly`, `digest`.
2. Each Monday, open the "Weekly digest" issue. It lists failed checks and open issues for the week. "All quiet" means nothing to do.
3. For each open issue, follow the matching job below.
4. Most issues close themselves once the check passes again. Close the others by hand (Close issue button) once dealt with. New since 12 Dec 2026: "watchfail" (a news source could not be read; it usually clears itself the next week), "renewal" (something runs out within a month: renew it, then update tools/renewals.json), "ontime" (the gamsa-helper Worker has stopped; GitHub's own timers carry on, so it is not urgent) and "Preview ready" (test links for a preview branch: just read it).

### Job 3: form entries (10 minutes each time)

1. The daily check opens an "inbox" issue when there is new feedback, a pharmacist waiting, a held report or a new sighting. It shows counts only, never names.
2. Open [gamsa.au/admin](https://gamsa.au/admin), sign in with your Cloudflare account (it stays signed in for 24 hours), and press the list you need.
3. **New pharmacist:** press Open, then Open the AHPRA register. Check the registration number and name match. Press Approve (or Block). Then press Email the key, check the address and press Send.
4. **Report held:** publish it if it looks genuine; otherwise delete it.
5. **Spam sighting or message:** press Open, then Delete.
6. **Real feedback:** reply from the GAMSA mailbox if they left an email. If it points to a wrong fact, fix the page (job 13).
7. Close the "inbox" issue.

### Job 4: GAMSA email (10 to 30 minutes a week)

1. Open the GAMSA Gmail, or the Emails screen at gamsa.au/admin. Mail sent to enquiries@ and info@gamsa.au lands in both. **(Checked 12 Dec 2026: Cloudflare Email Routing sends enquiries@gamsa.au to the gamsa-helper Worker, which forwards it to the GAMSA Gmail and files a copy in the Emails screen. The GAMSA Gmail forwards a copy to Ted's own Gmail. Ted replies from his own Gmail, using "Send mail as enquiries@gamsa.au". At handover, change that forward in the GAMSA Gmail's settings, Forwarding, to the new person, or have them use the GAMSA Gmail directly.)**
2. Reply from the GAMSA address with the GAMSA signature.
3. Never give personal medical advice by email. Point people to their prescriber or pharmacist.

### Job 5: site is down (15 minutes)

1. Open gamsa.au on your phone using mobile data. If it loads, it was a short blip.
2. Look at [cloudflarestatus.com](https://www.cloudflarestatus.com) for a Cloudflare outage. If there is one, wait.
3. If it broke straight after a change: Cloudflare, Workers & Pages, gamsa, Deployments. Find the last good one and press its three-dot menu and choose Rollback to this deployment. Then fix the file on GitHub the same day, because the next daily refresh publishes again.
4. Check the domain has not expired (VentraIP).
5. The "down" issue closes itself when the site is back.

### Job 6: shortage data stopped updating (5 minutes, unless it lasts)

1. Open the "scraper" issue and its link to the failed run.
2. The usual cause is the TGA website being down. Wait a day: the next daily run closes the issue by itself.
3. To try now: GitHub, Actions, Refresh site data, Run workflow, Run workflow.
4. If it fails three days running, the TGA site may have changed. That needs a developer (section 7). Meanwhile the site keeps the last good data and shows the date it was last checked.

**Known problem, 12 Dec 2026:** the daily refresh failed on 10, 11 and 12 Dec because the TGA's shortage site (apps.tga.gov.au) refuses connections from GitHub. [Issue 47](https://github.com/teds096/gamsa/issues/47) tracks it, and a fix is being worked on. Until then, the Supply page keeps its last good data.

### Job 7: a page broke after a change

1. Open the "live" or "browsers" issue. It names the page and the problem.
2. If readers cannot use the page, roll back in Cloudflare (job 5, step 3).
3. If it is a wording or link mistake, fix the file (job 13). Anything else needs a developer.
4. The issue closes itself when the next check passes.

### Jobs 8, 9, 10 and 11: the monthly issues (1 to 2 hours a month)

1. **"pbs" issue:** it names the PBS items whose prices or listings changed. The dollar figures on the site update by themselves. Read the Costs page and the named medicine pages for any sentence that no longer fits, and fix it (job 13).
2. **"links" issue:** it lists each broken outside link and the page it is on. Find the new address on the other organisation's site, then change it in the content file (job 13). If the document is gone, remove the link. The issue closes after the next monthly run finds no broken links. To check sooner, run Refresh site data by hand.
3. **"pi" issue:** a medicine's product information or consumer leaflet was revised. Open the new version (link in the issue) and read its "Summary table of changes" at the end. If a warning or dose changed, update the medicine page and its reference date (job 13). This needs a pharmacist.
4. **"monthly" issue (the 2nd):** it reports the live site check, whether the daily refresh is running, and all open alerts. "All good" means close it. Otherwise work through what it lists.
5. Also once a month, look at TGA safety alerts and Google Search Console (Performance, last 28 days). **\[check: this is the part Claude's monthly check does now\]**

### Job 12: clinical and policy news (15 minutes a week)

Each week, read the "watch" issue and follow the four steps under "Who reads the flags after handover" in the section How GAMSA spots clinical updates, above. Email alerts are a second net. Sign up with updates@gamsa.au, so the robot reads them too:

- Sign up for email alerts, using the address updates@gamsa.au: TGA (tga.gov.au/subscribe-updates), NHMRC's Tracker newsletter (nhmrc.gov.au/signup), the PBS email list (pbs.gov.au/pbs/subscribe) and the Health Department's Health Update (health.gov.au, Subscribe to Health Update). All four offered email sign-up when checked on 12 Dec 2026.
- Every few months, read the AusPATH standards of care page in full. The robot watches it too, but a new version needs a person to read it.
- When an alert touches a GAMSA medicine, read it and decide whether a page needs changing (job 13).

### Job 13: updating a page by hand (15 minutes for a small fix)

Each page's words are in the `content` folder on GitHub, in a file whose first line is the page's title. For example "Costs and the PBS" is `content/costs.json` and "Doses and formulations" is `content/dosing.json`. Medicine pages are all in `content/medicines.json`, and Easy Read guides are in `content/easyread.json`. Notes on the Supply page are in `data/manual.json`.

There is no date to change inside a page's own file (the About page, with its "updated" line, is the only exception). The date readers see comes from content/changes.json ("Last updated") or content/review-dates.json ("Last reviewed"): steps 5 and 6 below. Cloudflare rebuilds the site a few minutes after each change, and if the build fails, the live site stays as it was.

![Change words on a page, on the GitHub website, in five steps: 1, find the file by searching the repo for a sentence from the page. 2, open the file and press the pencil (Edit this file). 3, change only the words inside the quote marks, keeping every quote and comma. 4, press Commit changes, write what changed, press it again. 5, wait 5 minutes, look at the page, and check the Live check is green. Then, every time, add one line to content/changes.json. If the page did not change after 10 minutes, the build failed: open the file's History and fix the missing quote or comma.](handover-pictures/4-change-a-page.svg)
**A small fix, straight on the GitHub website:**

1. On GitHub, search the repo for a sentence from the page to find the right file and line.
2. Open the file and press the pencil (Edit this file).
3. Change only the words between the quote marks. Leave every quote mark, comma and bracket as it is. To put a quote mark inside the words, type `\"`.
4. Press Commit changes, write a short note of what changed, keep "Commit directly to the main branch", and press Commit changes.
5. Open `content/changes.json` the same way. Copy the whole top entry line, including the comma at its end, paste it above itself, and change its date, version, pages and text. This is what readers see on gamsa.au/changes and in each page's "Last updated" date.
6. If you checked the whole page against its sources, change its date in `content/review-dates.json`.
7. Wait about 5 minutes, then open the page on gamsa.au and check it. In GitHub Actions, "Live check after release" should turn green.
8. If the page did not change, the build failed, usually because of a missing comma or quote. The old site stays live. Open the file's History on GitHub, compare it with the version before, and fix the mistake.
9. If an Easy Read guide covers that page, read the guide too and update it if needed.

**A bigger change, tried first:** when you press Commit changes, choose "Create a new branch" instead. Cloudflare builds a private preview copy of the site at its own address (shown in Cloudflare, Workers & Pages, gamsa, Deployments). Check it there, then open the pull request on GitHub and press Merge. **(Branch previews are on: Cloudflare built one for a branch on 12 Dec 2026.)**

**Never edit these files:** `data/medicines.json`, `premiums.json`, `inbox-state.json`, `status.json`, `pi-state.json`, `analytics.json` and `watch-state.json`. The robots own them and will overwrite your change. Corrections to supply data go in `data/manual.json`.

**Clinical wording rules** (Ted's): use Australian sources first, cite a source for every clinical fact, and remove anything without a reputable source.

### Job 14: robot updates (2 minutes)

1. Dependabot opens a pull request when a newer version of a GitHub tool is out. It changes only the robots, not the site.
2. Open it, wait for the checks to show green ticks, press Merge pull request, then Confirm merge.

### Job 15: backups (5 minutes a month)

1. GitHub, Actions, Monthly backup, open the latest run.
2. Under Artifacts, download "gamsa-repo" (all site files). Downloads are kept for 90 days.
3. "gamsa-d1-encrypted" (the form database) appears only once the secrets CLOUDFLARE\_API\_TOKEN and BACKUP\_PASSPHRASE are added (hub item SEC-1). It opens only with the backup passphrase, so keep that in the password manager.
4. Save both somewhere safe outside GitHub.

### Job 16: new PBS figures each January (1 to 2 hours)

1. After the first monthly run in January (about 2 January), check gamsa.au/costs shows the new co-payment and Safety Net figures.
2. About 31 places on the site still have the old figures typed in. Search GitHub for last year's figures (for example `25.00` and `7.70`) and change each one.
3. Update the downloadable PDFs: edit the Word masters in the GAMSA folder, save as PDF, and upload them over the old files in `static/clinicians` or `static/allies` with the same file name.

### Job 17: July key change and two-factor check (30 minutes)

1. Make a new long random admin key in the password manager. This is ADMIN\_TOKEN, which the robots use to read the form database (people sign in with Cloudflare instead).
2. Cloudflare, Workers & Pages, gamsa, Settings, Variables and Secrets: replace `ADMIN_TOKEN`.
3. GitHub, the repo, Settings, Secrets and variables, Actions: replace `ADMIN_TOKEN` with the same key.
4. Run Actions, Refresh site data, Run workflow. It goes red if the two keys differ. **Cloudflare only uses a new secret from its next deploy, so before running that check, save any small change on GitHub (for example a changes.json line) and wait about 5 minutes.**
5. Check two-factor sign-in still works on GitHub, Cloudflare, VentraIP, Google and UptimeRobot.

### Job 18: renew the domain (10 minutes)

1. Sign in to VentraIP and find gamsa.au.
2. Auto-renew is on (checked 12 Dec 2026). It expires about 25 Sep 2027. VentraIP invoices 14 days before and charges the credit card saved in the account. If no card is saved, it only emails, and the site goes offline if nobody pays.
3. Check a current credit card is saved in VentraIP, and watch for the invoice email in early September. **\[check the card\]**

### Job 19: yearly clinical review (several days)

1. Read each page against the current guidelines and product information it cites.
2. Fix what is out of date (job 13).
3. Set each checked page's date and evidence in `content/review-dates.json`. The page then shows "Last reviewed" with that date.

## What depends on Claude today

The website and its robots need no AI. What depends on Claude is the people work around them: making releases, drafting wording, reading alerts, and keeping the hub. Each has a by-hand replacement.

| Part | What Claude does now | Without Claude |
| --- | --- | --- |
| Releases | Edits files in the `repo` folder on Ted's Mac, runs a 25-minute full check, builds a zip and uploads it to GitHub with a script | Edit on the GitHub website (job 13). The robot checks after each change still run |
| Wording and clinical checks | Drafts wording, checks sources, writes and syncs Easy Read guides | A pharmacist does it (jobs 10, 13, 19) |
| Daily watch | Runs each morning on Ted's Mac: reads GitHub, re-runs failed checks, fixes robot files, sorts GAMSA mail, drafts replies, and writes its rows in the hub on gamsa.au. Needs the Mac awake and the Claude app open | Jobs 1, 2 and 4. The Monday digest covers most of it |
| Monday jobs | Drive copy, clinical news watch, downloads count, page speed. The hub snapshot stopped on 12 Dec 2026, because the monthly database backup now covers the hub | News: email alerts (job 12). The rest can stop |
| Monthly check (2nd, 8:50 am) | Product information dates, TGA safety, Search Console figures | The "monthly" issue plus job 11, step 5 |
| Inbox triage | Summarises form entries and drafts replies | gamsa.au/admin (job 3) |
| After-release steps | Live check, sitemap resubmit, Drive copy | The "Live check after release" robot. Google re-reads the sitemap by itself |
| Outreach emails | Drafts emails in Gmail; Ted sends | Ted writes and sends; keep a simple list |
| Design, diagrams, printables | Builds and brands them with tools on the Mac | A developer or designer; or edit the Word masters and save as PDF |
| GitHub and Cloudflare settings | Changes settings for Ted and logs each one | A person with account access, using the click guides in the GAMSA folder |

**Work that exists only on Ted's Mac.** The `repo` folder holds changes not yet on GitHub, such as the held Aboriginal and Torres Strait Islander page. If Claude stops, that work stays on the Mac. Before a handover, either release it or note what it is.

### The hub

The hub is GAMSA's to-do list, check board and notes.

Since 12 Dec 2026 the hub is part of the website, at **gamsa.au/admin/hub**, next to this guide (gamsa.au/admin/guide) and the review inbox (gamsa.au/admin). Its lists are kept in the site's own database and it makes no AI calls, so it keeps working without Claude. The old claude.ai copy is no longer needed.

**Signing in:** the admin pages sit behind Cloudflare Access, in an app called "GAMSA admin". You sign in with a Cloudflare account, and it stays signed in for 24 hours. Only Ted's email is allowed today. To let a backup person in, they make their own Cloudflare account, then you add their email to the "GAMSA admin" policy (Cloudflare, Zero Trust, Access). **\[check: an emailed one-time code would save them making a Cloudflare account, but switching it on also changes the account's other Access app, so Ted decides first\]** In the hub:

![The hub, at gamsa.au/admin/hub behind a Cloudflare sign-in: what updates itself and what needs a person. Updates itself: form entries, downloads and outreach visits, supply data, and robot check results. A person keeps: to-do lists and plans, notes and handover pages, outreach email tracking, Google search figures, and yearly dates.](handover-pictures/5-hub-parts.svg)
- **Updates itself:** form entries, downloads and outreach visits, supply data and robot check results, all read from the site's own database and GitHub.
- **Still by hand:** the to-do lists, notes and plans, outreach tracking, Google search figures, and the yearly dates (January, July, domain).

The hub's Handover tab has a section, "Without Claude: what updates itself", with steps and links for each part. This guide is on the site too. The copy it shows is docs/handover-guide.md in the repo, so edit that file like any page (job 13). The accounts section below is the exception: it is kept only behind the sign-in, and you change it with the "Change this part" box on gamsa.au/admin/guide.

## Accounts and access to hand over

*This part names every account and who holds it, so it is not kept in this public file. Read and change it at gamsa.au/admin/guide, behind the admin login.*

## Skills a successor needs

The successor needs a pharmacist's judgement more than technical skill. A web developer can be brought in for a few hours a year. **\[check: hours are a guess\]**

**Must have**

- Clinical judgement, ideally a pharmacist: reading product information, PBS changes and guidelines, and deciding what a page should say.
- Plain-language writing, including Easy Read.
- Comfort with websites: GitHub (issues, Actions, editing a file, merging a pull request), the Cloudflare dashboard (rollback, secrets, the database console for reading) and Gmail.
- Care with text files: keeping every quote mark and comma in place when editing.
- Privacy care: feedback emails, pharmacists' names and AHPRA numbers never go into a GitHub issue, because the repo is public.
- Security habits: a password manager and two-factor sign-in on every account.

**Bring in when needed**

- A web developer (Python, JavaScript, GitHub Actions, Cloudflare Pages) when a robot breaks because a source website changed, for design changes, or for new features.
- A designer for new printables or diagrams.

## Hard without AI, and simpler ways

Nine parts would be hard for one person without AI. Most get easier with a one-off fix made now, while Claude is still helping.

| Hard part | Why | Simpler way |
| --- | --- | --- |
| Big releases and the full check | The 25-minute check runs only on Ted's Mac with special tools | Make small changes on GitHub. Try bigger ones on a branch preview. The robot checks run after every change |
| Robots break when a source site changes | Fixing them needs code | Hire a developer. Meanwhile the site shows the date of its last good check |
| January PBS figures | About 31 figures are typed in by hand | **One-off fix now:** make them all draw from the PBS figures file, so January updates itself |
| Keeping Easy Read guides in step | A tool tracks which guide matches which page | Read the Easy Read guide whenever its page changes. The build warning is only a reminder |
| 29 printables (PDFs) | Built and branded with tools on Ted's Mac | Edit the Word masters and save as PDF. Consider fewer printables |
| Diagrams on pages | Drawn by code from definitions in the content files | Numbers can be edited in the file. New diagrams need a developer, or leave them out |
| Clinical and policy news watch | Runs only from Ted's Mac | Email alerts from TGA, PBS and NHMRC (job 12) |
| The hub | Lived in Ted's claude.ai account until 12 Dec 2026 | Now on the site at gamsa.au/admin/hub, behind the Cloudflare sign-in. Its lists are kept in the site's database and edited on the page, so it needs no AI |
| Alerts reach only Ted | GitHub emails only the account owner | Make the successor a repo watcher, and add them to UptimeRobot |

**One-off fixes worth doing before a handover** (suggestions only; nothing has been changed):

1. Make every PBS figure on the site draw from the PBS figures file.
2. Check Cloudflare branch previews are on, so changes can be tried safely.
3. Add the two backup secrets, so the database is backed up monthly.
4. Release or write down the work that exists only on Ted's Mac.
5. Add a short "which file holds which page" list to the repo's README.
6. Name a backup person and give them GitHub, Cloudflare and VentraIP access (hub item HO-1).

## Guesses to check

Each **\[check\]** above is listed here. Tick one off once it is confirmed, and the guide is updated to match.

- [ ] Time needed: about an hour a week plus page edits, and a developer for a few hours a year.
- [ ] A credit card is saved in VentraIP for the auto-renew, and whether to keep gamsa.site (auto-renew is off).
- [ ] The clinical review of every page is yearly.
- [ ] Who can sign in to the GAMSA Gmail (how mail reaches it was checked on 12 Dec 2026: see job 4).
- [ ] Whether Apple Passwords or Chrome holds the GAMSA sign-ins and recovery codes, and whether emergency access is set up. Bitwarden is also installed on Ted's Mac. The Passwords app locks itself, so Claude could not finish this check on 12 Dec 2026.
- [ ] Whether the backup secrets (`CLOUDFLARE_API_TOKEN`, `BACKUP_PASSPHRASE`) and Healthchecks.io are set up yet. The backup secrets were not, going by the 2 Dec 2026 backup run.
- [ ] Whether Bing Webmaster Tools is set up.
- [x] Whether Cloudflare branch previews are on. Yes, checked 12 Dec 2026.
- [ ] Whether to allow an emailed one-time code for the gamsa.au/admin sign-in (it also changes the account's other Access app, so Ted decides first).
- [x] Whether TGA, PBS and NHMRC still offer email alerts. Yes, checked 12 Dec 2026.
- [ ] Name a backup person. None yet (Ted, 12 Dec 2026).
- [ ] Whether GAMSA has social media accounts (for example Facebook or LinkedIn) to hand over.
- [x] The hub's address on gamsa.au: gamsa.au/admin/hub, live since 12 Dec 2026.
