Found 2026-12-17 while running the upstream suite from a codgent bash shell (codgent exports TODO_TRACKER_DIR=<project_dir>, see codgent tools/__init__.py:1804).

Defect: TestWebUI.setUp (test_webui.py:54) only chdir()s to a tempdir and never clears TODO_TRACKER_DIR / TODO_FILE. todo.py calls apply_store() at import time, which absolutizes TODO_TRACKER_DIR into TODO_FILE/DONE_FILE/ISSUES_DIR, so the chdir has no effect: every _add() in the suite writes into the REAL store. Only the two later classes (TestMakeApp ~line 622, TestStoreLocation ~line 830) pop the env vars.

Measured damage: running the suite with TODO_TRACKER_DIR set to a real codgent store wrote 66 junk issues into that store's todo.txt, done.txt and .issues/ (cleaned up by hand). Upstream CI never sees it because the env vars are unset there.

Repro:
  cd issue_tracker_todo.txt
  TODO_TRACKER_DIR=/path/to/real/store python3 -m unittest test_webui
  # /path/to/real/store/todo.txt grows

Suggested fix: save/pop TODO_TRACKER_DIR + TODO_FILE in TestWebUI.setUp and restore in tearDown (same pattern as TestMakeApp/TestStoreLocation), or point them at the tempdir. Regression test: with the env var set to a sentinel dir, assert the sentinel todo.txt is unchanged after a TestWebUI run.

Requested by codgent (codgent issue hash:452ed799 there); codgent also wants a note in its tools/vendor/todo/README.md to run upstream tests with env -u TODO_TRACKER_DIR.