Deferred alternative output layout for the read-only `todo.py check` subcommand (hash:cc877501, ADR-0024).

Current format (settled 2026-12-28, ADR-0024): one row per problem line, all finding codes combined on that row, e.g. `done.txt:41: multi-hash: own hash 0909170c; refs: ...`. A line with two codes prints once.

Alternative asked about during the grill session: one row per FINDING (same `file:line:` prefix repeated), so `grep ': multi-hash:'` finds every multi-hash row directly and a line with two codes prints two rows.

Why deferred: v1 ships one format only; no consumer asked for grep-per-code yet. Decide later whether to add a flag (e.g. `--per-finding`) or switch the default. Row format is a CI contract (ADR-0024), so changing it later needs sign-off.

Related: hash:cc877501 (check subcommand), ADR-0024.