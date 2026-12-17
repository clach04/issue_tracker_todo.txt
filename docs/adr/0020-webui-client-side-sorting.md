# ADR 0020: Web UI client-side sorting + always-visible copy buttons

Status: accepted

Context: the web UI list page (`/`) rendered Index order only, while the
CLI had `--sort date|priority` (ADR-0004). Users wanted sorting in the
web UI without a server round-trip, and a copy button that works on
touch devices (hash:0649b64e; hover-reveal did not, ADR-0011).

Decision: client-side JS sorting in `webui.js`, no HTTP after initial
load. The `/` tables (open + closed) gain four columns: Line, Priority,
Date, Issue. Priority, Date and Line headers are clickable; Issue is
plain text. Click cycle per header: ascending -> descending -> Index
order reset. Active header shows an ASCII arrow (`^` / `v`) and
`aria-sort`. The server emits empty Priority and Date cells plus the
sortable header markup; `webui.js` parses each row's todo.txt text,
fills the cells, and reorders rows in place. Keys match the CLI
(`date`, `priority`): raw tokens in the cells, empty cell when missing;
missing-key rows stay last even when reversed; ties keep Index order;
rows keep their true Index line number (ADR-0004). No persistence (no
localStorage, no URL query); reload resets to Index order; no-JS users
get Index order with empty Priority/Date cells.

Closed-table divergence: the JS scans the first date/priority token
naively, so a done.txt row's date key is its completion date
(`x <date> ...`), not the issue date. The CLI strips that prefix
(`todo._archive_body`); `list --closed --sort date` therefore differs
from the web UI closed-table date sort. Accepted as a v1 simplification.

Also decided: the copy button is always visible on all devices
(amends ADR-0011) - the `tr:hover` hover-reveal CSS is removed, closing
hash:0649b64e.

Alternatives:
- Server-side sort via `?sort=` query (shareable, works without JS):
  rejected - user wants no HTTP after initial load and JS does the work.
- Server emits data-date / data-priority attrs: rejected - JS parses row
  text instead; cells stay the single source of truth.
- 2-column table with the Issue header cycling keys: rejected - visible
  Priority/Date columns chosen instead.
- Persist choice in localStorage: rejected - client-only, no persistence.
- Strip the archived prefix in JS to match the CLI: rejected for v1 -
  naive scan accepted, divergence documented here and in README.
- Touch-only `@media (hover: none)` reveal: rejected - always visible on
  all devices chosen.

Cross references:
- ADR-0004 (Index order vs display order): the sort-key rules, bucket
  last, stable ties, true Index line numbers. This ADR extends those
  view rules to the web UI.
- ADR-0011 (web UI copy-to-clipboard): amended - hover-reveal replaced
  by always-visible buttons on all devices; its mobile deferral
  (hash:0649b64e) is closed here.
- ADR-0008/0009/0010: progressive enhancement pattern (server no-JS
  fallback, client-side JS upgrade); sorting follows the same pattern.

Consequences:
- webui.js grows with sorting code; still first-party, no new vendor
  asset.
- The tables emit explicit `<thead>`/`<tbody>` and the JS reads rows via
  `table.rows`. Bare `<tr>` under `<table>` gets an implicit `<tbody>`
  from the browser, so a direct-child scan finds zero rows: blank
  Priority/Date cells, no click handlers, no console error.
- `/static/webui.js` is served `Cache-Control: no-cache` and its script
  URL carries a content hash (`/static/webui.js?v=<8 hex>`). A previously
  cached copy (from the old `max-age=3600` header) is not invalidated by
  a header change alone - the browser kept the old JS against the new
  HTML: blank Priority/Date cells, no click handlers, no console error.
  The `?v=` query changes on every edit and forces a fresh fetch.
  Vendored assets keep `max-age=3600` (versioned filenames).
- The / tables change from 2 to 4 columns; no-JS users see empty
  Priority/Date cells.
- Priority cells show the raw token `(A)`; showing the stripped letter
  `A` is a filed future TODO.
- Done.txt archive token-order bug (hash:b8480e3f) still affects the
  closed table's priority token position.
