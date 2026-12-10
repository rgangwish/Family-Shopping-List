#!/usr/bin/env python3
"""Receipt parser regression tests (v42). Fixtures are *OCR text* of real receipts (tesseract output, warts and all),
so the parser is tested against exactly what it gets in production. No tesseract needed for this suite.
Run:  python3 tests/test_receipts.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import receipt

fails = 0
def check(name, cond, info=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + (f"  ({info})" if info and not cond else ""))
    if not cond: fails += 1

def fx(name):
    return open(os.path.join(HERE, "receipts", name + ".txt"), encoding="utf-8").read()

# --- whole receipts: store, date, total, and the item sum adds up to the printed total
GOOD = {  # name: (store, date, total, n_items_min)
    "edeka": ("Edeka", "2026-12-09", 68.73, 14),
    "lidl_wittlich": ("Lidl", "2026-12-07", 28.55, 4),
    "rofu": ("Rofu", "2026-12-09", 43.33, 6),
    "bakery": ("Bäckerei", "2026-12-09", 11.39, 2),
    "charity": ("Kinderschutzbund", "2026-11-16", 52.00, 8),
}
for name, (store, date, total, n) in GOOD.items():
    r = receipt.parse(fx(name))
    check(f"{name}: store {store}", r["store"] == store, r["store"])
    check(f"{name}: date {date}", r["date"] == date, r["date"])
    check(f"{name}: total {total}", r["total"] == total, str(r["total"]))
    check(f"{name}: ≥{n} items", len(r["items"]) >= n, str(len(r["items"])))
    check(f"{name}: items add up to the total", r["sum_ok"], f"sum {r['sum']} vs {r['total']} {r['warnings']}")

# --- the hard ones: must not crash, must flag the problem instead of inventing numbers
r = receipt.parse(fx("lidl_salmtal"))
check("lidl_salmtal: store + total still found", r["store"] == "Lidl" and r["total"] == 41.03)
check("lidl_salmtal: sum mismatch is flagged", "sum_mismatch" in r["warnings"] and not r["sum_ok"])
check("lidl_salmtal: unreadable prices flagged, not guessed", any(i["price"] is None for i in r["items"]) and "unreadable_price" in r["warnings"])
check("lidl_salmtal: deposit return kept apart", r["deposits"] == -0.5)
check("lidl_salmtal: Lidl Plus / Preisvorteil folded into items", any(i["discount"] < 0 for i in r["items"]))
r = receipt.parse(fx("charity_stripe"))
check("charity_stripe: total found despite the orange stripe", r["total"] == 33.0 and r["store"] == "Kinderschutzbund")
check("charity_stripe: mismatch flagged", not r["sum_ok"])
check("empty text -> no crash", receipt.parse("")["warnings"] == ["no_items", "no_total"])

# --- line-level rules
def one(text):
    return receipt.parse("LIDL\n" + text + "\nzu zahlen 99,99")["items"]
it = one("DEK.SCHMETTER 3,29 € x 2 6,58 A")
check("EDEKA qty line: unit x qty", it[0]["qty"] == 2 and it[0]["unit"] == 3.29 and it[0]["price"] == 6.58)
it = one("Schi-Käse-Crois 0,79x 3 2,31 A")
check("Lidl qty line: misread total corrected from unit x qty", it[0]["price"] == 2.37 and it[0]["flag"] == "check")
it = one("Martinsbrezel\n2 St.x 2,45 €/St. 4,90€")
check("bakery: name line + qty line", it and it[0]["name"] == "Martinsbrezel" and it[0]["price"] == 4.9 and it[0]["qty"] == 2)
it = one("Make it Mini Minecraft 11,99 A\n50 % versch. Artikel -6,00")
check("percent discount folded into the item", it[0]["price"] == 5.99 and it[0]["discount"] == -6.0)
it = one("Windlichter-0521549 4,99 B\nPreisvorte' | -1,00\nRABATT 20% -0,80")
check("two discounts on one item", it[0]["price"] == 3.19)
it = one("Antipasti Feta 2,393A")
check("doubled digit -> price with 'check' flag", it[0]["price"] == 2.39 and it[0]["flag"] == "check")
it = one("Gr.oliv.Zitr.Kräuter 1,9A")
check("missing digit -> unreadable, price None", it[0]["price"] is None and it[0]["flag"] == "unreadable")
it = one("1 TCM LED-KUGEL 14,99*B")
check("EDEKA '*B' tail + stray leading digit", it[0]["name"] == "TCM LED-KUGEL" and it[0]["price"] == 14.99)
it = one("Pfandrückgabe -2 x 0,25 -0,50\nMilch 1,09 A")
check("deposit line is not an item", all("pfand" not in i["name"].lower() for i in it) and it[-1]["name"] == "Milch")
it = one("EAN: 4033477382955\nGeflügelter Drache 9,95 A\nREG 23.11.2026 18:06\nTel. 06578 / 984150")
check("EAN / REG / Tel lines skipped", [i["name"] for i in it] == ["Geflügelter Drache"])
r = receipt.parse("EDEKA\nMilch 1,09 A\nSUMME € 1,09\nVisa € 1,09\nMwSt 7% 0,07")
check("MwSt table after total ignored", len(r["items"]) == 1 and r["total"] == 1.09 and r["sum_ok"])
r = receipt.parse("EDEKA\nMilch 1,09 A\nSUMME € 1,89\nVisa € 1,09")
check("SUMME misread, card line agrees with items -> card total", r["total"] == 1.09 and "total_conflict" in r["warnings"])

# --- matching receipt lines to list items
cands = [{"id": 1, "name": "Meßmer Tee"}, {"id": 2, "name": "Brioche"}, {"id": 3, "name": "Oblaten"}, {"id": 4, "name": "Milch"}, {"id": 5, "name": "Croissants"}]
items = receipt.match(receipt.parse(fx("edeka"))["items"], cands)
by = {i["name"]: i["match"] for i in items}
check("match: BIO MESSM.TEE -> Meßmer Tee", by.get("BIO MESSM.TEE") == 1)
check("match: *.BRIOCHE -> Brioche (used once)", [i["match"] for i in items].count(2) == 1)
check("match: Milch not assigned to anything", 4 not in [i["match"] for i in items])
items = receipt.match([{"name": "Schi-Käse-Crois", "price": 2.37, "qty": 3, "unit": 0.79, "discount": 0, "flag": ""}], cands)
check("match: abbreviation Crois -> Croissants", items[0]["match"] == 5 and items[0]["score"] >= 0.6)
items = receipt.match([{"name": "G&G SCHOK.TROPF.VM", "price": 0.99, "qty": 1, "unit": None, "discount": 0, "flag": ""}], cands, learned={"g g schok tropf vm": "Milch"})
check("match: learned assignment wins", items[0]["match"] == 4)
check("similarity symmetric-ish", receipt.similarity("HERZ .MI.BRIOCHE", "Brioche") >= 0.9 and receipt.similarity("DOVE GESCHENKSET", "Milch") < 0.5)

print(f"\n{'ALL GOOD' if not fails else str(fails) + ' FAILED'}")
sys.exit(1 if fails else 0)
