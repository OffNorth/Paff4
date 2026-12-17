// Écoute les migrations Pump.fun (PumpPortal) et les envoie à un contact WhatsApp Web.

const WS_URL = "wss://pumpportal.fun/api/data";
importScripts("defaults.js");
const MAX_QUEUE = 30;
const MAX_ATTEMPTS = 3;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const store = chrome.storage.local;

async function getSettings() {
  const { settings = {} } = await store.get("settings");
  return { ...DEFAULTS, ...settings };
}

async function setStatus(patch) {
  const { status = {} } = await store.get("status");
  await store.set({ status: { ...status, ...patch, updatedAt: Date.now() } });
}

async function addHistory(entry) {
  const { history = [] } = await store.get("history");
  history.unshift({ at: Date.now(), ...entry });
  await store.set({ history: history.slice(0, 30) });
}

// ---------- garder le service worker éveillé ----------
// Chrome tue un service worker inactif après 30 s ; un appel d'API régulier le maintient.
setInterval(() => chrome.runtime.getPlatformInfo(() => {}), 20000);
chrome.alarms.create("tick", { periodInMinutes: 1 });
chrome.alarms.onAlarm.addListener(() => {
  start();
  processQueue();
});

// ---------- WebSocket PumpPortal ----------
let ws = null;

async function start() {
  const s = await getSettings();
  if (!s.enabled) {
    if (ws) ws.close();
    return;
  }
  if (ws && (ws.readyState === WebSocket.CONNECTING || ws.readyState === WebSocket.OPEN)) return;
  ws = new WebSocket(WS_URL);
  ws.onopen = () => {
    ws.send(JSON.stringify({ method: "subscribeMigration" }));
    setStatus({ ws: "connecté" });
  };
  ws.onmessage = (e) => {
    let m;
    try {
      m = JSON.parse(e.data);
    } catch {
      return;
    }
    if (m && m.mint && (!m.txType || /migrat/i.test(m.txType))) {
      onMigration(m.mint).catch((err) => setStatus({ lastError: String(err) }));
    }
  };
  ws.onclose = () => {
    ws = null;
    setStatus({ ws: "déconnecté" });
    setTimeout(start, 5000);
  };
  ws.onerror = () => {
    try {
      ws.close();
    } catch {}
  };
}

// ---------- infos du token ----------
async function lookup(mint) {
  for (const wait of [5000, 20000]) {
    await sleep(wait);
    try {
      const r = await fetch(`https://api.dexscreener.com/latest/dex/tokens/${mint}`);
      const pairs = (await r.json()).pairs || [];
      if (pairs.length) {
        const best = pairs.reduce((a, b) =>
          ((b.liquidity || {}).usd || 0) > ((a.liquidity || {}).usd || 0) ? b : a
        );
        return {
          name: best.baseToken && best.baseToken.name,
          symbol: best.baseToken && best.baseToken.symbol,
          mc: best.marketCap || best.fdv || null,
          pair: best.pairAddress || null,
        };
      }
    } catch {}
  }
  return { name: null, symbol: null, mc: null, pair: null };
}

function fmtUsd(n) {
  if (n == null) return "?";
  if (n >= 1e6) return (n / 1e6).toFixed(2).replace(/\.?0+$/, "") + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K";
  return String(Math.round(n));
}

function buildText(template, t) {
  const values = {
    name: t.name || "?",
    symbol: t.symbol || "?",
    mc: fmtUsd(t.mc),
    mint: t.mint,
    dex: `https://dexscreener.com/solana/${t.mint}`,
    pump: `https://pump.fun/coin/${t.mint}`,
  };
  // Les retours à la ligne sont remplacés : dans WhatsApp, Entrée = envoyer.
  return template.replace(/\{(\w+)\}/g, (all, k) => (k in values ? values[k] : all)).replace(/\s*\n\s*/g, " ");
}

const inFlight = new Set(); // anti-doublon immédiat (avant toute écriture en stockage)

async function onMigration(mint) {
  if (inFlight.has(mint)) return;
  inFlight.add(mint);
  setTimeout(() => inFlight.delete(mint), 10 * 60 * 1000);
  const s = await getSettings();
  if (!s.enabled) return;
  const { seen = [] } = await store.get("seen");
  if (seen.includes(mint)) return;
  seen.push(mint);
  await store.set({ seen: seen.slice(-2000) });
  await setStatus({ lastMigration: { mint, at: Date.now() } });

  const info = await lookup(mint);
  if (s.minMc > 0 && info.mc != null && info.mc < s.minMc) {
    await addHistory({ mint, ok: false, skipped: true, error: `MC $${fmtUsd(info.mc)} < minimum` });
    return;
  }
  await enqueue(buildText(s.template, { ...info, mint }), mint, { ...info, mint });
}

// ---------- file d'envoi ----------
async function enqueue(text, mint = null, info = null) {
  const { queue = [] } = await store.get("queue");
  queue.push({ text, mint, info, attempts: 0, addedAt: Date.now() });
  await store.set({ queue: queue.slice(-MAX_QUEUE) });
  processQueue();
}

let busy = false;

async function processQueue() {
  if (busy) return;
  busy = true;
  try {
    while (true) {
      const s = await getSettings();
      const { queue = [], lastSendAt = 0 } = await store.get(["queue", "lastSendAt"]);
      await setStatus({ queue: queue.length });
      if (!queue.length) return;
      if (!s.contact) {
        await setStatus({ lastError: "Aucun contact configuré" });
        return;
      }
      const wait = lastSendAt + s.intervalSec * 1000 - Date.now();
      if (wait > 0) await sleep(wait);

      const tabs = await chrome.tabs.query({ url: "https://web.whatsapp.com/*" });
      if (!tabs.length) {
        await setStatus({ lastError: "Onglet WhatsApp Web fermé : ouvre web.whatsapp.com" });
        return; // l'alarme réessaie chaque minute
      }

      const snapshot = new Set(queue.map(key));
      const item = queue[0];
      let before = null;
      try {
        before = await sendToWhatsApp(tabs[0].id, s.contact, item.text);
        await setStatus({ lastError: null });
        queue.shift();
      } catch (err) {
        item.attempts += 1;
        await setStatus({ lastError: String(err.message || err) });
        if (item.attempts >= MAX_ATTEMPTS) {
          await addHistory({ mint: item.mint, text: item.text, ok: false, error: String(err.message || err) });
          queue.shift();
        }
      }
      if (before) await afterSend(tabs[0].id, s, item, before);

      // La file a pu recevoir de nouveaux éléments pendant l'envoi : on les garde.
      const { queue: latest = [] } = await store.get("queue");
      const fresh = latest.filter((i) => !snapshot.has(key(i)));
      await store.set({ queue: [...queue, ...fresh].slice(-MAX_QUEUE), lastSendAt: Date.now() });
    }
  } finally {
    busy = false;
  }
}

const key = (i) => i.addedAt + "|" + i.text;

// ---------- pilotage de WhatsApp Web ----------
async function cs(tabId, msg) {
  try {
    return await chrome.tabs.sendMessage(tabId, msg);
  } catch {
    return null; // script pas (encore) injecté
  }
}

async function waitFor(fn, timeoutMs, stepMs = 500) {
  const end = Date.now() + timeoutMs;
  while (Date.now() < end) {
    if (await fn()) return true;
    await sleep(stepMs);
  }
  return false;
}

const norm = (s) => (s || "").replace(/\s+/g, " ").trim().toLowerCase();
const sameChat = (title, name) => !!title && (norm(title) === norm(name) || norm(title).includes(norm(name)));

async function sendToWhatsApp(tabId, contact, text) {
  const phone = contact.replace(/[\s\-().]/g, "");
  if (/^\+?\d{6,}$/.test(phone)) return sendByPhone(tabId, phone.replace("+", ""), text);
  return sendByName(tabId, contact, text);
}

async function sendByName(tabId, name, text) {
  const ready = await waitFor(async () => (await cs(tabId, { a: "ping" }))?.ready, 30000);
  if (!ready) throw new Error("WhatsApp Web pas prêt (es-tu connecté ?)");

  const cur = await cs(tabId, { a: "currentChat" });
  if (!sameChat(cur?.title, name)) {
    const r = await cs(tabId, { a: "openChat", name });
    if (!r?.ok) throw new Error(r?.error || "impossible d'ouvrir la conversation");
    const opened = await waitFor(async () => {
      const c = await cs(tabId, { a: "currentChat" });
      if (sameChat(c?.title, name)) return true;
      await cs(tabId, { a: "clickResult", name });
      return false;
    }, 15000, 1000);
    if (!opened) throw new Error(`Conversation « ${name} » introuvable`);
  }
  return typeAndSend(tabId, text, true);
}

async function sendByPhone(tabId, digits, text) {
  const url = `https://web.whatsapp.com/send?phone=${digits}&text=${encodeURIComponent(text)}`;
  await chrome.tabs.update(tabId, { url });
  await sleep(3000);
  const prefilled = await waitFor(async () => {
    const r = await cs(tabId, { a: "composerText" });
    return r?.text;
  }, 45000, 1000);
  if (!prefilled) throw new Error("Numéro invalide ou WhatsApp Web pas chargé");
  return typeAndSend(tabId, text, false);
}

async function typeAndSend(tabId, text, type) {
  if (type) {
    const r = await cs(tabId, { a: "compose", text });
    if (!r?.ok) throw new Error(r?.error || "zone de texte introuvable");
    await sleep(700);
  }
  const head = text.slice(0, 15);
  const typed = await waitFor(async () => (await cs(tabId, { a: "composerText" }))?.text?.includes(head), 5000);
  if (!typed) throw new Error("Le texte n'a pas pu être saisi");

  // messages reçus déjà affichés : tout ce qui arrive ensuite = réponse de l'agent
  const before = (await cs(tabId, { a: "incomingIds" }))?.ids || [];
  const s = await cs(tabId, { a: "send" });
  if (!s?.ok) throw new Error(s?.error || "envoi impossible");
  const sent = await waitFor(async () => (await cs(tabId, { a: "composerText" }))?.text === "", 8000);
  if (!sent) throw new Error("Le message n'est pas parti");
  return before;
}

// ---------- réponse de l'agent → Telegram ----------
const REPLY_SETTLE_MS = 6000; // la réponse est complète quand rien ne change pendant 6 s

async function waitReply(tabId, before, timeoutSec) {
  const end = Date.now() + timeoutSec * 1000;
  let last = "";
  let stableSince = 0;
  while (Date.now() < end) {
    const r = await cs(tabId, { a: "incoming", exclude: before });
    const text = ((r && r.messages) || []).map((m) => m.text).filter(Boolean).join("\n\n");
    if (text) {
      if (text !== last) {
        last = text;
        stableSince = Date.now();
      } else if (Date.now() - stableSince >= REPLY_SETTLE_MS) {
        return text;
      }
    }
    await sleep(1000);
  }
  return last || null;
}

async function afterSend(tabId, s, item, before) {
  let reply = null;
  try {
    if (s.waitReply) reply = await waitReply(tabId, before, s.replyTimeoutSec);
    if (s.tgToken && s.tgChat) await sendTelegram(s, item, reply);
    await addHistory({ mint: item.mint, text: item.text, ok: true, reply });
  } catch (err) {
    const error = String(err.message || err);
    await setStatus({ lastError: error });
    await addHistory({ mint: item.mint, text: item.text, ok: true, reply, error });
  }
}

const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fillLink = (url, info) => url.replace(/\{mint\}/g, info.mint).replace(/\{pair\}/g, info.pair || info.mint);

function telegramPayload(s, item, reply) {
  const i = item.info;
  const lines = [];
  if (i) {
    lines.push(`🚀 <b>${esc(i.name || "?")}</b> ($${esc(i.symbol || "?")}) — MC $${fmtUsd(i.mc)}`);
    lines.push(`<code>${esc(i.mint)}</code>`);
  } else {
    lines.push(esc(item.text));
  }
  lines.push("");
  if (reply) {
    const short = reply.length > 3000 ? reply.slice(0, 3000) + "…" : reply;
    lines.push(`🤖 <b>Réponse de l'agent :</b>\n${esc(short)}`);
  } else if (s.waitReply) {
    lines.push("⏳ Pas de réponse de l'agent");
  }
  const buttons = i
    ? [["Axiom", s.linkAxiom], ["Terminal", s.linkTerminal], ["Fomo", s.linkFomo], ["Dex", "https://dexscreener.com/solana/{mint}"]]
        .filter(([, url]) => url)
        .map(([text, url]) => ({ text, url: fillLink(url, i) }))
    : [];
  return { text: lines.join("\n").trim(), buttons };
}

async function tgSend(s, text, buttons) {
  const body = { chat_id: s.tgChat, text, parse_mode: "HTML", disable_web_page_preview: true };
  if (buttons && buttons.length) body.reply_markup = { inline_keyboard: [buttons] };
  const r = await fetch(`https://api.telegram.org/bot${s.tgToken}/sendMessage`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  return data.ok ? null : data.description || `HTTP ${r.status}`;
}

async function sendTelegram(s, item, reply) {
  const { text, buttons } = telegramPayload(s, item, reply);
  let err = await tgSend(s, text, buttons);
  if (err && buttons.length && /button|url/i.test(err)) {
    // un lien de bouton refusé : on renvoie avec les liens dans le texte
    const links = buttons.map((b) => `<a href="${esc(b.url)}">${b.text}</a>`).join(" · ");
    err = await tgSend(s, text + "\n\n" + links, null);
  }
  if (err) throw new Error("Telegram : " + err);
}

// ---------- messages du popup ----------
chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (msg?.a === "test") {
    enqueue("Test de l'extension Migrations → WhatsApp ✅").then(() => reply({ ok: true }));
    return true;
  }
  if (msg?.a === "testTelegram") {
    getSettings()
      .then((s) => {
        if (!s.tgToken || !s.tgChat) throw new Error("Token ou chat Telegram manquant");
        return tgSend(s, "Test de l'extension Migrations → WhatsApp ✅", null);
      })
      .then((err) => reply(err ? { ok: false, error: err } : { ok: true }))
      .catch((e) => reply({ ok: false, error: String(e.message || e) }));
    return true;
  }
  if (msg?.a === "settingsChanged") {
    if (ws) ws.close(); // start() est relancé par onclose
    else start();
    processQueue();
    reply({ ok: true });
  }
  if (msg?.a === "clearQueue") {
    store.set({ queue: [] }).then(() => reply({ ok: true }));
    return true;
  }
});

chrome.runtime.onStartup.addListener(start);
chrome.runtime.onInstalled.addListener(start);
start();
processQueue();
