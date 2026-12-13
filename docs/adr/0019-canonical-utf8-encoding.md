# Canonical UTF-8 Encoding

Every text file the tracker reads or writes is UTF-8, pinned explicitly
with `io.open(encoding='utf-8', newline='')`. The locale encoding is
never trusted. One invalid-UTF-8 byte in `todo.txt` must never again
poison the tracker: on Windows (cp1252 locale) an em-dash in an `add`
title was written as the single byte `0x97` by the bare-`open()` path,
and the NEXT add (any title) crashed decoding the Index as strict
UTF-8 inside `_all_hash_tokens`. A non-cp1252 character (e.g. U+2603)
crashed the whole-file text rewrite mid-write, truncating `todo.txt`
to 0 bytes. Prior partial fix hash:5a2198a8 (md2todo only) missed the
`todo.py` paths.

## Decision

- **Canonical UTF-8 everywhere** for Index, Archive, `issue.md`,
  comments, and the md2todo source file. `newline=''` keeps CRLF/LF
  bytes verbatim (a CRLF worktree stays CRLF); text-mode translation
  is suppressed in both directions.
- **Whole-file rewrites encode BEFORE opening the file**
  (`_write_text_bytes`), so an encoding failure leaves the previous
  file byte-identical instead of truncating it. Archive appends go
  through bytes mode for the same reason.
- **Strict reads by default**: an invalid-UTF-8 Index/Archive fails
  with the file name, byte offset, line/column, offending byte, and
  the codec reason - never a raw traceback, never a silent fallback,
  and the file is left untouched.
- **Opt-in tolerant mode** (`TODO_TOLERANT_UTF8=1`): undecodable bytes
  decode as literal `\xNN` escapes (backslash, x, two hex digits) and
  encode back to the identical bytes on write. A legacy cp1252 file
  keeps working byte-identically; the escapes stay visible in output
  and hashes. Off by default; the strict error names it.
- **Display-only reads** (`show` descriptions/comments, web UI) are
  always lossless: valid UTF-8 passes through, undecodable bytes show
  as `\xNN` escapes (web UI: U+FFFD replace). Display text never feeds
  a write-back path, so no encoding mixing. Comments stay
  byte-faithful by design (stdin bodies may be arbitrary bytes).
- **stdout/stderr are UTF-8 + backslashreplace** (py3
  `TextIOWrapper.reconfigure` at import; py2 via a UTF-8 writer at the
  print sites), so genuine non-locale characters print as `\uXXXX`
  escapes instead of crashing a cp1252 console or pipe. Test StringIO
  buffers (no `reconfigure`) are detected and left untouched.

## Considered Options

- **Status quo (bare `open()`, locale encoding)**: rejected. It mixes
  encodings per file on Windows (Index/issue.md cp1252, comments and
  md2todo issue.md UTF-8) and poisons the Index for the strict
  readers.
- **Tolerant reads always on (surrogateescape-style)**: rejected.
  Silent fallback mixes encodings invisibly: titles display and hash
  inconsistently per locale, and a rewrite can silently change bytes.
  Opt-in only, with visible `\xNN` escapes.
- **`errors='replace'` on Index reads**: rejected. Lossy and silent;
  a rewrite would destroy the original bytes.
- **`PYTHONUTF8=1` / utf-8 mode as the fix**: rejected. It is an
  interpreter flag the user must remember; the tracker owns its file
  formats and pins them itself.

## Python 2 notes (verified 2026-12-13)

- py2 has neither `surrogateescape` nor `backslashreplace` decode
  handlers, and string indexing returns 1-char `str`, not `int`.
  `_tolerant_decode` therefore escapes bad bytes manually from
  `UnicodeDecodeError.start`, and `_byte_at` centralizes the
  indexing difference. `codecs.getwriter('utf-8')` works for py2
  stream printing (stream shape asserted at runtime).
- py2 argv on Windows arrives as cp1252/mbcs BYTES (`sys.argv`):
  an em-dash + snowman argv from a UTF-8 shell arrives mangled
  (`arg\x97?\xe9`, '?' already lost by the OS conversion).
  `_to_text` coerces argv bytes to unicode (UTF-8, then filesystem
  encoding, then the `\xNN` escape map) so no argv value can crash
  minting or formatting. Characters the OS already turned into '?'
  are unrecoverable by any program; use py3 or pipes/stdin there.
- Pre-existing py2 webui test failures (2, static-asset paths) are
  unrelated and unchanged by this ADR.

## Consequences

- `todo.txt`/`done.txt` written before this change may be cp1252.
  Strict mode fails loudly on them (file untouched); tolerant mode
  (`TODO_TOLERANT_UTF8=1`) reads and rewrites them byte-identically
  with `\xNN` escapes visible. Fix the bytes (transcode to UTF-8)
  to return to strict mode.
- A literal `\xNN` sequence in a title is ambiguous under tolerant
  mode (it unescapes on write). Acceptable: tolerant mode is opt-in
  repair mode for legacy files, and strict mode (the default) never
  unescapes.
- Test suites: py3 177 OK (1 skipped), py2 `test_todo.py` 139 OK;
  py2 `test_webui.py` keeps its 2 pre-existing failures.

References: the cp1252 poisoning report (em-dash in description/title
broke the tracker, byte 0x97 at offset 798, 2026-12-13), hash:5a2198a8
(md2todo-only partial fix), ADR-0006 (import reads/writes UTF-8),
ADR-0003 (byte-identical rewrites for `hash`).
