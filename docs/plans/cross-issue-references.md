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

## TODO: docs follow-up

- [ ] TODO: verify README examples against the implemented behavior;
      adjust if wording drifts.

## Deferred (future, not in scope)

- [ ] TODO: `todo.py link` / `unlink` subcommand (append/remove a token
      on an Index line). Deferred: convention is hand-editable, grep
      finds tokens, and the web UI already highlights any key:value.
      Needs its own arg design and duplicate-token handling.
- [ ] TODO: show/list resolving or displaying related/dupe targets and
      derived back-links (deferred; read side is informational only).
