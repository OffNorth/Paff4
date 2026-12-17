// Réglages par défaut, partagés par background.js et popup.js.
const DEFAULTS = {
  enabled: true,
  contact: "",
  template: "Nouveau token migré : {name} (${symbol}) — MC ${mc} — CA : {mint}",
  minMc: 0,
  intervalSec: 30,
  // Telegram
  tgToken: "",
  tgChat: "",
  waitReply: true,
  replyTimeoutSec: 90,
  // Liens des boutons ({mint} = adresse du token, {pair} = adresse de la pool)
  linkAxiom: "https://axiom.trade/meme/{pair}",
  linkTerminal: "https://trade.padre.gg/trade/solana/{mint}",
  linkFomo: "https://fomo.family/tokens/solana/{mint}",
};
