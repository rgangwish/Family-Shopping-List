"""Coarse offer groups (Lebensmittel, Spielzeug, Möbel …) on top of marktguru's ~540 fine categories.

marktguru only exposes the leaf categories + an (unnamed) parentId, so the parent clusters are mapped by hand here.
Offers without a known category id (e.g. NORMA) are classified by keywords in theme/product name.
"""
import json
import os
import re

from core import HERE

GROUPS = [  # id, German, English, emoji
    ("fruit", "Obst & Gemüse", "Fruit & veg", "🥦"),
    ("meat", "Fleisch, Wurst & Fisch", "Meat & fish", "🥩"),
    ("dairy", "Molkerei & Eier", "Dairy & eggs", "🧀"),
    ("bakery", "Brot & Backen", "Bread & baking", "🍞"),
    ("pantry", "Vorrat & Fertiggerichte", "Pantry & ready meals", "🥫"),
    ("frozen", "Tiefkühl", "Frozen", "🧊"),
    ("sweets", "Süßes & Snacks", "Sweets & snacks", "🍫"),
    ("drinks", "Getränke", "Drinks", "🥤"),
    ("alcohol", "Wein, Bier & Spirituosen", "Alcohol", "🍷"),
    ("drug", "Drogerie & Kosmetik", "Health & beauty", "🧴"),
    ("baby", "Baby", "Baby", "🍼"),
    ("house", "Haushalt & Küche", "Household & kitchen", "🧹"),
    ("furniture", "Möbel & Wohnen", "Furniture & home", "🛋️"),
    ("toys", "Spielzeug", "Toys", "🧸"),
    ("fashion", "Kleidung & Schuhe", "Clothing & shoes", "👕"),
    ("tech", "Elektronik", "Electronics", "📱"),
    ("diy", "Baumarkt & Garten", "DIY & garden", "🔧"),
    ("pets", "Tierbedarf", "Pets", "🐾"),
    ("leisure", "Sport, Freizeit & Auto", "Sport, leisure & car", "⚽"),
    ("season", "Saison & Geschenke", "Seasonal & gifts", "🎁"),
    ("other", "Sonstiges", "Other", "📦"),
]
GROUP_IDS = [g[0] for g in GROUPS]

# marktguru parentId -> group
_PARENT = {
    147: "fruit", 149: "fruit", 101: "fruit",
    103: "meat", 104: "meat", 106: "meat",
    107: "dairy",
    191: "bakery", 23: "bakery", 110: "bakery",
    16: "pantry", 108: "pantry", 112: "pantry", 113: "pantry", 115: "pantry", 116: "pantry", 119: "pantry", 174: "pantry", 187: "pantry", 473: "pantry",
    120: "frozen",
    20: "sweets", 102: "sweets",
    69: "drinks", 193: "drinks",
    70: "alcohol", 363: "alcohol", 364: "alcohol", 454: "alcohol", 497: "alcohol",
    10: "drug", 17: "drug", 35: "drug", 126: "drug", 137: "drug", 402: "drug", 414: "drug",
    136: "baby",
    50: "house", 143: "house", 415: "house", 398: "house", 218: "house",
    3: "furniture", 97: "furniture", 144: "furniture",
    5: "toys",
    94: "fashion", 95: "fashion", 129: "fashion", 427: "fashion", 428: "fashion",
    12: "tech", 32: "tech", 122: "tech", 124: "tech", 125: "tech", 204: "tech",
    15: "diy", 19: "diy", 26: "diy", 28: "diy", 53: "diy", 142: "diy", 378: "diy", 382: "diy", 383: "diy", 384: "diy",
    385: "diy", 386: "diy", 387: "diy", 390: "diy", 392: "diy",
    8: "pets", 83: "pets", 85: "pets", 90: "pets", 91: "pets", 93: "pets",
    6: "leisure", 22: "leisure", 4: "leisure", 11: "leisure", 14: "leisure",
    630: "season",
}
_ROOT_NAME = {"Schreibwaren": "leisure", "Musikinstrumente": "leisure", "Tabakzubehör": "other",
              "Sonnenschutzsystem": "diy", "Babymöbel": "baby"}
_CAT_FIX = {"Feuerwerk": "season", "Kinderwagen": "baby", "Uhren": "furniture", "Leuchten": "furniture",
            "Grills": "house", "Grillzubehör": "house", "Fitnessartikel": "leisure"}

_CAT_GROUP = {}
try:
    for c in json.load(open(os.path.join(HERE, "data", "mg_categories.json"), encoding="utf-8")):
        g = _CAT_FIX.get(c["name"]) or _PARENT.get(c["parentId"]) or _ROOT_NAME.get(c["name"])
        if g: _CAT_GROUP[c["id"]] = g
except Exception as e:
    print("groups: category file missing:", e)

# keyword fallback (theme name first, then product/brand text) – order matters, first hit wins
_KW = [
    ("toys", r"spielzeug|walkie|bausteine|spiel mit|\bspiel(e|en)?\b|puzzle|lego|playmobil|puppe|plüsch|bauklötze|kuscheltier|brettspiel|kinderspiel"),
    ("baby", r"\bbaby|windel|schnuller|kinderwagen"),
    ("pets", r"hund|katze|katzen|tierfutter|haustier|vogel"),
    ("fashion", r"socken|hose|pant\b|jacke|pullover|shirt|schuh|stiefel|unterwäsche|bh\b|slip|strumpf|mütze|schal\b|handschuh|mein look|mode|jeans|bademantel|pyjama|schlafanzug|leggings"),
    ("tech", r"akku|kopfhörer|lautsprecher|\btv\b|fernseher|\btablet\b|smartphone|handy|usb|ladegerät|powerbank|bluetooth|kamera|drucker|laptop|notebook|smartwatch|batterie"),
    ("diy", r"werkzeug|bohr|schrauber|säge|projekt|do it yourself|heimwerk|garten|pflanze|blumen|rasen|leiter|farbe|\black\b|lackier|kleber|dübel|schraube"),
    ("furniture", r"möbel|bettwäsche|regal|schrank|tisch|stuhl|sessel|sofa|matratze|bett|kissen|decke|teppich|lampe|leuchte|licht|deko|dekoration|kerze|vorhang|gardine|bild(er)?rahmen|spiegel|lichterzauber|kuschel|wohn"),
    ("house", r"küche|tücher|\bwc\b|topf|pfanne|messer|besteck|geschirr|\bglas\b|gläser|becher|dose|box|aufbewahrung|staubsauger|bügel|wasch|reinig|putz|spül|müll|toilettenpapier|küchenrolle|taschentuch|haushalt|kaffeemaschine|mixer|toaster|fritteuse|airfryer|wasserkocher|backform|backofen"),
    ("drug", r"shampoo|tabletten|dusch|creme|lotion|zahn|deo|parfum|parfüm|duft|rasier|pflege|kosmetik|make-?up|nagellack|seife|haar|tampon|binden|vitamin|schmerz|erkältung|nasenspray|pflaster"),
    ("alcohol", r"\bwein|weißbier|\bigt\b|\bdoc\b|riesling|primitivo|pinot|negroamaro|qualitätswein|vino|chardonnay|merlot|cabernet|sekt|prosecco|champagner|\bbier\b|pils|weizen|whisk|wodka|vodka|\bgin\b|\brum\b|likör|schnaps|brand\b|cocktail|aperol|glühwein"),
    ("drinks", r"wasser|saft|cola|limo|limonade|eistee|tee\b|caffè|crema|energy[- ]?drink|kaffee|espresso|\btee\b|kakao|softdrink|getränk|schorle"),
    ("frozen", r"tiefkühl|\btk\b|eis\b|eiscreme|pizza"),
    ("fruit", r"äpfel|apfel|banane|orange|mandarine|clementine|birne|trauben|beeren|erdbeer|kiwi|ananas|mango|avocado|zitrone|tomate|gurke|paprika|salat|kartoffel|zwiebel|möhre|karotte|kohl|brokkoli|blumenkohl|pilze|champignon|obst|gemüse"),
    ("meat", r"fleisch|hähnchen|hühn|pute|schwein|rind|lamm|hack|steak|schnitzel|wurst|salami|schinken|speck|bratwurst|fisch|lachs|garnelen|thunfisch|forelle|hering"),
    ("dairy", r"milch|käse|cheddar|gouda|joghurt|quark|butter|sahne|schmand|frischkäse|mozzarella|\beier\b|margarine|pudding|dessert"),
    ("bakery", r"brot|brötchen|toast|kuchen|torte|mehl|zucker|backmischung|hefe|backen|stollen|lebkuchen|plätzchen|spekulatius|keks|waffel|croissant"),
    ("sweets", r"schoko|toffee|törtchen|früchte mischung|brezel|bueno|kinder riegel|praline|bonbon|gummibär|fruchtgummi|chips|nüsse|nuss|erdnuss|snack|riegel|marzipan|süßigkeit|cracker|popcorn|lutscher|adventskalender|weihnachtsmann|nikolaus"),
    ("pantry", r"nudel|pasta|spaghetti|fusilli|penne|reis|konserve|dose|soße|sauce|ketchup|mayo|senf|öl\b|olivenöl|essig|gewürz|salz|pfeffer|honig|marmelade|konfitüre|aufstrich|müsli|cerealien|cornflakes|suppe|fertiggericht|food|gourmet|genuss|küche|festtag|asia|mediterran|linsen|bohnen|mais|pesto|brühe"),
    ("season", r"geschenk|weihnacht|advent|silvester|feuerwerk|ostern|halloween|valentin|black weekend|black friday|nikolaus"),
    ("leisure", r"sport|fitness|fahrrad|bike|auto\b|kfz|reifen|camping|outdoor|buch|bücher|schreib|stift|block|koffer|rucksack|tasche|fußball|tischtennis|hantel|yoga"),
]
_KW = [(g, re.compile(p, re.I)) for g, p in _KW]


_IND_GROUP = {1011: "diy", 1025: "tech", 1003: "furniture", 1004: "fashion", 1007: "toys", 1027: "pets"}


def group_of(o):
    g = _CAT_GROUP.get(o.get("catId")) or _IND_GROUP.get(o.get("ind"))
    if g: return g
    for text in (o.get("product") or "", (o.get("product") or "") + " " + (o.get("desc") or ""), o.get("cat") or ""):
        for gid, rx in _KW:
            if rx.search(text): return gid
    return "other"
