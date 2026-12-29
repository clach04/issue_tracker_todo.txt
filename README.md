# Local Issue Tracker (`todo.py`)

A lightweight, local-first issue and bug tracking system for repositories that combines the simplicity of `todo.txt` with rich flat-file descriptions, timestamped comments, and attachments.

Designed for developers who want a fast, grep-friendly, dependency-free tracker living directly inside their git repository.

---

## Importing the tracker + agent rules into another project

`AGENTS-SNIPPET.md` (repo root) is a copy/paste pack for other
repositories: an `AGENTS.md` block with the tracker workflow rules
agents should follow, reasons inline. See its header for usage.

---

## Features

  * **Standard Library Only**: Written in pure Python, compatible with both **Python 2 (2.7+)** and **Python 3**. No external dependencies required!
  * **`todo.txt` Compatible Index**: Open tasks live in a human-readable `todo.txt` file at your repo root, extended with clean custom metadata (`hash:ABC12345`).
  * **Automatic Archiving**: Closed issues migrate automatically from `todo.txt` to `done.txt`, keeping your active view clean and lightweight.
  * **Rich Flat-File Details**: Issues with a description get a sibling `.issues/<hash>/` directory:
      * `issue.md`: The primary issue body/description.
      * `comments/`: Chronological comment markdown files named with UTC timestamps (`YYYYMMDD_HHMMSS.md`). Created on first comment.
      * `attachments/`: A dedicated folder for screenshots, logs, or associated files.

    Title-only issues (added without `-d`) live in `todo.txt` alone until their first comment or `edit`, which lazily creates the directory.

    Manually added `todo.txt` lines without a `hash:` token are supported
    for closing: `todo.py close <line number>` mints a hash at close time
    and archives the line with it (`x <date> <line> hash:<minted>`).

---

## Index order

`todo.txt` is **chronological**: `add` appends, exactly as `close`
appends to `done.txt` (ADR-0004).

  * **`add` appends, so it never renumbers.** An Index line number is
    stable only while the issue stays open: `close` removes its line and
    shifts every later line number up, and hand edits to `todo.txt` can
    renumber too. For a reference that survives closing and renumbering,
    copy the `hash:<hex>` identifier instead.
  * `add` prints the new number:
    `Created issue [<hash>] at line N: '<title>'`.
  * A `todo.txt` written before this change is reverse-chronological (the
    old `add` prepended). No migration is needed: `--reverse` reads such a
    file oldest-first, and new issues simply append below the old ones.
  * Display order may differ from Index order once `--sort` or
    `--reverse` are used, but every printed row keeps its **true Index
    line number**, so sorted output is visibly non-monotonic. The number
    always means "the Index line", never "the row on screen".

## Filtering by priority

`list -p` / `--priority-filter` takes a **spec**, not a letter lookup
(ADR-0005). `A` is highest, `Z` lowest.

| Spec  | Meaning          | Matches             |
| ----- | ---------------- | ------------------- |
| `C`   | exact            | `(C)` only          |
| `A-C` | range, inclusive | `(A)`, `(B)`, `(C)` |
| `C+`  | C **and better** | `(A)`..`(C)`        |
| `C-`  | C **and worse**  | `(C)`..`(Z)`        |

```text
todo.py list -p A-C          # A through C
todo.py list -p B+           # B and better (A, B) - the "do this next" list
todo.py list -p B+ --sort priority
```

  * Case-insensitive; surrounding whitespace is trimmed.
  * The bound forms take any letter: `A-` is every prioritised issue,
    `Z+` its mirror. `A-Z` is the "prioritised only" filter.
  * **Unprioritised issues never match** a spec: a missing priority is not
    a priority, and `--sort priority` puts them last.
  * Rejected loudly (exit 1) with the accepted shapes in the message:
    `ABC`, `-C`, `A-Z-`, and a **swapped range** like `C-A` (never
    silently swapped - an empty list after a bad guess reads as "no
    matching issues"). A spec starting with `-` needs the attached form,
    `--priority-filter=-C`, because `-p -C` is swallowed by the option
    parser.
  * `list --closed` accepts an **exact letter only** (`-p C`). Archived
    lines are not reliably parseable for priority yet (hash:b8480e3f), so
    any grammar spec on `--closed` fails loudly rather than printing an
    empty list.
  * `add` keeps `-p` / `--priority`: it *sets* a priority, `list`
    *filters* by one.

## Sorting the list

`--sort` and `--reverse`/`-r` reorder the **display only**; the Index
file is never rewritten (ADR-0004).

```text
todo.py list                       # Index order (chronological)
todo.py list --sort priority       # (A)..(Z) first, unprioritised last
todo.py list --sort date           # oldest first
todo.py list --sort date -r        # newest first
todo.py list -r                    # reversed Index order
todo.py list --closed --sort date  # view flags apply to the Archive too
```

  * Every row keeps its **true Index line number**, so sorted output is
    visibly non-monotonic (rows print as `2`, `3`, `1`). The number always
    means the Index line, never the row position.
  * Ties keep Index order (stable sort), in both directions.
  * **`date` key**: the first date token on the line; on an archived line,
    the first date token after the `x <completion-date>` prefix.
    *Caveat*: a line with no date token sorts into an **undated bucket
    that is always last**, so `--sort date -r` is not a byte-for-byte
    reversal of `--sort date`. Pre-append `todo.txt` files (and every
    hand-written line) frequently lack a date token.
  * **`priority` key**: `(A)`..`(Z)` in order, unprioritised **last**. A
    missing priority is not "highest".
  * Buckets (undated, unprioritised) stay last under `--reverse`: only the
    sortable block is reversed, so `--sort priority -r` still shows
    prioritised work first.
  * `-r` without `--sort` is just reversed Index order - one rule, no
    special case. On a pre-append (reverse-chronological) file it is the
    cheapest way to read oldest-first.
  * There is no `--sort hash`: an 8-hex token has no ordering meaning, and
    file order already provides a stable arbitrary order. There is no `-s`
    short flag for `--sort` (deferred, hash:50000d8e).

## todo.txt key value pairs

Here is a breakdown of the key-value pairs and metadata tags utilized by the local issue tracker's extended `todo.txt` format:

  * **`hash:<ID>`** (Custom Key-Value)
    The core linking mechanism of the tool. It maps a `todo.txt` index line directly to its sibling directory inside `.issues/<hash>/` (e.g., `hash:7a4f9b21`). `show` prints the ready-to-paste explicit form as a `Hash Token : hash:<hex>` line, so an identifier never has to be reassembled from the `hash:` token in the index line (and a digit-only hash is never mistaken for a line number). Storing the hash explicitly ensures that if you edit or update the issue title in the index file, the underlying description, comments, and attachments remain permanently and unambiguously attached.
  * **Priority `(A)` through `(Z)`** (Standard Prefix Notation)
    Placed at the very beginning of the index line to indicate urgency (e.g., `(A)` for critical issues, `(B)` for normal tasks). The CLI parses this for filtering (`list -p` / `--priority-filter`, a spec like `A-C`) and sorting (`list --sort priority`).
  * **Project Tags (`+<project>`)** (Standard `todo.txt` Metadata)
    Used to group issues under specific subsystems, modules, or features within your repository (e.g., `+backend`, `+auth`).
  * **Context Tags (`@<context>`)** (Standard `todo.txt` Metadata)
    Used to categorize issues by category, environment, or task type (e.g., `@bug`, `@enhancement`, `@cli`).

## Cross-issue references (ADR-0023)

Three relationship keys let issues name each other:

| Key                   | Written on    | Means                               |
| --------------------- | ------------- | ----------------------------------- |
| `related:<hex>`       | either issue  | generic link                        |
| `dupe:<hex>`          | the duplicate | this issue duplicates `<hex>`       |
| `duplicated-by:<hex>` | the canonical | this issue is duplicated by `<hex>` |

```text
(A) 2026-11-11 Canonical issue hash:aaaa1111 +trackertool
(B) 2026-11-11 Dupe of it dupe:aaaa1111 hash:bbbb2222 +trackertool
```

  * Value = 4-8 hex chars, standalone word. Always write 8 lowercase hex;
    a shorter prefix or uppercase hex is accepted on read. A non-hex or
    too-short value is ordinary prose, never an error.
  * Recognized anywhere in an Index line, `issue.md` or a comment. Tokens
    are informational only: `show`/`list` never traverse them, and a
    dangling hash is tolerated.
  * Both sides are expected. `close` maintains the other side for tokens
    on the closing issue's **Index line** (never `issue.md`/comments):
    `dupe:` <-> `duplicated-by:`, `related:` <-> `related:`.
      * Target open: the counterpart token is appended at the end of the
        target's Index line, unless the same key already names that hash
        there (case-insensitive). Close prints a Note.
      * Target absent or archived: skipped, with a Note.
      * Ambiguous prefix (matches several issues): loud error, exit 1,
        nothing archived.
      * Self-reference ignored; duplicate tokens write once.
  * Write the bare hex form in a relationship value (e.g.
    `dupe:aaaa1111`), not `dupe:hash:aaaa1111`. The embedded `hash:` form
    is no longer hijacked (own hash = last candidate token, ADR-0002
    amendment) but the bare value is the convention and the web UI
    highlight is the same.

## How the hash is created

`add` and the close-time mint for hand-written lines share one function
(`generate_hash` in `todo.py`):

```text
hash = sha256_hex( title_utf8 + local_iso_timestamp )[:8]
```

  * `title` is the issue title as UTF-8. For close-time minting of a
    hand-written line it is the title parsed from that line: the
    `hash:` token onward is cut, leading priority and date tokens are
    dropped, and the remaining words are re-joined with single spaces
    (so runs of whitespace collapse before hashing).
  * `local_iso_timestamp` is `datetime.datetime.now().isoformat()` in
    local time (microseconds included when non-zero, e.g.
    `2026-11-07T13:49:02.123456`), taken at mint time and never stored.
  * The result is the first 8 characters of the lowercase hex SHA-256
    digest, so a hash is always 8 chars of `[0-9a-f]`.

Consequences:

  * The hash is not a function of the title alone: adding the same
    title twice yields two different hashes. It is also independent of
    the line number, so reordering `todo.txt` renames nothing.
  * An 8-char prefix is 32 bits of digest space, so collisions are
    possible in principle. Every minting path (`add`, `hash`, and the
    close-time mint) retries against the hashes already present in
    `todo.txt` and `done.txt`, and fails loudly after 10 tries, so a
    duplicate token can never enter the Index.
  * A line's **own hash** is the last candidate token on the line
    (ADR-0002 amendment, hash:329864d6, hash:0909170c, hash:57b9272a):
    a `hash:<hex>` word optionally wrapped in punctuation
    (`hash:deadbeef,`, `(hash:deadbeef)`, backticks, quotes, brackets).
    A `hash:` literal in title prose (e.g. `` `hash:XYZ` ``) or
    embedded in another token (`dupe:hash:<hex>`) is not a candidate:
    `show`, `close` and the web UI compare the extracted own hash,
    never a substring. `close` archives only the line whose own hash
    matches. A line with two candidate tokens uses the last one, so
    quote other hashes as `hash:<hex>` or bare hex, not as a second
    token. Upgrade note: after upgrading, run `todo.py check` over
    `todo.txt` + `done.txt` before relying on the new rule; a line whose
    old first-match hash differs from its new last-candidate hash is
    flagged `multi-hash` (see "Checking the store" below).
  * Hashes are not reproducible (local clock, microsecond resolution)
    and nothing re-derives them: the `hash:` token in the Index, or in
    `done.txt` after closing, is the only record.

## Text encoding: canonical UTF-8 (ADR-0019)

Every text file the tracker reads or writes is UTF-8, pinned explicitly
(the locale encoding is never trusted - on Windows that means cp1252
never leaks into `todo.txt`). Line endings are preserved verbatim
(`newline=''`: a CRLF worktree stays CRLF).

  * Non-ASCII titles/descriptions/comments are fine on py2 and py3:
    they are stored as UTF-8 bytes. `add` with an em-dash or a snowman
    in the title works, and the next `add` works too.
  * Reads are strict UTF-8 by default. A legacy file with invalid bytes
    (e.g. written by an old version in cp1252) fails loudly with the
    file name, byte offset, and the offending byte - and is left
    untouched - instead of a raw traceback.
  * Opt-in tolerant mode repairs such files losslessly:
    `TODO_TOLERANT_UTF8=1` reads undecodable bytes as literal `\xNN`
    escapes, which round-trip back to the identical bytes on rewrite.
    Turn it on, fix/transcode the bytes to UTF-8, then turn it off.
  * `show` descriptions/comments and the web UI are display-only and
    never crash on stray bytes (undecodable bytes show as `\xNN`
    escapes / replacement chars). Comments from stdin stay
    byte-faithful as before.
  * Console output is UTF-8 with `\uXXXX` escapes for characters the
    console cannot encode, so printing never crashes a cp1252 terminal.

Python 2 note: on Windows, py2 `sys.argv` arrives as cp1252 bytes and
characters outside cp1252 are already turned into `?` by the OS before
the program sees them. Such titles are unrecoverable under py2 (use
py3, or pipe text via stdin); everything else works.

## Minting hashes for hand-written lines

Because `todo.txt` is a plain text file, lines can be written by hand
without a `hash:` token. An **Unhashed Line** has no details directory
and no identifier: `show` / `comment` / `edit` refuse it, and `close`
mints a hash at close time so the archived line is addressable.

`todo.py hash` mints hashes for them on demand:

```text
todo.py hash                 # every Unhashed Line in todo.txt
todo.py hash 7               # one line, by line number
todo.py hash "some title"    # one line, by title substring
```

  * The minted token is **appended at the end of the line**
    (`... some title hash:1a2b3c4d`), not inserted before the
    `+project` / `@context` tags. Appending keeps the derived title
    unchanged, so existing title-substring identifiers keep resolving.
  * Already-hashed lines are never touched, so `hash` is idempotent. When
    there is nothing to mint it prints `nothing to mint` and does not
    write the file at all.
  * Targeting an already-hashed line is an error (exit 1), as is an
    ambiguous title match among Unhashed Lines.
  * Minted hashes are retried until unique across the hashes in
    `todo.txt` and `done.txt` (10 tries), then the command fails loudly.
    `add` and the close-time mint do the same.
  * `todo.txt` only: `done.txt` has no backfill yet. No `.issues/<hash>/`
    directory is created - a repaired line stays title-only, and the
    directory appears on the first comment or `edit`.
  * No `--dry-run`: `todo.txt` is versioned, so `git diff` is the
    preview, and the command prints one line per minted entry.

## Checking the store (`todo.py check`, ADR-0024)

`todo.py check` is a **read-only** audit of the store. It never writes,
mints, or creates a directory; it only reports. Use it as a CI gate or
as the pre-upgrade scan for the own-hash rule (ADR-0002).

```text
todo.py check                 # audit the store in the current directory
todo.py check --require-hash  # also fail on Unhashed Lines
todo.py check --dir path      # audit another store (--file works too)
```

Exit codes:

| Code | Meaning                                                                                                                 |
| ---- | ----------------------------------------------------------------------------------------------------------------------- |
| `0`  | clean, or only non-gating rows (`unhashed` alone)                                                                       |
| `1`  | at least one gating finding                                                                                             |
| `2`  | `check`'s own error: missing store dir, `todo.txt` or `done.txt`, undecodable file, or a store path that is a directory |

Scope: Index lines only (`todo.txt` + `done.txt`). `issue.md` and
comment files are never scanned. `.issues/` is optional: a missing
directory means zero directories to check, not an error.

### Finding codes

Each problem line prints one row:

```text
file:line: code[, code...]: own hash <hex>; refs: <all refs in order>; old first-match <x> -> last-candidate <y>
```

`refs:` lists every `hash:<hex>` literal on the line in order, each
flagged `(candidate)`, `(candidate, own)` (the last candidate token,
the line's own hash) or `(embedded)` (a `hash:<hex>` glued inside a
larger word, e.g. `dupe:hash:aaaa1111`). The `old first-match ... ->
last-candidate ...` clause appears only when the old first-match rule
and the new last-candidate rule disagree. Non-hex prose (`hash:XYZ`,
`hash:<hex>`, a bare `hash:`) is ignored and is not a ref.

| Code             | Meaning                                                                                                                                                                 | Gates exit 1?                                   |
| ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- |
| `unhashed`       | non-blank Index line with no candidate hash token                                                                                                                       | no (row prints, exit 0) unless `--require-hash` |
| `multi-hash`     | more than one candidate hash token on a line; last wins, so the identity can flip                                                                                       | yes                                             |
| `duplicate-hash` | the same own hash on more than one line (across `todo.txt` + `done.txt`); the row names the other lines: `also on todo.txt:117`                                         | yes                                             |
| `embedded-hash`  | a valid `hash:<hex>` glued inside a larger word (`dupe:hash:aaaa1111`); convert it to a Relationship Token (`related:aaaa1111`) or the bare hex form (`dupe:aaaa1111`)  | yes                                             |
| `ghost-ref`      | a Relationship Token (`related:` / `dupe:` / `duplicated-by:`) naming a hash that is on no Index line (a 4-8 hex prefix resolves against any line's own hash, ADR-0023) | yes                                             |
| `orphan-dir`     | a `.issues/<name>/` directory whose name is no line's own hash                                                                                                          | yes                                             |

An Orphan Directory has no line number; its row names the directory:

```text
.issues/deadbeef: orphan-dir: no line in todo.txt or done.txt
```

An Index line without a `.issues/<hash>/` directory is **not** a
finding: a title-only issue legitimately has no Details Directory.

Row order: `todo.txt` by line number, `done.txt` by line number, then
orphan directories sorted by name. Rows and the closing summary go to
stdout; exit-2 errors go to stderr. One row per problem line, all its
codes combined (e.g. `done.txt:41: multi-hash: ...`).

Summary line (always last):

```text
check: clean (todo.txt: 0, done.txt: 0, .issues: 0 problem; scanned N + M lines)
check: K problem row(s), F finding(s) (todo.txt: A, done.txt: B, .issues: C problem; scanned N + M lines)
```

- `K` = problem rows (problem lines + orphan dirs); `F` = codes across
  all rows.
- A `duplicate-hash` row ends with `also on <file>:<line>[, ...]` naming
  every other line that shares the own hash (never itself), so the row
  carries its own proof.
- `A` / `B` / `C` = problem rows per source: lines in `todo.txt`, lines
  in `done.txt`, orphan `.issues/` dirs. They sum to `K`.
- `scanned N + M lines` = total lines read (`todo.txt` + `done.txt`,
  blank lines included). It is a scan total, NOT a problem count.

### Example

A line quoting an old hash before its own hash (the `multi-hash`
upgrade diff):

```text
todo.txt:1: multi-hash: own hash 0909170c; refs: hash:deadbeef (candidate), hash:0909170c (candidate, own); old first-match deadbeef -> last-candidate 0909170c
check: 1 problem row(s), 1 finding(s) (todo.txt: 1, done.txt: 0, .issues: 0 problem; scanned 1 + 0 lines)
```

Fix: reword the title to quote the bare hex (`deadbeef`) or use a
Relationship Token, so the line has a single candidate token.

## Suppressing the editor launch

`edit` spawns `$EDITOR` / `$VISUAL` (or `vim`, `nano`, `vi`, `notepad`).
Batch and CI shells rarely want that, so a non-empty `TODO_NO_EDITOR`
suppresses the launch:

```text
TODO_NO_EDITOR=1 todo.py edit 3   # Error: editor launch disabled by $TODO_NO_EDITOR
```

  * It suppresses **launching an editor**, nothing else: no process is
    started, and `edit` fails loudly instead (exit 1, no silent success).
  * Any non-empty value suppresses; `0` and `false` do too (no value
    parsing). Unset or empty leaves the launch enabled.
  * The check runs **before** any side effect: a refused `edit` creates no
    `.issues/<hash>/` directory and no bootstrap `issue.md`.
  * Only `edit` reads it; no other command spawns an editor.

## Commenting from stdin

`comment` takes a comment body from Standard Input when the text
argument is `-` (the Dash Marker):

```text
cat notes.md | todo.py comment hash:XXXXXXXX
curl https://example.com/plot | todo.py comment hash:XXXXXXXX
```

  * The body is read as **raw bytes** and written as-is: no encoding
    validation, no newline normalization, no added header. The comment
    file is `.issues/<hash>/comments/<timestamp>.md` as usual. Works on
    Python 2 and 3 alike (py2 reads the `file` stdin directly, py3 reads
    `sys.stdin.buffer`).
  * **Empty stdin** is an error (exit 1, no comment file created).
  * **Any text argument plus piped stdin** is a loud error (exit 1, no
    comment file created): give one or the other. A text argument with
    stdin *redirected* from a file or `/dev/null` also counts as piped
    (`todo.py comment <id> "text" < /dev/null` errors); scripts that
    redirect stdin should use `todo.py comment <id> "text"` under a
    shell with no stdin redirect, or pass the body via stdin with `-`.
  * A literal `-` comment body is **not expressible** (accepted
    limitation; use a longer wording or edit the file directly).
  * `comment` takes **exactly one** text argument. Shell word-splitting
    (e.g. ``todo.py comment <id> `cat f` `` with a multi-word file) is a
    loud error naming the problem, not an argparse usage dump; quote the
    text or pipe it via `-`.
  * `comment` is the only command with stdin support.

## Store location (`--dir` / `--file`, ADR-0017)

The store is a **bundle**: `todo.txt`, `done.txt`, and `.issues/` live
in one directory and are relocated as a unit. Two knobs, available on
every `todo.py` subcommand, on `todo_webui.py`, and on `md2todo.py`:

```text
--dir DIR     relocate the bundle directory; file names stay fixed.
--file FILE   point at the todo index by name or full path.
```

A full path in `--file` implies its **parent directory** for the whole
bundle: `--file /home/me/notes/issues.txt` puts `done.txt` at
`/home/me/notes/done.txt` and `.issues/` at `/home/me/notes/.issues/`.
A bare file name only changes the name inside the resolved directory
(`--file issues.txt --dir notes`).

Precedence: **CLI flags > env vars > defaults**. The env vars are
`TODO_TRACKER_DIR` (same as `--dir`) and `TODO_FILE` (same as
`--file`). Relative values resolve against the process cwd; absolute
paths are allowed, so a store may live outside any repo.

```bash
python3 todo.py add --dir ~/notes 'issue in another store'
python3 todo.py list --file ~/notes/issues.txt
TODO_TRACKER_DIR=~/notes python3 todo_webui.py --port 8001
python3 md2todo.py notes.md --dir ~/notes
```

**Positional note:** the `--dir`/`--file` flags are parsed per
subcommand, so they must come **after** the subcommand
(`todo.py list --file X`). The global-option position
(`todo.py --file X list`) is not accepted yet — tracked as
`hash:40423e61`. Until then, use the env var form, which works
anywhere:

```bash
TODO_FILE=tmp/todo.txt ./todo.py list
```

A missing store directory is auto-created (mkdir -p semantics): a
non-existent dir is a valid empty tracker. The default store is
`todo.txt` + `done.txt` + `.issues/` in the current directory, exactly
as before.

**Library API (ADR-0021, ADR-0022):** there are no store module globals
and no process-global stdio. Call
`todo.resolve_store(dir_value=None, file_value=None)` to get an
immutable `todo.Store` (read-only `todo_path`, `done_path`,
`issues_dir`) and pass it to every
`cmd_*(args, store=None, out=None, err=None)` call (`cmd_comment` also
takes `in_=None`), or pass `store=None` to resolve flags > env vars >
cwd defaults at call time. `out`/`err`/`in_` default to the current
`sys.stdout`/`sys.stderr`/`sys.stdin`, looked up at call time.

Failures raise `todo.TodoError` (`.msg` is the full `'Error: ...'`
text) instead of calling `sys.exit(1)`; the CLI boundaries
(`todo.main()`, `md2todo.main()`) catch it, print `.msg` to stderr, and
exit 1. In-process callers pass their own streams and catch the
exception, so no process-global stream swapping is needed.

## Importing a GFM task list (`md2todo.py`)

`md2todo.py` converts a GitHub-Flavored Markdown checklist into Issues
(ADR-0006). It is a **separate tool**, not a subcommand: import is a
one-shot conversion, and nothing in `todo.py` imports. One file per run.

```text
md2todo.py path/to/notes.md              # import
md2todo.py path/to/notes.md --dry-run    # print the plan, write nothing
md2todo.py notes.md -p B --project backend --context bug
```

The positional argument (the markdown input file) is named `input`
(ADR-0017): it was renamed from `file` so `--file` can point at the
todo index unambiguously. Scripts that referenced `--file`-style flags
of the old parser are unaffected; the positional was always given as a
bare path.

**v1 imports top-level items only.** Nested items are not Issues: they
are stored verbatim (original lines, indentation intact) in the parent's
`.issues/<hash>/issue.md`, so nesting still has a permanent home.
`--flatten` (every checkbox item
at any depth becomes an Issue, child titles prefixed with the ancestor
path) is reserved by name and **fails loudly** with "not implemented
yet".

What counts as a Checklist Item: a list marker (`-`, `*`, `+`, or
ordered `N.` / `N)`) plus `[ ]`, `[x]`, or `[X]`. Checklist-looking lines
inside a fenced code block (``` or `~~~`) are Content, not items. An
indented item with no parent above it is treated as top-level
(indentation is a hint, not a requirement).

Content attribution:

| Content                             | Where it goes                            |
| ----------------------------------- | ---------------------------------------- |
| Before the first item               | first item's `issue.md`                  |
| Between item A's subtree and item B | B's `issue.md` (preceding content)       |
| Inside an item's subtree            | that item's `issue.md` (nested block)    |
| After the last item's subtree       | last item's `issue.md`, under `## Notes` |

An item's subtree includes its **continuation lines**: any non-checkbox
line indented deeper than the item itself (typically a `-> Done (date):
...` note) belongs to that item's `issue.md`, never to the next item.
Only prose at the same (or shallower) indent as the items becomes the
next item's preceding content. (ADR-0006 amendment, 2026-11-08.)

Leading/trailing blank lines of a region are trimmed; internal blank
lines stay verbatim. The imported `issue.md` opens with the item's
**original source block** - the `- [x]` checkbox line itself plus its
subtree, exactly as authored (indentation intact, title/bullet
duplicated on purpose, ADR-0006 amendment 2026-11-08b) - followed by
preceding content, then trailing notes under `## Notes`. `issue.md` is
created **only** when there is content (a subtree, preceding content,
trailing notes, or an overlong title); a bare item with nothing under
it is its Index / Archive line alone.

State mapping: `[x]` / `[X]` imports **closed** (appended to `done.txt`
as `x <today> <line> hash:<h>`, same as `close`), unless the item has
**any unchecked descendant** - then it imports **open** and its
`issue.md` records `originally: - [x]` right after the title header. An
item with open children is not done.

Titles are imported verbatim: no `+project` / `@context` / `~duration` /
`#type` / date extraction (a `@mention` in a markdown file is a
mention). Use the global `-p` / `--project` / `--context` flags to tag
**every** imported issue the same way `add` does.

Titles over 200 characters are truncated in the Index line to 200 chars
at a word boundary with `...` (three ASCII dots) appended, and the hash
is minted from the **truncated** title. Consequence: a title-substring
identifier can only match the truncated text; `hash:<hex>` always
resolves. The full title is preserved in `issue.md` (after the verbatim
block).

  * Index lines append in file order (ADR-0004) and look exactly like
    `add`'s: `[priority?] [today] [title] hash:<h>`.
  * **Deterministic hashes** (ADR-0006 amendment 2026-11-08c): the hash
    is `sha256(<truncated title>)` - title only, no timestamp - so
    re-importing after a cleanup (`git checkout`) reproduces identical
    hashes. Consequence: importing a title that is already in the tracker
    fails loudly ("already in the tracker as hash:<hex>") instead of
    silently minting a different hash; remove the old issue or rename the
    item. Duplicates within one file get a deterministic `#N` retry
    suffix. `todo.py add` / `hash` / close remain timestamp-based.
  * No dedup against existing Issues (same as `add`).
  * `--dry-run` prints one line per issue (`would create (open) line N:`
    / `would create (closed) -> done.txt:`) plus the `issue.md` paths it
    would write.
  * Failures are loud (exit 1): missing file, zero checklist items, plain
    `--flatten`.
  * An empty checkbox (`- [ ]` with no text) is skipped with a warning;
    its children, if any, are **promoted** to top-level Issues.

## Web UI

A read-only web UI for the tracker lives in `todo_webui.py`:

```bash
python3 todo_webui.py            # defaults to 127.0.0.1:8000
python3 todo_webui.py --port 8001
```

Routes: `/` (open issues, plus done.txt under a collapsed section),
`/show/<hash>` (issue page, supports hash prefixes), `/show?line=<n>`,
`/show/<hash>/attachments/<name>`, `/static/<name>`.

### Embedding in another WSGI app

`todo_webui.make_app(store=..., todo_module=..., assets=...)`
returns a WSGI callable to mount inside a host server:

  * `store`: `None` (resolve `TODO_TRACKER_DIR`/`TODO_FILE` then cwd
    defaults at `make_app()` time), a `todo.Store` object (used as given),
    a directory path, or `{'dir': ..., 'file': ...}`. Fixed for the app's
    lifetime; there are no module globals to pin or restore (ADR-0021).
  * `todo_module`: the `todo` module object to read through (default: the
    imported module).
  * `assets`: `'full'` (default: markdown-it + highlight.js + `webui.js`)
    or `'bootstrap'` (`webui.js` only, for hosts that do not serve the
    vendored libraries; sorting/copy still work, markdown/highlight no-op).

There is no `lock` parameter: the store globals it guarded are gone.
Resolver errors are caught as `todo.TodoError` and returned as 404; the
app never swaps `sys.stdout`/`sys.stderr` (ADR-0022).

Page links and asset URLs are built from `SCRIPT_NAME`, so mounting at a
prefix (e.g. `/tracker/`) works. The module-level `application` and
`main()` keep the standalone behavior (links at `/`, full asset set).

### Sorting and copy buttons

The `/` tables (open issues + the collapsed closed issues) have four
columns: Line, Priority, Date, Issue. Priority, Date and Line headers
are clickable (ADR-0020): click cycles ascending -> descending -> Index
order reset; the active header shows `^` / `v` and `aria-sort`. Sorting
is client-side JS (no HTTP after load); reload resets to Index order;
no-JS users see Index order with empty Priority/Date cells. Rows keep
their true Index line number (ADR-0004). Missing-key rows stay last
even when reversed; ties keep Index order.

The closed-table date key is the completion date (`x <date>` prefix
included), so it differs from `list --closed --sort date`, which sorts
by the issue date. Priority cells show the raw token `(A)` (a stripped
`A` display is a filed TODO).

Copy buttons are always visible on all devices, including table rows
(ADR-0011 amended by ADR-0020; hover-reveal removed for touch).

### Syntax highlighting

The web UI renders markdown client-side (vendored markdown-it, ADR-0008)
and highlights code fences (vendored highlight.js, ADR-0009) plus
todo.txt/done.txt tokens (custom highlight.js grammar, ADR-0010):
priority `(A)/(B)/(C)` traffic-light, completion dates, `hash:` tokens
(distinct color), `key:value` pairs, `+project`, `@context`, bare URLs,
and the done.txt `x` completion mark.

### Customizing the colors

All token colors are plain CSS in `PAGE_STYLE` in `todo_webui.py` (the
`PAGE_STYLE` string near the top of the file, after the route regexes).
Edit the colors there:

```python
PAGE_STYLE = (
    ...
    '.hljs-todo-pri-a { color: #d73a49; font-weight: bold; }'  # priority (A)
    '.hljs-todo-pri-b { color: #e36209; font-weight: bold; }'  # priority (B)
    '.hljs-todo-pri-c { color: #b08800; font-weight: bold; }'  # priority (C)
    '.hljs-todo-hash { color: #6f42c1; font-weight: bold; }'   # hash: token
    '.hljs-todo-keyval { color: #22863a; }'                    # key:value
    '.hljs-todo-project { color: #005cc5; }'                   # +project
    '.hljs-todo-context { color: #d73a49; }'                   # @context
    '.hljs-todo-date { color: #57606a; font-style: italic; }'  # dates
    '.hljs-todo-url { color: #032f62; text-decoration: underline; }'
    '.hljs-todo-x { color: #6a737d; font-weight: bold; }'      # done.txt x
    ...
)
```

The grammar's class names are defined in `webui.js` (bare names like
`todo-hash`; highlight.js prepends its own `hljs-` prefix at runtime).
Changing a color is a one-line edit in `PAGE_STYLE`; no vendor asset or
JS changes needed. An optional user CSS file to override the built-in
style is deferred (tracker issue hash:919d1a63).

## File Layout

### Where to record what

| Record                               | Question it answers                                                     | Lifetime                                      |
| ------------------------------------ | ----------------------------------------------------------------------- | --------------------------------------------- |
| ADR (`docs/adr/NNNN-*.md`)           | What did we **decide** and why - for the whole repo, hard to reverse    | Permanent, repo-wide                          |
| issue.md `Progress (<date>):`        | What did we **do** and find - for this one issue                        | Issue-scoped; closed with the issue           |
| issue.md `Recommendations (<date>):` | What did we **suggest** - for this one issue, not yet decided           | Issue-scoped; may become an ADR or a decision |
| issue.md `Closed (<date>):`          | Why the issue was **closed** (fixed / not-a-bug / deferred / duplicate) | Issue-scoped; closed with the issue           |

The relationship: an issue.md `Recommendations` note is a **candidate
ADR** - if a recommendation gets adopted repo-wide, it should be
promoted to `docs/adr/NNNN-*.md` with the issue hash referenced; the
issue.md note stays as the audit trail. Progress notes are the audit
trail, not decision records. Glossary/terms go to `CONTEXT.md` (see
AGENTS.md "Design records").

```text
/
+-- todo.txt                # Active issues index
+-- done.txt                # Archived/completed issues
+-- todo.py                 # Core CLI script
+-- md2todo.py              # GFM task list importer (ADR-0006)
+-- todo_webui.py           # Read-only web UI (ADR-0007)
+-- webui.js                # Client-side markdown + highlight bootstrap
+-- test_todo.py            # Standard library test suite
+-- test_webui.py           # Web UI test suite
+-- test_helpers.py         # Shared test base: tempdir todo.Store
+-- test_env_isolation.py   # Sentinel: suite must not write to env store
+-- tools/vendor/           # Vendored markdown-it + highlight.js
+-- .issues/                # Created lazily, per issue with details
    +-- a1b2c3d4/           # Unique issue hash directory
        +-- issue.md        # Extended description
        +-- comments/       # 20261106_2130.md
        +-- attachments/    # Binary assets, logs, screenshots
