#!/usr/bin/env python3
"""Invite-only public access (SL_INVITE_ONLY=1): outside requests get 404, invited devices get in, revocation works.
Outside/inside is simulated via X-Forwarded-For from a loopback peer – exactly how Tailscale serve/funnel delivers it."""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_e2e import make_sandbox, free_port, PIN

OUT = {"X-Forwarded-For": "203.0.113.9"}      # public address (TEST-NET-3 – must NOT count as private)
IN = {"X-Forwarded-For": "100.101.102.103"}   # Tailscale address
results = []


def check(name, cond, info=""):
    results.append((name, bool(cond))); print(("  ok   " if cond else "  FAIL ") + name + (f"  [{info}]" if info and not cond else ""))


def req(base, path, headers=None, method="GET", data=None, cookies=None):
    h = dict(headers or {})
    if cookies: h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
    if isinstance(data, dict) and path.startswith("/api/"):
        data = json.dumps(data).encode(); h["Content-Type"] = "application/json"
    elif data is not None:
        data = urllib.parse.urlencode(data).encode(); h["Content-Type"] = "application/x-www-form-urlencoded"
    r = urllib.request.Request(base + path, headers=h, method=method, data=data)
    try:
        resp = urllib.request.urlopen(r, timeout=20); return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None


def setcookies(headers):
    out = {}
    for sc in headers.get_all("Set-Cookie") or []:
        k, _, v = sc.split(";")[0].partition("="); out[k] = v
    return out


def main():
    urllib.request.install_opener(urllib.request.build_opener(NoRedirect))
    tmp, app = make_sandbox()
    port = free_port(); base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, APP_PIN=PIN, PORT=str(port), SL_NO_BACKGROUND="1", SL_INVITE_ONLY="1", PYTHONUNBUFFERED="1")
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=app, env=env, stdout=open(os.path.join(app, "server.out"), "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try: urllib.request.urlopen(base + "/api/auth", timeout=0.3); break
            except urllib.error.HTTPError: break
            except Exception: time.sleep(0.1)
        print("invite-only gate")
        for p in ("/", "/setup", "/sw.js", "/static/app.js", "/api/auth", "/api/boot", "/invite", "/join/bogus"):
            st, _, body = req(base, p, OUT)
            check(f"outside {p} -> 404", st == 404 and body == b"Not found", st)
        st, _, _ = req(base, "/api/items", OUT, method="POST", data={"x": "1"}); check("outside POST -> 404", st == 404, st)
        st, _, _ = req(base, "/", {**IN, "Tailscale-Funnel-Request": "?1"}); check("funnel header beats CGNAT address", st == 404, st)
        st, _, _ = req(base, "/", IN); check("inside / -> 200", st == 200, st)
        st, _, _ = req(base, "/", {"X-Forwarded-For": "192.168.1.20"}); check("LAN / -> 200", st == 200, st)
        st, _, _ = req(base, "/join/whatever", IN); check("inside /join -> redirect home", st == 303, st)

        print("invite page")
        st, _, body = req(base, "/invite", IN); check("inside /invite without PIN -> login page", st == 200 and b"PIN" in body, st)
        st, h, body = req(base, "/api/login", IN, method="POST", data={"pin": PIN})   # form-encoded body, JSON equivalent is accepted too
        sess = setcookies(h).get("sl_session", ""); check("family login sets cookie", bool(sess))
        st, _, body = req(base, "/invite", IN, cookies={"sl_session": sess}); check("inside /invite with PIN -> page", st == 200 and b"/invite" in body, st)
        st, _, body = req(base, "/invite", IN, method="POST", data={"action": "new", "label": "Nachbarn"}, cookies={"sl_session": sess})
        m = re.search(rb"/join/([A-Za-z0-9]+)", body); code = m.group(1).decode() if m else ""
        check("create invite -> QR page with /join/<code>", st == 200 and code and b"<svg" in body, st)
        st, _, body = req(base, "/invite?show=" + code, IN, cookies={"sl_session": sess}); check("show existing invite again", st == 200 and code.encode() in body)
        st, _, body = req(base, "/invite", OUT, method="POST", data={"action": "new"}); check("outside cannot create invites", st == 404, st)

        print("joining")
        st, h, body = req(base, "/join/" + code, OUT); ck = setcookies(h)
        check("outside /join/<code> -> welcome + device cookie + session", st == 200 and "sl_device" in ck and "sl_session" in ck, st)
        dev = ck.get("sl_device", "")
        st, _, _ = req(base, "/", OUT, cookies={"sl_device": dev}); check("device cookie opens /", st == 200, st)
        st, _, _ = req(base, "/api/boot", OUT, cookies={"sl_device": dev, "sl_session": ck["sl_session"]}); check("device + session -> API works", st == 200, st)
        st, _, _ = req(base, "/api/boot", OUT, cookies={"sl_device": dev}); check("device without session -> 401 (family PIN still required)", st == 401, st)
        st, h, body = req(base, "/static/manifest.webmanifest", OUT, cookies={"sl_device": dev})
        su = json.loads(body).get("start_url", "") if st == 200 else ""
        check("manifest start_url carries device token", su.startswith("/?d=" + urllib.parse.quote(dev)), su)
        st, h, body = req(base, "/static/manifest.webmanifest", IN); check("inside manifest unchanged", st == 200 and json.loads(body)["start_url"] == "/?source=pwa")
        st, h, _ = req(base, "/?d=" + urllib.parse.quote(dev) + "&source=pwa", OUT); ck2 = setcookies(h)
        check("fresh cookie jar + /?d=token -> cookie re-issued + redirect", st == 303 and ck2.get("sl_device") == dev, st)
        st, h, _ = req(base, "/?d=" + urllib.parse.quote("deadbeefdeadbeef.0000"), OUT); check("bad ?d token -> 404", st == 404, st)
        st, _, _ = req(base, "/", OUT, cookies={"sl_device": "deadbeefdeadbeef.000000"}); check("forged device cookie -> 404", st == 404, st)
        st2, _, _ = req(base, "/join/" + code, OUT); st3, _, _ = req(base, "/join/" + code, OUT); st4, _, _ = req(base, "/join/" + code, OUT)
        check("invite usable 3× then dead", (st2, st3, st4) == (200, 200, 404), (st2, st3, st4))

        print("revocation")
        did = dev.split(".")[0]
        st, _, _ = req(base, "/invite", IN, method="POST", data={"action": "revoke", "id": did}, cookies={"sl_session": sess}); check("revoke -> redirect", st == 303, st)
        st, _, _ = req(base, "/", OUT, cookies={"sl_device": dev}); check("revoked device -> 404", st == 404, st)
        st, _, _ = req(base, "/?d=" + urllib.parse.quote(dev), OUT); check("revoked token via ?d -> 404", st == 404, st)
        st, _, _ = req(base, "/", IN); check("inside unaffected", st == 200, st)
        acc = json.load(open(os.path.join(app, "access.json")))
        check("access.json bookkeeping", did not in acc["devices"] and code not in acc["invites"] and len(acc["devices"]) == 2)
    finally:
        proc.terminate()
        try: proc.wait(5)
        except Exception: proc.kill()
    bad = [n for n, ok in results if not ok]
    print(f"\n{len(results) - len(bad)} passed, {len(bad)} failed")
    if bad: print("FAILED:", ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
