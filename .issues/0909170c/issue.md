Regression introduced by commit d65a561 (own-hash rule, hash:329864d6).

The new HASH_TOKEN_WORD_RE = ^hash:([0-9a-fA-F]+)$ only matches a standalone word. The old HASH_IN_LINE_RE = hash:([0-9a-fA-F]+) matched a hash token followed by trailing punctuation.

Repro (verified 2026-12-26 against d65a561):
  line: 2026-11-11 comma hash:dddd4444, end
  old _hash_of_line -> dddd4444
  new _hash_of_line -> None

Impact in any repo whose hand-written lines quote a hash with trailing punctuation (comma, period, paren, quote, colon): the line silently becomes an Unhashed Line - no link in the web UI, show/comment/edit refuse it, and close mints a NEW hash and archives it, orphaning the existing .issues/<old-hash>/ directory and any references to the old hash.

Not present in this repo's current todo.txt/done.txt (scan: old == new on all 70 lines), so invisible here.

Fix direction (NOT decided - needs user sign-off before changing behavior): keep the ^ anchor (so embedded dupe:hash:<hex> still does not match) and allow trailing punctuation, e.g. ^hash:([0-9a-fA-F]+)[,.;:!?)\]}'"`]*$ . Needs tests for each punctuation char plus the embedded-token case.
Progress (2026-12-26 21:55 UTC): fixed forward (user sign-off on rule).

Rule change (approved): candidate token = `hash:<hex>` word optionally wrapped in punctuation: ^[(\[{"'`]*hash:([0-9a-fA-F]+)[,.;:!?)\]}'"`]*$ . Embedded dupe:hash:<hex> and non-hex prose (hash:<hex>, hash:XYZ) remain non-candidates.

Evidence: punctuation shapes restored (comma, paren, dot, semi, colon, double/single quote, backtick, (hash:...) and [hash:...] leading/trailing); repo scan old-vs-new: only todo.txt line 32 differs (old deadbeef -> new 0909170c, the correct own hash). test_todo 162 OK py2+py3; test_webui 60 OK py2+py3 (2 skipped); test_env_isolation 4 OK py3 (py2 pre-existing).

Closed 2026-12-26: fixed. Punctuation-wrapped hash tokens count again; ADR-0002 own-hash amendment updated; README updated; tests added (test_own_hash_tolerates_wrapping_punctuation, test_embedded_and_prose_hash_literals_are_not_candidates). Spawned: none (hash:57b9272a is the companion identity-flip issue, fixed in the same change).
