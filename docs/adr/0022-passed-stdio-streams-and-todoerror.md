# ADR 0022: Passed stdio streams and TodoError replace process-global stdio and sys.exit

Status: accepted

Context: ADR-0021 made the store an explicit `todo.Store`, but `cmd_*`
still coupled in-process callers to process-global state: they printed
to `sys.stdout` directly (27 `print()` sites), `_print_encoded()` looked
up `sys.stdout`/`sys.stderr` per call, `_fail()` printed to stderr then
called `sys.exit(1)`, and `cmd_comment` read `sys.stdin.isatty()` /
`read_stdin_bytes()` from the process stdin. Both `todo_webui._App`
(per-request stdout/stderr swap to capture resolver output) and
in-process hosts (codgent `tools/issues.py` swaps stdout/stdin around
each `cmd_*` call) worked around this by swapping the process-global
streams. A threaded host running a web UI request and a tool call
concurrently can interleave two swaps, so one caller's output lands in
the other's capture buffer (issue hash:1721ad20, codgent hash:a551084a).
No store corruption remains, but output can be lost or misattributed.

Decision: `cmd_*` take explicit streams and raise instead of exiting.

- `cmd_*(args, store=None, out=None, err=None)` for all commands;
  `cmd_comment` also takes `in_=None`. `None` means "the current
  `sys.stdout`/`sys.stderr`/`sys.stdin`", resolved at call time (so
  existing stream swaps still work) by `_resolve_streams()`.
- Every `print()` site in `todo.py` becomes `_print_encoded(..., stream=out)`
  (or `stream=err` for trace lines). `_print_encoded` keeps ownership of
  the py2 UTF-8 byte writer, so the encoding contract stays inside
  `todo.py`; the CLI output is byte-identical.
- `_trace(args, msg, err=None)` writes to the passed err stream.
- `read_stdin_bytes(stream=None)` reads the passed stdin (default
  `sys.stdin` at call time); `cmd_comment` uses `in_` for both the
  `isatty()` check and the byte read.
- New `todo.TodoError(Exception)` with `.msg` (already prefixed, e.g.
  `'Error: ...'`). `_fail(msg)` raises `TodoError("Error: " + msg)` and
  `_fail_ambiguous()` raises a `TodoError` carrying all detail lines
  joined by `'\n'`. `cmd_*` and `resolve_identifier` never call
  `sys.exit(1)`: `cmd_close`'s missing-line error and `cmd_edit`'s
  editor-launch OSError also raise `TodoError`.
- CLI boundaries catch `TodoError`, print `.msg` to stderr, and
  `sys.exit(1)`: `todo.main()` and `md2todo.main()`. `md2todo.main()`
  also takes `out=None, err=None`; `run_import()` and
  `_report_warnings()` take streams so nothing writes to `sys.stderr`
  directly.
- `todo_webui._App._resolve()` passes `_DiscardStream()` as out/err and
  catches `self.todo.TodoError` instead of swapping `sys.stdout`/
  `sys.stderr` and catching `SystemExit`; `_Py2TextCapture` and
  `_new_capture()` are deleted (a sink accepting bytes and text replaces
  them).
- Tests: error paths assert `todo.TodoError` via
  `test_helpers.assert_todo_error(testcase, fn)` (returns the message);
  `TestLocalIssueTracker._add_capture`, `_edit_capturing_stderr`,
  `TestEncoding._capture_err` and the md2todo helpers follow.

Alternatives:
- Returned strings: `cmd_*` return `(stdout_text, stderr_text)` or a
  result object. Cleaner for pure library use, but pushes the py2
  str/unicode encoding contract onto every caller, and error text still
  needs a channel. Rejected: much larger rewrite, no benefit here.
- Error sentinel return value instead of an exception: rejected - it
  would make every caller check a return code, and an exception is the
  idiomatic Python failure channel (matches the existing assertion
  style of fail-fast).
- Keep `_fail()` calling `sys.exit(1)` and let hosts catch
  `SystemExit`: rejected - `SystemExit` is process semantics, not a
  library error; in-process callers cannot distinguish it from a real
  exit request, and it bypasses normal exception handling.
- Global lock around stdio swaps in hosts: rejected - that is what the
  removed `make_app(lock=...)` did; it serializes only same-process
  callers that share the lock and leaves the process-global state in
  place.

This supersedes nothing in ADR-0021 (the Store stays explicit and
immutable); it completes the de-globalization for the remaining
process-global state (stdio and exit).
