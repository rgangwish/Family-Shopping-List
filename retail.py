"""Extra local deal sources that are not on marktguru: Globus Baumarkt ("Aus unserer Werbung") and an expert.de branch
("Aktuelle Angebote").  Same slim offer format as offers.py catalogs; one JSON cache file per source.
"""
import html
import json
import os
import re
import time
import urllib.request

from core import HERE, DATA_ROOT, read_json, write_json

_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
       "Accept-Language": "de-DE,de;q=0.9"}
CAT_DIR = os.path.join(DATA_ROOT, "catalog")


def _get(url, timeout=40):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def _eur(txt):
    """'749,00 €' / '599' / '799.-' / '25,99 €/m²' -> float."""
    m = re.search(r"(\d{1,5})(?:[.,](\d{1,2}))?", (txt or "").replace(".", "").replace("\xa0", " ")) if "€" in (txt or "") or ".-" in (txt or "") else re.search(r"(\d{1,5})(?:[.,](\d{1,2}))?", txt or "")
    if not m: return None
    return float(m.group(1) + "." + (m.group(2) or "0").ljust(2, "0"))


def _week():
    """Validity fallback: today .. +6 days (both retailers change their ads weekly)."""
    t = time.time()
    return time.strftime("%Y-%m-%d", time.localtime(t)), time.strftime("%Y-%m-%d", time.localtime(t + 6 * 86400))


# ---------------------------------------------------------------- Globus Baumarkt
GB_URL = "https://www.globus-baumarkt.de/aktionen-angebote/aus-unserer-werbung/"
_GB_TILE = re.compile(r'<div class="card product-box[^"]*" data-product-id="(\d+)">(.*?)</ff-record>', re.S)


def parse_globus_baumarkt(page):
    out, frm, to = [], *_week()
    for pid, t in _GB_TILE.findall(page):
        t = re.sub(r"<svg.*?</svg>", "", t, flags=re.S)
        t = re.sub(r"\s+", " ", t)
        name = re.search(r'product-name\s*">\s*(.*?)\s*</span>', t)
        href = re.search(r'href="(/p/[^"]+)"', t)
        img = re.search(r'srcset="(https://[^"\s]+\.webp)"', t) or re.search(r'srcset="(https://[^"\s]+)"', t)
        cats = re.search(r"createDataLayerForListings\(\s*'[^']*',\s*'([^']*)',\s*'[^']*',\s*'[^']*',\s*'([^']*)',\s*'([^']*)'", t)
        pr = re.search(r'<div class="product-price[^"]*">(.*?)</div>\s*<p class="product-price-unit', t, re.S)
        if not (name and pr): continue
        parts = [html.unescape(x).strip() for x in re.split(r"<[^>]+>", pr.group(1)) if x.strip()]
        nums = [p for p in parts if re.search(r"\d", p) and "%" not in p]
        if not nums: continue
        price = _eur(nums[-1]); old = _eur(nums[0]) if len(nums) > 1 else None
        if price is None: continue
        unit_m = re.search(r"/\s*(m²|m|l|kg|Stk|St\.)", pr.group(1))
        out.append({"id": f"gb{pid}", "store": "Globus Baumarkt", "ind": 1011, "product": html.unescape(name.group(1)),
                    "brand": html.unescape(cats.group(1)) if cats else "", "desc": (html.unescape(cats.group(3)) if cats else "")[:100],
                    "price": price, "oldPrice": old if old and old > price else None, "refPrice": None,
                    "unit": unit_m.group(1) if unit_m else "", "volume": None, "pack": f"je {unit_m.group(1)}" if unit_m else "",
                    "cat": html.unescape(cats.group(2)) if cats else "Baumarkt", "catId": None, "from": frm, "to": to,
                    "loyalty": False, "img": bool(img), "imgUrl": img.group(1) if img else None,
                    "url": "https://www.globus-baumarkt.de" + href.group(1) if href else GB_URL, "zip": "globus_baumarkt"})
    return out


def fetch_globus_baumarkt(max_pages=6):
    seen, out = set(), []
    for p in range(1, max_pages + 1):
        page = _get(GB_URL + (f"?p={p}" if p > 1 else ""))
        items = [o for o in parse_globus_baumarkt(page) if o["id"] not in seen]
        if not items: break
        seen.update(o["id"] for o in items); out.extend(items)
        time.sleep(0.5)
    return out


# ---------------------------------------------------------------- expert (branch slug from Settings, e.g. "wittlich")
def expert_branch():
    from core import load_settings
    b = str(load_settings().get("expert_branch", "")).strip().lower()
    return b if re.fullmatch(r"[a-z0-9-]{2,40}", b) else ""


def expert_url():
    return f"https://www.expert.de/{expert_branch()}/aktuelle-angebote"


def parse_expert(page):
    m = re.search(r'dataLayer\.push\((\{"event":"reload".*?\})\);', page, re.S)
    if not m: return []
    try: imp = json.loads(m.group(1))["ecommerce"]["impressions"]
    except (ValueError, KeyError): return []
    frm, to = _week()
    out = []
    for it in imp:
        pid = it.get("id"); price = _eur(str(it.get("price", "")))
        if not pid or price is None: continue
        i = page.find(f"/{pid}")
        seg = page[i:i + 6000] if i > 0 else ""
        img = re.search(r'src="(https://cdn\.expert\.de/[^"]+)"', seg)
        old = re.search(r"(?:UVP|statt|vorher)[^0-9]{0,20}(\d{1,5}(?:[.,]\d\d)?)", seg)
        cat = (it.get("category") or "").split("/")
        out.append({"id": f"ex{pid}", "store": "expert", "ind": 1025, "product": it.get("name") or "", "brand": it.get("brand") or "",
                    "desc": " / ".join(cat[1:])[:100], "price": price,
                    "oldPrice": float(old.group(1).replace(",", ".")) if old and float(old.group(1).replace(",", ".")) > price else None,
                    "refPrice": None, "unit": "", "volume": None, "pack": "", "cat": cat[-1] if cat and cat[-1] else "Elektronik",
                    "catId": None, "from": frm, "to": to, "loyalty": False, "img": bool(img), "imgUrl": img.group(1) if img else None,
                    "url": expert_url(), "zip": "expert"})
    return out


def fetch_expert(max_pages=8):
    if not expert_branch():
        return []
    seen, out = set(), []
    for p in range(1, max_pages + 1):
        page = _get(expert_url() + (f"?page={p}" if p > 1 else ""))
        items = [o for o in parse_expert(page) if o["id"] not in seen]
        if not items: break
        seen.update(o["id"] for o in items); out.extend(items)
        time.sleep(0.5)
    return out


# ---------------------------------------------------------------- generic cache plumbing
def _make(name, fetch):
    path = os.path.join(CAT_DIR, f"{name}.json")

    def refresh(force=False):
        cur = read_json(path, None)
        if cur and not force and time.time() - cur.get("ts", 0) < 20 * 3600: return cur
        offers = fetch()
        if not offers and cur: return cur
        data = {"updated": time.strftime("%Y-%m-%d %H:%M"), "ts": time.time(), "offers": offers}
        os.makedirs(CAT_DIR, exist_ok=True); write_json(path, data)
        print(name, "refreshed:", len(offers), "offers")
        return data

    def load(): return read_json(path, None)
    return refresh, load


refresh_globus_baumarkt, load_globus_baumarkt = _make("globus_baumarkt", fetch_globus_baumarkt)
refresh_expert, load_expert = _make("expert", fetch_expert)
