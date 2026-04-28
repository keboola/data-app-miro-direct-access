const charts = {};

function makeOrUpdate(id, type, data, options) {
  const ctx = document.getElementById(id).getContext("2d");
  if (charts[id]) {
    charts[id].data = data;
    charts[id].options = options;
    charts[id].update();
    return;
  }
  charts[id] = new Chart(ctx, { type, data, options });
}

export function renderByDay(rows) {
  makeOrUpdate("c-by-day", "line", {
    labels: rows.map(r => r.day),
    datasets: [{ label: "Crashes per day", data: rows.map(r => r.crashes), tension: 0.2 }],
  }, { responsive: true, maintainAspectRatio: false });
}

export function renderByBorough(rows) {
  makeOrUpdate("c-by-borough", "bar", {
    labels: rows.map(r => r.borough),
    datasets: [{ label: "Crashes by borough", data: rows.map(r => r.crashes) }],
  }, { responsive: true, maintainAspectRatio: false });
}

export function renderTopFactors(rows) {
  makeOrUpdate("c-top-factors", "bar", {
    labels: rows.map(r => r.factor),
    datasets: [{ label: "Top contributing factors", data: rows.map(r => r.crashes) }],
  }, { indexAxis: "y", responsive: true, maintainAspectRatio: false });
}
