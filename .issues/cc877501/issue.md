Deferred from the own-hash rule work (hash:329864d6, hash:0909170c, hash:57b9272a; commits d65a561, 982ea8d). ADR-0002's "pre-upgrade scan" is prose only today - each repo that vendors todo.py must paste and adapt a script. Decided 2026-12-27 to file this and decide later; nothing implemented yet.

Goal: a read-only todo.py subcommand that reports hash integrity/upgrade findings for the store, writing nothing. Candidate names: `todo.py check` (new subcommand) or `todo.py hash --check` (flag on the existing hash-integrity command).

Required output (user requirement, 2026-12-27): every finding names the LINE NUMBER (1-based, file name todo.txt/done.txt) and ALL hash refs on that line - not just the first and last. For each line print all `hash:<hex>` literals (raw form, in order), marking which are candidate own-hash tokens and which is the own hash (last candidate).

Findings to report:
- (a) more than one candidate hash token on a line (identity flip risk, hash:57b9272a);
- (b) old first-regex hash != new last-candidate hash (upgrade diff; old rule = HASH_IN_LINE_RE first match);
- (c) duplicate own-hash tokens across todo.txt + done.txt (one hash on two lines);
- (d) optional: lines with a hash: literal that is not a candidate (embedded dupe:hash:<hex>, prose hash:<hex>/hash:XYZ) - informational only.

Exit codes: 0 clean, 1 findings (read-only; no writes, no mints, no file rewrite). py2+py3 stdlib only, tests in test_todo.py.

Open questions for the deciding session: subcommand vs flag; whether (d) is reported; whether --dir/--file store flags apply as usual (they should, per ADR-0017/ADR-0021); output format (one line per finding vs grouped per file).

Known scans so far (manual script): this repo 1 diff (todo.txt line 32, old deadbeef -> new 0909170c); codgent todo.txt 1 diff (line 209, old 872e7148 -> new 68b538c3); no duplicate tokens in either repo.

Related: ADR-0002 (own-hash rule amendment), ADR-0003 (mint appends hash), hash:0909170c, hash:57b9272a.
Recommendations (2026-12-27): Codgent deepseek/deepseek-v4.1-flash-1214 (high)

- Prefer a new `todo.py check` subcommand over `hash --check`: `hash` mints and rewrites todo.txt; `check` is read-only and that difference should be visible in the command name. A user running `hash --check` may fear it writes.
- Keep the command strictly read-only: no mints, no rewrites, no details-dir creation. Like `hash` with nothing to mint, print nothing? No - print findings; exit 0 when clean, exit 1 when any finding exists (usable as an upgrade gate in CI).
- Output shape: one finding block per line, grouped by file:
    todo.txt:32: 2 candidate tokens (own hash: 0909170c)
      refs in order: deadbeef (wrapped punctuation, candidate), 0909170c (standalone, candidate, OWN)
      old first-match: deadbeef -> new last-candidate: 0909170c
  Print ALL hash refs on the line in order, with their raw form and flags, not just first/last (user requirement 2026-12-27).
- What counts as a ref: every `hash:<hex>` literal (the old HASH_IN_LINE_RE match), plus a flag when it is a candidate own-hash token (HASH_TOKEN_WORD_RE) and when it is the own hash (last candidate). Embedded `dupe:hash:<hex>` and prose `hash:<hex>`/`hash:XYZ` appear as refs with flag "not a candidate" - they are why the old rule misread lines.
- Findings: (a) >1 candidate token on a line; (b) old first-match != new last-candidate; (c) the same own hash on more than one line across todo.txt + done.txt. (d) non-candidate refs: informational, printed inside the line block, not a separate finding (keeps clean repos at exit 0).
- Optional: `--dir` / `--file` follow the standard store flags (ADR-0017, ADR-0021) automatically because it uses resolve_store.
- Suggested tests: clean store exits 0; quoted hash before/after own hash; wrapped punctuation; embedded dupe:hash:; duplicate own hash on two lines; done.txt included; CRLF preserved (read-only anyway); py2+py3.
- Estimated effort: ~1-2 hours including tests and a README section.

Open decision for the next session: subcommand vs flag (recommendation above is subcommand); whether to also offer `--json` for CI (recommend deferring until asked).

## Gap found 2026-12-27: the documented upgrade scan has no runnable artifact

ADR-0002's "pre-upgrade scan" and the README "Upgrade note" tell the upgrader to run a scan, but no script exists anywhere in the repo (no tools/*.py, no check subcommand; `grep` for the old-rule regex in *.py finds nothing but todo.py). The only artifact so far was a throwaway snippet pasted in chat, never saved to disk.

Working scan script (verified 2026-12-27 against this repo and codgent): reads todo.txt + done.txt, compares the OLD first-regex hash (HASH_IN_LINE_RE first match) against the NEW last-candidate hash (todo._hash_of_line), prints file:line, old/new, and the line.

```python
import re, sys
sys.path.insert(0, r'/c/code/py/issue_tracker_todo.txt')  # new todo.py
import todo
OLD = re.compile(r'hash:([0-9a-fA-F]+)')   # old first-match rule
for name in ('todo.txt', 'done.txt'):
    for n, l in enumerate(open(name, encoding='utf-8', errors='replace'), 1):
        s = l.rstrip('\n')
        m = OLD.search(s)
        old = m.group(1) if m else None
        new = todo._hash_of_line(s)
        if old != new:
            print(name, n, 'old=%r new=%r' % (old, new), '<-', s[:90])
```

Results: this repo 1 diff (todo.txt:32 old deadbeef -> new 0909170c); codgent todo.txt 1 diff (line 209 old 872e7148 -> new 68b538c3); done.txt 0 diffs in both; no duplicate own-hash tokens in either repo.

Known limitations of the snippet vs the wanted check:
- It prints only the first and last hash refs (the `<-` line tail is truncated at 90 chars), not ALL refs on the line. The check must list every hash ref in order (user requirement 2026-12-27).
- It does not count candidate tokens per line, so a line with 3 candidates shows only old/new, not the middle one.
- It does not detect duplicate own-hash tokens across files.
- It needs the new todo.py on sys.path; a self-contained check subcommand would not.

A second gap: ADR-0002 and README point at "a scan" without naming a tool or file, so a reader cannot find anything to run. Whatever lands (check subcommand, or an interim script), the ADR/README wording should name the actual command/file.

Closed 2026-12-28: fixed.

Delivered by commits fbdc4d9 (check subcommand, ADR-0024, README section,
CONTEXT terms, tests) and 43a455d (summary shows per-file problem counts
and labeled scan totals); done.txt:41 reworded in cf9d503.

Evidence:
- `py -3 todo.py check` -> `check: clean (todo.txt: 0, done.txt: 0,
  .issues: 0 problem; scanned 33 + 41 lines)`, exit 0.
- `py -3 -m unittest test_todo` -> 185 OK; `py -2 -m unittest test_todo`
  -> 185 OK; `test_webui` 60 OK (2 skipped) py2+py3.
- Design decisions recorded in the grill-ask comments
  20261229_050553.md and 20261229_052014.md; contract in ADR-0024;
  runnable artifact = `todo.py check` itself (README "Checking the
  store").
- Spawned: hash:d406258f (alternative one-row-per-finding layout).
