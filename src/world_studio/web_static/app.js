const room = document.getElementById("room");
const log = document.getElementById("log");
const titleEl = document.getElementById("title");
const placeEl = document.getElementById("place");
const whereEl = document.getElementById("where");
const metaEl = document.getElementById("meta");
const whoEl = document.getElementById("who");
const listsEl = document.getElementById("lists");
const whisperEl = document.getElementById("whisper");
const suggestEl = document.getElementById("suggest");
const form = document.getElementById("prompt");
const input = document.getElementById("cmd");
const reader = document.getElementById("reader");
const readerTitle = document.getElementById("reader-title");
const readerCount = document.getElementById("reader-count");
const readerLeaf = document.getElementById("reader-leaf");

const history = [];
let histAt = 0;
let closed = false;
let leaves = [];
let leafAt = 0;

let vizKeys = [];
function applyViz(viz) {
  if (!viz) return;
  const root = document.documentElement;
  // v2: drop keys the last world set and this one does not (w-bg, …),
  // so a world without BG falls back to the DEX skin again.
  for (const key of vizKeys) if (!(key in viz)) root.style.removeProperty("--" + key);
  for (const [key, value] of Object.entries(viz)) {
    root.style.setProperty("--" + key, value);
  }
  vizKeys = Object.keys(viz);
  if (window.WBS2) window.WBS2.onViz(viz);
}

let sceneNow = null;
const looked = new Set();
const revealed = new Set();
let revealedPlace = "";

function placeKey(scene) {
  if (!scene || !scene.place) return "";
  return (scene.place.name || "") + "\n" + (scene.place.coords || "");
}

const MENTION_SKIP = new Set(["the", "and", "for", "you", "are", "was", "not", "but", "its", "his", "her", "our", "a", "an", "of", "or", "to", "in", "on", "at", "by", "as", "it", "is"]);

function proseHas(name, item) {
  if (item && typeof item.mentioned === "boolean") return item.mentioned;
  const wanted = String(name || "").trim().toLowerCase();
  if (wanted.length < 3) return false;
  const prose = (room.textContent || "").toLowerCase();
  if (prose.includes(wanted)) return true;
  const words = (wanted.match(/[a-z0-9']+/g) || []).filter((word) => word.length >= 3 && !MENTION_SKIP.has(word));
  if (!words.length) return false;
  return words.every((word) => new RegExp("\\b" + word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b").test(prose));
}

function roomOpen(scene) {
  const key = placeKey(scene);
  return !!(key && looked.has(key));
}

function noteLook(line, scene) {
  const text = String(line || "").trim().toLowerCase();
  const looking = text === "look" || text === "l" || text.startsWith("look ") || /^l\s/.test(text);
  if (!looking) return;
  const key = placeKey(scene);
  if (key) looked.add(key);
}

// ── in-room look: what you looked at prints under the prose (and still in the log) ──
const ROOM_LOOK_MAX = 3;
let roomLooks = [];
let roomLookPlace = "";

function lookTarget(line) {
  const text = String(line || "").trim();
  const m = text.match(/^(?:look\s+at|look|l|examine|exam|ex|x)\s+(.+)$/i);
  if (!m) return "";
  return m[1].trim();
}

function sceneCards(scene) {
  const out = [];
  const walk = (items) => {
    for (const item of items || []) {
      out.push(item);
      if (item.items) walk(item.items);
    }
  };
  if (scene) walk([].concat(scene.here || [], scene.bins || [], scene.inventory || []));
  return out;
}

function cardFor(target, scene) {
  const want = String(target || "").trim().toLowerCase();
  if (!want) return null;
  const cards = sceneCards(scene);
  return (
    cards.find((c) => String(c.ref || "").toLowerCase() === want) ||
    cards.find((c) => String(c.name || "").toLowerCase() === want) ||
    null
  );
}

function paintRoomLooks() {
  const box = document.getElementById("roomlook");
  if (!box) return;
  box.replaceChildren();
  box.hidden = !roomLooks.length;
  markLooked();
  roomLooks.forEach((entry, index) => {
    const card = document.createElement("section");
    card.className = "roomlook-entry" + (index ? " older" : "");
    card.dataset.slot = entry.slot || "";
    const head = document.createElement("div");
    head.className = "roomlook-head look-head";
    // the newest look is open; older ones fold to their title (click to bring back)
    const title = document.createElement(index ? "button" : "span");
    title.className = "roomlook-title";
    title.textContent = entry.title;
    if (index) {
      title.type = "button";
      title.title = "Show this look again";
      title.addEventListener("click", (event) => {
        event.preventDefault();
        roomLooks.splice(index, 1);
        roomLooks.unshift(entry);
        paintRoomLooks();
      });
    }
    title.classList.add("look-kicker");
    setPaint(title, entry.slot);
    const peeled = peelLookChrome(entry.html);
    const info = {
      name: entry.title,
      prime: entry.prime || "",
      kind: entry.kind || peeled.kind,
      realm: peeled.realm || entry.realm || "",
      timeline: peeled.timeline || entry.timeline || "",
    };
    const x = document.createElement("button");
    x.type = "button";
    x.className = "roomlook-x";
    x.title = "Close";
    x.setAttribute("aria-label", "Close the look at " + entry.title);
    x.textContent = "\u00d7";
    x.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      roomLooks.splice(index, 1);
      paintRoomLooks();
    });
    appendLookMeta(head, info, title);
    head.append(x);
    const body = document.createElement("div");
    body.className = "roomlook-body prose";
    body.innerHTML = quietPrintout(isPlay() ? playScrub(entry.html) : entry.html);
    card.append(head, body);
    box.append(card);
  });
}

function markLooked() {
  const keys = new Set(roomLooks.map((entry) => entry.key));
  for (const link of room.querySelectorAll("button.plink")) link.classList.toggle("looked", keys.has(link.dataset.ref));
}

function noteRoomLook(line, data) {
  const target = lookTarget(line);
  if (!target || !data || data.book || data.tone === "err" || data.ok === false) return;
  const html = data.html || (data.message ? escapeHtml(data.message) : "");
  if (!html.trim()) return;
  const card = cardFor(target, data.scene || sceneNow);
  const title = card ? card.name : target;
  const key = card ? card.ref : target.toLowerCase();
  roomLooks = roomLooks.filter((entry) => entry.key !== key);
  roomLooks.unshift({ key: key, title: title, slot: card ? card.slot : "", html: html, kind: card ? card.kind : "", prime: card ? primeLabel(card.prime) : "" });
  roomLooks = roomLooks.slice(0, ROOM_LOOK_MAX);
  paintRoomLooks();
}

function renderScene(scene) {
  if (!scene) return;
  sceneNow = scene;
  const nowPlace = placeKey(scene);
  if (nowPlace !== roomLookPlace) {
    roomLookPlace = nowPlace;
    roomLooks = [];
    paintRoomLooks();
  }
  const face = scene.mode === "play" ? "play" : "builder";
  titleEl.textContent = scene.title || "World";
  metaEl.textContent = face;
  document.title = (scene.title || "World") + " \u00b7 WBS";
  const place = scene.place;
  const playing = scene.mode === "play";
  if (place) {
    placeEl.textContent = place.name || "";
    setPaint(placeEl, "c8");
    placeEl.dataset.card = playing ? "" : (place.id || "");
    placeEl.classList.toggle("inspectable", !playing);
    whereEl.textContent = playing ? "" : (place.coords || "");
    room.innerHTML = place.html || "";
    markLooked();
  } else {
    placeEl.textContent = "Nowhere";
    setPaint(placeEl, "");
    whereEl.textContent = "";
    room.innerHTML = '<p class="muted">You are nowhere.</p>';
  }
  whoEl.textContent = scene.who || "";
  setPaint(whoEl, scene.who_slot);
  const play = scene.mode === "play";
  listsEl.replaceChildren();
  if (play) {
    // WBS·J: everything here is a lit word you can click, from the first moment.
    addPlayScene(listsEl, scene);
  } else {
    addSection(listsEl, "Ways", (scene.exits || []).map(buildExitRow));
    // v2: Build shows everything in the room, named in the writing or not.
    addRoomChips(listsEl, scene);
    for (const item of scene.inventory || []) listsEl.append(carriedSentence(item));
  }
  paintWhisper(scene);
  paintSuggest();
  setBuildBar(scene);
  if (window.WBS2) window.WBS2.onScene(scene);
}

function playChip(label, line, echo, slot, kind) {
  const chip = document.createElement("button");
  chip.type = "button";
  chip.className = "play-chip k-" + (kind || "thing");
  chip.dataset.line = line;
  chip.dataset.echo = echo;
  chip.title = echo;
  chip.textContent = label;
  setPaint(chip, slot);
  return chip;
}

function playLine(head, chips) {
  const p = document.createElement("p");
  p.className = "play-line";
  const h = document.createElement("span");
  h.className = "play-head";
  h.textContent = head;
  p.append(h);
  chips.forEach((chip, i) => {
    if (i) p.append(document.createTextNode(" "));
    p.append(chip);
  });
  return p;
}

function itemPlayChips(items, carried) {
  const out = [];
  const walk = (list) => {
    for (const item of list || []) {
      const name = item.name || "something";
      if (carried) {
        // a carried thing: its name looks, and the drop chip beside it puts it down here
        const look = actionOf(item, "Look");
        out.push(playChip(name, look ? look.line : "examine " + name, "look at " + name, item.slot, item.kind));
        const drop = actionOf(item, "Drop");
        out.push(playChip("drop", drop ? drop.line : "drop " + name, "drop " + name, item.slot, "drop"));
      } else if ((item.kind || "") === "person") {
        const talk = actionOf(item, "Talk");
        out.push(playChip(name, talk ? talk.line : "talk " + name, "talk to " + name, item.slot, "person"));
      } else {
        const look = actionOf(item, "Look");
        out.push(playChip(name, look ? look.line : "examine " + name, "look at " + name, item.slot, item.kind));
      }
      walk(item.items);
    }
  };
  walk(items);
  return out;
}

function addPlayScene(target, scene) {
  const all = [].concat(scene.here || [], scene.bins || []);
  const people = itemPlayChips(all.filter((i) => (i.kind || "") === "person"));
  const things = itemPlayChips(all.filter((i) => (i.kind || "") !== "person"));
  const box = document.createElement("div");
  box.className = "play-scene";
  if (people.length) box.append(playLine("Here with you:", people));
  if (things.length) box.append(playLine("You see:", things));
  const ways = (scene.exits || []).map((ex) => playChip(ex.label + (ex.dest ? " \u2192 " + ex.dest : ""), ex.line || "go " + ex.label, "go " + ex.label, ex.slot || "c4", "exit"));
  box.append(ways.length ? playLine("Ways:", ways) : playLine("Ways:", [document.createTextNode("none from here")]));
  const carried = itemPlayChips(scene.inventory || [], true);
  if (carried.length) box.append(playLine("You carry:", carried));
  target.append(box);
}

function buildExitRow(exit) {
  // Build: an exit opens its inspector (go, rename, unlink) instead of walking.
  const row = document.createElement("div");
  row.className = "exit";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "act inspectable";
  button.textContent = exit.label;
  button.dataset.exit = exit.label;
  button.dataset.dest = exit.dest || "";
  button.title = "Edit this way";
  setPaint(button, exit.slot);
  row.append(button);
  if (exit.dest) {
    const dest = document.createElement("span");
    dest.className = "dest";
    dest.textContent = exit.dest;
    setPaint(dest, exit.dest_slot);
    row.append(dest);
  }
  return row;
}

function roomChip(item) {
  const chip = document.createElement("button");
  chip.type = "button";
  chip.className = "room-chip k-" + (item.kind || "thing") + (item.mentioned === false ? " unnamed" : "");
  chip.dataset.card = item.id || "";
  // WBS·K: in Build a chip click opens its small inspector card.
  chip.title = (item.mentioned === false ? "Not mentioned in the prose yet. " : "") + "Click to edit it here";
  const dot = document.createElement("span");
  dot.className = "dot paint " + (item.slot || "c1");
  const name = document.createElement("span");
  name.className = "nm";
  name.textContent = item.name || "Something";
  setPaint(name, item.slot);
  chip.append(dot, name);
  if (item.kind) {
    const kind = document.createElement("span");
    kind.className = "kd";
    kind.textContent = item.kind;
    chip.append(kind);
  }
  return chip;
}

function appendChipTree(parent, item) {
  const group = document.createElement("div");
  group.className = "chip-group";
  group.append(roomChip(item));
  if (item.items && item.items.length) {
    const inner = document.createElement("div");
    inner.className = "chip-inner";
    for (const sub of item.items) appendChipTree(inner, sub);
    group.append(inner);
  }
  parent.append(group);
}

function countUnnamed(items) {
  let n = 0;
  for (const item of items || []) {
    if (item.mentioned === false) n += 1;
    n += countUnnamed(item.items);
  }
  return n;
}

function addRoomChips(target, scene) {
  const all = [].concat(scene.here || [], scene.bins || []);
  if (!all.length) return;
  const h = document.createElement("h2");
  h.textContent = "In this room";
  const unnamed = countUnnamed(all);
  if (unnamed) {
    const note = document.createElement("span");
    note.className = "chip-note";
    note.textContent = unnamed + " not mentioned in the prose (dashed)";
    h.append(note);
  }
  target.append(h);
  const wrap = document.createElement("div");
  wrap.className = "room-chips";
  for (const item of all) appendChipTree(wrap, item);
  target.append(wrap);
}

function paintWhisper(scene) {
  whisperEl.replaceChildren();
  // v2: Build lists every thing on the stage as chips (unnamed ones dashed),
  // so the dim rail list is gone. Play keeps its look-to-reveal rule.
  return;
}

function addSection(target, title, nodes) {
  if (!target || !nodes.length) return;
  const h = document.createElement("h2");
  h.textContent = title;
  target.append(h);
  for (const node of nodes) target.append(node);
}

function exitRow(exit) {
  const row = document.createElement("div");
  row.className = "exit";
  const button = actButton(exit.label, exit.line);
  setPaint(button, exit.slot);
  row.append(button);
  if (exit.dest) {
    const dest = document.createElement("span");
    dest.className = "dest";
    dest.textContent = exit.dest;
    setPaint(dest, exit.dest_slot);
    row.append(dest);
  }
  return row;
}

function actionOf(item, label) {
  return (item.actions || []).find((action) => action.label === label);
}

function nameButton(item) {
  const look = actionOf(item, "Look");
  const button = actButton(item.name || "Something", look ? look.line : "examine " + (item.ref || item.name || ""));
  button.classList.add("name");
  setPaint(button, item.slot);
  return button;
}

function asideActs(item) {
  const acts = ["Open", "Read", "Talk", "Take", "Drop"].map((label) => actionOf(item, label)).filter(Boolean);
  if (!acts.length) return [];
  const nodes = [document.createTextNode(" (")];
  acts.forEach((action, index) => {
    if (index) nodes.push(document.createTextNode(", "));
    nodes.push(actButton(action.label.toLowerCase(), action.line));
  });
  nodes.push(document.createTextNode(")"));
  return nodes;
}

function sentence(bits) {
  const line = document.createElement("p");
  line.className = "presence";
  for (const bit of bits) line.append(bit);
  return line;
}

function listInside(bits, items, one, many) {
  bits.push(document.createTextNode(items.length === 1 ? one : many));
  items.forEach((inner, index) => {
    if (index > 0) bits.push(document.createTextNode(index === items.length - 1 ? (items.length === 2 ? " and " : ", and ") : ", "));
    bits.push(nameButton(inner));
    bits.push(...asideActs(inner));
    if (inner.items && inner.items.length) {
      listInside(bits, inner.items, ", holding ", ", holding ");
    }
  });
}

function hereSentence(item) {
  const bits = [nameButton(item)];
  bits.push(document.createTextNode(" is here"));
  bits.push(...asideActs(item));
  const inside = item.items;
  if (!inside) {
    bits.push(document.createTextNode("."));
    return sentence(bits);
  }
  if (!inside.length) {
    bits.push(document.createTextNode(". Nothing is inside it."));
    return sentence(bits);
  }
  listInside(bits, inside, ". Inside it is ", ". Inside it are ");
  bits.push(document.createTextNode("."));
  return sentence(bits);
}

function carriedSentence(item) {
  const bits = [document.createTextNode("You are carrying "), nameButton(item)];
  bits.push(...asideActs(item));
  const inside = item.items;
  if (inside && inside.length) listInside(bits, inside, ", and inside it is ", ", and inside it are ");
  bits.push(document.createTextNode("."));
  return sentence(bits);
}

function whisperRow(item) {
  const line = document.createElement("p");
  line.className = "whisper-line";
  line.textContent = [item.name, item.kind].filter(Boolean).join("  ");
  return line;
}

function setPaint(el, slot) {
  for (const cls of ["paint", "c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8", "c9"]) {
    el.classList.remove(cls);
  }
  if (slot) el.classList.add("paint", slot);
}

function actButton(label, line) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "act";
  button.textContent = label;
  button.dataset.line = line;
  return button;
}

function appendTurn(line, message, tone, clear, html) {
  if (clear) log.replaceChildren();
  if (!line && !message && !html) return;
  const block = document.createElement("div");
  block.className = "turn";
  if (line) {
    const echo = document.createElement("p");
    echo.className = "echo";
    echo.textContent = "\u203a " + line;
    block.append(echo);
  }
  if (message || html) {
    const reply = document.createElement("p");
    reply.className = "reply" + (tone && tone !== "plain" ? " " + tone : "");
    if (html && isPlay()) html = playScrub(html);
    if (html) {
      const looking = !!lookTarget(line);
      const peeled = peelLookChrome(html);
      const body = quietPrintout(html, looking && !!(peeled.title || peeled.kind));
      if (looking && (peeled.title || peeled.kind)) {
        const target = lookTarget(line);
        const card = cardFor(target, sceneNow);
        reply.innerHTML = lookHeadHtml({
          name: card ? card.name : (peeled.title || target),
          prime: card ? primeLabel(card.prime) : "",
          kind: (card && card.kind) || peeled.kind,
          realm: peeled.realm,
          timeline: peeled.timeline,
          slot: card ? card.slot : "",
        }) + "\n" + body;
      } else {
        reply.innerHTML = body;
      }
    } else reply.textContent = message;
    block.append(reply);
  }
  log.append(block);
  block.scrollIntoView({ block: "end" });
}

function openBook(book) {
  leaves = book.pages || [];
  leafAt = 0;
  readerTitle.textContent = book.name || "Folio";
  reader.hidden = false;
  document.body.classList.add("folio-open");
  showLeaf();
}

function showLeaf() {
  const count = leaves.length;
  readerCount.textContent = count ? leafAt + 1 + " / " + count : "empty";
  if (!count) {
    readerLeaf.innerHTML = '<p class="muted">This folio has no leaves.</p>';
    return;
  }
  const leaf = leaves[leafAt];
  const title = leaf.title
    ? "<h1>" + escapeHtml(leaf.title) + "</h1>"
    : "";
  readerLeaf.innerHTML = title + (leaf.html || "");
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function closeBook() {
  reader.hidden = true;
  document.body.classList.remove("folio-open");
  leaves = [];
  input.focus();
}

let sendChain = Promise.resolve();
function send(line, echo) {
  const text = String(line || "").trim();
  if (!text) return sendChain;
  if (!echo) {
    history.push(text);
    histAt = history.length;
  }
  input.value = "";
  paintSaving(true);
  sendChain = sendChain.then(() => sendNow(text, echo)).catch(() => {}).then(() => paintSaving(false));
  return sendChain;
}

async function sendNow(text, echo) {
  if (closed) return;
  let data;
  try {
    const res = await fetch("/api/turn", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ line: text }),
    });
    data = await res.json();
  } catch (err) {
    appendTurn(echo || text, "The web face stopped.", "err", false);
    closed = true;
    input.disabled = true;
    return;
  }
  const prevScene = sceneNow;
  const low = text.toLowerCase();
  const travel = /^(open|enter|run|use|activate|go|g|logout|logoff|log-out)\b/.test(low);
  const moving = /^(take|get|drop|put|install)\b/.test(low);
  noteLook(text, prevScene);
  if (data.scene && travel) {
    const nextKey = placeKey(data.scene);
    if (nextKey && nextKey !== placeKey(prevScene)) looked.add(nextKey);
  }
  if (data.scene && moving && data.ok !== false) {
    const key = placeKey(data.scene);
    if (key !== revealedPlace) {
      revealed.clear();
      revealedPlace = key;
    }
    const walk = (items) => {
      for (const it of items || []) {
        if (it.id) revealed.add(it.id);
        walk(it.items);
      }
    };
    walk(data.scene.here);
    walk(data.scene.bins);
  }
  applyViz(data.viz);
  renderScene(data.scene);
  noteRoomLook(text, data);
  if (window.WBS2) window.WBS2.afterTurn(text, data);
  const shown = echo || (isPlay() ? playScrub(text).trim() || text : text);
  if (data.error) {
    appendTurn(shown, data.error, "err", false);
  } else if (data.book) {
    appendTurn(shown, "", "plain", data.clear_log);
    openBook(data.book);
  } else {
    let message = data.message || "";
    let html = data.html || "";
    if (!htmlPlain(html) && !message.trim() && !data.clear_log) message = data.ok === false ? "That did not work." : "Done.";
    appendTurn(shown, message, data.tone, data.clear_log, html);
  }
  if (data.closed) {
    await showShelf();
    return;
  }
  if (data.quit) {
    closed = true;
    input.disabled = true;
  }
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-line]");
  if (!button || closed) return;
  event.preventDefault();
  send(button.dataset.line, button.dataset.echo || "");
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  send(input.value);
});

input.addEventListener("input", paintSuggest);

input.addEventListener("keydown", (event) => {
  if (event.key === "Tab" && !suggestEl.hidden) {
    const offer = suggestEl.querySelector("button");
    if (offer) {
      input.value = offer.textContent;
      paintSuggest();
      event.preventDefault();
    }
    return;
  }
  if (event.key === "Enter") {
    event.preventDefault();
    send(input.value);
    return;
  }
  if (event.key === "ArrowUp") {
    if (!history.length) return;
    histAt = Math.max(0, histAt - 1);
    input.value = history[histAt] || "";
    paintSuggest();
    event.preventDefault();
  } else if (event.key === "ArrowDown") {
    if (!history.length) return;
    histAt = Math.min(history.length, histAt + 1);
    input.value = histAt >= history.length ? "" : history[histAt];
    paintSuggest();
    event.preventDefault();
  }
});

document.getElementById("reader-close").addEventListener("click", closeBook);
document.getElementById("reader-prev").addEventListener("click", () => {
  if (leafAt > 0) {
    leafAt -= 1;
    showLeaf();
  }
});
document.getElementById("reader-next").addEventListener("click", () => {
  if (leafAt + 1 < leaves.length) {
    leafAt += 1;
    showLeaf();
  }
});

window.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  const tool = document.getElementById("tool-pop");
  if (tool && !tool.hidden) {
    tool.hidden = true;
    input.focus();
    event.preventDefault();
    return;
  }
  if (reader.hidden) return;
  closeBook();
  event.preventDefault();
});

const PLAY_VERBS = ["paths", "map", "locate", "who", "take ", "drop ", "put ", "examine ", "talk ", "dialogs", "read ", "open ", "lock ", "unlock ", "help", "clear"];
const STUDIO_VERBS = ["dig ", "link ", "unlink ", "@desc ", "start here", "start set ", "rename ", "text log", "create ", "spawn ", "despawn ", "reclaim ", "lost", "elevate ", "instances ", "history ", "retime ", "timeline ", "realm ", "lore", "folio ", "wiki ", "vens", "kinds", "lineage ", "compose ", "portal ", "undo", "consider ", "remember", "research ", "@god "];

function pushLine(lines, line) {
  const text = String(line || "").trim();
  if (text && !lines.includes(text)) lines.push(text);
}

function walkItems(items, fn, parent) {
  for (const item of items || []) {
    fn(item, parent || null);
    if (item.items) walkItems(item.items, fn, item);
  }
}

function offersFor(scene) {
  const lines = [];
  if (!scene) return lines;
  pushLine(lines, "look");
  for (const exit of scene.exits || []) pushLine(lines, exit.line);
  pushLine(lines, "inv");
  const open = roomOpen(scene);
  const visible = (item) => open || proseHas(item.name, item) || (item.id && revealed.has(item.id));
  const things = [];
  walkItems([].concat(scene.here || [], scene.bins || []), (item, parent) => {
    if (item.name && (visible(item) || (parent && visible(parent)))) things.push(item);
  });
  for (const item of scene.inventory || []) things.push(item);
  for (const item of things) if (item.name) pushLine(lines, "look at " + item.name);
  if (scene.mode !== "play") pushLine(lines, "undo");
  return lines;
}

function contextLines(scene) {
  const lines = [];
  if (!scene) return lines;
  const open = roomOpen(scene);
  const visible = (item) => !!(item && item.name && (open || proseHas(item.name, item) || (item.id && revealed.has(item.id))));
  const addFor = (item, parent, parentShown) => {
    if (!item || !item.name) return;
    const shown = open || visible(item) || parentShown;
    if (shown) {
      const openAct = actionOf(item, "Open");
      if (openAct) pushLine(lines, openAct.line);
      else if (item.kind === "bin" || item.kind === "container" || (item.items && item.items.length)) {
        pushLine(lines, "open " + item.name);
        pushLine(lines, "look in " + item.name);
      }
      pushLine(lines, "examine " + item.name);
      const take = actionOf(item, "Take");
      if (take) pushLine(lines, take.line);
      else if (parent) pushLine(lines, "take " + item.name + " from " + parent.name);
      else pushLine(lines, "take " + item.name);
      if (parent) pushLine(lines, "take " + item.name + " from " + parent.name);
      if (item.kind === "person") pushLine(lines, "talk " + item.name);
      if (scene.mode !== "play") {
        pushLine(lines, "despawn " + item.name);
        pushLine(lines, "history " + item.name);
      }
    }
    for (const sub of item.items || []) addFor(sub, item, shown);
  };
  for (const item of scene.here || []) addFor(item, null, false);
  for (const bin of scene.bins || []) addFor(bin, null, false);
  for (const item of scene.inventory || []) {
    if (!item.name) continue;
    pushLine(lines, "drop " + item.name);
    pushLine(lines, "examine " + item.name);
    for (const sub of item.items || []) addFor(sub, item, true);
  }
  return lines;
}

function verbLines(scene) {
  const lines = PLAY_VERBS.slice();
  if (!scene || scene.mode !== "play") lines.push(...STUDIO_VERBS);
  return lines;
}

function paintSuggest() {
  if (!suggestEl || document.body.classList.contains("shelf") || !sceneNow) {
    if (suggestEl) suggestEl.hidden = true;
    return;
  }
  const typed = input.value.trim().toLowerCase();
  let lines = offersFor(sceneNow);
  if (typed) {
    const pool = [];
    for (const line of lines.concat(contextLines(sceneNow), verbLines(sceneNow))) pushLine(pool, line);
    lines = pool.filter((line) => line.toLowerCase().startsWith(typed) && line.toLowerCase() !== typed);
  }
  lines = lines.slice(0, typed ? 8 : 5);
  suggestEl.replaceChildren();
  for (const line of lines) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = line;
    button.addEventListener("click", () => {
      send(line);
    });
    suggestEl.append(button);
  }
  suggestEl.hidden = !lines.length;
}

function enterSession(data) {
  closed = false;
  looked.clear();
  roomLooks = [];
  roomLookPlace = "\u0000";
  input.disabled = false;
  document.body.classList.remove("shelf");
  document.body.classList.add("game");
  applyViz(data.viz);
  renderScene(data.scene);
  log.replaceChildren();
  closeBook();
  input.focus();
  currentFile = data.file || currentFile;
  if (window.WBS2) window.WBS2.onEnter(data);
  if (data.scene && data.scene.mode === "play") playIntro(data.scene);
  input.placeholder = data.scene && data.scene.mode === "play" ? "look, go, take, talk, help \u00b7 Ctrl+B builds" : "look, go, dig, link, help \u00b7 Ctrl+B plays";
}

let currentFile = "";
function playIntro(scene) {
  const block = document.createElement("div");
  block.className = "turn intro";
  const head = document.createElement("p");
  head.className = "reply intro-title";
  head.textContent = scene.title || "A new game";
  const body = document.createElement("p");
  body.className = "reply";
  body.textContent = scene.place ? "Your story begins in " + scene.place.name + ". Click the lit words to look, talk, and move." : "Your story begins.";
  block.append(head, body);
  log.append(block);
}

async function switchFace(toPlay) {
  if (!currentFile || closed) return;
  const body = { name: currentFile, mode: toPlay ? "play" : "studio", continue: false };
  if (toPlay && sceneNow && sceneNow.place) body.from = sceneNow.place.id;
  const data = await postJson("/api/open", body);
  if (data.error) {
    appendTurn("", data.error, "err", false);
    return;
  }
  enterSession(data);
}

function paintSaving(busy) {
  const box = document.getElementById("autosave");
  if (!box) return;
  if (busy) {
    box.textContent = "Saving\u2026";
    box.dataset.state = "busy";
    return;
  }
  const t = new Date();
  box.textContent = "All changes saved \u00b7 " + t.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  box.dataset.state = "saved";
}

window.addEventListener("keydown", (event) => {
  if (!(event.ctrlKey || event.metaKey) || String(event.key).toLowerCase() !== "b") return;
  if (!document.body.classList.contains("game")) return;
  event.preventDefault();
  switchFace(!isPlay());
});

async function showShelf() {
  closePops();
  const res = await fetch("/api/shelf");
  const data = await res.json();
  document.body.classList.add("shelf");
  document.body.classList.remove("game");
  setBuildBar(null);
  document.title = "World Builder Studio";
  titleEl.textContent = "World Builder Studio";
  metaEl.textContent = data.folder || "";
  whoEl.textContent = "";
  const from = document.getElementById("new-from");
  const previous = from.value;
  from.replaceChildren();
  for (const seed of data.seeds || []) {
    const option = document.createElement("option");
    option.value = "seed:" + seed.id;
    option.textContent = seed.label;
    from.append(option);
  }
  if ((data.files || []).length) {
    const group = document.createElement("optgroup");
    group.label = "Copy a file";
    for (const file of data.files) {
      const option = document.createElement("option");
      option.value = "template:" + file.name;
      option.textContent = file.title ? file.title + " \u00b7 " + file.name : file.name;
      group.append(option);
    }
    from.append(group);
  }
  if (previous) from.value = previous;
  shelfFiles = data.files || [];
  fillCovers();
  if (window.WBS2) window.WBS2.onShelf(data);
}

let coverMode = "play";
let shelfFiles = [];

function fileRow(file) {
  const row = document.createElement("div");
  row.className = "file";
  const play = coverMode === "play";
  const cover = document.createElement(play ? "div" : "button");
  cover.className = play ? "cover cover-play" : "cover";
  if (!play) {
    cover.type = "button";
    cover.title = "Open in Builder";
    cover.addEventListener("click", () => openFile(file.name, coverMode, false));
  }
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = file.title || file.name;
  const kind = document.createElement("span");
  kind.className = "kind" + (file.same_title ? " same-title" : "");
  kind.textContent = file.name;
  if (file.same_title) kind.title = "Another file has the same title. This is the file name.";
  cover.append(name, kind);
  if (file.counts) {
    const c = file.counts;
    const stats = document.createElement("span");
    stats.className = "stats";
    const bits = [[c.places, "place", "places"], [c.people, "person", "people"], [c.things, "thing", "things"]]
      .filter(([n]) => n)
      .map(([n, one, many]) => n + " " + (n === 1 ? one : many));
    stats.textContent = (bits.join(" \u00b7 ") || "empty") + (c.primes ? " \u00b7 " + c.primes + " templates" : "");
    cover.append(stats);
  }
  if (file.saved_at) {
    const when = document.createElement("span");
    when.className = "saved";
    const d = new Date(file.saved_at * 1000);
    when.textContent = "saved " + d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
    when.title = d.toLocaleString();
    cover.append(when);
  }
  if (play) {
    const acts = document.createElement("div");
    acts.className = "cover-acts";
    acts.append(modeButton("New Game", file.name, "play", false));
    if (file.save) acts.append(modeButton("Continue", file.name, "play", true));
    cover.append(acts);
  }
  row.append(cover);
  return row;
}

function fillCovers() {
  const list = document.getElementById("file-list");
  list.replaceChildren();
  for (const file of shelfFiles) list.append(fileRow(file));
  if (coverMode === "studio") list.append(newCover());
  if (!shelfFiles.length && coverMode !== "studio") {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No files yet.";
    list.append(empty);
  }
}

function newCover() {
  const row = document.createElement("div");
  row.className = "file";
  const cover = document.createElement("button");
  cover.type = "button";
  cover.className = "cover cover-new";
  cover.title = "New World";
  cover.addEventListener("click", () => document.getElementById("open-new").click());
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = "+";
  cover.append(name);
  row.append(cover);
  return row;
}

function modeButton(label, name, mode, continuePlay) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "act";
  button.textContent = label;
  button.addEventListener("click", () => openFile(name, mode, continuePlay));
  return button;
}

async function postJson(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

function shelfError(text) {
  document.getElementById("shelf-error").textContent = text || "";
}

async function openFile(name, mode, continuePlay) {
  shelfError("");
  const data = await postJson("/api/open", {
    name: name,
    mode: mode,
    continue: continuePlay,
  });
  if (data.error) {
    shelfError(data.error);
    return;
  }
  enterSession(data);
}

function newError(text) {
  let box = document.getElementById("new-error");
  if (!box) {
    box = document.createElement("p");
    box.id = "new-error";
    box.className = "new-error";
    box.setAttribute("role", "alert");
    document.getElementById("new-file").insertBefore(box, document.querySelector("#new-file .acts"));
  }
  box.textContent = text || "";
  box.hidden = !text;
}

async function makeFile(mode) {
  shelfError("");
  newError("");
  const name = document.getElementById("new-name").value.trim();
  if (!name) {
    newError("Type a name for the new world file.");
    document.getElementById("new-name").focus();
    return;
  }
  const choice = document.getElementById("new-from").value;
  const body = { name: name, mode: mode };
  if (choice.startsWith("template:")) body.template = choice.slice("template:".length);
  else body.seed = choice.slice("seed:".length);
  const data = await postJson("/api/files", body);
  if (data.error) {
    newError(data.error);
    document.getElementById("new-name").focus();
    return;
  }
  document.getElementById("new-name").value = "";
  enterSession(data);
}

document.getElementById("make-builder").addEventListener("click", () => makeFile("studio"));
document.getElementById("make-play").addEventListener("click", () => makeFile("play"));
function openHelp() {
  const url = new URL("/help.html", location.href).href;
  const seat = (window.pywebview && window.pywebview.api) || null;
  if (seat && seat.new_window) {
    seat.new_window(url, 960, 720, 640, 480, "WBS manual", "wbs-help");
    return;
  }
  window.open("/help.html", "wbs-help", "width=960,height=720");
}
document.getElementById("help-open").addEventListener("click", openHelp);
document.getElementById("files").addEventListener("click", async () => {
  await postJson("/api/close", {});
  await showShelf();
});
document.getElementById("new-file").addEventListener("submit", (event) => {
  event.preventDefault();
  makeFile("studio");
});

function closePops() {
  for (const pop of document.querySelectorAll(".pop")) pop.hidden = true;
}
function openPop(id) {
  closePops();
  shelfError("");
  document.getElementById(id).hidden = false;
}
function openCovers(mode) {
  coverMode = mode;
  document.getElementById("load-head").textContent = mode === "studio" ? "Build" : "Play";
  fillCovers();
  openPop("load-pop");
}
document.getElementById("open-play").addEventListener("click", () => openCovers("play"));
document.getElementById("open-build").addEventListener("click", () => openCovers("studio"));
document.getElementById("open-new").addEventListener("click", () => {
  openPop("new-pop");
  document.getElementById("new-name").focus();
});
for (const pop of document.querySelectorAll(".pop")) {
  pop.addEventListener("click", (event) => {
    if (event.target === pop || event.target.classList.contains("pop-close")) pop.hidden = true;
  });
}
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && document.body.classList.contains("shelf")) closePops();
});

function setBuildBar(scene) {
  const build = !!(scene && scene.mode !== "play" && document.body.classList.contains("game"));
  document.body.classList.toggle("build", build);
  document.getElementById("tools").hidden = !build;
  if (!build) {
    closeToolGroups();
    document.getElementById("tool-pop").hidden = true;
  }
}

function oneLine(text) {
  return String(text || "").replace(/\s+/g, " ").trim();
}

function descText(text) {
  return String(text || "").replace(/\r\n/g, "\n").replace(/\n/g, "\\n").trim();
}

const DIG_KINDS = [
  ["place", "Place"],
  ["bin", "Bin"],
  ["thing", "Thing"],
  ["person", "Person"],
  ["folio", "Folio"],
  ["symbol", "Symbol"],
  ["sense", "Sense"],
  ["event", "Event"],
];
// Create defaults to Thing (most new primes are things, not places).
const CREATE_KINDS = [DIG_KINDS[2]].concat(DIG_KINDS.filter((row) => row[0] !== "thing"));

function sceneChoices(kind, source) {
  const scene = sceneNow || {};
  const lists = source === "inv" ? [scene.inventory] : source === "here" ? [scene.here] : [scene.here, scene.inventory];
  const rows = [];
  for (const list of lists) {
    for (const item of list || []) {
      if (!item || !item.name) continue;
      if (kind && item.kind !== kind) continue;
      if (!rows.some((row) => row[0] === item.name)) rows.push([item.name, item.name]);
    }
  }
  return rows;
}

function choiceOrText(name, label, rows, placeholder) {
  if (rows.length) return { name: name, label: label, type: "select", options: rows };
  return { name: name, label: label, placeholder: placeholder || "" };
}

function layerTool(kind, title) {
  return {
    title: title,
    note: "List shows what exists. Create makes one. Assign and Clear act on this place.",
    fields: () => [
      { name: "how", label: "Do", type: "select", options: [
        ["list", "List"],
        ["create", "Create"],
        ["set", "Assign here"],
        ["clear", "Clear here"],
      ] },
      { name: "name", label: "Name", show: (v) => v.how === "create" || v.how === "set" },
      { name: "desc", label: "Description", type: "textarea", show: (v) => v.how === "create" },
    ],
    line(v) {
      if (v.how === "clear") return kind + " clear";
      if (v.how !== "create" && v.how !== "set") return kind;
      const name = oneLine(v.name);
      if (!name) return "";
      if (v.how === "set") return kind + " set " + name;
      const desc = descText(v.desc);
      return desc ? kind + " create " + name + " | " + desc : kind + " create " + name;
    },
  };
}

const LINK_TYPES = [
  ["spatial", "Spatial"],
  ["dimensional", "Dimensional"],
  ["temporal", "Temporal"],
  ["narrative", "Narrative"],
  ["conditional", "Conditional"],
];

// WBS·K: pickers read the world's own lists, so nobody types names or ids.
const pickLists = { places: [], primes: [], folios: [], copies: [], lost: [] };
async function refreshPickLists() {
  if (!document.body.classList.contains("build")) return;
  try {
    const res = await fetch("/api/vens", { cache: "no-store" });
    const data = await res.json();
    if (!data || data.error) return;
    const rows = data.rows || [];
    const here = sceneNow && sceneNow.place ? sceneNow.place.id : "";
    const places = [];
    const folios = [];
    const copies = [];
    const lost = [];
    const nameCount = {};
    for (const r of rows) for (const c of r.copies || []) nameCount[c.name.toLowerCase()] = (nameCount[c.name.toLowerCase()] || 0) + 1;
    for (const r of rows) {
      for (const c of r.copies || []) {
        // unique names go by name (works with any engine); twins go by id
        const key = nameCount[c.name.toLowerCase()] > 1 ? c.id : c.name;
        if (r.kind === "place" && c.id !== here) places.push([key, c.name + (nameCount[c.name.toLowerCase()] > 1 ? " (" + (c.ref || c.id.slice(-6)) + ")" : "")]);
        if (r.kind === "folio" || r.kind === "book") folios.push([key, c.name + (c.where ? " \u00b7 " + c.where : "")]);
        if (r.kind !== "realm" && r.kind !== "timeline" && !r.you) copies.push([c.ref || key, c.name + " \u00b7 copy" + (c.where ? " \u00b7 " + c.where : "")]);
        if (/\bLost Dept\b/.test(c.where || "")) lost.push([key, c.name]);
      }
    }
    pickLists.places = places;
    pickLists.folios = folios;
    pickLists.copies = copies;
    pickLists.lost = lost;
    pickLists.primes = rows.filter((r) => r.code && !r.you && r.kind !== "realm" && r.kind !== "timeline").map((r) => [r.code, r.name + " \u00b7 " + r.kind]);
  } catch (err) {}
}

function pickOrText(name, label, rows, placeholder) {
  if (rows && rows.length) return { name: name, label: label, type: "select", options: rows };
  return { name: name, label: label, placeholder: placeholder || "" };
}

const TOOLS = {
  dig: {
    title: "Dig",
    note: "A place stands on its own, and you link it after. Anything else lands on the floor here.",
    fields: () => [
      { name: "kind", label: "Kind", type: "select", options: DIG_KINDS },
      { name: "subtype", label: "Subtype", placeholder: "optional, like app" },
      { name: "name", label: "Name" },
      { name: "desc", label: "Description", type: "textarea" },
      { name: "realm", label: "Realm", placeholder: "optional", show: (v) => v.kind === "place" },
      { name: "timeline", label: "Timeline", placeholder: "optional", show: (v) => v.kind === "place" },
    ],
    line(v) {
      const name = oneLine(v.name);
      if (!name) return "";
      const kind = v.kind || "place";
      const sub = oneLine(v.subtype).replace(/\//g, "");
      if (kind === "place") {
        let line = sub ? "dig place/" + sub : "dig";
        line += " " + name;
        const realm = oneLine(v.realm);
        const timeline = oneLine(v.timeline);
        if (realm) line += " realm " + realm;
        if (timeline) line += " timeline " + timeline;
        const pdesc = descText(v.desc);
        if (pdesc) line += " | " + pdesc;
        return line;
      }
      const head = sub ? kind + "/" + sub : kind;
      let line = "dig " + head + " " + name;
      const desc = descText(v.desc);
      if (desc) line += " | " + desc;
      return line;
    },
  },
  link: {
    title: "Link",
    note: "The place has to exist already. Both writes the way back with the same name.",
    fields: () => [
      { name: "label", label: "Exit", placeholder: "north, or the garden door" },
      pickOrText("place", "To", pickLists.places, "no other places yet: dig one first"),
      { name: "type", label: "Type", type: "select", options: LINK_TYPES },
      { name: "both", label: "Both ways", type: "check" },
    ],
    line(v) {
      const label = oneLine(v.label);
      const place = oneLine(v.place);
      if (!label || !place) return "";
      let line = "link " + label + " -> " + place;
      if (v.type && v.type !== "spatial") line += " " + v.type;
      if (v.both) line += " both";
      return line;
    },
  },
  unlink: {
    title: "Unlink",
    note: "Removes a path from this place.",
    fields: () => {
      const exits = (sceneNow && sceneNow.exits) || [];
      if (!exits.length) return [{ name: "label", label: "Exit", placeholder: "no paths from here yet" }];
      return [
        { name: "label", label: "Exit", type: "select", options: exits.map((e) => [e.label, e.label]) },
        { name: "both", label: "Also the way back", type: "check" },
      ];
    },
    line(v) {
      const label = oneLine(v.label);
      if (!label) return "";
      return "unlink " + label + (v.both ? " both" : "");
    },
  },
  desc: {
    title: "Describe",
    note: "Opens the writing that is already here. Change it, then save. Title, Head, and Small set the size. A color paints the words you have selected.",
    fields: () => [
      { name: "on", label: "On", type: "select", options: subjectChoices },
      { name: "text", label: "Page", type: "studio", follow: "on", source: (v) => pageSource(v.on) },
    ],
    line(v) {
      const on = oneLine(v.on);
      const text = descText(v.text);
      const had = descText(pageSource(on));
      if (!text && !had) return "";
      const bits = ["@desc"];
      if (on) bits.push("on " + on);
      bits.push(text ? "studio | " + text : "clear");
      return bits.join(" ");
    },
  },
  start: {
    title: "Start",
    note: "Where a new game begins. A play save you already have stays as it is.",
    fields: () => [
      { name: "how", label: "Set", type: "select", options: [
        ["here", "This place"],
        ["set", "A named place"],
        ["clear", "Clear"],
      ] },
      { name: "place", label: "Place", show: (v) => v.how === "set" },
    ],
    line(v) {
      if (v.how === "clear") return "start clear";
      if (v.how !== "set") return "start here";
      const place = oneLine(v.place);
      if (!place) return "";
      return "start set " + place;
    },
  },
  rename: {
    title: "Rename",
    note: "Retitle this place, or a thing that is here.",
    fields: () => [
      choiceOrText("who", "What", [["here", "This place"]].concat(sceneChoices()), "here, or a name"),
      { name: "title", label: "New title" },
    ],
    line(v) {
      const who = oneLine(v.who);
      const title = oneLine(v.title);
      if (!who || !title) return "";
      return "rename " + who + " as " + title;
    },
  },
  text: {
    title: "Text",
    note: "The log of editor saves. Show and Restore need the revision id from the log.",
    fields: () => [
      { name: "how", label: "Do", type: "select", options: [
        ["log", "Log"],
        ["desc", "Description log"],
        ["lore", "Lore log"],
        ["show", "Show a revision"],
        ["restore", "Restore a revision"],
      ] },
      { name: "on", label: "On", placeholder: "optional", show: (v) => v.how === "log" },
      { name: "id", label: "Revision", show: (v) => v.how === "show" || v.how === "restore" },
    ],
    line(v) {
      if (v.how === "desc") return "text log desc";
      if (v.how === "lore") return "text log lore";
      if (v.how === "show" || v.how === "restore") {
        const id = oneLine(v.id);
        return id ? "text " + v.how + " " + id : "";
      }
      const on = oneLine(v.on);
      return on ? "text log on " + on : "text log";
    },
  },
  create: {
    title: "Create",
    note: "A new template. Tick the box to put one copy of it in this room too.",
    submit: (v) => window.WBS2 && window.WBS2.createFromTool(v),
    fields: () => [
      { name: "kind", label: "Kind", type: "select", options: CREATE_KINDS },
      { name: "here", label: "Place a copy here too", type: "check", checked: true },
      { name: "subtype", label: "Subtype", placeholder: "optional" },
      { name: "name", label: "Name" },
      { name: "desc", label: "Description", type: "textarea" },
      { name: "of", label: "Of", placeholder: "optional parent" },
    ],
    line(v) {
      const name = oneLine(v.name);
      if (!name) return "";
      const kind = v.kind || "thing";
      const sub = oneLine(v.subtype).replace(/\//g, "");
      const head = sub ? kind + "/" + sub : kind;
      let line = "create " + head + " " + name;
      const desc = descText(v.desc);
      if (desc) line += " | " + desc;
      const of = oneLine(v.of);
      if (of) line += " of " + of;
      if (v.here) line += "  +  spawn it here";
      return line;
    },
  },
  spawn: {
    title: "Copy here",
    note: "Puts a copy of a template here. Things land in this room. A place stands free, and you link it after.",
    fields: () => [
      pickOrText("ven", "Template", pickLists.primes, "no templates yet"),
      { name: "title", label: "Name this copy", placeholder: "optional" },
    ],
    line(v) {
      const ven = oneLine(v.ven);
      if (!ven) return "";
      const title = oneLine(v.title);
      return title ? "spawn " + ven + " as " + title : "spawn " + ven;
    },
  },
  despawn: {
    title: "Put away",
    note: "Sends it to Lost Dept. It is not deleted.",
    fields: () => [choiceOrText("name", "Thing", sceneChoices(), "its name")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "despawn " + name : "";
    },
  },
  reclaim: {
    title: "Reclaim",
    note: "Pulls a lost thing into what you carry. Lost lists the department.",
    fields: () => [pickOrText("name", "Thing", pickLists.lost, "nothing in Lost Dept")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "reclaim " + name : "";
    },
  },
  lost: {
    title: "Lost",
    note: "Lists what is shelved in Lost Dept.",
    fields: () => [],
    line() { return "lost"; },
  },
  elevate: {
    title: "Elevate",
    note: "This copy becomes its own template. A new name is optional.",
    fields: () => [
      choiceOrText("name", "Thing", sceneChoices(), "its name"),
      { name: "title", label: "New prime", placeholder: "optional" },
    ],
    line(v) {
      const name = oneLine(v.name);
      if (!name) return "";
      const title = oneLine(v.title);
      return title ? "elevate " + name + " as " + title : "elevate " + name;
    },
  },
  take: {
    title: "Take",
    note: "From the floor, or out of something here.",
    fields: () => [
      choiceOrText("thing", "Thing", sceneChoices(null, "here"), "its name"),
      { name: "from", label: "From", placeholder: "optional" },
    ],
    line(v) {
      const thing = oneLine(v.thing);
      if (!thing) return "";
      const from = oneLine(v.from);
      return from ? "take " + thing + " from " + from : "take " + thing;
    },
  },
  drop: {
    title: "Drop",
    note: "Puts a carried thing on the floor here.",
    fields: () => [choiceOrText("name", "Thing", sceneChoices(null, "inv"), "what you carry")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "drop " + name : "";
    },
  },
  put: {
    title: "Put",
    note: "Into a bin, onto something, or toward a nearby place.",
    fields: () => [
      choiceOrText("thing", "Thing", sceneChoices(), "its name"),
      { name: "prep", label: "How", type: "select", options: [["in", "In"], ["on", "On"]] },
      { name: "target", label: "Where" },
    ],
    line(v) {
      const thing = oneLine(v.thing);
      const target = oneLine(v.target);
      if (!thing || !target) return "";
      return "put " + thing + " " + (v.prep === "on" ? "on" : "in") + " " + target;
    },
  },
  who: {
    title: "Who",
    note: "People in this place.",
    fields: () => [],
    line() { return "who"; },
  },
  talk: {
    title: "Talk",
    note: "In Build, you write the lines until /fin.",
    fields: () => [choiceOrText("name", "Person", sceneChoices("person"), "their name")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "talk " + name : "";
    },
  },
  lore: {
    title: "Lore",
    note: "Opens a page already written here. Pick another entry, or New, to write a different one.",
    fields: () => [
      { name: "on", label: "On", type: "select", options: subjectChoices },
      { name: "entry", label: "Entry", type: "select", follow: "on", options: loreChoices },
      { name: "title", label: "Title", follow: "entry", source: (v) => lorePage(v.on, v.entry).title },
      { name: "body", label: "Page", type: "studio", follow: "entry", source: (v) => lorePage(v.on, v.entry).source },
    ],
    line(v) {
      const on = oneLine(v.on);
      const title = oneLine(v.title);
      const body = descText(v.body);
      if (!body) return "";
      if (!v.entry || v.entry === "__new__") {
        const head = on ? "lore on " + on + " add" : "lore add";
        return title ? head + " studio | " + title + " | " + body : head + " studio | " + body;
      }
      return "lore edit " + v.entry + " | " + title + " | studio | " + body;
    },
  },
  folio: {
    title: "Folio",
    note: "Opens the folio so you can read it.",
    fields: () => [pickOrText("name", "Folio", pickLists.folios, "no folios yet")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "read " + name : "read";
    },
  },
  timeline: layerTool("timeline", "Timeline"),
  realm: layerTool("realm", "Realm"),
  vens: {
    title: "Templates",
    note: "Lists every template.",
    fields: () => [],
    line() { return "vens"; },
  },
  kinds: {
    title: "Kinds",
    note: "Lists the root kinds.",
    fields: () => [],
    line() { return "kinds"; },
  },
  instances: {
    title: "Copies",
    note: "Every copy of one template.",
    fields: () => [pickOrText("name", "Template", pickLists.primes, "its name")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "instances " + name : "";
    },
  },
  history: {
    title: "History",
    note: "The story-when life of a thing.",
    fields: () => [choiceOrText("name", "Thing", sceneChoices(), "its name")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "history " + name : "";
    },
  },
  lineage: {
    title: "Lineage",
    note: "Parent and children of a prime or a thing.",
    fields: () => [pickOrText("name", "Name", pickLists.primes.concat(pickLists.copies), "a template or copy")],
    line(v) {
      const name = oneLine(v.name);
      return name ? "lineage " + name : "";
    },
  },
};

let toolRows = [];

function toolValues() {
  const values = {};
  for (const row of toolRows) {
    const el = row.input;
    if (row.field.type === "check") values[row.field.name] = el.checked;
    else if (row.field.type === "studio") values[row.field.name] = studioSource(el);
    else values[row.field.name] = el.value;
  }
  return values;
}

function slotOf(node) {
  if (!node || !node.classList) return "";
  for (const name of node.classList) if (/^c[1-9]$/.test(name)) return name;
  return "";
}

function allCards() {
  const scene = sceneNow || {};
  const out = [];
  for (const item of scene.here || []) out.push(item);
  for (const item of scene.inventory || []) out.push(item);
  for (const bin of scene.bins || []) for (const item of bin.items || []) out.push(item);
  return out;
}

function subjectOf(name) {
  if (!name) return (sceneNow && sceneNow.place) || null;
  return allCards().find((item) => item.name === name) || null;
}

function subjectChoices() {
  const rows = [["", "This place"]];
  const seen = new Set();
  for (const item of allCards()) {
    if (!item.name || seen.has(item.name)) continue;
    seen.add(item.name);
    rows.push([item.name, item.name]);
  }
  return rows;
}

function pageSource(name) {
  const subject = subjectOf(name);
  return (subject && subject.source) || "";
}

function loreChoices(values) {
  const subject = subjectOf(values.on);
  const pages = ((subject && subject.lore) || []).slice().reverse();
  const rows = pages.map((page) => [page.id, page.title || "Untitled"]);
  rows.push(["__new__", "New"]);
  return rows;
}

function lorePage(name, id) {
  const subject = subjectOf(name);
  const hit = ((subject && subject.lore) || []).find((page) => page.id === id);
  return hit || { title: "", source: "" };
}

function inlineNodes(text) {
  const nodes = [];
  const pattern = /\{(c[1-9])\}([\s\S]*?)\{\/\}|\*\*([\s\S]+?)\*\*|_([^_\n]+)_/gi;
  let last = 0;
  let match = pattern.exec(text);
  while (match) {
    if (match.index > last) nodes.push(document.createTextNode(text.slice(last, match.index)));
    if (match[1]) {
      const span = document.createElement("span");
      span.className = "paint " + match[1].toLowerCase();
      span.append(...inlineNodes(match[2]));
      nodes.push(span);
    } else if (match[3] != null) {
      const strong = document.createElement("strong");
      strong.append(...inlineNodes(match[3]));
      nodes.push(strong);
    } else {
      const em = document.createElement("em");
      em.textContent = match[4];
      nodes.push(em);
    }
    last = match.index + match[0].length;
    match = pattern.exec(text);
  }
  if (last < text.length) nodes.push(document.createTextNode(text.slice(last)));
  return nodes;
}

function fillStudio(page, source) {
  page.replaceChildren();
  const text = String(source || "").replace(/\r\n/g, "\n").replace(/_([^_\n]*?\S)[ \t]+_(?=\w)/g, "_$1_ ");
  if (!text.trim()) return;
  for (const line of text.split("\n")) {
    let rest = line;
    let tag = "p";
    const heading = /^(#{1,3})\s+(.*)$/.exec(rest);
    if (heading) {
      tag = "h" + heading[1].length;
      rest = heading[2];
    }
    const block = document.createElement(tag);
    const nodes = inlineNodes(rest);
    if (nodes.length) block.append(...nodes);
    page.append(block);
  }
}

function fieldOptions(field, values) {
  return typeof field.options === "function" ? field.options(values) : (field.options || []);
}

function syncLinked(changedName) {
  let values = toolValues();
  for (const row of toolRows) {
    if (row.field.type !== "select" || typeof row.field.options !== "function") continue;
    if (changedName && row.field.follow !== changedName) continue;
    const options = fieldOptions(row.field, values);
    const keep = row.input.value;
    row.input.replaceChildren();
    for (const [value, label] of options) {
      const opt = document.createElement("option");
      opt.value = value;
      opt.textContent = label;
      row.input.append(opt);
    }
    const still = [...row.input.options].some((opt) => opt.value === keep);
    if (!still) row.input.value = options.length ? options[0][0] : "";
  }
  values = toolValues();
  for (const row of toolRows) {
    if (typeof row.field.source !== "function") continue;
    if (changedName && row.field.follow !== changedName) continue;
    const next = row.field.source(values) || "";
    if (row.field.type === "studio") fillStudio(row.input, next);
    else row.input.value = next;
  }
  if (changedName === "on") syncLinked("entry");
}

function studioSource(root) {
  const markOf = (node) => {
    if (node.nodeName === "STRONG" || node.nodeName === "B") return "**";
    if (node.nodeName === "EM" || node.nodeName === "I") return "_";
    return "";
  };
  const inline = (node) => {
    let out = "";
    for (const child of node.childNodes) {
      if (child.nodeType === 3) {
        out += child.textContent.replace(/\u00a0/g, " ");
        continue;
      }
      if (child.nodeName === "BR") {
        out += "\n";
        continue;
      }
      const slot = slotOf(child);
      const mark = markOf(child);
      const wrapped = (body, open, close) => {
        const lead = (body.match(/^\s*/) || [""])[0];
        const trail = (body.match(/\s*$/) || [""])[0];
        const core = body.slice(lead.length, body.length - trail.length);
        return lead + (core ? open + core + close : "") + trail;
      };
      if (slot) out += wrapped(inline(child), "{" + slot + "}", "{/}");
      else if (mark) {
        const paint = child.childNodes.length === 1 ? child.firstChild : null;
        const innerSlot = slotOf(paint);
        if (innerSlot) out += wrapped(inline(paint), "{" + innerSlot + "}" + mark, mark + "{/}");
        else out += wrapped(inline(child), mark, mark);
      } else out += inline(child);
    }
    return out;
  };
  const prefix = (node) => {
    if (node.nodeName === "H1") return "# ";
    if (node.nodeName === "H2") return "## ";
    if (node.nodeName === "H3") return "### ";
    return "";
  };
  const blocks = [...root.childNodes].filter((node) => node.nodeType === 1 && /^(P|DIV|H1|H2|H3)$/.test(node.nodeName));
  if (!blocks.length) return inline(root).trim();
  return [...root.childNodes].map((node) => {
    if (node.nodeType === 3) return node.textContent.trim();
    if (node.nodeType !== 1) return "";
    return prefix(node) + inline(node).replace(/\n+/g, " ").trim();
  }).filter((line, index, all) => line || all[index - 1]).join("\n").trim();
}

function paintSelection(slot) {
  const sel = window.getSelection();
  if (!sel || !sel.rangeCount || sel.isCollapsed) return;
  const range = sel.getRangeAt(0);
  const span = document.createElement("span");
  span.className = "paint " + slot;
  span.append(range.extractContents());
  range.insertNode(span);
  sel.removeAllRanges();
  const next = document.createRange();
  next.selectNodeContents(span);
  sel.addRange(next);
}

function paintStudio(field) {
  const box = document.createElement("div");
  box.className = "studio";
  const bar = document.createElement("div");
  bar.className = "studio-bar";
  const tools = [
    ["Title", "h1"],
    ["Head", "h2"],
    ["Small", "h3"],
  ];
  for (const [label, block] of tools) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.dataset.block = block;
    bar.append(button);
  }
  for (const [label, mark] of [["Bold", "bold"], ["Italic", "italic"]]) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.dataset.mark = mark;
    bar.append(button);
  }
  for (let n = 1; n <= 9; n += 1) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "swatch c" + n;
    button.dataset.slot = "c" + n;
    button.title = "C" + n;
    button.setAttribute("aria-label", "Color C" + n);
    bar.append(button);
  }
  const page = document.createElement("div");
  page.className = "studio-page prose";
  page.contentEditable = "true";
  page.spellcheck = true;
  page.setAttribute("role", "textbox");
  page.setAttribute("aria-multiline", "true");
  page.dataset.placeholder = field.placeholder || "Write the page";
  page.addEventListener("input", () => refreshTool());
  bar.addEventListener("mousedown", (event) => event.preventDefault());
  bar.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    page.focus();
    if (button.dataset.block) document.execCommand("formatBlock", false, button.dataset.block);
    else if (button.dataset.mark) document.execCommand(button.dataset.mark, false, null);
    else if (button.dataset.slot) paintSelection(button.dataset.slot);
    refreshTool();
  });
  box.append(bar, page);
  return { box, page };
}

function paintTool(spec) {
  const fields = document.getElementById("tool-fields");
  fields.replaceChildren();
  toolRows = [];
  for (const field of spec.fields()) {
    const wrap = document.createElement(field.type === "studio" ? "div" : "label");
    wrap.className = "field" + (field.type === "check" ? " check" : "");
    const caption = document.createElement("span");
    caption.textContent = field.label;
    let input;
    if (field.type === "studio") {
      const studio = paintStudio(field);
      wrap.append(caption, studio.box);
      fields.append(wrap);
      toolRows.push({ field, wrap, input: studio.page });
      continue;
    }
    if (field.type === "select") {
      input = document.createElement("select");
      input.className = "tool-input";
      for (const [value, label] of fieldOptions(field, {})) {
        const opt = document.createElement("option");
        opt.value = value;
        opt.textContent = label;
        input.append(opt);
      }
    } else if (field.type === "textarea") {
      input = document.createElement("textarea");
      input.className = "tool-input";
      input.rows = 5;
    } else if (field.type === "check") {
      input = document.createElement("input");
      input.type = "checkbox";
      if (field.checked) input.checked = true;
    } else {
      input = document.createElement("input");
      input.className = "tool-input";
      input.placeholder = field.placeholder || "";
      input.autocomplete = "off";
      input.spellcheck = false;
    }
    input.name = field.name;
    if (field.type === "check") wrap.append(input, caption);
    else wrap.append(caption, input);
    fields.append(wrap);
    toolRows.push({ field, wrap, input });
  }
  syncLinked(null);
  refreshTool();
  const first = toolRows.find((row) => !row.wrap.hidden && row.field.type !== "check");
  if (first) first.input.focus();
}

function refreshTool() {
  const spec = TOOLS[document.getElementById("tool-form").dataset.tool];
  if (!spec) return;
  const values = toolValues();
  for (const row of toolRows) row.wrap.hidden = row.field.show ? !row.field.show(values) : false;
  const line = spec.line(values);
  const preview = document.getElementById("tool-line");
  preview.textContent = line ? "\u203a " + line : "Fill in what the command needs.";
  preview.classList.toggle("ready", !!line);
  document.getElementById("tool-run").disabled = !line;
}

async function openTool(id, preset) {
  const spec = TOOLS[id];
  if (!spec) return;
  await refreshPickLists();
  document.getElementById("tool-head").textContent = spec.title;
  const note = document.getElementById("tool-note");
  note.textContent = spec.note || "";
  note.hidden = !spec.note;
  document.getElementById("tool-form").dataset.tool = id;
  closePops();
  document.getElementById("tool-pop").hidden = false;
  paintTool(spec);
  if (preset) {
    for (const row of toolRows) if (row.field.name in preset) row.input.value = preset[row.field.name];
    syncLinked(null);
    refreshTool();
    const first = toolRows.find((row) => !row.wrap.hidden && row.field.type !== "check" && row.field.type !== "select");
    if (first) first.input.focus();
  }
}

// WBS·K quick bar, Undo, Play from here
document.getElementById("tools").addEventListener("click", (event) => {
  const quick = event.target.closest("[data-quick]");
  if (quick) {
    event.preventDefault();
    const kind = quick.dataset.quick;
    if (kind === "exit") openTool("link");
    else openTool("dig", { kind: kind });
    return;
  }
  if (event.target.closest("#undo-btn")) { event.preventDefault(); send("undo"); return; }
  if (event.target.closest("#play-here")) { event.preventDefault(); switchFace(true); }
});

function closeToolGroups() {
  for (const group of document.querySelectorAll("#tools .tool-group")) {
    group.classList.remove("is-open", "is-held");
    group.querySelector(".tool-group-name").setAttribute("aria-expanded", "false");
  }
}

function openToolGroup(group, hold) {
  for (const other of document.querySelectorAll("#tools .tool-group")) {
    const on = other === group;
    other.classList.toggle("is-open", on);
    other.classList.toggle("is-held", on && hold);
    other.querySelector(".tool-group-name").setAttribute("aria-expanded", on ? "true" : "false");
  }
}

const toolNav = document.getElementById("tools");
toolNav.addEventListener("pointerover", (event) => {
  const group = event.target.closest(".tool-group");
  if (!group) return;
  const held = toolNav.querySelector(".tool-group.is-held");
  if (held === group) return;
  openToolGroup(group, false);
});
toolNav.addEventListener("pointerleave", () => {
  if (!toolNav.querySelector(".tool-group.is-held")) closeToolGroups();
});
toolNav.addEventListener("focusin", (event) => {
  const group = event.target.closest(".tool-group");
  if (!group) return;
  openToolGroup(group, group.classList.contains("is-held"));
});
toolNav.addEventListener("focusout", (event) => {
  if (toolNav.contains(event.relatedTarget)) return;
  if (!toolNav.querySelector(".tool-group.is-held")) closeToolGroups();
});
toolNav.addEventListener("click", (event) => {
  const name = event.target.closest(".tool-group-name");
  if (name) {
    const group = name.closest(".tool-group");
    if (group.classList.contains("is-held")) closeToolGroups();
    else openToolGroup(group, true);
    return;
  }
  const button = event.target.closest("[data-tool]");
  if (!button) return;
  closeToolGroups();
  openTool(button.dataset.tool);
});
document.addEventListener("pointerdown", (event) => {
  if (!toolNav.contains(event.target)) closeToolGroups();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeToolGroups();
});

document.getElementById("tool-fields").addEventListener("input", refreshTool);
document.getElementById("tool-fields").addEventListener("change", (event) => {
  const row = toolRows.find((item) => item.input === event.target);
  if (row && row.field.type === "select") syncLinked(row.field.name);
  refreshTool();
});

document.getElementById("tool-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const spec = TOOLS[event.currentTarget.dataset.tool];
  const line = spec && spec.line(toolValues());
  if (!line) return;
  document.getElementById("tool-pop").hidden = true;
  if (spec.submit) {
    // v2: forms that need more than one verb (Create + place a copy) go
    // through the JSON API; the reply still lands in the log.
    const handled = spec.submit(toolValues());
    if (handled) { input.focus(); return; }
  }
  send(line);
  input.focus();
});

async function boot() {
  const res = await fetch("/api/shelf");
  const shelf = await res.json();
  if (shelf.open) {
    const state = await fetch("/api/state");
    const data = await state.json();
    if (data.scene) {
      enterSession(data);
      return;
    }
  }
  await showShelf();
}

boot();

// Bet menu: one small menu for both bets. Add items to BET_ITEMS.
const betMenu = document.getElementById("betmenu");
const deckApi = () => (window.pywebview && window.pywebview.api) || null;

async function restartServer() {
  betMenu.replaceChildren(Object.assign(document.createElement("p"), { className: "bet-note", textContent: "Restarting…" }));
  betMenu.hidden = false;
  try { await fetch("/api/restart", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }); } catch (err) {}
  await new Promise((r) => setTimeout(r, 800));
  for (let i = 0; i < 60; i++) {
    try {
      const res = await fetch("/api/health", { cache: "no-store" });
      if (res.ok) { window.location.reload(); return; }
    } catch (err) {}
    await new Promise((r) => setTimeout(r, 500));
  }
  window.location.reload();
}

// wbsskin 20261120: Theme lists the shared skin picks from dsc-load.js (the same folder Deck Host's
// Alt+M menu shows), so WBS, which has no rom chip, reaches its Theme from the bet too.
function themeFolder() {
  const extras = window.DECK_ROM_MENU_EXTRAS || [];
  for (const x of extras) if (x && x.label === "Theme" && Array.isArray(x.items)) return x;
  return null;
}

function openThemeMenu(bet) {
  const folder = themeFolder();
  betMenu.replaceChildren();
  const back = document.createElement("button");
  back.type = "button";
  back.setAttribute("role", "menuitem");
  back.textContent = "\u2039 Theme";
  back.addEventListener("click", (e) => { e.stopPropagation(); openBetMenu(bet); });
  betMenu.append(back);
  const canInstall = !!(deckApi() && deckApi().pick_skin);
  for (const it of (folder ? folder.items : [])) {
    if (it.sep) {
      const sep = document.createElement("div");
      sep.className = "bet-sep";
      sep.setAttribute("role", "separator");
      betMenu.append(sep);
      continue;
    }
    let text = it.label || "";
    if (it.labelFn) { try { text = it.labelFn(); } catch (err) {} }
    if (!canInstall && /^Install a theme/.test(String(text).replace(/^[\u2713\u2003\s]+/, ""))) continue;
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("role", "menuitem");
    b.textContent = text;
    b.addEventListener("click", (e) => { e.stopPropagation(); closeBetMenu(); if (it.run) it.run(); });
    betMenu.append(b);
  }
  while (betMenu.lastChild && betMenu.lastChild.classList && betMenu.lastChild.classList.contains("bet-sep")) betMenu.lastChild.remove();
  betMenu.hidden = false;
}

const BET_ITEMS = [
  { label: "Theme \u203A", show: () => !!themeFolder(), keepOpen: true, run: openThemeMenu },
  { label: "Refresh", run: () => window.location.reload() },
  { label: "Restart server", run: restartServer },
  { label: "Exit", show: () => !!(deckApi() && deckApi().close), run: () => deckApi().close() },
];

function closeBetMenu() { betMenu.hidden = true; }

function openBetMenu(bet) {
  betMenu.replaceChildren();
  for (const item of BET_ITEMS) {
    if (item.show && !item.show()) continue;
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("role", "menuitem");
    b.textContent = item.label;
    b.addEventListener("click", (e) => {
      e.stopPropagation();
      if (item.keepOpen) { item.run(bet); return; }
      closeBetMenu();
      item.run();
    });
    betMenu.append(b);
  }
  const r = bet.getBoundingClientRect();
  betMenu.style.left = r.left + "px";
  betMenu.style.top = r.bottom + 6 + "px";
  betMenu.hidden = false;
}

for (const bet of document.querySelectorAll(".brand-bet")) {
  bet.addEventListener("pointerdown", (e) => e.stopPropagation());
  bet.addEventListener("mousedown", (e) => e.stopPropagation());
  bet.addEventListener("click", (e) => {
    e.stopPropagation();
    if (betMenu.hidden) openBetMenu(bet); else closeBetMenu();
  });
}
betMenu.addEventListener("pointerdown", (e) => e.stopPropagation());
betMenu.addEventListener("mousedown", (e) => e.stopPropagation());
document.addEventListener("click", (e) => { if (!betMenu.contains(e.target)) closeBetMenu(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeBetMenu(); });

function htmlPlain(s) {
  return String(s || "")
    .replace(/<[^>]+>/g, "")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&nbsp;/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function emptyLayer(s) {
  const t = htmlPlain(s);
  return !t || t === "?" || /^[\u002D\u2013\u2014\u2212\uFF0D]+$/.test(t);
}

function namesEqual(a, b) {
  return String(a || "").trim().toLowerCase() === String(b || "").trim().toLowerCase();
}

function primeLabel(prime) {
  if (!prime) return "";
  if (typeof prime === "string") return prime;
  return prime.name || "";
}

function kindTag(kind) {
  const raw = String(kind || "").trim();
  if (!raw) return "";
  return raw.split(":")[0].trim();
}

function peelLookChrome(html) {
  const lines = String(html || "").split("\n");
  const out = { title: "", kind: "", realm: "", timeline: "", bodyLines: lines.slice() };
  let i = 0;
  while (i < lines.length && !htmlPlain(lines[i])) i++;
  if (i >= lines.length) return out;
  out.title = htmlPlain(lines[i]);
  const afterTitle = i + 1;
  let j = afterTitle;
  while (j < lines.length && !htmlPlain(lines[j])) j++;
  if (j < lines.length) {
    const p = htmlPlain(lines[j]);
    const parts = p.split(/\s*(?:\||·|\u00b7)\s*/).map((s) => s.trim()).filter((s) => !emptyLayer(s));
    const isCtx = p.includes("|") || /[·\u00b7]/.test(p) || (parts.length >= 1 && p.length < 80 && !/[.!?]$/.test(p));
    if (isCtx) {
      out.kind = kindTag(parts[0] || "");
      out.realm = parts[1] || "";
      out.timeline = parts[2] || "";
      out.bodyLines = lines.slice(j + 1);
      return out;
    }
  }
  out.bodyLines = lines.slice(afterTitle);
  return out;
}

function appendLookMeta(parent, info, kickerNode) {
  parent.append(kickerNode);
  const name = info.name || info.title || kickerNode.textContent || "";
  const prime = info.prime || "";
  if (prime && !namesEqual(prime, name)) {
    const p = document.createElement("span");
    p.className = "look-prime";
    p.textContent = prime;
    parent.append(p);
  }
  const kind = kindTag(info.kind);
  if (kind) {
    const t = document.createElement("span");
    t.className = "look-tag";
    t.textContent = kind;
    parent.append(t);
  }
  [info.realm, info.timeline].forEach((layer) => {
    if (emptyLayer(layer) || isPlay()) return;
    const s = document.createElement("span");
    s.className = "look-layer";
    s.textContent = htmlPlain(layer);
    parent.append(s);
  });
}

function lookHeadHtml(info) {
  const box = document.createElement("span");
  box.className = "look-head";
  const kicker = document.createElement("span");
  kicker.className = "look-kicker";
  kicker.textContent = info.name || info.title || "";
  if (info.slot) setPaint(kicker, info.slot);
  appendLookMeta(box, info, kicker);
  return box.outerHTML;
}

function quietPrintout(html, peel) {
  const text = String(html || "");
  if (!text) return text;
  const peeled = peel === false ? { bodyLines: text.split("\n") } : peelLookChrome(text);
  const lines = peeled.bodyLines;
  const plain = htmlPlain;
  let cut = -1;
  for (let i = 0; i < lines.length; i++) {
    const p = plain(lines[i]);
    if (!p) continue;
    if (/^#\S+/.test(p) && /\bven\b/i.test(p)) { cut = i; break; }
    if (/^Lineage\b/i.test(p) || /^Composed of\b/i.test(p)) { cut = i; break; }
  }
  let head = cut >= 0 ? lines.slice(0, cut) : lines.slice();
  const tail = cut >= 0 ? lines.slice(cut) : [];
  while (head.length && !plain(head[head.length - 1])) head.pop();
  let out = head.join("\n");
  if (tail.length) {
    out += '\n<details class="look-deep"><summary>Template and id details</summary>\n' + tail.join("\n") + "</details>";
  }
  if (!htmlPlain(out) && htmlPlain(text)) return peel === false ? text : quietPrintout(text, false);
  return out;
}

// WBS·J: Play never shows builder ids, link-type codes, layer names or office hints.
const PLAY_ID_RE = /#?\b(?:[a-z]{2,4}-[0-9a-f]{6}|inst_[0-9a-f]{6,}|ven_[0-9a-f]{6,}|[A-Z]{2,4}-\d{3}(?:-\d{4})?)\b/g;
function playScrub(html) {
  // Play hides builder wording: ids, link-type codes, story stamps, template rows.
  // Only the builder bit of a line goes; the words a player needs ("Take what?") stay.
  const keep = [];
  for (const line of String(html || "").split("\n")) {
    const plainLine = htmlPlain(line).trim();
    if (/lore revision|look --deep|story when|life of the instance|^Location:.*\|/i.test(plainLine)) continue;
    if (/^(?:ven|realm|timeline|coords)\s/i.test(plainLine)) continue;
    if (/^(?:thing|person|bin|folio|place|symbol)\s*\u00b7/i.test(plainLine) || /\bwhen @\d|story node/i.test(plainLine)) continue;
    if (/\u00b7/.test(plainLine) && /\b(?:instance|ven|prime)\b/i.test(plainLine)) continue;
    const clean = line
      .replace(/\s*\[when @[^\]]*\]/g, "")
      .replace(/\s*--when\s+\S+/g, "")
      .replace(/\bstory @\S*/g, "")
      .replace(/<span[^>]*>\s*(?:sp|na|di|te|co)\s*<\/span>\s*(?:<span[^>]*>\s*\u00b7\s*<\/span>|\u00b7)\s*/g, "")
      .replace(/\b(?:sp|na|di|te|co)\s*\u00b7\s*/g, "")
      .replace(/<span class="dim">[^<]*<\/span>\s*(?=<button[^>]*class="textlink")/g, "")
      .replace(PLAY_ID_RE, "")
      .replace(/\(\s*\)/g, "")
      .replace(/\u00b7(?:\s*\u00b7)+/g, "\u00b7")
      .replace(/(?:\s*\u00b7)+\s*((?:<\/span>)?)\s*$/, "$1");
    keep.push(clean);
  }
  return keep.join("\n");
}
function isPlay() {
  return !!(sceneNow && sceneNow.mode === "play");
}



/* ── pane layout: rail on the left, resizable + collapsible panes ── */
(function () {
  const LS = "wbs.layout";
  const RAIL_MIN = 160, RAIL_MAX = 448, CARD_MIN = 224, CARD_MAX = 576, MID_MIN = 256, COLLAPSED = 26;
  const work = document.getElementById("work");
  const rail = document.getElementById("rail");
  const railToggle = document.getElementById("rail-toggle");
  const railHandle = document.getElementById("rail-handle");
  const card = document.getElementById("card2");
  const cardToggle = document.getElementById("card-toggle");
  const cardHandle = document.getElementById("card-handle");
  if (!work || !rail || !railToggle) return;

  function load() {
    try { return JSON.parse(localStorage.getItem(LS) || "{}") || {}; } catch (e) { return {}; }
  }
  function save(partial) {
    const cur = Object.assign(load(), partial);
    try { localStorage.setItem(LS, JSON.stringify(cur)); } catch (e) {}
    return cur;
  }
  function clamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }

  function cardOpen() { return document.body.classList.contains("card-open") && card && !card.hidden; }

  function maxRail() {
    const budget = work.clientWidth - MID_MIN - 6 - (cardOpen() && !work.classList.contains("card-collapsed") ? (cardW() + 6) : 0);
    return clamp(budget, RAIL_MIN, RAIL_MAX);
  }
  function maxCard() {
    const budget = work.clientWidth - MID_MIN - 6 - (!work.classList.contains("rail-collapsed") ? (railW() + 6) : COLLAPSED + 6);
    return clamp(budget, CARD_MIN, CARD_MAX);
  }
  function railW() {
    const n = parseInt(work.style.getPropertyValue("--rail-w"), 10);
    return Number.isFinite(n) && n > 0 ? n : 280;
  }
  function cardW() {
    const n = parseInt(work.style.getPropertyValue("--card-w"), 10);
    return Number.isFinite(n) && n > 0 ? n : 368;
  }

  function apply() {
    const st = load();
    const railCollapsed = !!st.railCollapsed;
    let cardCollapsed = !!st.cardCollapsed;
    work.classList.toggle("rail-collapsed", railCollapsed);
    work.classList.toggle("card-collapsed", cardOpen() && cardCollapsed);
    work.style.setProperty("--rail-w", (railCollapsed ? COLLAPSED : clamp(st.railW || 280, RAIL_MIN, maxRail())) + "px");
    work.style.setProperty("--card-w", ((cardOpen() && cardCollapsed) ? COLLAPSED : clamp(st.cardW || 368, CARD_MIN, maxCard())) + "px");
    railToggle.setAttribute("aria-expanded", railCollapsed ? "false" : "true");
    railToggle.title = railCollapsed ? "Expand the terminal" : "Collapse the terminal";
    railToggle.setAttribute("aria-label", railToggle.title);
    if (railHandle) {
      railHandle.hidden = railCollapsed;
      railHandle.setAttribute("aria-valuenow", String(railCollapsed ? COLLAPSED : railW()));
      railHandle.setAttribute("aria-valuemin", String(RAIL_MIN));
      railHandle.setAttribute("aria-valuemax", String(maxRail()));
    }
    if (cardToggle) {
      cardToggle.setAttribute("aria-expanded", cardCollapsed ? "false" : "true");
      cardToggle.title = cardCollapsed ? "Expand the editor" : "Collapse the editor";
      cardToggle.setAttribute("aria-label", cardToggle.title);
      const name = (window.WBS2 && window.WBS2.state && window.WBS2.state.card && window.WBS2.state.card.name) || "Card";
      cardToggle.textContent = cardCollapsed ? name : "Card";
    }
    if (cardHandle) {
      const show = cardOpen() && !cardCollapsed;
      cardHandle.hidden = !show;
      cardHandle.setAttribute("aria-valuenow", String(cardCollapsed ? COLLAPSED : cardW()));
      cardHandle.setAttribute("aria-valuemin", String(CARD_MIN));
      cardHandle.setAttribute("aria-valuemax", String(maxCard()));
    }
  }

  function toggleRail() { save({ railCollapsed: !load().railCollapsed }); apply(); }
  function toggleCard() { save({ cardCollapsed: !load().cardCollapsed }); apply(); }

  function startDrag(kind, ev) {
    ev.preventDefault();
    const handle = ev.currentTarget;
    const startX = ev.clientX;
    const start = kind === "rail" ? railW() : cardW();
    handle.classList.add("dragging");
    const move = (e) => {
      if (kind === "rail") {
        save({ railW: clamp(start + (e.clientX - startX), RAIL_MIN, maxRail()) });
      } else {
        save({ cardW: clamp(start - (e.clientX - startX), CARD_MIN, maxCard()) });
      }
      apply();
    };
    const up = () => {
      handle.classList.remove("dragging");
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }

  function onHandleKey(kind, ev) {
    const step = ev.shiftKey ? 48 : 16;
    let next = kind === "rail" ? railW() : cardW();
    const max = kind === "rail" ? maxRail() : maxCard();
    const min = kind === "rail" ? RAIL_MIN : CARD_MIN;
    if (ev.key === "ArrowLeft") next = kind === "rail" ? next - step : next + step;
    else if (ev.key === "ArrowRight") next = kind === "rail" ? next + step : next - step;
    else if (ev.key === "Home") next = min;
    else if (ev.key === "End") next = max;
    else return;
    ev.preventDefault();
    if (kind === "rail") save({ railW: clamp(next, RAIL_MIN, max) });
    else save({ cardW: clamp(next, CARD_MIN, max) });
    apply();
  }

  railToggle.addEventListener("click", toggleRail);
  if (cardToggle) cardToggle.addEventListener("click", toggleCard);
  if (railHandle) {
    railHandle.addEventListener("pointerdown", (e) => startDrag("rail", e));
    railHandle.addEventListener("keydown", (e) => onHandleKey("rail", e));
  }
  if (cardHandle) {
    cardHandle.addEventListener("pointerdown", (e) => startDrag("card", e));
    cardHandle.addEventListener("keydown", (e) => onHandleKey("card", e));
  }
  window.addEventListener("resize", apply);
  const mo = new MutationObserver(apply);
  mo.observe(document.body, { attributes: true, attributeFilter: ["class"] });
  if (card) mo.observe(card, { attributes: true, attributeFilter: ["hidden"] });
  apply();
  window.WBSLayout = { apply: apply, expandCard: function () { save({ cardCollapsed: false }); apply(); } };
})();
