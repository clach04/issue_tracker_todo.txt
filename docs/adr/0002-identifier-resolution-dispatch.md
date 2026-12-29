# Identifier Resolution Dispatch

Issue commands (`show`, `comment`, `close`, `edit`) accept one identifier
token that must resolve to exactly one Issue. Users have several natural
ways to name an issue (line number, hash prefix, title fragment, explicit
hash), so a single dispatch order governs them all.

## Decision

Dispatch order, tried in sequence:

1. **`hash:<hex>`** - explicit form, prefix allowed. Unambiguous by
   construction; always wins over any other interpretation.
2. **All-digits token** - an **Index line number** (1-based into
   `todo.txt`, matching exactly what `list` prints, blank lines
   included) **if the number is in range**. If the number is out of
   range (todo.txt stays small by design), the token is not a line
   number: fall through to the hash-prefix path, then title matching.
   (Refined 2026-11-07: the original rule errored loudly on out-of-range
   numbers with a `hash:<hex>` hint; the user's observation that line
   numbers only exist in a small list made the fall-through safe - a
   typo'd line number is always out of range, so no silent misrouting
   is possible.)
3. **Hex-like token** (`^[0-9a-fA-F]+$`, case-insensitive, not
   all-digits) - tries hash prefix first (hash: tokens in `todo.txt` /
   `done.txt` lines; the Details Directory is lazily created storage and
   may not exist), then title substring. When a hash matches, resolution
   ends and a "resolved via hash" note is printed **always** (not only
   under `--verbose`).
4. **Any other token** - case-insensitive substring match against
   **active** `todo.txt` titles only (not `done.txt`). Multiple matches
   error loudly listing all matches (both hashes and titles, so the user
   can pick either form).

The resolver returns one full hash; each command applies its own
post-resolution validation (e.g. `close` requires the Issue to be in
`todo.txt`; double-close stays an error).

## Considered Options

- **Length split** (digits < 5 = line number, 5+ = hash): rejected.
  Hashes are fixed 8 hex chars, so 5-6 digit tokens can still be hash
  *prefixes*; the split would misread long line numbers in large lists.
- **Fall through to hash on missing line number**: originally rejected
  ("I typo'd line 999" would silently resolve to hash `999a...`), then
  accepted 2026-11-07 in a refined form: out-of-range *all-digit* tokens
  fall through. The original concern was unfounded because a typo'd line
  number is always out of range (todo.txt stays small), so the
  fall-through is safe by construction.
- **Dual-match ambiguity check** (all-digits token matching both a line
  and a hash prefix): dropped as dead code. Users never type bare
  all-digit hashes; the explicit `hash:` form covers that case.
- **Drop hash prefixes entirely** (full 8-char hashes only): rejected;
  short prefixes are the convenient copy-paste workflow.

## Consequences

- **Residual edge, resolved**: a digit-only title (e.g. "12345") is
  reachable by bare token when the number is out of range (fall-through
  to hash then title), and always via `hash:<hex>`.
- ~1 in 43 hashes is all decimal digits (8 hex chars); this is invisible
  under the bare-token rule because those hashes are only ever addressed
  via `hash:<hex>`.
- `list` numbering must stay byte-compatible with the resolver's
  line-number path (including blank-line gaps).

## No-hash manual lines (added 2026-11-07)

`todo.txt` lines may be written by hand without a `hash:` token (the
Index is a plain text file). They are outside the tracker's schema:
title matching still finds them, but hash resolution and the Details
Directory do not apply. The resolver keeps failing loudly on them
("has no hash: token") — the resolution contract is one full hash.

**Close-only exception**: `close` bypasses the resolver for in-range
line numbers that point at a no-hash line. It mints a hash at close
time (`generate_hash(title, close-timestamp)`, the same function as
`add`), removes the line, and archives `x <date> <line> hash:<minted>`
in `done.txt`. The minted hash is then addressable in the Archive via
`hash:<hex>`. Rationale: the user's surprise was that a manual line
could never be closed; the Archive is the natural place for a line to
acquire its hash. `show`/`comment`/`edit` keep the loud error.

## Own-hash rule (amendment, 2026-12-26, hash:329864d6)

A line's **own hash** is the **last candidate token** on the line,
where a candidate is a `hash:<hex>` word optionally wrapped in
punctuation (`(hash:aaaa1111)`, `hash:aaaa1111,`, backticks, quotes,
brackets). Two consequences:

- A `hash:` literal embedded in another token (`dupe:hash:<hex>`) or
  in title prose (`hash:<hex>`, `hash:XYZ`) is **not** a candidate.
- `find_line_by_hash` and `cmd_close` compare the line's extracted own
  hash, never a `"hash:<hex>" in line` substring test.

Amended 2026-12-26 (hash:0909170c, hash:57b9272a) after the first
version (strict standalone word) broke two things in the wild:

- Trailing punctuation was dropped, so a hand-written `hash:dddd4444,`
  silently became an Unhashed Line (close minted a NEW hash and
  orphaned the old `.issues/<hash>/`). Wrapping punctuation is
  tolerated again (hash:0909170c).
- Two candidate tokens on one line: last-wins stays (append
  convention, ADR-0003), and a pre-upgrade scan is required: compare
  the old first-regex hash against the new last-candidate hash for
  every line of `todo.txt` + `done.txt` and report diffs. The runnable
  scan script lives in the issue body of hash:cc877501 ("Gap found
  2026-12-27"); a `todo.py check` subcommand is filed as hash:cc877501
  and not implemented yet. In this repo the scan shows one diff
  (todo.txt line 32: old `deadbeef` -> new `0909170c`, the correct own
  hash). Closing by the earlier hash can still reach the line via the
  title fall-through, so a line with two candidates is best reworded to
  quote a non-token form (`hash:<hex>`).

Rationale: the old first-match regex plus substring lookup let a quoted
`hash:` literal hijack the line's own hash - `show` of the real issue
failed and `close <quoted>` removed both lines and archived the wrong
one (repro in hash:329864d6). Last-wins matches the append convention
(ADR-0003: `hash` mint and `format_index_line` append the own hash at
the end of the line).

`_title_from_line` cuts at that same own hash word, so a title word
like `hash:<hex>` stays part of the title.
