export function renderKpis(k) {
  document.getElementById("kpi-injured").textContent = k.persons_injured.toLocaleString();
  document.getElementById("kpi-killed").textContent  = k.persons_killed.toLocaleString();
  document.getElementById("kpi-total").textContent   = k.total_crashes.toLocaleString();
}
