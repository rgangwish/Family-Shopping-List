"""DEMO=1 mode: seed a throwaway household so anyone can click through the app without a PIN,
internet or real data.  Everything lives in demo_data/ next to app.py â€“ delete it to start over.

    DEMO=1 python3 app.py          # then open http://localhost:8000
"""
import json, os, shutil, time
from core import HERE, DATA_ROOT, PROFILES_DIR, PROFILES_FILE

SAMPLE_ITEMS = [
    {"id": 1, "name": "Milch", "cat": "local", "checked": True, "qty": "2", "size": "1 l", "staple": True},
    {"id": 2, "name": "Butter", "cat": "local", "checked": True, "qty": "", "size": "250 g", "staple": True},
    {"id": 3, "name": "Brot", "cat": "local", "checked": True, "qty": "1", "size": ""},
    {"id": 4, "name": "Kaffee", "cat": "local", "checked": True, "qty": "", "size": "500 g", "staple": True},
    {"id": 5, "name": "Zahnpasta", "cat": "local", "checked": False, "qty": "", "size": ""},
    {"id": 6, "name": "Nudeln", "cat": "local", "checked": True, "qty": "3", "size": "500 g", "staple": True},
    {"id": 7, "name": "Peanut Butter", "cat": "commissary", "checked": True, "qty": "", "size": ""},
]


def seed(force=False):
    os.makedirs(PROFILES_DIR, exist_ok=True)
    home = os.path.join(PROFILES_DIR, "home")
    if os.path.exists(os.path.join(home, "items.json")) and not force:
        return False
    os.makedirs(home, exist_ok=True)
    json.dump([{"id": "home", "name": "Demo-Familie", "emoji": "ðŸ ", "primary": True}], open(PROFILES_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"zips": "54534", "home_zips": "54534", "radius": 0, "lang": "de"}, open(os.path.join(home, "settings.json"), "w", encoding="utf-8"))
    json.dump(SAMPLE_ITEMS, open(os.path.join(home, "items.json"), "w", encoding="utf-8"), ensure_ascii=False)
    fx = os.path.join(HERE, "tests", "fixtures", "offers_cache.json")
    if os.path.exists(fx):                       # fake catalog, validity shifted to this week
        c = json.load(open(fx, encoding="utf-8"))
        today = time.strftime("%Y-%m-%d"); nxt = time.strftime("%Y-%m-%d", time.localtime(time.time() + 6 * 86400))
        for res in c["results"].values():
            for o in res.get("offers", []) + list(res.get("byStore", {}).values()):
                o["from"], o["to"] = today, nxt
        c["updated"] = time.strftime("%Y-%m-%d %H:%M"); c["updated_ts"] = time.time()
        json.dump(c, open(os.path.join(home, "offers_cache.json"), "w", encoding="utf-8"), ensure_ascii=False)
    hist = []
    for d, paid, goods in ((9, 41.20, 38.90), (5, 27.35, 29.10), (2, 55.00, 52.40)):
        ts = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - d * 86400))
        hist.append({"id": f"demo{d}", "ts": ts, "stores": ["Lidl"], "lines": [{"name": "Milch", "price": 0.99, "store": "Lidl", "bought": True, "cur": "EUR"}],
                     "goods": goods, "paid": paid, "usd": 0, "km": 4.2, "fuel": 0.45, "saved": 1.8, "zip": "54534", "note": "Demo"})
    json.dump(hist, open(os.path.join(home, "history.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return True


def reset():
    shutil.rmtree(DATA_ROOT, ignore_errors=True)
