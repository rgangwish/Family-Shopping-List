# v41 — security hardening after an external code review

No new features, no migration: phones and existing data keep working unchanged.
An independent code review of v40 produced a list of findings; this release fixes everything that is a real weakness
for a self-hosted family deployment and records the decisions on the rest.

## Fixed
- **Member PIN enforced on POST.** The member-profile gate was only checked on GET; a family device could write to a PIN-protected member's list. Identical on every method now.
- **No credentials in URLs — ever.** The app used a `GET /api/x?data=…` tunnel for every mutation (PIN included); the no-JavaScript fallback login form also submitted via GET. Both are gone: there is exactly one way to write, `POST` with a JSON body; `GET /login` reads no credentials. Static and e2e tests guard this.
- **XSS hardening.** `onclick="fn('${esc(x)}')"` is unsafe even with HTML escaping; all 14 occurrences now pass values via `data-*` attributes. A static test forbids the pattern.
- **Real sign-out.** `POST /api/logout` revokes the device session server-side (header *and* cookie session, which can differ) and expires the cookie. If the phone is offline, the sign-out is remembered, the app stays on a locked PIN screen, retries on reconnect and only then reloads. Browser-tested.
- **No lost updates.** The whole read-modify-write of a mutation runs under one lock; background jobs update settings transactionally; the blocking travel-profile lookup moved to background. 16 simultaneous "add item" requests all land.
- **Unknown profile id → 404** instead of silently falling back to the first profile; the app clears its stale id and recovers.
- **Session consistency.** The server always acts on the session that actually validated the request (device list, "current device", revocation).
- **Offline cache (service worker) rebuilt.** Allowlist of read-only endpoints; cache keys include the full query, the profile and the server-issued session id; no session → nothing cached; app shell allowlist (`/invite`, `/login`, `/join`, `/setup` never cached); manifest and invite pages `Cache-Control: private, no-store`.
- Loud startup warning when `APP_PIN` is empty. Release archives contain no `__pycache__`.

## Reviewed, decision recorded
- **Backups** contain all profiles of the families a device has unlocked. Intended: whoever holds the family PIN is the household administrator; member PINs give privacy *between members*, not *from the administrator*.
- **Invite-mode manifest `start_url`** carries a device-specific, revocable credential so an installed iOS app can re-acquire its cookie. Only emitted with `SL_INVITE_ONLY=1`; never cached. Kept.
- **Legacy shared token** is still accepted until the administrator presses "Sign out all other devices" once. It is the migration path from v39.

## Tests
157 checks (API, invite flow, parsers, static, browser UI incl. offline sign-out), 25 new for this release. Python ≥ 3.10, CI on 3.10 and 3.12, fully offline.

## v42 backlog (January)
1. Session expiry (absolute + inactivity).
2. Recipe import: connect to the validated IP (DNS rebinding), cap decompressed size.
3. Bounded worker pool.
4. CSP without `unsafe-inline`.
5. One request-context object (session, profile, permissions) replacing per-handler checks — after 1–4, not before.

Out of scope on purpose: SQLite, module split, ES modules. They change nothing about security for a single household and would cost the project's main virtue — a contributor can read all of it in an evening.
