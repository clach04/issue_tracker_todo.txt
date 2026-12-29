# ADR 0023: Cross-issue reference tokens (related:, dupe:, duplicated-by:)

Status: accepted

Context: hash:470dc24a (cross-issue references). Closing an issue whose
work was a duplicate or a regression of another issue lost the
relationship: the bare close record had no way to say "dup of / related
to <hash>" (motivating case hash:d2b6b1cf). The tracker needs a
convention for issues to name each other in the Index line, issue.md and
comments. The wild todo.txt key/value list has no `related` or `dupe`
key; the closest is topydo's `p:` (parent id), which needs an `id:` key
on the parent (small integers) - the tracker has no `id:` key, `hash:`
is the identifier.

Decision: three relationship keys, value = 4-8 hex chars (always written
8 lowercase hex, accepted shorter or uppercase on read):

- `related:<hex>` - generic link.
- `dupe:<hex>` - this issue duplicates `<hex>` (on the duplicate).
- `duplicated-by:<hex>` - this issue is duplicated by `<hex>` (on the
  canonical issue).

Grammar is lenient: a standalone `key:<hex>` word counts; any other
value (non-hex, too short) is ordinary prose, never an error. A token
is recognized anywhere in an Index line, issue.md or a comment. Tokens
are **informational only**: `show`, `list` and `close` never traverse
them, and a dangling hash (absent from `todo.txt` and `done.txt`) is
tolerated by those commands: never an error, never traversed. Tolerated
means "not fatal", not "correct": a link to a hash that is on no line
is a real user mistake (typo, deleted line, wrong hex), so `todo.py
check` reports it as `ghost-ref` and exits 1 (ADR-0024). A missing
target is still not a reason to fail `show`/`list`/`close` or to reject
a comment file.

Symmetry: both sides are written. `close` maintains the other side for
tokens on the **closing issue's Index line only** (never issue.md or
comments - comments are byte-faithful raw bytes):

- Counterpart keys: `dupe:` <-> `duplicated-by:`; `related:` <-> `related:`.
- Prefix resolution follows ADR-0002 (match against `todo.txt` +
  `done.txt`): one match -> write the counterpart at the end of the
  target's open Index line; zero matches (absent/archived) -> skip that
  back-ref and print a Note; multiple matches (ambiguous prefix) -> fail
  loudly, exit 1, nothing archived.
- Suppress when the same counterpart key already names that hash on the
  target line (case-insensitive). Two tokens resolving to the same
  key+target write once. Self-reference is ignored. A Note names the
  back-refs added.
- The close-only mint branch (no-hash manual line, ADR-0002) applies
  the same back-ref rule to the minted line.

Considered options:

- `dupe:hash:<hex>` (value as the Explicit Hash Form): rejected. At
  design time the line's own hash was read by the first `hash:` match
  (`_hash_of_line`), so a `hash:` literal in a token hijacked it - `show`
  of the real issue failed and `close <other>` deleted both lines in a
  temp-store repro (filed as hash:329864d6, since fixed: own hash is the
  last candidate token, ADR-0002 amendment). The bare-hex value
  remains the convention: it is shorter, greppable, and does not depend
  on the own-hash rule.
- Line-number values: rejected; `close` shifts line numbers (ADR-0004).
- One key (`related:` only): rejected; a tool cannot tell a duplicate
  from a mere link.
- Reuse topydo `p:`: rejected; needs a second `id:` scheme.
- Strict validation (fail on bad value / missing target): rejected for
  the resolver path - tokens are informational and comments are
  byte-faithful. Reporting a missing target is `todo.py check`'s job
  (`ghost-ref`, ADR-0024), not a resolver error.
- Auto-close dupes when closing the canonical: rejected; a bulk side
  effect from one command can archive work unexpectedly.
- A `todo.py link` subcommand: deferred (plan TODO); the convention is
  hand-editable and the web UI already highlights any `key:value`.

Consequences:

- `close` may rewrite one other open Index line; it prints a Note for
  each back-ref added (same style as the renumbering Note).
- A prefix token can match zero or many issues; the ambiguous case now
  aborts `close` (ADR-0002's loud-ambiguity rule).
- The web UI `KEYVAL` regex highlights all three keys with no JS change.
- Tokens on a line survive closing: `close` archives the Index line
  verbatim, and the Details Directory is untouched.
