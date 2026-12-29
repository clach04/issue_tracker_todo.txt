Follow-up from the ADR-0023 wording fix (hash:cc877501 grill session, 2026-12-28). Idea 2 of the recap: warn at write time, not only at audit time.

What: `todo.py close` scans the closing issue's Index line for Relationship Tokens (`related:`, `dupe:`, `duplicated-by:`, ADR-0023) and, for each token whose 4-8 hex prefix resolves to no line in todo.txt or done.txt, prints a Note (same style as the existing renumbering Note and the back-ref skip Note). Close still succeeds; the Note is informational.

Why: today a ghost link (typo, deleted line, wrong hex) is reported only by `todo.py check` (`ghost-ref`, exit 1, ADR-0024). A user closing an issue with a bad link gets no warning until someone runs check. A Note at close time surfaces the mistake where it was written.

Status: NOT designed yet - behavior change, needs sign-off and a scan of existing lines.

Design questions for the deciding session:
- Note wording and stream (stdout, like the renumbering Note).
- One Note per ghost token, or one combined Note listing all of them.
- Does the token still get back-ref handling? (depends on the close back-ref work, docs/plans/cross-issue-references.md TODOs: currently cmd_close has no back-ref code, so a ghost token today is simply skipped.)
- Prefix rule: resolve 4-8 hex prefix against todo.txt + done.txt like check's `ghost-ref` (ADR-0023 read rule), case-insensitive.
- Scope: closing line only (never issue.md/comments), matching ADR-0023's close rule.
- Does it change any exit code? Proposed: no (Note only, close still exits 0).

Repo scan: 0 ghost refs in this repo today (both `related:` tokens on todo.txt:1 resolve to done.txt lines), so no existing line's close output would change.

Related: ADR-0023 (relationship tokens; "tolerated" reworded 2026-12-28 to point at check), ADR-0024 (`check` ghost-ref), hash:cc877501 (check subcommand, closed), docs/plans/cross-issue-references.md (close back-ref TODOs, still open).