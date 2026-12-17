Deferred from hash:70be6f02 implementation. The copy button uses hover-reveal (CSS :hover), which does not work on touch devices. Mobile support was explicitly skipped for this feature (user decision); add a touch-visible button (always visible on touch or a tap-reveal mechanism) when mobile support is wanted. See README.md "Customizing the colors" section and ADR-0010.

Progress (2026-12-17 04:05 UTC): fixed. Removed the hover-reveal CSS
(`tr .copy-btn { display: none; }` / `tr:hover .copy-btn`) from
PAGE_STYLE in todo_webui.py; copy buttons are now always visible on all
devices (desktop + touch). Landed together with the web UI client-side
sorting feature (ADR-0020). Tests: test_show_page_copy_button_always_visible
updated, test_index_copy_button_visible_on_list_rows added; suites
`env -u TODO_TRACKER_DIR python3 -m unittest test_webui` (42 OK, 1 skipped)
and `test_todo` (139 OK). Decision record: docs/adr/0020-webui-client-side-sorting.md
(amends ADR-0011, cross-refs ADR-0004).

Recommendations (2026-12-17): Codgent deepseek/deepseek-v4.1-flash-1214 (high)
- Always-visible copy buttons were chosen over a touch-only
  `@media (hover: none)` reveal (user decision in the grill-ask session).
- Spawned hash:3f7ccf71 (Priority cell bare letter display).

Closed 2026-12-17: fixed - hover-reveal CSS removed, copy buttons always
visible on all devices; evidence: the two copy-visibility tests above
green, suites 42 OK (webui) + 139 OK (todo). Decision record: ADR-0020
(client-side web UI sorting, amends ADR-0011). Spawned hash:3f7ccf71.
