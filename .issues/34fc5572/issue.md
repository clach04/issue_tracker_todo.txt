Spawned from hash:0f6a64dc (test_webui.py TestWebUI pollutes the real store when TODO_TRACKER_DIR is set), which exposed the root cause: todo.py calls apply_store() at import time and mutates module globals TODO_FILE/DONE_FILE/ISSUES_DIR, so chdir() in tests has no effect and any in-process caller shares mutable store state.

Design settled in a grill-ask session 2026-12-17 (user decision: de-globalize now, tests with it; the globals were quick single-user tech debt, and the web UI needs to switch project dirs dynamically).

Scope:
- todo.Store: immutable class, read-only attrs todo_path, done_path, issues_dir (py2/py3 stdlib).
- todo.resolve_store(dir_value=None, file_value=None): replaces apply_store(); flags > env (TODO_TRACKER_DIR/TODO_FILE) > cwd defaults; returns a Store, mutates nothing. Explicit paths absolutized; defaults stay cwd-relative.
- Delete TODO_FILE/DONE_FILE/ISSUES_DIR globals, apply_store(), and the import-time apply_store() call. Clean break, no shim. DEFAULT_* constants stay.
- cmd_*(args, store=None) for all 7 commands: store=None resolves env then cwd default at call time; explicit Store used as given (same resolution as today).
- md2todo.py passes a Store instead of reading todo.TODO_FILE etc.
- todo_webui.py: make_app(store=None, todo_module=None, assets=...); store accepts a Store, a directory path, a {'dir','file'} dict, or None (resolved at make_app time). No per-request pin/restore. Drop lock param and DEFAULT_LOCK (codgent, the only downstream caller, does not rely on it; its call and app.lock assertion update in codgent's own re-vendor issue). Module-level application = make_app() kept.
- test_helpers.py (not test_*.py): base TestCase creating a tempdir Store, restoring cwd/env.
- Both test files updated to pass explicit Stores; all 4 leaking classes covered (test_webui.TestWebUI; test_todo.TestLocalIssueTracker, TestGfmImport, TestEncoding).
- test_env_isolation.py: one subprocess sentinel test per leaking class (child runs with TODO_TRACKER_DIR=<fresh sentinel>; assert sentinel stays empty).
- New ADR 0021: explicit Store replaces module globals; supersedes ADR-0017's module-constants/apply_store() clause. ADR-0017 gets a cross-ref note. README make_app embedding section updated.

Not in scope: codgent re-vendor + its README note (codgent issue hash:452ed799 there).