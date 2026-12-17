Follow-up to ADR-0021 (explicit todo.Store): the store is now an explicit immutable value, so concurrent in-process callers no longer race on store paths. The remaining process-global coupling is stdio and process exit:

- cmd_* print to sys.stdout directly (27 print() sites) and _print_encoded() looks up sys.stdout/stderr per call; todo_webui._App._resolve (todo_webui.py ~line 473) swaps sys.stdout/sys.stderr to capture resolver output; an in-process host (codgent tools/issues.py _run_todo) also swaps sys.stdout/sys.stdin around each cmd_* call.
- _fail() prints to stderr then sys.exit(1); in-process callers must catch SystemExit.
- cmd_comment reads sys.stdin.isatty() and read_stdin_bytes().

Consequence: a threaded host that runs a web UI request and a tool call concurrently can interleave two stdout swaps - one caller's printed output (e.g. 'Created issue [<hash>] ...') lands in the other's capture buffer. No store corruption (store is per-call explicit now), but output can be lost/misattributed.

Suggested API directions (both discussed on the codgent side, hash recorded there):
1. Passed streams: cmd_*(args, store=None, out=None, err=None, in_=None) defaulting to sys.stdout/sys.stderr/sys.stdin; print sites become print(..., file=out). _print_encoded already takes stream= and owns the py2 UTF-8 byte writer, so the encoding contract stays inside todo.py. Mechanical, CLI byte-identical. Plus a TodoError exception (or error sentinel) instead of _fail()'s sys.exit(1) for library callers.
2. Returned strings: cmd_* return (stdout_text, stderr_text) or a result object. Cleaner for pure library use but pushes the py2 str/unicode encoding contract onto every caller, and error text still needs a channel.

Opinion: passed streams + an exception fit this codebase best (smallest change that removes the process-global state; strings are a much larger rewrite).

Codgent-side cross-reference: codgent issue hash:a551084a ("Vendored todo.py cmd_* still swap sys.stdout/stderr/stdin and sys.exit(1): stdio race between tracker web UI and issue_* tools") (backfilled 2026-12-17).