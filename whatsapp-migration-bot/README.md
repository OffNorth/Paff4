# Migrations → WhatsApp (extension Chrome)

Écoute en direct les memecoins **Pump.fun qui migrent** (flux PumpPortal), récupère
nom / symbole / market cap sur DexScreener, puis **envoie un message à ton agent
dans WhatsApp Web**, comme si tu l'écrivais toi-même. Ensuite, elle **récupère la
réponse de l'agent et l'envoie sur Telegram**, avec des boutons Axiom, Terminal,
Fomo et Dex vers le token.

## Installation

1. Télécharge ce dossier (`whatsapp-migration-bot`) sur ton PC.
2. Dans Chrome, ouvre `chrome://extensions`, active **Mode développeur** (en haut à droite).
3. Clique **Charger l'extension non empaquetée** et choisis le dossier.
4. Ouvre **https://web.whatsapp.com** et connecte-toi (QR code). Laisse cet onglet ouvert.
5. Clique sur l'icône de l'extension :
   - **Contact de l'agent** : son nom exact tel qu'affiché dans WhatsApp
     (ex. `Agent Crypto`), ou son numéro avec indicatif (ex. `+33612345678`).
   - **Message** : modèle du texte envoyé. Variables : `{name}` `{symbol}` `{mc}`
     `{mint}` `{dex}` `{pump}`.
   - **MC minimum** : ignore les tokens sous cette market cap (0 = tout envoyer).
   - **Délai entre envois** : 30 s par défaut, pour ne pas spammer.
6. Section **Telegram** :
   - **Token du bot** : crée un bot avec @BotFather sur Telegram et colle son token.
   - **Chat ID** : ton identifiant (écris à @userinfobot pour l'avoir), ou celui
     d'un groupe/canal où le bot est ajouté (commence par `-100`).
   - **Attendre la réponse de l'agent** : la réponse est considérée complète quand
     l'agent n'écrit plus rien pendant 6 s (plusieurs messages sont regroupés).
     Sans réponse après l'attente max, le token part quand même sur Telegram
     avec « Pas de réponse de l'agent ».
   - **Liens des boutons** : `{mint}` = adresse du token, `{pair}` = adresse de la
     pool. Tu peux y ajouter tes codes de parrainage. Vide = pas de bouton.
7. **Enregistrer**, puis **Tester Telegram** et **Envoyer un test** pour vérifier.

## Bon à savoir

- Le PC, Chrome et l'onglet WhatsApp Web doivent rester ouverts. Si l'onglet est
  fermé, les messages attendent dans la file (30 max) et partent à la réouverture.
- Avec un **nom** de contact, l'extension ouvre la conversation sans recharger la page.
  Avec un **numéro**, elle recharge WhatsApp Web à chaque envoi (plus lent, mais
  marche même si le contact n'est pas dans ta liste).
- Les retours à la ligne du modèle sont remplacés par des espaces (Entrée = envoyer).
- Si WhatsApp change son interface, l'envoi peut casser : l'erreur s'affiche
  dans la fenêtre de l'extension.
- C'est de l'automatisation que WhatsApp n'autorise pas officiellement. Garde un
  rythme raisonnable (délai ≥ 30 s) pour limiter le risque.
