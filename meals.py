"""meals: recipe catalog, recipe import from links, ingredient deals, scoring, weekly plan."""
import json, os, re, time, threading, urllib.request, urllib.parse, urllib.error, random
import math, hmac, hashlib, secrets, html as _html
from core import *
from core import _ctx, _health_lock, _lock, _prof_lock, _search_lock
from offers import *
from offers import _build_travel_profile, _fetch_diesel_price, _get_json, _haversine, _run_price_search
# ---------- recipes ----------
from recipes import ING, RECIPES
CUSTOM_FILE = "custom_recipes.json"


BUILTIN_RECIPES = list(RECIPES)   # shared default catalog; each profile can hide entries and add its own


def load_custom_recipes():
    """Recipes imported from links for the current profile; registers their extra ingredients in ING."""
    data = read_json(P(CUSTOM_FILE), [])
    for r in data:
        for k, v in r.get("extra_ing", {}).items():
            ING.setdefault(k, tuple(v))
    return data


def hidden_recipes():
    return set(load_plan().get("hidden", []))


def all_recipes():
    """Catalog for the current profile: built-ins minus hidden ones, plus the profile's imported recipes."""
    hid = hidden_recipes()
    return [r for r in BUILTIN_RECIPES if r["id"] not in hid] + load_custom_recipes()


def save_custom_recipes(lst):
    write_json(P(CUSTOM_FILE), lst, indent=1)


# ---------- recipe import from a link (schema.org/Recipe JSON-LD, as used by Chefkoch, Lecker, BBC Good Food, ...) ----------
ING_SYN = [  # (regex on the lower-cased ingredient name, catalog key) – first match wins
    (r"hackfleisch|rinderhack|gemischtes hack|\bhack\b|tatar|ground beef|mince", "hack"),
    (r"hähnchenbrust|hühnerbrust|hähnchenfilet|hühnerfilet|chicken breast|putenbrust|putenschnitzel", "haehnchenbrust"),
    (r"hähnchenschenkel|hähnchenkeule|hühnerkeule|chicken thigh|drumstick", "schenkel"),
    (r"hähnchen|hühnchen|huhn|poulet|whole chicken", "haehnchen"),
    (r"schnitzel|kotelett|pork chop|schweinefilet|schweinelachs", "schnitzel"),
    (r"fischstäbchen|fish finger|fish stick", "fischstaebchen"),
    (r"lachs|salmon", "lachs"),
    (r"würstchen|wiener|bockwurst|bratwurst|wurst|sausage|cabanossi|chorizo", "wuerstchen"),
    (r"schinken|ham\b", "schinken"),
    (r"speck|bacon|pancetta", "speck"),
    (r"thunfisch|tuna", "thunfisch"),
    (r"spaghetti|penne|fusilli|tagliatelle|makkaroni|maccheroni|rigatoni|farfalle|spirelli|bandnudel|nudel|pasta|linguine|lasagneplatte", "nudeln"),
    (r"\breis\b|basmati|jasminreis|langkorn|rice", "reis"),
    (r"kartoffel(?!mehl|stärke)|potato", "kartoffeln"),
    (r"gnocchi", "gnocchi"),
    (r"pizzateig|pizza dough|flammkuchenteig|blätterteig", "pizzateig"),
    (r"tortilla|wrap", "wraps"),
    (r"brötchen|semmel|bun\b|roll", "broetchen"),
    (r"brot|baguette|ciabatta|toast|bread", "brot"),
    (r"passiert|passata|tomatenstück|gehackte tomaten|stückige tomaten|dosentomaten|tomaten \(dose|tomaten aus der dose|pizzatomaten|crushed tomatoes|chopped tomatoes|tomatensauce|tomatensoße", "passata"),
    (r"tomate(?!nmark)|tomato(?! paste)", "tomaten"),
    (r"paprika(?!pulver)|bell peppers?|(red|yellow|green|orange) peppers?|spitzpaprika", "paprika"),
    (r"zucchini|courgette", "zucchini"),
    (r"brokkoli|broccoli", "brokkoli"),
    (r"blumenkohl|cauliflower", "blumenkohl"),
    (r"möhre|karotte|mohrrübe|carrot", "moehren"),
    (r"zwiebel|onion|schalotte", "zwiebeln"),
    (r"(?<!knob)lauch|porree|leek", "lauch"),
    (r"champignon|pilz|mushroom", "champignons"),
    (r"kürbis|hokkaido|butternut|squash|pumpkin", "kuerbis"),
    (r"spinat|spinach", "spinat"),
    (r"erbse|peas", "erbsen"),
    (r"mais\b|corn\b|sweetcorn", "mais"),
    (r"kidney|bohne|beans", "kidney"),
    (r"linse|lentil", "linsen"),
    (r"gurke|cucumber", "gurke"),
    (r"salat|lettuce|rucola|feldsalat", "salat"),
    (r"mozzarella", "mozzarella"),
    (r"frischkäse|cream cheese", "frischkaese"),
    (r"käse|gouda|emmentaler|cheddar|parmesan|cheese|feta|gerieben", "kaese"),
    (r"sahne|schlagsahne|crème fraîche|creme fraiche|schmand|cream\b|kochsahne", "sahne"),
    (r"kokosmilch|coconut milk", "kokosmilch"),
    (r"milch|milk", "milch"),
    (r"joghurt|jogurt|yog(h)?urt", "joghurt"),
    (r"quark|skyr", "quark"),
    (r"\beier\b|\bei\b|\begg", "eier"),
    (r"butter(?!milch)", "butter"),
    (r"apfel|äpfel|apple", "aepfel"),
    (r"banane|banana", "bananen"),
]
PANTRY_RE = re.compile(r"\bfett\b|margarine|salz|pfeffer|\böl\b|olivenöl|rapsöl|sonnenblumenöl|mehl|zucker|essig|brühe|fond|gewürz|paprikapulver|curry|oregano|basilikum|thymian|rosmarin|knoblauch|muskat|zimt|honig|senf|ketchup|soja|backpulver|vanille|wasser|zitrone|limette|petersilie|schnittlauch|kräuter|paniermehl|semmelbrösel|tomatenmark|stärke|chili|kreuzkümmel|lorbeer|dill|majoran|ingwer|sesam|nüsse|mandel|kokosflocken|kakao|schokolade|rosinen|wein|bier|sirup|oil|flour|sugar|salt|pepper|stock|broth|garlic|herb|spice|vinegar|mustard|lemon|lime|water|cornstarch|nutmeg|cinnamon|parsley|cumin|chilli|cayenne|koriander|coriander|cilantro|paprika powder|tomato paste|bay leaf|ginger|nuts|almond|cocoa|chocolate|baking powder|vanilla")
UNIT_ML = {"el": 15, "tl": 5, "tbsp": 15, "tsp": 5, "tasse": 240, "tassen": 240, "cup": 240, "cups": 240, "becher": 200, "glas": 200, "gläser": 200,
           "dose": 400, "dosen": 400, "can": 400, "cans": 400, "pck": None, "pck.": None, "packung": None, "packungen": None, "pack": None, "päckchen": None, "beutel": None}
FRACS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 0.333, "⅔": 0.667, "⅛": 0.125}


def _num(txt):
    txt = txt.strip()
    for k, v in FRACS.items():
        if k in txt:
            txt = txt.replace(k, f" {v} ")
    txt = txt.replace(",", ".")
    m = re.findall(r"\d+(?:\.\d+)?(?:\s*/\s*\d+)?", txt)
    if not m:
        return None
    vals = []
    for x in m:
        if "/" in x:
            a, b = x.split("/"); vals.append(float(a) / float(b))
        else:
            vals.append(float(x))
    if re.search(r"\d\s*[-–]\s*\d", txt) and len(vals) >= 2:   # "2-3 Zwiebeln" -> 2.5
        return (vals[0] + vals[1]) / 2
    return sum(vals) if len(vals) == 2 and vals[1] < 1 else vals[0]   # "1 ½" -> 1.5


def parse_ingredient_line(line):
    """'500 g Hackfleisch' -> (amount, unit[kg|l|Stk|None], name)."""
    raw = re.sub(r"\s+", " ", _html.unescape(line)).strip(" .;:-–")
    m = re.match(r"^(?:ca\.?\s*|etwa\s*|about\s*)?([\d½¼¾⅓⅔⅛.,/]+(?:\s*[-–]\s*[\d½¼¾.,/]+)?(?:\s+[½¼¾⅓⅔])?)?\s*"
                 r"(kg|g|gr|gramm|mg|ml|l|liter|cl|EL|TL|Tasse[n]?|cups?|tbsp|tsp|Becher|Glas|Gläser|Dose[n]?|cans?|Pck\.?|Packung(?:en)?|pack|Päckchen|Beutel|Stück|Stk\.?|St\.|Bund|Prise[n]?|Zehe[n]?|Scheibe[n]?|Blatt|Blätter|Kopf|Köpfe|Zweig[e]?|oz|lb|lbs|pound[s]?|ounce[s]?|pinch|slice[s]?|clove[s]?|bunch|handful|piece[s]?|large|small|medium|große[rsn]?|kleine[rsn]?|mittelgroße[rsn]?)?\.?\s+"
                 r"(.+)$", raw, re.I)
    if not m:
        return None, None, raw
    amt = _num(m.group(1) or "")
    unit = (m.group(2) or "").lower().rstrip(".")
    name = m.group(3).strip()
    # "1 Dose Tomaten (400 g)" / "2 Pck. Sahne (à 200 ml)": a bracketed weight beats the container unit
    pm = re.search(r"\(\s*(?:à|a|je|ca\.?)?\s*([\d.,]+)\s*(g|kg|ml|l)\s*\)", name, re.I)
    if pm and unit in UNIT_ML:
        per = _num(pm.group(1)) or 0; u2 = pm.group(2).lower()
        qty = (amt or 1) * per
        name = re.sub(r"\s*\([^)]*\)", "", name).strip()
        return (qty / 1000 if u2 in ("g", "ml") else qty), ("kg" if u2 in ("g", "kg") else "l"), name
    if unit in ("g", "gr", "gramm"):   return (amt or 0) / 1000, "kg", name
    if unit == "mg":                  return (amt or 0) / 1e6, "kg", name
    if unit == "kg":                  return amt, "kg", name
    if unit in ("ml",):               return (amt or 0) / 1000, "l", name
    if unit == "cl":                  return (amt or 0) / 100, "l", name
    if unit in ("l", "liter"):        return amt, "l", name
    if unit in ("oz", "ounce", "ounces"): return (amt or 0) * 0.02835, "kg", name
    if unit in ("lb", "lbs", "pound", "pounds"): return (amt or 0) * 0.4536, "kg", name
    if unit in UNIT_ML:
        ml = UNIT_ML[unit]
        if ml is None:                # "1 Packung" -> amount unknown, use catalog pack size
            return None, "pack", name
        return (amt or 1) * ml / 1000, "vol", name     # volume-ish: 0.015 per EL; mapped to l or kg later
    if unit in ("stück", "stk", "st", "piece", "pieces", "kopf", "köpfe", "large", "small", "medium") or re.match(r"große|kleine|mittelgroße", unit):
        return amt or 1, "Stk", name
    if unit in ("bund", "bunch", "handful", "zweig", "zweige", "blatt", "blätter", "scheibe", "scheiben", "slice", "slices", "zehe", "zehen", "clove", "cloves", "prise", "prisen", "pinch"):
        return amt or 1, "Stk", name
    return amt, ("Stk" if amt else None), name


def map_ingredient(name):
    low = name.lower()
    for rx, key in ING_SYN:
        if re.search(rx, low):
            return key
    return None


def _ld_recipes(obj, out):
    if isinstance(obj, list):
        for x in obj: _ld_recipes(x, out)
    elif isinstance(obj, dict):
        t = obj.get("@type")
        types = t if isinstance(t, list) else [t]
        if any(str(x).lower() == "recipe" for x in types if x):
            out.append(obj)
        for k in ("@graph", "mainEntity", "itemListElement", "hasPart"):
            if k in obj: _ld_recipes(obj[k], out)


def _iso_minutes(v):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", str(v or ""))
    if not m or not any(m.groups()):
        return None
    d, h, mi = (int(x) if x else 0 for x in m.groups())
    return d * 1440 + h * 60 + mi


def _instr_text(x):
    if isinstance(x, str): return _html.unescape(re.sub(r"<[^>]+>", " ", x)).strip()
    if isinstance(x, list): return " ".join(t for t in (_instr_text(i) for i in x) if t)
    if isinstance(x, dict):
        if x.get("itemListElement"): return _instr_text(x["itemListElement"])
        return _instr_text(x.get("text") or x.get("name") or "")
    return ""


def _safe_url(url):
    """Allow only public http(s) hosts: resolves DNS and rejects private, loopback, link-local, CGNAT/Tailscale (100.64/10),
    reserved, multicast and non-global addresses. Used for the initial URL and for every redirect hop."""
    import ipaddress, socket
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise BadRequest("Bitte einen vollständigen http(s)-Link einfügen")
    if u.port and u.port not in (80, 443, 8080):
        raise BadRequest("Link nicht erlaubt")
    try:
        infos = socket.getaddrinfo(u.hostname, None)
    except socket.gaierror:
        raise BadRequest("Adresse nicht gefunden")
    if not infos:
        raise BadRequest("Adresse nicht gefunden")
    for fam, _, _, _, sa in infos:
        ip = ipaddress.ip_address(sa[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip in ipaddress.ip_network("100.64.0.0/10"):
            raise BadRequest("Link nicht erlaubt")
    return url


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Re-validate every redirect target against _safe_url and cap the hop count."""
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _pinned_ips(hostname):
    """Resolve once, validate *every* address, return them all (DNS-rebinding guard: the addresses that passed the check
    are the only ones that get a connection – a second lookup never happens; the list is tried in order)."""
    import ipaddress, socket
    try: infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror: raise BadRequest("Adresse nicht gefunden")
    ips = []
    for fam, _, _, _, sa in infos:
        ip = ipaddress.ip_address(sa[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip in ipaddress.ip_network("100.64.0.0/10"):
            raise BadRequest("Link nicht erlaubt")
        if sa[0] not in ips: ips.append(sa[0])
    if not ips: raise BadRequest("Adresse nicht gefunden")
    return ips


def _pinned_ip(hostname):
    return _pinned_ips(hostname)[0]


def _connect_pinned(host, port, timeout):
    import socket
    err = None
    for ip in _pinned_ips(host):                     # try every validated address, no re-resolve
        try: return socket.create_connection((ip, port), timeout)
        except OSError as e: err = e
    raise err or OSError("connect failed")


import http.client as _hc, ssl as _ssl


class _PinnedHTTP(_hc.HTTPConnection):
    def connect(self):
        self.sock = _connect_pinned(self.host, self.port, self.timeout)


class _PinnedHTTPS(_hc.HTTPSConnection):
    def connect(self):
        ctx = self._context if hasattr(self, "_context") else _ssl.create_default_context()
        if getattr(self, "_tunnel_host", None):       # HTTPS through an operator-configured proxy: CONNECT, then TLS to the (validated) recipe host
            import socket
            self.sock = socket.create_connection((self.host, self.port), self.timeout)
            self._tunnel()
            self.sock = ctx.wrap_socket(self.sock, server_hostname=self._tunnel_host)
            return
        self.sock = ctx.wrap_socket(_connect_pinned(self.host, self.port, self.timeout), server_hostname=self.host)


class _PinnedHandler(urllib.request.HTTPHandler, urllib.request.HTTPSHandler):
    def http_open(self, req):
        if req.has_proxy(): return self.do_open(_hc.HTTPConnection, req)   # plain-http proxy resolves the host itself; _safe_url still validated it
        return self.do_open(_PinnedHTTP, req)
    def https_open(self, req): return self.do_open(_PinnedHTTPS, req, context=_ssl.create_default_context())


_safe_opener = urllib.request.build_opener(_PinnedHandler, _SafeRedirect)
MAX_PAGE = 3_000_000


def _inflate(raw, enc):
    """Decompress with a hard cap on the *output* (a 3 MB gzip bomb must not become 3 GB of RAM); truncated streams are rejected."""
    import zlib
    try:
        if enc == "gzip" or raw[:2] == b"\x1f\x8b":
            import gzip, io
            out = gzip.GzipFile(fileobj=io.BytesIO(raw)).read(MAX_PAGE + 1)
        elif enc == "deflate":
            d = zlib.decompressobj(-zlib.MAX_WBITS)
            out = d.decompress(raw, MAX_PAGE + 1)
            if len(out) <= MAX_PAGE and not d.eof: raise BadRequest("Seite unvollständig")
        else:
            return raw                                   # 'br' is never requested (Accept-Encoding: identity)
    except (EOFError, OSError, zlib.error):
        raise BadRequest("Seite unvollständig")
    if len(out) > MAX_PAGE: raise BadRequest("Seite zu groß")
    return out


def fetch_recipe_page(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
                                               "Accept": "text/html,application/xhtml+xml", "Accept-Language": "de,en;q=0.8", "Accept-Encoding": "identity"})
    with _safe_opener.open(req, timeout=20) as r:
        if int(r.headers.get("Content-Length") or 0) > MAX_PAGE:
            raise BadRequest("Seite zu groß")
        raw = r.read(MAX_PAGE + 1)
        if len(raw) > MAX_PAGE: raise BadRequest("Seite zu groß")
        raw = _inflate(raw, (r.headers.get("Content-Encoding") or "").lower())
        return raw.decode(r.headers.get_content_charset() or "utf-8", "ignore")


def extract_recipe(html_txt):
    found = []
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html_txt, re.S | re.I):
        txt = m.group(1).strip()
        try:
            _ld_recipes(json.loads(txt), found)
        except Exception:
            try:  # some sites embed invalid control chars
                _ld_recipes(json.loads(re.sub(r"[\x00-\x1f]", " ", txt)), found)
            except Exception:
                pass
    if found:
        r = found[0]
        ings = r.get("recipeIngredient") or r.get("ingredients") or []
        if isinstance(ings, str): ings = [ings]
        y = r.get("recipeYield")
        if isinstance(y, list): y = y[0] if y else None
        ym = re.search(r"\d+", str(y or ""))
        img = r.get("image")
        if isinstance(img, list): img = img[0] if img else None
        if isinstance(img, dict): img = img.get("url")
        return {"name": _html.unescape(str(r.get("name") or "Rezept")).strip(), "ingredients": [str(i) for i in ings],
                "steps": _instr_text(r.get("recipeInstructions")), "yield": int(ym.group()) if ym else None,
                "time": _iso_minutes(r.get("totalTime")) or ((_iso_minutes(r.get("prepTime")) or 0) + (_iso_minutes(r.get("cookTime")) or 0)) or None}
    # microdata fallback
    ings = [_html.unescape(re.sub(r"<[^>]+>", " ", m)).strip() for m in
            re.findall(r'itemprop=["\'](?:recipeIngredient|ingredients)["\'][^>]*>(.*?)<', html_txt, re.S | re.I)]
    ings = [re.sub(r"\s+", " ", i) for i in ings if i.strip()]
    if ings:
        name = re.search(r'itemprop=["\']name["\'][^>]*>(.*?)<', html_txt, re.S | re.I)
        title = re.search(r"<title>(.*?)</title>", html_txt, re.S | re.I)
        return {"name": _html.unescape((name or title).group(1)).strip()[:80] if (name or title) else "Rezept", "ingredients": ings, "steps": "", "yield": None, "time": None}
    return None


def import_recipe(url):
    url = _safe_url(url.strip())
    try:
        r = _import_recipe(url); health_ok("recipe_import"); return r
    except BadRequest: raise
    except Exception as e:
        health_fail("recipe_import", e); raise


def _import_recipe(url):
    page = fetch_recipe_page(url)
    rec = extract_recipe(page)
    if not rec or not rec["ingredients"]:
        raise BadRequest("Auf dieser Seite wurde kein Rezept gefunden (keine schema.org-Rezeptdaten)")
    rid = "u_" + hashlib.sha1(url.encode()).hexdigest()[:10]
    return build_custom_recipe(rec["name"], rec["ingredients"], rec["steps"], rec["time"], rec.get("yield"), rid=rid, url=url)


def build_custom_recipe(name, lines, steps, time_min=None, yield_=None, rid=None, url=None, extra_fields=None):
    """Turn free-text ingredient lines into a catalog-aware recipe (amounts scaled to 4 portions, ingredients mapped to
    the deal catalog or registered as x_ extras). Shared by the link importer and the in-app recipe builder.
    Returns (recipe, report) and persists the recipe in custom_recipes.json."""
    scale = 4.0 / yield_ if yield_ and 1 <= yield_ <= 24 else 1.0
    ing_amounts, extra, pantry, report = {}, {}, [], []
    for line in [l for l in lines if str(l).strip()][:40]:
        line = str(line).strip()
        amt, unit, name_ = parse_ingredient_line(line)
        pw = re.search(r"\(\s*(?:ca\.?\s*)?([\d.,]+)\s*(g|kg|ml|l)\s*\)", name_, re.I)   # "(800 g)" -> real weight
        if pw:
            n = float(pw.group(1).replace(",", ".")); u = pw.group(2).lower()
            amt, unit = {"g": (n / 1000, "kg"), "kg": (n, "kg"), "ml": (n / 1000, "l"), "l": (n, "l")}[u]
        name_clean = re.sub(r"\(.*?\)", "", name_).strip(" ,.;")
        low = name_clean.lower()
        key = map_ingredient(name_clean)
        if not key and PANTRY_RE.search(low):
            pantry.append(name_clean[:30]); report.append({"line": line, "status": "pantry"}); continue
        if key == "tomaten" and re.search(r"dose|geschält|gehackt|stückig|can\b|tin\b", line.lower()):
            key = "passata"
        if key == "sahne" and unit == "vol": unit = "l"
        if unit == "vol": unit = ING[key][2] if key and ING[key][2] in ("kg", "l") else unit
        if not key:
            slug = re.sub(r"[^a-z0-9]+", "_", name_clean.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")).strip("_")[:24]
            if not slug:
                report.append({"line": line, "status": "skipped"}); continue
            key = "x_" + slug
            u = "kg" if unit in ("kg", "vol") else "l" if unit == "l" else "Stk"
            usual = {"kg": 6.0, "l": 2.5, "Stk": 1.5}[u]
            size = {"kg": "500 g", "l": "500 ml", "Stk": "1 Stk"}[u]
            q = " ".join(name_clean.split()[:2])
            extra[key] = (q, usual, u, size)
            ING.setdefault(key, extra[key])
        q, usual, cunit, size = ING[key]
        # convert the parsed amount into the catalog unit of that ingredient
        if unit == cunit: a = amt
        elif unit == "vol": a = amt if cunit in ("l", "kg") else 1          # EL/TL/Tasse: ~1 l ≈ 1 kg
        elif unit == "pack" or unit is None or amt is None: a = parse_size(size)[0] if parse_size(size) else 1
        elif unit == "Stk" and cunit == "kg": a = amt * {"zwiebeln": 0.1, "tomaten": 0.1, "paprika": 0.18, "zucchini": 0.3, "moehren": 0.08, "kartoffeln": 0.12, "aepfel": 0.17, "bananen": 0.13, "lauch": 0.25, "haehnchenbrust": 0.18, "schnitzel": 0.15, "wuerstchen": 0.06, "kuerbis": 1.2, "brokkoli": 0.5, "brot": 0.5, "champignons": 0.02, "wraps": 0.062, "mozzarella": 0.125, "gnocchi": 0.5, "pizzateig": 0.4, "salat": 1, "gurke": 1, "blumenkohl": 1}.get(key, 0.2)
        elif unit == "Stk" and cunit == "l": a = amt * 0.2
        elif unit == "kg" and cunit == "Stk": a = max(1, round(amt / 0.15))
        elif unit == "l" and cunit == "Stk": a = max(1, round(amt / 0.2))
        elif unit in ("kg", "l") and cunit in ("kg", "l"): a = amt
        else: a = amt or 1
        a = round(a * scale, 3)
        ing_amounts[key] = round(ing_amounts.get(key, 0) + a, 3)
        report.append({"line": line, "status": "mapped" if not key.startswith("x_") else "new", "key": key, "amount": a, "unit": cunit})
    if not ing_amounts:
        raise BadRequest("Keine verwertbaren Zutaten gefunden")
    rid = rid or ("m_" + hashlib.sha1((name + str(time.time())).encode()).hexdigest()[:10])
    steps = re.sub(r"[ \t]+", " ", (steps or "").strip())[:1500]
    r = {"id": rid, "de": name[:90], "en": name[:90], "time": int(time_min or 30), "kid": 4,
         "ing": [[k, v] for k, v in ing_amounts.items()], "pantry": ", ".join(dict.fromkeys(pantry)) or "–",
         "de_steps": steps or ("Siehe Original-Rezept (Link)." if url else "–"), "en_steps": steps or ("See the original recipe (link)." if url else "–"),
         "url": url or "", "custom": True, "extra_ing": extra, "imported": time.strftime("%Y-%m-%d"), "yield": yield_,
         "lines": [str(l).strip() for l in lines if str(l).strip()][:40]}
    if extra_fields: r.update(extra_fields)
    custom = [c for c in load_custom_recipes() if c["id"] != rid] + [r]
    save_custom_recipes(custom)
    return r, report


def save_manual_recipe(d):
    """In-app recipe builder: title, portions, time, tags, photo (data URL ≤ 200 KB), ingredient lines, steps.
    Pass d["id"] of an existing manual recipe to edit it in place."""
    name = re.sub(r"\s+", " ", str(d.get("title") or d.get("name") or "")).strip()
    if len(name) < 2: raise BadRequest("Titel fehlt / title required")
    lines = d.get("ingredients") or []
    if isinstance(lines, str): lines = lines.splitlines()
    lines = [re.sub(r"\s+", " ", str(l)).strip()[:120] for l in lines if str(l).strip()]
    if not lines: raise BadRequest("Mindestens eine Zutat / at least one ingredient")
    try: portions = max(1, min(24, int(d.get("portions") or 4)))
    except (TypeError, ValueError): portions = 4
    try: tmin = max(1, min(600, int(d.get("time") or 30)))
    except (TypeError, ValueError): tmin = 30
    tags = [re.sub(r"[^\w\s&+-]", "", str(t)).strip()[:20] for t in (d.get("tags") or [])] if isinstance(d.get("tags"), list) \
        else [t.strip()[:20] for t in re.split(r"[,;#]+", str(d.get("tags") or "")) if t.strip()]
    tags = [t for t in dict.fromkeys(tags) if t][:8]
    photo = str(d.get("photo") or "")
    if photo and not (photo.startswith("data:image/jpeg;base64,") or photo.startswith("data:image/png;base64,") or photo.startswith("data:image/webp;base64,")):
        raise BadRequest("photo must be a data: image URL")
    if len(photo) > 200_000: raise BadRequest("photo too large (max ~150 KB)")
    rid = str(d.get("id") or "")
    if rid:
        cur = next((c for c in load_custom_recipes() if c["id"] == rid), None)
        if not cur or not cur.get("manual"): raise BadRequest("unknown recipe")
    else:
        rid = None
    steps = str(d.get("steps") or "")[:1500]
    notes = str(d.get("notes") or "")[:300]
    extra = {"manual": True, "portions": portions, "tags": tags, "photo": photo, "notes": notes, "author": str(d.get("author") or "")[:40]}
    return build_custom_recipe(name, lines, steps, tmin, portions, rid=rid, url=None, extra_fields=extra)


ING_CACHE_FILE = "ingredient_cache.json"
PLAN_FILE = "meal_plan.json"


def load_plan():
    return read_json(P(PLAN_FILE), None) or {"week": None, "shown": [], "selected": [], "migrated": False, "portions": 4}


def save_plan(pl):
    write_json(P(PLAN_FILE), pl, indent=1)


def iso_week():
    return time.strftime("%G-W%V")


_ing_lock = threading.Lock()
_ing_warming = {}   # profile id -> bool


def _ing_cache():
    return read_json(P(ING_CACHE_FILE), {})


def ing_cache_fresh():
    c = _ing_cache()
    return c.get("key") == ",".join(current_zips()) and time.time() - c.get("ts", 0) < 20 * 3600 and all(k in c.get("data", {}) for k in ING)


def warm_ingredient_deals(force=False):
    """Compute recipe deals in the background so the Rezepte tab never has to wait."""
    pid = current_profile()
    if _ing_warming.get(pid):
        return
    def run():
        set_profile(pid); _ing_warming[pid] = True
        try: ingredient_deals(force)
        except Exception as e: print("deal warm-up failed:", e)
        finally: _ing_warming[pid] = False
    threading.Thread(target=run, daemon=True).start()


def ingredient_deals(force=False):
    """Best deal per store for every catalog ingredient; cached 20h per ZIP set. Serialised so two
    simultaneous callers don't both rebuild the whole cache."""
    with _ing_lock:
        return _ingredient_deals(force)


def _ingredient_deals(force=False):
    key = ",".join(current_zips())
    c = read_json(P(ING_CACHE_FILE), {})
    fresh_cache = (not force and c.get("key") == key and time.time() - c.get("ts", 0) < 20 * 3600)
    missing = [k for k in ING if k not in c.get("data", {})] if fresh_cache else list(ING)
    if fresh_cache and not missing:
        return c["data"]
    data = dict(c.get("data", {})) if fresh_cache else {}
    for k in missing:
        q, usual, unit, size = ING[k]
        try:
            offers = relevance_filter(q, mg_search(split_query(q)[0], limit=40))
        except Exception as e:
            offers = []
        best = {}
        for o in offers:
            if not offer_valid(o) or o.get("unit") != unit or not o.get("refPrice"):
                continue
            # distrust per-piece data when pack is "1 Stk" but we need many pieces, and absurd unit prices
            if unit == "Stk" and (o.get("volume") or 0) <= 1 and size.split()[0] not in ("1",):
                continue
            if not (0.15 * usual <= o["refPrice"] <= 3 * usual):
                continue
            if o["store"] not in best or o["refPrice"] < best[o["store"]]["refPrice"]:
                best[o["store"]] = {"store": o["store"], "refPrice": o["refPrice"], "price": o["price"], "pack": o["pack"],
                                    "name": (o["brand"] + " " + o["product"]).strip(), "to": o["to"], "loyalty": o["loyalty"]}
        data[k] = {"byStore": best, "usual": usual, "unit": unit}
        time.sleep(0.15)
    write_json(P(ING_CACHE_FILE), {"key": key, "ts": time.time(), "data": data})
    return data


def score_recipes(deals, portions=4):
    f = portions / 4.0
    out = []
    for r in all_recipes():
        cost = usual = 0.0
        n_deal = 0
        ings = []
        stores = {}
        for key, amt in r["ing"]:
            q, u_price, unit, size = ING[key]
            amt = amt * f
            d = deals.get(key, {"byStore": {}})
            best = min(d["byStore"].values(), key=lambda o: o["refPrice"]) if d["byStore"] else None
            u_cost = (best["refPrice"] if best else u_price) * amt
            cost += u_cost; usual += u_price * amt
            if best:
                n_deal += 1; stores[best["store"]] = stores.get(best["store"], 0) + 1
            ings.append({"key": key, "query": q, "amount": amt, "unit": unit, "size": size, "cost": round(u_cost, 2),
                         "usual": round(u_price * amt, 2), "deal": best})
        share = n_deal / len(r["ing"])
        saving = usual - cost
        score = saving * 2 + share * 4 + r["kid"] * 0.5 - cost * 0.15
        out.append({"id": r["id"], "de": r["de"], "en": r["en"], "time": r["time"], "kid": r["kid"], "pantry": r["pantry"], "url": r.get("url"), "custom": bool(r.get("custom")),
                    "manual": bool(r.get("manual")), "tags": r.get("tags") or [], "photo": r.get("photo") or "", "portions": r.get("portions") or r.get("yield") or 4,
                    "lines": r.get("lines") or [], "notes": r.get("notes") or "", "author": r.get("author") or "",
                    "de_steps": r["de_steps"], "en_steps": r["en_steps"], "ings": ings, "cost": round(cost, 2),
                    "usual": round(usual, 2), "saving": round(saving, 2), "dealShare": round(share, 2),
                    "perPortion": round(cost / portions, 2), "score": round(score, 2),
                    "mainStores": sorted(stores, key=lambda k: -stores[k])[:2]})
    out.sort(key=lambda r: -r["score"])
    return out


