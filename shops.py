"""Eigene Läden / local shops directory – stores that have no weekly offer feed (shoe shops, electronics, the butcher)
but that you still drive to. They live in settings["custom_stores"], get geocoded once (Nominatim, ≤ 1 req/s) and
show up in the Plan tab with today's opening hours; the route planner can take them as extra stops."""
import re, time, urllib.parse, secrets
from core import *
from offers import _get_json, NOMINATIM, hours_today, _haversine

SHOP_CATS = ("schuhe", "elektronik", "kleidung", "metzger", "baecker", "hofladen", "apotheke", "baumarkt", "sonstiges")
MAX_SHOPS = 40

# One-tap suggestions for the author's area – offered only when the home postcode matches "near"; other regions start empty (hours in OSM opening_hours syntax so hours_today can read them).
EIFEL = ("545", "549", "5465", "5429", "5428")   # postcode prefixes around Wittlich / Trier
# Shops that were suggested in v35 but have no deals online – pruned once from existing lists
RETIRED = {"Scholtes Shoes & Sports", "dt-shoes Thieltges", "WanderSchuhWerk", "Die Lederscheune"}
SHOP_SUGGESTIONS = [
    {"near": EIFEL, "name": "Siemes Schuhcenter", "cat": "schuhe", "town": "Wittlich", "address": "Friedrichstraße 55, 54516 Wittlich", "hours": "Mo-Fr 09:00-19:00; Sa 09:00-18:00", "url": "https://www.schuhcenter.de/siemes-schuhcenter-wittlich-friedrichstrasse-55/"},
    {"near": EIFEL, "name": "Deichmann", "cat": "schuhe", "town": "Wittlich", "hours": "Mo-Fr 09:00-19:00; Sa 09:00-18:00", "url": "https://www.deichmann.com/de-de/"},
    {"near": EIFEL, "name": "MediaMarkt", "cat": "elektronik", "town": "Trier", "address": "Zurlaubener Straße 45, 54292 Trier", "hours": "Mo-Sa 09:00-20:00", "url": "https://www.mediamarkt.de/de/campaign/angebote", "note": "Öffnungszeiten bitte prüfen"},
    {"near": EIFEL, "name": "Saturn", "cat": "elektronik", "town": "Trier", "address": "Ostallee 3-5, 54290 Trier", "hours": "Mo-Sa 10:00-19:00", "url": "https://www.saturn.de/de/campaign/angebote", "note": "Öffnungszeiten bitte prüfen"},
    {"near": EIFEL, "name": "expert Wittlich", "cat": "elektronik", "town": "Wittlich", "hours": "Mo-Fr 09:30-19:00; Sa 09:30-18:00", "url": "https://www.expert.de/", "note": "Öffnungszeiten bitte prüfen"},
]


def suggestions_for(zipcode):
    """Bundled suggestions only make sense near their own area (postcode prefix); elsewhere the list is empty."""
    return [s for s in SHOP_SUGGESTIONS if any((zipcode or "").startswith(p) for p in s.get("near", ()))]


def _clean(d, old=None):
    old = old or {}
    name = re.sub(r"\s+", " ", str(d.get("name", old.get("name", "")))).strip()[:40]
    if len(name) < 2: raise BadRequest("name required")
    cat = str(d.get("cat", old.get("cat", "sonstiges")))
    if cat not in SHOP_CATS: cat = "sonstiges"
    hours = re.sub(r"[^\w\s:;,\-/+]", "", str(d.get("hours", old.get("hours", ""))))[:120].strip()
    hours = hours.replace("–", "-").replace("—", "-")
    url = str(d.get("url", old.get("url", "")))[:200].strip()
    if url and not re.match(r"^https?://", url): url = "https://" + url
    return {"id": old.get("id") or "s_" + secrets.token_hex(4), "name": name, "cat": cat,
            "town": re.sub(r"\s+", " ", str(d.get("town", old.get("town", "")))).strip()[:40],
            "address": re.sub(r"\s+", " ", str(d.get("address", old.get("address", "")))).strip()[:120],
            "hours": hours, "url": url, "phone": re.sub(r"[^\d+ /()-]", "", str(d.get("phone", old.get("phone", ""))))[:30],
            "note": str(d.get("note", old.get("note", "")))[:120].strip(),
            "lat": old.get("lat"), "lon": old.get("lon"), "geo": old.get("geo", "")}


def _geocode(shop):
    """Best effort: address first, then 'name town'. Never raises."""
    queries = [q for q in (shop.get("address"), f"{shop['name']} {shop.get('town', '')}".strip(), shop.get("town")) if q]
    for q in queries:
        try:
            time.sleep(1.05)
            res = _get_json(f"{NOMINATIM}?" + urllib.parse.urlencode({"q": q, "countrycodes": "de", "format": "json", "limit": 1}), 15)
            if res:
                shop["lat"], shop["lon"], shop["geo"] = round(float(res[0]["lat"]), 5), round(float(res[0]["lon"]), 5), q
                return shop
        except Exception as e:
            print("shop geocode", q, "failed:", e)
    return shop


def list_shops():
    st = load_settings()
    lst = [s for s in st.get("custom_stores", []) if isinstance(s, dict) and s.get("name")]
    if lst and not st.get("shops_pruned_v39"):
        keep = [s for s in lst if s["name"] not in RETIRED or s.get("url")]
        st["custom_stores"] = keep; st["shops_pruned_v39"] = True; save_settings(st)
        lst = keep
    return lst


def _save(lst):
    st = load_settings(); st["custom_stores"] = lst[:MAX_SHOPS]; save_settings(st)


def add_shop(d, geocode=True):
    lst = list_shops()
    if len(lst) >= MAX_SHOPS: raise BadRequest("too many shops")
    s = _clean(d)
    if geocode: s = _geocode(s)
    lst.append(s); _save(lst); return s


def update_shop(sid, d, geocode=True):
    lst = list_shops()
    old = next((x for x in lst if x["id"] == sid), None)
    if not old: raise BadRequest("unknown shop")
    s = _clean(d, old)
    if geocode and (s["address"] != old.get("address") or s["town"] != old.get("town") or s["name"] != old.get("name") or not old.get("lat")):
        s["lat"] = s["lon"] = None; s = _geocode(s)
    lst[lst.index(old)] = s; _save(lst); return s


def delete_shop(sid):
    lst = list_shops(); n = len(lst)
    lst = [x for x in lst if x["id"] != sid]
    if len(lst) == n: raise BadRequest("unknown shop")
    _save(lst); return True


def shops_view(home=None):
    """Shops + today's hours + air-line km from home (lat, lon) when known."""
    out = []
    for s in list_shops():
        v = dict(s); v["today"] = hours_today(s.get("hours")) if s.get("hours") else None
        v["approx"] = bool(s.get("lat") is not None and s.get("geo") and s["geo"] == s.get("town"))   # only the town centre was found
        if home and s.get("lat") is not None:
            v["km"] = round(_haversine(home[0], home[1], s["lat"], s["lon"]) * 1.3, 1)
        out.append(v)
    return out

