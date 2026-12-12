// /admin/guide (Dec 2026) — the GAMSA handover guide, behind the admin area's email login.
// The text is docs/handover-guide.md in the repo and its pictures are docs/handover-pictures/*.svg; build.py copies
// both into functions/_lib/guide_md.js on every build, so editing them on GitHub updates this page a few minutes later.
// One section, "Accounts and access to hand over", is not in the public repo: it lives in the site's database and
// this page loads it (and saves changes to it) through /admin/api/guide, behind the same login.
import { servePage, attr } from "../_lib/adminpage.js";
import { markdownToHtml } from "../_lib/markdown.js";
import { GUIDE_MD, GUIDE_PICS } from "../_lib/guide_md.js";

const PRIVATE_ID = "accounts-and-access-to-hand-over";
const PRIVATE_HTML = `<div id="acc" class="acc" aria-live="polite"><p class="note">Loading this part from the site's database…</p></div>
<details id="accEdit" class="edit" hidden><summary>Change this part</summary>
<p class="note">Written like the rest of the guide (Markdown): <code>**bold**</code>, <code>- </code> for a list, <code>|</code> for table columns. Never put a password, key or recovery code here.</p>
<label for="accMd">Text of this part</label><textarea id="accMd" rows="18" spellcheck="true"></textarea>
<p><button type="button" id="accSave">Save this part</button> <span id="accMsg" class="note" role="status"></span></p></details>`;

const SCRIPT = `(function(){
var ACCESS=document.body.getAttribute('data-mode')==='access';
var box=document.getElementById('acc'),ed=document.getElementById('accEdit'),ta=document.getElementById('accMd'),msg=document.getElementById('accMsg'),btn=document.getElementById('accSave');
if(!box)return;
function hdr(){var h={'Content-Type':'application/json'};if(!ACCESS){var t='';try{t=sessionStorage.getItem('gamsaAdminToken')||'';}catch(e){}if(t)h.Authorization='Bearer '+t;}return h;}
function note(t,link){box.textContent='';var p=document.createElement('p');p.className='note';p.textContent=t;if(link){p.appendChild(document.createTextNode(' '));var a=document.createElement('a');a.href=link[0];a.textContent=link[1];p.appendChild(a);}box.appendChild(p);}
function show(j){if(j.html)box.innerHTML=j.html;else note('Nothing is saved here yet. Use “Change this part” below to write it.');ta.value=j.md||'';ed.hidden=false;}
function call(opt){return fetch('/admin/api/guide',Object.assign({credentials:'same-origin',headers:hdr(),cache:'no-store'},opt||{})).then(function(r){return r.json().catch(function(){return {};}).then(function(j){j.status=r.status;return j;});});}
function failed(j){if(j.status===401||j.error==='auth'||j.error==='signin'){if(ACCESS)note('Your sign-in has run out. Reload the page to sign in again.');else note('This part needs the admin key.',['/admin','Open the review inbox, paste the key there, then come back here in the same tab.']);}else note('This part could not load. Reload the page to try again.');}
call().then(function(j){if(j.ok)show(j);else failed(j);},function(){note('This part could not load. Check the internet connection, then reload the page.');});
btn.addEventListener('click',function(){btn.disabled=true;msg.textContent='Saving…';
call({method:'POST',body:JSON.stringify({md:ta.value})}).then(function(j){btn.disabled=false;if(j.ok){show(j);msg.textContent='Saved.';}else msg.textContent=j.error==='size'?'Not saved: the text is too long.':(j.status===401?'Not saved: sign in again (reload the page), then paste your text back in.':'Not saved. Try again in a minute.');},function(){btn.disabled=false;msg.textContent='Not saved: no connection. Try again.';});});
})();`;

function picture(src, alt) {
  const name = String(src).split("/").pop();
  const svg = GUIDE_PICS && Object.prototype.hasOwnProperty.call(GUIDE_PICS, name) ? GUIDE_PICS[name] : "";
  return svg ? '<figure class="pic">' + svg + "</figure>" : '<p class="note">(Picture: ' + attr(alt) + ")</p>";
}

const CSS = `:root{--bg:#EDF5F9;--sf:#fff;--so:#E1EDF3;--ln:#D3E2EA;--ink:#0D2430;--i2:#4A5E6A;--ac:#0B5D7A;--fc:#D63C72;--pk:#F7B6C3}
@media (prefers-color-scheme:dark){:root{--bg:#0E1A21;--sf:#132129;--so:#1B2F3A;--ln:#263944;--ink:#EAF2F6;--i2:#A9BDC8;--ac:#7FD3F5;--fc:#F4879F}}
@font-face{font-family:"Public Sans";font-style:normal;font-weight:100 900;font-display:swap;src:url(/fonts/public-sans-latin-wght-normal.woff2) format("woff2")}
@font-face{font-family:"Plus Jakarta Sans";font-style:normal;font-weight:200 800;font-display:swap;src:url(/fonts/plus-jakarta-sans-latin-wght-normal.woff2) format("woff2")}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:400 1.0625rem/1.6 "Public Sans",system-ui,sans-serif;-webkit-text-size-adjust:100%}
a{color:var(--ac);text-underline-offset:3px}:focus-visible{outline:3px solid var(--fc);outline-offset:2px}
header{background:var(--sf);border-bottom:1px solid var(--ln)}.in{max-width:52rem;margin:0 auto;padding:0 20px}
.top{display:flex;flex-wrap:wrap;align-items:center;gap:6px 18px;padding:14px 20px}.brand{font:800 1.25rem "Plus Jakarta Sans",system-ui,sans-serif;margin:0 auto 0 0}
.top a{font-weight:600;min-height:44px;display:inline-flex;align-items:center}
.flag{height:4px;background:linear-gradient(90deg,#5BCEFA 0 20%,var(--pk) 20% 40%,#FFF 40% 60%,var(--pk) 60% 80%,#5BCEFA 80%)}
main{padding:20px 20px 64px}h1,h2,h3,h4{font-family:"Plus Jakarta Sans",system-ui,sans-serif;line-height:1.25;letter-spacing:-.01em}
h1{font-size:1.9rem;margin:10px 0 6px}h2{font-size:1.4rem;margin:40px 0 10px;padding-top:12px;border-top:1px solid var(--ln)}h3{font-size:1.15rem;margin:28px 0 6px}
nav.toc{background:var(--sf);border:1px solid var(--ln);border-radius:14px;padding:12px 20px;margin:16px 0 8px}nav.toc ol{margin:6px 0;padding-left:22px}nav.toc .l3{font-size:.9375rem}
.note{color:var(--i2);font-size:.9375rem}.tablewrap{overflow-x:auto;margin:12px 0}
table{border-collapse:collapse;width:100%;background:var(--sf);font-size:.9375rem}th,td{border:1px solid var(--ln);padding:8px 10px;text-align:left;vertical-align:top}th{background:var(--so)}
code{font:.9em ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--so);padding:1px 5px;border-radius:5px;overflow-wrap:anywhere}
li{margin:4px 0}li.task{list-style:none;margin-left:-1.2em}.box{font-size:1.1em}
figure.pic{margin:18px 0;background:#fff;border:1px solid var(--ln);border-radius:14px;padding:6px;overflow-x:auto}
figure.pic svg{display:block;width:100%;height:auto;min-width:600px}
.acc{min-height:2em}.edit{margin:14px 0;background:var(--sf);border:1px solid var(--ln);border-radius:14px;padding:10px 16px}
.edit summary{cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center}.edit label{display:block;font-weight:600;margin:8px 0 4px}
textarea{width:100%;font:.9375rem/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--ink);background:var(--bg);border:1px solid var(--ln);border-radius:8px;padding:10px}
button{font:600 1rem "Public Sans",system-ui,sans-serif;min-height:44px;padding:8px 18px;border-radius:10px;border:0;background:var(--ac);color:var(--sf);cursor:pointer}button:disabled{opacity:.6}
@media print{header,nav.toc,.edit{display:none}body{background:#fff;color:#000}a{color:#000}}`;

let cached = null;
function page() {
  if (cached) return cached;
  let { html, toc } = markdownToHtml(GUIDE_MD, { image: picture });
  // the accounts section: its public placeholder text is swapped for the part kept in the database
  const h = html.indexOf('<h2 id="' + PRIVATE_ID + '">');
  if (h >= 0) {
    const start = html.indexOf("</h2>", h) + 5, next = html.indexOf("<h2", start);
    html = html.slice(0, start) + PRIVATE_HTML + (next >= 0 ? html.slice(next) : "");
  }
  const list = toc.filter((t) => t.level === 2).length > 2
    ? '<nav class="toc" aria-label="Contents"><strong>Contents</strong><ol>' +
      toc.filter((t) => t.level === 2).map((t) => '<li><a href="#' + t.id + '">' + t.html.replace(/<[^>]*>/g, "") + "</a></li>").join("") + "</ol></nav>"
    : "";
  // the contents list goes after the title, date line and first paragraph block
  const at = html.indexOf("<h2");
  const body = at > 0 ? html.slice(0, at) + list + html.slice(at) : list + html;
  cached = `<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><meta name="referrer" content="no-referrer"><title>GAMSA handover guide</title>
<style nonce="{{nonce}}">${CSS}</style></head><body data-mode="{{mode}}">
<header><div class="top"><p class="brand">GAMSA admin</p><a href="/admin/hub">Hub</a><a href="/admin">Review inbox</a>{{signout}}</div><div class="flag"></div></header>
<main class="in">${body}
<p class="note">This page shows <code>docs/handover-guide.md</code> from the GitHub repository teds096/gamsa. To change it, edit that file on GitHub; the page updates a few minutes later. The accounts section is the exception: it is kept in the site's database, so change it on this page.</p>
</main><script nonce="{{nonce}}">${SCRIPT}</script></body></html>`;
  return cached;
}

export function onRequestGet({ data }) {
  return servePage(page(), data && data.admin);
}
