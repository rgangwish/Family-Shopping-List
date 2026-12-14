#!/usr/bin/env python3
"""End-to-end regression suite.

Starts a *copy* of the app in a temporary folder (your real profiles are never touched), with background
network jobs disabled, and checks the HTTP API, the security model (door PIN, families, member PINs, throttling,
backup scoping) and – if Playwright is installed – clicks through every tab in a phone-sized headless browser.

    python3 tests/test_e2e.py            # API + UI (UI skipped when playwright is missing)
    python3 tests/test_e2e.py --no-ui    # API only (fast, ~10 s)
    python3 tests/test_e2e.py --require-ui   # CI: fail instead of skipping when the browser is missing (or SL_REQUIRE_UI=1)
    python3 tests/test_e2e.py --keep     # keep the temp folder for inspection

Exit code 0 = all good, 1 = failures.
"""
import gzip, io, json, os, shutil, socket, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PIN = "4242"
FAILS, PASSES, SKIPS = [], [], []


def check(name, cond, info=""):
    (PASSES if cond else FAILS).append(name)
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{info}]" if info and not cond else ""))
    return cond


def skip(name, why):
    SKIPS.append(name); print(f"  skip {name} ({why})")


# ---------------------------------------------------------------- sandbox copy + server
def make_sandbox():
    tmp = tempfile.mkdtemp(prefix="sl-test-")
    app = os.path.join(tmp, "app")
    os.makedirs(app)
    for fn in os.listdir(ROOT):
        src = os.path.join(ROOT, fn)
        if fn.endswith(".py") and "_backup" not in fn:
            shutil.copy(src, app)
        elif fn in ("index.html", "README.md", "plz.csv", "mg_categories.json", "manifest.webmanifest"):
            shutil.copy(src, app)
        elif fn in ("static", "vendor", "catalog", "data"):
            shutil.copytree(src, os.path.join(app, fn), ignore=shutil.ignore_patterns("__pycache__"))
    # fresh, minimal household data (never the real profiles)
    os.makedirs(os.path.join(app, "profiles", "home"))
    if not os.path.isdir(os.path.join(app, "catalog")):      # clean checkout / CI: synthesize a small weekly catalog from the fixture
        fx0 = os.path.join(ROOT, "tests", "fixtures", "offers_cache.json")
        if os.path.exists(fx0):
            c0 = json.load(open(fx0, encoding="utf-8"))
            today0 = time.strftime("%Y-%m-%d"); nxt0 = time.strftime("%Y-%m-%d", time.localtime(time.time() + 6 * 86400))
            cats = ["Milch", "Käse", "Butter", "Brot", "Obst", "Gemüse", "Getränke", "Süßes"]
            offs, n = [], 0
            for res in c0["results"].values():
                for o in res.get("offers", []):
                    n += 1
                    offs.append({**o, "id": 90000000 + n, "ind": n, "cat": cats[n % len(cats)], "catId": 100 + n % len(cats),
                                 "from": today0, "to": nxt0, "img": False, "zip": "54534"})
            for i, (store, prod) in enumerate((("Lidl", "Äpfel Elstar"), ("ALDI SÜD", "Coca-Cola"), ("PENNY", "Schokolade Vollmilch"), ("REWE", "Zahnpasta"),
                                               ("Kaufland", "Bananen"), ("Lidl", "Mineralwasser"), ("EDEKA", "Toilettenpapier"), ("Netto Marken-Discount", "Brot Bauernkruste"))):
                offs.append({"id": 91000000 + i, "ind": 5000 + i, "store": store, "product": prod, "brand": "", "desc": prod, "price": 0.99 + i, "oldPrice": 1.49 + i,
                             "refPrice": 0.99 + i, "unit": "kg", "volume": 1.0, "pack": "1 kg", "cat": prod.split()[0], "catId": None, "from": today0, "to": nxt0,
                             "loyalty": False, "img": False, "zip": "54534"})
            os.makedirs(os.path.join(app, "catalog"))
            json.dump({"zip": "54534", "ts": time.time(), "partial": False, "updated": time.strftime("%Y-%m-%d %H:%M"), "offers": offs},
                      open(os.path.join(app, "catalog", "54534.json"), "w"), ensure_ascii=False)
    json.dump([{"id": "home", "name": "Zuhause", "emoji": "🏠"}], open(os.path.join(app, "profiles.json"), "w"))
    json.dump({"zips": "54534", "home_zips": "54534", "radius": 0}, open(os.path.join(app, "profiles", "home", "settings.json"), "w"))
    json.dump([{"id": 1, "name": "Milch", "cat": "local", "checked": True, "qty": "", "size": ""},
               {"id": 2, "name": "Butter", "cat": "local", "checked": True, "qty": "", "size": ""},
               {"id": 3, "name": "Zahnpasta", "cat": "local", "checked": False, "qty": "", "size": ""}],
              open(os.path.join(app, "profiles", "home", "items.json"), "w"))
    # offer cache fixture (Milch/Butter at several stores) so Plan/List have something to work with offline;
    # validity dates are shifted to "this week" so expiry never silently disables the Plan tests
    fx = os.path.join(ROOT, "tests", "fixtures", "offers_cache.json")
    if os.path.exists(fx):
        c = json.load(open(fx, encoding="utf-8"))
        today = time.strftime("%Y-%m-%d"); nxt = time.strftime("%Y-%m-%d", time.localtime(time.time() + 6 * 86400))
        for res in c["results"].values():
            for o in res.get("offers", []) + list(res.get("byStore", {}).values()):
                o["from"], o["to"] = today, nxt
        c["updated"] = time.strftime("%Y-%m-%d %H:%M"); c["updated_ts"] = time.time()
        json.dump(c, open(os.path.join(app, "profiles", "home", "offers_cache.json"), "w"), ensure_ascii=False)
    return tmp, app


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def start_server(app, port):
    env = dict(os.environ, APP_PIN=PIN, PORT=str(port), SL_NO_BACKGROUND="1", SL_SOCKET_TIMEOUT="3", SL_MAX_WORKERS="8", SL_ADMIT_TIMEOUT="1", PYTHONUNBUFFERED="1")
    log = open(os.path.join(app, "server.out"), "w")
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=app, env=env, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close(); return proc
        except OSError:
            if proc.poll() is not None: raise RuntimeError("server died: " + open(os.path.join(app, "server.out")).read()[-2000:])
            time.sleep(0.1)
    raise RuntimeError("server did not start")


# ---------------------------------------------------------------- tiny HTTP client
class Client:
    def __init__(self, base): self.base = base; self.session = ""; self.tokens = {}; self.profile = "home"

    def raw(self, path, headers=None, gz=False, body=None):
        h = {"X-Requested-With": "shopping-list", "X-Profile": self.profile, "X-Session": self.session}
        if body is not None: h["Content-Type"] = "application/json"
        if self.tokens:
            h["X-Tokens"] = ",".join(f"{k}:{v}" for k, v in self.tokens.items()); h["X-Profile-Token"] = self.tokens.get(self.profile, "")
        if gz: h["Accept-Encoding"] = "gzip"
        h.update(headers or {})
        try:
            data = json.dumps(body).encode() if body is not None else None
            r = urllib.request.urlopen(urllib.request.Request(self.base + path, headers=h, data=data, method="POST" if data is not None else "GET"), timeout=30)
            return r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def get(self, path, body=None, **kw):
        st, hd, b = self.raw(path, body=body, **kw)
        if hd.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
        try: return st, json.loads(b)
        except ValueError: return st, b

    def post(self, path, body, **kw):   # real POST with a JSON body (the GET ?data= tunnel was removed in v41)
        return self.get(path, body=body, **kw)

    def login(self, pin=PIN, **kw):
        st, d = self.post("/api/login", {"pin": pin}, **kw)
        if st == 200: self.session = d["token"]
        return st, d


# ---------------------------------------------------------------- API tests
def api_tests(base, app):
    c = Client(base)
    print("\n[auth]")
    check("app served without login (PIN overlay)", c.get("/")[0] == 200)
    check("api blocked without login", c.get("/api/boot")[0] == 401)
    check("wrong PIN -> 401", c.login("0000")[0] == 401)
    check("right PIN -> token", c.login()[0] == 200 and bool(c.session))
    check("setup page public", c.get("/setup")[0] == 200 and b"<svg" in c.raw("/setup")[2])
    check("setup page english", b"Add to Home Screen" in c.raw("/setup?lang=en")[2])
    st, hd, b = c.raw("/", gz=True)
    check("gzip on html", hd.get("Content-Encoding") == "gzip")
    check("security headers", "Content-Security-Policy" in hd and "Permissions-Policy" in hd and hd.get("X-Content-Type-Options") == "nosniff")
    check("static traversal blocked", c.get("/static/../app.py")[0] in (400, 404) and c.get("/static/..%2fapp.py")[0] in (400, 404))
    check("unknown api -> 404", c.get("/api/nope")[0] == 404)

    print("\n[items]")
    st, boot = c.get("/api/boot")
    check("boot ok", st == 200 and boot["meta"]["profile"] == "home" and len(boot["items"]) == 3, str(st))
    check("boot has profiles/offers/meta", all(k in boot for k in ("profiles", "offers", "meta", "history")))
    st, items = c.post("/api/items", {"name": "Testartikel", "cat": "local", "qty": "2", "size": ""})
    check("add item", st == 200 and any(i["name"] == "Testartikel" for i in items), str(st))
    nid = next(i["id"] for i in items if i["name"] == "Testartikel")
    st, items = c.post(f"/api/items/{nid}", {"checked": False})
    check("update item", st == 200 and not next(i for i in items if i["id"] == nid)["checked"])
    st, items = c.post(f"/api/items/{nid}", {"_delete": True})
    check("delete item", st == 200 and not any(i["id"] == nid for i in items))
    check("item name required", c.post("/api/items", {"name": ""})[0] == 400)
    check("GET ?data= tunnel is gone -> 405 (SEC-03/22)", c.get("/api/items?data=%7B%7D")[0] == 405)
    check("login via GET refused (PIN never in a URL)", c.get("/api/login?data=%7B%22pin%22%3A%22" + PIN + "%22%7D")[0] == 405)
    check("oversized request rejected", c.post("/api/items", {"name": "x" * 300000})[0] == 400)
    check("missing X-Requested-With rejected", c.post("/api/items", {"name": "x"}, headers={"X-Requested-With": ""})[0] == 400)

    print("\n[catalog / deals]")
    st, r = c.get("/api/catalog?limit=20")
    check("catalog answers", st == 200 and r["total"] > 0 and len(r["results"]) <= 20, str(st))
    check("catalog stores + groups", len(r["stores"]) >= 3 and len(r["groups"]) >= 3)
    store = r["stores"][0][0]
    st, r2 = c.get("/api/catalog?store=" + urllib.parse.quote(store))
    check("store filter", st == 200 and all(o["store"] == store for o in r2["results"]) and r2["total"] <= r["total"])
    grp = r["groups"][0][0]
    st, r3 = c.get("/api/catalog?grp=" + grp)
    check("group filter", all(o["grp"] == grp for o in r3["results"]))
    st, r4 = c.get("/api/catalog?q=milch")
    check("text search", st == 200 and all("milch" in (o["product"] + o["brand"] + o["desc"] + o["cat"]).lower() for o in r4["results"]))
    t = time.time(); c.get("/api/catalog?q=butter&sort=price"); ms = (time.time() - t) * 1000
    check("catalog query fast (cached)", ms < 150, f"{ms:.0f} ms")
    st, r5 = c.get("/api/catalog?sort=price&limit=50")
    prices = [o["price"] for o in r5["results"]]
    check("sort by price", prices == sorted(prices))
    check("limit capped", len(c.get("/api/catalog?limit=999")[1]["results"]) <= 120)

    print("\n[families & PINs]")
    names = lambda lst: [(p["id"], p["primary"], p["manage"], p["locked"]) for p in lst]
    st, prs = c.get("/api/profiles")
    check("one primary family", names(prs) == [("home", True, True, False)], str(names(prs)))
    st, r = c.post("/api/profiles", {"create": "Oma", "zips": "65187", "emoji": "👵"})
    check("create second family", st == 200 and r["id"] == "oma", str(r))
    st, r = c.post("/api/profiles", {"setpin": "home", "pin": "1111"})
    check("set family PIN", st == 200 and bool(r.get("token")))
    tok_home = r["token"]
    st, r = c.post("/api/profiles", {"setpin": "oma", "pin": "1111"}, )
    c.profile = "oma"; st, r = c.post("/api/profiles", {"setpin": "oma", "pin": "1111"})
    check("duplicate family PIN refused", st == 400 and "another family" in r.get("error", ""), str(r))
    c.profile = "home"
    c2 = Client(base); c2.login(); c2.profile = "oma"
    check("locked family invisible without token", [p["id"] for p in c2.get("/api/profiles")[1]] == ["oma"])
    c2.profile = "home"; st, r = c2.get("/api/boot")
    check("locked family -> 423 family", st == 423 and r.get("why") == "family" and r.get("family") == "home", str(r))
    check("join wrong PIN -> 401", c2.post("/api/profiles", {"join": 1, "pin": "9999"})[0] == 401)
    st, r = c2.post("/api/profiles", {"join": 1, "pin": "1111"})
    check("join by family PIN", st == 200 and r.get("family") == "home" and r["token"] == tok_home)
    c2.tokens["home"] = r["token"]
    check("family visible after join", "home" in [p["id"] for p in c2.get("/api/profiles")[1]])
    check("boot works after join", c2.get("/api/boot")[0] == 200)
    hashes = [p.get("pin_hash", "") for p in json.load(open(os.path.join(app, "profiles.json")))]
    check("PIN stored as pbkdf2", any(h.startswith("pbkdf2$") for h in hashes) and "1111" not in json.dumps(hashes))
    st, r = c2.post("/api/profiles", {"create": "Lena", "family": "home"})
    check("primary adds member", st == 200 and r["id"] == "lena", str(r))
    check("member inherits settings", os.path.exists(os.path.join(app, "profiles", "lena", "settings.json")))
    c2.profile = "oma"; st, r = c2.post("/api/profiles", {"create": "Hacker", "family": "home"})
    check("non-primary cannot add member", st == 400, str(r))
    st, r = c2.post("/api/profiles", {"rename": "home", "name": "pwned"})
    check("other family cannot rename primary", st == 400)
    st, r = c2.post("/api/profiles", {"delete": "lena"})
    check("other family cannot delete member", st == 400)
    c2.profile = "lena"; check("member boot (family token only)", c2.get("/api/boot")[0] == 200)
    st, r = c2.post("/api/profiles", {"setpin": "lena", "pin": "2222"})
    check("member sets own PIN", st == 200 and bool(r.get("token")))
    c3 = Client(base); c3.login(); c3.tokens["home"] = tok_home; c3.profile = "lena"
    st, r = c3.get("/api/boot")
    check("member PIN required -> 423 member", st == 423 and r.get("why") == "member", str(r))
    st, r = c3.post("/api/profiles", {"unlock": "lena", "pin": "2222"})
    check("member unlock", st == 200 and r.get("token")); c3.tokens["lena"] = r.get("token", "")
    check("member boot after unlock", c3.get("/api/boot")[0] == 200)
    c2.profile = "home"; c2.tokens["home"] = tok_home
    st, r = c2.post("/api/profiles", {"rename": "lena", "name": "Lena M."})
    check("primary renames member", st == 200 and any(p["name"] == "Lena M." for p in r["profiles"]))
    st, r = c2.post("/api/profiles", {"setpin": "lena", "pin": ""})
    check("primary resets member PIN", st == 200 and not next(p for p in r["profiles"] if p["id"] == "lena")["locked"])

    print("\n[v41 security regressions]")
    st, r = c2.post("/api/profiles", {"setpin": "lena", "pin": "3333"}); check("re-lock member for POST test", st == 200)
    c7 = Client(base); c7.login(); c7.tokens["home"] = tok_home; c7.profile = "lena"       # family token, but not Lena's PIN
    st, r = c7.post("/api/items", {"name": "Einbruch"})
    check("SEC-01: POST to locked member profile -> 423", st == 423 and r.get("why") == "member", str(r))
    c7.profile = "home"; names = [i["name"] for i in c7.get("/api/items")[1]]; c7.profile = "lena"
    st, r = c7.post("/api/profiles", {"unlock": "lena", "pin": "3333"}); c7.tokens["lena"] = r.get("token", "")
    check("POST allowed after member unlock", c7.post("/api/items", {"name": "Kekse"})[0] == 200)
    check("locked POST wrote nothing", not any(i["name"] == "Einbruch" for i in c7.get("/api/items")[1]))
    c2.post("/api/profiles", {"setpin": "lena", "pin": ""})
    c8 = Client(base); c8.login(); tok8 = c8.session; c8.tokens["home"] = tok_home
    st8, r8 = c8.get("/api/boot"); check("token works before logout", st8 == 200, f"{st8} {r8}")
    st, hd, b = c8.raw("/api/logout", body={})
    check("SEC-04: logout answers 200 + expires cookie", st == 200 and "Max-Age=0" in (hd.get("Set-Cookie") or ""), str(hd.get("Set-Cookie")))
    c8.session = tok8; check("SEC-04: revoked token is dead", c8.get("/api/boot")[0] == 401)
    import threading
    cc = Client(base); cc.login(); cc.tokens["home"] = tok_home; cc.profile = "home"
    before = len(cc.get("/api/items")[1]); errs = []
    def adder(i):
        try:
            st, r = cc.post("/api/items", {"name": f"Parallel {i}"})
            if st != 200: errs.append(st)
        except Exception as e: errs.append(str(e))
    ts = [threading.Thread(target=adder, args=(i,)) for i in range(16)]
    [t.start() for t in ts]; [t.join() for t in ts]
    after = cc.get("/api/items")[1]
    check("CODE-01: 16 parallel adds, none lost", not errs and len(after) == before + 16, f"{errs} {len(after) - before}")
    check("CODE-01: ids unique", len({i["id"] for i in after}) == len(after))
    for i in after:
        if str(i["name"]).startswith("Parallel "): cc.post("/api/items/" + str(i["id"]), {"delete": True})

    st, hd, b = Client(base).raw("/login?pin=" + PIN)
    check("SEC-03A: GET /login?pin= does not log in", st == 200 and "sl_session" not in (hd.get("Set-Cookie") or "") and b"method=post" in b, str(st))
    req2 = urllib.request.Request(base + "/login", data=("pin=" + PIN).encode(), method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"})
    try: urllib.request.urlopen(req2, timeout=30); st = 200
    except urllib.error.HTTPError as e: st = e.code
    check("POST /login form still works (303)", st in (200, 303), str(st))
    cx = Client(base); cx.login(); cx.tokens["home"] = tok_home; cx.profile = "nope-" + str(int(time.time()))
    st, r = cx.get("/api/boot")
    check("SEC-15: unknown profile id -> 404, not the first profile", st == 404 and r.get("error") == "unknown profile", str(r))
    check("SEC-15: POST with unknown profile -> 404", cx.post("/api/items", {"name": "ghost"})[0] == 404)
    check("SEC-15: /api/profiles still answers (app can recover)", cx.get("/api/profiles")[0] == 200)
    cy = Client(base); cy.login(); toky = cy.session; cy.tokens["home"] = tok_home
    cz = Client(base); cz.login(); tokz = cz.session          # second session of the 'same' device, sent as cookie
    st, hd, b = cy.raw("/api/logout", body={}, headers={"Cookie": "sl_session=" + tokz})
    cy.session = toky; cz.session = tokz
    check("SEC-04A: logout revokes header AND cookie session", st == 200 and cy.get("/api/boot")[0] == 401 and cz.get("/api/boot")[0] == 401)
    cw = Client(base); cw.login(); tokw = cw.session; cw.tokens["home"] = tok_home
    st, dv = cw.get("/api/devices", headers={"X-Session": "bogus.bogus", "Cookie": "sl_session=" + tokw})
    check("SEC-23: invalid header + valid cookie -> cookie session is 'current'", st == 200 and any(x["current"] and x["id"] == tokw.split(".")[0] for x in dv["devices"]), str(st))
    st, hd, b = Client(base).raw("/static/manifest.webmanifest")
    check("SEC-24: manifest is no-store", "no-store" in (hd.get("Cache-Control") or ""), str(hd.get("Cache-Control")))

    print("\n[backup scoping]")
    c4 = Client(base); c4.login(); c4.profile = "oma"          # device that only knows Oma's family
    st, hd, b = c4.raw("/api/backup")
    z = zipfile.ZipFile(io.BytesIO(b)); nm = z.namelist(); pj = json.loads(z.read("profiles.json"))
    check("backup excludes locked family", not any("/home/" in n or "/lena/" in n for n in nm) and [p["id"] for p in pj] == ["oma"], str(nm))
    check("backup strips pin hashes", not any("pin_hash" in p for p in pj))
    st, hd, b = c2.raw("/api/backup")
    check("backup includes unlocked family", any("/home/" in n for n in zipfile.ZipFile(io.BytesIO(b)).namelist()))

    print("\n[delete family]")
    st, r = c2.post("/api/profiles", {"delete": "home"})
    check("primary deletes own family incl. members", st == 200 and [p["id"] for p in r["profiles"]] == ["oma"]
          and not os.path.exists(os.path.join(app, "profiles", "lena")), str(r))
    c4.profile = "oma"; st, r = c4.post("/api/profiles", {"delete": "oma"})
    check("last profile cannot be deleted", st == 400)
    check("SEC-15: deleted profile id -> 404 (no silent fallback)", c.get("/api/boot")[0] == 404)
    c.profile = "oma"; c.tokens["oma"] = c4.tokens.get("oma", "")   # the only profile left; Oma's family PIN is known to c4
    c.tokens.update(c4.tokens)
    check("boot on remaining profile", c.get("/api/boot")[0] == 200, str(c.get("/api/boot")))

    print("\n[brute force protection]")
    c5 = Client(base)
    codes = [c5.login("0001")[0] for _ in range(6)]
    check("6th wrong PIN -> 429", codes[:5] == [401] * 5 and codes[5] == 429, str(codes))
    st, hd, b = c5.raw("/api/login", body={"pin": PIN})
    check("locked out even with right PIN + Retry-After", st == 429 and hd.get("Retry-After"))
    st, hd, b = c5.raw("/api/login", body={"pin": PIN}, headers={"X-Forwarded-For": "100.64.0.9"})
    check("other client (XFF) not affected", st == 200)

    print("\n[red-team regressions]")
    codes = []
    for i in range(7):   # rotating the *first* X-Forwarded-For hop must not reset the bucket (only the proxy-appended last hop counts)
        codes.append(Client(base).post("/api/login", {"pin": "0002"}, headers={"X-Forwarded-For": f"10.9.9.{i}, 100.64.0.77"})[0])
    check("XFF first-hop rotation still throttled", 429 in codes, str(codes))
    c6 = Client(base); c6.session = c.session
    st, r = c6.post("/api/profiles", {"unlock": "does-not-exist", "pin": "1"}, headers={"X-Forwarded-For": "100.64.0.78"})
    check("unknown profile answers like wrong PIN", st == 401 and r.get("error") == "wrong PIN", str(r))
    check("markup in emoji rejected", c.post("/api/profiles", {"create": "Emo", "emoji": "<b>"})[0] == 400)
    check("markup emoji rejected on rename", c.post("/api/profiles", {"rename": "oma", "emoji": "<i>"})[0] == 400)
    rs = [c.post("/api/catalog/refresh", {"force": True})[1].get("ok") for _ in range(3)]
    check("forced catalog refresh has a cooldown", rs.count(True) <= 1, str(rs))
    deep = "[" * 3000 + "]" * 3000
    req = urllib.request.Request(base + "/api/items", data=deep.encode(), method="POST", headers={"X-Requested-With": "shopping-list", "X-Session": c.session, "X-Profile": c.profile, "X-Tokens": ",".join(f"{k}:{v}" for k, v in c.tokens.items()), "Content-Type": "application/json"})
    try: st = urllib.request.urlopen(req, timeout=30).status
    except urllib.error.HTTPError as e: st = e.code
    check("deeply nested JSON -> 400 not 500", st == 400, str(st))
    s = socket.create_connection(("127.0.0.1", int(base.rsplit(":", 1)[1])))   # authenticated half-open POST (server waits for the body)
    s.sendall(f"POST /api/items HTTP/1.1\r\nHost: x\r\nX-Requested-With: shopping-list\r\nX-Session: {c.session}\r\nContent-Length: 50\r\n\r\n".encode())
    t0 = time.time(); s.settimeout(20)
    try: got = s.recv(10)
    except socket.timeout: got = b"STILL OPEN"
    except Exception: got = b""
    check("half-open request dropped by idle timeout", got != b"STILL OPEN" and 2 < time.time() - t0 < 15, f"{got[:12]} after {time.time()-t0:.0f}s"); s.close()

    print("\n[recipe builder]")
    def post_json(path, body):
        h = {"X-Requested-With": "shopping-list", "X-Session": c.session, "X-Profile": c.profile, "Content-Type": "application/json"}
        if c.tokens: h["X-Tokens"] = ",".join(f"{k}:{v}" for k, v in c.tokens.items()); h["X-Profile-Token"] = c.tokens.get(c.profile, "")
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + path, data=json.dumps(body).encode(), headers=h, method="POST"), timeout=30)
            return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            try: return e.code, json.loads(e.read())
            except ValueError: return e.code, {}
    tiny = "data:image/jpeg;base64," + "A" * 400
    st, d = post_json("/api/recipes/custom", {"title": "Omas Linsensuppe", "portions": 6, "time": 45, "tags": "schnell, vegetarisch",
                                              "ingredients": ["500 g Linsen", "2 Zwiebeln", "4 Kartoffeln", "Salz, Pfeffer"], "steps": "Alles kochen.", "photo": tiny})
    rid = d.get("id", "")
    check("create own recipe", st == 200 and rid.startswith("m_") and d.get("n_pantry") == 1 and d.get("n_mapped", 0) >= 2, (st, d))
    st, r = c.post("/api/recipes", {})
    mine = next((x for x in r.get("recipes", []) if x["id"] == rid), None)
    check("own recipe listed with photo/tags/portions/lines", mine and mine["manual"] and mine["photo"] == tiny and mine["tags"] == ["schnell", "vegetarisch"]
          and mine["portions"] == 6 and len(mine["lines"]) == 4 and mine["de"] == "Omas Linsensuppe", mine and {k: mine[k] for k in ("manual", "tags", "portions")})
    check("amounts scaled to 4 portions", mine and any(abs(a - round(0.5 * 4 / 6, 3)) < 0.01 for k, a in [(i["key"] if "key" in i else "", i["amount"]) for i in mine["ings"]]) , mine and [(i.get("query"), i["amount"]) for i in mine["ings"]])
    st, d = post_json("/api/recipes/custom", {"id": rid, "title": "Omas Linsensuppe (neu)", "portions": 4, "time": 40, "ingredients": ["400 g Linsen", "1 Zwiebel"], "steps": "Kürzer."})
    st2, r = c.post("/api/recipes", {}); mine2 = next((x for x in r.get("recipes", []) if x["id"] == rid), None)
    check("edit own recipe in place (same id, new title, photo cleared)", st == 200 and d.get("id") == rid and mine2 and mine2["de"].endswith("(neu)") and mine2["photo"] == "" and len(mine2["lines"]) == 2, (st, mine2 and mine2["de"]))
    check("builder validation: no title", post_json("/api/recipes/custom", {"title": "", "ingredients": ["1 Ei"]})[0] == 400)
    check("builder validation: no ingredients", post_json("/api/recipes/custom", {"title": "Leer", "ingredients": []})[0] == 400)
    check("builder validation: photo must be data: image", post_json("/api/recipes/custom", {"title": "X", "ingredients": ["1 Ei"], "photo": "https://evil/x.jpg"})[0] == 400)
    check("builder validation: oversized photo", post_json("/api/recipes/custom", {"title": "X", "ingredients": ["1 Ei"], "photo": "data:image/jpeg;base64," + "A" * 210000})[0] in (400, 413))
    check("builder: cannot hijack an imported/foreign id", post_json("/api/recipes/custom", {"id": "u_doesnotexist", "title": "X", "ingredients": ["1 Ei"]})[0] == 400)
    check("builder: title is escaped-safe (stored verbatim)", post_json("/api/recipes/custom", {"title": "<b>x</b>", "ingredients": ["1 Ei"]})[1].get("name") == "<b>x</b>")
    st, d = c.post("/api/recipes/custom_delete", {"id": rid}); check("delete own recipe", st == 200)

    print("\n[own shops]")
    check("no suggestions for a postcode outside the bundled area", c.get("/api/shops")[1]["suggestions"] == [])
    c.post("/api/settings", {"home_zips": "54534"})           # suggestions are tied to the home postcode prefix
    st, d = c.get("/api/shops")
    check("shops list empty + suggestions offered", st == 200 and d.get("shops") == [] and len(d.get("suggestions", [])) >= 5 and "schuhe" in d.get("cats", []), (st, d.get("cats")))
    st, d = post_json("/api/shops", {"action": "add", "shop": {"name": "  Siemes   Schuhcenter ", "cat": "schuhe", "town": "Wittlich", "address": "Friedrichstraße 55, 54516 Wittlich", "hours": "Mo-Fr 09:00-19:00; Sa 09:00-18:00", "url": "schuhcenter.de", "note": "<x>"}})
    sid = (d.get("result") or {}).get("id", "")
    check("add shop (name squeezed, url https-prefixed)", st == 200 and sid.startswith("s_") and d["result"]["name"] == "Siemes Schuhcenter" and d["result"]["url"] == "https://schuhcenter.de", (st, d))
    st, d = c.get("/api/shops"); x = next((s for s in d["shops"] if s["id"] == sid), None)
    check("shop listed with today's hours parsed + no suggestions once a shop exists", x and x["today"] and ("–" in x["today"]["text"] or x["today"]["text"] == "geschlossen") and d["suggestions"] == [], x and x.get("today"))
    st, d = post_json("/api/shops", {"action": "update", "id": sid, "shop": {"hours": "Tu,Th,Fr 10:00-12:30,14:30-18:00; We 10:00-12:30", "cat": "bogus"}})
    check("update shop keeps name, split hours accepted, unknown cat -> sonstiges", st == 200 and d["result"]["name"] == "Siemes Schuhcenter" and d["result"]["cat"] == "sonstiges" and "14:30" in d["result"]["hours"], (st, d))
    check("shop validation: empty name", post_json("/api/shops", {"action": "add", "shop": {"name": "x"}})[0] == 400)
    check("shop validation: bad action", post_json("/api/shops", {"action": "nope"})[0] == 400)
    check("shop validation: unknown id", post_json("/api/shops", {"action": "delete", "id": "s_nope"})[0] == 400)
    st, d = post_json("/api/shops", {"action": "delete", "id": sid}); check("delete shop", st == 200 and all(s["id"] != sid for s in c.get("/api/shops")[1]["shops"]))
    st, d = post_json("/api/shops", {"action": "suggest"}); n = len(d.get("result") or [])
    check("suggestions added in one go", st == 200 and n >= 5, (st, n))
    for s in c.get("/api/shops")[1]["shops"]: post_json("/api/shops", {"action": "delete", "id": s["id"]})
    check("shops cleaned up", c.get("/api/shops")[1]["shops"] == [])

    print("\n[home postcode]")
    st, m = c.get("/api/meta"); check("home_zips set + not travelling", m["home_zips"] == "54534" and m["zips"].startswith("54534") and m["fuel"]["travel"] is False, m.get("fuel", {}).get("travel"))
    c.post("/api/settings", {"zips": "80331"}); m = c.get("/api/meta")[1]
    check("other postcode = travel mode", m["fuel"]["travel"] is True and m["home_zips"] == "54534")
    c.post("/api/settings", {"zips": "54534"}); check("back home", c.get("/api/meta")[1]["fuel"]["travel"] is False)
    check("home_zips validated", c.post("/api/settings", {"home_zips": "abc"})[0] == 400)
    check("expert branch slug validated", c.post("/api/settings", {"expert_branch": "../x"})[0] == 400 and c.post("/api/settings", {"expert_branch": "wittlich"})[0] == 200 and c.get("/api/meta")[1]["expertBranch"] == "wittlich")
    c.post("/api/settings", {"expert_branch": ""})

    print("\n[deal marks]")
    st, cat0 = c.get("/api/catalog?limit=5")
    if st == 200 and cat0.get("results"):
        ids = [str(o["id"]) for o in cat0["results"]]; last = ids[-1]
        st, d = post_json("/api/deals/mark", {"id": last, "action": "pin"})
        st2, cat = c.get("/api/catalog?limit=5")
        check("pin moves ad to the top + flagged", st == 200 and last in d["marks"]["pinned"] and str(cat["results"][0]["id"]) == last and cat["results"][0].get("pinned") is True, (st, [str(o["id"]) for o in cat["results"]]))
        post_json("/api/deals/mark", {"id": last, "action": "hide"}); cat = c.get("/api/catalog?limit=5")[1]
        check("hide removes ad from results + from pins", last not in [str(o["id"]) for o in cat["results"]] and last in cat["marks"]["hidden"] and last not in cat["marks"]["pinned"] and cat["total"] == cat0["total"] - 1)
        post_json("/api/deals/mark", {"id": last, "action": "unhide"}); cat = c.get("/api/catalog?limit=5")[1]
        check("unhide restores", cat["total"] == cat0["total"] and last not in cat["marks"]["hidden"])
        check("mark validation", post_json("/api/deals/mark", {"id": last, "action": "zap"})[0] == 400 and post_json("/api/deals/mark", {"id": "", "action": "pin"})[0] == 400)
    else:
        print("  (no catalog fixture – deal mark tests skipped)")

    print("\n[online price]")
    st, its = c.post("/api/items", {"name": "Sneaker Gr. 42", "online": 59.9, "online_url": "https://www.idealo.de/x"})
    oid = next(i["id"] for i in its if i["name"] == "Sneaker Gr. 42")
    st, its = c.post(f"/api/items/{oid}", {"online": 54.5, "online_url": "https://shop.example/x", "buy_online": True})
    x = next(i for i in its if i["id"] == oid)
    check("online price/url/buy_online stored", st == 200 and x["online"] == 54.5 and x["online_url"] == "https://shop.example/x" and x["buy_online"] is True, x)
    check("online_url must be http(s)", c.post(f"/api/items/{oid}", {"online_url": "javascript:alert(1)"})[0] == 400)
    check("online price validated", c.post(f"/api/items/{oid}", {"online": -1})[0] == 400 and c.post(f"/api/items/{oid}", {"online": "12"})[0] == 400)
    st, its = c.post(f"/api/items/{oid}", {"online": None, "online_url": "", "buy_online": False})
    x = next(i for i in its if i["id"] == oid); check("online price cleared", x["online"] is None and x["online_url"] == "" and x["buy_online"] is False, x)
    c.post(f"/api/items/{oid}", {"_delete": True})

    print("\n[store toggles]")
    st, m = c.get("/api/meta")
    sl = m.get("storeList", []); check("meta lists stores with counts", st == 200 and sl and all(set(x) >= {"name", "n", "enabled", "src"} for x in sl), sl[:1])
    first = sl[0]["name"] if sl else "Lidl"
    st, _ = c.post("/api/settings", {"store": first, "enabled": False})
    st2, m2 = c.get("/api/meta"); e = next((x for x in m2["storeList"] if x["name"] == first), {})
    names = lambda cat: [x[0] if isinstance(x, list) else x for x in (cat.get("stores") or [])]
    st3, cat = c.get("/api/catalog?limit=5")
    check(f"switch off {first}: still listed but disabled, gone from deals", st == 200 and e.get("enabled") is False and first in m2["hiddenStores"]
          and first not in names(cat), (e, names(cat)[:5]))
    st, _ = c.post("/api/settings", {"store": first, "enabled": True})
    st2, m2 = c.get("/api/meta"); st3, cat = c.get("/api/catalog?limit=5")
    check(f"switch {first} back on", next((x for x in m2["storeList"] if x["name"] == first), {}).get("enabled") is True and first in names(cat))
    check("hidden_stores list rejects junk", c.post("/api/settings", {"hidden_stores": "nope"})[0] == 400)
    check("hidden_stores list bulk set + reset", c.post("/api/settings", {"hidden_stores": ["Foo", 1, ""]})[0] == 200 and c.get("/api/meta")[1]["hiddenStores"] == ["Foo"]
          and c.post("/api/settings", {"hidden_stores": []})[0] == 200)

    print("\n[staples / receipt / aisle]")
    st, its = c.post("/api/items", {"name": "Milch Vorrat", "cat": "local", "qty": "1", "size": "", "staple": True})
    mid = next((i["id"] for i in its if i["name"] == "Milch Vorrat"), None) if st == 200 else None
    check("staple flag stored on item", mid is not None and next(i for i in its if i["id"] == mid).get("staple") is True, its[-1:] if st == 200 else its)
    st, h = c.post("/api/history", {"stores": ["Lidl"], "km": 3, "fuel": 0.4, "saved": 1.2, "paid": 23.45, "note": "",
                                     "aisle": {"Lidl": ["Brot", "Milch Vorrat", "Käse"]},
                                     "lines": [{"name": "Brot", "price": 1.5, "store": "Lidl"}, {"name": "Käse", "price": 2.0, "store": "Lidl"}]})
    last = h[-1] if st == 200 and isinstance(h, list) and h else {}
    check("receipt total saved with trip", last.get("paid") == 23.45, last)
    st, m = c.get("/api/meta")
    a = (m.get("aisle") or {}).get("Lidl", {})
    check("aisle order learned per store", st == 200 and a.get("brot") == 0 and a.get("käse") == 1 and 0 < a.get("milch vorrat", -1) < 1, a)
    check("source health in meta", isinstance(m.get("source"), dict) and "stale" in m["source"], m.get("source"))
    check("history rejects bad paid", c.post("/api/history", {"stores": [], "paid": "abc", "lines": []})[0] == 400)

    print("\n[receipt scan]")                                   # v42 – OCR itself is covered by tests/test_receipts.py (text fixtures)
    check("meta reports OCR availability", st == 200 and isinstance(m.get("ocr"), bool), m.get("ocr"))
    st, r = c.post("/api/receipt", {"photo": "data:text/plain;base64,QUJD", "candidates": []})
    check("receipt rejects non-image payload", st == 400 or (st == 400 and "tesseract" in str(r)), (st, r))
    st, r = c.post("/api/receipt", {"photo": "data:image/jpeg;base64," + "QUJD" * 10, "candidates": []})
    check("receipt rejects tiny image / missing tesseract cleanly", st == 400, (st, r))
    check("receipt status of unknown job", c.post("/api/receipt/status", {"id": "123"})[1].get("state") == "unknown")
    check("receipt status needs POST", c.get("/api/receipt/status?id=1")[0] in (405, 404))
    st, r = c.post("/api/receipt/learn", {"map": {"BIO MESSM.TEE": "Meßmer Tee"}})
    check("receipt learn stores a mapping", st == 200 and r.get("n", 0) >= 1, r)
    check("receipt learn rejects non-object", c.post("/api/receipt/learn", {"map": [1, 2]})[0] == 400)
    big = "data:image/jpeg;base64," + "A" * (1300 * 1024)
    check("receipt body over 1.2 MB rejected", c.post("/api/receipt", {"photo": big})[0] == 400)
    st, h = c.post("/api/history", {"stores": ["Edeka"], "paid": 68.73, "receipt": True, "lines": [{"name": "Meßmer Tee", "price": 11.97, "store": "Edeka"}]})
    check("trip with receipt flag + paid prices saved", st == 200 and h[-1].get("receipt") is True and h[-1]["lines"][0]["price"] == 11.97, h[-1:] if st == 200 else h)

    print("\n[devices]")
    d1 = Client(base); d1.login(headers={"User-Agent": "PhoneOne/1.0", "X-Forwarded-For": "100.64.0.41"})
    d1.profile = c.profile; d1.tokens.update(c.tokens)
    d2 = Client(base); d2.login(headers={"User-Agent": "PhoneTwo/1.0", "X-Forwarded-For": "100.64.0.42"})
    st, dv = d1.get("/api/devices")
    check("two logins -> two device sessions", st == 200 and len(dv["devices"]) >= 2 and sum(1 for x in dv["devices"] if x["current"]) == 1, dv)
    me = next(x for x in dv["devices"] if x["current"]); other = next(x for x in dv["devices"] if x["id"] == d2.session.split(".")[0])
    check("rename own device", d1.post("/api/devices", {"id": me["id"], "name": "Omas Handy"})[0] == 200
          and any(x["name"] == "Omas Handy" for x in d1.get("/api/devices")[1]["devices"]))
    check("cannot revoke own device", d1.post("/api/devices", {"id": me["id"]})[0] == 400)
    check("revoke other device -> it gets 401", d1.post("/api/devices", {"id": other["id"]})[0] == 200 and d2.get("/api/boot")[0] == 401)
    check("legacy shared token accepted before revoke-all", dv.get("legacy_allowed") is True)
    check("revoke all -> legacy disabled, own session still works", d1.post("/api/devices", {"all": True})[0] == 200
          and d1.get("/api/devices")[1]["legacy_allowed"] is False and d1.get("/api/boot")[0] == 200)
    check("garbage token rejected", Client(base).get("/api/boot", headers={"X-Session": "abc.def"})[0] == 401)

    print("\n[bounded workers]")                                # v42: 8 worker slots in the test server (SL_MAX_WORKERS)
    host, port_ = base.replace("http://", "").split(":")
    bw = Client(base)                                            # unauthenticated – '/' is served without login
    idle = [socket.create_connection((host, int(port_))) for _ in range(8)]   # 8 half-open connections hold every slot
    time.sleep(0.3)
    t0 = time.time()
    try:                                                       # admission deadline 1 s (SL_ADMIT_TIMEOUT) < 3 s idle timeout: the 9th must be refused, not served
        st, hd, _ = bw.raw("/")
        check("9th request while all workers busy -> 503 with Retry-After", st == 503 and hd.get("Retry-After") == "5" and time.time() - t0 < 3, (st, dict(hd), round(time.time() - t0, 1)))
    except Exception as e:
        check("9th request while all workers busy -> 503 with Retry-After", False, repr(e))
    for sck in idle: sck.close()
    time.sleep(1.0)                                            # workers notice the closed sockets (idle timeout 3 s at most)
    check("workers recover after idle connections close", bw.get("/")[0] == 200)

    print("\n[logging]")
    bw.get("/join/TEST-INVITE-CODE-9f8e7d")                      # v43: a bearer invite code must never land in the log
    bw.get("/join/TEST-INVITE-CODE-9f8e7d?x=1")
    time.sleep(0.2)
    lp = os.path.join(app, "access.log")
    log = open(lp).read()
    check("no PINs / payloads in access.log", "1111" not in log and "4242" not in log and "data=" not in log)
    check("invite code redacted in access.log", "TEST-INVITE-CODE" not in log and "/join/[redacted]" in log)
    check("ordinary paths still logged", "/api/items" in log or "/api/auth" in log)
    if os.name == "posix":
        check("access.log is owner-only (umask)", (os.stat(lp).st_mode & 0o077) == 0, oct(os.stat(lp).st_mode))
        hp = os.path.join(app, "profiles", "home", "items.json")
        if os.path.exists(hp): check("data files are owner-only (umask)", (os.stat(hp).st_mode & 0o077) == 0, oct(os.stat(hp).st_mode))


# ---------------------------------------------------------------- UI tests (Playwright, optional)
def ui_tests(base):
    require = os.environ.get("SL_REQUIRE_UI") == "1" or "--require-ui" in sys.argv     # CI: a missing browser is a failure, not a skip
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        if require: check("ui suite available (SL_REQUIRE_UI=1)", False, "playwright package not installed"); return
        skip("ui", "playwright not installed: pip install playwright && python -m playwright install chromium"); return
    print("\n[ui]")
    try:
        with sync_playwright() as p:
            try: b = p.chromium.launch()
            except Exception as e:
                if require: check("ui suite available (SL_REQUIRE_UI=1)", False, f"chromium launch failed: {e}"); return
                skip("ui", f"chromium not launchable: {e}"); return
            ctx = b.new_context(viewport={"width": 390, "height": 844}); pg = ctx.new_page()
            errs, bad = [], []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(base + "/"); pg.fill("#pininput", PIN); pg.click("#pinform button"); pg.wait_for_timeout(1500)
            pg.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
            check("login + list rendered", pg.locator("#list").count() == 1 and pg.evaluate("items.length") >= 1)
            check("header shows home (not travel)", "Reise" not in pg.inner_text("#where") and "Travel" not in pg.inner_text("#where"))
            # plan
            pg.evaluate("go('plan')"); pg.wait_for_timeout(1200)
            chips = pg.locator("#plan .chipx:not(.auto)")
            if chips.count() >= 1:
                chips.nth(0).click(); pg.wait_for_timeout(500)
                check("plan: pick store", pg.evaluate("chosenStores().length") == 1 and pg.locator("#plan .chipx.on:not(.auto)").count() == 1)
                check("plan: deals filter untouched", pg.evaluate("deals.store") == "")
                pg.locator("#plan .chipx.auto").click(); pg.wait_for_timeout(400)
                check("plan: auto resets", pg.evaluate("chosenStores().length") == 0)
            else:
                check("plan: store chips present (offer fixture)", False, "no chips rendered")
            # recipes
            pg.evaluate("go('rec')"); pg.wait_for_timeout(600)
            check("recipes: empty state or cards", pg.inner_text("#recipes").strip() != "" or pg.locator("#recipes .rc").count() > 0)
            # deals
            pg.evaluate("go('deals')"); pg.wait_for_timeout(1500)
            check("deals: tiles rendered", pg.evaluate("document.querySelector('#deals').children.length") > 0)
            pg.evaluate("openSheet('store')"); pg.wait_for_timeout(500)
            check("deals: store sheet opens", pg.locator("#fsheet.on").count() == 1)
            pg.locator("#fsheet .fcell").nth(1).click(); pg.wait_for_timeout(1200)
            check("deals: store filter applied", pg.evaluate("deals.store") != "")
            pg.evaluate("openSheet('cat')"); pg.wait_for_timeout(400); pg.locator("#fsheet .fcell").nth(1).click(); pg.wait_for_timeout(1200)
            check("deals: group filter applied", pg.evaluate("deals.grp") != "")
            pg.evaluate("dealsReset()"); pg.wait_for_timeout(600)
            check("deals: reset", pg.evaluate("deals.store + deals.grp") == "")
            check("plan selection untouched by deals", pg.evaluate("chosenStores().length") == 0)
            # settings + profiles
            pg.evaluate("go('set')"); pg.wait_for_timeout(600)
            check("settings: install card + setup link", pg.locator("#installCard").count() == 1 and pg.locator("#installCard a[href*='/setup']").count() == 1)
            pg.evaluate("openProfiles()"); pg.wait_for_timeout(400)
            check("profiles: picker rows", pg.locator("#profList .prow").count() >= 1 and pg.locator("#profList .addmem.join").count() == 1)
            pg.evaluate("closeProfiles()")
            # i18n switch
            pg.evaluate("setLang && setLang('en')") if pg.evaluate("typeof setLang") == "function" else None
            check("no JS errors", not errs, str(errs)[:300])
            check("no failed requests after login", not bad, str(bad)[:300])
            # SEC-19 behavioural: a sign-out that failed offline keeps the app locked and completes when back online
            tok_ui = pg.evaluate("localStorage.getItem('sl_session')")
            pg.evaluate("localStorage.setItem('sl_pending_logout', JSON.stringify({t: localStorage.getItem('sl_session'), at: Date.now()}))")
            pg.route("**/api/**", lambda r: r.abort()); pg.reload(); pg.wait_for_timeout(1200)   # server unreachable (shell still loads, like from the SW cache)
            check("SEC-19: offline + pending sign-out -> locked PIN screen, no data loaded",
                  pg.locator("#pinwrap.on").count() == 1 and pg.evaluate("typeof items === 'undefined' || items.length === 0") and "pending" in pg.inner_text("#pinmsg").lower() or "ausstehend" in pg.inner_text("#pinmsg").lower())
            pg.unroute("**/api/**"); pg.evaluate("window.dispatchEvent(new Event('online'))"); pg.wait_for_timeout(2500)
            st_ui = urllib.request.Request(base + "/api/devices", headers={"X-Requested-With": "shopping-list", "X-Session": tok_ui})
            try: code_ui = urllib.request.urlopen(st_ui, timeout=10).status
            except urllib.error.HTTPError as e: code_ui = e.code
            check("SEC-19: back online -> session revoked on the server", code_ui == 401, str(code_ui))
            check("SEC-19: pending flag cleared after completion", pg.evaluate("localStorage.getItem('sl_pending_logout')") is None)
            b.close()
    except Exception as e:
        check("ui suite ran", False, str(e)[:300])


def main():
    keep = "--keep" in sys.argv
    tmp, app = make_sandbox()
    port = free_port(); base = f"http://127.0.0.1:{port}"
    print(f"sandbox {app}  server {base}")
    proc = start_server(app, port)
    try:
        api_tests(base, app)
        if "--no-ui" not in sys.argv:
            # UI needs a fresh server (the API tests deleted the home family and tripped the rate limiter)
            proc.terminate(); proc.wait(timeout=10)
            shutil.rmtree(os.path.join(app, "profiles")); os.remove(os.path.join(app, "profiles.json"))
            tmp2, app2 = make_sandbox()
            shutil.copytree(os.path.join(app2, "profiles"), os.path.join(app, "profiles")); shutil.copy(os.path.join(app2, "profiles.json"), app)
            shutil.rmtree(tmp2, ignore_errors=True)
            proc = start_server(app, port)
            ui_tests(base)
    finally:
        proc.terminate()
        try: proc.wait(timeout=10)
        except subprocess.TimeoutExpired: proc.kill()
        if keep: print("kept", tmp)
        else: shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{len(PASSES)} passed, {len(FAILS)} failed, {len(SKIPS)} skipped")
    if FAILS:
        print("FAILED:", ", ".join(FAILS)); sys.exit(1)
    print("ALL GOOD")


if __name__ == "__main__":
    main()
