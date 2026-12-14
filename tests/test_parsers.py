#!/usr/bin/env python3
"""Offline regression tests for the fragile parts: recipe parsing, ingredient mapping, dedupe, payload slimming.
Run:  python3 tests/test_parsers.py   (no network, no server needed)"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
src = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read().split("HTML = (open")[0].replace("migrate_legacy_files()\n", "", 1)
g = {"__file__": os.path.join(ROOT, "app.py")}
exec(src, g)
fails = 0
def check(name, cond, info=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + (f"  ({info})" if info and not cond else ""))
    if not cond: fails += 1

# --- recipe extraction from frozen pages
for fx, lang_hint, min_ings, must in [("chefkoch_lasagne.html", "de", 10, "Lasagne"), ("bbc_fajitas.html", "en", 8, "fajitas")]:
    page = open(os.path.join(HERE, "fixtures", fx), encoding="utf-8").read()
    rec = g["extract_recipe"](page)
    check(f"{fx}: recipe found", bool(rec))
    if rec:
        check(f"{fx}: name contains {must}", must.lower() in rec["name"].lower(), rec["name"])
        check(f"{fx}: >= {min_ings} ingredient lines", len(rec["ingredients"]) >= min_ings, len(rec["ingredients"]))

# --- ingredient line parsing / mapping
P = g["parse_ingredient_line"]; M = g["map_ingredient"]; PR = g["PANTRY_RE"]
amt, unit, name = P("500 g Hackfleisch");            check("parse 500 g Hackfleisch", (amt, unit) == (0.5, "kg") and M(name) == "hack", (amt, unit, name, M(name)))
amt, unit, name = P("2 Zwiebeln");                   check("parse 2 Zwiebeln", (amt, unit) == (2.0, "Stk") and M(name) == "zwiebeln", (amt, unit, name))
amt, unit, name = P("2 Dosen Tomaten (400 g)");      check("parse 2 Dosen (400 g) -> 0.8 kg, count x weight", (amt, unit) == (0.8, "kg") and M(name) in ("tomaten", "passata"), (amt, unit, name))
amt, unit, name = P("1 red pepper");                 check("map red pepper -> paprika", M(name) == "paprika", (name, M(name)))
amt, unit, name = P("2 Knoblauchzehen");             check("Knoblauch is pantry, not mapped to Lauch", M(name) != "lauch" and bool(PR.search(name.lower())), (name, M(name)))
check("Tomatenmark not mapped to tomaten", M("Tomatenmark") != "tomaten", M("Tomatenmark"))
check("Salz/Pfeffer are pantry", bool(PR.search("salz")) and bool(PR.search("pfeffer")))

# --- duplicate detection
items = [{"id": 1, "name": "Paprika", "cat": "local"}, {"id": 2, "name": "Paprika rot", "cat": "local"}, {"id": 3, "name": "Tomaten", "cat": "local"},
         {"id": 4, "name": "Tomatenmark", "cat": "local"}, {"id": 5, "name": "Bananen", "cat": "local"}, {"id": 6, "name": "bananen", "cat": "local"}]
d = g["find_dupes"](items)
names = [sorted(x["name"].lower() for x in grp) for grp in d]
check("dupes: Paprika ≈ Paprika rot", ["paprika", "paprika rot"] in names, names)
check("dupes: Bananen ≈ bananen", ["bananen", "bananen"] in names, names)
check("dupes: Tomaten ≠ Tomatenmark", not any("tomatenmark" in n for n in names), names)

# --- slim payload
c = {"updated": "x", "results": {"1": {"query": "Milch", "offers": [{"store": "Lidl", "price": 1, "desc": "d" * 200, "url": "u", "volume": 1}] * 12, "byStore": {"Lidl": {}}}}}
sl = g["slim_cache"](c)
check("slim: max 8 offers", len(sl["results"]["1"]["offers"]) == 8)
check("slim: url/byStore removed, desc shortened", "url" not in sl["results"]["1"]["offers"][0] and "byStore" not in sl["results"]["1"] and len(sl["results"]["1"]["offers"][0]["desc"]) == 80)

# --- re-add suggestions logic (pure)
check("norm name", g["_norm_name"]("Bananen") == g["_norm_name"]("bananen"))
# --- opening hours (offers.hours_today, pure)
import time as _t
from offers import hours_today
_sun = _t.strptime("2026-11-22 10:00", "%Y-%m-%d %H:%M"); _sat = _t.strptime("2026-11-21 21:30", "%Y-%m-%d %H:%M"); _mon = _t.strptime("2026-11-23 10:00", "%Y-%m-%d %H:%M")
check("hours: Su,PH off -> closed Sunday", hours_today("Mo-Sa 07:00-22:00; Su,PH off", _sun)["text"] == "geschlossen")
check("hours: unlisted day -> closed", hours_today("Mo-Fr 08:00-20:00; Sa 08:00-18:00", _sun)["open"] is False)
check("hours: open Monday until 20:00", hours_today("Mo-Sa 08:00-20:00; PH off", _mon)["closes"] == "20:00")
check("hours: after closing -> not open", hours_today("Mo-Sa 07:00-20:00;PH,Su off", _sat)["open"] is False)
check("hours: 24/7 + garbage", hours_today("24/7", _sun)["open"] and hours_today("whenever", _sun) is None)
# --- German recipe units (meals.parse_ingredient_line)
from meals import parse_ingredient_line as _pil, PANTRY_RE as _PR, BadRequest as _BR, _safe_url
_u = lambda l: _pil(l)[:2]
check("unit: 1 Dose Tomaten (400 g) -> 0.4 kg", _pil("1 Dose Tomaten (400 g)") == (0.4, "kg", "Tomaten"))
check("unit: 2 Pck. Sahne (à 200 ml) -> 0.4 l", _pil("2 Pck. Sahne (à 200 ml)") == (0.4, "l", "Sahne"))
check("unit: 1 Pck. Vanillezucker -> pack", _u("1 Pck. Vanillezucker") == (None, "pack"))
check("unit: 2 EL Öl -> 30 ml vol", _u("2 EL Olivenöl") == (0.03, "vol"))
check("unit: 1 TL Salz -> 5 ml vol", _u("1 TL Salz") == (0.005, "vol"))
check("unit: 1 Bund Petersilie -> 1 Stk", _u("1 Bund Petersilie") == (1.0, "Stk"))
check("unit: 2 Zehen Knoblauch -> 2 Stk", _u("2 Zehen Knoblauch") == (2.0, "Stk"))
check("unit: 250 ml Sahne -> 0.25 l", _u("250 ml Sahne") == (0.25, "l"))
check("unit: 3 Eier -> 3 Stk", _u("3 Eier") == (3.0, "Stk"))
check("unit: Salz und Pfeffer -> no amount", _u("Salz und Pfeffer") == (None, None))
# --- pantry regex: staples yes, fresh items no
check("pantry: Olivenöl/Salz/Knoblauch/Tomatenmark", all(_PR.search(x) for x in ["olivenöl", "salz", "knoblauch", "tomatenmark", "brühe"]))
check("pantry: NOT Tomaten/Hackfleisch/Sahne/Paprika/Zwiebel", not any(_PR.search(x) for x in ["tomaten", "hackfleisch", "sahne", "paprika", "zwiebel"]))
check("pantry: 'öl' needs word boundary (Ölsardinen no)", not _PR.search("ölsardinen"))
# --- cold-start outliers + expiry (core.drop_outliers / offer_valid)
from core import drop_outliers, offer_valid
_toast = [{"price": 0.66, "to": "2099-01-01"}, {"price": 0.88, "to": "2099-01-01"}, {"price": 0.99, "to": "2099-01-01"}, {"price": 19.99, "to": "2099-01-01"}]
_toast = [{"price": 0.66, "refPrice": 1.32, "unit": "kg"}, {"price": 0.88, "refPrice": 1.76, "unit": "kg"}, {"price": 0.99, "refPrice": 1.98, "unit": "kg"}, {"price": 19.99, "refPrice": 19.99, "unit": "Stk"}]
_kaese = [{"price": 1.19, "refPrice": 11.9, "unit": "kg"}, {"price": 1.49, "refPrice": 9.9, "unit": "kg"}, {"price": 1.99, "refPrice": 9.95, "unit": "kg"}, {"price": 11.99, "refPrice": 11.99, "unit": "kg"}]
_eier = [{"price": 1.99, "refPrice": 0.2, "unit": "Stk"}, {"price": 2.49, "refPrice": 0.25, "unit": "Stk"}, {"price": 2.29, "refPrice": 0.23, "unit": "Stk"}, {"price": 24.99, "refPrice": 24.99, "unit": "Stk"}]
check("outlier: 19.99 per-piece toaster dropped among per-kg toast", [o["price"] for o in drop_outliers(_toast)] == [0.66, 0.88, 0.99])
check("outlier: 1 kg cheese block (same €/kg) survives next to 100 g slices", len(drop_outliers(_kaese)) == 4)
check("outlier: all-per-piece group still catches 24.99 among 2 € eggs", 24.99 not in [o["price"] for o in drop_outliers(_eier)])
check("outlier: two offers never filtered", len(drop_outliers(_toast[:2])) == 2)
check("expiry: yesterday invalid, today valid, undated valid", not offer_valid({"to": "2026-11-20"}, "2026-11-21") and offer_valid({"to": "2026-11-21"}, "2026-11-21") and offer_valid({"to": ""}, "2026-11-21"))
# --- SSRF guard
def _blocked(u):
    try: _safe_url(u); return False
    except _BR: return True
check("ssrf: loopback/private/link-local/CGNAT(100.64/10) blocked", all(_blocked(u) for u in ["http://127.0.0.1/", "http://10.0.0.1/", "http://169.254.169.254/", "http://100.100.1.5/", "http://localhost/", "http://[::1]/"]))
check("ssrf: non-http scheme and odd port blocked", _blocked("ftp://example.com/") and _blocked("http://example.com:9000/"))
# --- v42 security backlog: DNS-rebinding guard + decompression cap + session expiry
import gzip, importlib
meals = importlib.import_module("meals"); sessions = importlib.import_module("sessions")
def _pin_blocked(host):
    try: meals._pinned_ip(host); return False
    except _BR: return True
check("rebinding: the connection itself re-validates the resolved address", all(_pin_blocked(h) for h in ("localhost", "127.0.0.1", "100.100.1.5", "[::1]".strip("[]"))))
def _fetch_blocked(u):
    try: meals.fetch_recipe_page(u); return False       # _safe_url deliberately skipped – the pinned connection must refuse on its own
    except _BR: return True
    except Exception: return False
check("rebinding: fetch_recipe_page to a private address fails even without _safe_url", _fetch_blocked("http://127.0.0.1:1/x"))
bomb = gzip.compress(b"0" * 20_000_000)
def _capped():
    try: meals._inflate(bomb, "gzip"); return False
    except _BR: return True
check("gzip bomb (19 KB -> 20 MB) is capped", _capped())
check("normal gzip page still inflates", meals._inflate(gzip.compress(b"<html>ok</html>"), "gzip") == b"<html>ok</html>")
_sd, _si = sessions.SESSION_DAYS, sessions.SESSION_IDLE_DAYS
sessions.SESSION_DAYS, sessions.SESSION_IDLE_DAYS = 365, 90            # fixed policy – independent of the environment
_ago = lambda days: time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - days * 86400))   # stamps relative to now – never age out
check("session expiry: old 'created' expires (absolute)", sessions.expired({"created": _ago(366), "seen": _ago(1)}))
check("session expiry: idle phone expires (inactivity only)", sessions.expired({"created": _ago(100), "seen": _ago(91)}))
check("session expiry: active old session lives", not sessions.expired({"created": _ago(300), "seen": _ago(1)}))
check("session expiry: fresh session lives", not sessions.expired({"created": _ago(0), "seen": _ago(0)}))
check("session expiry: garbage stamps count as expired", sessions.expired({}))
sessions.SESSION_DAYS, sessions.SESSION_IDLE_DAYS = _sd, _si

# ---- v43 external review: fail-safe bind, log redaction, installer PIN rule
from core import bind_address as _ba, redact_log_line as _rl
check("no PIN, no demo -> loopback only", _ba("", False, {}) == "127.0.0.1")
check("PIN -> all interfaces", _ba("1234", False, {}) == "0.0.0.0")
check("demo -> all interfaces", _ba("", True, {}) == "0.0.0.0")
check("BIND overrides (explicit opt-in)", _ba("", False, {"BIND": "0.0.0.0"}) == "0.0.0.0" and _ba("1234", False, {"BIND": "127.0.0.1"}) == "127.0.0.1")
check("BIND blank is ignored", _ba("", False, {"BIND": "  "}) == "127.0.0.1")
check("join code redacted", _rl('"GET /join/AbC-123_x HTTP/1.1" 200 -') == '"GET /join/[redacted] HTTP/1.1" 200 -')
check("join code + query redacted", "AbC" not in _rl('"GET /join/AbC?pin=1 HTTP/1.1" 302 -'))
check("query stripped, path kept", _rl('"POST /api/login?pin=9999 HTTP/1.1" 200 -') == '"POST /api/login?… HTTP/1.1" 200 -')
check("plain path untouched", _rl('"GET /api/items HTTP/1.1" 200 -') == '"GET /api/items HTTP/1.1" 200 -')
_appsrc = open(os.path.join(ROOT, "app.py"), encoding="utf-8").read()
check("both PIN logins compare UTF-8 bytes (compare_digest rejects non-ASCII str)",
      _appsrc.count('hmac.compare_digest(pin.encode("utf-8"), APP_PIN.encode("utf-8"))') == 2 and "compare_digest(pin, APP_PIN)" not in _appsrc)
if os.name == "posix":
    import core as _core, tempfile as _tf
    _tp = os.path.join(_tf.mkdtemp(), "u.json"); _core.write_json(_tp, {"a": 1})
    check("umask effective at import: write_json creates owner-only files", (os.stat(_tp).st_mode & 0o077) == 0, oct(os.stat(_tp).st_mode))
import subprocess as _sp, re as _re
_inst = open(os.path.join(ROOT, "linux", "install.sh"), encoding="utf-8").read()
_case = _re.search(r"while :; do\n(.*?)\n  done", _inst, _re.S)
check("installer: PIN loop present", bool(_case))
if _case:
    _loop = _case.group(1).replace('read -rp "Family PIN or passphrase (4-32 characters, no spaces): " PIN', 'read -r PIN || exit 3')
    def _pin_ok(v):
        r = _sp.run(["bash", "-c", "while :; do\n" + _loop + "\ndone; echo OK"], input=v + "\n", capture_output=True, text=True)
        return r.returncode == 0 and r.stdout.strip().endswith("OK")
    check("installer rejects empty PIN", not _pin_ok(""))
    check("installer rejects 3 chars", not _pin_ok("123"))
    check("installer rejects spaces", not _pin_ok("my pin 1"))
    check("installer rejects 33 chars", not _pin_ok("x" * 33))
    check("installer accepts 4 digits", _pin_ok("1234"))
    check("installer accepts 32-char passphrase", _pin_ok("Korrekt-Pferd-Batterie-Heftklamm"))
    check("installer loops after a bad value", _sp.run(["bash", "-c", "while :; do\n" + _loop + "\ndone; echo OK"], input="12\n123456\n", capture_output=True, text=True).stdout.strip().endswith("OK"))

print("\n" + ("ALL GOOD" if not fails else f"{fails} FAILED"))
sys.exit(1 if fails else 0)
