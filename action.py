"""Action weekly deals ("Wochenangebote") – scraped from action.com (Action is not on marktguru).

The page is a Next.js app; the product data is embedded as React flight JSON.  Each product with isDeal=True becomes a
slim offer dict (same format as offers.py catalogs).  Deals run Wednesday–Tuesday; the page states the date range.
"""
import datetime as _dt
import html
import json
import os
import re
import time
import urllib.request

from core import HERE, DATA_ROOT, read_json, write_json

ACTION_URL = "https://www.action.com/de-de/wochenangebote/"
ACTION_FILE = os.path.join(DATA_ROOT, "catalog", "action.json")
_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
       "Accept-Language": "de-DE,de;q=0.9"}
_UNITS = {"g": ("kg", 0.001), "kg": ("kg", 1), "ml": ("l", 0.001), "l": ("l", 1), "cl": ("l", 0.01)}


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def _flight_text(page):
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', page, re.S)
    out = []
    for c in chunks:
        try: out.append(json.loads('"' + c + '"'))
        except ValueError: pass
    return "".join(out)


def _balanced(txt, start):
    depth = 0
    for i in range(start, len(txt)):
        if txt[i] == "{": depth += 1
        elif txt[i] == "}":
            depth -= 1
            if depth == 0: return txt[start:i + 1]
    return None


def _products(txt):
    prods = {}
    for m in re.finditer(r'"product":(\{"id":"\d+")', txt):
        raw = _balanced(txt, m.start(1))
        if not raw: continue
        try: p = json.loads(raw)
        except ValueError: continue
        if p.get("id") and p.get("price"): prods[p["id"]] = p
    return list(prods.values())


def _validity(page, today=None):
    """'18.11. – 24.11.' somewhere in the visible text; fallback = current Wed..Tue."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", page))
    today = today or _dt.date.today()
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.\s*[–\-−]\s*(\d{1,2})\.(\d{1,2})\.", t)
    if m:
        d1, m1, d2, m2 = map(int, m.groups())
        y1 = today.year - 1 if (m1 == 12 and today.month == 1) else today.year
        y2 = y1 + 1 if m2 < m1 else y1
        try: return _dt.date(y1, m1, d1), _dt.date(y2, m2, d2)
        except ValueError: pass
    start = today - _dt.timedelta(days=(today.weekday() - 2) % 7)
    return start, start + _dt.timedelta(days=6)


def _pack(desc):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(g|kg|ml|l|cl)\b", (desc or "").lower())
    if m:
        unit, f = _UNITS[m.group(2)]
        return round(float(m.group(1).replace(",", ".")) * f, 4), unit
    m = re.search(r"(\d+)\s*-?\s*(?:teilig|stück|stk|er)\b", (desc or "").lower())
    if m: return float(m.group(1)), "Stk"
    return None, ""


def parse_page(page):
    frm, to = _validity(page)
    out = []
    for p in _products(_flight_text(page)):
        if not p.get("isDeal"): continue
        pr = p["price"]
        price = (pr.get("current") or {}).get("amount")
        if price is None: continue
        old = (pr.get("original") or {}).get("amount")
        desc = (p.get("description") or "").replace(" | ", " · ")
        vol, unit = _pack(desc)
        ref = None
        if vol and unit in ("kg", "l"): ref = round(price / vol, 2)
        brand = (p.get("brand") or {}).get("name") if isinstance(p.get("brand"), dict) else (p.get("brand") or "")
        out.append({"id": f"a{p['id']}", "store": "Action", "ind": 1002, "product": p.get("title") or "", "brand": brand or "",
                    "desc": desc[:100], "price": price, "oldPrice": old if old and old > price else None,
                    "refPrice": ref, "unit": unit, "volume": vol, "pack": "", "cat": "Wochenangebote", "catId": None,
                    "from": frm.isoformat(), "to": to.isoformat(), "loyalty": False,
                    "img": bool(p.get("image")), "imgUrl": p["image"].replace("/image/upload/", "/image/upload/t_digital_product_image/w_256/") + ".webp" if p.get("image") else None,
                    "url": p.get("href") or ACTION_URL, "zip": "action"})
    return out


def fetch_action():
    return parse_page(_get(ACTION_URL))


def refresh_action(force=False):
    cur = read_json(ACTION_FILE, None)
    if cur and not force and time.time() - cur.get("ts", 0) < 20 * 3600: return cur
    offers = fetch_action()
    if not offers and cur: return cur
    data = {"updated": time.strftime("%Y-%m-%d %H:%M"), "ts": time.time(), "offers": offers}
    os.makedirs(os.path.dirname(ACTION_FILE), exist_ok=True)
    write_json(ACTION_FILE, data)
    print("action refreshed:", len(offers), "offers")
    return data


def load_action():
    return read_json(ACTION_FILE, None)
