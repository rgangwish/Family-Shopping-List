# Security policy

**Reporting a vulnerability:** please do not open a public issue. Send an e-mail to the address on the GitHub profile
of the maintainer with steps to reproduce. You'll get an answer within a week; fixes are released as a new version
with a note in the changelog. Supported version: the latest release only.

## Threat model (v44)

This is what the application protects, against whom, and what it leaves to the person who deploys it. The README
"Security model" section lists the individual controls; this page explains the boundaries they are meant to hold.

### Assets

| Asset | Where it lives | Sensitivity |
|---|---|---|
| Household data (lists, history, meals, receipts, spending) | `profiles/<id>/*.json`, nightly zips in `backups/` | Private family information |
| Postcodes / location preferences | `profiles/<id>/settings.json` | Reveals where the family lives and shops |
| Family PIN (`APP_PIN`) | Environment only (`/etc/einkaufsliste.env`, `windows\pin.txt`, shell) – never on disk by the app | Full access to every profile |
| Member PINs | PBKDF2 hashes in `profiles.json`, peppered with `.secret` | Privacy between members of one household |
| Session + profile tokens | `sessions.json`, cookie / header on the device | Equivalent to the PIN until revoked |
| Invite codes | Signed, time-limited; redeemed via `/join/<code>` | Bearer credential for the invite-only gate until used |
| Server secret | `.secret` (0600) | Signs tokens and invites; losing it logs everyone out, leaking it forges tokens |
| Logs | `access.log` (query strings and invite codes redacted) | Shows who used the app when |

### Trust zones and what holds the line

| Zone | Who is there | What the code guarantees | What the deployment must provide |
|---|---|---|---|
| **localhost** | Processes on the same machine | Without `APP_PIN` the server listens on `127.0.0.1` only (v43) | Nothing – but every local user can use the app then |
| **LAN / Wi-Fi** | Family devices, guests on the Wi-Fi, IoT | PIN required for every API call; brute-force lock-out; per-device sessions; CSRF header on all mutations | Traffic is plain HTTP: a Wi-Fi you don't control can read it. Use a PIN you don't reuse elsewhere; on an untrusted LAN set `BIND` to the Tailscale address or firewall port 8000 |
| **Tailscale tailnet** | Devices you enrolled | Same as LAN; `tailscale serve` adds HTTPS for the tailnet name | Tailscale Serve does **not** shield the LAN port – both zones exist at once |
| **Funnel / public internet** | Anyone with the link | `SL_INVITE_ONLY=1`: no page, not even the login form, without a redeemed invite; invites expire; redemption is rate-limited; codes never logged | Enable Funnel only with `SL_INVITE_ONLY=1`; revoke invites you no longer need (Settings → Invites) |
| **Third-party data sources** (flyer APIs, geocoding, recipe pages) | Remote servers you don't control | Treated as untrusted input: validated, size-capped, decompression-bombs rejected; recipe import refuses private/loopback/link-local targets at DNS *and* connect time, ignores proxies | Nothing; losing a source degrades a feature, never access |
| **Host filesystem / administrator** | Whoever has root or the service user | Files are owner-only (umask 077, `UMask=0077`, installer tightens existing data); `.secret` 0600 | Root sees everything by design. Protect the host account; keep backups (`BACKUP_TARGET`) on a target with the same access control or encrypt them |

The **family PIN holder is the household administrator**: full backup, member and device management. Member PINs give
privacy between members, not from the administrator. A device that stays signed in is trusted until it is revoked in
*Settings → Signed-in devices*.

### Explicitly out of scope

- Physical access to the host, a stolen unlocked phone, or malware on a family device.
- Confidentiality of traffic on a LAN you don't trust (the app has no TLS of its own; use Tailscale or a reverse proxy).
- A compromised Tailscale account or GitHub account of the maintainer.
- Denial of service by someone already on the network (the worker pool bounds damage, it doesn't prevent it).
- Attacks through the OCR engine on a maliciously crafted receipt photo beyond the time/size limits in place (tesseract runs as the service user; a sandboxed OCR process is on the backlog).

### Code guarantees vs. deployment requirements – the short list

Code enforces: PIN on every request, loopback without PIN, session revocation, CSRF header, size limits, SSRF filters,
invite gate, log redaction, owner-only files, bounded workers.
You must provide: a strong `APP_PIN` (4–32 chars; installer refuses empty), `SL_INVITE_ONLY=1` before Funnel, a
firewall or `BIND` if the LAN is not yours, TLS via Tailscale/proxy when traffic may be observed, access control on the
backup target, OS updates on the host (the installer enables unattended security updates).

Changes to any of these boundaries are listed in `docs/CHANGELOG_de.md` and reviewed against this page.
