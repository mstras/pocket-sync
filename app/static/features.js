/* Pocket Library — Ask, Deep Research, Highlights, summary templates, speakers, action items,
   infographics, exports, integrations and their settings. Uses globals from index.html:
   $, esc, fmt, dur, api, toast, md, state, openRec, seek, jsonOpts, ago, ME, loadList, renderList. */
(() => {
const PF = window.PF = {};
const I = {
  spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/></svg>',
  down: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 4v11m0 0-4-4m4 4 4-4M5 20h14"/></svg>',
  send: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 12v7a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7M12 3v12M7 8l5-5 5 5"/></svg>',
  chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg>',
  lib: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 4v16M10 4v16M15 5l4 15"/></svg>',
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>',
  link: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/></svg>',
  archive: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M10 13h4"/></svg>',
  unarchive: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M12 17v-5m-2.5 2.5L12 12l2.5 2.5"/></svg>',
  trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>',
  print: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 9V3h12v6M6 18H4v-7h16v7h-2M8 14h8v7H8z"/></svg>',
  tasks: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M9 11l3 3 8-8"/><path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9"/></svg>',
  people: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c1-3.5 3.5-5 6.5-5s5.5 1.5 6.5 5M16 5a3 3 0 0 1 0 6M18 15c1.8.5 3 2 3.5 5"/></svg>',
  pin: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>',
  cal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/></svg>',
};
const enc = encodeURIComponent;
PF.icons = I;

/* ---------------- toast with an action (Undo) */
PF.actionToast = (msg, label, fn) => {
  let t = document.getElementById("atoast");
  if (!t) { t = document.createElement("div"); t.id = "atoast"; t.className = "atoast"; document.body.appendChild(t); }
  t.innerHTML = `<span>${esc(msg)}</span>${label ? `<button>${esc(label)}</button>` : ""}`;
  t.classList.add("on"); clearTimeout(t._h);
  if (label) t.querySelector("button").onclick = async () => { t.classList.remove("on"); await fn(); };
  t._h = setTimeout(() => t.classList.remove("on"), 7000);
};
PF.afterDelete = async (ids) => {
  if (state.cur && ids.includes(state.cur.id)) { state.cur = null; audio.pause(); audio.removeAttribute("src"); }
  await loadList();
  if (PF.view === "library") {
    if (!state.cur && matchMedia("(min-width:821px)").matches && state.list[0]) openRec(state.list[0].id, false);
    else if (!state.cur) { history.replaceState({}, "", location.pathname); $("#app").classList.remove("detail");
      $("#main").innerHTML = `<div class="placeholder"><div><div class="big">Pick a recording</div>Audio, transcript and summary are all stored on this server.</div></div>`; }
  }
};
PF.restore = async (ids) => {
  document.getElementById("atoast")?.classList.remove("on");
  for (const id of ids) await api(`/api/trash/${enc(id)}/restore`, { method: "POST" });
  toast(ids.length > 1 ? `Restored ${ids.length} recordings` : "Recording restored"); await loadList();
  if (ids.length === 1 && PF.view === "library" && !PF.phone()) openRec(ids[0], true);  // phones stay on the list
};

/* ---------------- jobs */
PF.job = async (path, body, onProgress) => {
  const { job } = await api(path, jsonOpts("POST", body || {}));
  for (;;) {
    await new Promise(r => setTimeout(r, 700));
    const j = await api(`/api/jobs/${job}`);
    if (onProgress) onProgress(j.progress);
    if (j.status === "done") return j.result;
    if (j.status === "error") throw new Error(j.error || "Something went wrong");
  }
};
const working = text => `<div class="working"><i></i><span>${esc(text)}</span></div>`;

/* ---------------- markdown with tables + citations */
PF.md = (src, cites) => {
  let html = md2(src || "");
  if (cites) html = html.replace(/\[(\d{1,3})(?:\s*@\s*(\d{1,2}:\d{2}(?::\d{2})?))?\]/g, (m, n, t) =>
    `<button class="cite" data-n="${n}"${t ? ` data-t="${t}"` : ""} title="Source ${n}${t ? " at " + t : ""}">${n}${t ? " · " + t : ""}</button>`);
  return html;
};
function md2(src) {
  // tables and numbered lists on top of index.html's md()
  const lines = src.split("\n"), out = []; let buf = [];
  const flush = () => { if (buf.length) { out.push(md(buf.join("\n"))); buf = []; } };
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i];
    if (/^\s*\|.*\|\s*$/.test(l)) {
      flush(); const rows = [];
      while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) { rows.push(lines[i]); i++; } i--;
      const cells = r => r.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
      const body = rows.filter(r => !cells(r).every(c => /^:?-{2,}:?$/.test(c)));
      const [h, ...rest] = body.map(cells);
      out.push(`<table><thead><tr>${(h || []).map(c => `<th>${inl(c)}</th>`).join("")}</tr></thead><tbody>${rest.map(r => `<tr>${r.map(c => `<td>${inl(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`);
    } else if (/^\s*\d+[.)] /.test(l)) {
      flush(); const items = [];
      while (i < lines.length && /^\s*\d+[.)] /.test(lines[i])) { items.push(lines[i].replace(/^\s*\d+[.)] /, "")); i++; } i--;
      out.push(`<ol>${items.map(x => `<li>${inl(x)}</li>`).join("")}</ol>`);
    } else buf.push(l);
  }
  flush();
  return `<div class="md">${out.join("")}</div>`;
}
const inl = s => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/(^|[^*])\*([^*\s][^*]*?)\*/g, "$1<em>$2</em>");

/* ---------------- popover menus */
function menu(anchor, html, onClick) {
  document.querySelectorAll(".menu.on").forEach(m => m.classList.remove("on"));
  let m = anchor.parentElement.querySelector(".menu");
  if (!m) { m = document.createElement("div"); m.className = "menu"; anchor.parentElement.appendChild(m); }
  m.innerHTML = html; m.classList.add("on");
  m.onclick = e => { const b = e.target.closest("[data-v]"); if (b) { m.classList.remove("on"); onClick(b.dataset.v, b, m); } };
  setTimeout(() => document.addEventListener("click", function off(e) { if (!m.contains(e.target) && e.target !== anchor) { m.classList.remove("on"); document.removeEventListener("click", off); } }), 0);
  return m;
}

/* ---------------- shared data */
let TEMPLATES = null, INTEGS = null, SETTINGS = null;
PF.templates = async (fresh) => (TEMPLATES = (!fresh && TEMPLATES) || await api("/api/templates"));
PF.integs = async (fresh) => (INTEGS = (!fresh && INTEGS) || (await api("/api/integrations")).providers);
PF.settings = async (fresh) => (SETTINGS = (!fresh && SETTINGS) || await api("/api/settings"));
function templateSelect(list, selected, empty) {
  const cats = {}; list.forEach(t => (cats[t.category] = cats[t.category] || []).push(t));
  return (empty ? `<option value="">${esc(empty)}</option>` : "") + Object.entries(cats).map(([c, ts]) =>
    `<optgroup label="${esc(c)}">${ts.map(t => `<option value="${esc(t.id)}"${t.id === selected ? " selected" : ""}>${esc(t.name)}</option>`).join("")}</optgroup>`).join("");
}

/* ---------------- nav: Library / Tasks / People / Ask / Highlights */
PF.view = "library";
PF.initNav = () => {
  const nav = document.createElement("div"); nav.className = "nav"; nav.id = "nav";
  nav.innerHTML = `<button data-v="library" aria-pressed="true">${I.lib}Library</button><button data-v="tasks" aria-pressed="false">${I.tasks}Tasks</button><button data-v="people" aria-pressed="false">${I.people}People</button><button data-v="ask" aria-pressed="false">${I.chat}Ask</button><button data-v="highlights" aria-pressed="false">${I.sun}Highlights</button>`;
  document.querySelector(".brand").after(nav);
  nav.onclick = e => { const b = e.target.closest("button"); if (b) PF.show(b.dataset.v, true); };
  const bulk = document.createElement("div"); bulk.className = "bulkbar"; bulk.id = "bulkbar";
  document.querySelector(".side").appendChild(bulk);
  const rb = document.getElementById("recordBtn");
  if (rb) rb.onclick = () => PF.openRecorder();
};
PF.phone = () => matchMedia("(max-width:820px)").matches;
// Back to the library. Uses the browser's history when we put an entry there; when the app was opened
// straight on a recording (share sheet, link, installed app) there's nothing to go back to, so go directly.
PF.goBack = () => {
  if (history.state && history.state.pushed) { history.back(); return; }
  history.replaceState({}, "", location.pathname);
  if (PF.phone()) audio.pause();
  PF.show("library", false);
};
PF.show = (v, push, arg) => {
  PF.view = v;
  document.querySelectorAll("#nav button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === v));
  if (v === "library") {
    if (push) history.pushState({}, "", location.pathname);
    if (PF.phone()) { $("#app").classList.remove("detail"); renderList(); return; }  // phone: just show the list
    if (state.cur) { openRec(state.cur.id, false); } else { $("#main").innerHTML = `<div class="placeholder"><div><div class="big">Pick a recording</div>Audio, transcript and summary are all stored on this server.</div></div>`; $("#app").classList.remove("detail"); }
    return;
  }
  audio.pause();
  if (push) history.pushState({ v, pushed: true }, "", "#" + v + (arg ? "/" + arg : ""));
  $("#app").classList.add("detail");
  if (v === "ask") PF.askView(arg);
  else if (v === "trash") PF.trashView();
  else if (v === "tasks") PF.tasksView();
  else if (v === "people") PF.peopleView(arg);
  else PF.highlightsView(arg);
};
const backBtn = `<button class="back" data-back><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="m15 18-6-6 6-6"/></svg>Library</button>`;
function wireBack(root) { root.querySelectorAll("[data-back]").forEach(b => b.onclick = () => PF.goBack()); }

/* ---------------- recording header extras: Export + Send */
PF.decorateDetail = async (d) => {
  const acts = document.querySelector(".dhead .actions"); if (!acts) return;
  const dl = acts.querySelector("a[download]"); if (dl) dl.remove();
  const ex = document.createElement("span"); ex.className = "menuwrap";
  ex.innerHTML = `<button class="iconbtn" title="Export">${I.down}<span class="lbl">Export</span></button>`;
  acts.appendChild(ex);
  ex.firstChild.onclick = e => menu(e.currentTarget, `
    <button data-v="pdf">PDF<small>.pdf</small></button><button data-v="docx">Word<small>.docx</small></button>
    <button data-v="md">Markdown<small>.md</small></button><button data-v="txt">Plain text<small>.txt</small></button>
    <hr><button data-v="srt">Subtitles<small>.srt</small></button><button data-v="vtt">Subtitles<small>.vtt</small></button>
    ${d.has_audio ? `<button data-v="audio">Audio<small>original</small></button>` : ""}<button data-v="json">Raw data<small>.json</small></button>
    <hr><label><input type="checkbox" id="exTr" checked> Include transcript</label>`,
    (fmt, b, m) => { const tr = m.querySelector("#exTr")?.checked ? 1 : 0; location.href = `/api/recordings/${enc(d.id)}/export/${fmt}?transcript=${tr}`; });
  PF.wireTitle(d);
  // Pin / Unpin button
  const pin = document.createElement("span"); pin.className = "menuwrap";
  pin.innerHTML = `<button class="iconbtn${d.pinned ? " pinned" : ""}" title="${d.pinned ? "Unpin" : "Pin to top"}" aria-label="${d.pinned ? "Unpin" : "Pin"}">${I.pin}</button>`;
  acts.appendChild(pin);
  pin.firstChild.onclick = async () => {
    try {
      await api(`/api/recordings/${enc(d.id)}/pin`, { method: d.pinned ? "DELETE" : "POST" });
      d.pinned = !d.pinned; if (state.cur?.id === d.id) state.cur.pinned = d.pinned;
      pin.firstChild.classList.toggle("pinned", d.pinned);
      pin.firstChild.title = d.pinned ? "Unpin" : "Pin to top";
      toast(d.pinned ? "Pinned to top" : "Unpinned"); loadList();
    } catch (err) { toast(err.message); }
  };
  // Local tags: add & remove
  const addTag = $("#addTagBtn");
  if (addTag) addTag.onclick = () => {
    const name = prompt("Add a tag (e.g. Q1, Follow-up, Product):");
    if (!name || !name.trim()) return;
    api(`/api/recordings/${enc(d.id)}/tags`, jsonOpts("POST", { name: name.trim() }))
      .then(() => { toast("Tag added"); openRec(d.id, false, true); loadList(); })
      .catch(err => toast(err.message));
  };
  document.querySelectorAll("#recMeta [data-rmtag]").forEach(b => b.onclick = async e => {
    e.stopPropagation();
    try { await api(`/api/recordings/${enc(d.id)}/tags/${enc(b.dataset.rmtag)}`, { method: "DELETE" });
      toast("Tag removed"); openRec(d.id, false, true); loadList(); } catch (err) { toast(err.message); }
  });
  const shr = document.createElement("span"); shr.className = "menuwrap";
  shr.innerHTML = `<button class="iconbtn" title="Share a link" aria-label="Share a link">${I.link}<span class="lbl">Share</span></button>`;
  acts.appendChild(shr);
  shr.firstChild.onclick = () => PF.shareDialog(d);
  const arc = document.createElement("span"); arc.className = "menuwrap";
  arc.innerHTML = `<button class="iconbtn" title="${d.archived ? "Move to library" : "Archive"}" aria-label="${d.archived ? "Move to library" : "Archive"}">${d.archived ? I.unarchive : I.archive}</button>`;
  acts.appendChild(arc);
  arc.firstChild.onclick = () => PF.archive([d.id], !d.archived, d.title);
  const del = document.createElement("span"); del.className = "menuwrap";
  del.innerHTML = `<button class="iconbtn" title="Delete recording" aria-label="Delete recording">${I.trash}</button>`;
  acts.appendChild(del);
  del.firstChild.onclick = e => menu(e.currentTarget, `<p style="margin:6px 10px 8px;font-size:13px;color:var(--ink-2);max-width:250px">Moves it to Trash on this server for 30 days. It stays in your Pocket account and won't be downloaded again.</p>
      <button data-v="del" style="color:var(--accent);font-weight:600">${I.trash.replace('<svg', '<svg width="15" height="15"')}Move to Trash</button>`, async () => {
    try { await api(`/api/recordings/${enc(d.id)}`, { method: "DELETE" });
      PF.actionToast(`Deleted “${d.title}”`, "Undo", () => PF.restore([d.id])); await PF.afterDelete([d.id]); }
    catch (err) { toast(err.message); } });
  const ints = (await PF.integs()).filter(p => p.connected);
  if (ints.length) {
    const sd = document.createElement("span"); sd.className = "menuwrap";
    sd.innerHTML = `<button class="iconbtn" title="Send to an app">${I.share}<span class="lbl">Send</span></button>`;
    acts.appendChild(sd);
    sd.firstChild.onclick = e => menu(e.currentTarget, ints.map(p => `<button data-v="${p.id}">${esc(p.name)}<small>${p.kind === "notes" ? "page" : "tasks"}</small></button>`).join(""),
      async prov => { try { const r = await api(`/api/recordings/${enc(d.id)}/send`, jsonOpts("POST", { provider: prov }));
        const name = ints.find(p => p.id === prov).name;
        toast(r.link ? `Created a ${name} page` : r.sent ? `Sent ${r.sent} task${r.sent > 1 ? "s" : ""} to ${name}` : r.skipped ? `Already in ${name}` : "No open action items to send");
        if (state.tab === "summary") PF.summaryTab($("#body"), d); } catch (err) { toast(err.message); } });
  }
};

/* ---------------- Summary tab */
PF.summaryTab = async (B, d) => {
  B.innerHTML = working("Loading…");
  const [S, A, T, ints] = await Promise.all([api(`/api/recordings/${enc(d.id)}/summaries`), api(`/api/recordings/${enc(d.id)}/actions`), PF.templates(), PF.integs()]);
  if (state.cur?.id !== d.id || state.tab !== "summary") return;
  // Pocket's summary ends with its own action-item list; the interactive list below replaces it
  const pocketMd = S.pocket ? S.pocket.replace(/^# .*\n/, "").replace(/(^|\n)## Action items\n[\s\S]*?(?=\n## |$)/i, "") : "";
  const opts = [...(S.pocket ? [{ id: "pocket", name: "Pocket", md: pocketMd }] : []),
    ...S.summaries.map(s => ({ id: s.template_id, name: s.name, md: s.markdown, meta: s }))];
  let cur = PF._sumPick?.[d.id] && opts.find(o => o.id === PF._sumPick[d.id]) ? PF._sumPick[d.id] : opts[0]?.id;
  const connected = ints.filter(p => p.connected && p.kind === "tasks");
  const draw = () => {
    const o = opts.find(x => x.id === cur);
    B.innerHTML = `
      <div class="sumbar">${opts.map(x => `<button class="pill" data-sum="${esc(x.id)}" aria-pressed="${x.id === cur}">${esc(x.name)}</button>`).join("")}
        ${S.ai_available ? `<button class="mini" id="newSum">${I.spark}New summary</button>` : ""}</div>
      <div id="newSumBox" hidden class="newsum">
        <div class="row"><select id="tplSel" aria-label="Summary template">${templateSelect(T, "smart")}</select><button class="btn" id="tplGo">Write summary</button></div>
        <p class="desc" id="tplDesc"></p><div id="tplWork"></div></div>
      ${o ? (o.meta ? `<div class="summeta"><span>${esc(o.meta.provider || "AI")} · ${esc(ago(o.meta.created_at))}</span><button data-del="${esc(o.id)}">Delete</button></div>` : "") + PF.md(o.md)
          : `<div class="note">${S.ai_available ? "No summary yet. Pick a template above to write one." : "Pocket hasn't made a summary for this recording yet."}</div>`}
      <div class="note-card">
        <div class="note-card-h"><span>Private notes</span><span id="noteStat" style="margin-left:auto;font-weight:400;text-transform:none;letter-spacing:0"></span></div>
        <textarea id="recNote" placeholder="Jot down private notes about this recording (kept across syncs and searchable)…">${esc(d.note || "")}</textarea>
      </div>
      <div class="actions-h"><h2 class="md" style="font:600 12px/1 var(--mono);text-transform:uppercase;letter-spacing:.08em;color:var(--ink-3)">Action items</h2>
        ${A.ai_available ? `<button class="mini" id="findAI">${I.spark}${A.extracted ? "Find again" : "Find with AI"}</button>` : ""}
        ${connected.length && A.items.some(i => !i.done) ? `<span class="menuwrap"><button class="mini" id="sendAll">${I.share}Send all</button></span>` : ""}</div>
      <div id="aiWork"></div>
      ${A.items.length ? `<ul class="ai-list">${A.items.map(i => `<li data-k="${esc(i.key)}" class="${i.done ? "done" : ""}"><button class="cb ${i.done ? "on" : ""}" data-toggle="${esc(i.key)}" aria-label="${i.done ? "Mark open" : "Mark done"}"></button>
        <span class="tx">${esc(i.text)}${i.sent_to.map(p => `<span class="sentto">${esc((ints.find(x => x.id === p) || {}).name || p)}</span>`).join("")}
        ${i.owner || i.due || i.source === "ai" || i.source === "user" ? `<small>${[i.owner, i.due, i.source === "ai" ? "found by AI" : i.source === "user" ? "added by you" : ""].filter(Boolean).map(esc).join(" · ")}</small>` : ""}</span>
        ${connected.length && !i.done ? `<span class="menuwrap"><button class="mini" data-send="${esc(i.key)}" aria-label="Send to an app">${I.send}</button></span>` : ""}
        <button class="act-del" data-delact="${esc(i.key)}" title="Remove action item" aria-label="Remove">×</button></li>`).join("")}</ul>`
        : `<p class="help" style="color:var(--ink-3);font-size:14px">${A.ai_available ? "None found yet." : "None in this recording."}</p>`}
      <div class="add-task"><input id="newActTxt" placeholder="Add an action item…"><input id="newActOwn" placeholder="Owner (optional)"><input id="newActDue" placeholder="Due (optional)"><button class="btn ghost" id="newActGo" style="height:34px">Add</button></div>`;
    // Private note auto-save
    const rn = $("#recNote");
    if (rn) {
      let nt;
      const saveNote = async () => {
        if (rn.value === (d.note || "")) return;
        $("#noteStat").textContent = "Saving…";
        try { await api(`/api/recordings/${enc(d.id)}/note`, jsonOpts("PUT", { note: rn.value }));
          d.note = rn.value; if (state.cur?.id === d.id) state.cur.note = rn.value;
          $("#noteStat").textContent = "Saved"; loadList(); }
        catch (err) { $("#noteStat").textContent = err.message; }
      };
      rn.oninput = () => { $("#noteStat").textContent = "Unsaved…"; clearTimeout(nt); nt = setTimeout(saveNote, 900); };
      rn.onblur = saveNote;
    }
    // Interactive action item checkboxes, delete, and add
    B.querySelectorAll("[data-toggle]").forEach(btn => btn.onclick = async () => {
      const k = btn.dataset.toggle, it = A.items.find(x => x.key === k); if (!it) return;
      const next = !it.done; it.done = next; draw();
      try { await api(`/api/recordings/${enc(d.id)}/actions/${enc(k)}`, jsonOpts("PATCH", { done: next })); }
      catch (err) { it.done = !next; draw(); toast(err.message); }
    });
    B.querySelectorAll("[data-delact]").forEach(btn => btn.onclick = async () => {
      const k = btn.dataset.delact;
      try { await api(`/api/recordings/${enc(d.id)}/actions/${enc(k)}`, { method: "DELETE" });
        A.items = A.items.filter(x => x.key !== k); draw(); } catch (err) { toast(err.message); }
    });
    const ag = $("#newActGo"), at = $("#newActTxt");
    if (ag && at) {
      const addAct = async () => {
        const text = at.value.trim(); if (!text) return;
        ag.disabled = true;
        try { const r = await api(`/api/recordings/${enc(d.id)}/actions`, jsonOpts("POST", { text, owner: $("#newActOwn").value.trim(), due: $("#newActDue").value.trim() }));
          A.items.push(r.item); draw(); } catch (err) { toast(err.message); ag.disabled = false; }
      };
      ag.onclick = addAct; at.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); addAct(); } };
    }
    B.querySelectorAll("[data-sum]").forEach(b => b.onclick = () => { cur = b.dataset.sum; (PF._sumPick = PF._sumPick || {})[d.id] = cur; draw(); });
    const nb = $("#newSum"); if (nb) nb.onclick = () => { $("#newSumBox").hidden = !$("#newSumBox").hidden; desc(); };
    const desc = () => { const t = T.find(x => x.id === $("#tplSel").value); $("#tplDesc").textContent = t ? t.instructions : ""; };
    const sel = $("#tplSel"); if (sel) sel.onchange = desc;
    const go = $("#tplGo"); if (go) go.onclick = async () => {
      go.disabled = true; const w = $("#tplWork"); w.innerHTML = working("Starting…");
      try { const r = await PF.job(`/api/recordings/${enc(d.id)}/summaries`, { template_id: sel.value }, p => w.innerHTML = working(p));
        (PF._sumPick = PF._sumPick || {})[d.id] = r.template_id; toast(`“${r.name}” is ready`); PF.summaryTab(B, d); }
      catch (err) { w.innerHTML = `<div class="err-line">${esc(err.message)}</div>`; go.disabled = false; }
    };
    B.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {
      if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again to delete"; return; }
      await api(`/api/recordings/${enc(d.id)}/summaries/${enc(b.dataset.del)}`, { method: "DELETE" }); PF._sumPick[d.id] = null; PF.summaryTab(B, d); });
    const f = $("#findAI"); if (f) f.onclick = async () => { f.disabled = true; const w = $("#aiWork");
      try { await PF.job(`/api/recordings/${enc(d.id)}/actions/extract`, {}, p => w.innerHTML = working(p)); PF.summaryTab(B, d); }
      catch (err) { w.innerHTML = `<div class="err-line">${esc(err.message)}</div>`; f.disabled = false; } };
    const sendTo = (anchor, keys) => menu(anchor, connected.map(p => `<button data-v="${p.id}">${esc(p.name)}</button>`).join(""), async prov => {
      try { const r = await api(`/api/recordings/${enc(d.id)}/send`, jsonOpts("POST", { provider: prov, keys }));
        toast(r.sent ? `Sent ${r.sent} to ${connected.find(p => p.id === prov).name}` : "Already sent"); PF.summaryTab(B, d); } catch (err) { toast(err.message); } });
    const sa = $("#sendAll"); if (sa) sa.onclick = e => sendTo(e.currentTarget, "all");
    B.querySelectorAll("[data-send]").forEach(b => b.onclick = e => sendTo(e.currentTarget, [b.dataset.send]));
    B.querySelectorAll(".gem-ts").forEach(b => b.onclick = () => { const p = b.dataset.t.split(":").map(Number); seek(p.reduce((a, x) => a * 60 + x, 0), true); });
  };
  draw();
};

/* ---------------- Transcript: speaker names */
PF.speakerBar = async (B, d) => {
  const bar = document.createElement("div"); bar.className = "spkbar"; B.prepend(bar);
  const S = await api(`/api/recordings/${enc(d.id)}/speakers`);
  if (!S.speakers.length) { bar.remove(); return; }
  const colors = {}; d.speakers.forEach((s, i) => colors[s] = SPK[i % SPK.length]);
  const how = s => s.source === "voice" ? `<small class="src voice" title="Recognised by voice">voice ${Math.round((s.score || 0) * 100)}%</small>`
    : s.source === "ai" ? `<small class="src" title="Named by AI from the conversation">AI</small>` : "";
  bar.innerHTML = `<datalist id="peopleList">${(S.people || []).map(n => `<option value="${esc(n)}">`).join("")}</datalist>`
    + S.speakers.map(s => `<label class="spk"><span class="av" style="background:${colors[s.name || s.original] || "#999"}"></span>
      <input value="${esc(s.name)}" placeholder="${esc(s.original)}" data-l="${esc(s.label)}" list="peopleList" autocomplete="off" aria-label="Name for ${esc(s.original)}">${how(s)}<small>${esc(dur(s.seconds))}</small></label>`).join("")
    + (S.ai_available || S.voice_available ? `<button class="mini" id="autoSpk">${I.spark}Identify speakers</button>` : "")
    + `<span style="font-size:12px;color:var(--ink-3)">Type a name and press Enter${S.voice_available ? ". Their voice is remembered for next time" : ""}</span>`;
  bar.querySelectorAll("input").forEach(inp => {
    const save = async () => { if (inp.value === inp.defaultValue) return;
      await api(`/api/recordings/${enc(d.id)}/speakers`, jsonOpts("PUT", { [inp.dataset.l]: inp.value })); toast("Speaker renamed"); await openRec(d.id, false); state.tab = "transcript"; loadList(); };
    inp.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); inp.blur(); } };
    inp.onblur = save;
  });
  const ab = $("#autoSpk"); if (ab) ab.onclick = async () => { ab.disabled = true; ab.innerHTML = '<i class="spin" style="width:12px;height:12px;border:2px solid var(--line-2);border-top-color:var(--accent);border-radius:50%;display:inline-block"></i> Listening…';
    try { const r = await PF.job(`/api/recordings/${enc(d.id)}/speakers/auto`); const n = Object.keys(r.named).length;
      toast(n ? `Named ${n} speaker${n > 1 ? "s" : ""}` : "Couldn't tell who's who; name them yourself"); await openRec(d.id, false); loadList(); }
    catch (err) { toast(err.message); ab.disabled = false; ab.innerHTML = I.spark + "Identify speakers"; } };
};

/* ---------------- Transcript: inline segment correction & speaker reassignment */
PF.wireSegmentEdits = (B, d) => {
  B.querySelectorAll("[data-edi]").forEach(btn => btn.onclick = e => {
    e.stopPropagation();
    const idx = +btn.dataset.edi, segEl = btn.closest(".seg"), s = d.segments[idx];
    if (!segEl || !s || segEl.querySelector(".seg-editor")) return;
    const ed = document.createElement("div"); ed.className = "seg-editor";
    ed.innerHTML = `<input class="se-spk" list="peopleList" value="${esc(s.speaker)}" placeholder="Speaker name">
      <textarea class="se-txt">${esc(s.text)}</textarea>
      <div class="rowbtns" style="margin-top:2px"><button class="btn" data-a="save" style="height:32px">Save</button>
        <button class="btn ghost" data-a="cancel" style="height:32px">Cancel</button>
        ${s.edited ? `<button class="mini" data-a="revert">Revert original</button>` : ""}</div>`;
    segEl.querySelector(".txt").appendChild(ed);
    ed.querySelector(".se-txt").focus();
    ed.onclick = ev => ev.stopPropagation();
    ed.querySelector('[data-a="cancel"]').onclick = () => ed.remove();
    ed.querySelector('[data-a="save"]').onclick = async () => {
      try {
        await api(`/api/recordings/${enc(d.id)}/segments/${idx}`, jsonOpts("PUT", {
          speaker: ed.querySelector(".se-spk").value.trim(), text: ed.querySelector(".se-txt").value.trim()
        }));
        toast("Transcript updated"); await openRec(d.id, false, true); loadList();
      } catch (err) { toast(err.message); }
    };
    const rv = ed.querySelector('[data-a="revert"]');
    if (rv) rv.onclick = async () => {
      try { await api(`/api/recordings/${enc(d.id)}/segments/${idx}`, { method: "DELETE" });
        toast("Reverted segment"); await openRec(d.id, false, true); loadList(); } catch (err) { toast(err.message); }
    };
  });
};

/* ---------------- Tasks view (cross-library action items) */
PF.tasksView = async () => {
  const st = PF._taskFilter || { status: "open", owner: "", q: "" };
  PF._taskFilter = st;
  const ints = (await PF.integs()).filter(p => p.connected && p.kind === "tasks");
  const load = async () => {
    const p = new URLSearchParams({ status: st.status, owner: st.owner, q: st.q });
    const data = await api("/api/actions?" + p);
    $("#main").innerHTML = `<div class="view"><div class="vhead">${backBtn}<h2>Tasks</h2>
        <div class="sub">Action items across every recording. Tick them off here or send them to a task app.</div></div>
      <div class="vbody"><div class="vinner">
        <div class="task-filters">
          <button class="pill" data-st="open" aria-pressed="${st.status === "open"}">Open · ${data.open_count}</button>
          <button class="pill" data-st="done" aria-pressed="${st.status === "done"}">Done · ${data.done_count}</button>
          <button class="pill" data-st="all" aria-pressed="${st.status === "all"}">All</button>
          ${data.owners.length ? `<select id="tOwn"><option value="">All owners</option>${data.owners.map(o => `<option value="${esc(o)}"${st.owner === o ? " selected" : ""}>${esc(o)}</option>`).join("")}</select>` : ""}
          <input id="tQ" type="search" value="${esc(st.q)}" placeholder="Filter tasks…">
        </div>
        ${data.items.length ? `<ul class="ai-list">${data.items.map(i => `<li data-rec="${esc(i.rec_id)}" data-k="${esc(i.key)}" class="${i.done ? "done" : ""}">
          <button class="cb ${i.done ? "on" : ""}" data-tg="${esc(i.key)}" aria-label="${i.done ? "Mark open" : "Mark done"}"></button>
          <span class="tx">${esc(i.text)}${i.sent_to.map(x => `<span class="sentto">${esc(x)}</span>`).join("")}
            <small><button class="task-rec" data-open="${esc(i.rec_id)}">${esc(i.recording_title)}</button>${[i.owner, i.due, (i.recording_at || "").slice(0, 10)].filter(Boolean).map(esc).join(" · ")}</small></span>
          ${ints.length && !i.done ? `<span class="menuwrap"><button class="mini" data-tsend="${esc(i.key)}" aria-label="Send">${I.send}</button></span>` : ""}
          <button class="act-del" data-tdel="${esc(i.key)}" title="Remove">×</button></li>`).join("")}</ul>`
          : `<div class="note">No matching tasks.</div>`}
      </div></div></div>`;
    wireBack($("#main"));
    $("#main").querySelectorAll("[data-st]").forEach(b => b.onclick = () => { st.status = b.dataset.st; load(); });
    const to = $("#tOwn"); if (to) to.onchange = () => { st.owner = to.value; load(); };
    let qt2; const tq = $("#tQ"); if (tq) tq.oninput = () => { clearTimeout(qt2); qt2 = setTimeout(() => { st.q = tq.value; load(); }, 200); };
    $("#main").querySelectorAll("[data-open]").forEach(b => b.onclick = () => goSource(b.dataset.open, "", {}));
    $("#main").querySelectorAll("[data-tg]").forEach(b => b.onclick = async () => {
      const li = b.closest("li"), rec = li.dataset.rec, k = li.dataset.k, done = !li.classList.contains("done");
      try { await api(`/api/recordings/${enc(rec)}/actions/${enc(k)}`, jsonOpts("PATCH", { done })); load(); }
      catch (err) { toast(err.message); }
    });
    $("#main").querySelectorAll("[data-tdel]").forEach(b => b.onclick = async () => {
      const li = b.closest("li");
      try { await api(`/api/recordings/${enc(li.dataset.rec)}/actions/${enc(li.dataset.k)}`, { method: "DELETE" }); load(); }
      catch (err) { toast(err.message); }
    });
    $("#main").querySelectorAll("[data-tsend]").forEach(b => b.onclick = e => {
      const li = b.closest("li"), rec = li.dataset.rec, k = li.dataset.k;
      menu(e.currentTarget, ints.map(p => `<button data-v="${p.id}">${esc(p.name)}</button>`).join(""), async prov => {
        try { await api(`/api/recordings/${enc(rec)}/send`, jsonOpts("POST", { provider: prov, keys: [k] }));
          toast("Sent"); load(); } catch (err) { toast(err.message); }
      });
    });
  };
  await load();
};

/* ---------------- People Directory & Meeting Prep */
PF.peopleView = async (pid) => {
  if (pid) {
    $("#main").innerHTML = `<div class="view"><div class="vhead">${backBtn}<h2>Loading…</h2></div><div class="vbody"><div class="vinner">${working("Loading dossier…")}</div></div></div>`;
    let D;
    try { D = await api(`/api/people/${enc(pid)}/dossier`); } catch (err) { toast(err.message); return PF.peopleView(); }
    const p = D.person;
    $("#main").innerHTML = `<div class="view"><div class="vhead">
        <button class="back" id="pplBack" style="display:inline-flex">‹ People</button>
        <h2>${esc(p.name)}</h2>
        ${D.ai_available && D.recording_count ? `<button class="btn" id="prepGo">${I.spark} Meeting prep</button>` : ""}
        ${p.note ? `<div class="sub">${esc(p.note)}</div>` : ""}</div>
      <div class="vbody"><div class="vinner">
        <div class="dossier-stats">
          <div><b>${D.recording_count}</b><span>Recording${D.recording_count === 1 ? "" : "s"}</span></div>
          <div><b>${esc(dur(D.total_talk_seconds))}</b><span>Total talk time</span></div>
          <div><b>${D.open_tasks.length}</b><span>Open action item${D.open_tasks.length === 1 ? "" : "s"}</span></div>
          <div><b>${p.prints || 0}</b><span>Voiceprint${p.prints === 1 ? "" : "s"}</span></div>
        </div>
        <div id="prepBox"></div>
        ${D.open_tasks.length ? `<h4 class="lh">Open action items</h4><ul class="ai-list">${D.open_tasks.map(i => `<li data-rec="${esc(i.rec_id)}" data-k="${esc(i.key)}">
          <button class="cb" data-ptg="${esc(i.key)}" aria-label="Mark done"></button>
          <span class="tx">${esc(i.text)}<small><button class="task-rec" data-open="${esc(i.rec_id)}">${esc(i.recording_title)}</button>${[i.owner, i.due].filter(Boolean).map(esc).join(" · ")}</small></span></li>`).join("")}</ul>` : ""}
        <h4 class="lh" style="margin-top:22px">Recordings</h4>
        ${D.recordings.length ? `<ul class="users">${D.recordings.map(r => `<li><span class="nm"><b><button class="task-rec" style="font-size:15px;color:var(--ink);text-decoration:none" data-open="${esc(r.id)}">${esc(r.title)}</button></b>
          <small>${esc((r.recording_at || "").slice(0, 10))} · ${esc(dur(r.duration))} · spoke ${esc(dur(r.talk_seconds))}</small></span></li>`).join("")}</ul>`
          : `<div class="note">No recordings matched to ${esc(p.name)} yet.</div>`}
      </div></div></div>`;
    $("#pplBack").onclick = () => PF.show("people", true);
    $("#main").querySelectorAll("[data-open]").forEach(b => b.onclick = () => goSource(b.dataset.open, "", {}));
    $("#main").querySelectorAll("[data-ptg]").forEach(b => b.onclick = async () => {
      const li = b.closest("li");
      await api(`/api/recordings/${enc(li.dataset.rec)}/actions/${enc(li.dataset.k)}`, jsonOpts("PATCH", { done: true }));
      PF.peopleView(pid);
    });
    const pg = $("#prepGo");
    if (pg) pg.onclick = async () => {
      pg.disabled = true; const box = $("#prepBox"); box.innerHTML = working(`Preparing briefing for ${p.name}…`);
      try {
        const res = await PF.job(`/api/people/${enc(pid)}/prep`, {}, msg => box.innerHTML = working(msg));
        box.innerHTML = `<div class="prep-card"><h4 class="lh" style="margin:0 0 8px">Meeting prep · ${esc(p.name)}</h4>${PF.md(res.markdown, true)}
          ${(res.sources || []).length ? `<div class="srcs">${res.sources.map(s => `<button class="src" data-open="${esc(s.rec_id)}"><b>${s.n}</b>${esc(s.title)} · ${esc(s.date)}</button>`).join("")}</div>` : ""}</div>`;
        box.querySelectorAll("[data-open]").forEach(b => b.onclick = () => goSource(b.dataset.open, "", {}));
        box.querySelectorAll(".cite").forEach(c => c.onclick = () => {
          const s = (res.sources || []).find(x => x.n == c.dataset.n); if (s) goSource(s.rec_id, "", {});
        });
      } catch (err) { box.innerHTML = `<div class="err-line">${esc(err.message)}</div>`; }
      pg.disabled = false;
    };
    return;
  }
  const P = await api("/api/people");
  $("#main").innerHTML = `<div class="view"><div class="vhead">${backBtn}<h2>People</h2>
      <button class="btn ghost" id="pplSet">Manage voices</button>
      <div class="sub">Click anyone to see their recordings, talk time, open commitments, and AI Meeting Prep.</div></div>
    <div class="vbody"><div class="vinner">
      ${P.people.length ? `<div class="people-grid">${P.people.map(p => `<button class="pcard" data-pid="${p.id}">
        <b>${esc(p.name)}</b>${p.note ? `<span>${esc(p.note)}</span>` : ""}
        <small>${p.prints ? `${p.prints} voiceprint${p.prints === 1 ? "" : "s"}` : "No voiceprint"}${p.last_heard ? " · " + esc(ago(p.last_heard)) : ""}</small></button>`).join("")}</div>`
        : `<div class="note">No people yet. Name speakers in any recording or add them in Settings → People &amp; voices.</div>`}
    </div></div></div>`;
  wireBack($("#main"));
  $("#pplSet").onclick = () => openSettings("people");
  $("#main").querySelectorAll("[data-pid]").forEach(b => b.onclick = () => PF.show("people", true, b.dataset.pid));
};

/* ---------------- In-Browser Quick Recorder (PWA) */
PF.openRecorder = async () => {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
    toast("Browser recording requires HTTPS and a browser with MediaRecorder support."); return;
  }
  document.getElementById("recModal")?.remove();
  const wrap = document.createElement("div"); wrap.id = "recModal"; wrap.className = "pmodal";
  wrap.innerHTML = `<div class="pmodal-card" role="dialog" aria-modal="true" aria-label="Record audio">
    <div class="pmodal-h"><h3>Record audio</h3><button class="x" aria-label="Close">×</button></div>
    <div class="pmodal-b">
      <div class="rec-timer"><span class="rec-pulse" id="recDot" style="display:none"></span><span id="recClock">00:00</span></div>
      <p class="help" id="recHint" style="text-align:center">Tap Start to record directly from your microphone. When you finish, it uploads and transcribes automatically.</p>
      <label class="field"><span>Title (optional)</span><input type="text" id="recTitleIn" placeholder="Leave blank to auto-title from transcript"></label>
      <div class="rowbtns" style="justify-content:center;margin-top:16px">
        <button class="btn" id="recStart">Start recording</button>
        <button class="btn ghost" id="recPause" hidden>Pause</button>
        <button class="btn" id="recStop" hidden>Stop &amp; transcribe</button>
      </div>
    </div></div>`;
  document.body.appendChild(wrap);
  let stream = null, mr = null, chunks = [], sec = 0, timer = null;
  const cleanup = () => { clearInterval(timer); stream?.getTracks().forEach(t => t.stop()); wrap.remove(); };
  wrap.querySelector(".x").onclick = cleanup;
  wrap.onclick = e => { if (e.target === wrap && (!mr || mr.state === "inactive")) cleanup(); };
  const tick = () => { sec++; $("#recClock").textContent = `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(sec % 60).padStart(2, "0")}`; };
  $("#recStart").onclick = async () => {
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (err) { toast("Microphone access denied"); return; }
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find(m => MediaRecorder.isTypeSupported(m)) || "";
    mr = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    chunks = []; sec = 0;
    mr.ondataavailable = e => { if (e.data.size > 0) chunks.push(e.data); };
    mr.onstop = async () => {
      const mtype = mr.mimeType || "audio/webm";
      const ext = mtype.includes("mp4") ? ".m4a" : ".webm";
      const blob = new Blob(chunks, { type: mtype });
      const title = $("#recTitleIn").value.trim();
      const fname = (title || `Voice memo ${new Date().toISOString().slice(0, 16).replace("T", " ")}`) + ext;
      const fd = new FormData(); fd.append("file", blob, fname);
      fd.append("recorded_at", PF.recStarted || new Date().toISOString());
      if (title) fd.append("title", title);
      cleanup();
      toast("Uploading recording…");
      try {
        const r = await fetch("/api/upload", { method: "POST", body: fd, headers: { "X-Pocket-Upload": "1" } });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.detail || "Upload failed");
        toast(`Saved “${j.title}”. Transcribing now.`); await loadList(); PF.view = "library"; openRec(j.id, true);
      } catch (err) { toast(err.message); }
    };
    PF.recStarted = new Date().toISOString(); mr.start(1000);
    timer = setInterval(tick, 1000);
    $("#recDot").style.display = "inline-block";
    $("#recHint").textContent = "Recording…";
    $("#recStart").hidden = true; $("#recPause").hidden = false; $("#recStop").hidden = false;
  };
  $("#recPause").onclick = () => {
    if (!mr) return;
    if (mr.state === "recording") { mr.pause(); clearInterval(timer); $("#recDot").style.display = "none"; $("#recPause").textContent = "Resume"; $("#recHint").textContent = "Paused"; }
    else if (mr.state === "paused") { mr.resume(); timer = setInterval(tick, 1000); $("#recDot").style.display = "inline-block"; $("#recPause").textContent = "Pause"; $("#recHint").textContent = "Recording…"; }
  };
  $("#recStop").onclick = () => { clearInterval(timer); if (mr && mr.state !== "inactive") mr.stop(); };
};

/* ---------------- Chat (Ask Pocket) */
function msgHtml(m, chat) {
  if (m.role === "user") return `<div class="msg user">${esc(m.content)}</div>`;
  if (m.kind === "error") return `<div class="msg err">${esc(m.content)}</div>`;
  const srcs = m.sources || [];
  return `<div class="msg bot" data-id="${m.id}">
    ${m.kind === "research" ? `<div class="kind">${I.spark.replace('<svg', '<svg width="13" height="13"')}Deep Research · ${m.extra.passages || 0} passages</div>` : ""}
    ${PF.md(m.content, true)}
    ${srcs.length ? `<div class="srcs">${srcs.map(s => `<button class="src" data-rec="${esc(s.rec_id)}" data-s="${s.start ?? ""}"><b>${s.n}</b>${esc(s.title)} · ${esc(s.date)}${s.start != null ? " · " + fmt(s.start) : ""}</button>`).join("")}</div>` : ""}
    ${m.extra?.infographic ? `<div style="margin-top:14px">${PF.infoCard(m.extra.infographic)}</div>` : `<div class="msgacts"><button class="mini" data-ig="${m.id}">${I.spark}Infographic</button></div>`}
  </div>`;
}
function goSource(rec, start, chat) {
  if (chat.rec_id && rec === chat.rec_id && state.cur?.id === rec) { if (start !== "" && start != null) seek(+start, true); return; }
  PF.view = "library"; document.querySelectorAll("#nav button").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === "library"));
  openRec(rec, true).then(() => { if (start !== "" && start != null) { state.tab = "transcript"; renderDetail(); setTimeout(() => seek(+start, true), 300); } });
}
PF.chat = async (root, chatId, opts = {}) => {
  let chat = await api(`/api/chats/${chatId}`);
  const sugg = chat.rec_id ? ["What were the decisions?", "What did I commit to?", "Summarise this in 3 bullets", "What questions were left open?"]
    : ["What did I promise people this week?", "Summarise everything about the budget", "Which calls mentioned pricing?", "What's still open from my meetings?"];
  root.innerHTML = `<div class="chat"><div class="msgs" id="msgs"></div><div id="typing"></div>
    <div class="composer"><div class="box"><textarea id="q2" rows="1" placeholder="${chat.rec_id ? "Ask about this recording…" : "Ask anything about your recordings…"}"></textarea>
      <button class="send" id="sendQ" aria-label="Send">${I.send}</button></div>
      <div class="opts"><label class="switch"><input type="checkbox" id="deep"> Deep Research</label><span id="modeHint"></span></div></div></div>`;
  const M = root.querySelector("#msgs"), T = root.querySelector("#typing"), Q = root.querySelector("#q2");
  const draw = () => {
    M.innerHTML = chat.messages.length ? chat.messages.map(m => msgHtml(m, chat)).join("")
      : `<div class="suggest">${sugg.map(s => `<button>${esc(s)}</button>`).join("")}</div>`;
    M.querySelectorAll(".suggest button").forEach(b => b.onclick = () => { Q.value = b.textContent; Q.focus(); });
    M.querySelectorAll(".msg.bot").forEach(el => {
      const m = chat.messages.find(x => x.id == el.dataset.id);
      el.querySelectorAll(".cite").forEach(c => c.onclick = () => { const s = (m.sources || []).find(x => x.n == c.dataset.n) || (m.sources || [])[0]; if (!s) return;
        const t = c.dataset.t ? c.dataset.t.split(":").map(Number).reduce((a, x) => a * 60 + x, 0) : s.start; goSource(s.rec_id, t, chat); });
      el.querySelectorAll(".src").forEach(b => b.onclick = () => goSource(b.dataset.rec, b.dataset.s, chat));
      const ig = el.querySelector("[data-ig]"); if (ig) ig.onclick = async () => { ig.disabled = true; ig.innerHTML = "Designing…";
        try { await PF.job(`/api/chats/${chat.id}/messages/${ig.dataset.ig}/infographic`); chat = await api(`/api/chats/${chat.id}`); draw(); } catch (err) { toast(err.message); ig.disabled = false; } };
      el.querySelectorAll(".igprint").forEach(b => b.onclick = () => PF.printCard(b.closest(".igwrap")));
    });
  };
  draw();
  const deep = root.querySelector("#deep");
  deep.onchange = () => root.querySelector("#modeHint").textContent = deep.checked ? "Plans several searches and writes a cited report. Takes longer." : "";
  Q.oninput = () => { Q.style.height = "auto"; Q.style.height = Math.min(160, Q.scrollHeight) + "px"; };
  Q.onkeydown = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); root.querySelector("#sendQ").click(); } };
  root.querySelector("#sendQ").onclick = async () => {
    const text = Q.value.trim(); if (!text) return;
    if (!chat.ai_available) { toast("No AI is set up yet. An admin can add one in Settings → AI."); return; }
    const btn = root.querySelector("#sendQ"); btn.disabled = true; Q.value = ""; Q.style.height = "auto";
    chat.messages.push({ role: "user", content: text, id: "tmp" }); draw();
    T.innerHTML = working(deep.checked ? "Planning the research…" : "Thinking…"); T.scrollIntoView({ block: "end", behavior: "smooth" });
    try { await PF.job(`/api/chats/${chat.id}/messages`, { content: text, mode: deep.checked ? "research" : "ask" }, p => T.innerHTML = working(p)); }
    catch (err) { /* the error is stored as a message */ }
    T.innerHTML = ""; chat = await api(`/api/chats/${chat.id}`); draw(); btn.disabled = false;
    M.lastElementChild?.scrollIntoView({ block: "start", behavior: "smooth" });
    if (opts.onChange) opts.onChange(chat);
  };
};
PF.askTab = async (B, d) => {
  B.innerHTML = working("Loading…");
  let chats = await api(`/api/chats?rec_id=${enc(d.id)}`);
  let chat = chats[0] || await api("/api/chats", jsonOpts("POST", { rec_id: d.id }));
  if (state.cur?.id !== d.id) return;
  B.innerHTML = `<div id="chatRoot"></div>${chats.length ? `<p style="margin-top:8px"><button class="mini" id="newChat">New conversation</button></p>` : ""}`;
  await PF.chat($("#chatRoot"), chat.id);
  const nc = $("#newChat"); if (nc) nc.onclick = async () => { const c = await api("/api/chats", jsonOpts("POST", { rec_id: d.id })); PF.chat($("#chatRoot"), c.id); nc.remove(); };
};
PF.askView = async (chatId) => {
  const chats = await api("/api/chats");
  const library = chats.filter(c => !c.rec_id);
  let cur = chatId ? +chatId : library[0]?.id;
  if (!cur) cur = (await api("/api/chats", jsonOpts("POST", {}))).id;
  const titleOf = c => c.rec_id ? (state.list.find(r => r.id === c.rec_id)?.title || "A recording") + ": " + c.title : c.title;
  $("#main").innerHTML = `<div class="view"><div class="vhead">${backBtn}<h2>Ask Pocket</h2><button class="btn ghost" id="newAsk">New chat</button>
      <div class="sub">Answers come from your own recordings, with links to the exact moment. Turn on Deep Research for a longer, cited report.</div></div>
    <div class="vbody" id="askScroll"><div class="vinner"><div class="chatlist">${chats.slice(0, 30).map(c => `<button class="pill" data-c="${c.id}" aria-pressed="${c.id === cur}" title="${esc(titleOf(c))}">${esc(titleOf(c))}</button>`).join("")}</div>
      <div id="askRoot"></div></div></div></div>`;
  wireBack($("#main"));
  $("#newAsk").onclick = async () => { const c = await api("/api/chats", jsonOpts("POST", {})); PF.show("ask", true, c.id); };
  $("#main").querySelectorAll("[data-c]").forEach(b => b.onclick = () => PF.show("ask", true, b.dataset.c));
  await PF.chat($("#askRoot"), cur, { onChange: () => {} });
};

/* ---------------- Infographic */
const THEME = { meeting: "#2f6fdb", sales: "#1f9d6b", finance: "#c99212", personal: "#a44fd1", learning: "#0f8fa3", research: "#d2461f", general: "#d2461f" };
PF.infoCard = (g) => {
  const c = THEME[g.theme] || THEME.general;
  return `<div class="igwrap"><div class="ig" style="--igc:${c}">
    <div class="ig-h"><div class="k">${esc(g.theme || "summary")}${g.source ? " · " + esc(g.source.date) : ""}</div><h3>${esc(g.title)}</h3>${g.subtitle ? `<p>${esc(g.subtitle)}</p>` : ""}<span class="dot"><i></i></span></div>
    ${g.stats?.length ? `<div class="ig-stats">${g.stats.map(s => `<div><b>${esc(s.value)}</b><span>${esc(s.label)}</span></div>`).join("")}</div>` : ""}
    <div class="ig-grid"><div class="ig-col">
      ${g.highlights?.length ? `<h4>Highlights</h4><ol class="ig-hl">${g.highlights.map(h => `<li><span>${esc(h)}</span></li>`).join("")}</ol>` : ""}
      ${g.timeline?.length ? `<h4>Timeline</h4><ul class="ig-tl">${g.timeline.map(t => `<li><b>${esc(t.time)}</b>${esc(t.label)}</li>`).join("")}</ul>` : ""}
    </div><div class="ig-col">
      ${g.quote ? `<h4>In their words</h4><blockquote class="ig-q">“${esc(g.quote.text)}”<cite>— ${esc(g.quote.speaker || "")}</cite></blockquote>` : ""}
      ${g.people?.length ? `<h4>People</h4><div class="ig-ppl">${g.people.map(p => `<span>${esc(p.name)}${p.role ? `<small>${esc(p.role)}</small>` : ""}</span>`).join("")}</div>` : ""}
      ${g.actions?.length ? `<h4>Next steps</h4><ul class="ig-act">${g.actions.map(a => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
    </div></div>
    <div class="ig-f"><span>${g.source ? esc(g.source.title) : "Ask Pocket"}</span><span>Pocket Library</span></div>
  </div><div class="igbtns" style="margin-top:10px"><button class="mini igprint">${I.print}Print or save as PDF</button></div></div>`;
};
PF.printCard = (wrap) => { wrap.classList.add("printing"); window.print(); setTimeout(() => wrap.classList.remove("printing"), 500); };
PF.infographicTab = async (B, d) => {
  B.innerHTML = working("Loading…");
  const r = await api(`/api/recordings/${enc(d.id)}/infographic`);
  if (state.cur?.id !== d.id) return;
  const make = async (btn) => { btn.disabled = true; const w = $("#igWork");
    try { await PF.job(`/api/recordings/${enc(d.id)}/infographic`, {}, p => w.innerHTML = working(p)); PF.infographicTab(B, d); loadList(); }
    catch (err) { w.innerHTML = `<div class="err-line">${esc(err.message)}</div>`; btn.disabled = false; } };
  B.innerHTML = r.infographic
    ? `${r.ai_available ? `<div class="igbtns"><button class="mini" id="igRe">${I.spark}Redo</button></div>` : ""}<div id="igWork"></div>${PF.infoCard(r.infographic)}`
    : `<div class="note">A one-page visual summary of this recording: key numbers, highlights, timeline, a quote, people and next steps.</div>
       ${r.ai_available ? `<button class="btn" id="igMake">Make an infographic</button>` : `<p class="help">An admin needs to set up AI in Settings first.</p>`}<div id="igWork"></div>`;
  const b = $("#igRe") || $("#igMake"); if (b) b.onclick = () => make(b);
  B.querySelectorAll(".igprint").forEach(x => x.onclick = () => PF.printCard(x.closest(".igwrap")));
};

/* ---------------- Highlights view */
PF.highlightsView = async (day) => {
  const H = await api("/api/highlights");
  const tz = H.settings.timezone; const today = new Date().toLocaleDateString("en-CA", { timeZone: tz });
  let cur = day || H.days[0]?.day;
  const sched = H.settings.highlights_enabled ? `Written automatically every day at ${String(H.settings.highlights_hour).padStart(2, "0")}:00 (${esc(tz)}).` : `Turn on daily highlights in Settings to get them automatically.`;
  $("#main").innerHTML = `<div class="view"><div class="vhead">${backBtn}<h2>Daily Highlights</h2>
      <span class="menuwrap"><button class="btn ghost" id="hlMake">Write highlights</button></span><div class="sub">${sched}</div></div>
    <div class="vbody"><div class="vinner"><div class="hl-days">${H.days.map(x => `<button class="pill" data-d="${x.day}" aria-pressed="${x.day === cur}">${esc(new Date(x.day + "T12:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" }))}</button>`).join("")}</div>
      <div id="hlBody"></div></div></div></div>`;
  wireBack($("#main"));
  const show = () => { const x = H.days.find(y => y.day === cur);
    $("#hlBody").innerHTML = x ? `<div class="hl-recs">${x.recordings.map(id => { const r = state.list.find(y => y.id === id); return r ? `<button class="src" data-rec="${esc(id)}">${esc(r.title)}</button>` : ""; }).join("")}</div>${PF.md(x.content)}`
      : `<div class="note">No highlights yet. ${H.ai_available ? "Write today's now, or turn on the daily digest in Settings." : "An admin needs to set up AI in Settings first."}</div>`;
    $("#hlBody").querySelectorAll("[data-rec]").forEach(b => b.onclick = () => goSource(b.dataset.rec, "", {})); };
  show();
  $("#main").querySelectorAll("[data-d]").forEach(b => b.onclick = () => { cur = b.dataset.d; $("#main").querySelectorAll("[data-d]").forEach(x => x.setAttribute("aria-pressed", x === b)); show(); });
  $("#hlMake").onclick = e => menu(e.currentTarget, `<button data-v="${today}">Today</button><button data-v="${new Date(Date.now() - 864e5).toLocaleDateString("en-CA", { timeZone: tz })}">Yesterday</button>
      <hr><label><input type="checkbox" id="hlMail"> Email it to me too</label>`, async (d2, b, m) => {
    const mail = m.querySelector("#hlMail")?.checked; $("#hlBody").innerHTML = working("Starting…");
    try { await PF.job("/api/highlights", { day: d2, email: mail }, p => $("#hlBody").innerHTML = working(p)); PF.highlightsView(d2); }
    catch (err) { $("#hlBody").innerHTML = `<div class="err-line">${esc(err.message)}</div>`; } });
};

/* ---------------- uploads */
const UPLOAD_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 16V4m0 0-4 4m4-4 4 4M5 20h14"/></svg>';
PF.upload = async (files) => {
  let last = null;
  for (const f of files) {
    toast(`Uploading “${f.name}”…`);
    const fd = new FormData(); fd.append("file", f, f.name);
    if (f.lastModified) fd.append("file_modified", String(f.lastModified));
    try {
      const r = await fetch("/api/upload", { method: "POST", body: fd, headers: { "X-Pocket-Upload": "1" } });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || `Upload failed (${r.status})`);
      toast(j.duplicate ? j.message : `Uploaded “${j.title}”. Transcribing now.`); last = j.id;
    } catch (err) { toast(err.message); }
  }
  await loadList();
  if (last) { PF.view = "library"; openRec(last, true); }
};
PF.transcriptionBanner = d => {
  if (d.source !== "upload" || d.transcription === "done" || (d.segments.length && d.transcription !== "running")) return "";
  if (d.transcription === "failed") return `<div class="tstat fail"><div><b>Not transcribed yet</b><span>${esc(d.transcription_error || "Gemini couldn't transcribe this recording.")}</span></div>
      <button class="btn" id="tRetry">Try again</button></div>`;
  return `<div class="tstat"><span class="spinner"></span><div><b>Transcribing with Gemini…</b><span>Usually a minute or two. Summaries and your automations run as soon as it's done.</span></div></div>`;
};
PF.wireTranscription = d => {
  clearTimeout(PF._tpoll);
  const retry = $("#tRetry");
  if (retry) retry.onclick = async () => { retry.disabled = true;
    try { await api(`/api/recordings/${enc(d.id)}/transcribe`, { method: "POST" }); await openRec(d.id, false, true); loadList(); }
    catch (err) { toast(err.message); retry.disabled = false; } };
  if (d.source === "upload" && (d.transcription === "pending" || d.transcription === "running"))
    PF._tpoll = setTimeout(async function poll() {
      if (state.cur?.id !== d.id) return;
      let now; try { now = await api(`/api/recordings/${enc(d.id)}`); } catch { return; }
      if (state.cur?.id !== d.id) return;
      if (now.transcription === d.transcription) { PF._tpoll = setTimeout(poll, 4000); return; }  // keep playback going
      await openRec(d.id, false, true); loadList();
      if (now.transcription === "done") toast("Transcript ready");
    }, 4000);
};
(() => {
  const btn = document.getElementById("uploadBtn"), inp = document.getElementById("uploadFile");
  if (btn && inp) { btn.onclick = () => inp.click(); inp.onchange = () => { if (inp.files.length) PF.upload([...inp.files]); inp.value = ""; }; }
  // drag and drop audio anywhere on the page (desktop)
  addEventListener("dragover", e => { if ([...(e.dataTransfer?.items || [])].some(i => i.kind === "file")) e.preventDefault(); });
  addEventListener("drop", e => { const fs = [...(e.dataTransfer?.files || [])].filter(f => /^(audio|video)\//.test(f.type) || /\.(m4a|mp3|wav|ogg|opus|flac|aac|webm|amr|3gp)$/i.test(f.name));
    if (fs.length) { e.preventDefault(); PF.upload(fs); } });
})();

/* A selectable, read-only field with a Copy button. Works on phones: if the clipboard API
   is refused, the text is selected and copied the old way, and it can always be long-pressed. */
PF.copyField = text => `<div class="copyfield"><input readonly value="${esc(text)}" spellcheck="false" autocapitalize="off"><button type="button" class="btn ghost">Copy</button></div>`;
PF.wireCopyFields = root => root?.querySelectorAll(".copyfield").forEach(f => {
  const inp = f.querySelector("input"), btn = f.querySelector("button");
  inp.onfocus = inp.onclick = () => inp.setSelectionRange(0, inp.value.length);
  btn.onclick = async () => {
    let ok = false;
    try { await navigator.clipboard.writeText(inp.value); ok = true; } catch {}
    if (!ok) { inp.focus(); inp.setSelectionRange(0, inp.value.length); try { ok = document.execCommand("copy"); } catch {} }
    toast(ok ? "Copied" : "Selected. Tap and hold, then Copy");
    if (ok) { btn.textContent = "Copied"; setTimeout(() => btn.textContent = "Copy", 1800); }
  };
});

PF.renderShare = async (fresh) => {
  const box = $("#shareBody"); if (!box) return;
  const T = await api("/api/tokens"), mine = T.tokens.filter(t => t.scope === "upload");
  const https = /^https:/.test(T.upload_url);
  const isIOS = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const freshBox = fresh ? `<div class="newsum" id="freshTok"><b style="font-size:14px">Copy these now. They won't be shown again.</b>
      <p class="help" style="margin:8px 0 4px">Shortcut URL (includes the token), for the iPhone Shortcut:</p>
      ${PF.copyField(T.upload_url + "?token=" + fresh)}
      <p class="help" style="margin:10px 0 4px">Token only, for an <code>Authorization: Bearer</code> header (HTTP Shortcuts on Android):</p>
      ${PF.copyField(fresh)}</div>` : "";
  const manual = `
    <ol class="steps">
      <li>Tap <b>Create upload token</b> below and copy the <b>Shortcut URL</b> it shows.</li>
      <li>In the <b>Shortcuts</b> app, tap <b>+</b> and name it <b>Send to Pocket Library</b>. Tap <b>ⓘ</b>, turn on <b>Show in Share Sheet</b>, and set it to receive <b>Media</b> and <b>Files</b>.</li>
      <li>Add the action <b>Get Contents of URL</b> and paste the Shortcut URL. Tap <b>Show More</b>: <b>Method</b> <code>POST</code>, <b>Request Body</b> <code>Form</code>, then <b>Add new field → File</b> with key <code>file</code> and value <b>Shortcut Input</b>.</li>
      <li>In Voice Memos, Files or WhatsApp, tap <b>Share</b> on a recording and choose <b>Send to Pocket Library</b>.</li></ol>`;
  box.innerHTML = `
    ${https ? "" : `<p class="help" style="color:var(--accent)">Phones need a secure <b>https</b> address for this. Open Pocket Library through your reverse proxy (an admin can set the public address in Settings → Server).</p>`}
    <h5 class="sub">Android</h5>
    <ol class="steps">
      <li>Open Pocket Library in <b>Chrome</b> on your phone and sign in.</li>
      <li>Tap <b>⋮ → Add to Home screen → Install</b>.</li>
      <li>In your recorder, Files or WhatsApp, tap <b>Share</b> on an audio file and choose <b>Pocket Library</b>. It opens on the new recording while it's transcribed.</li></ol>
    <h5 class="sub">iPhone</h5>
    ${T.ios_shortcut_url ? `
      <ol class="steps">
        <li>${isIOS ? "Tap" : "On your iPhone, open Pocket Library, go to Settings → Share from your phone and tap"} <b>Set up on this iPhone</b>. It makes your personal Shortcut URL, copies it, and opens the Shortcut.</li>
        <li>On the <b>Add Shortcut</b> screen, tap the box, choose <b>Paste</b>, then tap <b>Add Shortcut</b>.</li>
        <li>In Voice Memos, Files or WhatsApp, tap <b>Share</b> on a recording and choose <b>Send to Pocket Library</b>.</li></ol>
      <div class="rowbtns"><button class="btn" id="iosSetup">Set up on this iPhone</button></div>
      <div id="iosOut"></div>
      <details class="manual"><summary>Build the Shortcut yourself instead</summary>${manual}</details>` : manual}
    <p class="help">Getting “connection lost”? If a proxy such as Pangolin, Authelia or Cloudflare Access asks you to sign in before Pocket Library, the Shortcut can't get past it. Let <code>/api/upload</code> through without that sign-in (Pocket Library checks the token itself).</p>
    <p class="help"><a href="https://github.com/mstras/pocket-sync#send-recordings-from-your-phone" target="_blank" rel="noopener">Step-by-step guide</a>, including Android without Chrome.</p>
    <p class="help">Upload tokens can only add recordings: they can't read your library. You can also upload from this page with the ${UPLOAD_ICON.replace("<svg", '<svg style="width:14px;height:14px;vertical-align:-2px"')} button, or drag audio files onto it.</p>
    <ul class="users">${mine.map(t => `<li><span class="av">${UPLOAD_ICON}</span><span class="nm"><b>${esc(t.name)} <span class="badge">…${esc(t.hint)}</span></b>
      <small>Created ${esc(ago(t.created_at))} · ${t.last_used ? "last used " + esc(ago(t.last_used)) : "never used"}</small></span>
      <span class="acts"><button class="btn danger" data-revoke="${t.id}">Revoke</button></span></li>`).join("")}</ul>
    <div class="inline"><input id="upName" placeholder="Token name, e.g. iPhone" value="iPhone"><button class="btn ghost" id="upMake">Create upload token</button></div>
    ${freshBox}`;
  PF.wireCopyFields(box);
  if (fresh) $("#freshTok")?.scrollIntoView({ block: "center", behavior: "smooth" });
  const ios = $("#iosSetup");
  if (ios) ios.onclick = async () => {
    ios.disabled = true;
    // Ask for the token and copy in the same tap: Safari only allows copying during a tap, so hand the
    // clipboard a promise that resolves once the server has made the token.
    const made = api("/api/tokens", jsonOpts("POST", { name: "iPhone", scope: "upload" })).then(r => r.upload_url_with_token);
    let copied = false;
    try {
      if (window.ClipboardItem && navigator.clipboard?.write)
        await navigator.clipboard.write([new ClipboardItem({ "text/plain": made.then(t => new Blob([t], { type: "text/plain" })) })]);
      else await navigator.clipboard.writeText(await made);
      copied = true;
    } catch {}
    let url; try { url = await made; } catch (err) { toast(err.message); ios.disabled = false; return; }
    $("#iosOut").innerHTML = `<div class="newsum" style="margin-top:12px"><b style="font-size:14px">${copied ? "Copied your Shortcut URL." : "Copy your Shortcut URL:"}</b>
      <div style="margin-top:8px">${PF.copyField(url)}</div>
      <p class="help" style="margin:10px 0 0">${copied ? "Opening the Shortcut… paste it into the box and tap <b>Add Shortcut</b>." : "Then open the Shortcut, paste it into the box and tap <b>Add Shortcut</b>."}</p>
      <div class="rowbtns"><a class="btn ghost" href="${esc(T.ios_shortcut_url)}">Open the Shortcut</a></div></div>`;
    PF.wireCopyFields($("#iosOut"));
    ios.disabled = false;
    if (copied && isIOS) setTimeout(() => { location.href = T.ios_shortcut_url; }, 700);
  };
  $("#upMake").onclick = async () => { const r = await api("/api/tokens", jsonOpts("POST", { name: $("#upName").value, scope: "upload" })); PF.renderShare(r.token); };
  box.querySelectorAll("[data-revoke]").forEach(b => b.onclick = async () => {
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
    await api(`/api/tokens/${b.dataset.revoke}`, { method: "DELETE" }); toast("Token revoked"); PF.renderShare(); });
};

/* ---------------- people & voices */
PF.renderPeople = async () => {
  const box = $("#peopleBody"); if (!box) return;
  const P = await api("/api/people");
  const v = P.voice;
  box.innerHTML = `
    <label class="switch" style="margin:6px 0 4px"><input type="checkbox" id="voiceOn" ${P.voice_on ? "checked" : ""} ${v.available ? "" : "disabled"}> Recognise people by voice in new recordings</label>
    ${v.available ? "" : `<p class="help" style="color:var(--accent)">${esc(v.reason)}</p>`}
    <div class="rowbtns" style="margin:10px 0 4px">${v.available ? `<button class="btn ghost" id="learnAll">Learn voices from speakers I've already named</button>` : ""}</div>
    ${P.people.length ? `<ul class="users people">${P.people.map(p => `<li data-pid="${p.id}"><span class="nm">
        <input class="pname" value="${esc(p.name)}" aria-label="Name">
        <input class="pnote" value="${esc(p.note || "")}" placeholder="How you know them, e.g. coworker, client at Acme" aria-label="Note">
        <small>${p.prints ? `Voice learned from ${p.prints} recording${p.prints === 1 ? "" : "s"} (${Math.round(p.seconds)} s)` : "No voice yet: name them in a recording with audio"}${p.last_heard ? " · last heard " + esc(ago(p.last_heard)) : ""}</small>
        <div class="inline" hidden data-mergebox="${p.id}"><select data-mtarget="${p.id}">${P.people.filter(o => o.id !== p.id).map(o => `<option value="${o.id}">${esc(o.name)}</option>`).join("")}</select><button class="btn" data-mgo="${p.id}">Merge</button></div></span>
        <span class="acts">${P.people.length > 1 ? `<button class="btn ghost" data-merge="${p.id}">Merge into…</button>` : ""}${p.prints ? `<button class="btn ghost" data-forget="${p.id}">Forget voice</button>` : ""}<button class="btn danger" data-del="${p.id}">Remove</button></span></li>`).join("")}</ul>`
      : `<p class="help">No people yet. Name a speaker in any recording and they'll appear here.</p>`}
    <div class="inline" style="margin-top:12px"><input id="newPerson" placeholder="Add a person by name"><input id="newNote" placeholder="How you know them (optional)"><button class="btn ghost" id="addPerson">Add</button></div>
    <p class="help small">Corrections teach it: if a voice match is wrong, type the right name on the recording. Matches need ${Math.round(P.threshold * 100)}% similarity and show their score; names you type yourself are never changed.</p>`;
  const vo = $("#voiceOn"); if (vo) vo.onchange = async () => { await api("/api/settings", jsonOpts("PUT", { voice_id: vo.checked })); toast(vo.checked ? "Voice recognition on" : "Voice recognition off"); };
  const la = $("#learnAll"); if (la) la.onclick = async () => { la.disabled = true; la.textContent = "Listening…";
    try { const r = await PF.job("/api/people/learn", undefined, msg => la.textContent = msg); toast(`Learned ${r.learned} voice${r.learned === 1 ? "" : "s"}`); PF.renderPeople(); }
    catch (err) { toast(err.message); la.disabled = false; } };
  box.querySelectorAll("li[data-pid]").forEach(li => {
    const pid = li.dataset.pid;
    const save = async (field, el) => { if (el.value === el.defaultValue) return;
      try { const r = await api(`/api/people/${pid}`, jsonOpts("PUT", { [field]: el.value })); toast(r.merged_into ? "Merged with the existing person" : "Saved"); if (r.merged_into || field === "name") PF.renderPeople(); else el.defaultValue = el.value; }
      catch (err) { toast(err.message); } };
    li.querySelector(".pname").onblur = e => save("name", e.target);
    li.querySelector(".pnote").onblur = e => save("note", e.target);
    li.querySelectorAll("input").forEach(i => i.onkeydown = e => { if (e.key === "Enter") i.blur(); });
  });
  box.querySelectorAll("[data-merge]").forEach(b => b.onclick = () => {
    const mbox = box.querySelector(`[data-mergebox="${b.dataset.merge}"]`); if (mbox) mbox.hidden = !mbox.hidden;
  });
  box.querySelectorAll("[data-mgo]").forEach(b => b.onclick = async () => {
    const sid = +b.dataset.mgo, tid = +box.querySelector(`[data-mtarget="${sid}"]`).value;
    b.disabled = true;
    try { const r = await api("/api/people/merge", jsonOpts("POST", { source_id: sid, target_id: tid }));
      toast(`Merged into ${r.target_name}`); PF.renderPeople(); loadList(); }
    catch (err) { toast(err.message); b.disabled = false; }
  });
  box.querySelectorAll("[data-forget]").forEach(b => b.onclick = async () => {
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
    await api(`/api/people/${b.dataset.forget}/voice`, { method: "DELETE" }); toast("Voice forgotten"); PF.renderPeople(); });
  box.querySelectorAll("[data-del]").forEach(b => b.onclick = async () => {
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
    await api(`/api/people/${b.dataset.del}`, { method: "DELETE" }); toast("Removed"); PF.renderPeople(); });
  $("#addPerson").onclick = async () => { const n = $("#newPerson").value.trim(); if (!n) return;
    await api("/api/people", jsonOpts("POST", { name: n, note: $("#newNote").value })); toast("Added"); PF.renderPeople(); };
};

/* ---------------- rename */
PF.wireTitle = (d) => {
  const h = $("#recTitle"), btn = $("#renameBtn"); if (!h || !btn) return;
  const start = () => {
    if (h.querySelector("input")) return;
    h.classList.add("editing");
    h.innerHTML = `<input class="titlein" maxlength="200" value="${esc(d.title)}" aria-label="Recording name">
      <div class="titlebar"><button class="btn" data-a="save">Save</button><button class="btn ghost" data-a="cancel">Cancel</button>
      ${PF.aiReady ? `<button class="mini" data-a="suggest" title="Write a title from what was said">✨ Suggest</button>` : ""}
      ${d.renamed ? `<button class="mini" data-a="reset" title="${esc(d.original_title)}">Use ${d.source === "upload" ? "the original" : "Pocket's"} name</button>` : ""}</div>`;
    const inp = h.querySelector("input"); inp.focus(); inp.select();
    let done = false, busy = false;
    const finish = async (title) => {
      if (done) return; done = true;
      if (title !== null && title.trim() !== d.title) {
        try { const r = await api(`/api/recordings/${enc(d.id)}/title`, jsonOpts("PUT", { title }));
          Object.assign(d, r); if (state.cur?.id === d.id) Object.assign(state.cur, r);
          toast(r.renamed ? "Renamed" : `Back to ${d.source === "upload" ? "the original" : "Pocket's"} name`); loadList(); }
        catch (err) { toast(err.message); }
      }
      h.classList.remove("editing");
      h.innerHTML = `<span class="t">${esc(d.title)}</span>`; h.appendChild(btn); btn.onclick = start; h.querySelector(".t").onclick = start;
      document.title = d.title + " · Pocket Library";
    };
    inp.onkeydown = e => { if (e.key === "Enter") { e.preventDefault(); finish(inp.value); } if (e.key === "Escape") finish(null); };
    h.querySelectorAll(".titlebar button").forEach(b => b.onmousedown = e => e.preventDefault());  // keep focus so blur doesn't fire first
    h.querySelector('[data-a="save"]').onclick = () => finish(inp.value);
    h.querySelector('[data-a="cancel"]').onclick = () => finish(null);
    const rs = h.querySelector('[data-a="reset"]'); if (rs) rs.onclick = () => finish("");
    const sg = h.querySelector('[data-a="suggest"]');
    if (sg) sg.onclick = async () => {
      sg.disabled = true; const was = sg.textContent; sg.textContent = "Writing…"; busy = true;
      try { const r = await api(`/api/recordings/${enc(d.id)}/title/suggest`, jsonOpts("POST", {}));
        inp.value = r.title; inp.focus(); inp.select(); }
      catch (err) { toast(err.message); inp.focus(); }
      busy = false; sg.disabled = false; sg.textContent = was;
    };
    inp.onblur = () => setTimeout(() => { if (!done && !busy && document.activeElement !== inp) finish(inp.value); }, 120);
  };
  btn.onclick = start; h.querySelector(".t").onclick = start;
};

/* ---------------- share links */
const PART_LABEL = { summary: "Summary", actions: "Action items", transcript: "Transcript", audio: "Audio" };
const expText = l => l.expired ? "Expired" : l.expires_at ? `Until ${new Date(l.expires_at).toLocaleDateString(undefined, { month: "short", day: "numeric" })}` : "No expiry";
const linkRow = (l, withTitle) => `<li data-sid="${l.id}"><span class="nm"><b>${withTitle ? esc(l.title) : esc(l.parts.map(p => PART_LABEL[p]).join(" · "))}</b>
    <small>${withTitle ? esc(l.parts.map(p => PART_LABEL[p]).join(" · ")) + " · " : ""}${esc(expText(l))} · ${l.views} view${l.views === 1 ? "" : "s"}${l.last_viewed ? ", last " + esc(ago(l.last_viewed)) : ""}</small></span>
    <span class="acts">${l.active ? `<button class="btn ghost" data-copy="${esc(l.url)}">Copy</button>` : ""}<button class="btn danger" data-off="${l.id}">${l.active ? "Turn off" : "Remove"}</button></span></li>`;
function wireLinkRows(root, after) {
  root.querySelectorAll("[data-copy]").forEach(b => b.onclick = async () => { try { await navigator.clipboard.writeText(b.dataset.copy); toast("Link copied"); } catch { prompt("Copy this link:", b.dataset.copy); } });
  root.querySelectorAll("[data-off]").forEach(b => b.onclick = async () => {
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
    await api(`/api/shares/${b.dataset.off}`, { method: "DELETE" }); toast("Link turned off"); after(); });
}
PF.shareDialog = async (d) => {
  document.getElementById("shareDlg")?.remove();
  const wrap = document.createElement("div"); wrap.id = "shareDlg"; wrap.className = "pmodal";
  wrap.innerHTML = `<div class="pmodal-card" role="dialog" aria-modal="true" aria-label="Share"><div class="pmodal-h"><h3>Share “${esc(d.title)}”</h3><button class="x" aria-label="Close">×</button></div><div class="pmodal-b">${working("Loading…")}</div></div>`;
  document.body.appendChild(wrap);
  const close = () => wrap.remove();
  wrap.onclick = e => { if (e.target === wrap) close(); }; wrap.querySelector(".x").onclick = close;
  const body = wrap.querySelector(".pmodal-b");
  const draw = async (fresh) => {
    const S = await api(`/api/recordings/${enc(d.id)}/shares`);
    const can = { summary: S.summaries.length > 0, actions: true, transcript: S.has_transcript, audio: S.has_audio };
    const def = { summary: can.summary, actions: true, transcript: !can.summary && can.transcript, audio: false };
    body.innerHTML = `
      ${fresh ? `<div class="newlink"><b>Link ready</b><span>Anyone with this link can open it, no sign-in needed.</span>
        <div class="copy"><code>${esc(fresh.url)}</code><button data-copy="${esc(fresh.url)}">Copy</button></div>
        ${navigator.share ? `<div class="rowbtns"><button class="btn" id="natShare">Share…</button></div>` : ""}</div>` : ""}
      <p class="help" style="margin-top:0">Make a link to a read-only page for this recording. Anyone with the link can open it without signing in.</p>
      <div class="parts">${Object.keys(PART_LABEL).map(p => `<label class="chk${can[p] ? "" : " off"}"><input type="checkbox" value="${p}" ${can[p] && def[p] ? "checked" : ""} ${can[p] ? "" : "disabled"}>
        <span>${PART_LABEL[p]}${can[p] ? "" : ` <small>(${p === "audio" ? "no audio" : p === "summary" ? "no summary yet" : "no transcript yet"})</small>`}</span></label>`).join("")}</div>
      ${S.summaries.length > 1 ? `<label class="field"><span>Which summary</span><select id="shSum">${S.summaries.map(s => `<option value="${esc(s.key)}">${esc(s.name)}</option>`).join("")}</select></label>` : ""}
      <div class="field"><span>Link works for</span><div class="segctl" id="shExp">${[["1", "1 day"], ["7", "7 days"], ["30", "30 days"], ["never", "No expiry"]].map(([v, l]) => `<button data-v="${v}" aria-pressed="${v === "7"}">${l}</button>`).join("")}</div></div>
      <div class="rowbtns"><button class="btn" id="shMake">Create link</button></div>
      <p class="help small">The page shows the recording as it is now, so later changes (speaker names, a new summary) show up too. Turn a link off any time.${S.public_url_set ? "" : " Links use the address you're on now; an admin can set the public address in Settings → Server."} Behind Pangolin or another sign-in proxy? Let <code>/s/</code> through without sign-in.</p>
      ${S.links.length ? `<h4 class="lh">Links for this recording</h4><ul class="users links">${S.links.map(l => linkRow(l, false)).join("")}</ul>` : ""}`;
    let exp = "7";
    body.querySelectorAll("#shExp button").forEach(b => b.onclick = () => { exp = b.dataset.v; body.querySelectorAll("#shExp button").forEach(x => x.setAttribute("aria-pressed", x === b)); });
    $("#shMake").onclick = async () => {
      const parts = [...body.querySelectorAll(".parts input:checked")].map(i => i.value);
      if (!parts.length) return toast("Choose at least one thing to share");
      try { const r = await api(`/api/recordings/${enc(d.id)}/shares`, jsonOpts("POST", { parts, expires: exp, summary_key: $("#shSum")?.value }));
        try { await navigator.clipboard.writeText(r.url); toast("Link created and copied"); } catch { toast("Link created"); }
        draw(r); } catch (err) { toast(err.message); } };
    const ns = $("#natShare"); if (ns) ns.onclick = () => navigator.share({ title: d.title, url: fresh.url }).catch(() => {});
    wireLinkRows(body, () => draw());
  };
  draw();
};
PF.renderLinks = async () => {
  const box = $("#linksBody"); if (!box) return;
  const L = await api("/api/shares");
  box.innerHTML = L.links.length ? `<ul class="users links">${L.links.map(l => linkRow(l, true)).join("")}</ul>`
    : `<p class="help">No shared links yet. Use <b>Share</b> on a recording to make one.</p>`;
  wireLinkRows(box, PF.renderLinks);
};

/* ---------------- archive + swipe */
PF.archive = async (ids, on, title) => {
  try {
    await api("/api/recordings/archive", jsonOpts("POST", { ids, archived: on }));
    const what = title && ids.length === 1 ? `“${title}”` : `${ids.length} recording${ids.length > 1 ? "s" : ""}`;
    PF.actionToast(on ? `Archived ${what}` : `Moved ${what} to the library`, "Undo", async () => {
      await api("/api/recordings/archive", jsonOpts("POST", { ids, archived: !on })); await loadList();
      if (ids.length === 1 && !PF.phone()) openRec(ids[0], false); });
    if (state.cur && ids.includes(state.cur.id) && !state.q) await PF.afterDelete(ids);
    else { await loadList(); if (state.cur && ids.includes(state.cur.id)) openRec(state.cur.id, false, true); }
  } catch (err) { toast(err.message); }
};
PF.deleteOne = async (id, title) => {
  try { await api(`/api/recordings/${enc(id)}`, { method: "DELETE" });
    PF.actionToast(`Deleted “${title}”`, "Undo", () => PF.restore([id])); await PF.afterDelete([id]); }
  catch (err) { toast(err.message); loadList(); }
};
PF.archivedHead = () => state.archivedView ? `<div class="archhead"><button class="back" id="archBack">‹ Library</button><b>Archived</b>
  <span>Archived recordings stay searchable and keep their summaries.</span></div>` : "";
PF.listFoot = () => (!state.archivedView && state.archivedCount ? `<button class="trashlink" id="archLink">${I.archive}Archived · ${state.archivedCount}</button>` : "")
  + (state.trash && !state.archivedView ? `<button class="trashlink" id="trashLink">${I.trash}Trash · ${state.trash}</button>` : "");
PF.setArchivedView = async (on) => {
  state.archivedView = on; PF.toggleSelect?.(false); $("#list").scrollTop = 0; await loadList();
};
PF.wireListFoot = () => {
  const tl = $("#trashLink"); if (tl) tl.onclick = e => { e.stopPropagation(); PF.show("trash", true); };
  const al = $("#archLink"); if (al) al.onclick = e => { e.stopPropagation(); PF.setArchivedView(true); };
  const ab = $("#archBack"); if (ab) ab.onclick = e => { e.stopPropagation(); PF.setArchivedView(false); };
};
// Swipe a recording left or right on a touch screen, like Gmail. Which way does what is set in
// Settings → Account (default: right = archive, left = delete).
PF.swipeCfg = { left: "delete", right: "archive" };
PF.settings?.().then?.(s => { if (s) PF.swipeCfg = { left: s.swipe_left || "delete", right: s.swipe_right || "archive" }; }).catch?.(() => {});
(() => {
  const L = document.getElementById("list"); if (!L) return;
  const LABEL = { archive: "Archive", unarchive: "Move to library", delete: "Delete" };
  let s = null;
  const actionFor = dx => { let a = dx > 0 ? PF.swipeCfg.right : PF.swipeCfg.left;
    if (a === "archive" && state.archivedView) a = "unarchive"; return a === "none" ? null : a; };
  const reset = (it, bg) => { it.style.transition = "transform .2s ease"; it.style.transform = "";
    setTimeout(() => { it.classList.remove("swiping"); it.style.transition = ""; bg?.remove(); }, 210); };
  L.addEventListener("touchstart", e => {
    if (state.selecting || e.touches.length > 1) return;
    const it = e.target.closest(".item"); if (!it) return;
    s = { it, x: e.touches[0].clientX, y: e.touches[0].clientY, t: Date.now(), dx: 0, mode: null, bg: null };
  }, { passive: true });
  L.addEventListener("touchmove", e => {
    if (!s) return;
    const t = e.touches[0], dx = t.clientX - s.x, dy = t.clientY - s.y;
    if (!s.mode) {
      if (Math.abs(dx) < 10 && Math.abs(dy) < 10) return;
      s.mode = Math.abs(dx) > Math.abs(dy) * 1.4 ? "h" : "v";
      if (s.mode === "h") {
        s.bg = document.createElement("div"); s.bg.className = "swipebg";
        s.bg.style.top = s.it.offsetTop + "px"; s.bg.style.height = s.it.offsetHeight + "px";
        L.insertBefore(s.bg, s.it); s.it.classList.add("swiping");
      }
    }
    if (s.mode !== "h") return;
    e.preventDefault();
    const a = actionFor(dx), w = s.it.offsetWidth;
    s.dx = a ? dx : dx * 0.15;  // resist when that direction does nothing
    s.it.style.transform = `translateX(${s.dx}px)`;
    const past = Math.abs(s.dx) > w * 0.35;
    s.bg.className = `swipebg ${a || "none"} ${dx > 0 ? "right" : "left"}${past ? " past" : ""}`;
    const icon = { archive: I.archive, unarchive: I.unarchive, delete: I.trash }[a] || "";
    s.bg.innerHTML = a ? `<span>${icon}${LABEL[a]}</span>` : "";
  }, { passive: false });
  const end = () => {
    if (!s) return; const { it, bg, dx, mode, t } = s; s = null;
    if (mode !== "h") return;
    PF.justSwiped = Date.now();
    const a = actionFor(dx), w = it.offsetWidth, fast = Math.abs(dx) > 60 && Math.abs(dx) / (Date.now() - t) > 0.6;
    if (!a || !(Math.abs(dx) > w * 0.35 || fast)) return reset(it, bg);
    navigator.vibrate?.(10);
    it.style.transition = "transform .18s ease-out"; it.style.transform = `translateX(${dx > 0 ? w : -w}px)`;
    setTimeout(() => { const h = it.offsetHeight;
      for (const el of [it, bg]) { el.style.height = h + "px"; el.style.overflow = "hidden"; el.style.transition = "height .18s ease, margin .18s ease, padding .18s ease"; }
      requestAnimationFrame(() => { for (const el of [it, bg]) { el.style.height = "0px"; el.style.paddingTop = el.style.paddingBottom = "0px"; el.style.marginTop = el.style.marginBottom = "0px"; } });
    }, 170);
    const id = it.dataset.id, title = state.list.find(r => r.id === id)?.title || "recording";
    setTimeout(() => { a === "delete" ? PF.deleteOne(id, title) : PF.archive([id], a === "archive", title); }, 380);
  };
  L.addEventListener("touchend", end); L.addEventListener("touchcancel", () => { if (s?.mode === "h") reset(s.it, s.bg); s = null; });
})();

/* ---------------- Trash */
PF.trashView = async () => {
  const T = await api("/api/trash");
  const row = (r, forever) => `<li data-id="${esc(r.rec_id)}"><span class="nm"><b>${esc(r.title)}</b>
      <small>${esc((r.recording_at || "").slice(0, 10))} · ${esc(dur(r.duration))} · deleted ${esc(ago(r.deleted_at))}${forever ? "" : ` · removed for good in ${r.days_left} day${r.days_left === 1 ? "" : "s"}`}</small></span>
      <span class="acts">${forever ? (r.rec_id.startsWith("upl_") ? "" : `<button class="btn ghost" data-a="resync">Sync again from Pocket</button>`)
        : `<button class="btn ghost" data-a="restore">Restore</button><button class="btn danger" data-a="purge">Delete forever</button>`}</span></li>`;
  $("#main").innerHTML = `<div class="view"><div class="vhead">${backBtn}<h2>Trash</h2>
      ${T.trash.length ? `<button class="btn danger" id="emptyTrash">Empty Trash</button>` : ""}
      <div class="sub">Deleted recordings stay here for ${T.trash_days} days, then are removed from this server for good. Deleting here never deletes anything in your Pocket account.</div></div>
    <div class="vbody"><div class="vinner">
      ${T.trash.length ? `<ul class="users">${T.trash.map(r => row(r, false)).join("")}</ul>` : `<div class="note">Trash is empty.</div>`}
      ${T.deleted_forever.length ? `<h4 style="font:600 12px var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--ink-3);margin:30px 0 4px">Deleted for good</h4>
        <p class="help" style="color:var(--ink-3);font-size:13.5px;margin:0 0 6px">These won't be downloaded from Pocket again unless you ask.</p>
        <ul class="users">${T.deleted_forever.map(r => row(r, true)).join("")}</ul>` : ""}
    </div></div></div>`;
  wireBack($("#main"));
  const empty = $("#emptyTrash"); if (empty) empty.onclick = async () => {
    if (empty.dataset.sure !== "1") { empty.dataset.sure = "1"; empty.textContent = `Delete ${T.trash.length} for good?`; return; }
    await api("/api/trash", { method: "DELETE" }); toast("Trash emptied"); await loadList(); PF.trashView(); };
  $("#main").querySelectorAll("li[data-id] button[data-a]").forEach(b => b.onclick = async () => {
    const id = b.closest("li").dataset.id;
    try {
      if (b.dataset.a === "restore") { await PF.restore([id]); PF.view === "trash" && PF.trashView(); return; }
      if (b.dataset.a === "purge") { if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
        await api(`/api/trash/${enc(id)}`, { method: "DELETE" }); toast("Deleted for good"); }
      if (b.dataset.a === "resync") { await api(`/api/trash/${enc(id)}/resync`, { method: "POST" }); toast("It'll be downloaded from Pocket again shortly"); setTimeout(loadList, 5000); }
      await loadList(); PF.trashView();
    } catch (err) { toast(err.message); } });
};

/* ---------------- bulk select + export */
PF.selected = new Set();
PF.toggleSelect = (on) => {
  state.selecting = on; PF.selected.clear(); document.querySelector(".side").classList.toggle("selecting", on); renderList(); PF.drawBulk();
};
PF.drawBulk = () => {
  const b = $("#bulkbar"); if (!state.selecting) { b.innerHTML = ""; return; }
  const n = PF.selected.size;
  b.innerHTML = `<span class="n">${n ? n + " selected" : "Select recordings"}</span><button class="mini" id="bkAll">${n === state.list.length ? "None" : "All"}</button>
    <span class="menuwrap"><button class="btn" id="bkEx" ${n ? "" : "disabled"}>Export</button></span>
    <button class="btn ghost" id="bkArc" ${n ? "" : "disabled"}>${state.archivedView ? "Move to library" : "Archive"}</button>
    <button class="btn danger" id="bkDel" ${n ? "" : "disabled"}>Delete</button><button class="mini" id="bkX">Cancel</button>`;
  $("#bkArc").onclick = async () => { const ids = [...PF.selected]; PF.toggleSelect(false); await PF.archive(ids, !state.archivedView); };
  $("#bkDel").onclick = async e => { const b = e.currentTarget;
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = `Delete ${n}?`; return; }
    const ids = [...PF.selected];
    try { await api("/api/recordings/delete", jsonOpts("POST", { ids }));
      PF.toggleSelect(false); PF.actionToast(`Deleted ${ids.length} recording${ids.length > 1 ? "s" : ""}`, "Undo", () => PF.restore(ids)); await PF.afterDelete(ids); }
    catch (err) { toast(err.message); } };
  $("#bkX").onclick = () => PF.toggleSelect(false);
  $("#bkAll").onclick = () => { if (PF.selected.size === state.list.length) PF.selected.clear(); else state.list.forEach(r => PF.selected.add(r.id)); renderList(); PF.drawBulk(); };
  $("#bkEx").onclick = e => menu(e.currentTarget, `<label><input type="checkbox" value="md" checked> Markdown</label><label><input type="checkbox" value="pdf"> PDF</label>
      <label><input type="checkbox" value="docx"> Word</label><label><input type="checkbox" value="txt"> Text</label><label><input type="checkbox" value="srt"> Subtitles</label>
      <hr><label><input type="checkbox" id="bkAudio"> Include audio</label><button data-v="go"><b>Download ZIP</b></button>`, async (v, btn, m) => {
    const formats = [...m.querySelectorAll("input[value]:checked")].map(i => i.value);
    const audioOn = m.querySelector("#bkAudio").checked; const ids = [...PF.selected];
    toast(`Preparing ${ids.length} recording${ids.length > 1 ? "s" : ""}…`);
    try { const r = await PF.job("/api/export", { ids, formats, audio: audioOn }, p => toast(p)); location.href = `/api/exports/${r.file}`; toast("Download starting"); PF.toggleSelect(false); }
    catch (err) { toast(err.message); } });
  // keep the menu open while ticking boxes
  document.querySelectorAll(".menu label").forEach(l => l.onclick = e => e.stopPropagation());
};

/* ---------------- Settings layout: grouped pages, version and updates */
const SET_GROUPS = [
  { head: "You" },
  { id: "account", label: "Account", icon: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>' },
  { id: "summaries", label: "Summaries", icon: '<path d="M5 4h14v16H5zM9 9h6M9 13h6M9 17h3"/>' },
  { id: "email", label: "Email & highlights", icon: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>' },
  { id: "apps", label: "Task & notes apps", icon: '<path d="M9 11l3 3 8-8"/><path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9"/>' },
  { id: "automations", label: "Webhooks, Vault & Calendar", icon: '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>' },
  { id: "phone", label: "Share from your phone", icon: '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M11 18h2"/>' },
  { id: "people", label: "People & voices", icon: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c1-3.5 3.5-5 6.5-5s5.5 1.5 6.5 5"/><path d="M17 7.5c1.2 1 1.2 3 0 4M19.5 5.5c2.4 2.2 2.4 5.8 0 8"/>' },
  { id: "links", label: "Shared links", icon: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>' },
  { id: "claude", label: "AI connectors (Claude & ChatGPT)", icon: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8"/>' },
  { head: "Admin", admin: true },
  { id: "users", label: "Users", admin: true, icon: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c1-3.5 3.5-5 6.5-5s5.5 1.5 6.5 5M16 4.5a3.5 3.5 0 0 1 0 7M18 15c2 .6 3.3 2.2 3.8 5"/>' },
  { id: "ai", label: "AI", admin: true, icon: '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>' },
  { id: "server", label: "Server", admin: true, icon: '<rect x="3" y="4" width="18" height="7" rx="1.5"/><rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M7 7.5h.01M7 16.5h.01"/>' },
  { id: "google", label: "Google", admin: true, icon: '<path d="M20.5 12.2c0-.6-.1-1.2-.2-1.7H12v3.3h4.8a4.1 4.1 0 0 1-1.8 2.7v2.2h2.9c1.7-1.6 2.6-3.9 2.6-6.5z"/><path d="M12 21c2.4 0 4.5-.8 5.9-2.2L15 16.5c-.8.5-1.8.9-3 .9-2.3 0-4.3-1.6-5-3.7H4v2.3A9 9 0 0 0 12 21zM7 13.7a5.4 5.4 0 0 1 0-3.4V8H4a9 9 0 0 0 0 8z"/>' },
  { head: "" },
  { id: "about", label: "About", icon: '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5h.01"/>' },
];
PF.setGroup = null;
PF.settingsFrame = (html) => {
  const admin = !!ME?.is_admin, groups = SET_GROUPS.filter(g => admin || !g.admin);
  const g0 = PF.setGroup || (PF.phone() ? null : "account");
  return `<div class="setwrap${g0 ? "" : " at-menu"}" id="setWrap">
    <nav class="setnav" aria-label="Settings sections">
      ${groups.map(g => g.head !== undefined ? (g.head ? `<div class="sethead">${esc(g.head)}</div>` : `<div class="setgap"></div>`)
        : `<button class="setlink" data-g="${g.id}" aria-current="${g.id === g0}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${g.icon}</svg><span>${esc(g.label)}</span>${g.id === "about" ? `<i class="updot" id="navUpdot" hidden></i>` : ""}</button>`).join("")}
      <div class="setver" id="setVer">Pocket Library ${esc(ME?.version || "")}</div>
    </nav>
    <div class="setpane" id="setPane" data-show="${g0 || ""}">
      <div class="setpane-h"><button class="back" id="setBack">‹ Settings</button><h2 id="setPaneTitle">${esc(groups.find(g => g.id === g0)?.label || "")}</h2></div>
      ${html}
    </div></div>`;
};
PF.showSetGroup = (g) => {
  PF.setGroup = g;
  const wrap = $("#setWrap"), pane = $("#setPane"); if (!wrap) return;
  wrap.classList.toggle("at-menu", !g); pane.dataset.show = g || "";
  wrap.querySelectorAll(".setlink").forEach(b => b.setAttribute("aria-current", b.dataset.g === g));
  $("#setPaneTitle").textContent = SET_GROUPS.find(x => x.id === g)?.label || "";
  $("#setBody").scrollTop = 0;
  if (g === "about") PF.renderAbout(false);
  if (g === "links") PF.renderLinks();
  if (g === "people") PF.renderPeople();
  if (g === "automations") PF.renderAutomations();
};
PF.wireSettingsFrame = () => {
  document.querySelectorAll("#setWrap .setlink").forEach(b => b.onclick = () => PF.showSetGroup(b.dataset.g));
  $("#setBack").onclick = () => PF.showSetGroup(null);
  PF.checkVersion(false);
};
/* version + update check */
PF.version = null;
PF.checkVersion = async (force) => {
  try { PF.version = await api("/api/version" + (force ? "?check=true" : "")); } catch { return null; }
  const v = PF.version, up = v.update_available;
  document.getElementById("meBtn")?.classList.toggle("has-update", up);
  const dot = $("#navUpdot"); if (dot) dot.hidden = !up;
  const sv = $("#setVer");
  if (sv) sv.innerHTML = `Pocket Library ${esc(v.current)}${up ? ` · <a href="#" id="setVerUp">${esc(v.latest)} available</a>` : ""}`;
  const l = $("#setVerUp"); if (l) l.onclick = e => { e.preventDefault(); PF.showSetGroup("about"); };
  if (PF.setGroup === "about") PF.renderAbout(false, true);
  return v;
};
PF.renderAbout = async (force, have) => {
  const box = $("#aboutBody"); if (!box) return;
  if (force) box.innerHTML = working("Checking GitHub…");
  const v = (have && PF.version) || await PF.checkVersion(force) || PF.version;
  if (!v) { box.innerHTML = `<p class="help">Version ${esc(ME?.version || "")}</p>`; return; }
  const admin = !!ME?.is_admin;
  const state = !v.enabled ? `Update checks are off (<code>UPDATE_CHECK=false</code>).`
    : v.error ? `Couldn't check for updates: ${esc(v.error)}.`
    : v.update_available ? "" : admin ? `You're up to date.` : "";
  box.innerHTML = `
    <div class="verrow"><div class="vernum">${esc(v.current)}</div><div><b>Pocket Library</b><span>Installed version</span></div></div>
    ${v.update_available ? `<div class="upcard">
        <div class="uphead"><i class="updot"></i><b>Version ${esc(v.latest)} is available</b>${v.published_at ? `<span>released ${esc(ago(v.published_at))}</span>` : ""}</div>
        ${v.notes ? `<div class="upnotes md">${PF.md(v.notes).replace(/`([^`<]+)`/g, "<code>$1</code>")}</div>` : ""}
        <p class="help" style="margin:12px 0 6px">To update, change the image in your compose file to <code>ghcr.io/mstras/pocket-sync:${esc(v.latest)}</code> (or use <code>:latest</code>), then pull and redeploy. Your recordings and settings are kept.</p>
        <div class="rowbtns"><a class="btn" href="${esc(v.url)}" target="_blank" rel="noopener" style="text-decoration:none">Release notes on GitHub</a></div></div>` : ""}
    ${state ? `<p class="help" style="margin-top:14px">${state}${admin && v.checked_at ? ` Last checked ${esc(ago(new Date(v.checked_at * 1000).toISOString()))}.` : ""}</p>` : ""}
    <div class="rowbtns" style="margin-top:10px">${admin && v.enabled ? `<button class="btn ghost" id="verCheck">Check now</button>` : ""}
      <a class="btn ghost" href="https://github.com/mstras/pocket-sync" target="_blank" rel="noopener" style="text-decoration:none">GitHub</a>
      <a class="btn ghost" href="https://github.com/mstras/pocket-sync/blob/main/CHANGELOG.md" target="_blank" rel="noopener" style="text-decoration:none">Changelog</a></div>`;
  const b = $("#verCheck"); if (b) b.onclick = () => PF.renderAbout(true);
};

/* ---------------- Settings sections */
const sw = (id, on, label) => `<label class="switch" style="margin:8px 0"><input type="checkbox" id="${id}"${on ? " checked" : ""}> ${label}</label>`;
PF.renderSettings = async (me) => {
  const box = $("#pfUser"); if (!box) return;
  const [S, T, P] = await Promise.all([PF.settings(true), PF.templates(true), PF.integs(true)]);
  const anyAI = Object.values(S.ai).some(Boolean);
  const tzs = (Intl.supportedValuesOf ? Intl.supportedValuesOf("timeZone") : [S.timezone]);
  const swOpt = (v) => ["archive", "delete", "none"].map(o => `<option value="${o}" ${v === o ? "selected" : ""}>${{ archive: "Archive", delete: "Delete (to Trash)", none: "Nothing" }[o]}</option>`).join("");
  box.innerHTML = `
  <section class="sec" data-g="account"><h4>Swipe actions</h4>
    <p class="help">On a phone or tablet, swipe a recording in the list to archive or delete it, like Gmail. Every swipe can be undone.</p>
    <div class="grid2"><label class="field"><span>Swipe right</span><select id="swR">${swOpt(S.swipe_right)}</select></label>
      <label class="field"><span>Swipe left</span><select id="swL">${swOpt(S.swipe_left)}</select></label></div></section>
  <section class="sec" data-g="summaries"><h4>Summaries &amp; automation</h4>
    <p class="help">These run on recordings you make after turning them on, never on your whole history.${anyAI ? "" : " An admin needs to set up AI first."}</p>
    ${sw("sAutoSpk", S.auto_speakers, "Name speakers automatically")}<br>
    <label class="field"><span>Write this summary for every new recording</span><select id="sAutoTpl">${templateSelect(T, S.auto_template, "Don't write one (use Pocket's)")}</select></label>
    ${S.gemini_transcription ? sw("sAutoGem", S.auto_gemini, "Make a Gemini transcript for every new recording") : ""}
    <label class="field"><span>Name uploaded recordings</span><select id="sUpTitles">${[
      ["auto", "Write a title, like Pocket"],
      ["generic", "Only for made-up file names"],
      ["file", "Keep the file name"]].map(([v, l]) => `<option value="${v}"${(S.upload_titles || "auto") === v ? " selected" : ""}>${l}</option>`).join("")}</select></label>
    <p class="help" style="margin-top:-4px">Titles are written from what was said, in a few words, the way Pocket does. "Made-up" names are ones like “New Recording 14” or Voice Memos' place-and-time names. A title you type when uploading is always kept, and the file name stays searchable.</p>
    <div class="rowbtns"><button class="btn ghost" id="sSave1">Save</button>${anyAI ? `<button class="btn ghost" id="sRetitle">Write titles for earlier uploads</button>` : ""}</div>
    <div id="sRetitleOut"></div></section>
  <section class="sec" data-g="email"><h4>Email &amp; Daily Highlights</h4>
    ${S.smtp_configured ? "" : `<p class="help">An admin needs to add an email server before anything can be emailed.</p>`}
    <label class="field"><span>Your email address</span><input type="text" id="sEmail" value="${esc(S.email)}" placeholder="you@example.com" autocomplete="email"></label>
    ${sw("sMailSum", S.email_summaries, "Email me a summary of each new recording")}
    <label class="field"><span>Summary to email</span><select id="sMailTpl">${templateSelect(T, S.email_template, "Same as above, or Pocket's")}</select></label>
    ${sw("sHl", S.highlights_enabled, "Write Daily Highlights every day")} ${sw("sHlMail", S.highlights_email, "Email them to me")}
    <div class="grid2"><label class="field"><span>At</span><select id="sHlHour">${Array.from({ length: 24 }, (_, h) => `<option value="${h}"${h == S.highlights_hour ? " selected" : ""}>${String(h).padStart(2, "0")}:00</option>`).join("")}</select></label>
    <label class="field"><span>Time zone</span><select id="sTz">${tzs.map(z => `<option${z === S.timezone ? " selected" : ""}>${esc(z)}</option>`).join("")}</select></label></div>
    <div class="err-line" id="sErr2"></div>
    <div class="rowbtns"><button class="btn ghost" id="sSave2">Save</button>${S.smtp_configured ? `<button class="mini" id="sTest">Send a test email</button>` : ""}</div></section>
  <section class="sec" data-g="apps"><h4>Task &amp; notes apps</h4>
    <p class="help">Send action items to your task app, or a summary page to your notes app. Turn on “Send automatically” to do it for every new recording.</p>
    <div id="integList">${P.map(p => integCard(p)).join("")}</div></section>
  <section class="sec" data-g="automations"><h4>Obsidian / Markdown Vault</h4>
    <p class="help">Automatically export each recording as a YAML-frontmatter Markdown note (summary, action items, notes, transcript) to a mounted vault folder.${S.vault_available ? "" : " An admin needs to set <code>OBSIDIAN_DIR</code> in .env or Settings → Server first."}</p>
    ${S.vault_available ? `${sw("sVault", S.vault_sync, "Export new recordings and summaries to the vault automatically")}
    <div class="rowbtns"><button class="btn ghost" id="vaultAll">Export entire library to vault now</button></div><div id="vaultWork"></div>` : ""}</section>
  <section class="sec" data-g="automations"><h4>Outgoing webhooks</h4>
    <p class="help">POST recording summaries and Daily Highlights to n8n, Home Assistant, Slack/Discord bridges, or ntfy.</p>
    <div id="whBody">${working("Loading…")}</div></section>
  <section class="sec" data-g="automations"><h4>Calendar matching (.ics)</h4>
    <p class="help">Add a read-only iCalendar (.ics) URL (Google Calendar secret iCal address, iCloud, Fastmail, Nextcloud). Matching events help auto-title generic recordings and give speaker hints from attendees.</p>
    <div id="calBody">${working("Loading…")}</div></section>
  <section class="sec" data-g="claude" id="claudeSec"><h4>AI connectors (Claude &amp; ChatGPT)</h4>
    <p class="help">Connect <b>Claude</b> or <b>ChatGPT</b> to search your recordings, notes, people and open action items. Connections get <b>read-only</b> access to <b>your</b> library only via OAuth 2.1, and you approve once.</p>
    <div id="claudeBody">${working("Loading…")}</div></section>
  <section class="sec" data-g="people"><h4>People &amp; voices</h4>
    <p class="help">When you name a speaker, Pocket Library remembers the person and learns their voice. New recordings are checked against the voices you know, and the AI is given this list as hints, so people get named even when nobody says their name. Voiceprints are made and kept on this server only.</p>
    <div id="peopleBody">${working("Loading…")}</div></section>
  <section class="sec" data-g="links"><h4>Shared links</h4>
    <p class="help">Links you've made with <b>Share</b> on a recording. Anyone with a link can open that recording's page until it expires or you turn it off.</p>
    <div id="linksBody">${working("Loading…")}</div></section>
  <section class="sec" data-g="phone" id="shareSec"><h4>Share from your phone</h4>
    <p class="help">Send audio from any app on your phone (voice memos, WhatsApp voice notes, other recorders) to Pocket Library. It's transcribed with Gemini automatically and then treated like any other recording. Uploads stay on this server; they aren't added to your Pocket account.</p>
    <div id="shareBody">${working("Loading…")}</div></section>
  <section class="sec" data-g="summaries"><h4>My summary templates</h4>
    <p class="help">${T.filter(t => t.builtin).length} built-in templates, plus your own. Describe the sections you want; the AI only uses what's in the recording.</p>
    <div id="tplList">${T.filter(t => !t.builtin).map(t => `<div class="tpl" data-id="${t.id}"><b>${esc(t.name)}</b><small>${esc(t.category)}</small><button class="mini" data-a="edit">Edit</button><button class="mini" data-a="del">Delete</button></div>`).join("") || `<p class="help" style="color:var(--ink-3)">None yet.</p>`}</div>
    <div class="newsum" style="margin-top:12px"><label class="field"><span>Start from a built-in (optional)</span><select id="tFrom">${templateSelect(T.filter(t => t.builtin), "", "Blank")}</select></label>
      <div class="grid2"><label class="field"><span>Name</span><input type="text" id="tName"></label><label class="field"><span>Category</span><input type="text" id="tCat" value="My templates"></label></div>
      <label class="field"><span>Instructions</span><textarea id="tInstr" placeholder="## Attendees, ## Decisions, ## Action items as a checklist…"></textarea></label>
      <input type="hidden" id="tId"><div class="err-line" id="tErr"></div><div class="rowbtns"><button class="btn ghost" id="tSave">Save template</button></div></div></section>`;
  const val = id => $("#" + id), saveS = async (body, ok) => { try { await api("/api/settings", jsonOpts("PUT", body)); toast(ok || "Saved"); await PF.settings(true); } catch (err) { toast(err.message); } };
  for (const [id, k] of [["swR", "swipe_right"], ["swL", "swipe_left"]]) $("#" + id).onchange = async e => {
    await saveS({ [k]: e.target.value }, "Swipe action saved"); PF.swipeCfg[k === "swipe_right" ? "right" : "left"] = e.target.value; };
  val("sSave1").onclick = () => saveS({ auto_speakers: val("sAutoSpk").checked, auto_template: val("sAutoTpl").value, upload_titles: val("sUpTitles").value, ...(val("sAutoGem") ? { auto_gemini: val("sAutoGem").checked } : {}) });
  if (val("sRetitle")) val("sRetitle").onclick = async () => {
    const b = val("sRetitle"), out = val("sRetitleOut");
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again to rename them";
      out.innerHTML = `<p class="help">Uploads still named after their file get a title written from what was said. Names you typed or changed are left alone.</p>`; return; }
    b.disabled = true;
    try { const r = await PF.job("/api/uploads/retitle", {}, p => out.innerHTML = working(p));
      out.innerHTML = `<p class="help">${r.renamed ? `Renamed ${r.renamed} upload${r.renamed === 1 ? "" : "s"}.` : "Nothing to rename: every upload already has a title."}</p>`; loadList(); }
    catch (err) { out.innerHTML = `<p class="help">${esc(err.message)}</p>`; }
    b.disabled = false; b.dataset.sure = ""; b.textContent = "Write titles for earlier uploads";
  };
  val("sSave2").onclick = () => saveS({ email: val("sEmail").value.trim(), email_summaries: val("sMailSum").checked, email_template: val("sMailTpl").value,
    highlights_enabled: val("sHl").checked, highlights_email: val("sHlMail").checked, highlights_hour: +val("sHlHour").value, timezone: val("sTz").value });
  if (val("sTest")) val("sTest").onclick = async () => { try { await saveS({ email: val("sEmail").value.trim() }, "Saved"); await api("/api/email/test", jsonOpts("POST", {})); toast("Test email sent"); } catch (err) { val("sErr2").textContent = err.message; } };
  // templates
  val("tFrom").onchange = () => { const t = T.find(x => x.id === val("tFrom").value); if (t) { val("tName").value = t.name + " (mine)"; val("tInstr").value = t.instructions; val("tCat").value = t.category; val("tId").value = ""; } };
  val("tSave").onclick = async () => { const id = val("tId").value, body = { name: val("tName").value, category: val("tCat").value, instructions: val("tInstr").value };
    try { await api(id ? `/api/templates/${id}` : "/api/templates", jsonOpts(id ? "PUT" : "POST", body)); toast("Template saved"); PF.renderSettings(me); } catch (err) { val("tErr").textContent = err.message; } };
  $("#tplList").onclick = async e => { const b = e.target.closest("button[data-a]"); if (!b) return; const id = b.closest(".tpl").dataset.id, t = T.find(x => x.id === id);
    if (b.dataset.a === "edit") { val("tId").value = id; val("tName").value = t.name; val("tCat").value = t.category; val("tInstr").value = t.instructions; val("tName").focus(); }
    else { if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; } await api(`/api/templates/${id}`, { method: "DELETE" }); PF.renderSettings(me); } };
  wireIntegs();
  const sv = $("#sVault"); if (sv) sv.onchange = () => saveS({ vault_sync: sv.checked }, sv.checked ? "Vault sync enabled" : "Vault sync disabled");
  const va = $("#vaultAll"); if (va) va.onclick = async () => { va.disabled = true; const w = $("#vaultWork"); w.innerHTML = working("Exporting…");
    try { const r = await PF.job("/api/vault/sync", {}, msg => w.innerHTML = working(msg)); w.innerHTML = ""; toast(`Wrote ${r.written} Markdown note${r.written === 1 ? "" : "s"}`); }
    catch (err) { w.innerHTML = `<div class="err-line">${esc(err.message)}</div>`; } va.disabled = false; };
  PF.renderConnector();
  PF.renderShare();
  if (PF.setGroup === "links") PF.renderLinks();
  if (PF.setGroup === "people") PF.renderPeople();
  if (PF.setGroup === "automations") PF.renderAutomations();
  if (me.is_admin) PF.renderAdmin();
};

PF.renderAutomations = async () => {
  const whBox = $("#whBody"), calBox = $("#calBody");
  if (whBox) {
    const W = await api("/api/webhooks");
    whBox.innerHTML = `${W.webhooks.length ? `<ul class="users">${W.webhooks.map(w => `<li><span class="nm"><b>${esc(w.name)}</b>
        <small>${esc(w.url)} · ${esc(w.events.join(", "))}${w.last_status ? ` · last: ${esc(w.last_status)}` : ""}</small></span>
        <span class="acts"><button class="btn ghost" data-whtest="${w.id}">Test</button><button class="btn danger" data-whdel="${w.id}">Remove</button></span></li>`).join("")}</ul>` : `<p class="help">No webhooks yet.</p>`}
      <div class="grid2" style="margin-top:12px"><label class="field"><span>Name</span><input id="whName" placeholder="e.g. n8n"></label>
        <label class="field"><span>Signing secret (optional)</span><input id="whSec" type="password" placeholder="HMAC-SHA256 secret"></label></div>
      <label class="field"><span>Webhook URL</span><input id="whUrl" placeholder="https://n8n.example.com/webhook/…"></label>
      <div class="rowbtns"><button class="btn ghost" id="whAdd">Add webhook</button></div>`;
    $("#whAdd").onclick = async () => {
      try { await api("/api/webhooks", jsonOpts("POST", { name: $("#whName").value, url: $("#whUrl").value, secret: $("#whSec").value }));
        toast("Webhook added"); PF.renderAutomations(); } catch (err) { toast(err.message); }
    };
    whBox.querySelectorAll("[data-whtest]").forEach(b => b.onclick = async () => {
      b.disabled = true; try { const r = await api(`/api/webhooks/${b.dataset.whtest}/test`, jsonOpts("POST", {})); toast("Delivered: " + r.status); PF.renderAutomations(); }
      catch (err) { toast(err.message); b.disabled = false; }
    });
    whBox.querySelectorAll("[data-whdel]").forEach(b => b.onclick = async () => {
      await api(`/api/webhooks/${b.dataset.whdel}`, { method: "DELETE" }); toast("Webhook removed"); PF.renderAutomations();
    });
  }
  if (calBox) {
    const C = await api("/api/calendars");
    calBox.innerHTML = `${C.calendars.length ? `<ul class="users">${C.calendars.map(c => `<li><span class="nm"><b>${esc(c.name)}</b>
        <small>${esc(c.url_hint)}${c.last_error ? ` · error: ${esc(c.last_error)}` : c.last_synced ? ` · synced ${esc(ago(c.last_synced))}` : ""}</small></span>
        <span class="acts"><button class="btn danger" data-caldel="${c.id}">Remove</button></span></li>`).join("")}</ul>` : `<p class="help">No calendar feeds connected.</p>`}
      <div class="grid2" style="margin-top:12px"><label class="field"><span>Name</span><input id="calName" placeholder="Work Calendar"></label>
        <label class="field"><span>.ics URL</span><input id="calUrl" placeholder="https://calendar.google.com/calendar/ical/…/basic.ics"></label></div>
      <div class="rowbtns"><button class="btn ghost" id="calAdd">Add calendar</button></div>`;
    $("#calAdd").onclick = async () => {
      try { const r = await api("/api/calendars", jsonOpts("POST", { name: $("#calName").value, url: $("#calUrl").value }));
        toast(`Calendar added (${r.events_found} events)`); PF.renderAutomations(); } catch (err) { toast(err.message); }
    };
    calBox.querySelectorAll("[data-caldel]").forEach(b => b.onclick = async () => {
      await api(`/api/calendars/${b.dataset.caldel}`, { method: "DELETE" }); toast("Calendar removed"); PF.renderAutomations();
    });
  }
};
PF.renderConnector = async (fresh) => {
  const box = $("#claudeBody"); if (!box) return;
  const T = await api("/api/tokens");
  const local = /\/\/(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)|:\d+\/mcp$|^http:/.test(T.mcp_url);
  box.innerHTML = `
    <div class="field"><span>Connector URL</span><div class="copy"><code>${esc(T.mcp_url)}</code><button data-copy="${esc(T.mcp_url)}">Copy</button></div></div>
    ${local ? `<p class="help" style="color:var(--accent)">Claude connects from Anthropic's cloud, so this must be a public <b>https</b> address on the standard port. An admin can set the public address in Settings → Server.</p>` : ""}
    <h5 class="sub">Claude app and claude.ai</h5>
    <ol class="steps">
      <li>In Claude, open <b>Settings → Connectors</b> and tap <b>Add custom connector</b>.</li>
      <li>Name it <b>Pocket Library</b>, paste the connector URL above, and tap <b>Add</b>.</li>
      <li>Tap <b>Connect</b>. A Pocket Library page opens: sign in if asked, then tap <b>Allow</b>.</li>
      <li>Turn the connector on in a chat and ask about your recordings.</li></ol>
    <h5 class="sub">ChatGPT (MCP Connector)</h5>
    <ol class="steps">
      <li>In ChatGPT, open <b>Settings → Connectors</b> (or Apps &amp; Connectors) and choose <b>Create / Add MCP Connector</b>.</li>
      <li>Name it <b>Pocket Library</b>, paste the connector URL above, and leave auth on <b>OAuth</b>.</li>
      <li>Approve read-only access on the Pocket Library page, then enable the connector in any chat.</li></ol>
    <p class="help small">Claude only gets read access, and renews its own sign-in. Behind Pangolin or another sign-in proxy? Let <code>/mcp</code>, <code>/oauth/*</code> and <code>/.well-known/*</code> through without the proxy's sign-in.</p>
    ${(() => { const apps = T.tokens.filter(t => t.scope !== "upload" && /\(connected /.test(t.name)), keys = T.tokens.filter(t => t.scope !== "upload" && !/\(connected /.test(t.name));
      const row = (t, label) => `<li data-tid="${t.id}"><span class="av">${I.spark}</span><span class="nm"><b>${esc(t.name)}${label ? "" : ` <span class="badge">…${esc(t.hint)}</span>`}</b>
        <small>${label ? "Connected" : "Created"} ${esc(ago(t.created_at))} · ${t.last_used ? "last used " + esc(ago(t.last_used)) : "never used"}</small></span>
        <span class="acts"><button class="btn danger" data-revoke="${t.id}">${label ? "Disconnect" : "Revoke"}</button></span></li>`;
      return (apps.length ? `<h4 class="lh">Connected apps</h4><ul class="users">${apps.map(t => row(t, true)).join("")}</ul>` : "")
        + `<details class="manual"><summary>Claude Code, Claude Desktop config, or other MCP apps (token)</summary>
          <p class="help">For apps that take a fixed token instead of signing in, create one and send it as the header <code>Authorization: Bearer &lt;token&gt;</code>.</p>
          ${fresh ? `<div class="newsum"><b style="font-size:14px">Your new token. Copy it now; it won't be shown again.</b>
            <div style="margin-top:8px">${PF.copyField(fresh)}</div></div>` : ""}
          ${keys.length ? `<ul class="users">${keys.map(t => row(t, false)).join("")}</ul>` : ""}
          <div class="inline"><input id="tokName" placeholder="Token name, e.g. Claude Code" value="Claude Code"><button class="btn ghost" id="tokMake">Create token</button></div></details>`; })()}`;
  if (fresh) box.querySelector("details.manual").open = true;
  PF.wireCopyFields(box);
  box.querySelectorAll("[data-copy]").forEach(b => b.onclick = async () => { try { await navigator.clipboard.writeText(b.dataset.copy); toast("Copied"); } catch { toast("Select it and copy"); } });
  $("#tokMake").onclick = async () => { const r = await api("/api/tokens", jsonOpts("POST", { name: $("#tokName").value })); PF.renderConnector(r.token); };
  box.querySelectorAll("[data-revoke]").forEach(b => b.onclick = async () => {
    if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
    await api(`/api/tokens/${b.dataset.revoke}`, { method: "DELETE" }); toast("Disconnected. It can no longer read your recordings."); PF.renderConnector(); });
};
function integCard(p) {
  const c = p.config || {};
  const fields = p.fields.filter(f => !f.choices).map(f => `<label class="field"><span>${esc(f.label)}</span><input type="${f.secret ? "password" : "text"}" data-f="${f.key}" value="${esc(c[f.key] || "")}" autocomplete="off" placeholder="${esc(f.help || "")}"></label>`).join("");
  const choices = p.fields.filter(f => f.choices).map(f => `<label class="field" data-choice="${f.key}" ${p.connected ? "" : "hidden"}><span>${esc(f.label)}${f.optional ? " (optional)" : ""}</span><select data-f="${f.key}"><option value="${esc(c[f.key] || "")}">${c[f.key] ? "Saved: " + esc(c[f.key]) : f.optional ? "Default" : "Choose…"}</option></select></label>`).join("");
  const unavailable = !p.available;
  return `<details class="integ" data-p="${p.id}"${p.connected ? "" : ""}><summary><b>${esc(p.name)}</b><span class="status ${p.connected ? "ok" : ""}"><i></i>${p.connected ? "Connected" + (c.database_name ? " · " + esc(c.database_name) : c.list_name ? " · " + esc(c.list_name) : "") : unavailable ? "Needs admin setup" : "Not connected"}</span></summary>
    ${p.workspace_only ? `<p class="help">Google Keep only works with Google Workspace accounts, through a service account your admin sets up. Personal Gmail accounts can't be connected.</p>` : ""}
    ${unavailable ? `<p class="help">${p.id === "google_tasks" ? "An admin needs to add a Google OAuth client in Settings → Google." : "An admin needs to add a Workspace service account in Settings → Google."}</p>`
      : p.oauth ? `${p.connected ? "" : `<p class="help">You'll sign in with Google and allow Pocket Library to add tasks.</p>`}<div class="rowbtns"><a class="btn${p.connected ? " ghost" : ""}" href="/api/integrations/google/start" style="display:inline-flex;align-items:center;text-decoration:none">${p.connected ? "Reconnect Google" : "Connect with Google"}</a></div>${choices}`
      : fields + choices}
    ${unavailable ? "" : `${sw("au_" + p.id, p.auto_send, p.kind === "notes" ? "Send a page for every new recording automatically" : "Send new action items automatically")}
    <div class="err-line" data-err></div><div class="rowbtns"><button class="btn ghost" data-a="save">${p.connected ? "Save" : "Connect"}</button>${p.connected ? `<button class="btn danger" data-a="off">Disconnect</button>` : ""}</div>`}</details>`;
}
function wireIntegs() {
  $("#integList").querySelectorAll(".integ").forEach(card => {
    const p = card.dataset.p;
    card.ontoggle = async () => { if (!card.open) return; const P = INTEGS.find(x => x.id === p); if (!P.connected || card.dataset.loaded) return;
      card.dataset.loaded = 1; try { const r = await api(`/api/integrations/${p}`, jsonOpts("PUT", { auto_send: P.auto_send })); fillChoices(card, r.options, P.config); } catch {} };
    card.onclick = async e => { const b = e.target.closest("button[data-a]"); if (!b) return; e.preventDefault();
      const err = card.querySelector("[data-err]"); err.textContent = "";
      if (b.dataset.a === "off") { if (b.dataset.sure !== "1") { b.dataset.sure = "1"; b.textContent = "Tap again"; return; }
        await api(`/api/integrations/${p}`, { method: "DELETE" }); await PF.integs(true); PF.renderSettings(ME); return; }
      const body = { auto_send: card.querySelector(`#au_${p}`)?.checked || false };
      card.querySelectorAll("[data-f]").forEach(i => body[i.dataset.f] = i.value);
      b.disabled = true; err.textContent = "Checking…";
      try { const r = await api(`/api/integrations/${p}`, jsonOpts("PUT", body)); err.textContent = "";
        fillChoices(card, r.options, r.config); toast(`${INTEGS.find(x => x.id === p).name} saved`); await PF.integs(true);
        card.querySelector("summary .status").className = "status ok"; card.querySelector("summary .status").innerHTML = "<i></i>Connected";
        if (state.cur) PF.decorateDetailRefresh?.(); }
      catch (ex) { err.textContent = ex.message; } b.disabled = false; };
  });
}
function fillChoices(card, options, cfg) {
  card.querySelectorAll("[data-choice]").forEach(l => {
    const key = l.dataset.choice, field = INTEGS.find(x => x.id === card.dataset.p).fields.find(f => f.key === key);
    const list = options?.[field.choices]; if (!list) return;
    l.hidden = false;
    l.querySelector("select").innerHTML = (field.optional ? `<option value="">Default</option>` : "") + list.map(o => `<option value="${esc(o.id)}"${o.id === cfg?.[key] ? " selected" : ""}>${esc(o.name)}</option>`).join("");
  });
}
PF.renderAdmin = async () => {
  const box = $("#pfAdmin"); if (!box) return;
  const [A, E, G] = await Promise.all([api("/api/admin/ai"), api("/api/admin/email"), api("/api/admin/google")]);
  const provs = Object.entries(A.providers || { gemini: "Gemini", openai: "OpenAI", anthropic: "Anthropic Claude", openai_compat: "OpenAI-compatible", ollama: "Ollama" });
  const provOpts = (cur, withDef) => (withDef ? `<option value="">Default</option>` : "") + provs.map(([k, lbl]) => `<option value="${k}"${cur === k ? " selected" : ""}>${esc(lbl)}</option>`).join("");
  box.innerHTML = `
  <section class="sec" data-g="ai"><h4>AI providers</h4>
    <p class="help">Configure one or more providers (Gemini, OpenAI, Anthropic Claude, OpenAI-compatible APIs like OpenRouter/Groq/LM Studio, or local Ollama) and pick a default or per-feature provider. Keys saved here override <code>.env</code>.</p>
    <div class="grid2">
      <label class="field"><span>Default provider</span><select id="aProv">${provOpts(A.provider, false)}</select></label>
      <label class="field"><span>Semantic search embeddings</span><select id="aEmbProv"><option value="">Auto</option>${["gemini", "openai", "openai_compat", "ollama"].map(p => `<option value="${p}"${A.embedding_provider === p ? " selected" : ""}>${esc((A.providers || {})[p] || p)}</option>`).join("")}</select></label>
    </div>
    <div class="provider-card"><h5>Gemini <button class="mini" data-test="gemini">Test</button></h5>
      <div class="grid2">
        <label class="field"><span>API key</span><input type="password" id="aGk" placeholder="${A.gemini_key_set ? esc(A.gemini_key_hint) + " — type to replace" : "AIza…"}" autocomplete="new-password"></label>
        <label class="field"><span>Model</span><input type="text" id="aGm" value="${esc(A.gemini_model)}"></label>
      </div>
      <label class="field"><span>Fallback models (comma-separated)</span><input type="text" id="aFb" value="${esc(A.gemini_fallback_models || "")}" placeholder="gemini-3.5-flash-lite"></label>
      ${sw("aFbO", A.fallback_to_ollama, "If Gemini stays busy after retries, fall back to Ollama")}
    </div>
    <div class="provider-card"><h5>OpenAI <button class="mini" data-test="openai">Test</button></h5>
      <div class="grid2">
        <label class="field"><span>API key</span><input type="password" id="aOk" placeholder="${A.openai_key_set ? esc(A.openai_key_hint) + " — type to replace" : "sk-…"}" autocomplete="new-password"></label>
        <label class="field"><span>Chat model</span><input type="text" id="aOm2" value="${esc(A.openai_model || "gpt-4o-mini")}"></label>
      </div>
      <label class="field"><span>Audio transcription model</span><input type="text" id="aOtr" value="${esc(A.openai_transcribe_model || "whisper-1")}" placeholder="whisper-1 or gpt-4o-mini-transcribe"></label>
    </div>
    <div class="provider-card"><h5>Anthropic Claude <button class="mini" data-test="anthropic">Test</button></h5>
      <div class="grid2">
        <label class="field"><span>API key</span><input type="password" id="aAk" placeholder="${A.anthropic_key_set ? esc(A.anthropic_key_hint) + " — type to replace" : "sk-ant-…"}" autocomplete="new-password"></label>
        <label class="field"><span>Model</span><input type="text" id="aAm" value="${esc(A.anthropic_model || "claude-sonnet-4-5")}"></label>
      </div>
    </div>
    <div class="provider-card"><h5>OpenAI-compatible (OpenRouter, Groq, LM Studio, vLLM) <button class="mini" data-test="openai_compat">Test</button></h5>
      <div class="grid2">
        <label class="field"><span>Base URL</span><input type="text" id="aCu" value="${esc(A.openai_compat_url || "")}" placeholder="https://openrouter.ai/api/v1"></label>
        <label class="field"><span>Model</span><input type="text" id="aCm" value="${esc(A.openai_compat_model || "")}" placeholder="meta-llama/llama-3.3-70b-instruct"></label>
      </div>
      <label class="field"><span>API key (if required)</span><input type="password" id="aCk" placeholder="${A.openai_compat_key_set ? esc(A.openai_compat_key_hint) + " — type to replace" : ""}" autocomplete="new-password"></label>
    </div>
    <div class="provider-card"><h5>Ollama (local) <button class="mini" data-test="ollama">Test</button></h5>
      <div class="grid2">
        <label class="field"><span>URL</span><input type="text" id="aOu" value="${esc(A.ollama_url)}" placeholder="http://ollama:11434"></label>
        <label class="field"><span>Model</span><input type="text" id="aOm" value="${esc(A.ollama_model)}" placeholder="llama3.1:8b"></label>
      </div>
    </div>
    <div class="provider-card"><h5>Hybrid semantic search (FTS5 + embeddings)</h5>
      ${sw("aSem", A.semantic_search, "Enable semantic embeddings alongside FTS5 keyword search")}
      <label class="field"><span>Embedding model (optional override)</span><input type="text" id="aEmbM" value="${esc(A.embedding_model || "")}" placeholder="text-embedding-004 / text-embedding-3-small / nomic-embed-text"></label>
      <div class="rowbtns"><button class="mini" id="aReindex">Rebuild search index &amp; embeddings</button></div>
      <div id="aReidxWork"></div>
    </div>
    <p class="help" style="margin-top:12px">Per feature (optional):</p>
    ${Object.entries(A.feature_names).map(([k, n]) => `<div class="feat"><span>${esc(n)}</span><select data-feat="${k}">${provOpts(A.features?.[k], true)}</select></div>`).join("")}
    <div class="err-line" id="aErr"></div><div class="rowbtns"><button class="btn" id="aSave">Save AI settings</button></div></section>
  <section class="sec" data-g="server"><h4>Email server, public address &amp; vault</h4>
    <p class="help">Used for emailed summaries and Daily Highlights. For Gmail use smtp.gmail.com, port 587, STARTTLS and an app password.</p>
    <div class="grid2"><label class="field"><span>SMTP host</span><input type="text" id="eHost" value="${esc(E.host)}" placeholder="smtp.gmail.com"></label>
    <label class="field"><span>Port</span><input type="text" id="ePort" value="${esc(E.port)}" placeholder="587"></label>
    <label class="field"><span>Security</span><select id="eSec">${["starttls", "ssl", "none"].map(s => `<option value="${s}"${(E.security || "starttls") === s ? " selected" : ""}>${{ starttls: "STARTTLS", ssl: "SSL/TLS", none: "None" }[s]}</option>`).join("")}</select></label>
    <label class="field"><span>From address</span><input type="text" id="eFrom" value="${esc(E.from_addr)}" placeholder="Pocket Library <you@gmail.com>"></label>
    <label class="field"><span>Username</span><input type="text" id="eUser" value="${esc(E.username)}" autocomplete="off"></label>
    <label class="field"><span>Password</span><input type="password" id="ePass" placeholder="${E.password_set ? "Saved — type to replace" : ""}" autocomplete="new-password"></label></div>
    <label class="field"><span>Public URL of this Pocket Library (for links in emails and tasks)</span><input type="text" id="ePub" value="${esc(E.public_url)}" placeholder="https://pocket.example.com"></label>
    <label class="field"><span>Obsidian / Markdown Vault folder inside container (optional)</span><input type="text" id="eVault" value="${esc(E.vault_dir || "")}" placeholder="/vault"></label>
    <div class="err-line" id="eErr"></div><div class="rowbtns"><button class="btn ghost" id="eSave">Save</button></div></section>
  <section class="sec" data-g="google"><h4>Google</h4>
    <p class="help"><b>Google Tasks:</b> create an OAuth client (Web application) in Google Cloud Console, enable the Tasks API, and add this redirect URI:</p>
    <div class="copy"><code>${esc(G.redirect_uri)}</code></div>
    <div class="grid2"><label class="field"><span>Client ID</span><input type="text" id="gId" value="${esc(G.client_id)}"></label>
    <label class="field"><span>Client secret</span><input type="password" id="gSec" placeholder="${G.client_secret_set ? "Saved — type to replace" : ""}"></label></div>
    <p class="help"><b>Google Keep</b> (Workspace only): paste a service account's JSON key. A Workspace super admin must grant it domain-wide delegation for <code>https://www.googleapis.com/auth/keep</code>.${G.keep_service_account ? ` Saved: ${esc(G.keep_service_account)}` : ""}</p>
    <label class="field"><span>Service account JSON</span><textarea id="gSa" placeholder='{"type": "service_account", …}'></textarea></label>
    <div class="err-line" id="gErr"></div><div class="rowbtns"><button class="btn ghost" id="gSave">Save</button>${G.keep_service_account ? `<button class="btn danger" id="gRm">Remove Keep account</button>` : ""}</div></section>`;
  const v = id => $("#" + id);
  v("aSave").onclick = async () => { const features = {}; box.querySelectorAll("[data-feat]").forEach(s => { if (s.value) features[s.dataset.feat] = s.value; });
    try { await api("/api/admin/ai", jsonOpts("PUT", {
      provider: v("aProv").value, gemini_api_key: v("aGk").value, gemini_model: v("aGm").value,
      gemini_fallback_models: v("aFb").value, fallback_to_ollama: v("aFbO").checked,
      openai_api_key: v("aOk").value, openai_model: v("aOm2").value, openai_transcribe_model: v("aOtr").value,
      anthropic_api_key: v("aAk").value, anthropic_model: v("aAm").value,
      openai_compat_url: v("aCu").value, openai_compat_model: v("aCm").value, openai_compat_api_key: v("aCk").value,
      ollama_url: v("aOu").value, ollama_model: v("aOm").value,
      semantic_search: v("aSem").checked, embedding_provider: v("aEmbProv").value, embedding_model: v("aEmbM").value,
      features,
    })); toast("AI settings saved"); await PF.settings(true); PF.renderAdmin(); } catch (err) { v("aErr").textContent = err.message; } };
  box.querySelectorAll("[data-test]").forEach(b => b.onclick = async () => { v("aErr").textContent = "Testing…";
    try { const r = await api("/api/admin/ai/test", jsonOpts("POST", { provider: b.dataset.test })); v("aErr").textContent = ""; toast(`${b.dataset.test} replied: ${r.reply}`); } catch (err) { v("aErr").textContent = err.message; } });
  const ri = v("aReindex"); if (ri) ri.onclick = async () => { ri.disabled = true; const w = v("aReidxWork"); w.innerHTML = working("Rebuilding index…");
    try { const r = await PF.job("/api/search/reindex", {}, msg => w.innerHTML = working(msg)); w.innerHTML = ""; toast(`Indexed ${r.indexed} recordings (${r.embedded_chunks} embedded chunks)`); }
    catch (err) { w.innerHTML = `<div class="err-line">${esc(err.message)}</div>`; } ri.disabled = false; };
  v("eSave").onclick = async () => { try { await api("/api/admin/email", jsonOpts("PUT", { host: v("eHost").value, port: v("ePort").value, security: v("eSec").value, from_addr: v("eFrom").value, username: v("eUser").value, password: v("ePass").value, public_url: v("ePub").value, vault_dir: v("eVault").value })); toast("Server settings saved"); PF.renderSettings(ME); } catch (err) { v("eErr").textContent = err.message; } };
  v("gSave").onclick = async () => { try { await api("/api/admin/google", jsonOpts("PUT", { client_id: v("gId").value, client_secret: v("gSec").value, keep_service_account: v("gSa").value })); toast("Google settings saved"); PF.renderSettings(ME); } catch (err) { v("gErr").textContent = err.message; } };
  if (v("gRm")) v("gRm").onclick = async () => { await api("/api/admin/google", jsonOpts("PUT", { remove_keep: true })); PF.renderSettings(ME); };
};
})();
