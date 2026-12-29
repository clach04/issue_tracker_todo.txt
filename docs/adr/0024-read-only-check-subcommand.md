# ADR 0024: Read-only `check` subcommand and its exit-code contract

Status: accepted

Context: ADR-0002's own-hash rule change (last candidate token wins)
needs a pre-upgrade scan, but that scan existed only as prose and an
issue-body snippet (hash:cc877501). A repo that vendors `todo.py` had
nothing runnable to gate an upgrade on.

Decision: `todo.py check` is a read-only audit subcommand.

- Read-only: it never calls `ensure_environment()`, never writes, mints
  or creates a directory. A missing store dir, `todo.txt` or `done.txt`
  is an error (exit 2); `.issues/` is optional (missing = no dirs to
  check).
- Store flags `--dir` / `--file` apply as usual (`resolve_store`,
  ADR-0017 / ADR-0021).
- Exit codes: 0 clean, 1 findings, 2 own errors. `TodoError` gains an
  `exit_code` attribute (default 1); `check` raises with 2 and the CLI
  boundary exits with `e.exit_code` (ADR-0022 wording unchanged: cmd_*
  raise, boundary prints). `cmd_check` is the one command that also
  RETURNS its exit code (0 or 1) instead of raising for findings;
  `main()` calls `sys.exit(code)` when non-zero. In-process callers get
  the code as the return value.
- Scope: Index lines only (`todo.txt` + `done.txt`). `issue.md` and
  comments are never scanned.
- Six finding codes: `unhashed`, `multi-hash`, `duplicate-hash`,
  `embedded-hash`, `orphan-dir`, `ghost-ref`.
- Gating: every code exits 1 except `unhashed`, which prints its row at
  exit 0; `--require-hash` makes `unhashed` gate. (`ghost-ref` gates by
  default; ADR-0023's "tolerated" still describes `show`/`close`/`list`,
  not the audit command.)
- No separate old-vs-new code: an exhaustive shape scan showed every
  old-rule != new-rule line already fires `multi-hash`, `embedded-hash`
  or `unhashed`; the row body prints `old first-match X ->
  last-candidate Y` when they differ.
- Output: one row per problem line, codes combined, all `hash:<hex>`
  refs on the row in order with `(candidate)` / `(candidate, own)` /
  `(embedded)` flags; a `duplicate-hash` row ends with `also on
  <file>:<line>[, ...]` naming every other line sharing the own hash
  (never itself); orphan row `.issues/<hash>: orphan-dir: ...`;
  order todo.txt, done.txt, orphan dirs sorted; rows and a closing
  summary line on stdout, errors on stderr. Summary:
  `check: clean (todo.txt: 0, done.txt: 0, .issues: 0 problem; scanned
  N + M lines)` or `check: K problem row(s), F finding(s) (todo.txt: A,
  done.txt: B, .issues: C problem; scanned N + M lines)`: K = rows,
  F = codes, A/B/C = problem rows per source (they sum to K), N + M =
  total lines read (blank lines included) - a scan total, not a problem
  count (amended 2026-12-28: the unlabeled `(todo.txt N lines, ...)`
  form read as a problem count).

Considered options:

- `hash --check` flag: rejected - `hash` writes `todo.txt`; a read-only
  audit should be visible in the command name.
- Silent pass on a clean store: rejected - one summary line confirms
  what was checked.
- `--json` output: deferred until asked.
- One row per finding: deferred (tracker issue hash:d406258f).

Consequences:

- Row text, code words and exit codes are a CI contract; changing them
  later is a behavior change.
- README and ADR-0002 name `todo.py check` as the runnable upgrade scan.
