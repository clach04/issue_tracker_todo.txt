# Cross-issue reference tokens (related:, dupe:, duplicated-by:)

Status: open

Grill session 2026-12-26 on hash:470dc24a (cross-issue references). All
decisions settled; design record is docs/adr/0023-cross-issue-reference-tokens.md
and the user syntax is in README.md ("Cross-issue references").
Implementation deferred to a fresh session (the design was settled in
this one; code + py2/py3 tests get their own baseline). The issue
hash:470dc24a stays open until the TODOs below are done.

## Syntax (settled)

- Keys: `related:`, `dupe:`, `duplicated-by:`.
- Value: 4-8 hex chars, standalone word. Always write 8 lowercase hex;
  accept a shorter prefix or uppercase hex on read.
- Lenient grammar: a non-hex or too-short value is ordinary prose, never
  an error. A dangling hash (absent from todo.txt and done.txt) is
  tolerated.
- Recognized anywhere in an Index line, issue.md or a comment.
- Informational only: show/list/close never traverse tokens (except the
  close back-ref rule below).

## TODO: parse tokens

- [ ] TODO: add a token parser in todo.py: standalone
      `(related|dupe|duplicated-by):([0-9a-fA-F]{4,8})` word match
      (whitespace-delimited; case-insensitive key and hex on read).
      Non-matching values are not tokens. Unit tests for boundary cases
      (prose containing `related:xyz`, longer hex runs, embedded in
      words).

## TODO: close back-references

- [ ] TODO: in `cmd_close`, scan the closing issue's Index line for
      relationship tokens only (never issue.md or comments).
- [ ] TODO: counterpart map: `dupe:` -> `duplicated-by:`,
      `duplicated-by:` -> `dupe:`, `related:` -> `related:`.
- [ ] TODO: resolve each token's hex prefix against todo.txt + done.txt
      (ADR-0002 prefix rule):
      - one match, target open -> append `<counterpart>:<full 8-hex>`
        at the END of the target's open Index line (after +project /
        @context tags);
      - zero matches, or the match is in done.txt -> skip that back-ref
        and print a Note (close still succeeds);
      - multiple matches (ambiguous prefix) -> fail loudly, exit 1,
        nothing archived (same loud-ambiguity rule as ADR-0002).
- [ ] TODO: suppression: skip when the same counterpart key already
      names that hash on the target line (case-insensitive). Two tokens
      resolving to the same key+target write once. A token naming the
      closing issue's own hash is ignored.
- [ ] TODO: close prints a Note for each back-ref added (style of the
      existing renumbering Note).
- [ ] TODO: the close-only mint branch (no-hash manual line, ADR-0002)
      applies the same back-ref rule to the minted line.
- [ ] TODO: tests: dupe close adds duplicated-by to canonical; canonical
      close adds dupe to dupe; related both ways; suppressed when
      present; archived/absent target skipped with Note; ambiguous
      prefix exits 1 and archives nothing; self-reference ignored;
      duplicate tokens write once; minted-line close; tokens on the
      archived line survive verbatim; py2 + py3 green.

## TODO: add-time and link write paths

Feedback added 2026-12-30 (codgent session b02e117912cf, while linking two
freshly filed issues by hand - see the comment on hash:470dc24a).

- [ ] TODO: add an `add --related <hex>` (repeatable) flag that appends
      `related:<8-hex>` tokens to the new issue's Index line at creation
      time. This is NOT in the settled design: add-time linking was
      missed, and it is the common case (an issue is usually linked when
      it is filed).
- [ ] TODO: accept the same value forms on the CLI: bare `db2396bc`,
      `hash:db2396bc`, and `related:db2396bc` all normalize to the bare
      lowercase 8-hex form; reject/ignore a non-hex value the same way
      the parser does (lenient grammar, ADR-0023).
- [ ] TODO: write-time validation for EVERY new write path (add, link,
      close back-ref): refuse a ghost target (no line resolves), a
      self-reference, and a duplicate token (same key + target already
      present). The plan's suppression / self-reference / duplicate rules
      currently live only in `cmd_close`; the add-time and link paths
      have no stated rule. hash:ea09115d covers the close-time ghost
      Note only.
- [ ] TODO: decide and document whether add-time / link writes are
      ONE-WAY or BIDIRECTIONAL. ADR-0023 settles "both sides written"
      for `close` only. Add-time one-way is the safe default (a new
      issue's author cannot know the target line is still where they
      think it is); if bidirectional, the same suppression / ambiguous
      prefix / Note rules as `close` apply.
- [ ] TODO: note the store has no file lock (codgent serializes its own
      read-modify-write with `_TODO_LOCK` in tools/issues.py). A second
      line rewritten by add/link/close can race a concurrent CLI or web
      UI writer and lose a line - decide whether that is accepted
      (document it) or a lock is needed.
- [ ] TODO: tests: add --related writes the token in the right slot
      (before the own hash: token, not after +project/@context); all
      three value forms normalize; ghost / self-reference / duplicate
      refused; one-way vs bidirectional behavior; no token when the flag
      is omitted; py2 + py3 green.

## TODO: docs follow-up

- [ ] TODO: verify README examples against the implemented behavior;
      adjust if wording drifts.
- [ ] TODO: downstream vendored README (codgent tools/vendor/todo/) is a
      cut-down that DROPS the "Cross-issue references (ADR-0023)" section
      present upstream at README.md:140. That is why the syntax had to be
      grepped out of `RELATIONSHIP_TOKEN_RE`. Keep the section in sync
      when this lands.

## Deferred (future, not in scope)

- [ ] TODO: `todo.py link` / `unlink` subcommand (append/remove a token
      on an Index line). Deferred: convention is hand-editable, grep
      finds tokens, and the web UI already highlights any key:value.
      Needs its own arg design and duplicate-token handling. Note: most
      links appear AFTER both issues exist (an issue filed before its
      sibling cannot carry a `related:` to it), so `link` is the
      post-creation path that add-time cannot cover.
- [ ] TODO: show/list resolving or displaying related/dupe targets and
      derived back-links (deferred; read side is informational only).
