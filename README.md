# FlipFinder – underpriced-listing agent (Italy)

Scans eBay.it (official API) and Subito.it, has a free Gemini model identify + value each new listing
(photos included), cross-checks against live eBay.it comparables, and pings you on Telegram
only when the estimated net profit clears your thresholds.

## Setup (10 minutes)
1. **Telegram**: message @BotFather → /newbot → copy the token. Message your bot once, then open
   `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id`.
2. **eBay keys** (free): developer.ebay.com → Application Keys → Production → App ID = client id, Cert ID = secret.
3. **Gemini key** (free, no card): aistudio.google.com/apikey.
4. `cp .env.example .env` and fill it in.
5. `pip install -r requirements.txt`
6. Test: set `dry_run: true` in config.yaml, then `python main.py`
7. Run forever: `python main.py --loop`  (or push to GitHub, add the 5 secrets (GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, EBAY_CLIENT_ID, EBAY_CLIENT_SECRET), and the included
   workflow runs it every ~10 min in the cloud - ideal on a Chromebook).

## Tuning
Everything lives in `config.yaml`: niche keywords, profit/ROI/confidence thresholds, fees, region.
Start with ONE niche, watch the alerts for a week, and adjust.

## Honest limitations
- Subito parsing is best-effort: if they change their page layout or block you, `[subito]` warnings appear in the log.
- eBay's API gives active listings, not sold prices, so comps are asking-price medians (trimmed). Treat estimates as a guide.
- Vinted and Facebook Marketplace are NOT included (anti-bot + terms of service). Use their saved-search notifications manually.
- The AI can misjudge fakes/condition from photos. Always check the listing before buying.
- Frequent regular reselling in Italy needs a partita IVA; talk to a commercialista.
