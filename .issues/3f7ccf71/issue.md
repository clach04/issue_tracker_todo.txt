Spawned from the web UI sorting grill session (ADR-0020, hash:0649b64e).

The Priority cell in the / list tables currently shows the raw todo.txt token, e.g. '(A)'. A stripped bare letter ('A') would be nicer to read.

Scope: webui.js fillSortCells() strips the parentheses when filling the Priority cell (or todo_webui.py if the cell fill ever moves server-side). Keep the raw token as the sort key so ordering stays identical to the CLI. Empty cell for unprioritised rows stays as is.

Note: ADR-0020 records raw-token display as the v1 decision; this issue is the deferred follow-up.