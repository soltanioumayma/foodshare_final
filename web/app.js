"use strict";


const API = location.protocol === "file:" ? "http://127.0.0.1:8000" : "";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const fmt = (n) => new Intl.NumberFormat("fr-FR").format(n);
const pretty = (s) => String(s).replace(/_/g, " ");
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const res = await fetch(API + path, {
    method: opts.method || "GET",
    headers: opts.body ? { "Content-Type": "application/json" } : undefined,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || data.message || `Erreur ${res.status}`);
  return data;
}

function toast(message, type = "ok") {
  const t = document.createElement("div");
  t.className = `toast ${type}`;
  t.textContent = message;
  $("#toasts").appendChild(t);
  setTimeout(() => t.remove(), 4200);
}

const state = {
  scenario: "course",
  mode: "protege",
  busy: false,
  stock: {},
  deltas: {},
  runs: [],
  runTitle: "",
};

const ico = (p) =>
  `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;

const nom = (i) => `Association ${i < 26 ? String.fromCharCode(65 + i) : i + 1}`;

const SCENARIOS = [
  {
    id: "course",
    titre: "Course au riz",
    desc: "3 associations demandent 30 de riz au même instant. Stock : 50.",
    attendu: "Attendu : 1 acceptée · 2 refusées",
    icon: ico('<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>'),
    build: () => [0, 1, 2].map((i) => ({ association: nom(i), produit: "riz", quantite: 30 })),
  },
  {
    id: "rafale",
    titre: "Rafale de 20 threads",
    desc: "20 demandes de 5 de riz lancées simultanément.",
    attendu: "Attendu : 10 acceptées · stock final 0",
    icon: ico('<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/><path d="M3 17l9 5 9-5" opacity=".5"/>'),
    build: () => Array.from({ length: 20 }, (_, i) => ({ association: nom(i), produit: "riz", quantite: 5 })),
  },
  {
    id: "multi",
    titre: "Multi-produits",
    desc: "12 associations, 6 produits différents, en parallèle.",
    attendu: "Attendu : certaines refusées selon l'ordre d'arrivée",
    icon: ico('<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>'),
    build: () =>
      [
        ["pates", 20], ["huile", 12], ["farine", 15], ["sucre", 10], ["lait", 20], ["tomates", 25],
        ["pates", 15], ["huile", 12], ["farine", 20], ["sucre", 15], ["lait", 10], ["tomates", 20],
      ].map(([produit, quantite], i) => ({ association: nom(i), produit, quantite })),
  },
  {
    id: "epuise",
    titre: "Stock presque épuisé",
    desc: "8 demandes de 4 de beurre alors qu'il n'en reste que 10.",
    attendu: "Attendu : 2 acceptées · stock final 2",
    icon: ico('<rect x="2" y="7" width="18" height="10" rx="2"/><path d="M22 11v2"/><path d="M6 10v4"/>'),
    build: () => Array.from({ length: 8 }, (_, i) => ({ association: nom(i), produit: "beurre", quantite: 4 })),
  },
  {
    id: "invalide",
    titre: "Requêtes invalides",
    desc: "Quantités négatives, texte, décimales, produit inconnu, nom vide.",
    attendu: "Attendu : 1 acceptée · 6 invalides",
    icon: ico('<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M12 8v5M12 16h.01"/>'),
    build: () => [
      { association: "Association A", produit: "riz", quantite: -5 },
      { association: "Association B", produit: "riz", quantite: 0 },
      { association: "Association C", produit: "riz", quantite: "beaucoup" },
      { association: "Association D", produit: "riz", quantite: 2.5 },
      { association: "Association E", produit: "caviar", quantite: 3 },
      { association: "", produit: "riz", quantite: 5 },
      { association: "Association G", produit: "pates", quantite: 10 },
    ],
  },
  {
    id: "perso",
    titre: "Personnalisé",
    desc: "Choisissez le nombre de threads, le produit et la quantité.",
    attendu: "À vous de jouer",
    icon: ico('<path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/><circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>'),
    build: () => {
      const n = Math.min(40, Math.max(2, parseInt($("#c-threads").value, 10) || 10));
      const produit = $("#c-produit").value || "riz";
      const quantite = Math.max(1, parseInt($("#c-qte").value, 10) || 1);
      return Array.from({ length: n }, (_, i) => ({ association: nom(i), produit, quantite }));
    },
  },
];

function renderScenarios() {
  $("#scenarios").innerHTML = SCENARIOS.map(
    (s) => `
    <button class="scn ${s.id === state.scenario ? "active" : ""}" data-id="${s.id}">
      <span class="scn-ico">${s.icon}</span>
      <span><b>${esc(s.titre)}</b><span>${esc(s.desc)}</span><em>${esc(s.attendu)}</em></span>
    </button>`
  ).join("");
  $("#custom-box").hidden = state.scenario !== "perso";
}

$("#scenarios").addEventListener("click", (e) => {
  const btn = e.target.closest(".scn");
  if (!btn) return;
  state.scenario = btn.dataset.id;
  renderScenarios();
});

const MODE_NOTES = {
  protege: "Vraie logique du projet : <code>Lock</code> + verrou de fichier. Le stock réel est modifié.",
  sans_verrou:
    "Version volontairement dangereuse, exécutée en mémoire : le stock réel n'est pas modifié. Elle montre la condition de concurrence.",
};

$("#mode-seg").addEventListener("click", (e) => {
  const b = e.target.closest(".seg");
  if (!b) return;
  state.mode = b.dataset.mode;
  $$(".seg").forEach((s) => s.classList.toggle("active", s === b));
  $("#mode-note").innerHTML = MODE_NOTES[state.mode];
});

$("#delay").addEventListener("input", (e) => {
  $("#delay-out").textContent = `${e.target.value} ms`;
});

function setNum(el, value) {
  const from = parseInt(el.dataset.v || "0", 10) || 0;
  el.dataset.v = value;
  const start = performance.now();
  const dur = 600;
  const tick = (now) => {
    const p = Math.min(1, (now - start) / dur);
    const eased = 1 - Math.pow(1 - p, 3);
    el.textContent = fmt(Math.round(from + (value - from) * eased));
    if (p < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function setBusy(busy, button) {
  state.busy = busy;
  ["#btn-run", "#btn-compare", "#btn-reset"].forEach((s) => ($(s).disabled = busy));
  $("#btn-run").classList.remove("loading");
  $("#btn-compare").classList.remove("loading");
  if (busy && button) button.classList.add("loading");
}

async function runSimulation(compare) {
  if (state.busy) return;
  const sc = SCENARIOS.find((s) => s.id === state.scenario);
  const requetes = sc.build();
  const delai = parseInt($("#delay").value, 10);
  const reset = compare ? true : $("#reset-before").checked;

  setBusy(true, compare ? $("#btn-compare") : $("#btn-run"));
  try {
    const call = (protege, reinitialiser) =>
      api("/api/simulate", { method: "POST", body: { requetes, delai_ms: delai, protege, reinitialiser } });

    let runs;
    if (compare) {
      const dangereux = await call(false, true);
      const protege = await call(true, true);
      runs = [protege, dangereux];
    } else {
      runs = [await call(state.mode === "protege", reset)];
    }

    state.runs = runs;
    state.runTitle = `${sc.titre} · ${requetes.length} threads`;
    renderRuns();
    await Promise.all([refreshStock(), refreshHistory(), refreshStats()]);

    const bad = runs.find((r) => !r.coherent);
    if (bad) toast("Incohérence détectée : le stock n'est pas protégé !", "ko");
    else toast("Simulation terminée : stock cohérent.", "ok");
  } catch (err) {
    toast(err.message, "ko");
  } finally {
    setBusy(false);
  }
}

$("#btn-run").addEventListener("click", () => runSimulation(false));
$("#btn-compare").addEventListener("click", () => runSimulation(true));
$("#btn-replay").addEventListener("click", () => renderRuns());

function statutInfo(s) {
  return {
    acceptee: { cls: "ok", label: "Acceptée" },
    refusee: { cls: "ko", label: "Refusée" },
    invalide: { cls: "warn", label: "Invalide" },
  }[s];
}

function ganttHtml(run) {
  const rows = [...run.requetes].sort(
    (a, b) => (a.ordre ?? 1e9) - (b.ordre ?? 1e9) || a.debut_ms - b.debut_ms
  );
  const span = Math.max(run.duree_totale_ms, 1) * 1.02;
  const replay = Math.min(Math.max(span, 1500), 4500); // duree du rejeu en ms
  const k = replay / span;
  const pct = (ms) => (ms / span) * 100;

  const ticks = [0, 1, 2, 3, 4]
    .map((i) => `<span style="left:${i * 25}%">${Math.round((span * i) / 4)} ms</span>`)
    .join("");

  const bar = (cls, from, to, title) => {
    const width = Math.max(to - from, span * 0.004);
    return `<div class="g-bar ${cls}" title="${esc(title)}"
      style="left:${pct(from)}%;width:${pct(width)}%;--delay:${(from * k).toFixed(0)}ms;--dur:${Math.max(width * k, 60).toFixed(0)}ms"></div>`;
  };

  const body = rows
    .map((r) => {
      const info = statutInfo(r.statut);
      const tip = `${r.thread} — attente ${r.attente_ms} ms, traitement ${r.traitement_ms} ms — ${info.label}`;
      return `
      <div class="g-row">
        <div class="g-label"><span class="g-order">${r.ordre ?? "–"}</span><span><b>${esc(r.thread)}</b> · ${esc((r.association || "—").replace("Association ", "Assoc. "))}</span></div>
        <div class="g-track">
          ${r.attente_ms > 0.5 ? bar("wait", r.debut_ms, r.verrou_ms, tip) : ""}
          ${bar(info.cls, r.verrou_ms, r.fin_ms, tip)}
        </div>
      </div>`;
    })
    .join("");

  return `
    <div class="gantt">
      <div class="g-axis">${ticks}</div>
      ${body}
      <div class="playhead-wrap"><div class="playhead" style="--total:${replay}ms"></div></div>
    </div>`;
}

function tableHtml(run, open) {
  const rows = [...run.requetes]
    .sort((a, b) => (a.ordre ?? 1e9) - (b.ordre ?? 1e9) || a.debut_ms - b.debut_ms)
    .map((r) => {
      const info = statutInfo(r.statut);
      return `<tr>
        <td class="num">${r.ordre ?? "–"}</td>
        <td>${esc(r.thread)}</td>
        <td>${esc(r.association || "(vide)")}</td>
        <td>${esc(r.produit)}</td>
        <td class="num">${esc(JSON.stringify(r.quantite))}</td>
        <td class="num">${r.attente_ms} ms</td>
        <td class="num">${r.traitement_ms} ms</td>
        <td><span class="badge ${info.cls}">${info.label}</span></td>
        <td>${esc(r.message)}</td>
      </tr>`;
    })
    .join("");

  return `
    <details class="tbl" ${open ? "open" : ""}>
      <summary>Détail des ${run.requetes.length} demandes</summary>
      <div class="table-wrap"><table>
        <thead><tr><th>Ordre</th><th>Thread</th><th>Association</th><th>Produit</th><th>Qté</th><th>Attente</th><th>Traitement</th><th>Statut</th><th>Message</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
    </details>`;
}

function verdictHtml(run) {
  const protege = run.mode === "protege";
  const lignes = run.produits
    .map(
      (p) =>
        `<div class="prod-line">${esc(pretty(p.produit))} : ${fmt(p.avant)} → <span class="${p.apres < 0 ? "ko-text" : ""}">${fmt(p.apres)}</span> (${fmt(p.distribue)} distribués)</div>`
    )
    .join("");

  if (run.coherent) {
    const msg = protege
      ? "Le verrou a sérialisé l'accès à la section critique : une seule thread à la fois lit puis modifie le stock."
      : "Aucune anomalie cette fois, mais la condition de concurrence existe toujours. Augmentez la durée de traitement pour la rendre visible.";
    return `<div class="verdict ok">
      <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/></svg>
      <div><b>Stock cohérent</b><p>${msg}</p>${lignes}</div></div>`;
  }
  return `<div class="verdict ko">
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l10 18H2z"/><path d="M12 10v4M12 17h.01"/></svg>
    <div><b>Incohérence détectée</b>
    <p>Plusieurs threads ont lu le même stock avant qu'aucune ne l'ait mis à jour : c'est une condition de concurrence (race condition).</p>
    <ul>${run.anomalies.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>${lignes}</div></div>`;
}

function runHtml(run, single) {
  const protege = run.mode === "protege";
  const r = run.resume;
  return `
  <article class="run">
    <div class="run-head">
      <div class="run-title">
        <span class="badge ${protege ? "ok" : "ko"}">${protege ? "Avec verrou" : "Sans verrou"}</span>
        ${protege ? "Accès sérialisé par <code>Lock</code>" : "Accès non protégé (simulation mémoire)"}
      </div>
      <div class="chips">
        <span class="chip"><b>${run.threads}</b> threads</span>
        <span class="chip"><b class="ok-text">${r.acceptees}</b> acceptées</span>
        <span class="chip"><b class="ko-text">${r.refusees}</b> refusées</span>
        ${r.invalides ? `<span class="chip"><b style="color:var(--warn)">${r.invalides}</b> invalides</span>` : ""}
        <span class="chip">durée <b>${fmt(Math.round(run.duree_totale_ms))} ms</b></span>
      </div>
    </div>
    ${verdictHtml(run)}
    ${ganttHtml(run)}
    ${tableHtml(run, single)}
  </article>`;
}

function renderRuns() {
  if (!state.runs.length) return;
  const single = state.runs.length === 1;
  $("#runs").innerHTML = state.runs.map((r) => runHtml(r, single)).join("");
  $("#legend").hidden = false;
  $("#btn-replay").hidden = false;
  $("#run-hint").textContent = state.runTitle;
}

async function refreshStock() {
  const data = await api("/api/stock");
  const nouveau = Object.fromEntries(data.stock.map((s) => [s.name, s.quantity]));

  state.deltas = {};
  for (const [name, q] of Object.entries(nouveau)) {
    if (name in state.stock && state.stock[name] !== q) state.deltas[name] = q - state.stock[name];
  }
  state.stock = nouveau;

  setNum($("#kpi-total"), data.total);
  setNum($("#kpi-count"), data.count);
  const top = data.stock.reduce((a, b) => (b.quantity > a.quantity ? b : a), data.stock[0] || { name: "—", quantity: 0 });
  $("#kpi-max").textContent = pretty(top.name);
  $("#kpi-max-sub").textContent = `${fmt(top.quantity)} unités`;

  fillProduitSelect(data.stock.map((s) => s.name));
  renderStock();
}

function fillProduitSelect(noms) {
  const sel = $("#c-produit");
  if (sel.options.length === noms.length) return;
  const courant = sel.value || "riz";
  sel.innerHTML = noms.map((n) => `<option value="${esc(n)}">${esc(pretty(n))}</option>`).join("");
  sel.value = noms.includes(courant) ? courant : noms[0];
}

function renderStock() {
  const filtre = $("#stock-search").value.trim().toLowerCase();
  const items = Object.entries(state.stock)
    .filter(([n]) => pretty(n).toLowerCase().includes(filtre))
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const max = Math.max(100, ...Object.values(state.stock));

  $("#stock-list").innerHTML =
    items
      .map(([name, q]) => {
        const d = state.deltas[name];
        return `<div class="stock-row ${d ? "changed" : ""}">
        <span class="nm">${esc(pretty(name))}</span>
        <span class="tr"><span class="fl ${q <= 10 ? "low" : ""}" style="width:${(q / max) * 100}%"></span></span>
        <span class="q">${d ? `<span class="delta ${d > 0 ? "up" : ""}">${d > 0 ? "+" : ""}${d}</span>` : ""}${fmt(q)}</span>
      </div>`;
      })
      .join("") || `<div class="empty"><span>Aucun produit trouvé.</span></div>`;
}
$("#stock-search").addEventListener("input", renderStock);

async function refreshHistory() {
  const { history } = await api("/api/history?limit=500");
  const ok = history.filter((h) => h.statut === "acceptee").length;
  const ko = history.length - ok;
  setNum($("#kpi-req"), history.length);
  setNum($("#kpi-ok"), ok);
  setNum($("#kpi-ko"), ko);

  $("#history").innerHTML =
    history
      .slice(-14)
      .reverse()
      .map((h) => {
        const cls = h.statut === "acceptee" ? "ok" : "ko";
        return `<div class="h-item ${h.statut}">
        <i></i>
        <div><b>${esc(h.association)}</b> <span class="what">· ${esc(h.quantite)} × ${esc(pretty(h.produit))}</span>
        <small>${esc(h.date.replace("T", " "))}</small></div>
        <span class="badge ${cls}">${h.statut === "acceptee" ? "Acceptée" : "Refusée"}</span>
      </div>`;
      })
      .join("") || `<div class="empty"><span>Aucune demande enregistrée.</span></div>`;
}

async function refreshStats() {
  const btn = $("#btn-stats");
  btn.classList.add("loading");
  try {
    const s = await api("/api/statistics");

    $("#procs").innerHTML = s.processus
      .map((p, i) => {
        const val =
          p.nom === "maximum"
            ? `<div class="proc-val" style="font-size:15px;text-transform:capitalize;padding:5px 0">${esc(pretty(p.valeur[0]))} <span style="color:var(--muted)">(${fmt(p.valeur[1])})</span></div>`
            : `<div class="proc-val">${fmt(p.valeur)}</div>`;
        return `<div class="proc">
        <div class="proc-top"><span>Processus ${i + 1}</span><span>PID ${p.pid}</span></div>
        <b>${esc(p.libelle)}</b>${val}
        <small>démarrage ${p.demarrage_ms} ms · calcul ${p.duree_ms} ms</small>
      </div>`;
      })
      .join("");

    $("#flow-time").textContent = `affiche les statistiques · ${s.duree_ms} ms au total`;

    const max = Math.max(1, ...s.products.map((p) => p.quantity));
    $("#top-bars").innerHTML = s.products
      .map(
        (p) => `<div class="hbar">
        <span class="hbar-name">${esc(pretty(p.name))}</span>
        <span class="hbar-track"><span class="hbar-fill" style="width:${(p.quantity / max) * 100}%"></span></span>
        <span class="hbar-val">${fmt(p.quantity)}</span>
      </div>`
      )
      .join("");
  } finally {
    btn.classList.remove("loading");
  }
}
$("#btn-stats").addEventListener("click", () => refreshStats().catch((e) => toast(e.message, "ko")));

async function refreshHealth() {
  const pill = $("#status-pill");
  try {
    const h = await api("/api/health");
    pill.dataset.state = "ok";
    $("#status-text").textContent = `API en ligne · PID ${h.pid} · ${h.threads_actifs} threads actifs`;
    $("#offline-banner").hidden = true;
    return true;
  } catch {
    pill.dataset.state = "down";
    $("#status-text").textContent = "API hors ligne";
    $("#offline-banner").hidden = false;
    return false;
  }
}

async function refreshAll() {
  if (!(await refreshHealth())) return;
  await Promise.all([refreshStock(), refreshHistory(), refreshStats()]).catch((e) => toast(e.message, "ko"));
}

$("#btn-refresh").addEventListener("click", refreshAll);

$("#btn-reset").addEventListener("click", async () => {
  if (state.busy) return;
  try {
    await api("/api/reset", { method: "POST", body: {} });
    toast("Stock réinitialisé (riz = 50).", "ok");
    await refreshAll();
  } catch (e) {
    toast(e.message, "ko");
  }
});

renderScenarios();
refreshAll();
setInterval(refreshHealth, 5000);
