#!/usr/bin/env python3
"""Static checks (no server needed, < 1 s): Python syntax, JS syntax (if node is present), duplicate JS function
names (the Plan/Deals pickStore collision class of bug), onclick handlers that reference undefined functions,
and i18n keys used in code but missing in de/en."""
import ast, collections, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = []


def check(name, ok, info=""):
    print(("  ok   " if ok else "  FAIL ") + name + (f"  [{info}]" if info and not ok else ""))
    if not ok: fails.append(name)


# Python syntax
bad = []
for fn in os.listdir(ROOT):
    if fn.endswith(".py") and "_backup" not in fn:
        try: ast.parse(open(os.path.join(ROOT, fn), encoding="utf-8").read())
        except SyntaxError as e: bad.append(f"{fn}:{e.lineno}")
check("python syntax", not bad, str(bad))

js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()

# JS syntax via node (optional)
if shutil.which("node"):
    r = subprocess.run(["node", "--check", os.path.join(ROOT, "static", "app.js")], capture_output=True, text=True)
    check("js syntax (node --check)", r.returncode == 0, r.stderr[:200])
else:
    print("  skip js syntax (node not installed)")

# duplicate top-level function names
names = re.findall(r"^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)", js, re.M)
dups = [n for n, c in collections.Counter(names).items() if c > 1]
check("no duplicate JS functions", not dups, str(dups))

# handlers referenced in HTML / templates must exist
defined = set(names) | set(re.findall(r"^(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=", js, re.M))
calls = set()
for src in (js, html):
    for m in re.finditer(r"on(?:click|change|input|submit|keydown|keyup|blur|focus|touchstart|touchend|pointerdown)=\\?\"([^\"]*)", src):
        calls |= set(re.findall(r"(?<![.\w$])([A-Za-z_$][\w$]*)\s*\(", m.group(1)))
builtin = {"if", "confirm", "prompt", "alert", "setTimeout", "String", "Number", "parseInt", "encodeURIComponent", "Option", "fetch", "Date", "$"}
missing = sorted(calls - defined - builtin)
check("all onclick handlers defined", not missing, str(missing))

# i18n: every t('key') must exist in both languages
blk = js[js.index("const I18N={"):js.index("\n};", js.index("const I18N={"))]
i_en = blk.index("\n en:{")
m = (blk[:i_en], blk[i_en:]) if i_en > 0 else None
if m:
    # keys appear as  ,key:'  or  {key:'  (values may contain colons, so anchor on the quote that follows)
    keyre = r"(?:^|[,{]\s*)([A-Za-z_]\w*):(?=['`\"])"
    de = set(re.findall(keyre, m[0], re.M)); en = set(re.findall(keyre, m[1], re.M))
    used = set(re.findall(r"\bt\('([A-Za-z_]\w*)'\)", js)) | set(re.findall(r'data-i18n(?:-ph)?="([A-Za-z_]\w*)"', html))
    check("i18n keys present in de", not (used - de), str(sorted(used - de))[:300])
    check("i18n keys present in en", not (used - en), str(sorted(used - en))[:300])
    check("i18n de/en symmetric", not (de ^ en), str(sorted(de ^ en))[:300])
else:
    print("  skip i18n (dictionary not found)")



# SEC-02: never interpolate data into JavaScript inside on*="" attributes – HTML-escaping does not protect that context.
import re as _re
_js = open(os.path.join(os.path.dirname(__file__), "..", "static", "app.js"), encoding="utf-8").read()
_bad = _re.findall(r'on[a-z]+="[^"]*\'\$\{[^"]*"', _js)
check("SEC-02: no data interpolated into inline event handlers", not _bad, str(_bad[:3]))
_app = open(os.path.join(os.path.dirname(__file__), "..", "app.py"), encoding="utf-8").read()
check("SEC-03A: no GET login form", "method=get action=/login" not in _app and 'q.get("pin")' not in _app)
_sw = open(os.path.join(os.path.dirname(__file__), "..", "static", "sw.js"), encoding="utf-8").read()
check("SEC-07A: service worker uses an allowlist + identity-scoped keys", "OFFLINE_OK" in _sw and "ident(e.request)" in _sw and "webmanifest" not in _sw.split("const SHELL")[1].split("\n")[0])
check("SEC-22: no GET tunnel left anywhere", "GET_TUNNEL" not in _app and "?data=" not in _js)
# v44 (audit follow-up): start scripts and docs must not carry a real-looking PIN; pin.txt stays untracked
import re as _re, glob as _glob
_root = os.path.join(os.path.dirname(__file__), "..")
_hard = []
for _f in _glob.glob(os.path.join(_root, "windows", "*")) + _glob.glob(os.path.join(_root, "linux", "*")) + [os.path.join(_root, "Dockerfile"), os.path.join(_root, "README.md")]:
    if os.path.basename(_f) == "pin.txt" or not os.path.isfile(_f): continue
    for _m in _re.finditer(r"APP_PIN\s*=\s*['\"]?(\d{4,})", open(_f, encoding="utf-8", errors="replace").read()):
        _hard.append((os.path.basename(_f), _m.group(1)))
check("SEC-30: no hard-coded numeric APP_PIN in scripts/docs", not _hard, _hard)
check("SEC-30: windows/pin.txt is git-ignored", "windows/pin.txt" in open(os.path.join(_root, ".gitignore"), encoding="utf-8").read())
check("SEC-30: server_beenden only kills this app's pythonw", "app.py" in open(os.path.join(_root, "windows", "server_beenden.bat"), encoding="utf-8").read() and "taskkill /f /im pythonw.exe" not in open(os.path.join(_root, "windows", "server_beenden.bat"), encoding="utf-8").read())
print(("ALL GOOD" if not fails else "FAILED: " + ", ".join(fails)))
sys.exit(1 if fails else 0)
