"use strict";

const NUTRIENTS = [
  ["kcal", "kcal"], ["protein_g", "Protein g"], ["carbs_g", "Carbs g"], ["fat_g", "Fat g"],
  ["fibre_g", "Fibre g"], ["sugar_g", "Sugar g"], ["sodium_mg", "Sodium mg"],
];
const $ = (s) => document.querySelector(s);
const today = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const r0 = (n) => Math.round(n || 0);
const r1 = (n) => Math.round((n || 0) * 10) / 10;

const state = {
  people: [], personId: null, day: today(), pots: [],
  photo: null, details: null, source: "manual", editing: null, presets: null,
};

function store(k, v) { try { localStorage.setItem(k, v); } catch (_) {} }
function load(k) { try { return localStorage.getItem(k); } catch (_) { return null; } }

async function api(path, opts = {}) {
  const res = await fetch(path, opts);
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = j.detail || msg; } catch (_) {}
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return res.json();
}
const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

let toastTimer;
function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.hidden = true), 3500);
}

async function busy(btn, label, fn) {
  const old = btn.innerHTML; btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span>${esc(label)}`;
  try { return await fn(); } catch (e) { toast(e.message); } finally { btn.disabled = false; btn.innerHTML = old; }
}

// ------------------------------------------------------------------ tabs ---
function showTab(name) {
  document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("active", s.id === `tab-${name}`));
  document.querySelectorAll("nav.tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  store("tab", name);
  if (name === "today") renderDay();
  if (name === "pots" || name === "add") loadPots();
  if (name === "presets" && !state.presets) loadPresets();
  window.scrollTo(0, 0);
}
document.querySelectorAll("nav.tabs button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));

// ---------------------------------------------------------------- people ---
const person = () => state.people.find((p) => p.id === state.personId);
const partner = () => state.people.find((p) => p.id !== state.personId);

function renderPeople() {
  $("#people").innerHTML = state.people.map((p) =>
    `<button data-id="${p.id}" class="${p.id === state.personId ? "active" : ""}">${esc(p.name)}</button>`).join("");
  $("#people").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    state.personId = +b.dataset.id; store("person", b.dataset.id); renderPeople(); renderDay(); renderPartner();
  }));
  $("#peopleForm").innerHTML = state.people.map((p) => `
    <div class="card" data-id="${p.id}">
      <label>Name <input class="pname" value="${esc(p.name)}"></label>
      <div class="row">
        <label>Daily kcal goal <input class="pkcal" type="number" inputmode="decimal" value="${p.kcal_goal}"></label>
        <label>Protein goal (g) <input class="pprot" type="number" inputmode="decimal" value="${p.protein_goal}"></label>
      </div>
      <button class="secondary psave">Save</button>
    </div>`).join("");
  $("#peopleForm").querySelectorAll(".card").forEach((c) => c.querySelector(".psave").addEventListener("click", async () => {
    const body = { name: c.querySelector(".pname").value, kcal_goal: +c.querySelector(".pkcal").value || 0, protein_goal: +c.querySelector(".pprot").value || 0 };
    const upd = await api(`/api/people/${c.dataset.id}`, json("PUT", body));
    state.people = state.people.map((p) => (p.id === upd.id ? upd : p));
    renderPeople(); renderPartner(); toast("Saved");
  }));
}

function renderPartner() {
  const other = partner();
  $("#partnerBox").hidden = !other || !!state.editing;
  if (other) $("#partnerName").textContent = other.name;
}

// ----------------------------------------------------------------- today ---
function bar(value, goal) {
  const pct = goal ? Math.min(100, (value / goal) * 100) : 0;
  return `<div class="bar ${goal && value > goal ? "over" : ""}"><span style="width:${pct}%"></span></div>`;
}

async function renderDay() {
  if (!state.personId) return;
  $("#dayPicker").value = state.day;
  const d = await api(`/api/day?person_id=${state.personId}&date=${state.day}`);
  const t = d.totals, p = d.person;
  const left = p.kcal_goal - t.kcal;
  $("#totals").innerHTML = `
    <div class="row" style="align-items:baseline"><div><span class="big">${r0(t.kcal)}</span> <span class="muted">/ ${r0(p.kcal_goal)} kcal</span></div>
    <div class="muted small" style="text-align:right">${left >= 0 ? `${r0(left)} left` : `${r0(-left)} over`}</div></div>
    ${bar(t.kcal, p.kcal_goal)}
    <div class="macros"><span>Protein <b>${r1(t.protein_g)}</b> / ${r0(p.protein_goal)} g</span></div>
    ${bar(t.protein_g, p.protein_goal)}
    <div class="macros muted">
      <span>Carbs ${r1(t.carbs_g)} g</span><span>Fat ${r1(t.fat_g)} g</span><span>Fibre ${r1(t.fibre_g)} g</span>
      <span>Sugar ${r1(t.sugar_g)} g</span><span>Sodium ${r0(t.sodium_mg)} mg</span>
    </div>`;
  $("#meals").innerHTML = d.meals.length ? d.meals.map((m) => `
    <div class="card meal" data-id="${m.id}">
      ${m.photo ? `<img src="/photos/${esc(m.photo)}" alt="" loading="lazy">` : ""}
      <div class="body">
        <div class="title">${esc(m.description || m.slot)}</div>
        <div class="muted small">${esc(m.slot)}${m.weight_g ? ` · ${r0(m.weight_g)} g` : ""} · ${esc(m.source)}</div>
        <div class="macros small"><b>${r0(m.kcal)} kcal</b><span>P ${r1(m.protein_g)}</span><span>C ${r1(m.carbs_g)}</span><span>F ${r1(m.fat_g)}</span></div>
      </div>
      <div class="acts"><button class="ghost edit">Edit</button><button class="danger del">Delete</button></div>
    </div>`).join("") : `<p class="muted">Nothing logged for this day yet.</p>`;
  $("#meals").querySelectorAll(".meal").forEach((el) => {
    const m = d.meals.find((x) => x.id === +el.dataset.id);
    el.querySelector(".edit").addEventListener("click", () => startEdit(m));
    el.querySelector(".del").addEventListener("click", async () => {
      if (!confirmDelete(el)) return;
      await api(`/api/meals/${m.id}`, { method: "DELETE" }); renderDay();
    });
  });
  const h = await api(`/api/history?person_id=${state.personId}&days=14`);
  $("#history").innerHTML = h.length ? `<div class="hist">${h.map((r) =>
    `<span>${esc(r.eaten_on)}</span><span class="muted">${r.meals} meals</span><b>${r0(r.kcal)} kcal</b>`).join("")}</div>`
    : `<p class="muted small">No history yet.</p>`;
}

// Two taps to delete, without a blocking browser dialog.
function confirmDelete(el) {
  const btn = el.querySelector(".del");
  if (btn.dataset.armed) return true;
  btn.dataset.armed = "1"; btn.textContent = "Sure?";
  setTimeout(() => { delete btn.dataset.armed; btn.textContent = "Delete"; }, 3000);
  return false;
}

$("#dayPicker").addEventListener("change", (e) => { state.day = e.target.value || today(); renderDay(); });
function shiftDay(n) { const d = new Date(state.day + "T12:00:00"); d.setDate(d.getDate() + n); state.day = d.toISOString().slice(0, 10); renderDay(); }
$("#prevDay").addEventListener("click", () => shiftDay(-1));
$("#nextDay").addEventListener("click", () => shiftDay(1));

// ------------------------------------------------------------------- add ---
$("#nutrientFields").innerHTML = NUTRIENTS.map(([k, l]) =>
  `<label>${l}<input type="number" step="any" inputmode="decimal" id="n_${k}" value="0"></label>`).join("");
const getNutrients = () => Object.fromEntries(NUTRIENTS.map(([k]) => [k, +$(`#n_${k}`).value || 0]));
function setNutrients(t) { NUTRIENTS.forEach(([k]) => ($(`#n_${k}`).value = k === "kcal" || k === "sodium_mg" ? r0(t[k]) : r1(t[k]))); }

function guessSlot() {
  const h = new Date().getHours();
  return h < 11 ? "breakfast" : h < 16 ? "lunch" : h < 19 ? "snack" : "dinner";
}

function resetAdd() {
  state.photo = null; state.details = null; state.source = "manual"; state.editing = null;
  $("#photo").value = ""; $("#photoPreview").hidden = true; $("#photoHint").hidden = false;
  $("#weight").value = ""; delete $("#weight").dataset.net; $("#desc").value = ""; $("#slot").value = guessSlot(); $("#addDate").value = state.day;
  $("#inclPlate").checked = load("inclPlate") === "1";
  $("#result").hidden = true; $("#alsoPartner").checked = false; $("#partnerWeightLbl").hidden = true; $("#partnerWeight").value = "";
  $("#addTitle").textContent = "Log a plate"; $("#cancelEdit").hidden = true; $("#estimateBtn").hidden = false;
  setNutrients({}); $("#potRows").innerHTML = ""; renderPartner();
}

$("#photo").addEventListener("change", () => {
  const f = $("#photo").files[0]; if (!f) return;
  $("#photoPreview").src = URL.createObjectURL(f); $("#photoPreview").hidden = false; $("#photoHint").hidden = true;
});
$("#inclPlate").addEventListener("change", (e) => store("inclPlate", e.target.checked ? "1" : "0"));
$("#alsoPartner").addEventListener("change", (e) => ($("#partnerWeightLbl").hidden = !e.target.checked));

function showResult(est) {
  $("#result").hidden = false;
  $("#conf").textContent = `${est.confidence} confidence`;
  $("#items").innerHTML = `<tr><th>Item</th><th>g</th><th>kcal</th><th>P</th><th>C</th><th>F</th></tr>` +
    est.items.map((i) => `<tr><td>${esc(i.name)}</td><td>${r0(i.grams)}</td><td>${r0(i.kcal)}</td><td>${r1(i.protein_g)}</td><td>${r1(i.carbs_g)}</td><td>${r1(i.fat_g)}</td></tr>`).join("");
  $("#assumptions").innerHTML = (est.assumptions || []).map((a) => `<li>${esc(a)}</li>`).join("");
}

$("#estimateBtn").addEventListener("click", (ev) => busy(ev.currentTarget, "Estimating…", async () => {
  const w = +$("#weight").value;
  if (!w) throw new Error("Enter the weight first.");
  const fd = new FormData();
  fd.append("weight_g", w); fd.append("description", $("#desc").value);
  fd.append("slot", $("#slot").value); fd.append("includes_plate", $("#inclPlate").checked);
  const f = $("#photo").files[0]; if (f) fd.append("photo", f);
  const res = await api("/api/estimate", { method: "POST", body: fd });
  state.photo = res.photo; state.source = "photo";
  state.details = { ...res.estimate, net_weight_g: res.net_weight_g };
  $("#weight").dataset.net = res.net_weight_g;
  setNutrients(res.estimate.totals); showResult(res.estimate);
  $("#result").scrollIntoView({ behavior: "smooth" });
}));

// Pot portions
async function loadPots() { state.pots = await api("/api/pots"); renderPots(); }
function potRow() {
  const div = document.createElement("div"); div.className = "potrow";
  div.innerHTML = `<label>Pot<select>${state.pots.map((p) => `<option value="${p.id}">${esc(p.name)} (${esc(p.cooked_on)})</option>`).join("")}</select></label>
    <label>Grams<input type="number" inputmode="decimal"></label><button class="ghost" aria-label="Remove">✕</button>`;
  div.querySelector("button").addEventListener("click", () => div.remove());
  $("#potRows").appendChild(div);
}
$("#addPotRow").addEventListener("click", () => { if (!state.pots.length) return toast("Add a pot in the Pots tab first."); potRow(); });
$("#usePots").addEventListener("click", () => {
  const parts = [...$("#potRows").querySelectorAll(".potrow")].map((r) => ({ pot: state.pots.find((p) => p.id === +r.querySelector("select").value), g: +r.querySelector("input").value || 0 })).filter((x) => x.pot && x.g);
  if (!parts.length) return toast("Pick a pot and enter the grams.");
  const tot = Object.fromEntries(NUTRIENTS.map(([k]) => [k, parts.reduce((s, x) => s + (x.pot[k] || 0) * x.g / x.pot.cooked_weight_g, 0)]));
  setNutrients(tot); state.source = "pot";
  state.details = { pots: parts.map((x) => ({ pot_id: x.pot.id, name: x.pot.name, grams: x.g })) };
  const grams = parts.reduce((s, x) => s + x.g, 0);
  if (!$("#weight").value) $("#weight").value = grams;
  if (!$("#desc").value) $("#desc").value = parts.map((x) => `${x.pot.name} ${x.g} g`).join(", ");
  toast("Filled from pots");
});

$("#saveBtn").addEventListener("click", (ev) => busy(ev.currentTarget, "Saving…", async () => {
  const n = getNutrients();
  const weight = +$("#weight").value || null;
  const net = $("#weight").dataset.net ? +$("#weight").dataset.net : weight;
  const base = {
    eaten_on: $("#addDate").value || today(), slot: $("#slot").value, description: $("#desc").value.trim(),
    weight_g: net, source: state.source, details: state.details || "",
  };
  if (state.editing) {
    const m = state.editing;
    await api(`/api/meals/${m.id}`, json("PUT", { ...base, ...n, person_id: m.person_id, photo: m.photo, source: m.source }));
    toast("Updated");
  } else {
    await api("/api/meals", json("POST", { ...base, ...n, person_id: state.personId, photo: state.photo }));
    if ($("#alsoPartner").checked && partner()) {
      const pw = +$("#partnerWeight").value;
      if (!pw || !net) throw new Error("Saved yours. Enter their plate weight to log theirs.");
      const scale = pw / net;
      const theirs = Object.fromEntries(NUTRIENTS.map(([k]) => [k, r1(n[k] * scale)]));
      await api("/api/meals", json("POST", { ...base, ...theirs, weight_g: pw, person_id: partner().id, photo: null,
        details: { scaled_from_weight_g: net, ...(state.details || {}) } }));
    }
    toast("Saved");
  }
  delete $("#weight").dataset.net;
  state.day = base.eaten_on; resetAdd(); showTab("today");
}));

function startEdit(m) {
  showTab("add"); resetAdd();
  state.editing = m; state.source = m.source;
  $("#addTitle").textContent = "Edit plate"; $("#cancelEdit").hidden = false; $("#estimateBtn").hidden = true;
  $("#weight").value = m.weight_g || ""; $("#desc").value = m.description; $("#slot").value = m.slot; $("#addDate").value = m.eaten_on;
  $("#inclPlate").checked = false;
  if (m.photo) { $("#photoPreview").src = `/photos/${m.photo}`; $("#photoPreview").hidden = false; $("#photoHint").hidden = true; }
  try { const d = JSON.parse(m.details); state.details = d; if (d.items) showResult(d); } catch (_) {}
  setNutrients(m); renderPartner();
}
$("#cancelEdit").addEventListener("click", () => { resetAdd(); showTab("today"); });

// ------------------------------------------------------------------ pots ---
function renderPots() {
  $("#potList").innerHTML = state.pots.map((p) => `
    <div class="card" data-id="${p.id}">
      <div class="row" style="align-items:baseline"><strong>${esc(p.name)}</strong><span class="muted small" style="text-align:right">${esc(p.cooked_on)}</span></div>
      <div class="macros small"><b>${r0((p.kcal / p.cooked_weight_g) * 100)} kcal / 100 g</b>
        <span>P ${r1((p.protein_g / p.cooked_weight_g) * 100)}</span><span>C ${r1((p.carbs_g / p.cooked_weight_g) * 100)}</span><span>F ${r1((p.fat_g / p.cooked_weight_g) * 100)}</span></div>
      <div class="muted small">Whole pot: ${r0(p.kcal)} kcal, ${r0(p.cooked_weight_g)} g cooked</div>
      <details><summary class="small">Ingredients and edit</summary>
        <pre class="small">${esc(p.ingredients)}</pre>
        <label>Cooked weight (g)<input class="pw" type="number" value="${p.cooked_weight_g}"></label>
        <label>Whole pot kcal<input class="pk" type="number" value="${r0(p.kcal)}"></label>
        <div class="row"><button class="secondary psave">Save</button><button class="ghost parch">Finished</button><button class="danger del">Delete</button></div>
      </details>
    </div>`).join("") || `<p class="muted">No pots yet.</p>`;
  $("#potList").querySelectorAll(".card").forEach((el) => {
    const p = state.pots.find((x) => x.id === +el.dataset.id);
    const save = async (archived) => {
      const kcal = +el.querySelector(".pk").value || 0;
      const f = p.kcal ? kcal / p.kcal : 1; // scale macros with any kcal correction
      const body = { name: p.name, cooked_weight_g: +el.querySelector(".pw").value || p.cooked_weight_g, archived };
      NUTRIENTS.forEach(([k]) => (body[k] = k === "kcal" ? kcal : (p[k] || 0) * f));
      await api(`/api/pots/${p.id}`, json("PUT", body)); loadPots(); toast(archived ? "Moved out of the list" : "Saved");
    };
    el.querySelector(".psave").addEventListener("click", () => save(false));
    el.querySelector(".parch").addEventListener("click", () => save(true));
    el.querySelector(".del").addEventListener("click", async () => {
      if (!confirmDelete(el)) return;
      await api(`/api/pots/${p.id}`, { method: "DELETE" }); loadPots();
    });
  });
}
$("#potSave").addEventListener("click", (ev) => busy(ev.currentTarget, "Estimating pot…", async () => {
  const body = { name: $("#potName").value.trim(), ingredients: $("#potIngr").value, cooked_weight_g: +$("#potWeight").value || 0 };
  if (!body.name || !body.ingredients.trim() || !body.cooked_weight_g) throw new Error("Fill in the dish, ingredients and cooked weight.");
  await api("/api/pots", json("POST", body));
  $("#potName").value = ""; $("#potIngr").value = ""; $("#potWeight").value = "";
  await loadPots(); toast("Pot saved. Log plates from the + Plate tab.");
}));

// --------------------------------------------------------------- presets ---
async function loadPresets() {
  state.presets = await api("/api/presets");
  $("#tare").value = state.presets.plate_tare_g; $("#tareLbl").textContent = state.presets.plate_tare_g;
  $("#houseNotes").value = state.presets.house_notes;
  const cats = [...new Set(state.presets.presets.map((p) => p.category))];
  $("#presetList").innerHTML = cats.map((c) => `
    <div class="card preset-cat" data-cat="${esc(c)}"><h3>${esc(c.replace(/_/g, " "))}</h3>
      <div class="plist">${state.presets.presets.filter((p) => p.category === c).map(presetRow).join("")}</div>
      <button class="ghost addp">+ Add to ${esc(c.replace(/_/g, " "))}</button>
    </div>`).join("") + `<button class="ghost" id="addCat">+ New category</button>`;
  $("#presetList").querySelectorAll(".preset-cat").forEach(wirePresetCat);
  $("#addCat").addEventListener("click", () => {
    const c = (prompt("Category name") || "").trim().toLowerCase().replace(/\s+/g, "_"); // prompt is fine on user tap
    if (!c) return;
    const div = document.createElement("div"); div.className = "card preset-cat"; div.dataset.cat = c;
    div.innerHTML = `<h3>${esc(c)}</h3><div class="plist">${presetRow({ key: "", label: "", amount: 0, unit: "", note: "" })}</div><button class="ghost addp">+ Add</button>`;
    $("#addCat").before(div); wirePresetCat(div);
  });
}
function presetRow(p) {
  return `<div class="preset" data-key="${esc(p.key)}">
    <input class="lbl" value="${esc(p.label)}" placeholder="What it is" aria-label="Label">
    <input class="amt" type="number" step="any" inputmode="decimal" value="${p.amount}" aria-label="Amount">
    <input class="unit" value="${esc(p.unit)}" placeholder="unit" aria-label="Unit">
    <input class="note" value="${esc(p.note)}" placeholder="Note (optional)" aria-label="Note">
    <button class="danger del">Remove</button></div>`;
}
function wirePresetCat(card) {
  card.querySelector(".addp").addEventListener("click", () => {
    card.querySelector(".plist").insertAdjacentHTML("beforeend", presetRow({ key: "", label: "", amount: 0, unit: "", note: "" }));
    wireDeletes(card);
  });
  wireDeletes(card);
}
function wireDeletes(card) { card.querySelectorAll(".preset .del").forEach((b) => (b.onclick = () => b.closest(".preset").remove())); }

$("#savePresets").addEventListener("click", (ev) => busy(ev.currentTarget, "Saving…", async () => {
  const presets = [];
  document.querySelectorAll(".preset-cat").forEach((c) => c.querySelectorAll(".preset").forEach((r) => {
    const label = r.querySelector(".lbl").value.trim(); if (!label) return;
    presets.push({ key: r.dataset.key, category: c.dataset.cat, label, amount: +r.querySelector(".amt").value || 0,
      unit: r.querySelector(".unit").value, note: r.querySelector(".note").value });
  }));
  await api("/api/presets", json("PUT", { presets, house_notes: $("#houseNotes").value, plate_tare_g: +$("#tare").value || 0 }));
  await loadPresets(); toast("Presets saved");
}));
$("#previewCtx").addEventListener("click", async () => {
  const r = await api("/api/presets/context"); $("#ctxPreview").textContent = r.text; $("#ctxPreview").hidden = false;
});

// ------------------------------------------------------------------ boot ---
(async function boot() {
  try {
    state.people = await api("/api/people");
    const saved = +load("person");
    state.personId = state.people.some((p) => p.id === saved) ? saved : state.people[0]?.id;
    renderPeople();
    await loadPresets();
    resetAdd();
    const h = await api("/api/health");
    $("#modelInfo").textContent = `Estimates use ${h.model}${h.mock ? " (mock mode, no API calls)" : ""}.`;
    showTab(load("tab") || "today");
  } catch (e) { toast(`Couldn't load: ${e.message}`); }
})();
