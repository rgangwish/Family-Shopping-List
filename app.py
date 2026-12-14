#!/usr/bin/env python3
"""Einkaufsliste – family shopping list + local weekly-offer price finder (self-hosted).
Run:  python3 app.py   -> http://0.0.0.0:8000
Data: items.json (your list), offers_cache.json (last search results)
"""
import json, socket, os, re, time, threading, urllib.request, urllib.parse, urllib.error, random
import math, hmac, hashlib, secrets, html as _html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from core import *
from core import _ctx, _health_lock, _lock, _prof_lock, _search_lock
from offers import *
from offers import _route_profile
import sessions
import core
import receipt
from shops import shops_view, add_shop, update_shop, delete_shop, list_shops, suggestions_for, SHOP_CATS
from setup_page import setup_html
import invites
from invite_page import invite_html, joined_html
from offers import _build_travel_profile, _fetch_diesel_price, _get_json, _haversine, _run_price_search, _catalog_building, _catalog_progress, _catalog_errors
from meals import *
from meals import _import_recipe, _ing_cache, _ing_lock, _ing_warming, _ingredient_deals, _instr_text, _iso_minutes, _ld_recipes, _num, _safe_url
from insights import *
from insights import _bc_cache, _lookup_barcode, _norm_name
_radius_building = set()


def _radius_job(base, km):
    """Background: probe postcodes within km, store the kept set, then make the merged catalog current."""
    key = f"{base}:{km}"
    with _lock:
        if key in _radius_building: return
        _radius_building.add(key)
    try:
        r = build_radius(base, km)
        st = load_settings(); st.setdefault("radius_sets", {})[key] = r
        st["radius_sets"] = dict(list(st["radius_sets"].items())[-8:]); save_settings(st)
        print("radius", key, "->", [k["zip"] for k in r["kept"]])
        refresh_catalog()
    except Exception as e:
        print("radius job failed:", e)
    finally:
        with _lock: _radius_building.discard(key)


_refresh_last = {}


def scheduler():
    """Weekly auto refresh (default Monday 07:00) + refresh on start if cache is stale."""
    c0 = load_cache()
    if c0.get("updated") and "offers" not in HEALTH:
        with _health_lock: HEALTH["offers"] = {"ok": True, "ts": c0["updated"], "err": ""}
    if (c0.get("diesel") or {}).get("updated") and "diesel" not in HEALTH:
        with _health_lock: HEALTH["diesel"] = {"ok": True, "ts": c0["diesel"]["updated"], "err": ""}
    for pid in profile_ids():                       # 1) catalogs first – the price search below also reads them
        set_profile(pid)
        try: refresh_catalog()
        except Exception as e: print(f"[{pid}] catalog refresh failed:", e)
    for pid in profile_ids():                       # 2) per-item price comparison + recipe deals
        set_profile(pid)
        c = load_cache()
        if not c.get("updated_ts") or time.time() - c["updated_ts"] > MAX_CACHE_AGE_H * 3600:
            print(f"[{pid}] Cache missing/stale -> refreshing offers now")
            try: run_price_search(load_items())
            except Exception as e: print("refresh failed:", e)
        if not ing_cache_fresh():
            warm_ingredient_deals()
    retry_at, retries = None, 0
    while True:
        target = next_auto_ts() if retry_at is None else min(next_auto_ts(), retry_at)
        wait = max(5, target - time.time())
        print(f"Next automatic refresh: {next_auto_str()}" + (f" (retry in {int(wait // 60)} min, attempt {retries})" if retry_at else ""))
        time.sleep(wait)
        failed = False
        for pid in profile_ids():
            set_profile(pid)
            try:
                if refresh_catalog() is False: failed = True       # per-source failures are handled inside, reported via the return value
                run_price_search(load_items()); print(f"[{pid}] Weekly refresh done", time.strftime("%Y-%m-%d %H:%M"))
            except Exception as e:
                failed = True; print(f"[{pid}] weekly refresh failed:", e)
        if failed and retries < 6:                        # v42: a missed/failed weekly fetch is retried hourly (6x) instead of waiting a week
            retries += 1; retry_at = time.time() + 3600
        else:
            retry_at, retries = None, 0
        time.sleep(60)


def _asset_hash(name):
    try: return hashlib.md5(open(os.path.join(HERE, "static", name), "rb").read()).hexdigest()[:10]
    except OSError: return "0"


HTML = (open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
        .replace("{{CSS}}", _asset_hash("app.css")).replace("{{JS}}", _asset_hash("app.js"))
)


class H(BaseHTTPRequestHandler):
    server_version = "ShoppingList/1.0"
    sys_version = ""

    def _headers(self, ctype, n, extra=None):
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(n))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(self), microphone=(self), geolocation=(self), payment=(), usb=()")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                         "img-src 'self' data: blob: https://mg2de.b-cdn.net https://www.norma-online.de https://asset.action.com https://www.globus-baumarkt.de https://cdn.expert.de; connect-src 'self'; manifest-src 'self'; worker-src 'self' blob:; media-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)

    def _gz(self, b, extra=None):
        """gzip text payloads above 1 KB when the client accepts it (app.js 94 KB -> ~25 KB; boot/catalog JSON ~4x smaller)."""
        if len(b) > 1024 and "gzip" in self.headers.get("Accept-Encoding", ""):
            import gzip
            b = gzip.compress(b, 6)
            extra = dict(extra or {}); extra["Content-Encoding"] = "gzip"; extra["Vary"] = "Accept-Encoding"
        return b, extra

    def _json(self, obj, code=200):
        b, extra = self._gz(json.dumps(obj, ensure_ascii=False).encode())
        self.send_response(code)
        self._headers("application/json; charset=utf-8", len(b), extra)
        self.end_headers()
        self.wfile.write(b)

    def _body(self, limit=None):
        if self.command != "POST":
            raise BadRequest("use POST")            # v41: mutations are POST only – no GET ?data= tunnel any more
        try: n = int(self.headers.get("Content-Length") or 0)
        except ValueError: raise BadRequest("bad Content-Length")
        if n < 0 or n > (limit or MAX_BODY):
            raise BadRequest("request too large")
        raw = self.rfile.read(n).decode("utf-8", "replace") or "{}"
        try:
            d = json.loads(raw)
        except (ValueError, RecursionError):      # RecursionError: deeply nested JSON (Python < 3.12 raises it instead of ValueError)
            raise BadRequest("invalid JSON")
        if not isinstance(d, dict):
            raise BadRequest("expected object")
        return d

    # ---- optional PIN protection ----
    def _https(self):
        if (self.headers.get("X-Forwarded-Proto", "").lower() == "https"
                or self.headers.get("Cf-Visitor", "").find("https") >= 0):
            return True
        host = (self.headers.get("Host") or "").split(":")[0]
        local = host in ("localhost", "") or re.match(r"^(127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.)", host) or host.endswith(".local")
        return not local   # any public hostname is assumed to sit behind an HTTPS proxy

    def _cookie(self):
        # Behind HTTPS proxies (tunnel / preview iframe) the cookie must be SameSite=None; Secure to be sent at all.
        # On plain-http LAN use Lax. CSRF is covered by the X-Requested-With check in _post().
        ss = "None; Secure" if self._https() else "Lax"
        tok = getattr(self, "_new_token", None) or sessions.mint(self.headers.get("User-Agent", ""))
        self._new_token = tok
        return f"sl_session={tok}; Path=/; Max-Age=31536000; HttpOnly; SameSite={ss}"

    # ---- invite-only public access (SL_INVITE_ONLY=1) ----
    def _cookie_val(self, name):
        for part in self.headers.get("Cookie", "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name: return v
        return ""

    def _inside(self):
        """True when the request comes from LAN / Tailscale / loopback (never gated)."""
        if self.headers.get("Tailscale-Funnel-Request"):      # set by tailscaled for public (Funnel) requests, stripped from clients
            return False
        return invites.trusted_ip(self._client())

    def _device_cookie(self, val):
        ss = "None; Secure" if self._https() else "Lax"
        return f"sl_device={val}; Path=/; Max-Age=31536000; HttpOnly; SameSite={ss}"

    def _base_url(self):
        proto = "https" if (self._https() or ".ts.net" in (self.headers.get("Host") or "")) else "http"
        host = self.headers.get("Host") or ""
        if not re.fullmatch(r"[A-Za-z0-9.\-\[\]:]{1,253}", host): host = "localhost:8000"
        return os.environ.get("PUBLIC_URL") or f"{proto}://{host}"

    def _not_found(self):
        b = b"Not found"
        self.send_response(404); self._headers("text/plain; charset=utf-8", len(b)); self.end_headers(); self.wfile.write(b)

    def _gate(self, p, u):
        """Returns True when the request was fully handled (blocked or redirected) and the caller must stop."""
        if not invites.invite_only() or self._inside():
            return False
        if p.startswith("/join/"):
            if self._throttled(): return True
            val = invites.redeem(SERVER_SECRET, p[6:], self.headers.get("User-Agent", ""))
            if not val:
                auth_fail(self._client()); auth_fail("*global*"); time.sleep(1.0)
                self._not_found(); return True
            auth_ok(self._client())
            lang = "en" if "en" in (self.headers.get("Accept-Language") or "de")[:5].lower() and "de" not in (self.headers.get("Accept-Language") or "")[:5].lower() else "de"
            b = joined_html(lang).encode()
            self.send_response(200); self._headers("text/html; charset=utf-8", len(b))
            self.send_header("Set-Cookie", self._device_cookie(val))
            self.send_header("Set-Cookie", self._cookie())          # invite implies family admission on this device
            self.end_headers(); self.wfile.write(b); return True
        dev = self._cookie_val("sl_device")
        if p == "/" and u is not None:
            q = urllib.parse.parse_qs(u.query, max_num_fields=4)
            d = (q.get("d") or [""])[0]
            if d and invites.device_ok(SERVER_SECRET, d):       # home-screen app re-acquiring its cookie (separate cookie jar on iOS)
                self.send_response(303); self.send_header("Location", "/")
                self.send_header("Set-Cookie", self._device_cookie(d)); self.send_header("Set-Cookie", self._cookie())
                self.end_headers(); return True
        if dev and invites.device_ok(SERVER_SECRET, dev):
            return False
        self._not_found(); return True

    def _manifest(self):
        """Manifest with a per-device start_url when invite mode is on, so an installed app can re-acquire its cookie."""
        raw = open(os.path.join(HERE, "static", "manifest.webmanifest"), "rb").read()
        dev = self._cookie_val("sl_device")
        if invites.invite_only() and dev and not self._inside():
            try:
                m = json.loads(raw); m["start_url"] = "/?d=" + urllib.parse.quote(dev) + "&source=pwa"
                raw = json.dumps(m).encode()
            except ValueError:
                pass
        b, extra = self._gz(raw, {"Cache-Control": "private, no-store"})
        self.send_response(200); self._headers("application/manifest+json", len(b), extra); self.end_headers(); self.wfile.write(b)

    def _invite_page(self, u, new_code=None):
        if not self._authed():
            return self._login_page()
        q = urllib.parse.parse_qs(u.query, max_num_fields=3)
        lang = (q.get("lang") or ["de"])[0]
        code = new_code or (q.get("show") or [None])[0]
        b, extra = self._gz(invite_html(self._base_url(), invites.overview(), code, lang, invites.invite_only()).encode(), {"Cache-Control": "private, no-store"})
        self.send_response(200); self._headers("text/html; charset=utf-8", len(b), extra); self.end_headers(); self.wfile.write(b)

    def _tokens(self):
        """All unlock tokens the device holds: header X-Tokens = "id:token,id:token" (plus X-Profile-Token for the current one)."""
        out = {}
        for part in self.headers.get("X-Tokens", "").split(","):
            if ":" in part:
                k, v = part.split(":", 1); out[k.strip()] = v.strip()
        tok = self.headers.get("X-Profile-Token", "")
        if tok: out[current_profile()] = tok
        return out

    def _unlocked(self, pr):
        """True if pr has no PIN or the request carries pr's valid token."""
        if not pr.get("pin_hash"): return True
        tok = self._tokens().get(pr["id"], "")
        return bool(tok) and hmac.compare_digest(tok, profile_token(pr))

    def _family_ok(self, pr, prs):
        return self._unlocked(primary_of(pr, prs))

    def _can_manage(self, pr, prs):
        """Primary (unlocked) manages the whole family; a member manages only itself (unlocked)."""
        prim = primary_of(pr, prs); cur = current_profile()
        if not self._unlocked(prim): return False
        if cur == prim["id"]: return True
        return cur == pr["id"] and self._unlocked(pr)

    def _profile_locked(self):
        """'' if accessible, 'family' if the family PIN is missing, 'member' if the member's own PIN is missing."""
        prs = load_profiles()
        pr = next((x for x in prs if x["id"] == current_profile()), None)
        if not pr: return ""
        if not self._family_ok(pr, prs): return "family"
        if not is_primary(pr) and not self._unlocked(pr): return "member"
        return ""

    def _profiles_info(self):
        """Only families this device has unlocked (or that have no family PIN) – other families stay invisible."""
        out = []; prs = load_profiles()
        for pr in prs:
            if not self._family_ok(pr, prs): continue
            set_profile(pr["id"])
            out.append({"id": pr["id"], "name": pr["name"], "emoji": pr.get("emoji", ""), "locked": bool(pr.get("pin_hash")),
                        "family": family_id(pr), "primary": is_primary(pr), "manage": self._can_manage(pr, prs),
                        "zips": first_zip(), "n": sum(1 for i in load_items() if i.get("checked"))})
        set_profile(re.sub(r"[^a-z0-9_-]", "", self.headers.get("X-Profile", ""))[:40])
        return out

    def _client(self):
        """Client key for rate limiting. Only when the TCP peer is a local proxy (Tailscale serve / reverse proxy on
        loopback) is X-Forwarded-For consulted, and then only its *last* hop – the one the trusted proxy appended –
        so a client cannot rotate buckets by sending its own X-Forwarded-For."""
        ip = self.client_address[0]
        fwd = self.headers.get("X-Forwarded-For", "")
        if fwd and (ip.startswith("127.") or ip == "::1"):
            ip = fwd.split(",")[-1].strip()[:64] or ip
        return ip

    timeout = int(os.environ.get("SL_SOCKET_TIMEOUT", "30"))   # idle-socket timeout: half-sent requests (slowloris) are dropped instead of holding a thread

    def _throttled(self):
        """429 + Retry-After when this client has failed too many PIN attempts; None when the attempt may proceed."""
        wait = max(auth_delay(self._client()), auth_delay("*global*"))
        if wait:
            b = json.dumps({"error": f"too many attempts – wait {wait} s", "retry": wait}).encode()
            self.send_response(429); self._headers("application/json; charset=utf-8", len(b), {"Retry-After": str(wait)}); self.end_headers(); self.wfile.write(b)
            return True
        return False

    def _token(self):
        """The session token that actually authenticates this request: the first *valid* one of header, cookie (SEC-23)."""
        toks = [t for t in (self.headers.get("X-Session", ""), self._cookie_val("sl_session")) if t]
        for t in toks:
            if sessions.check(t): return t
        return toks[0] if toks else ""

    def _authed(self):
        if not APP_PIN:
            return True
        for tok in (self.headers.get("X-Session", ""), self._cookie_val("sl_session")):
            if not tok: continue
            if sessions.check(tok):
                return True
            if sessions.legacy_allowed() and hmac.compare_digest(tok, pin_token()):
                return True
        return False

    def _login_page(self, wrong=False):
        msg = "<p style='color:#b00'>Falsche PIN / wrong PIN</p>" if wrong else ""
        b = f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Einkaufsliste – PIN</title><body style="font-family:system-ui;background:#f6f7f4;display:flex;justify-content:center;padding-top:15vh">
<form method=post action=/login style="background:#fff;padding:24px;border-radius:12px;border:1px solid #ddd;text-align:center">
<h2 style="margin:0 0 12px">🛒 Einkaufsliste</h2>{msg}<input name=pin type=password inputmode=numeric autofocus placeholder="PIN" style="font-size:18px;padding:8px;width:160px;text-align:center">
<br><button style="margin-top:10px;padding:8px 16px;font-size:16px;background:#2f7d4a;color:#fff;border:0;border-radius:8px">OK</button></form>""".encode()
        self.send_response(401 if wrong else 200)
        self._headers("text/html; charset=utf-8", len(b))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        set_profile(re.sub(r"[^a-z0-9_-]", "", self.headers.get("X-Profile", ""))[:40])
        if self._gate(p, u): return
        if p.startswith("/join/"):                          # already inside – nothing to redeem
            self.send_response(303); self.send_header("Location", "/"); self.end_headers(); return
        if p == "/invite":
            return self._invite_page(u)
        if p == "/join-help":                               # welcome/install page again, e.g. after switching language
            lang = (urllib.parse.parse_qs(u.query, max_num_fields=2).get("lang") or ["de"])[0]
            b = joined_html("en" if lang == "en" else "de").encode()
            self.send_response(200); self._headers("text/html; charset=utf-8", len(b)); self.end_headers(); self.wfile.write(b); return
        if p == "/static/manifest.webmanifest":
            return self._manifest()
        if p == "/login":                      # credentials are never read from a URL (SEC-03A); the form posts
            return self._login_page() if APP_PIN and not self._authed() else self._redirect("/")
        if p == "/api/login" and APP_PIN:
            return self._json({"error": "use POST"}, 405)
        if p == "/api/auth":
            return self._api_auth()
        if p == "/api/devices" and "data=" not in (u.query or ""):
            if not self._authed(): return self._json({"error": "PIN required"}, 401)
            tok = self._token()
            if not APP_PIN: return self._json({"devices": [], "legacy": False, "legacy_allowed": False})
            return self._json({"devices": sessions.list_sessions(tok), "legacy": not sessions.sid_of(tok) and bool(APP_PIN),
                               "legacy_allowed": sessions.legacy_allowed()})
        if p == "/api/barcode":
            if not self._authed(): return self._json({"error": "PIN required"}, 401)
            q = urllib.parse.parse_qs(u.query, max_num_fields=3)
            code = re.sub(r"\D", "", (q.get("code") or [""])[0])[:14]
            if len(code) < 8: return self._json({"error": "bad code"}, 400)
            return self._safe(lambda: self._json(lookup_barcode(code)))
        if p == "/api/profiles" and "data=" not in (u.query or ""):
            return self._json(self._profiles_info()) if self._authed() else self._json({"error": "PIN required"}, 401)
        if p == "/setup":                                 # phone onboarding page – public, contains no secrets
            q = urllib.parse.parse_qs(u.query, max_num_fields=2)
            proto = "https" if (self.headers.get("X-Forwarded-Proto") == "https" or ".ts.net" in (self.headers.get("Host") or "")) else "http"
            host = self.headers.get("Host") or ""
            if not re.fullmatch(r"[A-Za-z0-9.\-\[\]:]{1,253}", host): host = "localhost:8000"
            base = os.environ.get("PUBLIC_URL") or f"{proto}://{host}"
            b, extra = self._gz(setup_html(base, (q.get("lang") or ["de"])[0]).encode(), {"Cache-Control": "no-cache"})
            self.send_response(200); self._headers("text/html; charset=utf-8", len(b), extra); self.end_headers(); self.wfile.write(b); return
        if p.startswith("/static/") or p == "/sw.js":   # PWA assets – public (no secrets), long cache except the worker
            name = os.path.basename(p)
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or ".." in name:
                return self._json({"error": "not found"}, 404)
            fp = os.path.join(HERE, "static", name)
            if not os.path.isfile(fp):
                return self._json({"error": "not found"}, 404)
            ctype = {"png": "image/png", "webmanifest": "application/manifest+json", "js": "text/javascript; charset=utf-8", "css": "text/css; charset=utf-8",
                     "svg": "image/svg+xml", "ico": "image/x-icon"}.get(name.rsplit(".", 1)[-1], "application/octet-stream")
            b = open(fp, "rb").read()
            self.send_response(200)
            extra = ({"Cache-Control": "no-cache"} if name == "sw.js" else
                     {"Cache-Control": "public, max-age=31536000, immutable"} if "v=" in (u.query or "") else {"Cache-Control": "public, max-age=3600"})
            if name == "sw.js": extra["Service-Worker-Allowed"] = "/"
            if ctype.startswith(("text/", "application/manifest", "image/svg")): b, extra = self._gz(b, extra)
            self._headers(ctype, len(b), extra)
            self.end_headers(); self.wfile.write(b); return
        if not self._authed():
            if p.startswith("/api/"):
                return self._json({"error": "PIN required"}, 401)
            # serve the app anyway – it shows its own PIN overlay (works inside iframes without cookies)
        if self._authed() and self._unknown_profile(p): return
        if p.startswith("/api/") and p not in ("/api/profiles", "/api/auth", "/api/login") and self._authed():
            why = self._profile_locked()
            if why:
                prs = load_profiles(); pr = next((x for x in prs if x["id"] == current_profile()), None)
                return self._json({"error": "profile locked", "locked": current_profile(), "why": why,
                                   "family": family_id(pr) if why == "family" else ""}, 423)
        if "data=" in (u.query or "") and p.startswith("/api/"):
            return self._json({"error": "use POST"}, 405)     # the pre-v41 GET tunnel is gone for good (SEC-22)
        if p == "/":
            b, extra = self._gz(HTML.encode())
            self.send_response(200)
            self._headers("text/html; charset=utf-8", len(b), extra)
            self.end_headers()
            self.wfile.write(b)
        elif p == "/api/items":
            self._json(load_items())
        elif p == "/api/boot":
            items = load_items()
            return self._json({"items": items, "offers": slim_cache(load_cache()), "meta": meta_info(), "history": load_history(),
                               "profiles": self._profiles_info(), "readd": readd_suggestions(items), "prices": price_stats(),
                               "usualStore": usual_stores(), "health": HEALTH, "dupes": find_dupes(items)})
        elif p == "/api/health":
            return self._json(HEALTH)
        elif p == "/api/catalog":
            q = urllib.parse.parse_qs(u.query, max_num_fields=8)
            g = lambda k, d="": (q.get(k) or [d])[0]
            try: off = max(0, int(g("offset", "0"))); lim = min(120, max(1, int(g("limit", "60"))))
            except ValueError: off, lim = 0, 60
            r = query_catalog(g("q")[:60], g("store")[:40], g("cat")[:40], g("sort", "discount")[:10], off, lim, g("grp")[:12])
            st = load_settings(); base = first_zip()
            if not base: return self._json({"error": "no postcode"}, 400)
            r["radius"] = st.get("radius", 0); r["radiusSet"] = st.get("radius_sets", {}).get(f"{base}:{st.get('radius', 0)}")
            r["building"] = bool(_radius_building) or bool(_catalog_building)
            r["progress"] = dict(_catalog_progress); r["errors"] = dict(_catalog_errors); r["buildingNow"] = sorted(_catalog_building)
            missing = [m["zip"] for m in r.get("zips", []) if not m.get("updated") or m.get("partial")]
            if missing and not _catalog_building and not any(z in _catalog_errors for z in missing):
                pid = current_profile()
                def _heal(pid=pid):
                    set_profile(pid); refresh_catalog()
                bg(_heal); r["building"] = True
            return self._json(r)
        elif p == "/api/shops":
            z, prof = _route_profile()
            home = (prof["lat"], prof["lon"]) if prof and prof.get("lat") else None
            return self._json({"shops": shops_view(home), "cats": SHOP_CATS, "suggestions": suggestions_for((current_zips_from(home_zips()) or [""])[0]) if not list_shops() else []})
        elif p == "/api/route":
            q = urllib.parse.parse_qs(u.query, max_num_fields=3)
            stores = [x for x in (q.get("stores") or [""])[0].split(",") if x][:6]
            return self._json(tracked("geocode", route_plan, stores))
        elif p == "/api/offers":
            self._json(slim_cache(load_cache()))
        elif p == "/api/history":
            return self._json(load_history())
        elif p == "/api/readd":
            return self._json(readd_suggestions(load_items()))
        elif p == "/api/prices":
            return self._json(price_stats())
        elif p == "/api/backup":           # only the families this device has unlocked – never other households' data
            prs = load_profiles()
            b = make_backup_zip([x["id"] for x in prs if self._family_ok(x, prs)])
            self.send_response(200)
            self._headers("application/zip", len(b), {"Content-Disposition": f'attachment; filename="einkaufsliste-backup-{time.strftime("%Y%m%d")}.zip"'})
            self.end_headers(); self.wfile.write(b); return
        elif p == "/api/meta":
            self._json(meta_info())
        else:
            self._json({"error": "not found"}, 404)

    def _safe(self, fn):
        try:
            return fn()
        except (BrokenPipeError, ConnectionResetError):
            return None   # client went away (closed tab / timeout) – nothing to answer
        except BadRequest as e:
            return self._json({"error": str(e)}, 400)
        except urllib.error.URLError as e:                     # upstream unreachable / offline mode – not a bug, no stack trace
            print("upstream unavailable:", e.reason)
            return self._json({"error": "offline"}, 503)
        except Exception as e:
            import traceback; traceback.print_exc()
            return self._json({"error": "internal error"}, 500)   # no stack traces / internals to the client

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        p = u.path
        set_profile(re.sub(r"[^a-z0-9_-]", "", self.headers.get("X-Profile", ""))[:40])
        if self._gate(p, None): return
        if p == "/invite":
            if not self._authed(): return self._login_page()
            n = min(int(self.headers.get("Content-Length") or 0), 4096)
            form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
            act = (form.get("action") or [""])[0]; code = None
            if act == "new":
                try: code = invites.new_invite((form.get("label") or [""])[0])
                except ValueError: pass
            elif act == "revoke":
                invites.revoke((form.get("id") or [""])[0])
            if code:
                return self._invite_page(u, code)
            self.send_response(303); self.send_header("Location", "/invite?lang=" + ((urllib.parse.parse_qs(u.query).get("lang") or ["de"])[0])[:2]); self.end_headers(); return
        if p == "/login" and APP_PIN:
            n = min(int(self.headers.get("Content-Length") or 0), 4096)
            form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
            pin = (form.get("pin") or [""])[0]
            if self._throttled(): return
            if hmac.compare_digest(pin.encode("utf-8"), APP_PIN.encode("utf-8")):
                auth_ok(self._client())
                self.send_response(303)
                self.send_header("Location", "/")
                self.send_header("Set-Cookie", self._cookie())
                self.end_headers(); return
            auth_fail(self._client()); auth_fail("*global*"); time.sleep(1.0)                       # slow down guessing
            return self._login_page(wrong=True)
        if p == "/api/login" and APP_PIN:
            return self._api_login()
        if p == "/api/auth":
            return self._api_auth()
        if not self._authed():
            return self._json({"error": "PIN required"}, 401)
        if self._unknown_profile(p): return
        if p == "/api/logout":
            for tok in {self.headers.get("X-Session", ""), self._cookie_val("sl_session")}:   # header and cookie may differ – kill both
                sid = sessions.sid_of(tok)
                if sid: sessions.revoke(sid)
            b = json.dumps({"ok": True}).encode(); self.send_response(200)
            ss = "None; Secure" if self._https() else "Lax"
            self._headers("application/json; charset=utf-8", len(b), {"Set-Cookie": f"sl_session=; Path=/; Max-Age=0; HttpOnly; SameSite={ss}"})
            self.end_headers(); self.wfile.write(b); return
        if p.startswith("/api/") and p != "/api/profiles":      # same member-PIN gate as GET (SEC-01)
            why = self._profile_locked()
            if why:
                prs = load_profiles(); pr = next((x for x in prs if x["id"] == current_profile()), None)
                return self._json({"error": "profile locked", "locked": current_profile(), "why": why,
                                   "family": family_id(pr) if why == "family" else ""}, 423)
        return self._safe(self._post_locked)

    def _post_locked(self):
        with core._write_lock:          # whole read-modify-write is one transaction (CODE-01)
            return self._post()

    def _redirect(self, to):
        self.send_response(303); self.send_header("Location", to); self.end_headers()

    def _unknown_profile(self, p):
        """SEC-15: an X-Profile that does not exist must not silently fall back to the first profile."""
        want = re.sub(r"[^a-z0-9_-]", "", self.headers.get("X-Profile", ""))[:40]
        if want and p.startswith("/api/") and p not in ("/api/profiles", "/api/auth", "/api/login", "/api/logout", "/api/devices") and want not in profile_ids():
            self._json({"error": "unknown profile", "profile": want}, 404); return True
        return False

    def _api_login(self):
        if self._throttled(): return
        try: pin = str(self._body().get("pin", ""))[:64]
        except BadRequest: pin = ""
        if hmac.compare_digest(pin.encode("utf-8"), APP_PIN.encode("utf-8")):
            auth_ok(self._client()); self._new_token = sessions.mint(self.headers.get("User-Agent", ""))
            b = json.dumps({"token": self._new_token}).encode()
            self.send_response(200)
            self._headers("application/json; charset=utf-8", len(b), {"Set-Cookie": self._cookie()})
            self.end_headers(); self.wfile.write(b); return
        auth_fail(self._client()); auth_fail("*global*"); time.sleep(1.0)
        return self._json({"error": "wrong PIN"}, 401)

    def _api_auth(self):
        r = {"pin_required": bool(APP_PIN), "ok": self._authed()}
        if r["ok"] and APP_PIN and not sessions.sid_of(self._token()):    # pre-v40 shared token -> upgrade this device
            r["token"] = sessions.mint(self.headers.get("User-Agent", ""))
        return self._json(r)

    def _post(self):
        p = urllib.parse.urlparse(self.path).path
        if self.headers.get("X-Requested-With") != "shopping-list":
            raise BadRequest("missing X-Requested-With header")
        items = load_items()
        if p == "/api/items":
            d = clean_item_fields(self._body())
            if not d.get("name"):
                raise BadRequest("name required")
            if len(items) >= MAX_ITEMS:
                raise BadRequest("too many items")
            nid = max([i["id"] for i in items] + [0]) + 1
            items.append({"id": nid, "name": d["name"], "query": d.get("query") or d["name"], "qty": d.get("qty", ""),
                          "checked": bool(d.get("checked", False)), "cat": d.get("cat", "local"), "price": d.get("price"), "size": d.get("size", ""),
                          **{k: d[k] for k in ("online", "online_url", "buy_online", "staple") if k in d}})
            save_items(items)
            return self._json(items)
        m = re.match(r"^/api/items/(\d{1,9})$", p)
        if m:
            iid = int(m.group(1))
            d = self._body()
            if d.get("_delete") is True:
                items = [i for i in items if i["id"] != iid]
            else:
                upd = clean_item_fields(d)
                for i in items:
                    if i["id"] == iid:
                        i.update(upd)
            save_items(items)
            return self._json(items)
        if p == "/api/profiles":
            d = self._body()
            with _prof_lock:
                prs = load_profiles()
                if d.get("create"):
                    name = v_str(d["create"], 40, allow_empty=False)
                    if len(prs) >= 24: raise BadRequest("too many profiles")
                    fam = re.sub(r"[^a-z0-9_-]", "", str(d.get("family", "")))[:40]
                    prim = next((x for x in prs if x["id"] == fam), None) if fam else None
                    if fam:   # member of an existing family: only its (unlocked) primary may add members
                        if not prim or not is_primary(prim): raise BadRequest("unknown family")
                        if current_profile() != prim["id"] or not self._unlocked(prim): raise BadRequest("only the family's primary profile can add members")
                    base = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("-") or "p"
                    pid, k = base, 2
                    while pid in [x["id"] for x in prs]: pid = f"{base}-{k}"; k += 1
                    entry = {"id": pid, "name": name, "emoji": v_str(d.get("emoji", "🛒"), 4)}
                    if prim: entry["family"] = prim["id"]
                    if re.search(r"[<>&\"'`]", entry["emoji"]): raise BadRequest("emoji must not contain markup")
                    prs.append(entry)
                    save_profiles(prs)
                    if prim:   # members start with the family's postcode, car and travel data (no rebuild needed)
                        import shutil
                        src = os.path.join(PROFILES_DIR, prim["id"], "settings.json"); dst_dir = os.path.join(PROFILES_DIR, pid)
                        os.makedirs(dst_dir, exist_ok=True)
                        if os.path.exists(src): shutil.copy(src, os.path.join(dst_dir, "settings.json"))
                        set_profile(pid)
                        return self._json({"profiles": self._profiles_info(), "id": pid})
                    set_profile(pid)
                    zips = str(d.get("zips", ""))[:5]
                    if re.fullmatch(r"\d{5}", zips):
                        st = load_settings(); st["zips"] = zips; st["home_zips"] = zips; save_settings(st)
                        def setup(pid=pid, zips=zips):   # slow parts (OSM lookup, offer search) run in the background
                            set_profile(pid)
                            try:
                                tp = build_travel_profile(zips); core.update_settings(lambda s: s.setdefault("travel", {}).__setitem__(zips, tp))
                            except Exception as e: print("profile travel build failed:", e)
                            try: run_price_search(load_items())
                            except Exception as e: print("profile first search failed:", e)
                        threading.Thread(target=setup, daemon=True).start()
                    return self._json({"profiles": self._profiles_info(), "id": pid})
                if d.get("join"):
                    if self._throttled(): return
                    pin = str(d.get("pin", ""))[:32]
                    for x in prs:
                        if is_primary(x) and x.get("pin_hash") and pin_matches(x, pin):
                            auth_ok(self._client())
                            if not x["pin_hash"].startswith("pbkdf2$"):      # upgrade legacy hash in place
                                x["pin_hash"] = pin_hash(x["id"], pin); save_profiles(prs)
                            return self._json({"token": profile_token(x), "family": x["id"]})
                    auth_fail(self._client()); auth_fail("*global*"); time.sleep(1.0); return self._json({"error": "wrong PIN"}, 401)
                if d.get("unlock"):
                    pr = next((x for x in prs if x["id"] == str(d["unlock"])), None)
                    if self._throttled(): return
                    if not pr:   # same answer and same cost as a wrong PIN – no profile-id enumeration
                        auth_fail(self._client()); auth_fail("*global*"); time.sleep(1.0); return self._json({"error": "wrong PIN"}, 401)
                    if not pr.get("pin_hash"): return self._json({"token": ""})
                    pin = str(d.get("pin", ""))[:32]
                    if pin_matches(pr, pin):
                        auth_ok(self._client())
                        if not pr["pin_hash"].startswith("pbkdf2$"):
                            pr["pin_hash"] = pin_hash(pr["id"], pin); save_profiles(prs)
                        return self._json({"token": profile_token(pr)})
                    auth_fail(self._client()); auth_fail("*global*"); time.sleep(1.0); return self._json({"error": "wrong PIN"}, 401)
                if d.get("setpin"):
                    pr = next((x for x in prs if x["id"] == str(d["setpin"])), None)
                    if not pr: raise BadRequest("unknown profile")
                    if not self._can_manage(pr, prs): raise BadRequest("unlock first")
                    pin = re.sub(r"\D", "", str(d.get("pin", "")))[:12]
                    if pin and is_primary(pr) and any(is_primary(x) and x["id"] != pr["id"] and x.get("pin_hash") and pin_matches(x, pin) for x in prs):
                        raise BadRequest("another family already uses this PIN – choose a different one")
                    if pin: pr["pin_hash"] = pin_hash(pr["id"], pin)
                    else: pr.pop("pin_hash", None)
                    save_profiles(prs)
                    return self._json({"profiles": self._profiles_info(), "token": profile_token(pr) if pin else ""})
                if d.get("rename"):
                    for x in prs:
                        if x["id"] == str(d["rename"]):
                            if not self._can_manage(x, prs): raise BadRequest("not allowed")
                            if d.get("name"): x["name"] = v_str(d["name"], 40, allow_empty=False)
                            if d.get("emoji"):
                                x["emoji"] = v_str(d["emoji"], 4)
                                if re.search(r"[<>&\"'`]", x["emoji"]): raise BadRequest("emoji must not contain markup")
                    save_profiles(prs); return self._json({"profiles": self._profiles_info()})
                if d.get("delete"):
                    did = str(d["delete"])
                    victim = next((x for x in prs if x["id"] == did), None)
                    if not victim: raise BadRequest("unknown profile")
                    if not self._can_manage(victim, prs): raise BadRequest("not allowed")
                    gone = [x["id"] for x in prs if x["id"] == did or (is_primary(victim) and family_id(x) == did)]
                    if len(prs) - len(gone) < 1: raise BadRequest("last profile")
                    prs = [x for x in prs if x["id"] not in gone]
                    save_profiles(prs)
                    import shutil
                    for g in gone:
                        dd = os.path.join(PROFILES_DIR, re.sub(r"[^a-z0-9_-]", "", g))
                        if g and os.path.isdir(dd): shutil.rmtree(dd, ignore_errors=True)
                    return self._json({"profiles": self._profiles_info()})
            raise BadRequest("unknown profile action")
        if p == "/api/items/merge":    # duplicates: keep one item, drop the others (history stays by name)
            d = self._body()
            keep = v_int(d.get("keep")); drop = {v_int(x) for x in (d.get("drop") or [])[:20]}
            k = next((i for i in items if i["id"] == keep), None)
            if not k: raise BadRequest("unknown item")
            for i in items:
                if i["id"] in drop and i.get("checked"): k["checked"] = True
            items = [i for i in items if i["id"] not in drop]
            save_items(items)
            c = load_cache()
            for x in drop: c.get("results", {}).pop(str(x), None)
            save_cache(c)
            return self._json(items)
        if p == "/api/items/bulk":    # {ids:[...], checked:bool} – one request instead of one per item
            d = self._body()
            ids = {int(x) for x in (d.get("ids") or [])[:MAX_ITEMS] if str(x).isdigit()}
            chk = bool(d.get("checked"))
            for i in items:
                if i["id"] in ids:
                    i["checked"] = chk
                    if not chk: i.pop("tag", None)   # recipe tag is only meaningful while it is on the list
            save_items(items)
            return self._json(items)
        if p == "/api/receipt":       # v42: {photo: dataURL (≤ ~1 MB), candidates:[{id,name}]} -> {id}; OCR runs in the background
            d = self._body(limit=RECEIPT_MAX_BODY)
            try: jid = receipt.start_job(d.get("photo"), d.get("candidates"))
            except ValueError as e: raise BadRequest(str(e))
            return self._json({"id": jid, "ok": True})
        if p == "/api/receipt/status":   # {id} -> {state: pending|done|error|unknown, result}
            d = self._body()
            return self._json(receipt.job_status(d.get("id", "")))
        if p == "/api/receipt/learn":    # {map: {receipt name: item name}} – remembered for the next receipt
            d = self._body()
            mp = d.get("map")
            if not isinstance(mp, dict) or len(mp) > 200: raise BadRequest("map must be an object")
            return self._json({"ok": True, "n": receipt.learn(mp)})
        if p == "/api/history":       # trip log: {stores:[..], lines:[{name,price,store,bought}], km, fuel, note}
            d = self._body()
            hist = load_history()
            if d.get("_delete"):
                hist = [h for h in hist if h.get("id") != str(d["_delete"])[:40]]
                save_history(hist); return self._json(hist)
            lines = []
            for ln in (d.get("lines") or [])[:300]:
                if not isinstance(ln, dict): continue
                try: pr = round(float(ln.get("price") or 0), 2)
                except (TypeError, ValueError): pr = 0.0
                lines.append({"name": str(ln.get("name", ""))[:80], "price": max(0.0, min(pr, 9999)), "store": str(ln.get("store", ""))[:60],
                              "bought": bool(ln.get("bought", True)), "cur": "USD" if ln.get("cur") == "USD" else "EUR"})
            def num(k, mx):
                try: return max(0.0, min(float(d.get(k) or 0), mx))
                except (TypeError, ValueError): return 0.0
            goods = round(sum(l["price"] for l in lines if l["bought"] and l["cur"] == "EUR"), 2)
            trip = {"id": f"{int(time.time())}-{random.randint(100, 999)}", "ts": time.strftime("%Y-%m-%d %H:%M"),
                    "stores": [str(x)[:60] for x in (d.get("stores") or [])[:8]], "lines": lines, "goods": goods,
                    "usd": round(sum(l["price"] for l in lines if l["bought"] and l["cur"] == "USD"), 2),
                    "km": round(num("km", 2000), 1), "fuel": round(num("fuel", 500), 2), "saved": round(num("saved", 5000), 2),
                    "zip": first_zip(), "note": str(d.get("note", ""))[:200], "receipt": bool(d.get("receipt"))}
            if d.get("paid") is not None:                      # receipt total (what you really paid)
                try: trip["paid"] = round(max(0.0, min(float(d["paid"]), 99999)), 2)
                except (TypeError, ValueError): raise BadRequest("paid must be a number")
            hist.append(trip); hist = hist[-500:]
            save_history(hist)
            if isinstance(d.get("aisle"), dict): learn_aisle(d["aisle"])
            record_prices(trip)
            learn_usual_prices(items, hist)
            return self._json(hist)
        if p == "/api/settings":
            d = self._body()
            st = load_settings()
            if "home_zips" in d:                 # "make this my home" (Settings → Location)
                z = v_str(d["home_zips"], 80)
                if not re.fullmatch(r"\d{5}(\s*,\s*\d{5}){0,7}", z):
                    raise BadRequest("postcode must be 5 digits")
                st["home_zips"] = z
                if "zips" not in d: d["zips"] = z
            if "zips" in d:
                z = v_str(d["zips"], 80)
                if not re.fullmatch(r"\d{5}(\s*,\s*\d{5}){0,7}", z):
                    raise BadRequest("postcode must be 5 digits")
                st["zips"] = z
                first = current_zips_from(z)[0]
                if st.get("radius") and f"{first}:{st['radius']}" not in st.get("radius_sets", {}):
                    bg(_radius_job, first, st["radius"])
                bg(refresh_catalog, [first])
                if not st.get("home_zips"): st["home_zips"] = z          # first postcode ever entered = home
                if first not in st.get("travel", {}):
                    def _travel_job(z=first):
                        try:
                            tp = build_travel_profile(z)
                            def put(s): s.setdefault("travel", {})[z] = tp; s["travel"] = dict(list(s["travel"].items())[-12:])   # keep the last 12 places
                            core.update_settings(put)
                        except Exception as e: print("travel profile failed:", e)
                    bg(_travel_job)
            if "radius" in d:
                km = int(d["radius"]) if str(d["radius"]).isdigit() else 0
                if km not in (0, 15, 25, 40): raise BadRequest("radius must be 0/15/25/40")
                st["radius"] = km
                base = first_zip()
                if km and f"{base}:{km}" not in st.get("radius_sets", {}):
                    bg(_radius_job, base, km)
            if "extra_zips" in d:
                ez = d["extra_zips"]
                if isinstance(ez, str): ez = re.split(r"[,\s;]+", ez)
                if not isinstance(ez, list): raise BadRequest("extra_zips must be a list")
                ez = [str(z).strip() for z in ez if re.fullmatch(r"\d{5}", str(z).strip())][:4]
                st["extra_zips"] = ez
                bg(refresh_catalog, None, False)
            if "hidden_stores" in d:
                hs = d["hidden_stores"]
                if not isinstance(hs, list): raise BadRequest("hidden_stores must be a list")
                st["hidden_stores"] = [v_str(x, 40) for x in hs if isinstance(x, str) and x.strip()][:80]
            if "store" in d and "enabled" in d:                      # single toggle from Settings → Läden
                name = v_str(d["store"], 40, allow_empty=False)
                cur = [x for x in st.get("hidden_stores", []) if x != name]
                if not d["enabled"]: cur.append(name)
                st["hidden_stores"] = cur[:80]
            if "staples" in d:                    # pantry staples: list of item ids shown as a quick "we're out" strip
                ids = d["staples"]
                if not isinstance(ids, list): raise BadRequest("staples must be a list")
                st["staples"] = [int(x) for x in ids if isinstance(x, int) and 0 < x < 10**9][:60]
            if "expert_branch" in d:             # expert.de branch slug, e.g. "wittlich" (from the branch URL)
                b = v_str(d["expert_branch"], 40).strip().lower().strip("/")
                if b and not re.fullmatch(r"[a-z0-9-]{2,40}", b): raise BadRequest("branch: letters/digits/dashes only")
                st["expert_branch"] = b
                if b: bg(refresh_catalog)
            if "sources" in d:
                sd = d["sources"]
                if not isinstance(sd, dict): raise BadRequest("sources must be an object")
                cur = st.get("sources", {})
                st["sources"] = {k: bool(sd.get(k, cur.get(k, True))) for k in EXTRA_SOURCES}
                if any(st["sources"].values()): bg(refresh_catalog)
            if "fuel" in d:
                fd = d["fuel"]
                if not isinstance(fd, dict): raise BadRequest("fuel must be an object")
                tz = travel_zip()
                travel_prof = st.get("travel", {}).get(tz) if tz else None
                f = travel_prof if travel_prof else st.get("fuel", {})
                if travel_prof:   # consumption / price are global, not per place
                    g = st.get("fuel", {})
                    if "consumption" in fd: g["consumption"] = v_num(fd["consumption"], 1, 30, allow_none=False)
                    if "price_manual" in fd: g["price_manual"] = v_num(fd["price_manual"], 0.5, 5)
                    if "fuel_type" in fd: g["fuel_type"] = fd["fuel_type"] if fd["fuel_type"] in FUEL_TYPES else "diesel"
                    st["fuel"] = g
                if "consumption" in fd: f["consumption"] = v_num(fd["consumption"], 1, 30, allow_none=False)
                if "fuel_type" in fd:
                    f["fuel_type"] = fd["fuel_type"] if fd["fuel_type"] in FUEL_TYPES else "diesel"
                    c = load_cache(); c.pop("diesel", None); save_cache(c)    # cached price belongs to the old fuel type
                if "price_manual" in fd: f["price_manual"] = v_num(fd["price_manual"], 0.5, 5)
                if "towns" in fd:
                    if not isinstance(fd["towns"], dict): raise BadRequest("towns must be an object")
                    tw = f.get("towns", {})
                    for k, v in list(fd["towns"].items())[:30]:
                        tw[v_str(k, 40, allow_empty=False)] = v_num(v, 0, 500, allow_none=False)
                    f["towns"] = tw
                if "stores" in fd:
                    if not isinstance(fd["stores"], dict): raise BadRequest("stores must be an object")
                    sm = f.get("stores", {})
                    for k, v in list(fd["stores"].items())[:60]:
                        sm[v_str(k, 60, allow_empty=False)] = v_str(v, 40, allow_empty=False)
                    f["stores"] = sm
                if not travel_prof: st["fuel"] = f
            if d.get("rebuild_travel"):
                tz = travel_zip()
                if tz:
                    st.setdefault("travel", {})[tz] = build_travel_profile(tz)
            save_settings(st)
            return self._json({"zips": ",".join(current_zips()), "fuel": fuel_settings()})
        if p == "/api/recipes":
            d = self._body()
            pl = load_plan()
            if pl.get("week") != iso_week():      # new week: start fresh, keep nothing stale
                pl = {"week": iso_week(), "shown": [], "selected": [], "migrated": False, "portions": pl.get("portions", 4)}
            valid_ids = {r["id"] for r in all_recipes()}
            if "hide" in d:   # per-profile: remove a default recipe from this household's catalog
                hid = set(pl.get("hidden", [])); hid.add(v_str(d["hide"], 40, allow_empty=False)); pl["hidden"] = sorted(hid)
                pl["shown"] = [x for x in pl["shown"] if x not in hid]; pl["selected"] = [x for x in pl["selected"] if x not in hid]
            if d.get("unhide_all"):
                pl["hidden"] = []
            if "portions" in d:
                pl["portions"] = v_int(d["portions"], 1, 12)
            if "selected" in d:
                pl["selected"] = [x for x in v_list_str(d["selected"]) if x in valid_ids]
            if d.get("suggest") is True:
                n = v_int(d.get("n", 5), 1, 10)
                deals = ingredient_deals(force=bool(d.get("force")))
                ranked = score_recipes(deals, pl.get("portions", 4))
                keep = [i for i in pl["shown"] if i in pl["selected"]]
                exclude = set(pl["shown"]) | set(pl.get("rejected", []))
                if d.get("more"):   # regenerate: keep checked, swap the rest for next-best
                    pl.setdefault("rejected", []).extend(i for i in pl["shown"] if i not in pl["selected"])
                    exclude = set(pl["shown"]) | set(pl["rejected"])
                else:
                    keep = []; pl["rejected"] = []; exclude = set()
                fresh = [r["id"] for r in ranked if r["id"] not in exclude and r["id"] not in keep]
                if len(fresh) < n - len(keep):   # catalog exhausted: recycle rejected ones
                    pl["rejected"] = []
                    fresh = [r["id"] for r in ranked if r["id"] not in keep]
                pl["shown"] = keep + fresh[: max(0, n - len(keep))]
                pl["migrated"] = False
                pl["ranked_ts"] = time.strftime("%Y-%m-%d %H:%M")
                pl["deals_ts"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(read_json(P(ING_CACHE_FILE), {}).get("ts", 0)))
            save_plan(pl)
            if d.get("suggest") is True or ing_cache_fresh():
                deals = ingredient_deals() if os.path.exists(P(ING_CACHE_FILE)) else {}
                warming = False
            else:   # stale: answer immediately with the last data and refresh in the background
                deals = _ing_cache().get("data", {}); warm_ingredient_deals(); warming = True
            by_id = {r["id"]: r for r in score_recipes(deals or {}, pl.get("portions", 4))}   # no deals yet: still list (own) recipes at usual prices
            return self._json({"plan": pl, "recipes": [by_id[i] for i in pl["shown"] if i in by_id],
                               "catalog": len(all_recipes()), "hidden": len(pl.get("hidden", [])), "warming": warming or _ing_warming.get(current_profile(), False),
                               "deals_ts": time.strftime("%Y-%m-%d %H:%M", time.localtime(_ing_cache().get("ts", 0))) if _ing_cache() else None})
        if p == "/api/recipes/import":
            d = self._body()
            url = v_str(d.get("url"), 500, allow_empty=False)
            r, report = import_recipe(url)
            pl = load_plan()
            if pl.get("week") != iso_week():
                pl = {"week": iso_week(), "shown": [], "selected": [], "migrated": False, "portions": pl.get("portions", 4)}
            pl["shown"] = [r["id"]] + [x for x in pl.get("shown", []) if x != r["id"]]
            save_plan(pl)
            try:
                deals = ingredient_deals()   # fetch deals for any new ingredient keys
            except Exception:
                deals = {}
            scored = {x["id"]: x for x in score_recipes(deals, pl.get("portions", 4))} if deals else {}
            return self._json({"ok": True, "id": r["id"], "name": r["de"], "report": report, "recipe": scored.get(r["id"]),
                               "n_mapped": sum(1 for x in report if x["status"] == "mapped"), "n_new": sum(1 for x in report if x["status"] == "new"),
                               "n_pantry": sum(1 for x in report if x["status"] == "pantry")})
        if p == "/api/recipes/custom":            # in-app recipe builder (create / edit)
            d = self._body()
            r, report = save_manual_recipe(d)
            pl = load_plan()
            if pl.get("week") != iso_week():
                pl = {"week": iso_week(), "shown": [], "selected": [], "migrated": False, "portions": pl.get("portions", 4)}
            pl["shown"] = [r["id"]] + [x for x in pl.get("shown", []) if x != r["id"]]
            save_plan(pl)
            return self._json({"id": r["id"], "name": r["de"], "n_mapped": sum(1 for x in report if x["status"] == "mapped"),
                               "n_new": sum(1 for x in report if x["status"] == "new"), "n_pantry": sum(1 for x in report if x["status"] == "pantry"), "report": report})
        if p == "/api/devices":              # rename / revoke one phone / log out everywhere (keeps this device)
            d = self._body(); tok = self._token()
            if d.get("all"):
                n = sessions.revoke_all(tok); return self._json({"ok": True, "revoked": n})
            sid = v_str(d.get("id"), 20, allow_empty=False)
            if "name" in d: return self._json({"ok": sessions.rename(sid, v_str(d["name"], 40))})
            if sid == sessions.sid_of(tok): raise BadRequest("use logout for this device")
            return self._json({"ok": sessions.revoke(sid)})
        if p == "/api/deals/mark":            # swipe on an ad: hide / unhide / pin / unpin (shared by the household)
            d = self._body()
            return self._json({"ok": True, "marks": mark_deal(v_str(d.get("id"), 40, allow_empty=False), v_str(d.get("action"), 10))})
        if p == "/api/shops":
            d = self._body()
            act = v_str(d.get("action", "add"), 10)
            try:
                if act == "add":
                    r = tracked("geocode", add_shop, d.get("shop") or {})
                elif act == "update":
                    r = tracked("geocode", update_shop, v_str(d.get("id"), 20, allow_empty=False), d.get("shop") or {})
                elif act == "delete":
                    r = delete_shop(v_str(d.get("id"), 20, allow_empty=False))
                elif act == "suggest":   # add all suggestions in one go (geocoded in the background)
                    r = [add_shop(s, geocode=False) for s in suggestions_for((current_zips_from(home_zips()) or [""])[0]) if s["name"] not in {x["name"] for x in list_shops()}]
                    def _geo():
                        for s in r:
                            try: update_shop(s["id"], {}, geocode=True)
                            except Exception as e: print("shop bg geocode failed:", e)
                    bg(_geo)
                else:
                    raise BadRequest("bad action")
            except BadRequest as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True, "result": r})
        if p == "/api/recipes/custom_delete":
            d = self._body()
            rid = v_str(d.get("id"), 40, allow_empty=False)
            custom = [c for c in load_custom_recipes() if c["id"] != rid]
            save_custom_recipes(custom)
            pl = load_plan()
            pl["shown"] = [x for x in pl.get("shown", []) if x != rid]; pl["selected"] = [x for x in pl.get("selected", []) if x != rid]
            save_plan(pl)
            return self._json({"ok": True})
        if p == "/api/recipes/migrate":
            pl = load_plan()
            deals = ingredient_deals() if ing_cache_fresh() or not _ing_cache().get("data") else _ing_cache()["data"]   # never block on a stale cache
            if not ing_cache_fresh(): warm_ingredient_deals()
            by_id = {r["id"]: r for r in score_recipes(deals, pl.get("portions", 4))}
            need = {}   # ingredient key -> total amount
            tags = {}   # ingredient key -> recipe names
            for rid in pl["selected"]:
                r = by_id.get(rid, {})
                for ing in r.get("ings", []):
                    need[ing["key"]] = need.get(ing["key"], 0) + ing["amount"]
                    tags.setdefault(ing["key"], []).append(r.get("de") or rid)
            recent = recently_bought(days=7)
            added, updated = [], []
            nid = max([i["id"] for i in items] + [0])
            for key, amt in need.items():
                q, u_price, unit, size = ING[key]
                name = q.split(" -")[0]
                amt_txt = (f"{amt*1000:.0f} g" if unit == "kg" and amt < 1 else f"{amt:g} kg" if unit == "kg"
                           else f"{amt*1000:.0f} ml" if unit == "l" and amt < 1 else f"{amt:g} l" if unit == "l" else f"{amt:g} Stk")
                hit = next((i for i in items if i.get("recipe_key") == key or i["query"].lower() == q.lower()
                            or i["name"].lower() == name.lower()), None)
                tag = " + ".join(dict.fromkeys(tags.get(key, [])))[:60]
                if hit:
                    hit["checked"] = True; hit["qty"] = amt_txt; hit["recipe_key"] = key; hit["tag"] = tag; updated.append(hit["name"])
                else:
                    nid += 1
                    items.append({"id": nid, "name": name, "query": q, "qty": amt_txt, "size": size, "checked": True,
                                  "cat": "local", "price": round(u_price * parse_size(size)[0], 2) if parse_size(size) else None,
                                  "price_est": True, "recipe_key": key, "from_recipe": True, "tag": tag})
                    added.append(name)
            save_items(items)
            pl["migrated"] = True; pl["migrated_ts"] = time.strftime("%Y-%m-%d %H:%M"); save_plan(pl)
            # price the new items right away
            new_ids = [i["id"] for i in items if i.get("from_recipe") and str(i["id"]) not in load_cache().get("results", {})]
            if new_ids:
                bg(run_price_search, [i for i in items if i["id"] in new_ids])
            leftovers = [{"name": n, "days": d} for n, d in recent.items() if any(n.lower() == x.lower() for x in added + updated)]
            return self._json({"added": added, "updated": updated, "plan": pl, "leftovers": leftovers})
        if p == "/api/catalog/refresh":        # retry a failed/stale catalog build in the background
            force = bool((self._body() or {}).get("force"))
            key = current_profile() + (":force" if force else "")
            with _lock:
                last = _refresh_last.get(key, 0); now = time.time()
                if _catalog_building or now - last < (600 if force else 60):     # one forced rescrape per 10 min, one retry per minute
                    return self._json({"ok": False, "busy": True, "retry": int((600 if force else 60) - (now - last))})
                _refresh_last[key] = now
            _catalog_errors.clear(); bg(refresh_catalog, None, force)
            return self._json({"ok": True})
        if p == "/api/diesel":
            c = load_cache()
            price, n = fetch_diesel_price()
            c["diesel"] = {"price": price, "n": n, "updated": time.strftime("%Y-%m-%d %H:%M"), "source": diesel_source()}
            save_cache(c)
            return self._json(c["diesel"])
        if p == "/api/search":
            d = self._body()
            ids = d.get("ids")
            if ids is not None:
                if not isinstance(ids, list): raise BadRequest("ids must be a list")
                ids = [v_int(x) for x in ids[:MAX_ITEMS]]
            sel = [i for i in items if not ids or i["id"] in ids]
            return self._json(slim_cache(run_price_search(sel)))
        self._json({"error": "not found"}, 404)

    def log_message(self, fmt, *a):
        self.log_line(fmt % a)

    @staticmethod
    def log_line(text):
        path = os.path.join(DATA_ROOT, "access.log")
        try:
            if os.path.exists(path) and os.path.getsize(path) > 1_000_000:
                os.replace(path, path + ".1")          # keep one rotated copy
            with open(path, "a", encoding="utf-8", errors="replace") as f:
                line = redact_log_line(text)
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line[:300] + "\n")
        except OSError:
            pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    if DEMO:
        import demo; demo.seed()
        print("DEMO MODE: sample household in demo_data/ (delete the folder to reset), no PIN, no network jobs")
    host = bind_address(APP_PIN, DEMO)
    if APP_PIN: status = "  [PIN protected]"
    elif DEMO: status = "  [demo – no PIN]"
    elif host in ("127.0.0.1", "localhost", "::1"): status = "  [no APP_PIN -> localhost only. Set APP_PIN=<4-32 chars> to allow phones on the network]"
    else: status = "  [WARNING: no PIN and BIND set – anyone who can reach this port can read and edit everything]"
    print(f"Einkaufsliste on http://{host}:{port}" + status)
    if os.environ.get("SL_NO_BACKGROUND") != "1":     # tests start the server without network jobs
        threading.Thread(target=scheduler, daemon=True).start()
        threading.Thread(target=nightly_backup, daemon=True).start()
    else:
        print("background jobs disabled (SL_NO_BACKGROUND=1)")
    class Server(ThreadingHTTPServer):
        address_family = socket.AF_INET6 if ":" in host else socket.AF_INET   # BIND=:: / fd7a:… work too (v43 review)
        daemon_threads = True
        request_queue_size = 32
        _slots = threading.BoundedSemaphore(int(os.environ.get("SL_MAX_WORKERS", "24")))   # v42: bounded worker pool – no thread per connection without limit
        def process_request(self, request, client_address):
            if not self._slots.acquire(timeout=float(os.environ.get("SL_ADMIT_TIMEOUT", "10"))):   # all workers busy that long: fail fast instead of piling up threads
                try:
                    request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nRetry-After: 5\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                except OSError: pass
                self.shutdown_request(request); return
            try: super().process_request(request, client_address)
            except Exception: self._slots.release(); raise
        def process_request_thread(self, request, client_address):
            try: super().process_request_thread(request, client_address)
            finally: self._slots.release()
        def handle_error(self, request, client_address):   # dropped/half-open connections are not worth a stack trace
            import sys as _s
            et, ev = _s.exc_info()[:2]
            if issubclass(et, (TimeoutError, ConnectionError, BrokenPipeError, socket.timeout)):
                print(f"connection dropped ({client_address[0]}): {et.__name__}"); return
            super().handle_error(request, client_address)
    Server((host, port), H).serve_forever()

