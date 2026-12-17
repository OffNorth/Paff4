// Script injecté dans web.whatsapp.com : actions simples et synchrones,
// pilotées pas à pas par background.js (qui gère les attentes).

const norm = (s) => (s || "").replace(/\s+/g, " ").trim().toLowerCase();

function searchBox() {
  return document.querySelector(
    '#side div[contenteditable="true"], #side input[type="text"], #side input[role="textbox"]'
  );
}

function editor() {
  const inFooter = document.querySelector('#main footer div[contenteditable="true"]');
  if (inFooter) return inFooter;
  const all = document.querySelectorAll('#main div[contenteditable="true"]');
  return all.length ? all[all.length - 1] : null;
}

function chatTitle() {
  const header = document.querySelector("#main header");
  if (!header) return null;
  const span = header.querySelector("span[title]") || header.querySelector('span[dir="auto"]');
  return ((span && (span.getAttribute("title") || span.textContent)) || header.innerText || "").trim();
}

function findInList(name) {
  const wanted = norm(name);
  for (const span of document.querySelectorAll("#pane-side span[title]")) {
    if (norm(span.getAttribute("title")) === wanted) return span;
  }
  return null;
}

function clickEl(el) {
  const target = el.closest('[role="listitem"], [role="row"], [role="gridcell"]') || el;
  for (const type of ["mousedown", "mouseup", "click"]) {
    target.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, view: window }));
  }
}

function typeInto(el, text) {
  el.focus();
  if (el.tagName === "INPUT") {
    const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    setter.call(el, text);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    return;
  }
  document.execCommand("selectAll", false);
  document.execCommand("delete", false);
  if (text) document.execCommand("insertText", false, text);
}

function sendButton() {
  const icon = document.querySelector(
    '#main footer span[data-icon="send"], #main footer span[data-icon="wds-ic-send-filled"]'
  );
  if (icon) return icon.closest("button, [role='button']") || icon;
  for (const b of document.querySelectorAll(
    "#main footer button[aria-label], #main footer [role='button'][aria-label]"
  )) {
    if (/send|envoyer/i.test(b.getAttribute("aria-label"))) return b;
  }
  return null;
}

// Messages reçus (bulles de gauche) actuellement affichés dans la conversation.
function incomingRows() {
  const rows = [];
  for (const el of document.querySelectorAll("#main [data-id]")) {
    if (el.parentElement && el.parentElement.closest("[data-id]")) continue; // message cité
    const id = el.getAttribute("data-id") || "";
    const isIn = id.startsWith("false_") || el.classList.contains("message-in") || el.querySelector(".message-in");
    const isOut = id.startsWith("true_") || el.classList.contains("message-out") || el.querySelector(".message-out");
    if (isIn && !isOut) rows.push(el);
  }
  return rows;
}

function messageText(row) {
  const span = row.querySelector("span.selectable-text");
  const pre = row.querySelector("[data-pre-plain-text]");
  return ((span && span.innerText) || (pre && pre.innerText) || "").trim();
}

const actions = {
  ping: () => ({ ok: true, ready: !!document.querySelector("#side, #pane-side") }),

  currentChat: () => ({ ok: true, title: chatTitle() }),

  openChat: ({ name }) => {
    const hit = findInList(name);
    if (hit) {
      clickEl(hit);
      return { ok: true, step: "clicked" };
    }
    const box = searchBox();
    if (!box) return { ok: false, error: "barre de recherche introuvable" };
    typeInto(box, name);
    return { ok: true, step: "searching" };
  },

  clickResult: ({ name }) => {
    const hit = findInList(name);
    if (!hit) return { ok: false };
    clickEl(hit);
    return { ok: true };
  },

  compose: ({ text }) => {
    const ed = editor();
    if (!ed) return { ok: false, error: "zone de texte introuvable" };
    typeInto(ed, text);
    return { ok: true };
  },

  composerText: () => {
    const ed = editor();
    return { ok: !!ed, text: ed ? ed.innerText.replace(/\u200b/g, "").trim() : null };
  },

  incomingIds: () => ({ ok: true, ids: incomingRows().map((r) => r.getAttribute("data-id")) }),

  incoming: ({ exclude }) => {
    const skip = new Set(exclude || []);
    const messages = incomingRows()
      .filter((r) => !skip.has(r.getAttribute("data-id")))
      .map((r) => ({ id: r.getAttribute("data-id"), text: messageText(r) }));
    return { ok: true, messages };
  },

  send: () => {
    const btn = sendButton();
    if (btn) {
      clickEl(btn);
      return { ok: true, via: "button" };
    }
    const ed = editor();
    if (!ed) return { ok: false, error: "bouton d'envoi introuvable" };
    ed.focus();
    for (const type of ["keydown", "keypress", "keyup"]) {
      ed.dispatchEvent(new KeyboardEvent(type, {
        key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true,
      }));
    }
    return { ok: true, via: "enter" };
  },
};

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  const fn = msg && actions[msg.a];
  if (!fn) return;
  try {
    reply(fn(msg));
  } catch (e) {
    reply({ ok: false, error: String(e && e.message ? e.message : e) });
  }
});
