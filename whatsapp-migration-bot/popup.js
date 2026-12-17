const TEXT_FIELDS = ["tgToken", "tgChat", "linkAxiom", "linkTerminal", "linkFomo"];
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
  for (const k of TEXT_FIELDS) $(k).value = s[k];
  $("waitReply").checked = s.waitReply;
  $("replyTimeoutSec").value = s.replyTimeoutSec;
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
    .map((h) => `<li>${h.ok ? "✅" : h.skipped ? "⏭️" : "❌"} ${time(h.at)} — ${esc(h.text || h.mint)}${h.reply ? `<br>🤖 ${esc(h.reply.slice(0, 200))}` : ""}${h.error ? ` <span class="err">(${esc(h.error)})</span>` : ""}</li>`)
    .join("");
}

$("save").onclick = async () => {
  const settings = {
    enabled: $("enabled").checked,
    contact: $("contact").value.trim(),
    template: $("template").value.trim() || DEFAULTS.template,
    minMc: Math.max(0, Number($("minMc").value) || 0),
    intervalSec: Math.max(10, Number($("intervalSec").value) || DEFAULTS.intervalSec),
    waitReply: $("waitReply").checked,
    replyTimeoutSec: Math.max(10, Number($("replyTimeoutSec").value) || DEFAULTS.replyTimeoutSec),
  };
  for (const k of TEXT_FIELDS) settings[k] = $(k).value.trim();
  await chrome.storage.local.set({ settings });
  chrome.runtime.sendMessage({ a: "settingsChanged" });
  $("save").textContent = "Enregistré ✓";
  setTimeout(() => ($("save").textContent = "Enregistrer"), 1200);
};
$("test").onclick = () => chrome.runtime.sendMessage({ a: "test" });
$("testTg").onclick = async () => {
  const r = await chrome.runtime.sendMessage({ a: "testTelegram" });
  $("testTg").textContent = r && r.ok ? "Telegram OK ✓" : "Erreur : " + ((r && r.error) || "?");
  setTimeout(() => ($("testTg").textContent = "Tester Telegram"), 4000);
};
$("clear").onclick = () => chrome.runtime.sendMessage({ a: "clearQueue" });

chrome.storage.onChanged.addListener(render);
load();
