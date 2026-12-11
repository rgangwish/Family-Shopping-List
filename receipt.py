"""Receipt scanning (v42): photo -> local OCR (tesseract) -> parsed lines -> matched to the trip.

Everything runs on the netbook: no cloud. Needs `tesseract-ocr tesseract-ocr-deu` (apt) and, for good results,
`python3-pil` (crop + flatten + binarise before OCR). Photos are deleted right after OCR – only the text and the
parsed lines are kept (receipts contain card-payment fragments).

Pipeline:  preprocess()  ->  ocr_text()  ->  parse()  ->  match()
Parser rules were derived from real German receipts (EDEKA, Lidl, bakery, ROFU, charity shop):
  * an item line ends in a price, optionally followed by a VAT letter (A/B) or '*' / '€'
  * quantity lines: '3,29 € x 2 6,58 A' (EDEKA), '0,79x 3 2,31 A' (Lidl), '2 St. x 2,45 €/St. 4,90€' (bakery, own line)
  * discounts are separate negative lines (Rabatt, Preisvorteil, Lidl Plus, '50 % versch. Artikel') -> folded into the item above
  * deposit returns ('Pfandrückgabe', negative) are kept apart – they lower the total but are not item prices
  * totals: SUMME / Zu zahlen / TOTAL / Kaufsumme / Gesamt; payment lines (Visa, Kreditkarte, KREDIT …) are used as a cross-check
"""
import difflib, os, re, shutil, subprocess, tempfile, threading, time

OCR_LOCK = threading.Lock()          # one tesseract at a time – the netbook has two slow cores
OCR_TIMEOUT = 240                    # seconds per tesseract run
JOB_BUDGET = 420                     # seconds for the whole job (queue wait + both passes); the app polls for 600 s (static/app.js)

STORE_WORDS = ["edeka", "lidl", "aldi", "rewe", "kaufland", "netto", "penny", "norma", "globus", "rofu", "rossmann", "dm-drogerie", " dm ", "müller",
               "real", "hit ", "tegut", "famila", "marktkauf", "wasgau", "nahkauf", "action", "tedi", "kik", "woolworth", "obi", "hornbach", "bauhaus",
               "toom", "hagebau", "fressnapf", "dehner", "bäckerei", "baeckerei", "metzgerei", "apotheke", "kinderschutzbund", "diakonie", "caritas", "tankstelle"]
TOTAL_RE = re.compile(r"^(i?s[uüil1][mn][mn]?e|[z2]u\s*[z2]ahlen|total|kaufsumme|gesamt(summe|betrag)?|endsumme|endbetrag|betrag)\b", re.I)
PAY_RE = re.compile(r"^(visa|mastercard|maestro|girocard|ec[- ]?karte|kreditkarte|kartenzahlung|kredit|lastschrift|paypal|zahlung|bezahlung|betrag)\b", re.I)
CASH_RE = re.compile(r"^(bar|bargeld|gegeben|rückgeld|rueckgeld)\b", re.I)
STOP_RE = re.compile(r"^(reg\b|mwst|must|mw5t|ust|netto|brutto|umsatz|rückgeld|rueckgeld|zu verst|posten|mwst-summe|nettosumme|steuer|startzeit|tse|trans\.?nr|signatur|bon\b|kasse|bed\b|datum|vielen dank|es bediente|sie wurden|gedruckt|umtausch|k-u-n-d|kundenbeleg|kartennr|ta-nr|vu-nummer|autorisierung|beleg|fil\.|mv-daten|plz\b)", re.I)
SKIP_RE = re.compile(r"^(ean\b|artikelnr|art\.?-?nr|pos\b|menge\b|preis\b|eur\b|€\s*$)", re.I)
DISCOUNT_RE = re.compile(r"(rabatt|preisvorteil|nachlass|coupon|gutschein|aktion|ersparnis|%|sofort|treue|bonus|app-?vorteil|plus\b)", re.I)
DEPOSIT_RE = re.compile(r"pfand", re.I)
PRICE_TAIL = re.compile(r"(?P<neg>-\s?)?(?P<eur>\d{1,4})\s?[.,]\s?(?P<ct>\d{2})\s*(?:€|eur)?[^\d%]{0,5}(?:\s\S{1,3})?$", re.I)
# unit price x qty = total, all in one line (EDEKA / Lidl / weighed goods)
QTY_INLINE = re.compile(r"(?P<unit>\d{1,4}[.,]\d{2})\s*(?:eur|[€e]{1,2})?\s*[xX×*]\s*(?P<qty>\d{1,3}(?:[.,]\d{1,3})?)\s*(?:kg|g|st\.?|stk\.?)?\s+(?P<neg>-)?(?P<tot>\d{1,4}[.,]\d{2})", re.I)
# qty first, own line (bakery): '2 St. x 2,45 €/St. 4,90€'  or weighed '0,512 kg x 2,99 €/kg 1,53'
QTY_FIRST = re.compile(r"^(?P<qty>\d{1,3}(?:[.,]\d{1,3})?)\s*(?:st\.?|stk\.?|x|kg|g)?\s*[xX×*]\s*(?P<unit>\d{1,4}[.,]\d{2})\s*(?:€|eur)?\s*(?:/\s*(?:st\.?|stk\.?|kg))?\s*(?P<neg>-)?(?P<tot>\d{1,4}[.,]\d{2})", re.I)
DATE_RE = re.compile(r"(?<!\d)([0-3]\d)\.\s?([01]\d)\.\s?(20\d{2}|\d{2})(?!\d)")
ISO_RE = re.compile(r"(20\d{2})[-.]\s?(\d{2})[-.]\s?(\d{2})T")


def tesseract_ok():
    return shutil.which("tesseract") is not None


def _num(s):
    return round(float(s.replace(" ", "").replace(",", ".")), 2)


def preprocess(src, dst):
    """Crop to the (bright) receipt, upscale to ~2200 px, flatten lighting, binarise. Falls back to the raw file without Pillow."""
    try:
        from PIL import Image, ImageOps, ImageFilter, ImageChops
    except ImportError:
        shutil.copy(src, dst); return False
    im = ImageOps.exif_transpose(Image.open(src)).convert("L")
    k = max(1, im.width // 300)
    small = im.resize((max(1, im.width // k), max(1, im.height // k)))
    px = small.load(); W, H = small.size
    cols = [sum(1 for y in range(H) if px[x, y] > 150) for x in range(W)]
    rows = [sum(1 for x in range(W) if px[x, y] > 150) for y in range(H)]
    def span(v, lim):
        idx = [i for i, c in enumerate(v) if c > lim]
        return (idx[0], idx[-1] + 1) if idx else (0, len(v))
    x0, x1 = span(cols, H * 0.25); y0, y1 = span(rows, W * 0.15)
    if (x1 - x0) * k > 200 and (y1 - y0) * k > 200:          # only crop when something receipt-sized was found
        im = im.crop((max(0, x0 - 2) * k, max(0, y0 - 2) * k, min(W, x1 + 2) * k, min(H, y1 + 2) * k))
    s = 2200 / im.width
    if 0.3 < s < 6: im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    bg = im.filter(ImageFilter.GaussianBlur(25))
    flat = ImageOps.autocontrast(ImageChops.subtract(im, bg, scale=1.0, offset=128), cutoff=1)
    flat.point(lambda p: 255 if p > 110 else 0).save(dst)
    return True


def ocr_text(path, lang="deu", psm="4"):
    """Run tesseract (page-segmentation 4 = text columns, 6 = uniform block)."""
    r = subprocess.run(["tesseract", path, "-", "-l", lang, "--psm", psm], capture_output=True, text=True, timeout=OCR_TIMEOUT)
    return r.stdout


def _quality(r):
    return (r["sum_ok"], len([i for i in r["items"] if i["price"] is not None and not i["flag"]]), -len(r["warnings"]))


def scan_file(src):
    """Full pipeline for one photo file: returns the parsed dict (always has 'text').
    psm 4 first; when the item sum does not add up to the printed total, psm 6 gets a try and the better parse wins."""
    t0 = time.time()
    with OCR_LOCK:
        if time.time() - t0 > JOB_BUDGET - OCR_TIMEOUT: raise TimeoutError("ocr queue busy")   # waited too long for the lock – fail instead of exceeding the app's polling window
        with tempfile.TemporaryDirectory(prefix="sl-ocr-") as td:
            png = os.path.join(td, "r.png")
            try: preprocess(src, png)
            except Exception as e:
                print("receipt preprocess failed:", e); shutil.copy(src, png)
            text = ocr_text(png, psm="4"); best = parse(text); best["text"] = text
            if not best["sum_ok"] and time.time() - t0 < JOB_BUDGET - OCR_TIMEOUT:
                try:
                    text6 = ocr_text(png, psm="6"); alt = parse(text6); alt["text"] = text6
                    if _quality(alt) > _quality(best): best = alt
                except subprocess.TimeoutExpired:
                    best["warnings"].append("second_pass_timeout")   # the first pass is still a usable result
    return best


# ---------------------------------------------------------------- parser
def _clean(line):
    l = line.replace("\u20ac", "€").replace("|", " ").replace("¦", " ").replace("‘", "'").replace("’", "'").replace("`", "'")
    l = re.sub(r"[\[\]{}_=~\"<>—–]+", " ", l)
    l = re.sub(r"\s+", " ", l).strip(" .:;,-'*")
    l = re.sub(r"^[^\wäöüÄÖÜ€(]+", "", l)                 # leading OCR junk (bullets, stripes)
    l = re.sub(r"^\d{1,2}\s+(?!(?:st|stk|kg|x)\b)(?=\S*[A-Za-zÄÖÜäöü])", "", l, flags=re.I)   # stray digits from the paper edge ('4 BIO TEE …')
    return l.strip()


def _name(s):
    s = re.sub(r"\s\d{1,4}[.,]\d{2}\s*(?:€|eur)?\s*[xX×]?\s*\S{0,2}$", "", s.strip())   # garbled qty fragment '3,99 € X h'
    s = re.sub(r"\s+[A-Za-z1Il]$", "", s.strip(" .:;,-'*"))   # trailing VAT letter / 'I' column
    s = re.sub(r"\s+[A-Za-z1Il]$", "", s)
    return re.sub(r"\s+", " ", s).strip(" .:;,-'*")[:60]


def parse(text):
    """OCR text -> {store, date, total, pay_total, items:[{name, price, qty, unit, discount, flag}], deposits, sum, sum_ok, warnings}."""
    lines = [_clean(l) for l in text.splitlines()]
    lines = [l for l in lines if l]
    out = {"store": "", "date": "", "total": None, "pay_total": None, "items": [], "deposits": 0.0, "warnings": []}
    head = " " + " ".join([l for l in lines if re.search(r"[A-Za-zÄÖÜäöü]{3}", l)][:8]).lower() + " "
    for w in STORE_WORDS:
        if re.search(r"(?<![a-zäöü])" + re.escape(w.strip()) + r"(?![a-zäöü])", head):
            out["store"] = {"bäckerei": "Bäckerei", "baeckerei": "Bäckerei"}.get(w.strip(), w.strip().title().replace("Dm-Drogerie", "dm")); break
    if not out["store"]:                                              # OCR-tolerant logos ('LIDE', 'L!DL', 'EOEKA')
        for rx, name in ((r"\bl[i1!|][d0][l1ei]\b", "Lidl"), (r"\be[d0]eka\b", "Edeka"), (r"\ba[l1]d[i1]\b", "Aldi"), (r"\brewe\b", "Rewe"), (r"\bkauf[l1]and\b", "Kaufland")):
            if re.search(rx, head): out["store"] = name; break
    if not out["store"]:
        low_all = "\n".join(lines).lower()
        for hint, name in (("lidl plus", "Lidl"), ("preisvorteil", "Lidl"), ("payback", "Edeka"), ("rewe bonus", "Rewe"), ("kaufland card", "Kaufland"), ("deutschlandcard", "Edeka"), ("aldi", "Aldi")):
            if hint in low_all: out["store"] = name; break
    if not out["store"]:
        out["store"] = next((l for l in lines[:4] if re.search(r"[A-Za-zÄÖÜ]{3}", l) and not re.search(r"\d{4}", l)), "")[:40]
    m = DATE_RE.search(text)
    if m:
        d, mo, y = m.groups(); y = y if len(y) == 4 else "20" + y
        out["date"] = f"{y}-{mo}-{d}"
    else:
        m = ISO_RE.search(text)
        if m: out["date"] = "-".join(m.groups())
    items = out["items"]; started = False; pending_name = None; after_total = False; end_items = False
    for raw in lines:
        l = raw
        if end_items and not after_total and not TOTAL_RE.match(l) and not PAY_RE.match(l) and not STOP_RE.match(l):
            m = PRICE_TAIL.search(l)                                 # 'Posten: 18' was printed – the next amount is the total (even if 'SUMME' got garbled)
            if m: out["total"] = _num(m.group("eur") + "." + m.group("ct")); after_total = True
            continue
        if after_total:
            m = PRICE_TAIL.search(l)
            if m and PAY_RE.match(l) and out["pay_total"] is None: out["pay_total"] = _num(m.group("eur") + "." + m.group("ct"))
            continue
        if TOTAL_RE.match(l):
            m = PRICE_TAIL.search(l)
            if m:
                out["total"] = _num(m.group("eur") + "." + m.group("ct")); after_total = True
            continue
        if PAY_RE.match(l):
            m = PRICE_TAIL.search(l)
            if m and started: out["pay_total"] = _num(m.group("eur") + "." + m.group("ct")); after_total = True
            continue
        if CASH_RE.match(l):
            if started: after_total = True
            continue
        if STOP_RE.match(l) or SKIP_RE.match(l):
            if re.match(r"^(posten|anzahl\s+(artikel|posten)|artikel\s*:)", l, re.I) and started: end_items = True
            continue
        mq = QTY_FIRST.match(l)
        if mq and pending_name:
            price = _num(mq.group("tot")) * (-1 if mq.group("neg") else 1)
            items.append({"name": pending_name, "price": price, "qty": _num(mq.group("qty")), "unit": _num(mq.group("unit")), "discount": 0.0, "flag": ""})
            pending_name = None; started = True; continue
        mi = QTY_INLINE.search(l)
        if mi:
            name = _name(l[:mi.start()]) or pending_name or "?"
            price = _num(mi.group("tot")) * (-1 if mi.group("neg") else 1)
            items.append({"name": name, "price": price, "qty": _num(mi.group("qty")), "unit": _num(mi.group("unit")), "discount": 0.0, "flag": ""})
            pending_name = None; started = True; continue
        mp = PRICE_TAIL.search(l)
        if mp:
            price = _num(mp.group("eur") + "." + mp.group("ct")) * (-1 if mp.group("neg") else 1)
            name = _name(l[:mp.start()])
            if not name and pending_name: name, pending_name = pending_name, None
            if price < 0 or (DISCOUNT_RE.search(name) and not DEPOSIT_RE.search(name)):
                if DEPOSIT_RE.search(name):
                    out["deposits"] = round(out["deposits"] + price, 2)
                elif items and price <= 0 and items[-1]["price"] is not None:
                    items[-1]["discount"] = round(items[-1]["discount"] + price, 2)
                    items[-1]["price"] = round(items[-1]["price"] + price, 2)
                elif price > 0:
                    items.append({"name": name, "price": price, "qty": 1, "unit": None, "discount": 0.0, "flag": ""})
                continue
            if DEPOSIT_RE.search(name) and price > 0:
                items.append({"name": name, "price": price, "qty": 1, "unit": None, "discount": 0.0, "flag": "deposit"}); started = True; continue
            if not name or len(re.sub(r"[^A-Za-zÄÖÜäöüß]", "", name)) < 3:
                continue                                    # a lone number (bon no., tax id …)
            if not started and price > 500: continue        # phone/tax numbers that look like a price
            items.append({"name": name, "price": price, "qty": 1, "unit": None, "discount": 0.0, "flag": ""})
            started = True; pending_name = None; continue
        # no clean price on this line
        if re.search(r"\d{1,2}[.:]\d{2}[.:]\d{2,4}|\d{1,2}:\d{2}", l): pending_name = None; continue   # date / time stamps
        mc = re.search(r"[A-Za-zÄÖÜäöü]{3}.*?\s(?P<neg>-)?(?P<eur>\d{1,4})[.,](?P<ct>\d{2})\d[^\d]{0,4}$", l)
        if mc:                                                       # '2,393A' / '12,998 E' – tesseract doubled a digit
            price = _num(mc.group("eur") + "." + mc.group("ct")) * (-1 if mc.group("neg") else 1)
            name = _name(l[:mc.start("eur")].rstrip("- "))
            if price < 0 and items and items[-1]["price"] is not None:
                items[-1]["discount"] = round(items[-1]["discount"] + price, 2); items[-1]["price"] = round(items[-1]["price"] + price, 2)
            elif price > 0 and len(re.sub(r"[^A-Za-zÄÖÜäöüß]", "", name)) >= 3:
                items.append({"name": name, "price": price, "qty": 1, "unit": None, "discount": 0.0, "flag": "check"}); started = True
            pending_name = None; continue
        if re.search(r"[A-Za-zÄÖÜäöü]{3}.*\s\d{1,3}\s?[.,]\s?\d", l) and not re.search(r"(?<![-\w])\d{5,}", l) and (started or not re.search(r"(tel|fax|str|nr)", l, re.I)):
            items.append({"name": _name(re.sub(r"\s\d{1,3}\s?[.,]\s?\d.*$", "", l)), "price": None, "qty": 1, "unit": None, "discount": 0.0, "flag": "unreadable"})
            continue
        if started and len(l) >= 3 and re.search(r"[A-Za-zÄÖÜäöü]{3}", l) and not re.search(r"\d{5,}", l):
            pending_name = _name(l)                         # name whose price follows on the next line (bakery) – or just noise
        elif not started and len(l) >= 3 and re.search(r"[A-Za-zÄÖÜäöü]{3}", l) and not re.search(r"\d{4,}", l):
            pending_name = _name(l)
    for i in items:                                               # qty lines: unit x qty must equal the line total – fix misread digits
        if i["unit"] and i["qty"] and i["price"] is not None and i["qty"] != 1:
            exp = round(i["unit"] * i["qty"] + i["discount"], 2)
            if abs(exp - i["price"]) > 0.011 and i["price"] >= 0: i["price"] = exp; i["flag"] = i["flag"] or "check"
    items[:] = [i for i in items if i["name"] and i["name"] != "?"]
    s = round(sum(i["price"] for i in items if i["price"] is not None and i["flag"] != "deposit") + sum(i["price"] for i in items if i["flag"] == "deposit") + out["deposits"], 2)
    cands = [t for t in (out["total"], out["pay_total"]) if t is not None]
    if cands and items and items[-1]["price"] in cands and abs(s - items[-1]["price"] - cands[0]) < 0.015:
        items.pop(); s = round(s - cands[0], 2)                 # a garbled 'Visa 68,73' line that slipped in as an item
    out["sum"] = s
    out["sum_ok"] = any(abs(s - t) < 0.015 for t in cands)
    if out["total"] is None and out["pay_total"] is not None: out["total"] = out["pay_total"]
    if out["total"] is not None and out["pay_total"] is not None and abs(out["total"] - out["pay_total"]) > 0.015:
        out["warnings"].append("total_conflict")
        if abs(s - out["total"]) > 0.015: out["total"] = out["pay_total"]   # SUMME digits misread? trust the card line unless the items confirm SUMME
    if not items: out["warnings"].append("no_items")
    if out["total"] is None: out["warnings"].append("no_total")
    elif not out["sum_ok"]: out["warnings"].append("sum_mismatch")
    if any(i["flag"] == "unreadable" or i["price"] is None for i in items): out["warnings"].append("unreadable_price")
    return out


# ---------------------------------------------------------------- matching receipt lines to list items
def _norm(s):
    s = s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def _tokens(s):
    return [t for t in _norm(s).split() if len(t) >= 3 and not t.isdigit()]


def similarity(receipt_name, item_name):
    """0..1 – abbreviation-tolerant: 'BIO MESSM.TEE' ~ 'Meßmer Tee', 'Schi-Käse-Crois' ~ 'Croissants'."""
    a, b = _tokens(receipt_name), _tokens(item_name)
    if not a or not b: return 0.0
    best = 0.0
    for x in a:
        for y in b:
            if x == y: sc = 1.0
            elif (len(x) >= 4 and y.startswith(x)) or (len(y) >= 4 and x.startswith(y)): sc = 0.9
            elif len(x) >= 4 and len(y) >= 4 and (x[:4] == y[:4]): sc = 0.75
            else: sc = difflib.SequenceMatcher(None, x, y).ratio() * 0.85
            best = max(best, sc)
    whole = difflib.SequenceMatcher(None, _norm(receipt_name), _norm(item_name)).ratio()
    return round(max(best, whole), 3)


def match(items, candidates, learned=None, min_score=0.6):
    """items: parsed receipt lines; candidates: [{id, name}] (trip lines). learned: {norm receipt name: item name}.
    Adds 'match' (candidate id or None) and 'score' to each item; each candidate is used at most once."""
    learned = learned or {}
    used = set()
    scored = []
    for idx, it in enumerate(items):
        key = _norm(it["name"]).strip()
        if key in learned:
            c = next((c for c in candidates if c["name"].strip().lower() == learned[key].strip().lower()), None)
            if c: scored.append((1.5, idx, c["id"])); continue
        for c in candidates:
            sc = similarity(it["name"], c["name"])
            if sc >= min_score: scored.append((sc, idx, c["id"]))
    for it in items: it["match"] = None; it["score"] = 0.0
    for sc, idx, cid in sorted(scored, reverse=True):
        if items[idx]["match"] is not None or cid in used: continue
        items[idx]["match"] = cid; items[idx]["score"] = min(sc, 1.0); used.add(cid)
    return items


# ---------------------------------------------------------------- server glue (jobs live in memory + a small per-profile json)
import base64, json, random
import core

JOBS = {}                 # id -> {"state": pending|done|error, "result": {...}, "t": created}
JOBS_LOCK = threading.Lock()
MAX_JOBS = 20
MAP_FILE = "receipt_map.json"      # learned: normalised receipt name -> list item name


def load_map():
    return core.read_json(core.P(MAP_FILE), {})


def learn(pairs):
    """pairs: {receipt name: item name} confirmed by the user in the review screen."""
    m = load_map()
    for k, v in pairs.items():
        k2 = _norm(str(k))[:60].strip(); v2 = str(v)[:80].strip()
        if k2 and v2: m[k2] = v2
    if len(m) > 2000: m = dict(list(m.items())[-2000:])
    core.write_json(core.P(MAP_FILE), m)
    return len(m)


def start_job(data_url, candidates):
    """Decode the photo, write it to a temp file, OCR it in the background. Returns the job id."""
    if not tesseract_ok(): raise ValueError("tesseract not installed")
    m = re.match(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=\s]+)$", data_url or "")
    if not m: raise ValueError("photo must be a data: image URL")
    try: raw = base64.b64decode(m.group(2), validate=False)
    except Exception: raise ValueError("bad image data")
    if len(raw) < 1000: raise ValueError("image too small")
    jid = f"{int(time.time())}{random.randint(1000, 9999)}"
    fd, path = tempfile.mkstemp(prefix="sl-receipt-", suffix="." + m.group(1).replace("jpeg", "jpg"))
    with os.fdopen(fd, "wb") as f: f.write(raw)
    with JOBS_LOCK:
        for k in sorted(JOBS)[:-MAX_JOBS]: JOBS.pop(k, None)
        JOBS[jid] = {"state": "pending", "t": time.time(), "result": None}
    cands = [{"id": c.get("id"), "name": str(c.get("name", ""))[:80]} for c in (candidates or [])[:300] if isinstance(c, dict) and c.get("name")]
    learned = load_map()
    def run():
        try:
            r = scan_file(path)
            match(r["items"], cands, learned)
            r["text"] = r["text"][:20000]
            with JOBS_LOCK: JOBS[jid].update(state="done", result=r)
        except (subprocess.TimeoutExpired, TimeoutError):
            with JOBS_LOCK: JOBS[jid].update(state="error", result={"error": "ocr timeout"})
        except Exception as e:
            print("receipt job failed:", e)
            with JOBS_LOCK: JOBS[jid].update(state="error", result={"error": str(e)[:200]})
        finally:
            try: os.remove(path)                      # the photo is never kept
            except OSError: pass
    core.bg(run)
    return jid


def job_status(jid):
    with JOBS_LOCK:
        j = JOBS.get(str(jid)[:24])
        if not j: return {"state": "unknown"}
        return {"state": j["state"], "result": j["result"], "age": int(time.time() - j["t"])}
