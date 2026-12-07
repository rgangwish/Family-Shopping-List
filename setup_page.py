"""/setup – one-page phone onboarding: QR code of this server, Tailscale links, platform-specific
"add to home screen" steps, print view.  Public (contains no secrets – the PIN is never shown)."""
import html
import io
import os
import sys

from core import HERE

sys.path.insert(0, os.path.join(HERE, "vendor"))
try:
    import qrcode
    import qrcode.image.svg
except Exception:  # vendor folder missing – page still works without the QR image
    qrcode = None


def qr_svg(data):
    if not qrcode: return ""
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=1)
    q.add_data(data); q.make(fit=True)
    img = q.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    b = io.BytesIO(); img.save(b)
    s = b.getvalue().decode()
    return s[s.index("<svg"):]


def setup_html(base_url, lang="de"):
    de = lang != "en"
    u = html.escape(base_url.rstrip("/") + "/")
    T = (lambda a, b: a if de else b)
    qr = qr_svg(base_url.rstrip("/") + "/")
    return f"""<!doctype html><html lang="{'de' if de else 'en'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{T('Einkaufsliste – Einrichtung', 'Shopping list – setup')}</title>
<link rel="icon" href="/static/icon-192.png">
<style>
:root{{--acc:#15803d;--acc2:#dcfce7;--fg:#111827;--mut:#6b7280;--line:#e5e7eb;--bg:#f6f7f8;--card:#fff}}
@media(prefers-color-scheme:dark){{:root{{--fg:#f3f4f6;--mut:#9ca3af;--line:#374151;--bg:#0b0f14;--card:#141a21;--acc2:#14532d}}}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--fg)}}
main{{max-width:560px;margin:0 auto;padding:20px 16px 48px}}
h1{{font-size:1.45em;margin:0 0 4px}}.sub{{color:var(--mut);margin:0 0 18px}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin:0 0 14px}}
.qr{{display:flex;flex-direction:column;align-items:center;gap:10px;text-align:center}}
.qr svg{{width:min(62vw,240px);height:auto;background:#fff;border-radius:12px;padding:8px}}
.url{{font-family:ui-monospace,Menlo,monospace;font-size:.9em;word-break:break-all;background:var(--bg);border-radius:8px;padding:8px 10px}}
.step{{display:grid;grid-template-columns:2.2em 1fr;gap:10px;align-items:start;padding:12px 0;border-top:1px solid var(--line)}}.step:first-of-type{{border-top:0;padding-top:4px}}
.n{{width:2em;height:2em;border-radius:50%;background:var(--acc2);color:var(--acc);font-weight:800;display:flex;align-items:center;justify-content:center}}
.step b{{display:block;margin-bottom:2px}}.step p{{margin:0;color:var(--mut)}}
.btn{{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;border:0;border-radius:12px;padding:.65em 1.1em;font:inherit;font-weight:600;cursor:pointer;margin:6px 6px 0 0}}
.btn.g{{background:var(--acc2);color:var(--acc)}}
.tabs{{display:flex;gap:6px;margin-bottom:10px}}.tabs button{{flex:1;font:inherit;padding:.5em;border-radius:10px;border:1px solid var(--line);background:var(--card);color:var(--fg)}}.tabs button.on{{background:var(--acc);color:#fff;border-color:var(--acc)}}
.pl{{display:none}}.pl.on{{display:block}}
.ok{{background:var(--acc2);color:var(--acc);padding:10px 12px;border-radius:10px;font-weight:600}}
.xs{{font-size:.8em;color:var(--mut)}}
@media print{{body{{background:#fff;color:#000}}.card{{border-color:#999;break-inside:avoid}}.noprint{{display:none!important}}.pl{{display:block!important}}.tabs{{display:none}}main{{max-width:none}}}}
</style></head><body><main>
<h1>🛒 {T('Einkaufsliste einrichten', 'Set up the shopping list')}</h1>
<p class="sub">{T('In 3 Schritten aufs Handy – dauert etwa zwei Minuten.', 'On your phone in 3 steps – about two minutes.')}</p>

<div class="card qr">{qr or ''}<div class="url">{u}</div>
<div class="noprint"><button class="btn g" onclick="navigator.clipboard&&navigator.clipboard.writeText('{u}').then(()=>this.textContent='✓')">{T('Link kopieren', 'Copy link')}</button>
<button class="btn g" onclick="if(navigator.share)navigator.share({{title:'Einkaufsliste',url:'{u}'}})">{T('Link teilen', 'Share link')}</button>
<button class="btn g" onclick="print()">{T('Drucken', 'Print')}</button></div>
<p class="xs">{T('Am anderen Handy: Kamera öffnen, QR-Code scannen, Link antippen – diese Seite öffnet sich dort und führt weiter.',
                 'On the other phone: open the camera, scan the QR code, tap the link – this page opens there and guides you on.')}</p></div>

<div class="card noprint"><b>{T('Jemanden außerhalb der Familie einladen?', 'Inviting someone outside the family?')}</b>
<p class="xs" style="margin:4px 0 8px">{T('Ohne Tailscale und ohne Konto – per Einladungslink/QR.', 'No Tailscale, no account – via invite link/QR.')}</p>
<a class="btn g" href="/invite?lang={'de' if de else 'en'}">{T('Einladungsseite öffnen', 'Open the invite page')}</a></div>

<div class="card">
<div class="step"><div class="n">1</div><div><b>{T('Tailscale installieren und anmelden', 'Install Tailscale and sign in')}</b>
<p>{T('Der Server läuft zuhause; Tailscale verbindet das Handy sicher damit – auch unterwegs. Mit demselben Konto anmelden wie am PC.',
      'The server runs at home; Tailscale connects the phone to it securely – also away from home. Sign in with the same account as on the PC.')}</p>
<a class="btn" href="https://apps.apple.com/app/tailscale/id1470499037" target="_blank" rel="noopener"> App Store</a>
<a class="btn" href="https://play.google.com/store/apps/details?id=com.tailscale.ipn" target="_blank" rel="noopener">▶ Google Play</a>
<p class="xs" style="margin-top:6px">{T('Danach Tailscale einmal öffnen und den Schalter auf „Connected“ stellen.', 'Then open Tailscale once and switch it to “Connected”.')}</p></div></div>

<div class="step"><div class="n">2</div><div><b>{T('App öffnen', 'Open the app')}</b>
<p>{T('Diesen Link im Browser öffnen – iPhone: Safari, Android: Chrome (nicht aus WhatsApp/Mail heraus).', 'Open this link in the browser – iPhone: Safari, Android: Chrome (not from inside WhatsApp/Mail).')}</p>
<a class="btn" href="{u}">{T('Einkaufsliste öffnen', 'Open the shopping list')}</a></div></div>

<div class="step"><div class="n">3</div><div><b>{T('Zum Startbildschirm hinzufügen', 'Add to home screen')}</b>
<div class="tabs noprint"><button id="tb-ios" onclick="pl('ios')">iPhone</button><button id="tb-android" onclick="pl('android')">Android</button></div>
<div class="pl" id="pl-ios"><p><b style="display:inline">Safari:</b> {T('unten das Teilen-Symbol', 'tap the Share icon at the bottom')} <span style="font-size:1.2em">⎙</span> → <b style="display:inline">„{T('Zum Home-Bildschirm', 'Add to Home Screen')}“</b> → {T('„Hinzufügen“', '“Add”')}.
{T('Die Liste startet danach als eigene App, ohne Browserleiste, mit Offline-Ansicht im Laden.', 'The list then launches as its own app, without browser bars, with an offline view in the shop.')}</p></div>
<div class="pl" id="pl-android"><p><b style="display:inline">Chrome:</b> {T('oben rechts', 'top right')} <b style="display:inline">⋮</b> → <b style="display:inline">„{T('App installieren', 'Install app')}“</b> ({T('oder', 'or')} „{T('Zum Startbildschirm hinzufügen', 'Add to Home screen')}“). {T('Meist erscheint die Einladung auch von selbst unten im Bild.', 'Usually the install banner also appears by itself at the bottom.')}</p>
<button class="btn noprint" id="ibtn" style="display:none" onclick="installEvt&&installEvt.prompt()">{T('Jetzt installieren', 'Install now')}</button></div>
</div></div>

<div class="step"><div class="n">4</div><div><b>{T('PIN eingeben', 'Enter the PIN')}</b>
<p>{T('Beim ersten Start fragt die App nach der PIN (steht nicht hier – bitte persönlich weitergeben). Das Gerät bleibt danach angemeldet.',
      'On first launch the app asks for the PIN (not shown here – pass it on in person). The device stays signed in afterwards.')}</p></div></div>
</div>

<div class="card noprint" id="done" style="display:none"><div class="ok">✓ {T('Läuft bereits als installierte App auf diesem Gerät.', 'Already running as an installed app on this device.')}</div></div>

<p class="xs">{T('Fehlersuche: Seite lädt nicht → Tailscale „Connected“? Server-PC an? · Kein „Zum Home-Bildschirm“ → Link wirklich in Safari/Chrome geöffnet? · Englisch: ', 'Troubleshooting: page won’t load → Tailscale “Connected”? Server PC on? · No “Add to Home Screen” → is the link really open in Safari/Chrome? · German: ')}
<a href="/setup?lang={'en' if de else 'de'}">{'English' if de else 'Deutsch'}</a></p>
</main>
<script>
var ua=navigator.userAgent,ios=/iPhone|iPad|iPod/.test(ua)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
function pl(k){{document.querySelectorAll('.pl').forEach(function(e){{e.classList.toggle('on',e.id==='pl-'+k)}});document.querySelectorAll('.tabs button').forEach(function(b){{b.classList.toggle('on',b.id==='tb-'+k)}});}}
pl(ios?'ios':'android');
var installEvt=null;window.addEventListener('beforeinstallprompt',function(e){{e.preventDefault();installEvt=e;document.getElementById('ibtn').style.display='';}});
if(window.matchMedia('(display-mode: standalone)').matches||navigator.standalone)document.getElementById('done').style.display='';
</script></body></html>"""
