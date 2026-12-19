/* WBS v2 layer: World Home, Templates (the VEN table) and the DATBOX-style card.
 * Reads /api/world, /api/vens, /api/item; writes one field at a time with
 * /api/edit and /api/add. Every write lands an undo entry on the same stack
 * the `undo` verb pops, so Undo here just sends `undo` through the command
 * line. app.js calls the hooks on window.WBS2 (onScene, afterTurn, ...).
 * Phase 2 (text-first play room) plugs in next to renderRoom via onScene. */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const S = {
    view: "room",
    file: "",
    mode: "studio",
    home: null,
    vens: null,
    card: null,
    cardId: "",
    sort: { key: "code", dir: 1 },
    filter: "",
    kind: "all",
    open: new Set(),
    world_bg: "0",
  };
  const VIEWS = ["home", "room", "vens"];
  const SLOT_KINDS = { place: "c8", person: "c9", thing: "c6", folio: "c6", book: "c6", bin: "c4", container: "c4", sense: "c7", realm: "c4", timeline: "c5", event: "c6" };

  function el(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === undefined || v === null || v === false) continue;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else if (k === "dataset") Object.assign(node.dataset, v);
      else node.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) node.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
    return node;
  }

  async function getJson(url) {
    const res = await fetch(url, { cache: "no-store" });
    return res.json();
  }
  async function post(url, body) {
    const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    return res.json();
  }

  function building() {
    return document.body.classList.contains("game") && S.mode !== "play";
  }

  /* ── contrast-safe ink against the live skin ───────────────────────── */
  function hexRgb(hx) {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hx || "").trim());
    if (!m) return null;
    const n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function cssRgb(text) {
    const t = String(text || "").trim();
    if (t.startsWith("#")) return hexRgb(t.length === 4 ? "#" + [...t.slice(1)].map((c) => c + c).join("") : t);
    const m = /rgba?\(([^)]+)\)/.exec(t);
    if (!m) return null;
    return m[1].split(",").slice(0, 3).map((x) => Math.round(parseFloat(x)));
  }
  function lum(rgb) {
    const ch = (v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2]);
  }
  function ratio(a, b) {
    const x = lum(a), y = lum(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }
  function inkFor(fg, bg) {
    if (ratio(fg, bg) >= 4.5) return fg;
    const target = lum(bg) < 0.18 ? [255, 255, 255] : [0, 0, 0];
    let out = fg;
    for (let i = 1; i <= 20; i++) {
      const t = i / 20;
      out = fg.map((c, j) => Math.round(c + (target[j] - c) * t));
      if (ratio(out, bg) >= 4.5) break;
    }
    return out;
  }
  const toHex = (rgb) => "#" + rgb.map((c) => c.toString(16).padStart(2, "0")).join("");

  function refreshInk() {
    // When the world sets BG the server already measured against it.
    if (S.world_bg === "1") return;
    const root = document.documentElement;
    const cs = getComputedStyle(root);
    // wbsskin: measure against the ground the text sits on (app.css --wbs-ink-ground: the skin's card
    // role while a skin is painted, --dex-paper in Rom's own look), else --dex-paper as before.
    const okRgb = (a) => (a && a.length === 3 && a.every(Number.isFinite) ? a : null);
    const paper = okRgb(cssRgb(cs.getPropertyValue("--wbs-ink-ground"))) || cssRgb(cs.getPropertyValue("--dex-paper"));
    if (!paper) return;
    for (let n = 1; n <= 9; n++) {
      const raw = hexRgb(cs.getPropertyValue("--c" + n));
      if (raw) root.style.setProperty("--c" + n + "-ink", toHex(inkFor(raw, paper)));
    }
  }
  new MutationObserver(() => { refreshInk(); setTimeout(refreshInk, 250); setTimeout(refreshInk, 1200); })
    .observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme", "data-scheme", "data-dsc-skin"] });
  document.addEventListener("load", (e) => { if (e.target && e.target.id && e.target.id.startsWith("dsc-")) refreshInk(); }, true);

  /* ── toast + log ────────────────────────────────────────────────────── */
  let toastTimer = 0;
  function toast(text, opts) {
    let box = $("v2toast");
    if (!box) {
      box = el("div", { id: "v2toast", role: "status", hidden: true });
      document.body.append(box);
    }
    box.replaceChildren(el("span", { text: text }));
    box.classList.toggle("err", !!(opts && opts.err));
    if (opts && opts.undo) box.append(el("button", { type: "button", class: "v2-btn", text: "Undo", onclick: () => { box.hidden = true; send("undo"); } }));
    box.append(el("button", { type: "button", class: "card-x", "aria-label": "Dismiss", text: "\u00d7", onclick: () => { box.hidden = true; } }));
    box.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { box.hidden = true; }, opts && opts.err ? 9000 : 7000);
  }
  function logIt(echo, message, tone) {
    if (typeof appendTurn === "function") appendTurn(echo, message, tone, false, "");
  }

  async function write(url, body, echo) {
    const data = await post(url, body);
    if (data.viz) applyViz(data.viz);
    if (data.scene) renderScene(data.scene);
    if (data.error) {
      toast(data.error, { err: true });
      logIt(echo, data.error, "err");
      return data;
    }
    toast(data.message || "Saved.", { undo: true });
    logIt(echo, data.message || "Saved.", "ok");
    await refreshOpen();
    return data;
  }
  const edit = (id, field, value, extra, echo) => write("/api/edit", { id, field, value, extra: extra || {} }, echo || "card \u00b7 " + field);

  /* ── views ──────────────────────────────────────────────────────────── */
  function setView(view, opts) {
    if (!VIEWS.includes(view)) view = "room";
    if (!building()) view = "room";
    S.view = view;
    $("stage").hidden = view !== "room";
    $("home2").hidden = view !== "home";
    $("vens2").hidden = view !== "vens";
    for (const b of document.querySelectorAll(".view-tabs [data-view]")) b.setAttribute("aria-selected", String(b.dataset.view === view));
    document.body.dataset.view = view;
    try { if (S.file) localStorage.setItem("wbs2.view." + S.file, view); } catch (e) {}
    if (!(opts && opts.quiet)) loadView();
  }

  async function loadView() {
    if (!building()) return;
    if (S.view === "home") {
      const data = await getJson("/api/world");
      if (data.error) return;
      S.home = data;
      renderHome();
    } else if (S.view === "vens") {
      await loadVens();
      renderVens();
    }
  }
  async function loadVens() {
    const data = await getJson("/api/vens");
    if (!data.error) S.vens = data;
    return S.vens;
  }

  async function refreshOpen() {
    if (!building()) return;
    await loadView();
    const id = S.wantCard || S.cardId;
    if (id) await openCard(id, { keep: true });
  }

  /* ── World Home ─────────────────────────────────────────────────────── */
  const KIND_LABEL = { place: ["place", "places"], person: ["person", "people"], thing: ["thing", "things"], bin: ["bin", "bins"], folio: ["folio", "folios"], sense: ["sense", "senses"], realm: ["realm", "realms"], timeline: ["timeline", "timelines"], symbol: ["symbol", "symbols"], event: ["event", "events"], ticket: ["ticket", "tickets"] };
  const plural = (n, kind) => n + " " + ((KIND_LABEL[kind] || [kind, kind + "s"])[n === 1 ? 0 : 1]);

  function renderHome() {
    const h = S.home;
    const root = $("home2");
    if (!h) return;
    const cover = h.cover || {};
    const box = el("div", { class: "cover-box" + (cover.exists ? " has-art" : "") });
    if (cover.exists) box.append(el("img", { src: cover.url + "?t=" + (cover.stamp || 0), alt: "World cover" }));
    else box.append(el("div", {}, el("b", { text: "Cover" }), cover.size + " \u00b7 save as", el("br"), cover.save_as, el("br"), el("span", { class: "muted2", text: "PNG, JPG or WEBP. It shows here on the next open." })));
    const counts = el("div", { class: "count-row" });
    for (const row of h.by_kind || []) {
      counts.append(el("button", { type: "button", class: "count-chip", "data-k": row.kind, title: "Show them in Templates", onclick: () => { S.kind = row.kind; setView("vens"); } }, el("b", { text: String(row.n) }), (KIND_LABEL[row.kind] || [row.kind, row.kind + "s"])[row.n === 1 ? 0 : 1]));
    }
    const c = h.counts || {};
    const facts = [c.primes + " templates", c.copies + " copies", c.paths + " paths", c.lore + " lore pages", c.leaves + " leaves", c.dialogs + " talks"].join(" \u00b7 ");
    const saved = h.saved_at ? new Date(h.saved_at * 1000) : null;
    const acts = el("div", { class: "home-acts" });
    if (h.here) acts.append(el("button", { type: "button", class: "v2-btn", text: "Continue in " + h.here.name + " \u2192", onclick: () => setView("room") }));
    acts.append(el("button", { type: "button", class: "v2-btn quiet", text: "Open Templates", onclick: () => { S.kind = "all"; setView("vens"); } }));
    if (h.start && (!h.here || h.start.id !== h.here.id)) acts.append(el("span", { class: "muted2", text: "New games start in " + h.start.name + "." }));
    const top = el("div", { class: "home-top" }, box, el("div", {},
      el("h1", { class: "home-title", text: h.title }),
      el("p", { class: "home-file", text: h.file + (saved ? "  \u00b7  last saved " + saved.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "") }),
      counts,
      el("p", { class: "muted2", text: facts }),
      acts));
    const todo = el("div", { class: "home-panel" }, el("h2", { class: "v2-h", text: "Unfinished (" + (h.unfinished || []).length + ")" }));
    if (!(h.unfinished || []).length) todo.append(el("p", { class: "muted2", text: "Nothing obvious is missing. Lovely." }));
    for (const t of h.unfinished || []) {
      todo.append(el("button", { type: "button", class: "todo", "data-k": t.kind, onclick: () => openCard(t.id) }, el("span", { class: "kdot" }), t.name, el("span", { class: "why", text: t.why })));
    }
    const places = el("div", { class: "places" });
    for (const p of h.places || []) {
      places.append(el("button", { type: "button", class: "place-card" + (p.here ? " here" : ""), onclick: () => openCard(p.id) }, p.name,
        el("span", { class: "sub", text: [p.here ? "you are here" : "", p.things + " inside", p.paths + (p.paths === 1 ? " path" : " paths"), p.described ? "" : "no words yet"].filter(Boolean).join(" \u00b7 ") })));
    }
    const recent = el("ul", { class: "recent" });
    for (const r of h.recent || []) recent.append(el("li", {}, el("span", { class: "at", text: (r.at || "").slice(0, 16) + " UTC" }), r.what + " \u00b7 " + r.note));
    const right = el("div", {}, el("div", { class: "home-panel" }, el("h2", { class: "v2-h", text: "Places (" + (h.places || []).length + ")" }), places));
    if ((h.recent || []).length) right.append(el("div", { class: "home-panel", style: "margin-top:1rem" }, el("h2", { class: "v2-h", text: "Recent editor saves" }), recent));
    root.replaceChildren(top, el("div", { class: "home-grid" }, todo, right));
  }

  /* ── VEN Table ──────────────────────────────────────────────────────── */
  const COLS = [
    { key: "exp", label: "", nosort: true },
    { key: "code", label: "Code" },
    { key: "name", label: "Name", edit: "name" },
    { key: "kind", label: "Kind" },
    { key: "subtype", label: "Subtype", edit: "subtype" },
    { key: "tags", label: "Tags", edit: "tags" },
    { key: "parent", label: "Parent", edit: "parent" },
    { key: "copies", label: "Copies" },
    { key: "where", label: "Where" },
  ];
  function sortVal(row, key) {
    if (key === "copies") return row.copies.length;
    if (key === "tags") return row.tags.join(", ").toLowerCase();
    if (key === "parent") return row.parent ? row.parent.name.toLowerCase() : "";
    if (key === "where") return (row.where[0] || "").toLowerCase();
    return String(row[key] || "").toLowerCase();
  }
  function matches(row, q) {
    if (!q) return true;
    const hay = [row.code, row.name, row.kind, row.subtype, row.tags.join(" "), row.desc, row.parent ? row.parent.name : "", row.where.join(" "), row.copies.map((c) => c.name + " " + c.ref).join(" ")].join(" ").toLowerCase();
    return q.split(/\s+/).every((w) => hay.includes(w));
  }

  function renderVens() {
    const data = S.vens;
    const root = $("vens2");
    if (!data) return;
    const rows = data.rows || [];
    const counts = {};
    for (const r of rows) counts[r.kind] = (counts[r.kind] || 0) + 1;
    const kinds = el("div", { class: "vt-kinds", role: "group", "aria-label": "Kinds" });
    const kindBtn = (k, label, n) => el("button", { type: "button", "data-k": k === "all" ? null : k, "aria-pressed": String(S.kind === k), onclick: () => { S.kind = k; renderVens(); } }, label, el("span", { class: "n", text: String(n) }));
    kinds.append(kindBtn("all", "All", rows.length));
    for (const k of data.kinds || []) kinds.append(kindBtn(k, (KIND_LABEL[k] || [k, k + "s"])[1], counts[k] || 0));
    const filter = el("input", { class: "v2-input vt-filter", type: "search", placeholder: "Filter names, tags, places\u2026", value: S.filter, "aria-label": "Filter" });
    filter.addEventListener("input", () => { S.filter = filter.value; paintBody(); });
    const shown = el("span", { class: "vt-sum" });
    const expandAll = el("button", { type: "button", class: "v2-btn quiet", text: S.open.size ? "Collapse copies" : "Show all copies", onclick: () => {
      if (S.open.size) S.open.clear(); else for (const r of rows) if (r.copies.length) S.open.add(r.id);
      renderVens();
    } });
    const bar = el("div", { class: "vt-bar" }, kinds, expandAll, shown, filter);
    const head = el("tr", {});
    for (const col of COLS) {
      const th = el("th", { class: col.nosort ? "nosort" : null, scope: "col", text: col.label, "data-dir": S.sort.key === col.key ? String(S.sort.dir) : null });
      if (!col.nosort) th.addEventListener("click", () => { S.sort = { key: col.key, dir: S.sort.key === col.key ? -S.sort.dir : 1 }; renderVens(); });
      head.append(th);
    }
    const body = el("tbody", {});
    const table = el("table", { class: "vt" }, el("thead", {}, head), body, el("tfoot", {}, addRow()));

    function paintBody() {
      const q = S.filter.trim().toLowerCase();
      const list = rows.filter((r) => (S.kind === "all" || r.kind === S.kind) && matches(r, q));
      list.sort((a, b) => { const x = sortVal(a, S.sort.key), y = sortVal(b, S.sort.key); return (x < y ? -1 : x > y ? 1 : 0) * S.sort.dir; });
      body.replaceChildren();
      for (const r of list) {
        body.append(venRow(r));
        if (S.open.has(r.id)) for (const c of r.copies) body.append(copyRow(c));
      }
      if (!list.length) body.append(el("tr", {}, el("td", { colspan: COLS.length, class: "empty-note", text: rows.length ? "Nothing matches. Clear the filter or pick All." : "No templates yet. Add the first one below." })));
      const copies = list.reduce((n, r) => n + r.copies.length, 0);
      shown.textContent = list.length + " of " + rows.length + " templates \u00b7 " + copies + " copies  \u00b7  click a row for its card, double-click a cell to edit";
    }
    root.replaceChildren(bar, table);
    paintBody();
  }

  function cellText(row, key) {
    if (key === "parent") return row.parent ? row.parent.name : "";
    if (key === "tags") return row.tags.join(", ");
    return row[key] || "";
  }

  function inlineEdit(td, start, save) {
    if (td.querySelector("input")) return;
    td.addEventListener("click", (e) => { if (td.querySelector("input")) e.stopPropagation(); });
    const input = el("input", { class: "v2-input", value: start, "aria-label": "Edit" });
    const old = [...td.childNodes];
    td.replaceChildren(input);
    input.focus();
    input.select();
    let done = false;
    const finish = async (commit) => {
      if (done) return;
      done = true;
      const next = input.value.trim();
      if (commit && next !== start.trim()) await save(next);
      else td.replaceChildren(...old);
    };
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); finish(false); }
    });
    input.addEventListener("blur", () => finish(true));
  }

  function venRow(r) {
    const tr = el("tr", { class: "ven" + (S.cardId === r.id ? " sel" : ""), "data-k": r.kind });
    const exp = el("button", { type: "button", class: "exp", "aria-expanded": String(S.open.has(r.id)), title: r.copies.length ? "Show copies" : "No copies yet", disabled: !r.copies.length, text: r.copies.length ? (S.open.has(r.id) ? "\u25BE" : "\u25B8") : "\u00b7" });
    exp.addEventListener("click", (e) => { e.stopPropagation(); if (S.open.has(r.id)) S.open.delete(r.id); else S.open.add(r.id); renderVens(); });
    tr.append(el("td", {}, exp));
    tr.append(el("td", { class: "code", text: r.code }));
    for (const key of ["name", "kind", "subtype", "tags", "parent", "copies", "where"]) {
      const col = COLS.find((c) => c.key === key);
      const td = el("td", { class: (key === "name" ? "nm " : "") + (col.edit ? "ed" : "") });
      if (key === "kind") td.append(el("span", { class: "kchip", "data-k": r.kind }, el("span", { class: "kdot" }), r.kind));
      else if (key === "tags") for (const t of r.tags) td.append(el("span", { class: "tagchip", text: t }));
      else if (key === "copies") td.textContent = r.copies.length ? String(r.copies.length) : "\u2013";
      else if (key === "where") td.textContent = r.where.length > 2 ? r.where.slice(0, 2).join(", ") + " +" + (r.where.length - 2) : r.where.join(", ");
      else td.textContent = cellText(r, key) + (key === "name" && r.you ? "  (you)" : "");
      if (col.edit) {
        td.title = "Double-click to edit";
        td.addEventListener("dblclick", (e) => {
          e.stopPropagation();
          inlineEdit(td, cellText(r, key), (value) => edit(r.id, col.edit, key === "parent" || key === "subtype" ? (value || null) : value, {}, "table \u00b7 " + key + " " + r.name));
        });
      }
      tr.append(td);
    }
    tr.addEventListener("click", () => openCard(r.id));
    return tr;
  }

  function copyRow(c) {
    const tr = el("tr", { class: "copy" });
    const nm = el("td", { class: "ed", colspan: "3", title: "Double-click to rename this copy", text: c.name });
    nm.addEventListener("dblclick", (e) => { e.stopPropagation(); inlineEdit(nm, c.name, (v) => edit(c.id, "name", v || null, {}, "table \u00b7 rename copy " + c.name)); });
    tr.append(el("td", {}), el("td", { class: "cref", text: c.ref || "copy" }), nm, el("td", { colspan: "4", class: "muted2", text: c.where }));
    tr.addEventListener("click", () => openCard(c.id));
    return tr;
  }

  function kindSelect(value) {
    const sel = el("select", { class: "v2-input", "aria-label": "Kind" });
    const kinds = ["thing", "place", "person", "bin", "folio", "sense", "symbol", "event", "realm", "timeline"];
    for (const k of kinds) sel.append(el("option", { value: k, text: k, selected: k === value }));
    return sel;
  }

  function addRow() {
    const kind = kindSelect(S.kind !== "all" && S.kind ? S.kind : "thing");
    const name = el("input", { class: "v2-input", placeholder: "+ add a template: its name", "aria-label": "New template name", style: "width:16rem" });
    const sub = el("input", { class: "v2-input", placeholder: "subtype (optional)", "aria-label": "Subtype", style: "width:9rem" });
    const here = el("input", { type: "checkbox", checked: true });
    const go = async () => {
      if (!name.value.trim()) { name.focus(); return; }
      const data = await write("/api/add", { kind: kind.value, name: name.value, subtype: sub.value, place_here: here.checked }, "table \u00b7 add " + kind.value + " " + name.value.trim());
      if (data && data.ok) { name.value = ""; sub.value = ""; openCard(data.id); }
    };
    name.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    sub.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    return el("tr", { class: "add" }, el("td", {}), el("td", { colspan: String(COLS.length - 1) },
      el("div", { class: "addrow" }, kind, name, sub, el("label", {}, here, "place a copy here"), el("button", { type: "button", class: "v2-btn", text: "Add", onclick: go }))));
  }

  /* ── the card ───────────────────────────────────────────────────────── */
  async function openCard(id, opts) {
    if (!id || !building()) return;
    // the newest request wins (a room click opens a card and runs a look at once)
    const seq = (S.cardSeq = (S.cardSeq || 0) + 1);
    if (!(opts && opts.keep)) S.wantCard = id;
    const data = await getJson("/api/item?id=" + encodeURIComponent(id));
    if (seq !== S.cardSeq) return;
    if (data.error) {
      if (opts && opts.keep) { closeCard(); return; }
      toast(data.error, { err: true });
      return;
    }
    S.cardId = id;
    S.card = data;
    if (!S.vens) await loadVens();
    renderCard();
    for (const tr of document.querySelectorAll("table.vt tr.ven")) tr.classList.remove("sel");
  }
  function closeCard() {
    S.cardId = "";
    S.wantCard = "";
    S.card = null;
    $("card2").hidden = true;
    document.body.classList.remove("card-open");
  }

  function sec(label, body, rm, cls) {
    const lab = el("div", { class: "lab" }, label);
    if (rm) lab.append(el("button", { type: "button", class: "rm", text: rm.text || "Remove", title: rm.title || "Remove this field (Undo brings it back)", onclick: rm.run }));
    return el("div", { class: "card-sec" + (cls ? " " + cls : "") }, lab, ...[].concat(body));
  }

  function primeList() {
    let dl = $("v2-primes");
    if (!dl) { dl = el("datalist", { id: "v2-primes" }); document.body.append(dl); }
    dl.replaceChildren();
    for (const r of (S.vens && S.vens.rows) || []) dl.append(el("option", { value: r.code, label: r.name + " \u00b7 " + r.kind }));
    return "v2-primes";
  }

  function textField(id, field, value, opts) {
    const input = el("input", { class: "v2-input", value: value || "", placeholder: (opts && opts.placeholder) || "", list: (opts && opts.list) || null, "aria-label": field });
    const save = () => { const v = input.value.trim(); if (v !== String(value || "").trim()) edit(id, field, v || (opts && opts.emptyIsNull ? null : v)); };
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); save(); } if (e.key === "Escape") { input.value = value || ""; input.blur(); } });
    input.addEventListener("change", save);
    return el("div", { class: "card-row" }, input);
  }

  function descField(id, field, value) {
    const ta = el("textarea", { class: "v2-input", "aria-label": "Description" });
    ta.value = value || "";
    const saveBtn = el("button", { type: "button", class: "v2-btn", text: "Save words", onclick: () => { if (ta.value !== (value || "")) edit(id, field, ta.value); } });
    ta.addEventListener("keydown", (e) => { if (e.key === "s" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); saveBtn.click(); } });
    return [ta, el("div", { class: "card-acts" }, saveBtn, el("span", { class: "card-note", text: "Ctrl+S saves. Studio markup ({c6}gold{/}, **bold**, ## zone) works." }))];
  }

  function tagChips(id, field, tags) {
    const wrap = el("div", { class: "chips" });
    for (const t of tags) {
      wrap.append(el("span", { class: "chip" }, t, el("button", { type: "button", class: "x", "aria-label": "Remove tag " + t, title: "Remove", text: "\u00d7", onclick: () => edit(id, field, tags.filter((x) => x !== t)) })));
    }
    const add = el("input", { class: "v2-input chip-add", placeholder: "+ tag", "aria-label": "Add a tag" });
    add.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === ",") {
        e.preventDefault();
        const more = add.value.split(",").map((s) => s.trim()).filter(Boolean);
        if (more.length) edit(id, field, tags.concat(more));
      }
    });
    wrap.append(add);
    return wrap;
  }

  function partChips(id, parts) {
    const wrap = el("div", { class: "chips" });
    for (const p of parts) {
      wrap.append(el("span", { class: "chip", "data-k": p.kind },
        el("span", { class: "kdot" }),
        el("span", { style: "cursor:pointer", onclick: () => openCard(p.id) }, p.name + (p.role && p.role !== "part" ? " \u00b7 " + p.role : "")),
        el("button", { type: "button", class: "x", "aria-label": "Remove part " + p.name, text: "\u00d7", onclick: () => edit(id, "part_remove", p.id, { role: p.role }) })));
    }
    const add = el("input", { class: "v2-input chip-add", placeholder: "+ part (code)", list: primeList(), "aria-label": "Add a part" });
    const role = el("input", { class: "v2-input chip-add", placeholder: "role", style: "width:4.5rem", "aria-label": "Part role" });
    const go = () => { if (add.value.trim()) edit(id, "part_add", add.value.trim(), { role: role.value.trim() || "part" }); };
    add.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    role.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    wrap.append(add, role);
    return wrap;
  }

  function linkList(items, sub) {
    const ul = el("ul", { class: "card-list" });
    for (const it of items) ul.append(el("li", { "data-k": it.kind || null }, el("button", { type: "button", onclick: () => openCard(it.id) }, it.name), sub ? el("span", { class: "sub", text: sub(it) }) : null));
    return ul;
  }

  function primeSections(v, editId, onCopy) {
    // editId is the copy's id on a copy card: the API maps prime fields to the prime.
    const out = [];
    if (onCopy) {
      out.push(sec("Prime name \u00b7 shared by every copy", textField(editId, "prime_name", v.name), null, "prime"));
    }
    out.push(sec("Subtype", textField(editId, "subtype", v.subtype, { placeholder: v.kind + "/\u2026", emptyIsNull: true }), v.subtype ? { run: () => edit(editId, "subtype", null) } : null));
    out.push(sec("Tags", tagChips(editId, "tags", v.tags), v.tags.length ? { text: "Remove all", run: () => edit(editId, "tags", null) } : null));
    out.push(sec("Parent (a kind of\u2026)", textField(editId, "parent", v.parent ? v.parent.code || v.parent.name : "", { placeholder: "a template code, like THG-006", list: primeList(), emptyIsNull: true }), v.parent ? { run: () => edit(editId, "parent", null) } : null));
    out.push(sec("Parts", partChips(editId, v.parts)));
    if (onCopy) out.push(sec("Prime description \u00b7 copies without their own words use this", descField(editId, "prime_description", v.description), v.description ? { run: () => edit(editId, "prime_description", null) } : null));
    if (v.children && v.children.length) out.push(sec("Kinds of it", linkList(v.children, (c) => c.code)));
    if (v.part_of && v.part_of.length) out.push(sec("Part of", linkList(v.part_of, (c) => c.code)));
    return out;
  }

  function renderCard() {
    const c = S.card;
    const box = $("card-body") || $("card2");
    if (!c) return;
    const kids = [];
    const primeName = (c.prime && c.prime.name) || "";
    const showPrime = c.type !== "ven" && primeName && primeName.toLowerCase() !== String(c.name || "").toLowerCase();
    const row = el("div", { class: "look-head" },
      el("span", { class: "look-kicker", "data-k": c.kind, text: c.name }),
      showPrime ? el("span", { class: "look-prime", text: primeName }) : null,
      c.kind ? el("span", { class: "look-tag", text: c.kind }) : null,
      c.realm ? el("span", { class: "look-layer", text: c.realm }) : null,
      c.timeline ? el("span", { class: "look-layer", text: c.timeline }) : null);
    const head = el("div", { class: "card-head", "data-k": c.kind },
      el("div", { class: "t" },
        row,
        el("div", { class: "ref", text: c.type === "ven" ? c.code : (c.ref || "") + (c.prime ? "  \u00b7  copy of " + c.prime.code : "") })),
      el("button", { type: "button", class: "card-x", "aria-label": "Close card", title: "Close (Esc)", text: "\u00d7", onclick: closeCard }));
    kids.push(head);
    if (c.type === "ven") {
      kids.push(sec("Name", textField(c.id, "name", c.name)));
      kids.push(sec("Description", descField(c.id, "description", c.description), c.description ? { run: () => edit(c.id, "description", null) } : null));
      kids.push(...primeSections(c, c.id, false));
      kids.push(sec("Copies (" + c.copies.length + ")", c.copies.length ? linkList(c.copies, (x) => [x.ref, x.where].filter(Boolean).join(" \u00b7 ")) : el("p", { class: "card-note", text: "None yet." }),
        null));
      const spawn = el("div", { class: "card-acts" }, el("button", { type: "button", class: "v2-btn", text: c.kind === "place" ? "Make a copy (link it after)" : "Place a copy here", onclick: () => send("spawn " + c.code) }));
      kids.push(spawn);
    } else {
      kids.push(sec("Name" + (c.name_override ? " \u00b7 this copy's own" : " \u00b7 from its prime"), textField(c.id, "name", c.name, { emptyIsNull: true }), c.name_override ? { text: "Use prime name", run: () => edit(c.id, "name", null) } : null));
      kids.push(sec("Description" + (c.desc_override ? " \u00b7 this copy's own" : " \u00b7 from its prime"), descField(c.id, "description", c.description), c.desc_override ? { text: "Use prime words", run: () => edit(c.id, "description", null) } : null));
      kids.push(sec("Where", el("p", { class: "card-note", text: c.where + (c.is_you ? " (this is you)" : "") })));
      const acts = el("div", { class: "card-acts" });
      if (c.ref) acts.append(el("button", { type: "button", class: "v2-btn quiet", text: "Look in the log", onclick: () => send("examine " + c.ref) }));
      if (c.prime) acts.append(el("button", { type: "button", class: "v2-btn quiet", text: "Open its template", onclick: () => openCard(c.prime.id) }));
      kids.push(acts);
      if (c.contents && c.contents.length) kids.push(sec("Inside (" + c.contents.length + ")", linkList(c.contents, (x) => x.ref)));
      if (c.exits && c.exits.length) kids.push(sec("Paths", linkList(c.exits.map((x) => ({ id: x.to_id, name: x.label + " \u2192 " + x.to })), null)));
      kids.push(sec("State", stateRows(c)));
      if (c.prime) {
        kids.push(el("details", { class: "card-deep" },
          el("summary", { text: "Template \u00b7 shared details" }),
          ...primeSections(c.prime, c.id, true)));
      }
    }
    const lore = (c.lore || []).concat(c.prime && c.type !== "ven" ? [] : []);
    if (lore.length) kids.push(sec("Lore (" + lore.length + ")", el("ul", { class: "card-list" }, ...lore.map((l) => el("li", {}, l.title, el("span", { class: "sub", text: l.when || "" }))))));
    const wasHidden = $("card2").hidden;
    box.replaceChildren(...kids);
    $("card2").hidden = false;
    document.body.classList.add("card-open");
    if (wasHidden && window.WBSLayout && window.WBSLayout.expandCard) window.WBSLayout.expandCard();
    else if (window.WBSLayout) window.WBSLayout.apply();
  }

  function stateRows(c) {
    const grid = el("div", { class: "kv" });
    for (const s of c.state || []) {
      if (s.system) {
        grid.append(el("span", { class: "k sys", text: s.key }), el("span", { class: "sys mono", text: s.value }), el("span", { class: "sys card-note", text: "engine" }));
        continue;
      }
      const input = el("input", { class: "v2-input", value: s.value, "aria-label": s.key });
      const save = () => { if (input.value !== s.value) edit(c.id, "state_set", input.value, { key: s.key, json: s.json }); };
      input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); save(); } });
      input.addEventListener("change", save);
      grid.append(el("span", { class: "k", text: s.key }), input, el("button", { type: "button", class: "rm", text: "Remove", onclick: () => edit(c.id, "state_remove", null, { key: s.key }) }));
    }
    const k = el("input", { class: "v2-input", placeholder: "key", "aria-label": "New state key" });
    const v = el("input", { class: "v2-input", placeholder: "value", "aria-label": "New state value" });
    const go = () => { if (k.value.trim()) edit(c.id, "state_set", v.value, { key: k.value.trim() }); };
    v.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    grid.append(k, v, el("button", { type: "button", class: "rm", text: "Add", onclick: go }));
    return grid;
  }

  /* ── WBS·K: small inspector card, right where you clicked ─────────── */
  function closeInspector() {
    const box = $("inspector");
    if (box) box.remove();
  }
  function placeInspector(box, anchor) {
    document.body.append(box);
    const r = anchor.getBoundingClientRect();
    const w = box.offsetWidth, h = box.offsetHeight;
    let left = Math.min(window.innerWidth - w - 12, Math.max(12, r.left));
    let top = r.bottom + 8;
    if (top + h > window.innerHeight - 12) top = Math.max(12, r.top - h - 8);
    box.style.left = left + "px";
    box.style.top = top + "px";
    const first = box.querySelector("input, textarea");
    if (first) first.focus();
  }
  function inspectorShell(title, kind) {
    const box = el("div", { id: "inspector", class: "inspector", role: "dialog", "aria-label": "Edit " + title, "data-k": kind || "" });
    box.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); closeInspector(); } });
    box.append(el("div", { class: "insp-head" }, el("span", { class: "kdot" }), el("b", { text: title }), kind ? el("span", { class: "insp-kind", text: kind === "instance" ? "copy here" : kind }) : null,
      el("button", { type: "button", class: "card-x", "aria-label": "Close", text: "\u00d7", onclick: closeInspector })));
    return box;
  }
  async function openInspector(anchor, id) {
    closeInspector();
    const c = await getJson("/api/item?id=" + encodeURIComponent(id));
    if (c.error) { toast(c.error, { err: true }); return; }
    const kind = c.kind || (c.type === "ven" ? "template" : "thing");
    const box = inspectorShell(c.name || "Something", kind);
    const name = el("input", { class: "v2-input", value: c.name || "", "aria-label": "Name" });
    const desc = el("textarea", { class: "v2-input", "aria-label": "Description", placeholder: "What a player reads when they look." });
    desc.value = c.description || "";
    const save = async () => {
      const nm = name.value.trim();
      if (nm && nm !== (c.name || "")) await edit(id, "name", nm, {}, "rename " + (c.name || "") + " as " + nm);
      if (desc.value !== (c.description || "")) await edit(id, "description", desc.value, {}, "describe " + (nm || c.name || ""));
      closeInspector();
    };
    name.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); save(); } });
    const acts = el("div", { class: "insp-acts" }, el("button", { type: "button", class: "v2-btn", text: "Save", onclick: save }));
    if (c.ref && kind !== "place") acts.append(el("button", { type: "button", class: "v2-btn quiet", text: "Put away", title: "Send it to Lost Dept (Undo brings it back)", onclick: () => { closeInspector(); send("despawn " + c.ref); } }));
    if (kind === "place" && sceneNow && sceneNow.place && sceneNow.place.id === id) acts.append(el("button", { type: "button", class: "v2-btn quiet", text: "Start here", title: "New games begin in this place", onclick: () => { closeInspector(); send("start here"); } }));
    acts.append(el("button", { type: "button", class: "v2-btn quiet", text: "Full card", onclick: () => { closeInspector(); openCard(id); } }));
    box.append(el("label", { class: "insp-field" }, el("span", { text: "Name" }), name), el("label", { class: "insp-field" }, el("span", { text: "Description" }), desc), acts);
    placeInspector(box, anchor);
  }
  function openExitInspector(anchor) {
    closeInspector();
    const label = anchor.dataset.exit;
    const box = inspectorShell(label, "exit");
    const nm = el("input", { class: "v2-input", value: label, "aria-label": "Way name" });
    const rename = () => { const v = nm.value.trim(); closeInspector(); if (v && v !== label) send("link rename " + label + " as " + v); };
    nm.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); rename(); } });
    box.append(el("p", { class: "muted2", text: "Leads to " + (anchor.dataset.dest || "somewhere") + "." }),
      el("label", { class: "insp-field" }, el("span", { text: "Way name" }), nm),
      el("div", { class: "insp-acts" },
        el("button", { type: "button", class: "v2-btn", text: "Save", onclick: rename }),
        el("button", { type: "button", class: "v2-btn quiet", text: "Go there", onclick: () => { closeInspector(); send("go " + label); } }),
        el("button", { type: "button", class: "v2-btn quiet", text: "Remove way", onclick: () => { closeInspector(); send("unlink " + label); } })));
    placeInspector(box, anchor);
  }

  /* ── wiring ─────────────────────────────────────────────────────────── */
  document.addEventListener("click", (e) => {
    if (e.target.closest("#inspector")) return;
    const xb = e.target.closest("[data-exit]");
    if (xb && building()) { e.preventDefault(); openExitInspector(xb); return; }
    const t = e.target.closest("[data-card]");
    if (t && t.dataset.card) {
      e.preventDefault();
      if (building() && t.closest("#stage")) openInspector(t, t.dataset.card);
      else openCard(t.dataset.card);
      return;
    }
    if (!e.target.closest("#inspector")) closeInspector();
    const v = e.target.closest(".view-tabs [data-view]");
    if (v) { e.preventDefault(); setView(v.dataset.view); }
  });
  window.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !S.cardId) return;
    if (document.querySelector(".pop:not([hidden])") || !$("reader").hidden) return;
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) && e.target.closest("#card2, #vens2")) return;
    closeCard();
  });

  window.WBS2 = {
    onViz(viz) {
      S.world_bg = (viz && viz["world-bg"]) || "0";
      document.documentElement.dataset.worldBg = S.world_bg;
      refreshInk();
    },
    onScene(scene) {
      S.mode = scene && scene.mode === "play" ? "play" : "studio";
      if (S.mode === "play") closeInspector();
      if (S.mode === "play") { closeCard(); if (S.view !== "room") setView("room", { quiet: true }); }
    },
    onEnter(data) {
      const t = $("v2toast");
      if (t) t.hidden = true;
      S.file = (data && data.file) || "";
      S.home = null; S.vens = null; S.open.clear(); S.filter = ""; S.kind = "all";
      closeCard();
      let view = "home";
      try { view = localStorage.getItem("wbs2.view." + S.file) || "home"; } catch (e) {}
      setView(S.mode === "play" ? "room" : view);
    },
    onShelf() {
      closeCard();
      closeInspector();
      delete document.documentElement.dataset.worldBg;
      S.view = "room";
      $("stage").hidden = false; $("home2").hidden = true; $("vens2").hidden = true;
    },
    afterTurn(line) {
      if (!building()) return;
      if (S.view !== "room" || S.cardId) refreshOpen();
    },
    createFromTool(v) {
      const name = String(v.name || "").trim();
      if (!name) return false;
      write("/api/add", { kind: v.kind || "thing", name: name, subtype: v.subtype || "", description: String(v.desc || "").trim(), parent: v.of || "", place_here: !!v.here }, "create " + (v.kind || "thing") + " " + name + (v.here ? " + place a copy here" : ""));
      return true;
    },
    // for tests and Phase 2
    state: S,
    openCard: openCard,
    openInspector: openInspector,
    setView: setView,
  };
})();
