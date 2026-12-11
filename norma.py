"""NORMA weekly offers – scraped from norma-online.de (Norma does not publish to marktguru).

The national offer pages are structured HTML (one <article class="produktBoxContainer"> per product); regional extras
need a branch cookie and are skipped.  Result format = the same slim offer dict used by offers.py catalogs, so Norma
offers merge seamlessly into the "Angebote" tab and into the list price comparison.
"""
import datetime as _dt
import html
import os
import re
import time
import urllib.request

from core import HERE, DATA_ROOT, read_json, write_json

NORMA_URL = "https://www.norma-online.de/de/angebote/"
NORMA_IMG = "https://www.norma-online.de"
NORMA_FILE = os.path.join(DATA_ROOT, "catalog", "norma.json")
_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
       "Accept-Language": "de-DE,de;q=0.9"}

_ART = re.compile(r'<article class="[^"]*produktBoxContainer[^"]*" id="of_(\d+)">(.*?)</article>', re.S)
_DAY = re.compile(r'href="(/de/angebote/ab-[a-z]+,-(\d\d)\.(\d\d)\.(\d\d)/)"')
_GROUP = re.compile(r'<div id="[^"]+" data-topic="([^"]*)"[^>]*class="articleGroup')
_UNITS = {"g": ("kg", 0.001), "kg": ("kg", 1), "ml": ("l", 0.001), "l": ("l", 1), "stück": ("Stk", 1), "stk": ("Stk", 1), "st.": ("Stk", 1)}


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def _txt(pat, s, default=""):
    m = re.search(pat, s, re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip() if m else default


def _num(s):
    m = re.search(r"(\d+(?:[.,]\d+)?)", s or "")
    return float(m.group(1).replace(",", ".")) if m else None


def _pack(inh):
    """'je 455 ml' -> (0.455, 'l', '455 ml');  'je 5er Pack' -> (5, 'Stk', '5er Pack')."""
    t = (inh or "").replace("je ", "").strip()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:x\s*(\d+(?:[.,]\d+)?)\s*)?(g|kg|ml|l|stück|stk|st\.)\b", t.lower())
    if m:
        n = float(m.group(1).replace(",", ".")) * (float(m.group(2).replace(",", ".")) if m.group(2) else 1)
        unit, f = _UNITS[m.group(3)]
        return round(n * f, 4), unit, t
    m = re.search(r"(\d+)\s*er", t.lower())
    if m: return float(m.group(1)), "Stk", t
    return None, "", t


def _week_end(d):
    """Norma offers run until the Saturday of their week."""
    return d + _dt.timedelta(days=(5 - d.weekday()) % 7)


def parse_day(page, from_date):
    out, topic = [], ""
    # walk the page in order so each article knows its topic (category)
    pos = 0
    events = sorted([(m.start(), "g", m) for m in _GROUP.finditer(page)] + [(m.start(), "a", m) for m in _ART.finditer(page)])
    for _, kind, m in events:
        if kind == "g":
            topic = html.unescape(m.group(1)); continue
        oid, body = m.group(1), m.group(2)
        price = _num(_txt(r'produktBox-cont-wrapper-price"><span aria-label="([^"]*)"', body)
                     or _txt(r'produktBox-cont-wrapper-price">(.*?)</li>', body).replace("–,", "0,").replace("-,", "0,"))
        if price is None: continue
        name = _txt(r'produktBox-txt-headline">(.*?)</h3>', body)
        brand = _txt(r'class="supplier">(.*?)</strong>', body)
        inh = _txt(r'produktBox-txt-inh">(.*?)</li>', body)
        unit_txt = _txt(r'produktBox-txt-price">(.*?)</li>', body)            # "1 l = 6,57"
        uvp = _num(_txt(r'produktBox-cont-wrapper-uvp">(.*?)</li>', body).replace("–,", "0,").replace("-,", "0,"))
        coupon = "coupon" in topic.lower() or 'cpn_' in body
        img = re.search(r'<img src="([^"]+)"', body)
        vol, unit, pack = _pack(inh)
        ref = None
        if unit_txt and "=" in unit_txt:
            ref = _num(unit_txt.split("=", 1)[1])
            lu = unit_txt.split("=", 1)[0].strip().lower()
            unit = "kg" if "kg" in lu else "l" if lu.endswith("l") else unit
        elif vol and unit in ("kg", "l") and vol > 0:
            ref = round(price / vol, 2)
        out.append({"id": f"n{oid}", "store": "NORMA", "ind": 1023, "product": name, "brand": brand, "desc": inh[:100],
                    "price": price, "oldPrice": uvp if uvp and uvp > price else None, "refPrice": ref, "unit": unit,
                    "volume": vol, "pack": pack, "cat": topic, "catId": None,
                    "from": from_date.isoformat(), "to": _week_end(from_date).isoformat(), "loyalty": coupon,
                    "img": bool(img), "imgUrl": (NORMA_IMG + img.group(1)) if img and img.group(1).startswith("/") else None,
                    "url": NORMA_URL, "zip": "norma"})
    return out


def fetch_norma():
    """All currently announced offer days (this week + pre-announced next week)."""
    index = _get(NORMA_URL)
    days = {}
    for m in _DAY.finditer(index):
        d = _dt.date(2000 + int(m.group(4)), int(m.group(3)), int(m.group(2)))
        days[m.group(1)] = d
    seen, offers, failed = set(), [], []
    for path, d in sorted(days.items(), key=lambda kv: kv[1]):
        try: page = _get("https://www.norma-online.de" + path)
        except Exception as e:
            print("norma", path, "failed:", e); failed.append(path); continue
        for o in parse_day(page, d):
            key = (o["product"], o["brand"], o["price"], o["pack"], o["from"])
            if o["id"] in seen or key in seen: continue
            seen.add(o["id"]); seen.add(key); offers.append(o)
        time.sleep(0.3)
    return offers, failed, len(days)


def refresh_norma(force=False):
    cur = read_json(NORMA_FILE, None)
    if cur and not force and time.time() - cur.get("ts", 0) < 20 * 3600: return cur
    offers, failed, total = fetch_norma()
    if failed:                                              # incomplete week: never replaces a good catalog, and counts as a failed refresh (scheduler retries)
        if not cur or not cur.get("offers"):                # nothing on disk yet: keep the partial list visible but mark it stale (ts=0 -> refetched next time)
            os.makedirs(os.path.dirname(NORMA_FILE), exist_ok=True)
            write_json(NORMA_FILE, {"updated": time.strftime("%Y-%m-%d %H:%M"), "ts": 0, "partial": True, "offers": offers})
        raise RuntimeError(f"norma: {len(failed)} of {total} day pages failed")
    if not offers and cur:                                  # bad scrape: keep the old file ...
        if cur.get("partial"): raise RuntimeError("norma: no offers found, only a partial catalog on disk")   # ... but a partial one stays an error
        return cur
    data = {"updated": time.strftime("%Y-%m-%d %H:%M"), "ts": time.time(), "offers": offers}
    os.makedirs(os.path.dirname(NORMA_FILE), exist_ok=True)
    write_json(NORMA_FILE, data)
    print("norma refreshed:", len(offers), "offers")
    return data


def load_norma():
    return read_json(NORMA_FILE, None)
