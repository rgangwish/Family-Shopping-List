"""core: config, validation, profiles, settings, items/offers storage, health tracking."""
import json, os, re, time, threading, urllib.request, urllib.parse, urllib.error, random
import math, hmac, hashlib, secrets, html as _html
HERE = os.path.dirname(os.path.abspath(__file__))

# SL_OFFLINE=1 (implied by SL_NO_BACKGROUND=1, which the test suites set): refuse every outbound HTTP request.
# Tests must behave the same on a laptop without internet and on a CI runner with it – otherwise real geocoding /
# routing answers change timings and state mid-test. The app degrades gracefully: features just report "unavailable".
if os.environ.get("DEMO") == "1": os.environ["SL_NO_BACKGROUND"] = "1"   # demo = no network at all; must be set before the check below
if os.name == "posix": os.umask(0o077)     # v43: every file this process creates (profiles, sessions, logs, backups) is owner-only.
                                           # Must run before anything below writes – migrate_legacy_files() / write_json run at import.
OFFLINE = os.environ.get("SL_OFFLINE") == "1" or os.environ.get("SL_NO_BACKGROUND") == "1"
if OFFLINE:
    class _OfflineHandler(urllib.request.BaseHandler):
        handler_order = 100
        def http_open(self, req): raise urllib.error.URLError("offline mode (SL_OFFLINE=1): outbound HTTP disabled")
        https_open = http_open
    urllib.request.install_opener(urllib.request.build_opener(_OfflineHandler))
DEMO = os.environ.get("DEMO") == "1"      # DEMO=1: throwaway data folder, sample list + fake catalog, no PIN, no network jobs
# All mutable state (profiles/, backups/, catalog/, .secret, sessions.json, access.json, access.log) lives under DATA_ROOT:
# next to app.py by default, DATA_DIR=/data in Docker, demo_data/ in DEMO mode.
DATA_ROOT = os.path.join(HERE, "demo_data") if DEMO else (os.environ.get("DATA_DIR") or HERE)
os.makedirs(DATA_ROOT, exist_ok=True)
_lock = threading.RLock()         # file reads/writes (re-entrant: callers may already hold it)
_search_lock = threading.Lock()   # only one offer refresh at a time
_write_lock = threading.RLock()   # one mutation (read-modify-write of items/settings) at a time – two phones adding at once must not lose an item


def write_json(path, obj, **kw):
    """Atomic JSON write: temp file + fsync + os.replace, retried on Windows PermissionError (Defender / sync tools)."""
    kw.setdefault("ensure_ascii", False)
    tmp = path + ".tmp"
    with _lock:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, **kw); f.flush(); os.fsync(f.fileno())
        for attempt in range(8):
            try:
                os.replace(tmp, path); return
            except PermissionError:
                if attempt == 7: raise
                time.sleep(0.05 * (2 ** attempt))


def offer_valid(o, today=None):
    """False once the flyer validity ('to', YYYY-MM-DD) is in the past. Offers without a date are kept."""
    to = (o.get("to") or "")[:10]
    return not to or to >= (today or time.strftime("%Y-%m-%d"))


def drop_outliers(offers):
    """Cold-start sanity, unit-aware:
    - offers priced per kg / l are compared on their *unit* price (refPrice) within the same unit, so a 1 kg block of cheese
      (11,99 €, 11,99 €/kg) survives next to 100 g slices (1,19 €, 11,90 €/kg);
    - when the majority of offers are per kg / l, a per-piece offer (unit 'Stk' or none) is dropped if its pack price exceeds
      4x the median pack price of that majority – the 19,99 € toaster among 0,89 € toast, the dishwasher among dish soap.
    Needs 3+ offers; otherwise untouched."""
    if len(offers) < 3:
        return offers
    def med(xs):
        xs = sorted(xs); return xs[len(xs) // 2]
    groups = {}
    for o in offers:
        groups.setdefault(o.get("unit") if o.get("unit") in ("kg", "l") else "piece", []).append(o)
    major = max(groups, key=lambda k: len(groups[k]))
    keep = []
    for unit, grp in groups.items():
        if unit in ("kg", "l"):
            ref = [o["refPrice"] for o in grp if o.get("refPrice")]
            m = med(ref) if len(ref) >= 3 else None
            keep += [o for o in grp if not (m and o.get("refPrice") and o["refPrice"] > 4 * m)]
        else:   # per piece
            if major in ("kg", "l") and len(groups[major]) >= 3:
                pm = med([o["price"] for o in groups[major] if o.get("price")])
                keep += [o for o in grp if not (o.get("price") and o["price"] > 4 * pm)]
            else:
                p = [o["price"] for o in grp if o.get("price")]
                m = med(p) if len(p) >= 3 else None
                keep += [o for o in grp if not (m and o.get("price") and o["price"] > 4 * m)]
    return [o for o in offers if o in keep]


def read_json(path, default):
    """Read JSON under the write lock; a corrupt file is renamed aside (*.corrupt) and the default returned."""
    if not os.path.exists(path):
        return default
    with _lock:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (ValueError, OSError) as e:
            print("corrupt json", path, e)
            try: os.replace(path, path + ".corrupt")
            except OSError: pass
            return default
APP_PIN = "" if os.environ.get("DEMO") == "1" else os.environ.get("APP_PIN", "").strip()   # optional: protect the app with a PIN (recommended when shared via internet). DEMO=1 never asks.
MAX_BODY = 256 * 1024   # POST bodies (recipe builder photos ≤ ~180 KB data URL); GET ?data= stays at 8 KB
RECEIPT_MAX_BODY = 1200 * 1024   # v42: receipt photos (client downsizes to 2000 px grey JPEG ≈ 500 KB, base64 ≈ 700 KB)
MAX_ITEMS = 500
STR_MAX = 120
class BadRequest(Exception):
    pass


def v_str(v, maxlen=STR_MAX, allow_empty=True):
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise BadRequest("expected text")
    v = "".join(ch for ch in v if ch.isprintable()).strip()[:maxlen]
    if not v and not allow_empty:
        raise BadRequest("value required")
    return v


def v_num(v, lo=0.0, hi=100000.0, allow_none=True):
    if v is None or v == "":
        if allow_none:
            return None
        raise BadRequest("number required")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise BadRequest("expected number")
    v = float(v)
    if not math.isfinite(v) or not (lo <= v <= hi):
        raise BadRequest("number out of range")
    return round(v, 3)


def v_bool(v):
    if isinstance(v, bool):
        return v
    raise BadRequest("expected true/false")


def v_int(v, lo=0, hi=10**9):
    if isinstance(v, bool) or not isinstance(v, int) or not (lo <= v <= hi):
        raise BadRequest("expected integer")
    return v


def v_list_str(v, maxlen=50):
    if not isinstance(v, list):
        raise BadRequest("expected list")
    return [v_str(x, 60) for x in v[:maxlen]]


def clean_item_fields(d):
    """Whitelist + validate the fields a client may set on an item."""
    out = {}
    if "name" in d: out["name"] = v_str(d["name"], 80, allow_empty=False)
    if "query" in d: out["query"] = v_str(d["query"], 120)
    if "qty" in d: out["qty"] = v_str(d["qty"], 20)
    if "size" in d: out["size"] = v_str(d["size"], 20)
    if "checked" in d: out["checked"] = v_bool(d["checked"])
    if "price" in d: out["price"] = v_num(d["price"], 0, 10000)
    if "price_est" in d: out["price_est"] = v_bool(d["price_est"])
    if "tag" in d: out["tag"] = v_str(d["tag"], 60)
    if "online" in d: out["online"] = v_num(d["online"], 0, 100000)          # cheapest online price you found (manual)
    if "online_url" in d:
        u = v_str(d["online_url"], 300)
        if u and not re.match(r"^https?://[^\s]+$", u): raise BadRequest("online_url must be http(s)")
        out["online_url"] = u
    if "buy_online" in d: out["buy_online"] = v_bool(d["buy_online"])
    if "staple" in d: out["staple"] = v_bool(d["staple"])
    if "cat" in d:
        if d["cat"] not in CATS: raise BadRequest("unknown category")
        out["cat"] = d["cat"]
    return out


def _server_secret():
    """Random per-installation key (./.secret, created once). Tokens and PIN hashes are bound to it, so they
    cannot be derived from the PIN alone – delete the file to invalidate every session and force re-login."""
    path = os.path.join(DATA_ROOT, ".secret")
    try:
        with open(path, "rb") as f:
            k = f.read().strip()
        if len(k) >= 32: return k
    except OSError:
        pass
    import secrets
    k = secrets.token_hex(32).encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f: f.write(k)
    return k


SERVER_SECRET = _server_secret()


def pin_token():
    return hmac.new(SERVER_SECRET + APP_PIN.encode(), b"shopping-list-session", hashlib.sha256).hexdigest()
# ---------- profiles (separate households: own list, postcode, car, recipes, history) ----------
PROFILES_FILE = os.path.join(DATA_ROOT, "profiles.json")
PROFILES_DIR = os.path.join(DATA_ROOT, "profiles")
PER_PROFILE = ("items.json", "offers_cache.json", "settings.json", "custom_recipes.json", "ingredient_cache.json", "meal_plan.json", "history.json")
_ctx = threading.local()
_prof_lock = threading.Lock()


_prof_cache = {"mtime": None, "data": None}


def load_profiles():
    """profiles.json is consulted several times per request – cache it by file mtime."""
    try: mt = os.stat(PROFILES_FILE).st_mtime_ns
    except OSError: mt = None
    if mt is None or mt != _prof_cache["mtime"]:
        _prof_cache["data"] = read_json(PROFILES_FILE, None) or [{"id": "home", "name": "Zuhause", "emoji": "🏠"}]
        _prof_cache["mtime"] = mt
    return [dict(p) for p in _prof_cache["data"]]


def save_profiles(pr):
    write_json(PROFILES_FILE, pr, indent=1)
    _prof_cache["mtime"] = None


SECRET = SERVER_SECRET + (APP_PIN or "no-pin").encode() + b"|profile-secret"


def profile_token(pr):
    return hmac.new(SECRET, ("profile:" + pr["id"] + ":" + pr.get("pin_hash", "")).encode(), hashlib.sha256).hexdigest()[:40]


def pin_hash(pid, pin):
    """Slow, peppered hash for profile/family PINs: pbkdf2-sha256, 200k rounds, salt = profile id + server secret.
    A leaked profiles.json alone is therefore not enough to brute-force the short PINs offline."""
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), (pid + ":").encode() + SERVER_SECRET, 200_000)
    return "pbkdf2$" + dk.hex()


def pin_matches(pr, pin):
    """Verify a PIN against a profile; also accepts the legacy unsalted sha256 hash (upgraded by the caller)."""
    h = pr.get("pin_hash") or ""
    if h.startswith("pbkdf2$"):
        return hmac.compare_digest(pin_hash(pr["id"], pin), h)
    return hmac.compare_digest(hashlib.sha256((pr["id"] + ":" + pin).encode()).hexdigest(), h)


# ---------- brute-force protection (per client address, in memory) ----------
_fails = {}
_fail_lock = threading.Lock()


def auth_delay(key):
    """Seconds the client must still wait before another PIN attempt (0 = allowed). 5 free tries per 15 min,
    then 30 s doubling per further failure up to 1 h."""
    with _fail_lock:
        n, last = _fails.get(key, (0, 0))
        if time.time() - last > 900: n = 0
        if key == "*global*":            # server-wide budget (defeats address rotation): 30 free per 15 min, then 10 s between attempts
            if n < 30: return 0
            return max(0, int(10 - (time.time() - last)) + 1)
        if n < 5: return 0
        wait = min(3600, 30 * 2 ** (n - 5))
        return max(0, int(wait - (time.time() - last)) + 1)


def auth_fail(key):
    with _fail_lock:
        n, last = _fails.get(key, (0, 0))
        if time.time() - last > 900: n = 0
        _fails[key] = (n + 1, time.time())
        if len(_fails) > 5000:            # keep the table bounded
            for k in sorted(_fails, key=lambda k: _fails[k][1])[:2500]: _fails.pop(k, None)


def auth_ok(key):
    with _fail_lock: _fails.pop(key, None)


def family_id(pr):
    """Family = the primary profile's id. Profiles without a 'family' field are primaries of their own family."""
    return pr.get("family") or pr["id"]


def is_primary(pr):
    return family_id(pr) == pr["id"]


def primary_of(pr, prs):
    fid = family_id(pr)
    return next((x for x in prs if x["id"] == fid), pr)


def profile_ids():
    return [p["id"] for p in load_profiles()]


def set_profile(pid):
    _ctx.profile = pid if pid in profile_ids() else profile_ids()[0]
    return _ctx.profile


def current_profile():
    return getattr(_ctx, "profile", None) or profile_ids()[0]


def bg(fn, *args):
    """Run fn in a daemon thread *for the current profile* (thread-locals are not inherited)."""
    pid = current_profile()
    def run():
        set_profile(pid)
        try: fn(*args)
        except Exception as e: print("background task failed:", e)
    threading.Thread(target=run, daemon=True).start()


def P(name):
    """Path of a per-profile data file for the profile handling the current request/thread."""
    d = os.path.join(PROFILES_DIR, current_profile())
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, name)


def migrate_legacy_files():
    """First start after the profile update: move the single-household files into profiles/home/."""
    home = os.path.join(PROFILES_DIR, "home")
    if os.path.isdir(home): return
    os.makedirs(home, exist_ok=True)
    for n in PER_PROFILE:
        src = os.path.join(HERE, n)
        if os.path.exists(src):
            os.replace(src, os.path.join(home, n))
    if not os.path.exists(PROFILES_FILE):
        save_profiles([{"id": "home", "name": "Zuhause", "emoji": "🏠"}])
    print("migrated data files into profiles/home/")


migrate_legacy_files()
ITEMS_FILE = "items.json"
CACHE_FILE = "offers_cache.json"
# Home postcode(s). Every household profile stores its own ("home_zips" in its settings.json – entered when the
# profile is created or in Settings → Location). HOME_ZIPS in the environment only seeds brand-new profiles.
# Several comma-separated postcodes are merged (marktguru assigns flyers per postcode and misses chains in
# small villages – add the towns you actually drive to).
DEFAULT_ZIPS = ",".join(z for z in re.split(r"[,\s;]+", os.environ.get("HOME_ZIPS", os.environ.get("ZIPS", ""))) if re.fullmatch(r"\d{5}", z))
SETTINGS_FILE = "settings.json"
APP_VERSION = "43"


def load_settings():
    st = {"zips": DEFAULT_ZIPS, "home_zips": DEFAULT_ZIPS}
    st.update(read_json(P(SETTINGS_FILE), {}))
    if not st.get("home_zips") and st.get("zips"):   # pre-v37 profile: whatever was configured is home
        st["home_zips"] = st["zips"]
    return st


def home_zips(st=None):
    return (st or load_settings()).get("home_zips") or DEFAULT_ZIPS


def first_zip():
    z = current_zips()
    return z[0] if z else ""


def update_settings(fn):
    """Atomic read-modify-write of the current profile's settings: fn(st) mutates in place. Use this from background tasks."""
    with _write_lock:
        st = load_settings(); fn(st); save_settings(st); return st

def save_settings(st):
    write_json(P(SETTINGS_FILE), st, indent=1)


def current_zips_from(z):
    zips = [x.strip() for x in re.split(r"[,\s;]+", z or "") if x.strip()]
    return [x for x in zips if re.fullmatch(r"\d{5}", x)] or [x for x in DEFAULT_ZIPS.split(",") if x]


_PLZ = {}


def plz_table():
    """German postcode -> (place, lat, lon); GeoNames export (CC BY 4.0), bundled in data/plz.csv."""
    if not _PLZ:
        p = os.path.join(HERE, "data", "plz.csv")
        try:
            with open(p, encoding="utf-8") as f:
                next(f)
                for line in f:
                    z, place, la, lo = line.rstrip("\n").split(";")
                    _PLZ[z] = (place, float(la), float(lo))
        except OSError as e:
            print("plz table missing:", e)
    return _PLZ


def zips_within(z, km):
    """Postcodes within km of postcode z, nearest first (air distance), excluding z itself."""
    import math
    t = plz_table(); me = t.get(z)
    if not me or not km:
        return []
    p = math.pi / 180
    def d(a, b):
        x = 0.5 - math.cos((b[0] - a[0]) * p) / 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * (1 - math.cos((b[1] - a[1]) * p)) / 2
        return 12742 * math.asin(math.sqrt(x))
    out = []
    for oz, (place, la, lo) in t.items():
        if oz == z: continue
        dist = d((me[1], me[2]), (la, lo))
        if dist <= km: out.append((round(dist, 1), oz, place))
    return sorted(out)


def radius_zips(st=None):
    """Extra postcodes selected for the current place by the radius probe (see offers.build_radius)."""
    st = st or load_settings()
    base = (current_zips_from(st["zips"]) or [""])[0]
    r = st.get("radius_sets", {}).get(f"{base}:{st.get('radius', 0)}")
    return [x["zip"] for x in (r or {}).get("kept", [])]


def current_zips():
    st = load_settings()
    base = current_zips_from(st["zips"])
    manual = [z for z in st.get("extra_zips", []) if z not in base]
    extra = [z for z in radius_zips(st) if z not in base and z not in manual]
    return (base + manual + extra)[:9]

STORES = [
    "Lidl", "ALDI SÜD", "Netto Marken-Discount", "Norma", "PENNY",
    "REWE", "EDEKA", "Kaufland", "nah & gut", "Globus",
    "dm-drogerie markt", "dm", "Rossmann", "ROSSMANN", "Müller", "Action", "tegut", "REWE Center", "nahkauf", "trinkgut",
    "ALDI Nord", "Aldi Nord", "HIT", "Marktkauf", "Woolworth", "KiK", "NORMA", "Globus Baumarkt", "expert", "E center", "Getränke Hoffmann", "Alnatura", "denns BioMarkt", "Netto",
]

DEFAULT_ITEMS = [
    {"name": "Milch", "size": "1 l", "query": "Milch", "qty": "4 L"},
    {"name": "Butter", "size": "250 g", "query": "Butter", "qty": "2"},
    {"name": "Eier", "size": "10 Stk", "query": "Eier -gekocht -spätzle -likör -salat -maultaschen -ravioloni -nudeln", "qty": ""},
    {"name": "Brot", "size": "500 g", "query": "Brot", "qty": "1"},
    {"name": "Toastbrot", "size": "500 g", "query": "Toast", "qty": "1"},
    {"name": "Käse (Gouda)", "size": "400 g", "query": "Gouda", "qty": "1"},
    {"name": "Joghurt", "size": "500 g", "query": "Joghurt", "qty": "6"},
    {"name": "Kaffee", "size": "500 g", "query": "Kaffee", "qty": "1"},
    {"name": "Nudeln", "size": "500 g", "query": "Nudeln", "qty": "2"},
    {"name": "Reis", "size": "1 kg", "query": "Reis", "qty": "1"},
    {"name": "Kartoffeln", "size": "2.5 kg", "query": "Kartoffeln", "qty": "2.5 kg"},
    {"name": "Zwiebeln", "size": "1 kg", "query": "Zwiebeln", "qty": "1 kg"},
    {"name": "Tomaten", "size": "500 g", "query": "Tomaten", "qty": "500 g"},
    {"name": "Äpfel", "size": "1 kg", "query": "Äpfel", "qty": "1 kg"},
    {"name": "Bananen", "size": "1 kg", "query": "Bananen", "qty": "1 kg"},
    {"name": "Hähnchenbrust", "size": "1 kg", "query": "Hähnchenbrust", "qty": "1 kg"},
    {"name": "Hackfleisch", "size": "500 g", "query": "Hackfleisch", "qty": "500 g"},
    {"name": "Olivenöl", "size": "750 ml", "query": "Olivenöl", "qty": "1"},
    {"name": "Mineralwasser", "size": "12 l", "query": "Mineralwasser", "qty": "1 Kasten"},
    {"name": "Toilettenpapier", "size": "10 Stk", "query": "Toilettenpapier", "qty": "1"},
    {"name": "Spülmittel", "size": "500 ml", "query": "Spülmittel", "qty": "1"},
    {"name": "Waschmittel", "size": "1 kg", "query": "Waschmittel", "qty": "1"},
    # US commissary items (for families with base access) – prices entered manually
    {"name": "Peanut butter (Jif)", "size": "16 oz", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Cheddar cheese block", "size": "8 oz", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Breakfast cereal", "size": "18 oz", "qty": "2", "cat": "commissary", "price": None},
    {"name": "Ranch dressing", "size": "16 fl oz", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Tortillas", "size": "10 Stk", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Bacon (US style)", "size": "16 oz", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Maple syrup", "size": "12 fl oz", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Ziploc bags", "size": "50 Stk", "qty": "1", "cat": "commissary", "price": None},
    {"name": "Tide pods", "size": "42 Stk", "qty": "1", "cat": "commissary", "price": None},
]
CATS = {"local": "Deutsche Märkte", "commissary": "Commissary (US)"}
AUTO_REFRESH_DAY = int(os.environ.get("REFRESH_DAY", "0"))    # 0 = Monday (new Prospekte)
AUTO_REFRESH_HOUR = int(os.environ.get("REFRESH_HOUR", "7"))
MAX_CACHE_AGE_H = 7 * 24



def load_items():
    if not os.path.exists(P(ITEMS_FILE)):
        save_items([dict({"query": i["name"], "cat": "local", "price": None}, **i, id=n + 1, checked=False)
                    for n, i in enumerate(DEFAULT_ITEMS)])
    items = read_json(P(ITEMS_FILE), None)
    if items is None:   # corrupt file was moved aside -> start from the last nightly backup is the user's call; keep the app alive
        items = []
    for i in items:  # migrate older lists
        i.setdefault("cat", "local"); i.setdefault("price", None); i.setdefault("query", i["name"]); i.setdefault("size", "")
    return items


def save_items(items):
    write_json(P(ITEMS_FILE), items, indent=1)


def load_cache():
    return read_json(P(CACHE_FILE), {"updated": None, "results": {}})


def save_cache(c):
    write_json(P(CACHE_FILE), c, indent=1)


def next_auto_ts(now=None):
    import datetime as dt
    now = now or dt.datetime.now()
    d = now.replace(hour=AUTO_REFRESH_HOUR, minute=0, second=0, microsecond=0)
    days = (AUTO_REFRESH_DAY - now.weekday()) % 7
    d += dt.timedelta(days=days)
    if d <= now:
        d += dt.timedelta(days=7)
    return d.timestamp()


def next_auto_str():
    return time.strftime("%a %d.%m.%Y %H:%M", time.localtime(next_auto_ts()))


HEALTH = {}
_health_lock = threading.Lock()


def health_ok(key):
    with _health_lock: HEALTH[key] = {"ok": True, "ts": time.strftime("%Y-%m-%d %H:%M"), "err": ""}


def health_fail(key, err):
    with _health_lock:
        prev = HEALTH.get(key, {})
        HEALTH[key] = {"ok": False, "ts": prev.get("ts", ""), "err": str(err)[:160], "since": prev.get("since") or time.strftime("%Y-%m-%d %H:%M")}


def tracked(key, fn, *a, **k):
    try:
        r = fn(*a, **k); health_ok(key); return r
    except Exception as e:
        health_fail(key, e); raise


def redact_log_line(line):
    """Access-log hygiene: no query strings (PINs, tunnelled bodies) and no bearer tokens in paths – an invite code in
    /join/<code> is a live credential until redeemed (v43, external review)."""
    line = re.sub(r"\?[^ \"]*", "?…", line)
    return re.sub(r"(/join/)[^ \"/?#]+", r"\1[redacted]", line)


def bind_address(app_pin, demo, env=None):
    """Where to listen. Without a PIN the app is unauthenticated, so it must not be reachable from the network by
    accident: loopback only (v43, external review). A PIN – or DEMO=1 – enables all interfaces; BIND overrides either way."""
    env = os.environ if env is None else env
    explicit = (env.get("BIND") or "").strip()
    if explicit: return explicit
    return "0.0.0.0" if (app_pin or demo) else "127.0.0.1"
