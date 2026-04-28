const BASE = "/api";

async function getJSON(path, params) {
  const url = new URL(BASE + path, window.location.origin);
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
    }
  }
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
  return r.json();
}

async function postJSON(path, body) {
  const r = await fetch(BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const detail = await r.text();
    throw new Error(detail || r.statusText);
  }
  return r.json();
}

export const api = {
  crashes:    (f) => getJSON("/crashes", f),
  byDay:      (f) => getJSON("/stats/by-day", f),
  byBorough:  (f) => getJSON("/stats/by-borough", f),
  topFactors: (f) => getJSON("/stats/top-factors", f),
  kpis:       (f) => getJSON("/stats/kpis", f),
  createCrash:(b) => postJSON("/crashes", b),
};
