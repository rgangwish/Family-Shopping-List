"""insights: trip history, price memory, re-add suggestions, barcode lookup, backups, dedupe, payload slimming."""
import json, os, re, time, threading, urllib.request, urllib.parse, urllib.error, random
import math, hmac, hashlib, secrets, html as _html
from core import *
from core import _ctx, _health_lock, _lock, _prof_lock, _search_lock
from offers import *
from offers import _build_travel_profile, _fetch_diesel_price, _get_json, _haversine, _run_price_search
from meals import *
from meals import _import_recipe, _ing_cache, _ing_lock, _ing_warming, _ingredient_deals, _instr_text, _iso_minutes, _ld_recipes, _num, _safe_url
HISTORY_FILE = "history.json"


def learn_aisle(d):
    """Remember the order items get ticked off per store (exponential average of the relative position),
    so the next trip lists them the way you actually walk the shop.  d = {store: [name, name, ...] in tick order}."""
    st = load_settings(); A = st.setdefault("aisle", {})
    for store, names in list(d.items())[:8]:
        if not isinstance(names, list) or len(names) < 2: continue
        store = str(store)[:60]; tbl = A.setdefault(store, {})
        n = len(names) - 1
        for i, nm in enumerate(names[:200]):
            k = str(nm).lower().strip()[:60]
            if not k: continue
            pos = i / n
            tbl[k] = round(pos if k not in tbl else 0.6 * tbl[k] + 0.4 * pos, 3)
        if len(tbl) > 400:   # cap per store
            for k in list(tbl)[:len(tbl) - 400]: tbl.pop(k)
    save_settings(st)


def load_history():
    return read_json(P(HISTORY_FILE), [])


def save_history(h):
    write_json(P(HISTORY_FILE), h, indent=1)


_bc_cache = {}


def lookup_barcode(code):
    """EAN/UPC -> product name via Open Food Facts (free, community database). Cached in memory."""
    if code in _bc_cache: return _bc_cache[code]
    return tracked("barcode", _lookup_barcode, code)


def _lookup_barcode(code):
    url = f"https://world.openfoodfacts.org/api/v2/product/{code}.json?fields=product_name,product_name_de,product_name_en,brands,quantity,categories_tags"
    req = urllib.request.Request(url, headers={"User-Agent": "shopping-list-local/1.0 (family app)"})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=10).read().decode("utf-8", "ignore"))
    except urllib.error.HTTPError as e:
        if e.code == 404: d = {"status": 0}
        else: raise BadRequest(f"Produktdatenbank nicht erreichbar: {e}")
    except Exception as e:
        raise BadRequest(f"Produktdatenbank nicht erreichbar: {e}")
    pr = d.get("product") or {}
    if d.get("status") != 1 or not pr:
        out = {"code": code, "found": False}
    else:
        name = pr.get("product_name_de") or pr.get("product_name") or pr.get("product_name_en") or ""
        brand = (pr.get("brands") or "").split(",")[0].strip()
        generic = re.sub(re.escape(brand), "", name, flags=re.I).strip(" -–,") if brand else name
        out = {"code": code, "found": True, "name": name[:80], "brand": brand[:40], "size": (pr.get("quantity") or "")[:20],
               "query": (generic or name)[:60], "cats": [c.split(":")[-1] for c in (pr.get("categories_tags") or [])[-3:]]}
    if len(_bc_cache) > 2000: _bc_cache.clear()
    _bc_cache[code] = out
    return out


PRICES_FILE = "prices.json"


def load_prices():
    return read_json(P(PRICES_FILE), {})


def record_prices(trip):
    """Price memory: every bought line -> prices.json[name] = [{d, p, s}], last 40 per item."""
    pr = load_prices()
    for ln in trip["lines"]:
        if not ln["bought"] or ln["cur"] != "EUR" or not ln["price"]: continue
        k = ln["name"].strip().lower()
        pr.setdefault(k, []).append({"d": trip["ts"][:10], "p": ln["price"], "s": ln["store"]})
        pr[k] = pr[k][-40:]
    write_json(P(PRICES_FILE), pr)


def price_stats():
    """name -> {min, max, med, n, last, weeks} from the price memory (for 'cheapest in N weeks' badges)."""
    import statistics
    out = {}
    for k, rows in load_prices().items():
        ps = [r["p"] for r in rows]
        if len(ps) < 2: continue
        first = rows[0]["d"]
        try: weeks = max(1, int((time.time() - time.mktime(time.strptime(first, "%Y-%m-%d"))) / 604800))
        except Exception: weeks = 1
        out[k] = {"min": min(ps), "max": max(ps), "med": round(statistics.median(ps), 2), "n": len(ps), "last": rows[-1]["p"], "weeks": weeks}
    return out


def learn_usual_prices(items, hist):
    """Estimated 'usual' prices get replaced by the median of what you actually paid (>=3 buys)."""
    import statistics
    paid = {}
    for h in hist[-60:]:
        for ln in h["lines"]:
            if ln["bought"] and ln["cur"] == "EUR" and ln["price"]:
                paid.setdefault(ln["name"].lower(), []).append(ln["price"])
    changed = False
    for it in items:
        ps = paid.get(it["name"].lower())
        if ps and len(ps) >= 3 and it.get("price_est", False):
            med = round(statistics.median(ps[-8:]), 2)
            if med and med != it.get("price"):
                it["price"] = med; it["price_learned"] = True; changed = True
    if changed: save_items(items)


def recently_bought(days=7):
    """name -> days ago, for items bought within the last N days (leftover check)."""
    out = {}
    now = time.time()
    for h in load_history()[-30:]:
        try: ts = time.mktime(time.strptime(h["ts"], "%Y-%m-%d %H:%M"))
        except Exception: continue
        age = (now - ts) / 86400
        if age > days: continue
        for ln in h["lines"]:
            if ln["bought"]: out[ln["name"]] = min(out.get(ln["name"], 99), round(age))
    return out


def readd_suggestions(items):
    """'Wieder drauf?': items you buy regularly that are due again and not on the list."""
    hist = load_history()
    buys = {}
    for h in hist:
        try: ts = time.mktime(time.strptime(h["ts"], "%Y-%m-%d %H:%M"))
        except Exception: continue
        for ln in h["lines"]:
            if ln["bought"]: buys.setdefault(ln["name"].lower(), []).append(ts)
    now = time.time(); out = []
    on_list = {i["name"].lower() for i in items if i.get("checked")}
    by_name = {i["name"].lower(): i for i in items}
    for k, ts in buys.items():
        ts = sorted(set(round(t / 3600) * 3600 for t in ts))
        if len(ts) < 2 or k in on_list: continue
        gaps = [(b - a) / 86400 for a, b in zip(ts, ts[1:]) if b - a > 3600 * 12]
        if not gaps: continue
        interval = sorted(gaps)[len(gaps) // 2]
        since = (now - ts[-1]) / 86400
        if since >= 0.8 * interval:
            it = by_name.get(k)
            out.append({"name": it["name"] if it else k.title(), "id": it["id"] if it else None, "every": round(interval), "since": round(since), "n": len(ts)})
    out.sort(key=lambda x: -(x["since"] / max(x["every"], 1)))
    return out[:8]


BACKUP_DIR = os.path.join(DATA_ROOT, "backups")


def make_backup_zip(allowed=None, strip_pins=True):
    """Zip of profiles.json (PIN hashes stripped for downloads) and the data files of the given profile ids (None = all)."""
    import io, zipfile
    buf = io.BytesIO()
    prs = load_profiles()
    if allowed is not None: prs = [p for p in prs if p["id"] in allowed]
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("profiles.json", json.dumps([{k: v for k, v in p.items() if not (strip_pins and k == "pin_hash")} for p in prs], ensure_ascii=False, indent=1))
        for p in prs:
            d = os.path.join(PROFILES_DIR, p["id"])
            if not os.path.isdir(d): continue
            for fn in sorted(os.listdir(d)):
                if fn.endswith(".json") and "cache" not in fn:
                    z.write(os.path.join(d, fn), os.path.relpath(os.path.join(d, fn), HERE))
    return buf.getvalue()


def nightly_backup():
    """backups/YYYY-MM-DD.zip once per day (03:30), keep the last 14."""
    while True:
        try:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            today = os.path.join(BACKUP_DIR, time.strftime("%Y-%m-%d") + ".zip")
            if os.path.exists(today) and "backup" not in HEALTH:
                with _health_lock: HEALTH["backup"] = {"ok": True, "ts": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(today))), "err": ""}
            if not os.path.exists(today):
                open(today, "wb").write(make_backup_zip(strip_pins=False))
                olds = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".zip"))
                for f in olds[:-14]: os.remove(os.path.join(BACKUP_DIR, f))
                health_ok("backup"); print("backup written:", today)
        except Exception as e:
            health_fail("backup", e); print("backup failed:", e)
        lt = time.localtime(); target = time.mktime(lt[:3] + (3, 30, 0) + lt[6:])
        if target <= time.time(): target += 86400
        time.sleep(max(60, target - time.time()))


def meta_info():
    return {"stores": STORES, "cats": CATS, "zips": ",".join(current_zips()), "base_zips": ",".join(current_zips_from(load_settings()["zips"])), "default_zips": home_zips(), "home_zips": home_zips(), "setup_needed": not current_zips(),
            "profile": current_profile(), "next_auto": next_auto_str(), "fuel": fuel_settings(), "radius": load_settings().get("radius", 0),
            "radiusZips": radius_zips(), "extraZips": load_settings().get("extra_zips", []), "sources": {k: bool(load_settings().get("sources", {}).get(k, True)) for k in ("norma", "action", "globus_baumarkt", "expert")},
            "storeList": store_inventory(), "hiddenStores": hidden_stores(), "expertBranch": load_settings().get("expert_branch", ""),
            "donate": os.environ.get("DONATE_URL", "https://ko-fi.com/rgangwish"), "version": APP_VERSION,
            "aisle": load_settings().get("aisle", {}), "staples": load_settings().get("staples", []),
            "source": source_health(current_zips()), "ocr": _ocr_ok()}


def _ocr_ok():
    import shutil
    return shutil.which("tesseract") is not None


SLIM_DROP = ("url", "byStore", "volume", "oldPrice")


def slim_cache(c):
    """Offer payload for the client: 8 offers/item, no per-store duplicate map, no long texts (~155 KB -> ~45 KB)."""
    out = {k: v for k, v in c.items() if k != "results"}
    res = {}
    for iid, r in c.get("results", {}).items():
        today = time.strftime("%Y-%m-%d")
        offers = [{k: (v[:80] if k == "desc" and isinstance(v, str) else v) for k, v in o.items() if k not in SLIM_DROP}
                  for o in r.get("offers", []) if offer_valid(o, today)][:8]   # expired flyers drop out at read time, not only at refresh
        res[iid] = {"query": r.get("query"), "offers": offers, "error": r.get("error")}
    out["results"] = res
    return out


def _norm_name(n):
    n = re.sub(r"[^a-zäöüß ]", " ", n.lower()).strip()
    n = re.sub(r"\b(bio|frisch|frische|rot|rote|gelb|grün|gruen|klein|groß|gross|stk|stück|packung)\b", " ", n)
    n = " ".join(w for w in n.split() if len(w) > 1)
    return re.sub(r"(nen|en|n|e|s)$", "", n) if len(n) > 4 else n


def find_dupes(items):
    """Groups of items that look like the same product (voice/scanner/import can create variants)."""
    groups = {}
    for it in items:
        if it.get("cat") == "commissary": continue
        key = _norm_name(it["name"]).split(" ")[0] if _norm_name(it["name"]) else ""
        if key: groups.setdefault(key, []).append(it)
    out = []
    for g in groups.values():
        if len(g) < 2: continue
        names = {_norm_name(i["name"]) for i in g}
        # only flag if one normalized name is a prefix of the others (Paprika / Paprika rot), not Tomaten / Tomatenmark
        base = min(names, key=len)
        if all(n == base or n.startswith(base + " ") for n in names):
            out.append([{"id": i["id"], "name": i["name"]} for i in sorted(g, key=lambda i: (not i.get("checked"), i["id"]))])
    return out[:10]


def usual_stores():
    """name -> store you most often actually bought it at (from trip history), for items without offers."""
    cnt = {}
    for h in load_history()[-80:]:
        for ln in h["lines"]:
            if ln["bought"] and ln["store"] and ln["store"] != "Commissary":
                cnt.setdefault(ln["name"].lower(), {}).setdefault(ln["store"], 0)
                cnt[ln["name"].lower()][ln["store"]] += 1
    return {n: max(st, key=st.get) for n, st in cnt.items() if max(st.values()) >= 2}


