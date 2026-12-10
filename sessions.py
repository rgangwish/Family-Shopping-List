"""Per-device sessions.  Every successful PIN login mints its own token (sid.sig); the server keeps a small table
sessions.json {sid: {name, ua, created, seen}} so single phones can be logged out from Settings → Devices.
The pre-v40 shared token (one HMAC of PIN + secret for everybody) is still accepted until "log out all devices"
is pressed once – then only per-device tokens work and old installs have to enter the PIN again."""
import hashlib, hmac, json, os, re, secrets, threading, time
from core import HERE, DATA_ROOT, SERVER_SECRET, read_json, write_json

SESSIONS_FILE = os.path.join(DATA_ROOT, "sessions.json")
MAX_SESSIONS = 60
SESSION_DAYS = int(os.environ.get("SESSION_DAYS", "365"))        # absolute lifetime – the PIN has to be typed again after a year
SESSION_IDLE_DAYS = int(os.environ.get("SESSION_IDLE_DAYS", "90"))   # a phone not seen for three months is signed out


def _age_days(stamp):
    try: return (time.time() - time.mktime(time.strptime(stamp, "%Y-%m-%d %H:%M"))) / 86400
    except (TypeError, ValueError): return 10**6


def expired(entry):
    return _age_days(entry.get("created", "")) > SESSION_DAYS or _age_days(entry.get("seen", "")) > SESSION_IDLE_DAYS
_lock = threading.Lock()
_seen_flush = {}   # sid -> last persisted "seen" (avoid a disk write per request)


def _load():
    d = read_json(SESSIONS_FILE, None) or {}
    return d if isinstance(d, dict) else {}


def _save(d):
    write_json(SESSIONS_FILE, d, indent=1)


def _sig(sid):
    return hmac.new(SERVER_SECRET, b"device-session:" + sid.encode(), hashlib.sha256).hexdigest()[:32]


def device_name(ua):
    ua = ua or ""
    dev = "iPhone" if "iPhone" in ua else "iPad" if "iPad" in ua else "Android" if "Android" in ua else \
          "Windows" if "Windows" in ua else "Mac" if "Macintosh" in ua else "Linux" if "Linux" in ua else "Gerät"
    br = "Safari" if "Safari" in ua and "Chrome" not in ua and "CriOS" not in ua else "Firefox" if "Firefox" in ua or "FxiOS" in ua \
         else "Edge" if "Edg" in ua else "Chrome" if "Chrome" in ua or "CriOS" in ua else "Browser"
    if "standalone" in ua.lower(): br = "App"
    return f"{dev} · {br}"


def mint(ua=""):
    """New session for a device that just entered the PIN. Returns the token."""
    sid = secrets.token_urlsafe(9)
    with _lock:
        d = _load()
        d.setdefault("_sessions", {})[sid] = {"name": device_name(ua)[:40], "ua": (ua or "")[:160],
                                              "created": time.strftime("%Y-%m-%d %H:%M"), "seen": time.strftime("%Y-%m-%d %H:%M")}
        s = d["_sessions"]
        if len(s) > MAX_SESSIONS:   # drop the least recently seen
            for k in sorted(s, key=lambda k: s[k].get("seen", ""))[:len(s) - MAX_SESSIONS]: s.pop(k, None)
        _save(d)
    return f"{sid}.{_sig(sid)}"


def check(token):
    """True when token is a live per-device session; updates 'seen' (throttled)."""
    if not token or "." not in token:
        return False
    sid, _, sig = token.partition(".")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,20}", sid) or not hmac.compare_digest(sig, _sig(sid)):
        return False
    d = _load()
    e = d.get("_sessions", {}).get(sid)
    if not e:
        return False
    if expired(e):                                 # v42: absolute + inactivity expiry
        with _lock:
            d = _load(); d.get("_sessions", {}).pop(sid, None); _save(d)
        return False
    now = time.time()
    if now - _seen_flush.get(sid, 0) > 600:
        _seen_flush[sid] = now
        with _lock:
            d = _load()
            if sid in d.get("_sessions", {}):
                d["_sessions"][sid]["seen"] = time.strftime("%Y-%m-%d %H:%M"); _save(d)
    return True


def legacy_allowed():
    return not _load().get("legacy_disabled")


def sid_of(token):
    return token.partition(".")[0] if token and "." in token else ""


def list_sessions(current_token=""):
    cur = sid_of(current_token)
    s = _load().get("_sessions", {})
    return [{"id": k, "name": v.get("name", ""), "created": v.get("created", ""), "seen": v.get("seen", ""), "current": k == cur}
            for k, v in sorted(s.items(), key=lambda kv: kv[1].get("seen", ""), reverse=True)]


def rename(sid, name):
    with _lock:
        d = _load()
        if sid in d.get("_sessions", {}):
            d["_sessions"][sid]["name"] = re.sub(r"\s+", " ", str(name)).strip()[:40] or d["_sessions"][sid]["name"]; _save(d); return True
    return False


def revoke(sid):
    with _lock:
        d = _load()
        ok = d.get("_sessions", {}).pop(sid, None) is not None
        _save(d)
    return ok


def revoke_all(keep_token=""):
    """Log out every device except the caller; also retires the old shared token for good."""
    keep = sid_of(keep_token)
    with _lock:
        d = _load()
        s = d.get("_sessions", {})
        d["_sessions"] = {k: v for k, v in s.items() if k == keep}
        d["legacy_disabled"] = True
        _save(d)
    return len(s) - len(d["_sessions"])
