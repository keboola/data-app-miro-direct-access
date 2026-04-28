export function readFilters() {
  return {
    borough: document.getElementById("f-borough").value || undefined,
    from:    document.getElementById("f-from").value    || undefined,
    to:      document.getElementById("f-to").value      || undefined,
  };
}

export function onFilterChange(handler) {
  document.getElementById("f-reload").addEventListener("click", handler);
  // Live updates on date change
  for (const id of ["f-borough", "f-from", "f-to"]) {
    document.getElementById(id).addEventListener("change", handler);
  }
}
