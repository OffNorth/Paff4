const DEFAULTS = {
  enabled: true,
  contact: "",
  template: "Nouveau token migré : {name} (${symbol}) — MC ${mc} — CA : {mint}",
  minMc: 0,
  intervalSec: 30,
};
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const time = (t) => (t ? new Date(t).toLocaleTimeString("fr-FR") : "—");

async function load() {
  const { settings = {} } = await chrome.storage.local.get("settings");
  const s = { ...DEFAULTS, ...settings };
  $("enabled").checked = s.enabled;
  $("contact").value = s.contact;
  $("template").value = s.template;
  $("minMc").value = s.minMc;
  $("intervalSec").value = s.intervalSec;
  render();
}

async function render() {
  const { status = {}, history = [] } = await chrome.storage.local.get(["status", "history"]);
  const last = status.lastMigration;
  $("status").innerHTML =
    `Flux Pump.fun : <b>${esc(status.ws || "—")}</b><br>` +
    `Dernière migration : ${last ? esc(last.mint.slice(0, 8)) + "… à " + time(last.at) : "—"}<br>` +
    `En attente d'envoi : ${status.queue ?? 0}` +
    (status.lastError ? `<br><span class="err">⚠️ ${esc(status.lastError)}</span>` : "");
  $("history").innerHTML = history
    .map((h) => `<li>${h.ok ? "✅" : h.skipped ? "⏭️" : "❌"} ${time(h.at)} — ${esc(h.text || h.mint)}${h.error ? ` <span class="err">(${esc(h.error)})</span>` : ""}</li>`)
    .join("");
}

$("save").onclick = async () => {
  const settings = {
    enabled: $("enabled").checked,
    contact: $("contact").value.trim(),
    template: $("template").value.trim() || DEFAULTS.template,
    minMc: Math.max(0, Number($("minMc").value) || 0),
    intervalSec: Math.max(10, Number($("intervalSec").value) || DEFAULTS.intervalSec),
  };
  await chrome.storage.local.set({ settings });
  chrome.runtime.sendMessage({ a: "settingsChanged" });
  $("save").textContent = "Enregistré ✓";
  setTimeout(() => ($("save").textContent = "Enregistrer"), 1200);
};
$("test").onclick = () => chrome.runtime.sendMessage({ a: "test" });
$("clear").onclick = () => chrome.runtime.sendMessage({ a: "clearQueue" });

chrome.storage.onChanged.addListener(render);
load();
