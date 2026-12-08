# Contributing

Thanks for taking a look! This is a one-person hobby project, so please keep expectations friendly.

## Reporting problems
Open an issue with the template. The most useful things: your app version (Settings → About), what you clicked,
what you expected, and – if the server is involved – the last 40 lines of `journalctl -u einkaufsliste`.
Never paste PINs, tokens or your `profiles/` data.

## Pull requests
- Keep it small and focused; one topic per PR.
- No new dependencies. The whole point is `python3 app.py` with nothing else to install.
- Run the tests before pushing: `python3 tests/run_all.py` (needs only Python ≥ 3.10; the UI test is skipped without Playwright).
- The suite runs **offline** by design – tests must never call real websites.
- Code style: plain, readable Python; comments explain *why*, not *what*.
- Both languages: anything user-facing needs a German and an English string in `static/app.js` (`i18n`).

## Adding a store / data source
Look at `norma.py` / `action.py` for small HTML parsers and `retail.py` for the generic ones. Keep requests minimal
(one page per week per postcode), identify as a browser, cache aggressively, and respect the site's terms – if a
retailer objects, the source gets switched off, no argument.

## Security
If you find something security-relevant, please e-mail instead of opening a public issue (address in the GitHub profile).
