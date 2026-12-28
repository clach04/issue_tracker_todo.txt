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