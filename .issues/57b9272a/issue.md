Behavior change introduced by commit d65a561 (own-hash rule, hash:329864d6).

Old rule: own hash = FIRST hash:<hex> regex match anywhere on the line.
New rule: own hash = LAST standalone hash:<hex> word on the line.

Repro (verified 2026-12-26 against d65a561):
  line: 2026-11-11 fix thing hash:aaaa1111 see hash:bbbb2222
  old _hash_of_line -> aaaa1111
  new _hash_of_line -> bbbb2222

Impact in any repo where a line carries two standalone hash tokens (e.g. own hash first, quoted hash after): the line's identity flips on upgrade. show/close resolve to the other hash; any .issues/<old>/ directory and references to the old hash become orphaned or misleading. Tracker-written lines are safe (add/format_index_line/hash mint append the own hash last), but hand-edited lines are not.

Not present in this repo's current todo.txt/done.txt (scan: old == new on all 70 lines).

Fix direction (NOT decided - needs user sign-off): options include first-standalone-wins, last-standalone-wins, or fail loudly when more than one standalone hash:<hex> word is on a line. Note neither first nor last is safe when a quoted standalone hash appears in title prose; the fix must be chosen with the user, and any upgrade needs a per-line old-vs-new scan of the target repo.
Progress (2026-12-26 21:55 UTC): fixed forward (user sign-off on rule).

Rule (approved): last candidate token wins (append convention, ADR-0003); mitigation for the identity flip is a documented pre-upgrade scan comparing old first-regex hash against new last-candidate hash over todo.txt + done.txt.

Evidence: repo scan diffs = 1 (todo.txt line 32, old deadbeef -> new 0909170c). A line with two candidates: own = last; the earlier hash stays in the derived title so the title fall-through can still reach the same issue (test_two_candidates_last_wins_and_close_is_safe covers it). test_todo 162 OK py2+py3; test_webui 60 OK py2+py3.

Closed 2026-12-26: fixed. Last-wins kept with upgrade scan documented (ADR-0002 amendment, README); test added. Spawned: none (hash:0909170c companion fixed in the same change).
