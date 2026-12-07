"""Server-rendered /invite page: create invite links (QR), see and revoke invited devices."""
import html, time
from setup_page import qr_svg

CSS = """
:root{--acc:#15803d;--acc2:#dcfce7;--fg:#111827;--mut:#6b7280;--line:#e5e7eb;--bg:#f6f7f8;--card:#fff;--bad:#b91c1c}
@media(prefers-color-scheme:dark){:root{--fg:#f3f4f6;--mut:#9ca3af;--line:#374151;--bg:#0b0f14;--card:#141a21;--acc2:#14532d}}
*{box-sizing:border-box}body{margin:0;font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:560px;margin:0 auto;padding:20px 16px 48px}
h1{font-size:1.45em;margin:0 0 4px}h2{font-size:.8em;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:18px 0 8px}
.sub{color:var(--mut);margin:0 0 18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px;margin:0 0 14px}
.qr{display:flex;flex-direction:column;align-items:center;gap:10px;text-align:center}
.qr svg{width:min(62vw,240px);height:auto;background:#fff;border-radius:12px;padding:8px}
.url{font-family:ui-monospace,Menlo,monospace;font-size:.85em;word-break:break-all;background:var(--bg);border-radius:8px;padding:8px 10px}
.btn{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;border:0;border-radius:12px;padding:.65em 1.1em;font:inherit;font-weight:600;cursor:pointer;margin:6px 6px 0 0}
.btn.g{background:var(--acc2);color:var(--acc)}.btn.x{background:transparent;color:var(--bad);padding:.3em .5em;margin:0}
.row{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 0;border-top:1px solid var(--line)}.row:first-child{border-top:0}
.row b{display:block}.row small{color:var(--mut)}
input{font:inherit;padding:.55em .7em;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--fg);width:100%}
.ok{background:var(--acc2);color:var(--acc);padding:10px 12px;border-radius:10px;font-weight:600}
.xs{font-size:.8em;color:var(--mut)}
form.inline{display:inline}
"""


def _ago(ts, de):
    s = max(0, time.time() - ts)
    if s < 90: return "gerade eben" if de else "just now"
    if s < 5400: return f"vor {int(s // 60)} min" if de else f"{int(s // 60)} min ago"
    if s < 172800: return f"vor {int(s // 3600)} h" if de else f"{int(s // 3600)} h ago"
    return f"vor {int(s // 86400)} Tagen" if de else f"{int(s // 86400)} days ago"


def invite_html(base_url, ov, new_code=None, lang="de", public=True):
    de = lang != "en"
    T = (lambda a, b: a if de else b)
    base = base_url.rstrip("/")
    parts = [f"""<!doctype html><html lang="{'de' if de else 'en'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{T('Einkaufsliste – Einladen', 'Shopping list – Invite')}</title><link rel="icon" href="/static/icon-192.png">
<style>{CSS}</style></head><body><main>
<h1>👋 {T('Jemanden einladen', 'Invite someone')}</h1>
<p class="sub">{T('Einladungslink erzeugen, QR-Code zeigen lassen, fertig. Die andere Person braucht keine App und kein Konto – nur diesen Link und danach die Familien-PIN.',
                 'Create an invite link, let them scan the QR code, done. The other person needs no app and no account – just this link and, afterwards, the family PIN.')}</p>"""]
    if not public:
        parts.append(f"""<div class="card"><b>{T('Hinweis', 'Note')}</b><p class="xs">{T('Der Einladungs-Modus ist aus (SL_INVITE_ONLY nicht gesetzt). Links funktionieren erst, wenn er in /etc/einkaufsliste.env aktiviert und der Dienst neu gestartet ist.',
                     'Invite mode is off (SL_INVITE_ONLY not set). Links only work once it is enabled in /etc/einkaufsliste.env and the service restarted.')}</p></div>""")
    if new_code:
        link = f"{base}/join/{new_code}"
        inv = next((i for i in ov["invites"] if i["code"] == new_code), None)
        hrs = int(((inv or {}).get("exp", time.time()) - time.time()) / 3600 + 0.5)
        parts.append(f"""<div class="card qr">{qr_svg(link)}<div class="url">{html.escape(link)}</div>
<div><button class="btn g" onclick="navigator.clipboard&&navigator.clipboard.writeText('{html.escape(link)}').then(()=>this.textContent='✓')">{T('Link kopieren', 'Copy link')}</button>
<button class="btn g" onclick="if(navigator.share)navigator.share({{title:'Einkaufsliste',text:'{T('Hier ist unsere Einkaufsliste-App. Link antippen, Familien-PIN eingeben, dann „Zum Home-Bildschirm“:', 'Here is our shopping-list app. Tap the link, enter the family PIN, then “Add to Home Screen”:')}',url:'{html.escape(link)}'}});else location.href='https://wa.me/?text='+encodeURIComponent('{html.escape(link)}')">{T('Per WhatsApp / teilen', 'Share via WhatsApp / …')}</button></div>
<p class="xs">{T(f'Gültig {hrs} h, für {(inv or {}).get("uses", 0)} Gerät(e). Am anderen Handy: Kamera → QR scannen → Link antippen → Familien-PIN eingeben → „Zum Home-Bildschirm“.',
                 f'Valid {hrs} h, for {(inv or {}).get("uses", 0)} device(s). On the other phone: camera → scan QR → tap link → enter family PIN → “Add to Home Screen”.')}</p></div>""")
    parts.append(f"""<div class="card"><form method="post" action="/invite?lang={'de' if de else 'en'}">
<input type="hidden" name="action" value="new">
<label class="xs">{T('Für wen? (optional, z. B. „Nachbarn Müller“)', 'For whom? (optional, e.g. “neighbours”)')}</label>
<input name="label" maxlength="40" placeholder="{T('Name', 'Name')}">
<button class="btn">{T('Neuen Einladungslink erstellen', 'Create new invite link')}</button>
<span class="xs">{T('48 h gültig · 3 Geräte', 'valid 48 h · 3 devices')}</span></form></div>""")
    if ov["invites"]:
        parts.append(f"<h2>{T('Offene Einladungen', 'Open invites')}</h2><div class=\"card\">")
        for i in ov["invites"]:
            hrs = max(0, int((i["exp"] - time.time()) / 3600 + 0.5))
            parts.append(f"""<div class="row"><div><b>{html.escape(i.get('label') or T('Einladung', 'Invite'))}</b><small>{T(f'noch {hrs} h · {i["uses"]}× nutzbar', f'{hrs} h left · {i["uses"]} use(s)')}</small></div>
<div><a class="btn g" href="/invite?show={html.escape(i['code'])}&lang={'de' if de else 'en'}">QR</a>
<form class="inline" method="post" action="/invite?lang={'de' if de else 'en'}"><input type="hidden" name="action" value="revoke"><input type="hidden" name="id" value="{html.escape(i['code'])}"><button class="btn x">✕</button></form></div></div>""")
        parts.append("</div>")
    parts.append(f"<h2>{T('Eingeladene Geräte', 'Invited devices')}</h2><div class=\"card\">")
    if not ov["devices"]:
        parts.append(f"<p class=\"xs\" style=\"margin:0\">{T('Noch keine.', 'None yet.')}</p>")
    for dv in ov["devices"]:
        parts.append(f"""<div class="row"><div><b>{html.escape(dv.get('label') or T('Gerät', 'Device'))} <small>· {html.escape(dv.get('ua', ''))}</small></b>
<small>{T('dabei seit', 'joined')} {time.strftime('%d.%m.%Y', time.localtime(dv['joined']))} · {T('zuletzt', 'last seen')} {_ago(dv.get('last', 0), de)}</small></div>
<form class="inline" method="post" action="/invite?lang={'de' if de else 'en'}" onsubmit="return confirm('{T('Zugang entfernen?', 'Remove access?')}')"><input type="hidden" name="action" value="revoke"><input type="hidden" name="id" value="{html.escape(dv['id'])}"><button class="btn x">{T('Entfernen', 'Remove')}</button></form></div>""")
    parts.append(f"""</div>
<p class="xs">{T('Entfernte Geräte sehen ab sofort nur noch „Nicht gefunden“. Familienhandys im Tailscale-Netz sind davon nie betroffen.',
                 'Removed devices only see “Not found” from then on. Family phones on the Tailscale network are never affected.')}
<br><a href="/invite?lang={'en' if de else 'de'}">{T('English', 'Deutsch')}</a> · <a href="/">{T('Zur App', 'Back to the app')}</a></p>
</main></body></html>""")
    return "".join(parts)


def joined_html(lang="de"):
    de = lang != "en"
    T = (lambda a, b: a if de else b)
    return f"""<!doctype html><html lang="{'de' if de else 'en'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Einkaufsliste</title><link rel="icon" href="/static/icon-192.png"><style>{CSS}
.big{{display:block;text-align:center;font-size:1.1em;padding:.9em 1em;margin:14px 0 6px}}
.hide{{display:none}}</style></head><body><main>
<h1>✅ {T('Willkommen!', 'Welcome!')}</h1>
<p class="sub">{T('Dieses Handy ist jetzt freigeschaltet – in zwei Schritten bist du drin.', 'This phone is now authorised – two steps and you are in.')}</p>
<a class="btn big" href="/">1 · {T('Einkaufsliste öffnen', 'Open the shopping list')}</a>
<p class="xs" style="text-align:center">{T('Familien-PIN eingeben, dann deinen Haushalt wählen oder anlegen.', 'Enter the family PIN, then pick or create your household.')}</p>
<div class="card"><b>2 · {T('Als App auf den Home-Bildschirm', 'Put it on your home screen as an app')}</b>
<div id="ios" class="hide"><p class="xs">{T('Unten in Safari auf das <b>Teilen</b>-Symbol (Quadrat mit Pfeil) tippen → <b>„Zum Home-Bildschirm“</b> → Hinzufügen.', 'Tap the <b>Share</b> icon at the bottom of Safari (square with arrow) → <b>“Add to Home Screen”</b> → Add.')}</p>
<p class="xs">{T('Wichtig: Diese Seite muss in <b>Safari</b> offen sein, nicht in WhatsApp/Instagram. Falls nicht: Link kopieren und in Safari einfügen.', 'Important: this page must be open in <b>Safari</b>, not inside WhatsApp/Instagram. If not: copy the link and paste it into Safari.')}</p></div>
<div id="android" class="hide"><p class="xs">{T('Oben rechts in Chrome auf <b>⋮</b> tippen → <b>„App installieren“</b> (oder „Zum Startbildschirm hinzufügen“).', 'Tap <b>⋮</b> top right in Chrome → <b>“Install app”</b> (or “Add to Home screen”).')}</p>
<p class="xs">{T('Falls du in WhatsApp gelandet bist: oben rechts ⋮ → „In Chrome öffnen“.', 'If you landed inside WhatsApp: ⋮ top right → “Open in Chrome”.')}</p></div>
<div id="other" class="hide"><p class="xs">{T('Am Computer: Installieren-Symbol rechts in der Adressleiste (Chrome/Edge).', 'On a computer: install icon at the right end of the address bar (Chrome/Edge).')}</p></div>
<p class="xs" style="margin-top:8px">{T('Danach startet die Liste wie eine normale App – auch ohne Empfang im Laden.', 'The list then launches like a normal app – also without signal in the shop.')}</p></div>
<p class="xs"><a href="/join-help?lang={'en' if de else 'de'}">{T('English', 'Deutsch')}</a></p>
<script>(function(){{var u=navigator.userAgent,ios=/iPhone|iPad|iPod/.test(u),an=/Android/.test(u);document.getElementById(ios?'ios':an?'android':'other').classList.remove('hide');}})();</script>
</main></body></html>"""
