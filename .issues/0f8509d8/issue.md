Found 2026-12-17 while stress-running test_webui.py (failed 1 in ~4-38 runs). Pre-existing at HEAD e7087b8 (reproduced with git archive HEAD in a clean dir, env -u TODO_TRACKER_DIR), not caused by hash:0f6a64dc / hash:34fc5572.

Defect: test_show_page_ambiguous_prefix_404 (test_webui.py ~line 438) mints two time-seeded hashes and takes their shared prefix. When that prefix is all digits AND in range as a todo.txt line number (e.g. '1' with 2 lines), todo.resolve_identifier's dispatch (ADR-0002) resolves it as a LINE NUMBER first, returns 200, and the assertEqual(status, '404 Not Found') fails. The _with_populated_store variant has the same shape.

Repro (intermittent, depends on minted hashes):
  for i in $(seq 1 60); do env -u TODO_TRACKER_DIR python3 -m unittest test_webui.TestWebUI.test_show_page_ambiguous_prefix_404 2>&1 | grep -q '^FAIL:' && echo FAILED; done

Fix direction: skip (or pick a non-digit shared prefix) when the common prefix is all digits / an in-range line number, same skip mechanism already used when the hashes share no prefix. Apply to both ambiguous-prefix tests.