# ADR 0021: Explicit todo.Store replaces the module-global store paths

Status: accepted

Context: ADR-0017 resolved the store location once at import time into
module constants `TODO_FILE`, `DONE_FILE`, `ISSUES_DIR`, and
`apply_store()` mutated those globals. That made the store a
process-wide singleton: a test suite that `chdir()`ed still wrote into
the real store when `TODO_TRACKER_DIR` was exported (hash:0f6a64dc),
`todo_webui.make_app()` had to pin and restore the globals per request
behind a caller-supplied lock, and in-process callers could not hold two
stores at once. The web UI also needs to switch project dirs
dynamically. The globals were quick single-user/threaded tech debt
(grill-ask session 2026-12-17).

Decision: the store is an explicit value.

- `todo.Store(todo_path, done_path, issues_dir)`: immutable (read-only
  attributes; assignment raises `AttributeError`). Equality by value.
- `todo.resolve_store(dir_value=None, file_value=None)`: the ADR-0017
  precedence (CLI flags > env `TODO_TRACKER_DIR`/`TODO_FILE` > cwd
  defaults), returning a Store and mutating nothing. Explicit paths are
  absolutized; defaults stay cwd-relative.
- `TODO_FILE`, `DONE_FILE`, `ISSUES_DIR`, `apply_store()`, and the
  import-time `apply_store()` call are deleted (clean break, no shim).
  `DEFAULT_TODO_FILE` / `DEFAULT_DONE_FILE` / `DEFAULT_ISSUES_DIR` stay.
- Every `cmd_*(args, store=None)` (plus `ensure_environment`,
  `resolve_identifier`, `append_index_line`, `append_done_line`) takes
  an optional Store. `store=None` resolves env then cwd defaults at call
  time - the same resolution as before, but never captured at import.
  An explicit Store is used as given.
- `md2todo.py` resolves a Store in `main()` and passes it through.
- `todo_webui.make_app(store=None, todo_module=None, assets=...)`: the
  store argument accepts a `todo.Store` (used as given), a directory
  path, a `{'dir', 'file'}` dict, or `None` (resolved at `make_app()`
  time). The Store is fixed for the app's lifetime; there is no
  per-request pin/restore. The `lock` parameter and `DEFAULT_LOCK` are
  removed: the only downstream caller (codgent, `tools/issues.py`)
  passed its own lock only because the API required it, not because it
  relied on it. Its `_TODO_LOCK` stays for its own stdio swapping.
- Tests: `test_helpers.StoreTestCase` gives each class a tempdir Store
  and clears `TODO_TRACKER_DIR`/`TODO_FILE`; `test_env_isolation.py`
  spawns each previously leaking class in a child process with
  `TODO_TRACKER_DIR` set to a sentinel dir and asserts the sentinel
  stays empty.

This supersedes ADR-0017's clause that the store is read once at import
into module constants and that `apply_store()` mutates them; the
bundle model, `--dir`/`--file` semantics, precedence, and auto-creation
are unchanged.

Alternatives:
- Keep the globals plus a deprecation shim: rejected - the mutable
  global state is the root cause, and a shim keeps two ways to name a
  path.
- `cmd_*(args, store)` required with no default: rejected - it would
  force every caller to resolve a store even when the env/cwd default
  is what they mean; `store=None` keeps today's resolution while
  removing import-time capture.
- Namedtuple / plain dict for the store: rejected - a small class gives
  immutable read-only attributes and no key typos.
- Keep `make_app(lock=...)`: rejected - the only caller does not rely
  on it and the state it serialized no longer exists.

Follow-up: ADR-0022 completes the de-globalization for the remaining
process-global state (stdio and `sys.exit`); `cmd_*` take `out`/`err`/
`in_` streams and raise `todo.TodoError` instead of exiting.
