# Paff4 — Migrations Pump.fun → WhatsApp → Telegram

Extension Chrome qui repère en direct les **memecoins Pump.fun qui migrent**, les envoie
à un **agent IA sur WhatsApp** pour analyse, puis transfère sa **réponse sur Telegram**
avec des boutons pour ouvrir le token sur **Axiom**, **Terminal**, **Fomo** et **DexScreener**.

```
Pump.fun (migration)  ──▶  Extension Chrome  ──▶  Agent sur WhatsApp Web
                                  ▲                        │
                                  └──── réponse de l'agent ◀┘
                                  │
                                  ▼
                       Telegram : token + analyse + boutons
                       [ Axiom ] [ Terminal ] [ Fomo ] [ Dex ]
```

## Fonctionnement

1. **Détection** : l'extension écoute le flux temps réel de PumpPortal (`subscribeMigration`).
2. **Infos du token** : nom, symbole, market cap et pool récupérés sur DexScreener.
3. **Envoi à l'agent** : l'extension pilote l'onglet WhatsApp Web ouvert (recherche du
   contact, saisie, envoi), comme si tu tapais le message toi-même.
4. **Lecture de la réponse** : elle attend que l'agent ait fini de répondre (plusieurs
   messages regroupés, réponse complète après 6 s sans nouveau message).
5. **Telegram** : un message avec le token, la réponse de l'agent et des boutons part
   vers ton bot Telegram. Sans réponse de l'agent, le token est quand même envoyé.

## Installation

1. Télécharge le dépôt (**Code → Download ZIP**) et dézippe-le.
2. Dans Chrome, ouvre `chrome://extensions` et active le **Mode développeur**.
3. Clique **Charger l'extension non empaquetée** et choisis le dossier
   [`whatsapp-migration-bot`](whatsapp-migration-bot/).
4. Ouvre [web.whatsapp.com](https://web.whatsapp.com), connecte-toi et **laisse l'onglet ouvert**.
5. Clique sur l'icône de l'extension et remplis les réglages ci-dessous.
6. **Enregistrer**, puis **Tester Telegram** et **Envoyer un test**.

## Réglages

| Réglage | Description | Défaut |
|---|---|---|
| Contact de l'agent | Nom exact du contact dans WhatsApp, ou numéro avec indicatif (`+33…`) | — |
| Message | Texte envoyé à l'agent. Variables : `{name}` `{symbol}` `{mc}` `{mint}` `{dex}` `{pump}` | `Nouveau token migré : {name} (${symbol}) — MC ${mc} — CA : {mint}` |
| MC minimum | Ignore les tokens sous cette market cap ($) | 0 (tout) |
| Délai entre envois | Pause minimale entre deux messages WhatsApp | 30 s |
| Token du bot | Token Telegram obtenu via [@BotFather](https://t.me/BotFather) | — |
| Chat ID | Ton ID ([@userinfobot](https://t.me/userinfobot)) ou celui d'un groupe/canal (`-100…`) | — |
| Attendre la réponse | Lire la réponse de l'agent avant d'envoyer sur Telegram | activé |
| Attente max | Temps max d'attente de la réponse | 90 s |
| Liens des boutons | URL des boutons Axiom / Terminal / Fomo. `{mint}` = token, `{pair}` = pool. Vide = pas de bouton | voir ci-dessous |

Liens par défaut (à vérifier, et à compléter avec tes codes de parrainage si besoin) :

- Axiom : `https://axiom.trade/meme/{pair}`
- Terminal (Padre) : `https://trade.padre.gg/trade/solana/{mint}`
- Fomo : `https://fomo.family/tokens/solana/{mint}`

## Structure

```
whatsapp-migration-bot/
├── manifest.json    # extension Chrome (Manifest V3)
├── defaults.js      # réglages par défaut
├── background.js    # flux PumpPortal, file d'envoi, lecture des réponses, Telegram
├── content.js       # actions dans la page WhatsApp Web
├── popup.html/.js   # fenêtre de réglages et historique
└── README.md        # guide détaillé de l'extension
```

## Limites

- Le PC, Chrome et l'onglet WhatsApp Web doivent rester ouverts. Si l'onglet est fermé,
  les messages attendent dans une file (30 max) et partent à sa réouverture.
- L'extension dépend de l'interface de WhatsApp Web : une mise à jour de WhatsApp peut
  casser l'envoi ou la lecture des réponses. L'erreur s'affiche dans l'extension.
- C'est de l'automatisation que WhatsApp n'autorise pas officiellement : garde un rythme
  raisonnable (délai ≥ 30 s) pour limiter le risque de blocage du numéro.
- Outil d'information uniquement : la réponse d'un agent n'est pas un conseil
  d'investissement. DYOR.
