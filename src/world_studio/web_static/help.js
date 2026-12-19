const nav = document.getElementById("chapters");
const article = document.getElementById("chapter");
let chapters = [];

function closeHelp() {
  const seat = (window.pywebview && window.pywebview.api) || null;
  if (seat && seat.close) seat.close();
  else window.close();
}

document.getElementById("help-close").addEventListener("click", closeHelp);

async function loadChapters() {
  const res = await fetch("/api/manual");
  const data = await res.json();
  chapters = data.chapters || [];
  nav.replaceChildren();
  for (const chapter of chapters) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = chapter.title;
    button.dataset.id = chapter.id;
    button.addEventListener("click", () => openChapter(chapter.id));
    nav.append(button);
  }
}

async function openChapter(id) {
  const wanted = chapters.some((chapter) => chapter.id === id) ? id : (chapters[0] && chapters[0].id);
  if (!wanted) return;
  const res = await fetch("/api/manual/" + encodeURIComponent(wanted));
  const data = await res.json();
  if (!data.html) return;
  document.title = data.title + " \u00b7 WBS";
  article.innerHTML = data.html;
  article.scrollTop = 0;
  for (const button of nav.querySelectorAll("button")) {
    button.classList.toggle("on", button.dataset.id === wanted);
  }
  if (location.hash !== "#" + wanted) {
    history.replaceState(null, "", "#" + wanted);
  }
}

article.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='#']");
  if (!link) return;
  event.preventDefault();
  openChapter(link.getAttribute("href").slice(1));
});

window.addEventListener("hashchange", () => {
  openChapter(location.hash.replace(/^#/, ""));
});

loadChapters().then(() => openChapter(location.hash.replace(/^#/, "") || "index"));
