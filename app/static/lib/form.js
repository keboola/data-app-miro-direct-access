import { api } from "./api.js";

const NUMERIC = [
  "latitude", "longitude",
  "persons_injured", "persons_killed",
  "pedestrians_injured", "pedestrians_killed",
  "cyclist_injured", "cyclist_killed",
  "motorist_injured", "motorist_killed",
];

export function setupForm(onSuccess) {
  const form = document.getElementById("crash-form");
  const status = document.getElementById("form-status");

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    status.className = "";
    status.textContent = "Submitting...";

    const data = Object.fromEntries(new FormData(form).entries());
    for (const k of NUMERIC) {
      if (data[k] === "" || data[k] == null) {
        if (k === "latitude" || k === "longitude") continue; // required
        data[k] = 0;
      } else {
        data[k] = Number(data[k]);
      }
    }

    try {
      const out = await api.createCrash(data);
      status.className = "ok";
      status.textContent = `Saved. collision_id = ${out.collision_id}`;
      form.reset();
      onSuccess?.();
    } catch (err) {
      status.className = "error";
      status.textContent = `Error: ${err.message}`;
    }
  });
}
