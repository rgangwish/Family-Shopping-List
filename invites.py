"""Invite-only public access (SL_INVITE_ONLY=1).

Model
-----
* Requests from "inside" – LAN, the Tailscale network (100.64/10) or loopback – are trusted as before.
* Requests from the open internet (e.g. via `tailscale funnel`) get an empty 404 for *everything*
  unless the browser presents a valid device cookie `sl_device`.
* Device cookies are handed out exactly once per use of an invite code: `/join/<code>`.
  Invite codes are created on the `/invite` page by someone who is already inside and knows the
  family PIN; they expire (default 48 h) and have a limited number of uses (default 3).
* Devices are listed on `/invite` and can be revoked there at any time.
* For home-screen apps (iOS keeps a separate cookie jar) the manifest's start_url carries the
  device token once (`/?d=<token>`), so the installed app re-acquires its cookie on first start.

Storage: access.json next to the app (never shipped in update zips).
"""
import hashlib, hmac, ipaddress, json, os, secrets, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_ROOT = os.path.join(HERE, "demo_data") if os.environ.get("DEMO") == "1" else (os.environ.get("DATA_DIR") or HERE)
FILE = os.path.join(DATA_ROOT, "access.json")
_lock = threading.Lock()
INVITE_HOURS = int(os.environ.get("SL_INVITE_HOURS", "48"))
INVITE_USES = int(os.environ.get("SL_INVITE_USES", "3"))
MAX_DEVICES = 200
MAX_INVITES = 50


def invite_only():
    return os.environ.get("SL_INVITE_ONLY", "").lower() in ("1", "true", "yes", "on")


_INSIDE = [ipaddress.ip_network(n) for n in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16",
                                              "100.64.0.0/10",                      # Tailscale (CGNAT range)
                                              "::1/128", "fe80::/10", "fc00::/7")]  # fc00::/7 includes Tailscale's fd7a:115c:a1e0::/48


def trusted_ip(ip):
    """LAN, loopback, link-local and Tailscale addresses count as 'inside'. Explicit list – ipaddress.is_private
    would also accept documentation/test ranges, which is not what we mean."""
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
    except ValueError:
        return False
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return any(a in n for n in _INSIDE)


def _load():
    try:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("invites", {}); d.setdefault("devices", {})
            return d
    except (OSError, ValueError):
        pass
    return {"invites": {}, "devices": {}}


def _save(d):
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def _sig(secret, did):
    return hmac.new(secret, b"device:" + did.encode(), hashlib.sha256).hexdigest()[:32]


def new_invite(label="", hours=None, uses=None):
    hours = max(1, min(int(hours or INVITE_HOURS), 24 * 30)); uses = max(1, min(int(uses or INVITE_USES), 20))
    with _lock:
        d = _load()
        now = time.time()
        d["invites"] = {k: v for k, v in d["invites"].items() if v.get("exp", 0) > now and v.get("uses", 0) > 0}
        if len(d["invites"]) >= MAX_INVITES:
            raise ValueError("too many open invites")
        code = secrets.token_urlsafe(9).replace("-", "a").replace("_", "b")   # URL-/QR-friendly
        d["invites"][code] = {"label": str(label)[:40], "created": now, "exp": now + hours * 3600, "uses": uses}
        _save(d)
        return code


def redeem(secret, code, ua=""):
    """Consume one use of `code`; return the cookie value for the new device, or None."""
    code = str(code)[:40]
    with _lock:
        d = _load()
        inv = d["invites"].get(code)
        if not inv or inv.get("exp", 0) < time.time() or inv.get("uses", 0) <= 0:
            return None
        inv["uses"] -= 1
        if inv["uses"] <= 0:
            del d["invites"][code]
        if len(d["devices"]) >= MAX_DEVICES:
            return None
        did = secrets.token_hex(8)
        d["devices"][did] = {"label": inv.get("label", ""), "joined": time.time(), "last": time.time(), "ua": _short_ua(ua)}
        _save(d)
        return did + "." + _sig(secret, did)


def device_ok(secret, cookie_val):
    """Validate a device cookie: good signature *and* still present (not revoked). Touches last-seen (≤ every 10 min)."""
    if not cookie_val or "." not in cookie_val:
        return False
    did, sig = cookie_val.split(".", 1)
    if not hmac.compare_digest(sig, _sig(secret, did)):
        return False
    with _lock:
        d = _load()
        dev = d["devices"].get(did)
        if not dev:
            return False
        if time.time() - dev.get("last", 0) > 600:
            dev["last"] = time.time(); _save(d)
    return True


def revoke(did):
    with _lock:
        d = _load()
        removed = d["devices"].pop(str(did)[:40], None) is not None or d["invites"].pop(str(did)[:40], None) is not None
        if removed: _save(d)
    return removed


def rename(did, label):
    with _lock:
        d = _load()
        if did in d["devices"]:
            d["devices"][did]["label"] = str(label)[:40]; _save(d); return True
    return False


def overview():
    d = _load(); now = time.time()
    inv = [{"code": k, **v} for k, v in d["invites"].items() if v.get("exp", 0) > now and v.get("uses", 0) > 0]
    dev = [{"id": k, **v} for k, v in d["devices"].items()]
    return {"invites": sorted(inv, key=lambda x: -x["created"]), "devices": sorted(dev, key=lambda x: -x["joined"])}


def _short_ua(ua):
    ua = ua or ""
    for k, v in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux")):
        if k in ua: return v
    return "?"
