import sys, time, yaml, html
from dotenv import load_dotenv
load_dotenv()
from db import DB
from sources import ebay_listings, subito_listings
from valuation import appraise, QuotaError
import notify

def load_cfg():
    with open("config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)

def collect(cfg):
    out = []
    for s in cfg["searches"]:
        for kw in s["keywords"]:
            out += ebay_listings(kw, cfg["max_buy_price_eur"])
            for region in s.get("subito_regions", ["italia"]):
                out += subito_listings(kw, region, s.get("subito_category", "console-e-videogiochi"),
                                       cfg["max_buy_price_eur"])
            time.sleep(1.5)  # be polite
    return out

def prefilter(l, cfg, excl):
    if l["price"] <= 0 or l["price"] > cfg["max_buy_price_eur"]:
        return False
    t = (l["title"] + " " + l["desc"]).lower()
    return not any(w in t for w in excl)

def fmt(l, a):
    flags = ", ".join(a.get("red_flags") or []) or "none spotted"
    c = a.get("comps")
    comp = f"{c['n']} eBay.it comps, median {c['median']:.0f}€" if c else "no market comps (AI estimate only)"
    return (f"<b>{html.escape(a['identified'])}</b>\n"
            f"Asking <b>{l['price']:.0f}€</b> → est. resale <b>{a['est_value']:.0f}€</b>\n"
            f"Net profit ≈ <b>{a['net_profit']:.0f}€</b> (ROI {a['roi']*100:.0f}%)\n"
            f"Confidence {a['confidence']*100:.0f}% | {comp}\n"
            f"Why: {html.escape(a.get('why_deal',''))}\n"
            f"Red flags: {html.escape(flags)}\n"
            f"{l['source']} · {html.escape(l['location'])}\n{l['url']}")

def run_once(cfg, db):
    excl = [w.lower() for s in cfg["searches"] for w in s.get("exclude_words", [])]
    listings = {l["id"]: l for l in collect(cfg)}.values()
    new = [l for l in listings if not db.is_seen(l["id"]) and prefilter(l, cfg, excl)]
    print(f"[run] {len(listings)} listings, {len(new)} new after filters")
    for l in new[: cfg["max_new_listings_per_run"]]:
        try:
            a = appraise(l, cfg)
        except QuotaError as e:
            print(f"[appraise] {e}"); break
        except Exception as e:
            print(f"[appraise] failed for {l['url']}: {e}")
            continue
        if not a or not a.get("category_ok", True):
            db.save(l); continue
        good = (a["net_profit"] >= cfg["min_profit_eur"] and a["roi"] >= cfg["min_roi"]
                and a["confidence"] >= cfg["min_confidence"])
        db.save(l, alerted=good, est_value=a["est_value"], profit=a["net_profit"])
        if good:
            notify.send(fmt(l, a), l["images"][0] if l["images"] else None, cfg["dry_run"])
    print("[run] done")

if __name__ == "__main__":
    cfg, db = load_cfg(), DB()
    if "--loop" in sys.argv:           # run forever, every 5 minutes
        while True:
            run_once(cfg, db); time.sleep(300)
    else:
        run_once(cfg, db)
