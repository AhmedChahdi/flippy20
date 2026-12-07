"""Listing collectors. Each returns dicts: id, source, title, desc, price, url, images, location."""
import os, re, json, time, base64, statistics
import requests
from bs4 import BeautifulSoup

UA = ("Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# ---------------- eBay (official Browse API) ----------------
_ebay_token = {"v": None, "exp": 0}

def _ebay_auth():
    if _ebay_token["v"] and time.time() < _ebay_token["exp"] - 60:
        return _ebay_token["v"]
    cid, sec = os.getenv("EBAY_CLIENT_ID"), os.getenv("EBAY_CLIENT_SECRET")
    if not cid or not sec:
        return None
    auth = base64.b64encode(f"{cid}:{sec}".encode()).decode()
    r = requests.post("https://api.ebay.com/identity/v1/oauth2/token",
        headers={"Authorization": f"Basic {auth}", "Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "client_credentials", "scope": "https://api.ebay.com/oauth/api_scope"}, timeout=20)
    r.raise_for_status()
    j = r.json()
    _ebay_token.update(v=j["access_token"], exp=time.time() + j["expires_in"])
    return _ebay_token["v"]

def _ebay_search(q, max_price=None, newest=True, limit=50):
    tok = _ebay_auth()
    if not tok:
        return []
    flt = ["itemLocationCountry:IT", "buyingOptions:{FIXED_PRICE|AUCTION}"]
    if max_price:
        flt.append(f"price:[..{max_price}],priceCurrency:EUR")
    params = {"q": q, "limit": limit, "filter": ",".join(flt)}
    if newest:
        params["sort"] = "newlyListed"
    r = requests.get("https://api.ebay.com/buy/browse/v1/item_summary/search",
        headers={"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_IT"},
        params=params, timeout=20)
    if r.status_code != 200:
        print(f"[ebay] {r.status_code} {r.text[:200]}")
        return []
    return r.json().get("itemSummaries", [])

def ebay_listings(q, max_price):
    out = []
    for it in _ebay_search(q, max_price):
        try:
            price = float(it["price"]["value"])
        except Exception:
            continue
        imgs = [it["image"]["imageUrl"]] if it.get("image") else []
        out.append(dict(id="ebay:" + it["itemId"], source="eBay", title=it.get("title", ""),
            desc=it.get("shortDescription", ""), price=price, url=it.get("itemWebUrl", ""),
            images=imgs, location=it.get("itemLocation", {}).get("city", "")))
    return out

def ebay_comps(query):
    """Median asking price of comparable active eBay.it listings (Browse API has no sold data)."""
    prices = []
    for it in _ebay_search(query, newest=False, limit=40):
        try:
            prices.append(float(it["price"]["value"]))
        except Exception:
            pass
    if len(prices) < 4:
        return None
    prices.sort()
    trimmed = prices[: max(4, int(len(prices) * 0.7))]  # drop the dreamer-priced top 30%
    return dict(n=len(prices), median=statistics.median(trimmed), low=prices[0])

# ---------------- Subito.it (best-effort HTML/JSON parsing) ----------------
def _walk(o, found):
    if isinstance(o, dict):
        if "subject" in o and ("urls" in o or "features" in o) and ("images" in o or "urls" in o):
            found.append(o)
        for v in o.values():
            _walk(v, found)
    elif isinstance(o, list):
        for v in o:
            _walk(v, found)

def subito_listings(query, region="italia", category="console-e-videogiochi", max_price=None):
    url = f"https://www.subito.it/annunci-{region}/vendita/{category}/"
    params = {"q": query, "order": "datedesc"}
    if max_price:
        params["pe"] = int(max_price)
    try:
        r = requests.get(url, params=params, headers={"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9"}, timeout=25)
    except Exception as e:
        print(f"[subito] request failed: {e}")
        return []
    if r.status_code != 200:
        print(f"[subito] HTTP {r.status_code} for '{query}' (blocked or layout changed)")
        return []
    soup = BeautifulSoup(r.text, "html.parser")
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag:
        print("[subito] __NEXT_DATA__ not found - layout changed?")
        return []
    items = []
    _walk(json.loads(tag.string), items)
    out, seen = [], set()
    for it in items:
        try:
            link = it["urls"]["default"]
            if link in seen:
                continue
            seen.add(link)
            price = None
            for f in it.get("features", []):
                if f.get("uri") == "/price":
                    price = float(f["values"][0].get("key") or re.sub(r"[^\d.]", "", f["values"][0]["value"]))
            if price is None:
                continue
            imgs = [im.get("scale", [{}])[-1].get("uri") or im.get("uri") for im in it.get("images", [])[:3]]
            geo = it.get("geo", {})
            loc = (geo.get("town", {}) or {}).get("value", "") + " " + (geo.get("city", {}) or {}).get("shortName", "")
            out.append(dict(id="subito:" + str(it.get("urn") or link), source="Subito",
                title=it["subject"], desc=it.get("body", "")[:600], price=price, url=link,
                images=[i for i in imgs if i], location=loc.strip()))
        except Exception:
            continue
    return out
