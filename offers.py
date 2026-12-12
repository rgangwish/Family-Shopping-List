"""offers: marktguru search, fuel price (clever-tanken), travel profiles (OSM)."""
import json, os, sys, re, time, threading, urllib.request, urllib.parse, urllib.error, random
import math, hmac, hashlib, secrets, html as _html
from core import *
from norma import refresh_norma, load_norma
from action import refresh_action, load_action
from retail import refresh_globus_baumarkt, load_globus_baumarkt, refresh_expert, load_expert
from groups import group_of, GROUPS
from core import _ctx, _health_lock, _lock, _prof_lock, _search_lock
# ---------- driving cost ----------
FUEL_DEFAULT = {
    "consumption": 6.0,          # l/100 km
    "price_manual": None,        # €/l – overrides live price if set
    "fuel_type": "diesel",       # diesel | e10 | e5  (clever-tanken spritsorte 3 / 5 / 7)
    "home": "",
    "towns": {},                 # town -> one-way km; filled from the OpenStreetMap place profile of the home postcode
    "stores": {},                # chain -> nearest branch town (same source; can be overridden in Settings)
}


def travel_zip():
    """First postcode when the list is in travel mode (not the home postcodes), else None."""
    st = load_settings()
    z = st.get("zips") or ""
    if not z or current_zips_from(z) == current_zips_from(home_zips(st)):
        return None
    return first_zip() or None


def fuel_settings():
    st = load_settings()
    f = json.loads(json.dumps(FUEL_DEFAULT))
    f.update({k: v for k, v in st.get("fuel", {}).items() if k in ("consumption", "price_manual", "fuel_type")})
    tz = travel_zip()
    place = tz or first_zip()                      # travel postcode, else the home postcode
    prof = st.get("travel", {}).get(place) if place else None
    if prof:   # nearest branches + road km around that postcode (OpenStreetMap place profile)
        f["home"] = prof.get("place") or place
        f["towns"] = dict(prof.get("towns", {}))
        f["stores"] = dict(prof.get("stores", {}))
        f["profile_ts"] = prof.get("ts")
    elif place:
        f["home"] = place
        _ensure_place_profile(place)               # built once in the background; until then distances are unknown
    if not tz:   # at home: manual overrides from Settings → Stores & distances win
        f["towns"] = {**f["towns"], **st.get("fuel", {}).get("towns", {})}
        f["stores"] = {**f["stores"], **st.get("fuel", {}).get("stores", {})}
    f["travel"] = bool(tz)
    f["hours"] = {k: hours_today(v) for k, v in (prof or {}).get("hours", {}).items()} if prof else {}
    return f


_place_building = set()


def _ensure_place_profile(z):
    """Kick off a background OpenStreetMap lookup for postcode z (nearest branches, km, opening hours) if missing."""
    with _lock:
        if z in _place_building:
            return
        _place_building.add(z)

    def build():
        try:
            p = build_travel_profile(z)
            st = load_settings(); st.setdefault("travel", {})[z] = p; save_settings(st)
        except Exception as e:
            print("place profile", z, "failed:", e)
        finally:
            with _lock: _place_building.discard(z)
    bg(build)


# ---------- travel profiles: nearest stores + road distances around another postcode ----------
# chain search term -> marktguru advertiser name (ALDI is resolved to Nord/SÜD from the OSM name)
TRAVEL_CHAINS = [("Lidl", "Lidl"), ("Aldi|ALDI SÜD|ALDI Nord", "ALDI"), ("Kaufland", "Kaufland"), ("REWE", "REWE"), ("EDEKA", "EDEKA"),
                 ("Netto Marken-Discount", "Netto Marken-Discount"), ("Penny", "PENNY"), ("Norma", "Norma"),
                 ("dm", "dm-drogerie markt"), ("Rossmann", "Rossmann"), ("Müller Drogerie", "Müller"),
                 ("Globus", "Globus"), ("tegut", "tegut"), ("Action", "Action"), ("trinkgut", "trinkgut")]
NOMINATIM = "https://nominatim.openstreetmap.org/search"
GEO_HEADERS = {"User-Agent": "Einkaufsliste/37 (self-hosted family shopping list)", "Accept": "application/json"}


def _get_json(url, timeout=25):
    req = urllib.request.Request(url, headers=GEO_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _haversine(lat1, lon1, lat2, lon2):
    import math
    p = math.pi / 180
    a = 0.5 - math.cos((lat2 - lat1) * p) / 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * (1 - math.cos((lon2 - lon1) * p)) / 2
    return 12742 * math.asin(math.sqrt(a))


def build_travel_profile(zipcode):
    return tracked("geocode", _build_travel_profile, zipcode)


def _build_travel_profile(zipcode):
    """Geocode the postcode, find the nearest branch of each chain (Nominatim) and road distances (OSRM)."""
    q = urllib.parse.urlencode({"postalcode": zipcode, "country": "de", "format": "json", "limit": 1})
    res = _get_json(f"{NOMINATIM}?{q}")
    if not res:
        raise RuntimeError("postcode not found")
    lat, lon = float(res[0]["lat"]), float(res[0]["lon"])
    parts = [x.strip() for x in res[0].get("display_name", "").split(",")]
    place = ", ".join(parts[1:3]) if len(parts) > 2 else (parts[1] if len(parts) > 1 else zipcode)
    found = []   # (store name, town label, lat, lon)
    hours = {}   # store name -> OSM opening_hours string (if tagged)
    for terms, store in TRAVEL_CHAINS:
        hits = []
        for term in terms.split("|"):   # some chains are tagged under a variant name (e.g. "ALDI Süd"); try alternatives until a shop matches
            time.sleep(1.05)   # Nominatim usage policy: max 1 request / s
            q = urllib.parse.urlencode({"q": term, "viewbox": f"{lon-0.16},{lat+0.11},{lon+0.16},{lat-0.11}", "bounded": 1,
                                        "format": "json", "limit": 40, "addressdetails": 1, "extratags": 1})
            try:
                raw = _get_json(f"{NOMINATIM}?{q}")
            except Exception as e:
                print("nominatim", term, "failed:", e)
                continue
            hits = [h for h in raw if h.get("class") == "shop" or h.get("type") in ("supermarket", "chemist", "variety_store", "beverages")]
            if hits:
                break
        if not hits:
            continue
        best_hit = min(hits, key=lambda h: _haversine(lat, lon, float(h["lat"]), float(h["lon"])))
        name = store
        if store == "ALDI":
            name = "ALDI Nord" if "nord" in best_hit.get("name", "").lower() else "ALDI SÜD"
        ad = best_hit.get("address", {})
        town = next((ad[k] for k in ("suburb", "city_district", "village", "town", "city", "municipality", "county") if ad.get(k)), zipcode)
        found.append((name, town, float(best_hit["lat"]), float(best_hit["lon"])))
        if (best_hit.get("extratags") or {}).get("opening_hours"):
            hours[name] = best_hit["extratags"]["opening_hours"]
    if not found:
        raise RuntimeError("no stores found around " + zipcode)
    # road distances (one way) from the postcode centre
    km = [round(_haversine(lat, lon, la, lo) * 1.3, 1) for _, _, la, lo in found]
    try:
        coords = ";".join([f"{lon},{lat}"] + [f"{lo},{la}" for _, _, la, lo in found])
        dests = ";".join(str(i + 1) for i in range(len(found)))
        tab = _get_json(f"https://router.project-osrm.org/table/v1/driving/{coords}?sources=0&destinations={dests}&annotations=distance", 30)
        row = tab.get("distances", [[]])[0]
        km = [round(d / 1000, 1) if d is not None else km[i] for i, d in enumerate(row)]
    except Exception as e:
        print("osrm table failed, using air distance:", e)
    towns, stores = {}, {}
    for (name, town, _, _), d in zip(found, km):
        label = town
        if label in towns and abs(towns[label] - d) > 2.5:   # same suburb name but clearly different place
            label = f"{town} ({name})"
        towns.setdefault(label, d)
        stores[name] = label
    coords = {name: [round(la, 5), round(lo, 5)] for name, _, la, lo in found}
    return {"place": place, "lat": lat, "lon": lon, "towns": towns, "stores": stores, "coords": coords, "hours": hours, "ts": time.strftime("%Y-%m-%d %H:%M")}


_DAYS = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]


def hours_today(spec, now=None):
    """Very small opening_hours reader for the common supermarket patterns
    ('Mo-Sa 07:00-21:00; Su off', 'Mo-Fr 08:00-20:00; Sa 08:00-18:00', '24/7', 'PH off').
    Returns {'text': '07:00–21:00' | 'geschlossen', 'open': bool, 'closes': 'HH:MM'|None} or None if unreadable."""
    if not spec:
        return None
    now = now or time.localtime()
    today = now.tm_wday   # 0 = Monday
    if spec.strip() == "24/7":
        return {"text": "24/7", "open": True, "closes": None}
    ranges = None
    dated = False   # at least one rule names weekdays -> a day nobody mentions is a closed day
    for rule in spec.split(";"):
        rule = re.sub(r"\b(PH|SH)\s*,\s*|\s*,\s*\b(PH|SH)\b", "", rule.strip())   # public/school holidays: ignored
        if not rule or rule.startswith("PH") or rule.startswith("SH"):
            continue
        if re.match(r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b", rule):   # date-specific rules (Dec 24 ...): only if today
            if not re.match(r"^" + time.strftime("%b", now) + r"\s+0?" + str(now.tm_mday) + r"\b", rule):
                continue
            rule = re.sub(r"^[A-Z][a-z]{2}\s+\d{1,2}\s*", "", rule)
            if not rule: continue
        m = re.match(r"^((?:(?:Mo|Tu|We|Th|Fr|Sa|Su)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?(?:,\s*)?)+)\s*(.*)$", rule)
        if m:
            days = set()
            for part in re.findall(r"(Mo|Tu|We|Th|Fr|Sa|Su)(?:-(Mo|Tu|We|Th|Fr|Sa|Su))?", m.group(1)):
                a = _DAYS.index(part[0]); b = _DAYS.index(part[1]) if part[1] else a
                days.update(range(a, b + 1) if a <= b else list(range(a, 7)) + list(range(0, b + 1)))
            rest = m.group(2).strip(); dated = True
        else:
            days, rest = set(range(7)), rule   # no day prefix = every day
        if today not in days:
            continue
        if rest == "off" or rest == "closed":
            ranges = []
        else:
            found = re.findall(r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", rest)
            if not found:
                return None
            ranges = found
    if ranges is None and dated:
        ranges = []
    if ranges is None:
        return None
    if not ranges:
        return {"text": "geschlossen", "open": False, "closes": None}
    hm = now.tm_hour * 60 + now.tm_min
    tomin = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1])
    cur = next((r for r in ranges if tomin(r[0]) <= hm < tomin(r[1])), None)
    nxt = next((r[0] for r in ranges if tomin(r[0]) > hm), None) if cur is None else None   # before opening or in a lunch break
    return {"text": ", ".join(f"{a}–{b}" for a, b in ranges), "open": cur is not None, "closes": cur[1] if cur else None, "opens": nxt}


# ---------- route planning: order the chosen stores, hand the trip to Google / Apple Maps ----------
_route_building = set()


def _route_profile():
    """Travel profile (with coordinates) for the current place; builds one for the home postcode on first use."""
    st = load_settings()
    z = travel_zip() or first_zip()
    if not z:
        return z, None
    prof = st.get("travel", {}).get(z)
    if prof and prof.get("coords") and "hours" in prof:
        return z, prof
    if prof and prof.get("coords"):   # older profile without opening hours: usable now, refreshed in the background
        pass
    else:
        prof = None
    with _lock:
        if z in _route_building:
            return z, None
        _route_building.add(z)

    def build():
        try:
            p = build_travel_profile(z)
            st2 = load_settings(); st2.setdefault("travel", {})[z] = p; save_settings(st2)
        except Exception as e:
            print("route profile failed:", e)
        finally:
            with _lock: _route_building.discard(z)
    threading.Thread(target=build, daemon=True).start()
    return z, prof


def route_plan(stores):
    """Shortest loop home -> stores -> home (brute force, <=6 stops), road km/min via OSRM, map links."""
    import itertools
    z, prof = _route_profile()
    if not z:
        return {"stops": [], "unknown": list(stores), "place": ""}
    if not prof:
        return {"building": True}
    coords = prof.get("coords", {})
    own = {}
    try:   # own shops (Settings -> Weitere Läden) are extra stops with their own coordinates and hours
        from shops import list_shops
        own = {x["name"]: x for x in list_shops() if x.get("lat") is not None}
        coords = {**{k: [v["lat"], v["lon"]] for k, v in own.items()}, **coords}
    except Exception as e:
        print("shop coords failed:", e)
    home = (prof["lat"], prof["lon"])
    # stores outside the nearby search box (e.g. Kaufland two towns away): geocode "chain + known town" once and remember it
    towns = {**prof.get("stores", {}), **load_settings().get("fuel", {}).get("stores", {})} if not travel_zip() else prof.get("stores", {})
    for s in stores:
        if s in coords or s not in towns:
            continue
        try:
            time.sleep(1.05)
            q = urllib.parse.urlencode({"q": f"{s} {towns[s]}", "countrycodes": "de", "format": "json", "limit": 10, "extratags": 1})
            hits = [h for h in _get_json(f"{NOMINATIM}?{q}") if h.get("class") == "shop" or h.get("type") in ("supermarket", "chemist", "retail")]
            if hits and _haversine(*home, float(hits[0]["lat"]), float(hits[0]["lon"])) < 80:
                coords[s] = [round(float(hits[0]["lat"]), 5), round(float(hits[0]["lon"]), 5)]
                oh = (hits[0].get("extratags") or {}).get("opening_hours")
                if oh: prof.setdefault("hours", {})[s] = oh
                st = load_settings(); p2 = st.setdefault("travel", {}).setdefault(z, prof); p2["coords"] = coords; p2["hours"] = prof.get("hours", {}); save_settings(st)
        except Exception as e:
            print("route geocode", s, "failed:", e)
    stops = [(s, coords[s]) for s in stores if s in coords]
    unknown = [s for s in stores if s not in coords]
    if not stops:
        return {"stops": [], "unknown": unknown, "place": prof.get("place")}
    best, best_d = None, 1e9
    for perm in itertools.permutations(stops[:6]):
        pts = [home] + [c for _, c in perm] + [home]
        d = sum(_haversine(*pts[i], *pts[i + 1]) for i in range(len(pts) - 1))
        if d < best_d: best, best_d = perm, d
    pts = [home] + [c for _, c in best] + [home]
    legs_km = [round(_haversine(*pts[i], *pts[i + 1]) * 1.3, 1) for i in range(len(pts) - 1)]
    minutes = round(sum(legs_km) / 50 * 60)
    estimated = True
    try:
        cs = ";".join(f"{lo},{la}" for la, lo in pts)
        r = _get_json(f"https://router.project-osrm.org/route/v1/driving/{cs}?overview=false", 20)["routes"][0]
        legs_km = [round(l["distance"] / 1000, 1) for l in r["legs"]]
        minutes = round(r["duration"] / 60); estimated = False
    except Exception as e:
        print("osrm route failed, using air distance:", e)
    fmt = lambda c: f"{c[0]:.5f},{c[1]:.5f}"
    g = ("https://www.google.com/maps/dir/?api=1&travelmode=driving&origin=" + fmt(home) + "&destination=" + fmt(home)
         + "&waypoints=" + urllib.parse.quote("|".join(fmt(c) for _, c in best)))
    apple = "https://maps.apple.com/?dirflg=d&saddr=" + fmt(home) + "&daddr=" + fmt(best[0][1])
    hrs = {**{k: v["hours"] for k, v in own.items() if v.get("hours")}, **prof.get("hours", {})}
    towns = {**{k: v.get("town", "") for k, v in own.items()}, **towns}
    out = [{"store": s, "town": towns.get(s, ""), "lat": c[0], "lon": c[1], "km": legs_km[i], "hours": hours_today(hrs.get(s)), "hours_raw": hrs.get(s)}
           for i, (s, c) in enumerate(best)]
    return {"place": prof.get("place") or z, "stops": out, "back_km": legs_km[-1], "km": round(sum(legs_km), 1),
            "minutes": minutes, "estimated": estimated, "unknown": unknown, "google": g, "apple": apple}


FUEL_TYPES = {"diesel": ("Diesel", 3), "e10": ("Super E10", 5), "e5": ("Super E5", 7)}


def fuel_type():
    ft = load_settings().get("fuel", {}).get("fuel_type", "diesel")
    return ft if ft in FUEL_TYPES else "diesel"


def diesel_source():
    tz = travel_zip()
    prof = load_settings().get("travel", {}).get(tz) if tz else None
    ort = (prof.get("place") or tz).split(",")[-1].strip() if prof else (fuel_settings().get("home") or "").split(",")[-1].strip() or "PLZ " + first_zip()
    return f"clever-tanken.de, {FUEL_TYPES[fuel_type()][0]}, Umkreis {ort}"


def fetch_diesel_price():
    return tracked("diesel", _fetch_diesel_price)


def _fetch_diesel_price():
    """Median of the cheapest open fuel prices around the current place (clever-tanken.de)."""
    z = travel_zip() or first_zip()
    prof = load_settings().get("travel", {}).get(z) if z else None
    if prof and prof.get("lat"):
        lat, lon, ort = prof["lat"], prof["lon"], (prof.get("place") or z).split(",")[-1].strip()
    else:
        info = plz_table().get(z) if z else None   # bundled GeoNames table: place, lat, lon
        if not info:
            raise RuntimeError("no home postcode configured yet")
        ort, lat, lon = info[0], float(info[1]), float(info[2])
    url = f"https://www.clever-tanken.de/tankstelle_liste?lat={lat:.3f}&lon={lon:.3f}&ort={urllib.parse.quote(ort)}&spritsorte={FUEL_TYPES[fuel_type()][1]}&r=15"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
    prices = [float(m.group(1)) + int(m.group(2)) / 1000 for m in re.finditer(r"(\d\.\d{2})<sup>(\d)", html)]
    prices = sorted(p for p in prices if 0.8 < p < 3.5)
    if not prices:
        raise RuntimeError("no prices found")
    import statistics
    return round(statistics.median(prices[:6]), 3), len(prices)


MG_API = "https://api.marktguru.de/api/v1/offers/search"
MG_HEADERS = {
    "x-apikey": "8Kk+pmbf7TgJ9nVj2cXeA7P5zBGv8iuutVVMRfOfvNE=",
    "x-clientkey": "WU/RH+PMGDi+gkZer3WbMelt6zcYHSTytNB7VpTia90=",
    "User-Agent": "Mozilla/5.0 (shopping-list-local)",
    "Accept": "application/json",
}

# Chains known to the planner (names as marktguru spells them)
# ---------- local offer catalog: every grocery / discounter / drugstore / beverage / organic offer for the current postcodes ----------
CATALOG_INDUSTRIES = {1009: "Supermarkt", 1023: "Discounter", 1024: "Drogerie", 1001: "Getränkemarkt", 1020: "Biomarkt",
                      1002: "Kaufhaus", 1004: "Mode & Schuh", 1007: "Spielzeug & Baby", 1027: "Zoo & Garten"}
MG_BASE = MG_API.rsplit("/offers", 1)[0]
CATALOG_DIR = os.path.join(DATA_ROOT, "catalog")
_catalog_lock = threading.Lock()
_catalog_building = set()


def _mg_get(path, timeout=25, tries=4):
    """GET from marktguru with retry/backoff on throttling (429) and transient errors."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(MG_BASE + path, headers=MG_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504) or i == tries - 1: raise
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            last = e
            if i == tries - 1: raise
        time.sleep(2 * (i + 1) ** 2)
    raise last


_catalog_progress = {}   # zip -> "3/9"
_catalog_errors = {}     # zip -> last error text


def _slim_offer(o, zipcode):
    adv = (o.get("advertisers") or [{}])[0]
    v = (o.get("validityDates") or [{}])[0]
    cats = o.get("categories") or []
    unit = (o.get("unit") or {}).get("shortName") or ""
    brand = (o.get("brand") or {}).get("name") or ""
    if "nobrand" in brand.lower(): brand = ""
    return {"id": o.get("id"), "store": adv.get("name") or "?", "ind": adv.get("industryId"),
            "product": (o.get("product") or {}).get("name") or "", "brand": brand,
            "desc": (o.get("description") or "")[:100], "price": o.get("price"), "oldPrice": o.get("oldPrice"),
            "refPrice": o.get("referencePrice"), "unit": unit, "volume": o.get("volume"), "pack": fmt_pack(o.get("volume"), unit),
            "cat": cats[0]["name"] if cats else "", "catId": cats[0]["id"] if cats else None,
            "from": (v.get("from") or "")[:10], "to": (v.get("to") or "")[:10], "loyalty": bool(o.get("requiresLoyalityMembership")),
            "img": (o.get("images") or {}).get("count", 0) > 0, "zip": zipcode}


def fetch_zip_catalog(zipcode, industries=CATALOG_INDUSTRIES, max_pages=4, on_part=None):
    """All offers of the given industries for one postcode (paged, 512 per call).
    on_part(offers_so_far, partial) is called after every industry so partial results can be saved/shown early."""
    out = []
    for n, ind in enumerate(industries, 1):
        _catalog_progress[zipcode] = f"{n}/{len(industries)}"
        off = 0
        for _ in range(max_pages):
            d = _mg_get(f"/offers?as=web&zipCode={zipcode}&industryId={ind}&limit=512&offset={off}")
            res = d.get("results") or []
            out += [_slim_offer(o, zipcode) for o in res if o.get("price") is not None]
            off += len(res)
            if len(res) < 512 or off >= (d.get("totalResults") or 0): break
            time.sleep(0.3)
        if on_part: on_part(list(out), n < len(industries))
        time.sleep(0.3)
    _catalog_progress.pop(zipcode, None)
    return out


def build_radius(base_zip, km, max_keep=5, max_probe=14):
    """Probe postcodes within km nearest-first; keep those that add a store chain not seen yet (max_keep).
    Returns {"kept": [{zip, place, km, new_stores}], "probed": n, "stores": {...}} and caches the probed catalogs."""
    seen_stores = set(o["store"] for o in fetch_zip_catalog(base_zip))
    kept, probed = [], 0
    last_place = None
    for dist, z, place in zips_within(base_zip, km):
        if probed >= max_probe or len(kept) >= max_keep: break
        if place == last_place: continue      # neighbouring postcodes of the same town rarely add a branch
        last_place = place; probed += 1
        try:
            cat = fetch_zip_catalog(z)
        except Exception as e:
            print("radius probe", z, "failed:", e); continue
        stores = set(o["store"] for o in cat)
        new = sorted(stores - seen_stores)
        if new:
            kept.append({"zip": z, "place": place, "km": dist, "new_stores": new}); seen_stores |= stores
            _save_zip_catalog(z, cat)
    return {"kept": kept, "probed": probed, "stores": sorted(seen_stores), "ts": time.strftime("%Y-%m-%d %H:%M")}


def _zip_catalog_path(z): return os.path.join(CATALOG_DIR, f"{z}.json")


def _save_zip_catalog(z, offers, partial=False):
    os.makedirs(CATALOG_DIR, exist_ok=True)
    write_json(_zip_catalog_path(z), {"zip": z, "ts": 0 if partial else time.time(), "partial": partial,
                                      "updated": time.strftime("%Y-%m-%d %H:%M"), "offers": offers})


EXTRA_SOURCES = {"norma": (refresh_norma, load_norma, "NORMA"), "action": (refresh_action, load_action, "Action"),
                 "globus_baumarkt": (refresh_globus_baumarkt, load_globus_baumarkt, "Globus Baumarkt"),
                 "expert": (refresh_expert, load_expert, "expert")}


def source_enabled(name):
    return bool(load_settings().get("sources", {}).get(name, True))


def refresh_catalog(zips=None, force=False):
    """Fetch/refresh the per-postcode catalogs for the current postcodes (skips ones younger than 20 h unless forced)."""
    zips = zips or current_zips()
    if os.environ.get("SL_NO_BACKGROUND") == "1":     # tests / offline runs: never touch the network
        print("catalog refresh skipped (SL_NO_BACKGROUND=1)"); return True
    ok = True
    for z in zips:
        with _catalog_lock:
            if z in _catalog_building: ok = False; continue      # another thread is fetching it – outcome unknown, let the scheduler re-check
            _catalog_building.add(z)
        try:
            cur = read_json(_zip_catalog_path(z), None)
            if cur and not force and time.time() - cur.get("ts", 0) < 20 * 3600: continue
            offs = tracked("offers", fetch_zip_catalog, z, on_part=lambda offs, part, z=z: _save_zip_catalog(z, offs, part))
            _save_zip_catalog(z, offs)
            _catalog_errors.pop(z, None)
            per_store = {}
            for o in offs or []: per_store[o.get("store", "?")] = per_store.get(o.get("store", "?"), 0) + 1
            print("catalog", z, "refreshed:", len(offs or []), "offers –", ", ".join(f"{k} {v}" for k, v in sorted(per_store.items())) or "no stores")   # v42: per-store line in the journal
        except Exception as e:
            _catalog_errors[z] = str(e)[:120]; _catalog_progress.pop(z, None); ok = False
            print("catalog", z, "failed:", e)
        finally:
            with _catalog_lock: _catalog_building.discard(z)
    for name, (refresh, _load, _label) in EXTRA_SOURCES.items():
        if not source_enabled(name): continue
        with _catalog_lock:
            busy = name in _catalog_building
            _catalog_building.add(name)
        if busy: ok = False; continue
        try: refresh(force); _catalog_errors.pop(name, None)
        except Exception as e: _catalog_errors[name] = str(e)[:120]; ok = False; print(name, "refresh failed:", e)
        finally:
            with _catalog_lock: _catalog_building.discard(name)
    return ok                                          # False = at least one source failed (errors are handled, not raised)


_cat_cache = {}
_cat_cache_lock = threading.Lock()


def _catalog_signature():
    """Changes whenever any catalog file is written – cheap single directory scan."""
    try:
        with os.scandir(CATALOG_DIR) as it:
            return max((e.stat().st_mtime_ns for e in it if e.name.endswith(".json")), default=0)
    except OSError:
        return 0


def load_catalog(zips=None):
    """Merged, de-duplicated, unexpired offers for the current postcodes + per-postcode freshness.
    Cached in memory per (postcodes, enabled sources, day) and invalidated when a catalog file changes –
    parsing 10+ JSON files per request used to cost ~200 ms."""
    zips = tuple(zips or current_zips())
    srcs = tuple(n for n in EXTRA_SOURCES if source_enabled(n))
    hidden = tuple(sorted(hidden_stores()))
    key = (zips, srcs, hidden, time.strftime("%Y-%m-%d"))
    sig = _catalog_signature()
    with _cat_cache_lock:
        hit = _cat_cache.get(key)
        if hit and hit[0] == sig:
            return hit[1], hit[2]
    out, meta = _load_catalog(list(zips), set(hidden))
    for x in out:
        if "grp" not in x: x["grp"] = group_of(x)
    with _cat_cache_lock:
        if len(_cat_cache) > 16: _cat_cache.clear()
        _cat_cache[key] = (sig, out, meta, [(x["product"] + " " + x["brand"] + " " + x["desc"] + " " + x["cat"]).lower() for x in out])
    return out, meta


def catalog_texts(offers):
    """Pre-lowercased search text aligned with the cached offer list (falls back to computing on the fly)."""
    with _cat_cache_lock:
        for sig, out, meta, texts in _cat_cache.values():
            if out is offers: return texts
    return [(x["product"] + " " + x["brand"] + " " + x["desc"] + " " + x["cat"]).lower() for x in offers]


def deal_marks():
    """Household marks on single offers: {"hidden": [ids], "pinned": [ids]}; expired offers are pruned on write."""
    m = load_settings().get("deal_marks") or {}
    return {"hidden": [str(x) for x in m.get("hidden", [])][-400:], "pinned": [str(x) for x in m.get("pinned", [])][-40:]}


def mark_deal(oid, action):
    """action: hide | unhide | pin | unpin.  Returns the new marks."""
    oid = str(oid)[:40]
    st = load_settings(); m = deal_marks()
    for k in ("hidden", "pinned"):
        m[k] = [x for x in m[k] if x != oid]
    if action == "hide": m["hidden"].append(oid)
    elif action == "pin": m["pinned"].insert(0, oid)
    elif action not in ("unhide", "unpin"): raise BadRequest("bad action")
    try:   # drop marks whose offers are gone (ended / not in the current catalog any more)
        alive = {str(o["id"]) for o in load_catalog()[0]}
        if alive:
            m = {k: [x for x in v if x in alive or x == oid] for k, v in m.items()}
    except Exception as e:
        print("mark prune failed:", e)
    st["deal_marks"] = m; save_settings(st)
    return m


def hidden_stores():
    """Stores the user switched off in Settings → Läden (applies to Deals, Plan, recipes alike)."""
    return [str(x) for x in load_settings().get("hidden_stores", []) if isinstance(x, str)]


def _load_catalog(zips, hidden=frozenset()):
    seen, out, meta = set(), [], []
    today = time.strftime("%Y-%m-%d")
    for z in zips:
        c = read_json(_zip_catalog_path(z), None)
        if not c:
            meta.append({"zip": z, "updated": None}); continue
        meta.append({"zip": z, "updated": c.get("updated"), "n": len(c.get("offers", [])), "partial": bool(c.get("partial"))})
        for o in c.get("offers", []):
            if o["id"] in seen or not offer_valid(o, today) or o.get("store") in hidden: continue
            seen.add(o["id"]); out.append(o)
    for name, (_refresh, load, _label) in EXTRA_SOURCES.items():
        if not source_enabled(name): continue
        c = load()
        if c:
            meta.append({"zip": name, "updated": c.get("updated"), "n": len(c.get("offers", []))})
            out.extend(o for o in c.get("offers", []) if offer_valid(o, today) and o.get("store") not in hidden)
        else:
            meta.append({"zip": name, "updated": None})
    return out, meta


def store_inventory():
    """Every store present in the raw catalog files (ignoring the hidden list) with offer counts and where it comes
    from – the Settings → Läden list. Stores the user hid but that currently have no offers stay listed too."""
    today = time.strftime("%Y-%m-%d")
    inv = {}
    for z in current_zips():
        c = read_json(_zip_catalog_path(z), None) or {}
        for o in c.get("offers", []):
            if not offer_valid(o, today): continue
            e = inv.setdefault(o["store"], {"name": o["store"], "n": 0, "zips": set(), "src": "marktguru"})
            e["n"] += 1; e["zips"].add(z)
    for name, (_refresh, load, label) in EXTRA_SOURCES.items():
        if not source_enabled(name): continue
        c = load() or {}
        for o in c.get("offers", []):
            if not offer_valid(o, today): continue
            e = inv.setdefault(o["store"], {"name": o["store"], "n": 0, "zips": set(), "src": label})
            e["n"] += 1
    hidden = set(hidden_stores())
    for h in hidden:
        inv.setdefault(h, {"name": h, "n": 0, "zips": set(), "src": "–"})
    out = [{"name": v["name"], "n": v["n"], "zips": sorted(v["zips"]), "src": v["src"], "enabled": v["name"] not in hidden} for v in inv.values()]
    return sorted(out, key=lambda x: (-x["n"], x["name"].lower()))


def norma_search(query):
    """Local substring search over the whole catalog (marktguru postcodes + Norma, Action, …).
    Used alongside marktguru's search endpoint so the list/plan sees every store the Angebote tab sees."""
    q = query.lower().strip()
    if len(q) < 2: return []
    offers, _meta = load_catalog()
    return [dict(o) for o, s in zip(offers, catalog_texts(offers)) if q in s]


STALE_DAYS = int(os.environ.get("STALE_DAYS", "8"))   # catalogs refresh weekly (Monday 07:00) -> anything older than a week + 1 day of grace is a problem
_stale_logged = {}

def catalog_age_days(zips):
    """Age in days of the freshest offer catalog for the given zips (None if there is none)."""
    best = None
    for z in zips:
        c = read_json(_zip_catalog_path(z), None)
        if not c or not c.get("updated"): continue
        try: ts = time.mktime(time.strptime(c["updated"][:16], "%Y-%m-%d %H:%M"))
        except Exception: continue
        age = (time.time() - ts) / 86400
        best = age if best is None else min(best, age)
    return None if best is None else round(best, 1)

def source_health(zips):
    """{stale_days, stale} for the home zips; logs to stderr (→ journald) once per day while stale."""
    age = catalog_age_days(zips)
    stale = age is None or age > STALE_DAYS
    if stale:
        day = time.strftime("%Y-%m-%d")
        if _stale_logged.get("day") != day:
            _stale_logged["day"] = day
            print(f"[health] offer catalog stale: age={age} days (limit {STALE_DAYS}) zips={list(zips)}", file=sys.stderr, flush=True)
    return {"stale_days": age, "stale": stale}

def query_catalog(q="", store="", cat="", sort="discount", offset=0, limit=60, grp=""):
    offers, meta = load_catalog()
    ql = q.lower().strip()
    if ql:
        words = ql.split()
        offers = [o for o, s in zip(offers, catalog_texts(offers)) if all(w in s for w in words)]
    else:
        offers = list(offers)        # never sort the shared cached list in place
    stores = {}
    for o in offers: stores[o["store"]] = stores.get(o["store"], 0) + 1
    if store: offers = [o for o in offers if o["store"] == store]
    groups = {}
    for o in offers: groups[o["grp"]] = groups.get(o["grp"], 0) + 1
    if grp: offers = [o for o in offers if o["grp"] == grp]
    cats = {}
    for o in offers:
        if o["cat"]: cats[o["cat"]] = cats.get(o["cat"], 0) + 1
    if cat: offers = [o for o in offers if o["cat"] == cat]
    disc = lambda o: (o["oldPrice"] - o["price"]) / o["oldPrice"] if o.get("oldPrice") and o["oldPrice"] > o["price"] else 0
    marks = deal_marks()                                   # per household: hidden ads disappear, pinned ads float to the top
    hidden, pinned = set(marks.get("hidden", [])), marks.get("pinned", [])
    if hidden: offers = [o for o in offers if str(o["id"]) not in hidden]
    if sort == "price": offers.sort(key=lambda o: o["price"])
    elif sort == "name": offers.sort(key=lambda o: (o["brand"] + " " + o["product"]).lower())
    elif sort == "store": offers.sort(key=lambda o: (o["store"], -disc(o)))
    elif sort == "new": offers.sort(key=lambda o: o["from"], reverse=True)
    else: offers.sort(key=lambda o: (-disc(o), o["price"]))
    if pinned:
        rank = {pid: i for i, pid in enumerate(pinned)}
        offers.sort(key=lambda o: rank.get(str(o["id"]), len(rank)))   # stable: pinned first (in pin order), rest keeps its sort
    page = [dict(o, disc=round(disc(o) * 100), pinned=str(o["id"]) in rank) if pinned else dict(o, disc=round(disc(o) * 100)) for o in offers[offset:offset + limit]]
    return {"total": len(offers), "results": page, "marks": marks,
            "groups": [[g[0], groups.get(g[0], 0)] for g in GROUPS if groups.get(g[0])],
            "stores": sorted(stores.items(), key=lambda x: -x[1]), "cats": sorted(cats.items(), key=lambda x: -x[1])[:40],
            "zips": meta, "updated": max((m["updated"] or "" for m in meta), default=None)}


def mg_search(query, limit=40):
    """Search all ZIPS, merge, de-duplicate by offer id."""
    seen, raw = set(), []
    if OFFLINE: return []                                        # offline / demo: nothing to search, no 50 "failed" log lines
    for z in current_zips_from(load_settings()["zips"])[:3]:     # home postcodes only – radius/extra postcodes come from the local catalog
        params = urllib.parse.urlencode({"as": "web", "q": query, "zipCode": z, "limit": limit, "offset": 0})
        req = urllib.request.Request(f"{MG_API}?{params}", headers=MG_HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.load(r)
        except Exception as e:
            print("marktguru", z, query, "failed:", e)
            continue
        for o in data.get("results", []):
            key = o.get("id") or (o.get("price"), o.get("description"))
            if key in seen:
                continue
            seen.add(key)
            raw.append(o)
    out = []
    for o in raw:
        store = (o.get("advertisers") or [{}])[0].get("name") or "?"
        price = o.get("price")
        if price is None:
            continue
        v = (o.get("validityDates") or [{}])[0]
        out.append({
            "store": store,
            "product": (o.get("product") or {}).get("name") or "",
            "brand": ("" if "nobrand" in ((o.get("brand") or {}).get("name") or "") else (o.get("brand") or {}).get("name") or ""),
            "desc": o.get("description") or "",
            "price": price,
            "oldPrice": o.get("oldPrice"),
            "refPrice": o.get("referencePrice"),
            "unit": (o.get("unit") or {}).get("shortName") or "",
            "volume": o.get("volume"),          # pack size in kg / l / Stk
            "pack": fmt_pack(o.get("volume"), (o.get("unit") or {}).get("shortName") or ""),
            "loyalty": bool(o.get("requiresLoyalityMembership")),
            "from": (v.get("from") or "")[:10],
            "to": (v.get("to") or "")[:10],
            "url": f"https://www.marktguru.de/search?q={urllib.parse.quote(query)}&zipCode={first_zip()}",
        })
    have = set(seen)
    for o in norma_search(query):
        if o.get("id") in have: continue
        have.add(o.get("id")); out.append(o)
    return out


def fmt_pack(v, unit):
    if not v:
        return ""
    if unit == "kg":
        return f"{v*1000:.0f} g" if v < 1 else f"{v:g} kg"
    if unit == "l":
        return f"{v*1000:.0f} ml" if v < 1 else f"{v:g} l"
    return f"{v:g} {unit}"


def parse_size(txt):
    """'250 g' -> (0.25,'kg'); '1,5 l' -> (1.5,'l'); '16 oz' -> (0.4536,'kg'); '10 Stk' -> (10,'Stk')"""
    if not txt:
        return None
    m = re.search(r"([\d.,]+)\s*(fl\.?\s*oz|lbs|lb|oz|kg|ml|g|l|stück|stk|st|pcs|x)?", txt.lower())
    if not m:
        return None
    try:
        n = float(m.group(1).replace(",", "."))
    except ValueError:
        return None
    u = (m.group(2) or "").replace(".", "").replace(" ", "")
    if u == "g": return (n / 1000, "kg")
    if u == "kg": return (n, "kg")
    if u in ("oz",): return (n * 0.0283495, "kg")
    if u in ("lb", "lbs"): return (n * 0.453592, "kg")
    if u == "ml": return (n / 1000, "l")
    if u == "l": return (n, "l")
    if u == "floz": return (n * 0.0295735, "l")
    if u in ("stk", "stück", "st", "pcs", "x", ""): return (n, "Stk")
    return None


def split_query(query):
    """'Eier -gekocht -likör' -> ('Eier', ['gekocht','likör'])"""
    words = query.split()
    pos = " ".join(w for w in words if not w.startswith("-"))
    neg = [w[1:].lower() for w in words if w.startswith("-") and len(w) > 1]
    return pos or query, neg


def relevance_filter(query, offers):
    """Keep offers whose product/description contains the query; drop ones with excluded words (-word)."""
    q, neg = split_query(query)
    q = q.lower()
    if neg:
        offers = [o for o in offers if not any(n in (o["product"] + " " + o["brand"] + " " + o["desc"]).lower() for n in neg)]
    strict = [o for o in offers if q in (o["product"] + " " + o["desc"]).lower()]
    offers = strict or offers
    offers = [o for o in offers if o["store"] in STORES] or offers
    offers = drop_outliers([o for o in offers if offer_valid(o)])
    return sorted(offers, key=lambda o: (o["refPrice"] if o["refPrice"] else o["price"]))


def run_price_search(items):
    with _search_lock:
        r = _run_price_search(items)
        n_err = sum(1 for v in r.get("results", {}).values() if v.get("error"))
        if r.get("results") and n_err >= max(3, len(r["results"]) // 2): health_fail("offers", f"{n_err} von {len(r['results'])} Suchen fehlgeschlagen")
        else: health_ok("offers")
        return r


def _run_price_search(items):
    results = {}
    for it in items:
        if it.get("cat", "local") != "local":
            continue
        q = it.get("query") or it["name"]
        try:
            offers = relevance_filter(q, mg_search(split_query(q)[0]))
            size = parse_size(it.get("size"))
            for o in offers:
                o["norm"] = None
                if size and o.get("refPrice") and o.get("unit") == size[1]:
                    norm = round(o["refPrice"] * size[0], 2)         # price for YOUR pack size
                    # 'Stk' data is unreliable when the flyer pack is "1 Stk" (often per sheet/pod/etc.)
                    if not (size[1] == "Stk" and (o.get("volume") or 0) <= 1) and 0.1 * o["price"] <= norm <= 10 * o["price"]:
                        o["norm"] = norm
            if size:
                offers.sort(key=lambda o: (o["norm"] is None, o["norm"] if o["norm"] is not None else o["price"]))
            by_store = {}
            for o in offers:  # cheapest per store (by unit price, then price)
                if o["store"] not in by_store:
                    by_store[o["store"]] = o
            keep = list(by_store.values())                    # cheapest per store – every store survives the cut
            for o in offers:
                if len(keep) >= 12: break
                if o not in keep: keep.append(o)
            keep.sort(key=lambda o: (o.get("norm") is None, o["norm"] if o.get("norm") is not None else o["price"]))
            results[str(it["id"])] = {"query": q, "offers": keep, "byStore": by_store, "error": None}
        except Exception as e:
            results[str(it["id"])] = {"query": q, "offers": [], "error": str(e)}
        time.sleep(0.2)
    old = load_cache().get("results", {})
    old.update(results)
    cache = {"updated": time.strftime("%Y-%m-%d %H:%M"), "updated_ts": time.time(), "zip": ",".join(current_zips()),
             "results": old, "next_auto": next_auto_str(), "diesel": load_cache().get("diesel")}
    try:
        price, n = fetch_diesel_price()
        cache["diesel"] = {"price": price, "n": n, "updated": time.strftime("%Y-%m-%d %H:%M"), "source": diesel_source()}
    except Exception as e:
        print("diesel price fetch failed:", e)
    save_cache(cache)
    try:
        from meals import warm_ingredient_deals   # late import: meals builds on offers
        warm_ingredient_deals(force=True)
    except Exception: pass
    return cache


