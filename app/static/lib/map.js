let map;
let layer;

function ensureMap() {
  if (map) return map;
  // Point Leaflet at our vendored marker images
  L.Icon.Default.imagePath = "/static/vendor/images/";
  map = L.map("map").setView([40.7128, -74.0060], 11);  // NYC
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "© OpenStreetMap",
    maxZoom: 19,
  }).addTo(map);
  layer = L.layerGroup().addTo(map);
  return map;
}

export function renderCrashes(rows) {
  ensureMap();
  layer.clearLayers();
  let plotted = 0;
  for (const r of rows) {
    if (r.latitude == null || r.longitude == null) continue;
    if (r.latitude === 0 && r.longitude === 0) continue;
    const killed = r.persons_killed || 0;
    const color = killed > 0 ? "#c0392b" : "#2980b9";
    L.circleMarker([r.latitude, r.longitude], {
      radius: 4, color, fillColor: color, fillOpacity: 0.7, weight: 1,
    }).bindPopup(popupHtml(r)).addTo(layer);
    plotted++;
  }
  return plotted;
}

function popupHtml(r) {
  const parts = [
    `<strong>${r.crash_date || ""} ${r.crash_time || ""}</strong>`,
    r.borough ? `<div>${r.borough}</div>` : "",
    r.on_street_name ? `<div>${r.on_street_name}</div>` : "",
    `<div>Injured: ${r.persons_injured ?? 0} · Killed: ${r.persons_killed ?? 0}</div>`,
  ];
  return parts.filter(Boolean).join("");
}
