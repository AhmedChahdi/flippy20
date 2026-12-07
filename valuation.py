import base64, json, os, re, time
import requests
from sources import ebay_comps

class QuotaError(Exception):
    pass

SYSTEM = """You are an expert Italian resale appraiser (retro games, vintage electronics, collectibles).
Given a marketplace listing, identify exactly what the item is and estimate what it would sell for
on the Italian/European second-hand market in the condition shown. Be conservative: if photos
or text don't prove the item is complete/working/genuine, lower confidence and value.
Watch for fakes, replicas, region/model variants, missing parts, and 'lotto' bundles (value each piece).
Reply with ONLY a JSON object:
{"identified": "precise item name/model", "search_query": "short eBay query to find comparables",
 "est_resale_eur": number (realistic sell price, not asking price), "confidence": 0-1,
 "red_flags": ["..."], "why_deal": "one sentence", "category_ok": true/false}"""

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

def _image_part(url):
    try:
        r = requests.get(url, timeout=15)
        if r.ok and len(r.content) < 4_000_000:
            mime = r.headers.get("content-type", "image/jpeg").split(";")[0]
            return {"inline_data": {"mime_type": mime, "data": base64.b64encode(r.content).decode()}}
    except Exception:
        pass
    return None

def _call_gemini(parts, cfg):
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY missing")
    body = {"system_instruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"}}
    for attempt in range(3):
        r = requests.post(API.format(model=cfg["model"]), params={"key": key}, json=body, timeout=60)
        if r.status_code == 429:
            if attempt == 2:
                raise QuotaError("Gemini free-tier limit reached; stopping this run")
            time.sleep(20 * (attempt + 1))
            continue
        if r.status_code != 200:
            raise RuntimeError(f"Gemini HTTP {r.status_code}: {r.text[:200]}")
        j = r.json()
        try:
            return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
        except Exception:
            return ""
    return ""

def appraise(listing, cfg):
    parts = [{"text": f"Title: {listing['title']}\nDescription: {listing['desc']}\n"
                      f"Asking price: {listing['price']} EUR\nLocation: {listing['location']}\n"
                      f"Source: {listing['source']}"}]
    for u in listing["images"][:2]:
        p = _image_part(u)
        if p:
            parts.append(p)
    txt = _call_gemini(parts, cfg)
    time.sleep(cfg.get("llm_delay_seconds", 6))   # stay under free-tier requests/minute
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    a = json.loads(m.group(0))
    if not a.get("identified"):
        return None

    comps = ebay_comps(a.get("search_query") or a["identified"])
    est = float(a.get("est_resale_eur", 0))
    a["comps"] = comps
    if comps:
        est = min(est, comps["median"]) if est > comps["median"] else (est + comps["median"]) / 2
        a["confidence"] = min(1.0, float(a.get("confidence", 0.5)) + 0.1)
    else:
        a["confidence"] = float(a.get("confidence", 0.5)) * 0.85
    fees = est * cfg["resale_fee_pct"]
    a["est_value"] = round(est, 2)
    a["net_profit"] = round(est - fees - cfg["shipping_cost_eur"] - listing["price"], 2)
    a["roi"] = round(a["net_profit"] / max(listing["price"], 1), 2)
    return a
