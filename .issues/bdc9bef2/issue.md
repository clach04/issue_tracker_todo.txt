Observed during the grill-ask session on hash:d252c7a2 (Evaluate detached-worktree git strategy): with the store living in a separate `issues` branch worktree and tools pointed at it via --dir/TODO_TRACKER_DIR, a bare `todo.py list` on a code branch does NOT fail - ensure_environment() auto-creates empty todo.txt/done.txt in the cwd and prints an empty list. The real store in the worktree is silently shadowed.

Repro (verified, git 2.25.1, recorded in the issue.md of hash:d252c7a2):
  T=/media/8TB_wd/local/code/issue_tracker_todo.txt/todo.py
  cd /tmp/wt-demo/r && git checkout feature   # after worktree add ../wt-issues issues
  python3 "$T" list        # -> empty list; git status shows ?? todo.txt ?? done.txt
  python3 "$T" list --dir ../wt-issues   # -> the real issues

ADR-0017 (configurable store location) explicitly accepted the trade-off "Missing directories are auto-created (mkdir -p); a typo path is silently created". This issue asks whether that trade-off still holds, at least for a bare cwd run, and what the alternatives are (fail loudly when no store exists, a `--init`/setup step, warning on stdout, etc.).

Also raised in the same session, deferred together with this: should todo.txt and done.txt live INSIDE the .issues directory (breaking layout change) instead of beside it?

Owner request 2026-12-28: deferred, do not implement yet.