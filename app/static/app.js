import { api } from "/static/lib/api.js";
import { readFilters, onFilterChange } from "/static/lib/filters.js";
import { renderByDay, renderByBorough, renderTopFactors } from "/static/lib/charts.js";
import { renderKpis } from "/static/lib/kpis.js";
import { renderCrashes } from "/static/lib/map.js";
import { setupForm } from "/static/lib/form.js";

function setupTabs() {
  const buttons = document.querySelectorAll("nav button");
  const tabs = document.querySelectorAll(".tab");
  for (const b of buttons) {
    b.addEventListener("click", () => {
      buttons.forEach(x => x.classList.remove("active"));
      tabs.forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      document.getElementById(`tab-${b.dataset.tab}`).classList.add("active");
    });
  }
}

function showBanner(msg) {
  const b = document.getElementById("banner");
  if (msg) {
    b.textContent = msg;
    b.classList.remove("hidden");
  } else {
    b.classList.add("hidden");
  }
}

async function reload() {
  const f = readFilters();
  showBanner("");
  try {
    const [crashes, byDay, byBorough, topFactors, kpis] = await Promise.all([
      api.crashes(f),
      api.byDay(f),
      api.byBorough({ from: f.from, to: f.to }),
      api.topFactors(f),
      api.kpis(f),
    ]);
    renderKpis(kpis);
    renderByDay(byDay);
    renderByBorough(byBorough);
    renderTopFactors(topFactors);
    const plotted = renderCrashes(crashes.rows);
    if (crashes.truncated) {
      showBanner(`Showing first ${crashes.limit.toLocaleString()} crashes (results truncated). Plotted ${plotted} on the map.`);
    }
  } catch (err) {
    showBanner(`Error loading data: ${err.message}`);
  }
}

function init() {
  setupTabs();
  onFilterChange(reload);
  setupForm(() => {
    // Switch back to Explore and reload after a successful POST
    document.querySelector('nav button[data-tab="explore"]').click();
    reload();
  });
  reload();
}

document.addEventListener("DOMContentLoaded", init);
