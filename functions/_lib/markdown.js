// A small Markdown-to-HTML converter for the handover guide page (/admin/guide, Dec 2026). Not a route.
// It covers what the guide uses: headings, paragraphs, bold, italic, `code`, links, bullet, numbered and tick-box
// lists (nested by indenting), tables, horizontal rules and pictures on a line of their own (![words](file)).
// Everything is HTML-escaped first, and links may only go to https, http, mailto or a path on this site, so the
// file can never add a script to the page. Pictures are drawn by the caller's opts.image(src, alt), if given.

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function slug(text, used) {
  let base = String(text).toLowerCase().replace(/<[^>]*>/g, "").replace(/&[a-z#0-9]+;/g, "")
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "section";
  let s = base, n = 2;
  while (used.has(s)) s = base + "-" + n++;
  used.add(s);
  return s;
}

export function inline(src) {
  const keep = [];
  const hold = (html) => "\u0000" + (keep.push(html) - 1) + "\u0000";
  let s = String(src);
  s = s.replace(/`([^`]+)`/g, (_, c) => hold("<code>" + esc(c) + "</code>"));
  s = s.replace(/\\([\\`*_{}\[\]()#+\-.!|>~])/g, (_, c) => hold(esc(c)));
  s = esc(s);
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (m, text, url) => {
    const u = url.replace(/&amp;/g, "&");
    if (!/^(https?:\/\/|mailto:|\/(?!\/))/i.test(u)) return m;
    const ext = /^https?:/i.test(u);
    return hold('<a href="' + esc(u) + '"' + (ext ? ' target="_blank" rel="noopener noreferrer"' : "") + ">") + text + hold("</a>");
  });
  s = s.replace(/(^|[\s(>])(https?:\/\/[^\s<]+[^\s<.,;:!?)])/g, (m, pre, url) =>
    pre + hold('<a href="' + url + '" target="_blank" rel="noopener noreferrer">') + url + hold("</a>"));
  s = s.replace(/\*\*([^*]+?)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?!\w)/g, "$1<em>$2</em>");
  return s.replace(/\u0000(\d+)\u0000/g, (_, i) => keep[Number(i)]);
}

const LIST = /^(\s*)([-*+]|\d+[.)])\s+(.*)$/;

function renderList(lines) {
  // lines: [{indent, ordered, text}] -> nested HTML
  let html = "", stack = [];
  const open = (o) => { html += o ? "<ol>" : "<ul>"; };
  for (const it of lines) {
    while (stack.length && it.indent < stack[stack.length - 1].indent) { html += "</li>" + (stack.pop().ordered ? "</ol>" : "</ul>"); }
    const top = stack[stack.length - 1];
    if (!top || it.indent > top.indent) { stack.push({ indent: it.indent, ordered: it.ordered }); open(it.ordered); }
    else html += "</li>";
    let t = it.text, box = "";
    const m = /^\[( |x|X)\]\s+(.*)$/.exec(t);
    if (m) { box = m[1] === " " ? '<span class="box" aria-label="not done">☐</span> ' : '<span class="box" aria-label="done">☑</span> '; t = m[2]; }
    html += "<li" + (m ? ' class="task"' : "") + ">" + box + inline(t);
  }
  while (stack.length) html += "</li>" + (stack.pop().ordered ? "</ol>" : "</ul>");
  return html;
}

function cells(line) {
  let l = line.trim();
  if (l.startsWith("|")) l = l.slice(1);
  if (l.endsWith("|") && !l.endsWith("\\|")) l = l.slice(0, -1);
  const out = [];
  let cur = "";
  for (let i = 0; i < l.length; i++) {
    if (l[i] === "\\" && l[i + 1] === "|") { cur += "\\|"; i++; continue; }
    if (l[i] === "|") { out.push(cur.trim()); cur = ""; continue; }
    cur += l[i];
  }
  out.push(cur.trim());
  return out;
}

export function markdownToHtml(md, opts = {}) {
  const lines = String(md || "").replace(/\r\n?/g, "\n").split("\n");
  const used = new Set(), toc = [];
  let html = "", para = [], i = 0;
  const flush = () => { if (para.length) { html += "<p>" + inline(para.join(" ")) + "</p>"; para = []; } };
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { flush(); i++; continue; }
    let m = /^(#{1,4})\s+(.*?)\s*#*\s*$/.exec(line);
    if (m) {
      flush();
      const level = m[1].length, body = inline(m[2]), id = slug(body, used);
      if (level === 2 || level === 3) toc.push({ id, level, html: body });
      html += "<h" + level + ' id="' + id + '">' + body + "</h" + level + ">";
      i++; continue;
    }
    if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) { flush(); html += "<hr>"; i++; continue; }
    m = /^\s*!\[(.*)\]\(([^)\s]+)\)\s*$/.exec(line);
    if (m) {
      flush();
      const pic = opts.image ? opts.image(m[2], m[1]) : "";
      html += pic || '<p class="note">(Picture: ' + esc(m[1]) + ")</p>";
      i++; continue;
    }
    if (line.trim().startsWith("|") && i + 1 < lines.length && /^\s*\|?\s*:?-{3,}/.test(lines[i + 1])) {
      flush();
      const head = cells(line);
      i += 2;
      let rows = "";
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows += "<tr>" + cells(lines[i]).map((c) => "<td>" + inline(c) + "</td>").join("") + "</tr>";
        i++;
      }
      html += '<div class="tablewrap"><table><thead><tr>' + head.map((c) => '<th scope="col">' + inline(c) + "</th>").join("") +
        "</tr></thead><tbody>" + rows + "</tbody></table></div>";
      continue;
    }
    if (LIST.test(line)) {
      flush();
      const items = [];
      while (i < lines.length) {
        const l = lines[i], lm = LIST.exec(l);
        if (lm) { items.push({ indent: lm[1].replace(/\t/g, "    ").length, ordered: /\d/.test(lm[2]), text: lm[3] }); i++; continue; }
        if (l.trim() && /^\s{2,}/.test(l) && items.length) { items[items.length - 1].text += " " + l.trim(); i++; continue; }
        if (!l.trim() && i + 1 < lines.length && LIST.test(lines[i + 1])) { i++; continue; }
        break;
      }
      html += renderList(items);
      continue;
    }
    para.push(line.trim());
    i++;
  }
  flush();
  return { html, toc };
}
