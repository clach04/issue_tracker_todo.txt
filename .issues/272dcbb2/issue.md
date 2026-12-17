Requested by codgent (ADR 0043, docs/adr/0043-vendored-tracker-webui-subapp.md in the codgent repo; codgent issue hash:a437ba4b there) which vendors todo_webui.py + webui.js and mounts the UI at /tracker/ inside its own server.

Needed upstream changes:
- make_app(store=..., todo_module=..., lock=...) returning a WSGI callable that pins the store per request (todo.apply_store), builds page links from SCRIPT_NAME (so mounting under a prefix works), and serializes through the caller-supplied lock (todo.py store paths are module globals; codgent shares one module + one lock with its agent tools).
- Links in _page/_index_page/_show_by_hash/_serve_static must be prefix-aware; standalone main() keeps the full page and / default.
- test_webui.py updated for the factory (source suite stays green).

Also requested by codgent: a way to emit only the webui.js bootstrap script tag (no markdown-it / highlight.js script tags) - codgent serves webui.js verbatim without the two vendored libs; its render steps already no-op without them, but the script tags must be selectable.

No behavior change for the standalone todo_webui.py user.