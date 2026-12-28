Spawned from hash:470dc24a (cross-issue references) grill session 2026-12-26, where the design first tried `dupe:hash:<hex>` and a temp-store repro showed data loss.

Root cause: the line's own hash is read by the FIRST `hash:` regex match (`_hash_of_line` / `HASH_IN_LINE_RE` in todo.py), and `find_line_by_hash` / `cmd_close` locate a line by substring test `"hash:<hex>" in line`.

Repro (temp store, py3, verified 2026-12-26):
  todo.txt line 1: (A) 2026-11-11 Canonical issue hash:aaaa1111 +trackertool
  todo.txt line 2: (B) 2026-11-11 Duplicate issue dupe:hash:aaaa1111 hash:bbbb2222 +trackertool
  - `todo.py show bbbb2222` -> Error: No issue found matching hash prefix or title 'bbbb2222' (line 2's own hash reads as aaaa1111)
  - `todo.py close aaaa1111` -> removes BOTH lines from todo.txt and appends only the dupe line to done.txt as `x <date> ... dupe:hash:aaaa1111 hash:bbbb2222 ...`; the canonical line is lost.

Impact: any hand-written or imported title / comment-free Index line containing a literal `hash:<hex>` (e.g. quoting another issue) can make its own hash unreachable and make close of the quoted issue archive the wrong line and drop the real one.

Likely fix direction (not decided): make the line's own hash the LAST hash: token on the Index line (matches `hash` mint appending at end) and/or make find_line_by_hash / close match the extracted own hash instead of a substring. Needs tests for both directions (quoted hash before/after the line's own).

Related: ADR-0002 (identifier resolution), ADR-0003 (mint appends hash at end), hash:470dc24a (uses bare-hex values to sidestep this).
Progress (2026-12-26 21:40 UTC): fixed.

- `todo.py`: added `HASH_TOKEN_WORD_RE` (standalone `^hash:<hex>$` word).
  `_hash_of_line` now returns the LAST standalone `hash:<hex>` word
  (was: first regex match anywhere, so `dupe:hash:<other>` and a title
  word `hash:<hex>` hijacked the own hash).
- `_title_from_line` cuts at that same own hash word (was: any word
  starting with `hash:`, which truncated titles like "make hash:<hex>
  the visually primary identifier" to "make").
- `find_line_by_hash` and `cmd_close` compare the extracted own hash
  (case-insensitive) instead of `"hash:<hex>" in line`.
- Tests: 8 new in test_todo.py (own hash = last word, title prose with
  hash: literals, show/close/find_line_by_hash with a quoted hash before
  and after the own hash, repo-like line 5 title) + 2 new in
  test_webui.py (list links use own hash, show page resolves by own
  hash). test_todo.py 159 tests OK py2+py3; test_webui.py 60 tests OK
  py2+py3 (2 skipped); test_env_isolation.py 4 tests OK py3 (py2 errors
  pre-existing on a clean tree, `environment can only contain strings`
  in subprocess.Popen, unrelated to this fix).
- Docs: ADR-0002 amendment ("Own-hash rule"), README own-hash bullet +
  relationship-value wording, ADR-0023 rejected-option note updated
  (bug now fixed; bare hex stays the convention).
- Live-repo verification: `show "visually primary"` (todo.txt line 5)
  and `show "substring collision"` (todo.txt line 32) failed before,
  both resolve now; `close` in a temp-store repro archives only the
  canonical line and keeps the quoting line open.

Closed 2026-12-26: fixed. Own hash = last standalone `hash:<hex>` word;
substring lookups replaced by own-hash comparison; ADR-0002 amended;
tests added (py2+py3 green). Spawned: none (hash:470dc24a stays open
for the reference-token implementation, unrelated to this fix).
