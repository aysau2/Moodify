"use strict";

const $ = selector => document.querySelector(selector);
const songs = JSON.parse($("#catalogue").textContent);
const byId = new Map(songs.map(song => [song.id, song]));
const moods = [...document.querySelectorAll(".mood")];
const genre = $("#genre");
const language = $("#language");
const query = $("#query");
const content = $("#content");
const shuffle = $("#shuffle");
let mood = "Happy";
let current = null;
let activeRequest;
let toastTimer;

function notify(message) {
  clearTimeout(toastTimer);
  $("#notice").textContent = message;
  $("#notice").hidden = false;
  toastTimer = setTimeout(() => { $("#notice").hidden = true; }, 2600);
}

// Only IDs and filter selections are stored. Private browsing can block storage.
function readList(key) {
  try {
    const list = JSON.parse(localStorage.getItem("moodify." + key) || "[]");
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

function saveList(key, list) {
  try {
    localStorage.setItem("moodify." + key, JSON.stringify(list));
    return true;
  } catch {
    notify("Storage unavailable. Changes will last for this visit.");
    return false;
  }
}

const favourites = new Set(readList("favourites").filter(id => byId.has(id)));
let records = readList("history").filter(item =>
  item && Array.isArray(item.ids) && item.ids.length && item.ids.every(id => byId.has(id))
  && moods.some(button => button.dataset.mood === item.mood)
  && [...genre.options].some(option => option.value === item.genre)
  && [...language.options].some(option => option.value === item.language)
  && Number.isFinite(new Date(item.time).getTime())
);

function updateHeart(button) {
  const song = byId.get(Number(button.dataset.id));
  const saved = favourites.has(song.id);
  button.setAttribute("aria-pressed", String(saved));
  button.title = saved ? "Remove from favourites" : "Save to favourites";
  button.setAttribute("aria-label", button.title + " · " + song.title);
}

document.addEventListener("click", event => {
  const button = event.target.closest(".save");
  if (!button) return;
  const id = Number(button.dataset.id);
  if (favourites.has(id)) favourites.delete(id);
  else favourites.add(id);
  if (saveList("favourites", [...favourites])) {
    notify(favourites.has(id) ? "Saved to favourites" : "Removed from favourites");
  }
  document.querySelectorAll(".save").forEach(updateHeart);
  if (page() === "favourites") showFavourites();
});

function element(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}

function empty(title, message, action, onClick) {
  const panel = element("div", "", "empty");
  const button = element("button", action, "secondary");
  button.addEventListener("click", onClick);
  panel.append(element("h3", title), element("p", message), button);
  content.replaceChildren(panel);
  $("#status").textContent = title;
}

function showSongs(list, selectedMood) {
  const grid = element("div", "", "grid");
  list.forEach((song, index) => {
    const card = $("#song-template").content.firstElementChild.cloneNode(true);
    const link = card.querySelector("a");
    const image = card.querySelector("img");
    const button = card.querySelector(".save");
    const platform = song.link.includes("spotify.com") ? "Spotify" : "YouTube";
    card.style.setProperty("--index", index % 6);
    link.href = song.link;
    link.title = song.title + " · " + song.artist + " · Open on " + platform;
    link.setAttribute("aria-label", link.title + " in a new tab");
    image.src = "/static/" + song.artwork;
    image.loading = index < 6 ? "eager" : "lazy";
    card.querySelector("h3").textContent = song.title;
    card.querySelector("p").textContent = song.artist;
    card.querySelector(".tag").textContent = selectedMood || song.moods[0];
    button.dataset.id = song.id;
    updateHeart(button);
    grid.append(card);
  });
  content.replaceChildren(grid);
  $("#status").textContent = list.length + (list.length === 1 ? " song" : " songs") + " displayed" + (selectedMood ? " for " + selectedMood : "");
}

function updateFilters() {
  for (const button of moods) {
    button.setAttribute("aria-pressed", String(button.dataset.mood === mood));
  }
  for (const select of [genre, language]) {
    select.previousElementSibling.textContent = select.selectedOptions[0].textContent;
  }
}

function showMix() {
  shuffle.disabled = current.ids.length < 2;
  shuffle.title = shuffle.disabled ? "At least two matches are needed to shuffle" : "Shuffle recommendations";
  if (current.ids.length) {
    showSongs(current.ids.map(id => byId.get(id)), mood);
  } else {
    empty("No exact matches", "Try a different genre or language for this mood.", "Reset filters", () => {
      genre.value = language.value = "Any";
      getMix();
    });
  }
}

// Ignore stale responses when someone quickly switches moods or pages.
async function getMix(reshuffle = false, remember = true) {
  activeRequest?.abort();
  const request = new AbortController();
  activeRequest = request;
  const selection = { mood, genre: genre.value, language: language.value };
  const payload = { ...selection };
  if (reshuffle && current) payload.previous = current.ids;
  updateFilters();
  shuffle.disabled = true;
  content.setAttribute("aria-busy", "true");
  try {
    const response = await fetch("/api/recommendations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: request.signal
    });
    const result = await response.json();
    if (request.signal.aborted) return;
    if (!response.ok || !result.ids.every(id => byId.has(id))) throw new Error("Invalid response");
    current = { ...selection, ids: result.ids, time: Date.now() };
    showMix();
    // Don't log the default page load, or selections that had no matches.
    if (remember && result.ids.length) {
      records = [current, ...records].slice(0, 30);
      saveList("history", records);
    }
  } catch (error) {
    if (request.signal.aborted) return;
    current = null;
    empty("Couldn’t load songs", "Check the Flask server and try again.", "Try again", () => getMix());
  } finally {
    if (request === activeRequest) content.removeAttribute("aria-busy");
  }
}

moods.forEach(button => button.addEventListener("click", () => {
  mood = button.dataset.mood;
  getMix();
}));
for (const select of [genre, language]) select.addEventListener("change", () => getMix());
shuffle.addEventListener("click", () => getMix(true));

function discover() {
  query.value = "";
  if (location.hash !== "#discover") location.hash = "discover";
  else renderPage();
}

function showFavourites() {
  if (favourites.size) showSongs([...favourites].reverse().map(id => byId.get(id)));
  else empty("No favourites yet", "Tap the heart on a song to save it here.", "Discover songs", discover);
}

function showHistory() {
  $("#status").textContent = records.length + " saved recommendations";
  $("#clear").hidden = !records.length;
  if (!records.length) {
    empty("Your history is empty", "Choose a mood to save your first set of recommendations.", "Choose a mood", discover);
    return;
  }
  content.replaceChildren();
  for (const record of records) {
    const row = element("button", "", "record");
    const cover = element("img", "");
    cover.src = "/static/" + byId.get(record.ids[0]).artwork;
    cover.alt = "";
    const info = element("span", "");
    const date = new Date(record.time).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
    const filters = [record.mood, record.genre, record.language].filter(value => value !== "Any");
    info.append(element("strong", filters.join(" · ")), element("small", date));
    const count = record.ids.length;
    row.append(cover, info, element("span", count + (count === 1 ? " song" : " songs") + " ↗"));
    row.addEventListener("click", () => {
      // Restore the exact order, including any previous shuffle.
      current = record;
      mood = record.mood;
      genre.value = record.genre;
      language.value = record.language;
      discover();
    });
    content.append(row);
  }
}

$("#clear").addEventListener("click", () => {
  $("#confirmation").returnValue = "cancel";
  $("#confirmation").showModal();
});
$("#confirmation").addEventListener("close", event => {
  if (event.target.returnValue !== "clear") return;
  records = [];
  saveList("history", records);
  showHistory();
});

function page() {
  if (query.value.trim()) return "search";
  return ["#history", "#favourites"].includes(location.hash) ? location.hash.slice(1) : "discover";
}

function renderPage() {
  activeRequest?.abort();
  content.removeAttribute("aria-busy");
  const view = page();
  document.querySelectorAll("nav a").forEach(link => {
    if (link.hash === "#" + view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  $("#discover").hidden = $("#filters").hidden = view !== "discover";
  $("#clear").hidden = true;
  $("#exit-search").hidden = view !== "search";
  $("#heading").textContent = {
    discover: "Recommended for you", favourites: "Favourites",
    history: "Mood history", search: "Search results"
  }[view];
  if (view === "history") showHistory();
  if (view === "favourites") showFavourites();
  if (view === "search") {
    const term = query.value.trim().toLowerCase();
    const matches = songs.filter(song => (song.title + " " + song.artist).toLowerCase().includes(term));
    if (matches.length) showSongs(matches);
    else empty("No songs found", "Try another title or artist.", "Clear search", closeSearch);
  }
  if (view === "discover") {
    updateFilters();
    if (current && current.mood === mood && current.genre === genre.value && current.language === language.value) showMix();
    else getMix(false, false);
  }
}

function closeSearch() {
  query.value = "";
  renderPage();
}

query.addEventListener("input", renderPage);
$("#exit-search").addEventListener("click", closeSearch);
document.addEventListener("keydown", event => {
  if ($("#confirmation").open || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === "/" && event.target !== query) {
    event.preventDefault();
    query.focus();
  }
  if (event.key === "Escape" && event.target === query) {
    closeSearch();
    query.blur();
  }
});

window.addEventListener("hashchange", () => {
  closeSearch();
  window.scrollTo(0, 0);
});
document.querySelectorAll("header a").forEach(link => link.addEventListener("click", event => {
  if (event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  if (link.hash === location.hash) closeSearch();
  else location.hash = link.hash;
}));

updateHeart($(".banner .save"));
renderPage();
