#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Local Issue & Bug Tracker (Python 2 & 3 Compatible, Stdlib Only)
"""
from __future__ import print_function, unicode_literals

import io
import os
import re
import sys
import hashlib
import datetime
import argparse
import subprocess
import glob
import io

IS_PY3 = sys.version_info >= (3,)

# ---------------------------------------------------------------------------
# Text encoding (canonical UTF-8, ADR-0019)
#
# Every text file the tracker reads or writes is UTF-8, pinned explicitly
# with io.open(encoding='utf-8', newline=''). The locale encoding is
# never trusted: on Windows py2/py3 default to cp1252, which wrote
# single-byte cp1252 titles into todo.txt that the strict UTF-8 hash
# scan then crashed on (and could truncate the Index mid-rewrite).
# newline='' keeps CRLF/LF bytes verbatim (CRLF worktrees stay CRLF);
# text-mode translation is suppressed in both directions.
#
# stdout/stderr are reconfigured to UTF-8 + backslashreplace (py3
# TextIOWrapper.reconfigure) so genuine non-locale characters print as
# \uXXXX escapes instead of crashing a cp1252 console/pipe. py2 has no
# reconfigure; _print_encoded wraps the streams with a UTF-8 writer.
# Tests swap sys.stdout/stderr with StringIO buffers (no reconfigure,
# no encoding attr): those are detected and left untouched.
#
# Reads are strict UTF-8 by default. TODO_TOLERANT_UTF8=1 opts into a
# tolerant read: undecodable bytes become literal \xNN escapes in the
# text (see _tolerant_decode), so a legacy cp1252 file keeps working
# byte-identically instead of crashing. Tolerant is opt-in only:
# silently mixing encodings would corrupt titles and hashes.
# ---------------------------------------------------------------------------

ENCODING = 'utf-8'
TOLERANT_ENV = 'TODO_TOLERANT_UTF8'

def _tolerant():
    return bool(os.environ.get(TOLERANT_ENV))

# Tolerant-mode escape: an undecodable byte becomes the 4 ASCII chars
# \xNN (backslash, x, two hex digits). _ESCAPES renders one byte.
_ESCAPES = ['\\x%02x' % i for i in range(256)]

def _byte_at(data, index):
    """Integer value of data[index] on py2 and py3.

    py3 bytes[i] is an int; py2 str[i] is a 1-char str. ord() works on
    the latter only, so branch on the interpreter instead of assuming.
    """
    if IS_PY3:
        return data[index]
    return ord(data[index])

def _tolerant_decode(data):
    """Decode UTF-8 bytes, escaping each undecodable byte as \\xNN.

    Used only by the opt-in tolerant reader. Valid UTF-8 passes through
    unchanged; invalid bytes (a legacy cp1252 em-dash is byte 0x97 ->
    the literal text \\x97) are preserved visibly and round-trip back to
    the identical bytes via _tolerant_encode. Deterministic and safe on
    py2, where neither surrogateescape nor backslashreplace decode
    handlers exist (verified 2026-12-12). The escape text is plain
    ASCII, so it displays and hashes identically on every locale.
    """
    try:
        return data.decode(ENCODING)
    except UnicodeDecodeError:
        pass
    # Byte-wise fallback: decode maximal valid runs, escape bad bytes.
    # e.start/e.end/reason exist on py2 and py3 UnicodeDecodeError.
    out = []
    rest = data
    while rest:
        try:
            out.append(rest.decode(ENCODING))
            break
        except UnicodeDecodeError as e:
            if e.start:
                out.append(rest[:e.start].decode(ENCODING))
            out.append(_ESCAPES[_byte_at(rest, e.start)])
            rest = rest[e.start + 1:]
    return ''.join(out)

def _tolerant_encode(text):
    """Inverse of _tolerant_decode: \\xNN escapes become single bytes.

    Exact inverse, by construction: encode the text to UTF-8 first,
    then unescape every literal \\xNN sequence in the BYTES back to the
    single byte it came from. (Escaping happened on decode, before any
    encode, so the escape text is plain ASCII in the encoded bytes.)
    Byte-identical round-trip: decode(encode(x)) == x for every x that
    came from _tolerant_decode, and plain UTF-8 text without \\xNN
    sequences is unchanged.
    """
    data = text.encode(ENCODING)
    if b'\\x' not in data:
        return data
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        if data[i:i + 1] == b'\\' and i + 3 < n and data[i + 1:i + 2] == b'x':
            try:
                out.append(int(data[i + 2:i + 4], 16))
                i += 4
                continue
            except ValueError:
                pass
        out.append(data[i])
        i += 1
    return bytes(out)

def _read_bytes(path):
    with open(path, 'rb') as f:
        return f.read()

def _decode_error_context(path, data, exc):
    """Actionable message for a strict-UTF8 decode failure.

    Names the file, the byte offset (line/column derived from it), the
    offending byte and the codec reason, plus how to recover: fix the
    bytes, or re-run with TODO_TOLERANT_UTF8=1 (\\xNN escapes preserve
    undecodable bytes losslessly). exc.start/e.reason work py2+py3.
    """
    start = exc.start
    before = data[:start]
    line_no = before.count(b'\n') + 1
    nl = before.rfind(b'\n')
    col = (start - nl) if nl >= 0 else start + 1
    bad = ''
    if 0 <= start < len(data):
        # _byte_at: py2 bytes[i] is a 1-char str, py3 an int.
        bad = ' 0x%02x' % _byte_at(data, start)
    return ("{} is not valid UTF-8: byte{} at offset {} (line {}, column {}): "
            "{}; fix the byte(s) or re-run with {}=1 to read undecodable "
            "bytes as \\xNN escapes"
            .format(path, bad, start, line_no, col, exc.reason, TOLERANT_ENV))

def _open_read_text(path):
    """Open a text file for reading as UTF-8 (newline='' verbatim).

    Strict by default: an invalid-UTF8 file raises UnicodeDecodeError on
    READ (not on open), so callers must read the content inside the
    with-block and let read_stdin-style helpers wrap the error. For
    tolerant mode the whole file is read as bytes and decoded by
    _tolerant_decode, then served from a StringIO: byte-identical
    round-trip on rewrite, no error handler involved.
    """
    if _tolerant():
        raw = _read_bytes(path)
        return io.StringIO(_tolerant_decode(raw))
    return io.open(path, 'r', encoding=ENCODING, newline='')

def _open_write_text(path):
    """Open a text file for writing as UTF-8, newline='' verbatim.

    In tolerant mode, text containing \\xNN escapes must be written as
    those bytes: the returned handle is a small shim (see
    _TolerantWriter) so callers keep using .write(str). Strict mode is
    plain io.open utf-8: a non-encodable char raises UnicodeEncodeError
    BEFORE any bytes are flushed by the buffered writer where possible;
    callers that rewrite the whole Index (append/close) encode the full
    new content to bytes first (see _write_text_bytes) so a failure
    cannot truncate the file.
    """
    if _tolerant():
        return _TolerantWriter(path)
    return io.open(path, 'w', encoding=ENCODING, newline='')

class _TolerantWriter(object):
    """Write str with \\xNN escapes decoded back to raw bytes.

    Binary handle under the hood (py2/py3 bytes), utf-8 encoded chunks
    with _tolerant_encode between them. Context-manager protocol so the
    with-statement usage matches io.open exactly.
    """

    def __init__(self, path):
        self._raw = open(path, 'wb')

    def write(self, text):
        if isinstance(text, type(u'')):
            data = _tolerant_encode(text)
        else:
            data = text
        return self._raw.write(data)

    def close(self):
        return self._raw.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False

def _write_text_bytes(path, text):
    """Write text as UTF-8 bytes in one shot (encode BEFORE opening).

    The encode happens before the file is touched, so an encoding
    failure leaves the previous file byte-identical instead of
    truncating it mid-rewrite (the snowman crash, 2026-12-13 notes).
    """
    data = _tolerant_encode(text) if _tolerant() else text.encode(ENCODING)
    with open(path, 'wb') as f:
        f.write(data)

def _read_text_strict(path):
    """Read a whole file as UTF-8 text; strict errors become _fail()."""
    raw = _read_bytes(path)
    if _tolerant():
        return _tolerant_decode(raw)
    try:
        return raw.decode(ENCODING)
    except UnicodeDecodeError as e:
        _fail(_decode_error_context(path, raw, e))

def _read_text_display(path):
    """Read a display-only text file losslessly (show / web UI).

    issue.md and comment files are READ for display only here, and
    comments are byte-faithful by design (stdin dash-marker bodies may
    hold arbitrary bytes). Decode via _tolerant_decode ALWAYS: valid
    UTF-8 passes through unchanged, undecodable bytes show as literal
    \\xNN escapes instead of crashing or blanking the page. Display
    only: this never feeds a write-back path, so no encoding mixing.
    The Index/Archive paths stay strict (see _read_text_strict).
    """
    return _tolerant_decode(_read_bytes(path))

def _read_text_lines(path):
    """Read a file as a list of lines, EOLs KEPT (newline='' semantics).

    Torn only on '\\n' (never on '\\r' alone), matching _read_raw_lines:
    a CRLF file yields [..., '...\\r\\n'] and rewrites byte-identically.
    Strict decode failures fail via _fail with file/offset context
    unless tolerant mode is on.
    """
    text = _read_text_strict(path)
    if not text:
        return []
    parts = text.split('\n')
    lines = ["{}\n".format(p) for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines

def _write_lines_bytes(path, lines):
    _write_text_bytes(path, ''.join(lines))

# stdout/stderr must never crash on a genuine character the console
# cannot encode. py3: reconfigure to UTF-8 + backslashreplace (escapes
# print as \uXXXX, the bytes are valid UTF-8 for pipes/files). py2: wrap
# with codecs.getwriter('utf-8') at the print sites. Test StringIO
# buffers have no reconfigure and are left alone (asserted, not assumed).
def _ensure_stream_utf8(stream):
    if IS_PY3 and hasattr(stream, 'reconfigure'):
        try:
            stream.reconfigure(encoding=ENCODING, errors='backslashreplace')
        except (ValueError, AttributeError):
            pass

def _print_encoded(msg, stream=None):
    """Print one line, tolerant of non-locale characters on py2.

    py3: plain print to `stream` (default sys.stdout, looked up at call
    time so test swaps are honored; real streams were reconfigured to
    UTF-8 + backslashreplace at import, StringIO buffers accept str).
    py2: the default streams encode cp1252 and crash on e.g. \\u2603;
    route through a UTF-8 writer bound to the CURRENT stream each call
    (test writer-buffers accept the UTF-8 bytes and decode on read).
    Asserts the stream shape instead of assuming it.
    """
    if stream is None:
        stream = sys.stdout
    if IS_PY3:
        print(msg, file=stream)
        return
    assert hasattr(stream, 'write'), (
        "expected py2 stream with .write, got {}".format(type(stream)))
    import codecs
    codecs.getwriter(ENCODING)(stream).write(msg + "\n")

# Reconfigure the real console/pipe streams NOW (import time, before any
# command runs): CP1252 stdout with strict errors crashes printing a
# genuine non-cp1252 character; UTF-8 + backslashreplace escapes such
# characters as \uXXXX instead. stderr was already backslashreplace on
# py3/Windows; pinning both keeps them consistent. Test StringIO
# buffers have no reconfigure and are detected/skipped inside
# _ensure_stream_utf8; library importers who swap streams later keep
# working because _print_encoded looks sys.stdout/stderr up per call.
_ensure_stream_utf8(sys.stdout)
_ensure_stream_utf8(sys.stderr)

def read_stdin_bytes(stream=None):
    # Byte-faithful stdin read (comment dash-marker plan; same idiom as
    # ptcipher.py): py3 exposes raw bytes via sys.stdin.buffer; py2's
    # sys.stdin is a file object whose read() already returns raw bytes.
    # `stream` defaults to sys.stdin at call time (ADR-0022: in-process
    # callers pass their own stdin instead of swapping the process one).
    # Asserted, not assumed - fails loudly if neither shape appears.
    if stream is None:
        stream = sys.stdin
    if IS_PY3:
        assert hasattr(stream, 'buffer'), (
            "expected py3 stdin with .buffer, got {}".format(type(stream)))
        return stream.buffer.read()
    assert hasattr(stream, 'read'), (
        "expected py2 file-like stdin, got {}".format(type(stream)))
    return stream.read()

DASH_MARKER = '-'

# Store location (ADR-0017, ADR-0021): the store is a bundle - todo.txt +
# done.txt + .issues/ all live in ONE directory. There are NO mutable
# module globals: callers resolve an immutable Store via resolve_store()
# and pass it to cmd_*(args, store). store=None resolves flags > env vars
# (TODO_TRACKER_DIR / TODO_FILE) > cwd-relative defaults at call time.
DEFAULT_TODO_FILE = 'todo.txt'
DEFAULT_DONE_FILE = 'done.txt'
DEFAULT_ISSUES_DIR = '.issues'

if IS_PY3:
    _STORE_STRING_TYPES = (str,)
else:
    _STORE_STRING_TYPES = (basestring,)  # noqa: F821


class Store(object):
    """Resolved store bundle (ADR-0021): three read-only paths.

    Immutable by design: the old mutable module globals allowed one
    in-process caller to redirect every other caller's writes. Build a
    new Store (or call resolve_store) instead of mutating one.
    """
    __slots__ = ('_todo_path', '_done_path', '_issues_dir')

    def __init__(self, todo_path, done_path, issues_dir):
        for name, value in (('todo_path', todo_path),
                            ('done_path', done_path),
                            ('issues_dir', issues_dir)):
            assert isinstance(value, _STORE_STRING_TYPES), (
                'Store {} must be text, got {!r} (type {})'.format(
                    name, value, type(value).__name__))
            assert value, 'Store {} must be non-empty'.format(name)
        object.__setattr__(self, '_todo_path', todo_path)
        object.__setattr__(self, '_done_path', done_path)
        object.__setattr__(self, '_issues_dir', issues_dir)

    def __setattr__(self, name, value):
        raise AttributeError(
            'Store is immutable; build a new Store (attempted to set {!r})'.format(name))

    @property
    def todo_path(self):
        return self._todo_path

    @property
    def done_path(self):
        return self._done_path

    @property
    def issues_dir(self):
        return self._issues_dir

    def __eq__(self, other):
        if not isinstance(other, Store):
            return NotImplemented
        return ((self._todo_path, self._done_path, self._issues_dir) ==
                (other._todo_path, other._done_path, other._issues_dir))

    def __ne__(self, other):
        eq = self.__eq__(other)
        if eq is NotImplemented:
            return NotImplemented
        return not eq

    def __hash__(self):
        return hash((self._todo_path, self._done_path, self._issues_dir))

    def __repr__(self):
        return 'Store({!r}, {!r}, {!r})'.format(
            self._todo_path, self._done_path, self._issues_dir)


def resolve_store(dir_value=None, file_value=None):
    """Resolve the store bundle (ADR-0017) into an immutable Store.

    Precedence: CLI flags (dir_value / file_value) > env vars
    (TODO_TRACKER_DIR / TODO_FILE) > defaults. A --file FULL PATH implies
    its parent directory for the whole bundle (done.txt and .issues/ move
    there); a bare file name only changes the todo index name. --dir
    relocates the bundle directory with file names fixed. Relative paths
    resolve against cwd at call time. No directory is created here;
    ensure_environment() auto-creates them (mkdir -p semantics).
    """
    dir_val = dir_value if dir_value is not None else os.environ.get('TODO_TRACKER_DIR')
    file_val = file_value if file_value is not None else os.environ.get('TODO_FILE')

    todo_name = DEFAULT_TODO_FILE
    if file_val is not None:
        parent = os.path.dirname(file_val)
        if parent:
            # Full path implies its own parent dir for the whole bundle;
            # --file wins over --dir in that case (ADR-0017).
            dir_val = parent
        todo_name = os.path.basename(file_val)
    if dir_val is not None:
        # Explicit dir (or --file parent): absolutize once so the store
        # location is stable regardless of later cwd changes.
        dir_val = os.path.abspath(dir_val)
    else:
        # No explicit dir: keep the paths RELATIVE (cwd-relative) so they
        # follow the process cwd, as they always have.
        return Store(todo_name, DEFAULT_DONE_FILE, DEFAULT_ISSUES_DIR)
    return Store(os.path.join(dir_val, todo_name),
                 os.path.join(dir_val, DEFAULT_DONE_FILE),
                 os.path.join(dir_val, DEFAULT_ISSUES_DIR))


def _get_store(store):
    """Return an explicit Store, or resolve one from env/cwd when None."""
    if store is None:
        return resolve_store()
    assert isinstance(store, Store), (
        'store must be a todo.Store or None, got {!r} (type {})'.format(
            store, type(store).__name__))
    return store

HEX_RE = re.compile(r'^[0-9a-fA-F]+$')

# UTC source compatible with py2 (no datetime.timezone) and py3.12+
# (datetime.utcnow() deprecated).
try:
    _UTC = datetime.timezone.utc
except AttributeError:
    _UTC = None

def _utcnow():
    if _UTC is not None:
        return datetime.datetime.now(_UTC)
    return datetime.datetime.utcnow()
DIGITS_RE = re.compile(r'^[0-9]+$')
HASH_IN_LINE_RE = re.compile(r'hash:([0-9a-fA-F]+)')
# Own-hash rule (hash:329864d6, ADR-0002 amendment; hash:0909170c,
# hash:57b9272a): a line's own hash is the LAST candidate token, where
# a candidate is a `hash:<hex>` word optionally wrapped in punctuation
# (`(hash:...)`, `hash:...,` etc.). A `hash:` literal embedded in
# another token (dupe:hash:<hex>) or non-hex prose (hash:<hex>,
# hash:XYZ) is not a candidate.
HASH_TOKEN_WORD_RE = re.compile(
    r'''^[(\[{"'`]*hash:([0-9a-fA-F]+)[,.;:!?)\]}'"`]*$''')
PRIORITY_RE = re.compile(r'^\([A-Z]\)$')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

# ADR-0005 priority filter grammar: 'C', 'A-C', 'C+', 'C-'. Parsed, never
# substring-matched: an unparsable spec must fail loudly, because an empty
# result reads as "no matching issues".
PRIORITY_LETTER_RE = re.compile(r'^[A-Z]$')
PRIORITY_RANGE_RE = re.compile(r'^([A-Z])-([A-Z])$')
PRIORITY_BOUND_RE = re.compile(r'^([A-Z])([+-])$')
PRIORITY_FILTER_SHAPES = "C, A-C, C+, C- (A is highest)"

def ensure_environment(store=None):
    # ADR-0017: the store dir may not exist yet (e.g. --dir ~/notes/empty);
    # auto-create it (mkdir -p semantics) - a missing dir is a valid empty
    # tracker. os.makedirs creates parents too.
    store = _get_store(store)
    if not os.path.exists(store.issues_dir):
        os.makedirs(store.issues_dir)
    for filepath in [store.todo_path, store.done_path]:
        if not os.path.exists(filepath):
            # Empty text written, encoding irrelevant; bytes
            # mode keeps this py2/py3 identical.
            with open(filepath, 'wb') as f:
                pass

def _to_text(value):
    """Coerce an argv/env string to unicode text (py2 argv fix, ADR-0019).

    py3 argv is already str. py2 on Windows delivers sys.argv as
    cp1252/mbcs BYTES (from the wide-char command line): a UTF-8 argv
    from a UTF-8 shell arrives mangled ('arg\\x97?\\xe9' for em-dash +
    snowman + e-acute, verified) and '?' chars are already lost, so
    decoding blindly as UTF-8 would crash. Order: try UTF-8 (a UTF-8
    shell under py2), else the filesystem encoding (cp1252 on Windows:
    the bytes survive as their cp1252 glyphs), else the same \\xNN
    escape map as tolerant reads, so NO argv value can crash us here.
    Programmatic callers (tests) pass unicode already: returned as-is.
    """
    if isinstance(value, type(u'')):
        return value
    assert isinstance(value, bytes), (
        "expected str/bytes text, got {} (type {})".format(value, type(value).__name__))
    try:
        return value.decode(ENCODING)
    except UnicodeDecodeError:
        pass
    fs_enc = sys.getfilesystemencoding() or ENCODING
    if fs_enc.lower().replace('-', '') not in ('utf8',):
        try:
            return value.decode(fs_enc)
        except (UnicodeDecodeError, LookupError):
            pass
    return _tolerant_decode(value)

def generate_hash(title):
    title = _to_text(title)
    hasher = hashlib.sha256()
    timestamp = datetime.datetime.now().isoformat().encode('utf-8')
    hasher.update(title.encode('utf-8') + timestamp)
    return hasher.hexdigest()[:8]

MINT_ATTEMPTS = 10

def mint_hash_unique(title, taken):
    """Mint a hash not in 'taken' (iterable of short hashes).

    ADR-0003: every minting path ('add', 'hash', close-time) retries
    until the hash is unique across todo.txt and done.txt.
    """
    for _attempt in range(MINT_ATTEMPTS):
        candidate = generate_hash(title)
        if candidate not in taken:
            return candidate
    _fail("could not mint a unique hash for {!r} after {} attempts".format(title, MINT_ATTEMPTS))

class TodoError(Exception):
    """A user-facing command failure (ADR-0022, ADR-0024).

    Carries the complete stderr line(s), already prefixed (e.g. 'Error: ').
    cmd_* raise it instead of printing to stderr and calling sys.exit(1):
    in-process callers catch it; main() prints .msg to stderr and exits
    with .exit_code (default 1), which keeps the CLI output byte-identical.
    `check` raises with exit_code=2 for its own errors (ADR-0024).
    """
    def __init__(self, msg, exit_code=1):
        Exception.__init__(self, msg)
        self.msg = msg
        self.exit_code = exit_code

def _fail(msg):
    raise TodoError("Error: {}".format(msg))

def _fail_exit2(msg):
    # check's own errors (ADR-0024): exit 2, distinct from findings (1).
    raise TodoError("Error: {}".format(msg), exit_code=2)

def _trace(args, msg, err=None):
    # Trace-level output for major steps; only under --verbose.
    # Fails fast (AttributeError) if args lacks the verbose attribute.
    if args.verbose:
        _print_encoded("trace: {}".format(msg),
                       stream=sys.stderr if err is None else err)

def _resolve_streams(out, err):
    """Resolve None out/err to sys.stdout/sys.stderr at CALL time.

    ADR-0022: cmd_* take optional streams instead of relying on the
    process-global sys.* objects; None means 'the current sys stream'
    (resolved here, not at definition time, so swaps still work).
    """
    return (sys.stdout if out is None else out,
            sys.stderr if err is None else err)

# ---------------------------------------------------------------------------
# Identifier resolution (shared by show / comment / close / edit)
#
# Dispatch order:
#   1. 'hash:<hex>'  explicit form, prefix allowed (glob in .issues/)
#   2. all-digits    -> 1-based line number in todo.txt (active list),
#                       matching exactly what `list` prints (blank lines
#                       included in numbering). No fall-through.
#   3. hex-like      (^[0-9a-fA-F]+$) -> hash prefix first, then title.
#                       When hash wins over a title match, a note is
#                       printed ALWAYS (not only under --verbose).
#   4. otherwise     -> case-insensitive substring match against active
#                       todo.txt titles.
#
# Returns one full hash. Any failure or ambiguity exits(1) with stderr
# details listing both hash and title matches. Each command applies its
# own post-resolution validation (e.g. close requires presence in
# todo.txt). Residual edge (accepted): digit-only titles are unreachable
# by bare token; use hash:<hex> for those.
# ---------------------------------------------------------------------------

def _glob_hash_prefix(prefix, store):
    # Hash tokens live in todo.txt/done.txt lines; the .issues/<hash>/
    # directory is lazily created storage and may not exist. Match
    # against hash: tokens instead of globbing directories.
    matches = []
    for filepath in [store.todo_path, store.done_path]:
        if not os.path.exists(filepath):
            continue
        with _open_read_text(filepath) as f:
            # Read INSIDE the with-block: a strict decode error surfaces
            # here; wrap it with file/offset context (tolerant mode
            # never raises: undecodable bytes escaped as \xNN).
            try:
                lines = f.readlines()
            except UnicodeDecodeError as e:
                _fail(_decode_error_context(filepath, _read_bytes(filepath), e))
            for line in lines:
                h = _hash_of_line(line.strip())
                if h and h.startswith(prefix):
                    matches.append((h, line.strip()))
    return matches

def _title_from_line(line):
    parts = line.split()
    cut = None
    for i, part in enumerate(parts):
        # Cut at the line's OWN hash token (the last candidate word,
        # hash:329864d6), never at a hash: literal in the title prose.
        if HASH_TOKEN_WORD_RE.match(part):
            cut = i
    if cut is not None:
        parts = parts[:cut]
    while parts and (PRIORITY_RE.match(parts[0]) or DATE_RE.match(parts[0])):
        parts.pop(0)
    return ' '.join(parts)

def _title_matches(token, store):
    # Case-insensitive substring match against active todo.txt titles only.
    matches = []
    for raw in _read_text_lines(store.todo_path):
        line = raw.strip()
        if not line:
            continue
        title = _title_from_line(line)
        if token.lower() in title.lower():
            matches.append({'title': title, 'line': line})
    return matches

def _hash_of_line(line):
    # Own hash = the LAST candidate token (hash:329864d6, hash:57b9272a).
    # First-match (old) let a quoted hash: in a title or an embedded
    # dupe:hash:<hex> token hijack the line's own hash; close then
    # deleted the wrong line. Mint and add append the own hash, so
    # last-wins is the append convention (ADR-0003). Candidate tokens
    # tolerate wrapping punctuation (hash:0909170c) so hand-written
    # `hash:deadbeef,` / `(hash:deadbeef)` lines stay hashed.
    found = None
    for part in line.split():
        m = HASH_TOKEN_WORD_RE.match(part)
        if m:
            found = m.group(1)
    return found

def _fail_ambiguous(token, hash_matches, title_matches):
    lines = ["Error: Ambiguous identifier '{}' matches multiple issues:".format(token)]
    if hash_matches:
        lines.append("  hash matches:")
        for h in hash_matches:
            lines.append("    - {}".format(h))
    if title_matches:
        lines.append("  title matches:")
        for m in title_matches:
            h = _hash_of_line(m['line'])
            suffix = "[hash:{}]".format(h) if h else "[no hash token]"
            lines.append("    - '{}' {}".format(m['title'], suffix))
    raise TodoError("\n".join(lines))

def _pick_title_match(args, token, matches, store, err=None):
    if not matches:
        _fail("No issue found matching title substring '{}' in {}".format(token, store.todo_path))
    if len(matches) > 1:
        _fail_ambiguous(token, [], matches)
    line = matches[0]['line']
    h = _hash_of_line(line)
    if not h:
        _fail("Line for title match '{}' has no hash: token: {}".format(token, line))
    _trace(args, "resolve: '{}' -> {} via title".format(token, h), err=err)
    return h

def _in_range_line(token, store):
    """Return the raw stripped line for an in-range all-digit token, else None.

    Out-of-range means 'not a line number' (todo.txt stays small); the
    caller falls through to hash then title lookup (ADR-0002).
    """
    if not DIGITS_RE.match(token):
        return None
    lines = _read_text_lines(store.todo_path)
    n = int(token)
    if n < 1 or n > len(lines):
        return None
    return lines[n - 1].strip()

def _resolve_line_number(args, token, store, err=None):
    line = _in_range_line(token, store)
    if line is None:
        _trace(args, "resolve: '{}' out of range; not a line number".format(token), err=err)
        return None
    h = _hash_of_line(line)
    if not h:
        _fail("line {} in {} has no hash: token: {}".format(token, store.todo_path, line))
    _trace(args, "resolve: '{}' -> {} via line number".format(token, h), err=err)
    return h

def _resolve_hash_form(args, prefix, explicit, store, out=None, err=None):
    matches = _glob_hash_prefix(prefix, store)
    # Distinct hashes matching this prefix.
    hashes = []
    for h, _line in matches:
        if h not in hashes:
            hashes.append(h)
    if len(hashes) > 1:
        _fail_ambiguous(prefix, hashes, _title_matches(prefix, store))
    if len(hashes) == 1:
        full_hash = hashes[0]
        if not explicit:
            titles = _title_matches(prefix, store)
            if titles:
                names = ", ".join("'{}'".format(m['title']) for m in titles)
                _print_encoded("Note: '{}' resolved via hash {} (also matches title(s): {})".format(prefix, full_hash, names),
                               stream=sys.stdout if out is None else out)
        _trace(args, "resolve: '{}' -> {} via hash prefix".format(prefix, full_hash), err=err)
        return full_hash
    # Zero hash matches: fall through to title matching.
    titles = _title_matches(prefix, store)
    if titles:
        return _pick_title_match(args, prefix, titles, store, err=err)
    _fail("No issue found matching hash prefix or title '{}'".format(prefix))

def resolve_identifier(args, token, store=None, out=None, err=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    _trace(args, "resolve: token '{}'".format(token), err=err)
    if token.startswith('hash:'):
        return _resolve_hash_form(args, token[len('hash:'):], explicit=True, store=store,
                                  out=out, err=err)
    if DIGITS_RE.match(token):
        # In-range all-digit tokens are Index line numbers. Out-of-range
        # (todo.txt is small) means 'not a line number': fall through to
        # hash prefix, then title (ADR-0002).
        resolved = _resolve_line_number(args, token, store, err=err)
        if resolved is not None:
            return resolved
        if HEX_RE.match(token):
            return _resolve_hash_form(args, token, explicit=False, store=store,
                                      out=out, err=err)
        return _pick_title_match(args, token, _title_matches(token, store), store, err=err)
    if HEX_RE.match(token):
        return _resolve_hash_form(args, token, explicit=False, store=store,
                                  out=out, err=err)
    return _pick_title_match(args, token, _title_matches(token, store), store, err=err)

# ---------------------------------------------------------------------------

def _ensure_issue_dir(issue_hash, store):
    # Lazily create the hash directory; nothing is created for a
    # description-less issue until a comment, edit, or description exists.
    issue_dir = os.path.join(store.issues_dir, issue_hash)
    if not os.path.exists(issue_dir):
        os.makedirs(issue_dir)
    return issue_dir

def cmd_add(args, store=None, out=None, err=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    ensure_environment(store)
    # ADR-0003: add mints with the same uniqueness retry as 'hash' and
    # close-time minting. 'taken' must be read before the new line exists.
    issue_hash = mint_hash_unique(args.title, _all_hash_tokens(store))
    today = datetime.date.today().isoformat()

    # Only a description warrants a Details Directory and issue.md.
    # Title-only issues index in todo.txt alone; comment/edit bootstrap
    # the directory lazily.
    if args.description:
        issue_dir = _ensure_issue_dir(issue_hash, store)
        with _open_write_text(os.path.join(issue_dir, 'issue.md')) as f:
            f.write(_to_text(args.description))
    else:
        _trace(args, "add: no description; no issue dir created for {}".format(issue_hash),
               err=err)

    # Format todo.txt line: [priority] [date] [title] hash:<id> [+project] [@context]
    new_line = format_index_line(args.title, issue_hash, priority=args.priority,
                                 project=args.project, context=args.context,
                                 date=today) + "\n"

    # ADR-0004: `add` APPENDS, so it never renumbers an existing line.
    # Prepending renumbered every Issue on every add and silently
    # invalidated any remembered line number. (A line number is only
    # stable while the issue stays open: close removes its line and
    # shifts later numbers; hand edits can renumber too.)
    line_number = append_index_line(new_line, store)
    _print_encoded("Created issue [{}] at line {}: '{}'".format(issue_hash, line_number, args.title),
                   stream=out)

def format_index_line(title, issue_hash, priority=None, project=None,
                      context=None, date=None):
    """Format an Index line: [priority] [date] [title] hash:<h> [+p] [@c].

    Shared by `add` and the GFM import (md2todo.py), ADR-0006: the import
    must reuse the tracker's formatting/appending, not reimplement it.
    """
    line_parts = []
    if priority:
        line_parts.append("({})".format(priority.upper()))
    line_parts.append(date or datetime.date.today().isoformat())
    line_parts.append(title)
    line_parts.append("hash:{}".format(issue_hash))
    if project:
        line_parts.append(project if project.startswith('+') else "+{}".format(project))
    if context:
        line_parts.append(context if context.startswith('@') else "@{}".format(context))
    return " ".join(line_parts)

def append_index_line(line, store=None):
    """Append one line to the Index and return its 1-based line number.

    ADR-0004: append (never prepend) so existing line numbers stay stable
    for life. A hand-written last line without a trailing newline is not
    glued onto the new line.
    """
    store = _get_store(store)
    if not line.endswith('\n'):
        line += '\n'
    existing = _read_text_strict(store.todo_path)
    if existing and not existing.endswith('\n'):
        existing += '\n'
    # Encode the WHOLE new content before opening the file: an
    # unencodable char must fail without truncating the Index (the
    # whole-file text-mode rewrite used to leave it at 0 bytes).
    _write_text_bytes(store.todo_path, existing + line)
    return existing.count('\n') + 1

def format_archive_line(index_line, date=None):
    """Format an Archive line: 'x <completion-date> <index line>' (ADR-0004)."""
    return "x {} {}".format(date or datetime.date.today().isoformat(), index_line)

def append_done_line(line, store=None):
    """Append one line to the Archive (done.txt)."""
    store = _get_store(store)
    if not line.endswith('\n'):
        line += '\n'
    # Bytes append (encoded up front): never rewrite existing Archive
    # bytes, so an encoding failure cannot corrupt prior lines.
    data = _tolerant_encode(line) if _tolerant() else line.encode(ENCODING)
    with open(store.done_path, 'ab') as f:
        f.write(data)

def _archive_body(line):
    # ADR-0004: an archived line is `x <completion-date> <original line>`.
    # Strip that prefix so the token scan sees the original line's tokens
    # in their normal order. (The Archive's priority token position is a
    # separate, filed bug: hash:b8480e3f.)
    parts = line.split()
    if len(parts) >= 3 and parts[0] == 'x' and DATE_RE.match(parts[1]):
        return ' '.join(parts[2:])
    return line

def _first_date_token(line):
    # ADR-0004 date key: first date token, None when the line has none.
    for part in _archive_body(line).split():
        if DATE_RE.match(part):
            return part
    return None

def _first_priority_token(line):
    # ADR-0004 priority key: first (A)..(Z) token, None when unprioritised.
    for part in _archive_body(line).split():
        if PRIORITY_RE.match(part):
            return part[1]
    return None

def _parse_priority_filter(spec):
    """Parse an ADR-0005 spec into an inclusive (low, high) letter range.

    'C' -> (C, C); 'A-C' -> (A, C); 'C+' -> (A, C); 'C-' -> (C, Z).
    Everything else fails loudly: silent fallbacks would print an empty
    list, which reads as "no matching issues".
    """
    token = spec.strip().upper()
    m = PRIORITY_LETTER_RE.match(token)
    if m:
        return (token, token)
    m = PRIORITY_RANGE_RE.match(token)
    if m:
        low, high = m.group(1), m.group(2)
        if low > high:
            _fail("invalid priority filter '{}': range start {} is below range end {}."
                  " Accepted shapes: {}".format(spec, low, high, PRIORITY_FILTER_SHAPES))
        return (low, high)
    m = PRIORITY_BOUND_RE.match(token)
    if m:
        letter, bound = m.group(1), m.group(2)
        # 'C+' is C and better (A..C); 'C-' is C and worse (C..Z).
        return ('A', letter) if bound == '+' else (letter, 'Z')
    _fail("invalid priority filter '{}': accepted shapes are {}".format(
        spec, PRIORITY_FILTER_SHAPES))

def _matches_priority_filter(letter, bounds):
    if letter is None:
        # Unprioritised lines never match a spec: a missing key is not a
        # priority (ADR-0004).
        return False
    low, high = bounds
    return low <= letter <= high

def _closed_priority_filter_bounds(spec):
    """`list --closed` keeps today's exact-letter -p (ADR-0005 decision 15).

    Archived-line priority is not reliably parseable yet (hash:b8480e3f),
    so a spec that needs the grammar fails loudly instead of silently
    matching nothing.
    """
    token = spec.strip().upper()
    if not PRIORITY_LETTER_RE.match(token):
        _fail("priority filtering on list --closed supports an exact letter only"
              " (got '{}'); the grammar ({}) is blocked on the archived-line"
              " token-order bug hash:b8480e3f".format(spec, PRIORITY_FILTER_SHAPES))
    return (token, token)

def _sort_key(sort_field, line):
    if sort_field == 'date':
        return _first_date_token(line)
    if sort_field == 'priority':
        return _first_priority_token(line)
    raise ValueError("unsupported sort field {!r} (expected 'date' or 'priority')".format(sort_field))

def _sort_rows(args, rows, sort_field, reverse, err=None):
    """Order (index, line) rows for display only; the file is not written.

    ADR-0004: rows keep their TRUE Index line number, so sorted output is
    visibly non-monotonic. Rows missing the key form a bucket that stays
    LAST even under --reverse - only the sortable block is reversed.
    `rows` arrives in Index order, and the sort is stable, so ties keep
    Index order in both directions.
    """
    if sort_field is None:
        ordered = list(rows)
        if reverse:
            # No key: --reverse alone means reversed Index order.
            ordered.reverse()
        _trace(args, "list: {} rows in Index order{}".format(
            len(ordered), " (reversed)" if reverse else ""), err=err)
        return ordered
    sortable = []
    bucket = []
    for index, line in rows:
        key = _sort_key(sort_field, line)
        if key is None:
            bucket.append((index, line))
        else:
            sortable.append((key, index, line))
    sortable.sort(key=lambda row: row[0], reverse=reverse)
    _trace(args, "list: sorted {} rows by {}{}, {} bucketed last".format(
        len(rows), sort_field, " (reversed)" if reverse else "", len(bucket)), err=err)
    return [(index, line) for _key, index, line in sortable] + bucket

def cmd_list(args, store=None, out=None, err=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    ensure_environment(store)
    target_file = store.done_path if args.closed else store.todo_path
    status_label = "Closed" if args.closed else "Open"

    if args.priority_filter is not None:
        # Parsed BEFORE reading rows: a bad spec fails loudly (TodoError ->
        # exit 1), never as an empty list (ADR-0005).
        if args.closed:
            bounds = _closed_priority_filter_bounds(args.priority_filter)
            _trace(args, "list: --closed exact priority filter {}".format(bounds[0]), err=err)
        else:
            bounds = _parse_priority_filter(args.priority_filter)
            _trace(args, "list: priority filter {}..{}".format(bounds[0], bounds[1]), err=err)
    else:
        bounds = None

    rows = []
    for idx, raw in enumerate(_read_text_lines(target_file), 1):
        line = raw.strip()
        if not line:
            continue
        if args.closed:
            # Legacy path: today's literal '(X)' substring test
            # (ADR-0005 decision 15; hash:b8480e3f).
            if bounds and "({})".format(bounds[0]) not in line:
                continue
        elif bounds and not _matches_priority_filter(_first_priority_token(line), bounds):
            continue
        rows.append((idx, line))
    rows = _sort_rows(args, rows, args.sort, args.reverse, err=err)

    _print_encoded("\n--- {} Issues ({}) ---\n".format(status_label, target_file),
                   stream=out)
    for idx, line in rows:
        _print_encoded("{:2d}: {}".format(idx, line), stream=out)
    _print_encoded("", stream=out)

def find_line_by_hash(filepath, target_hash):
    # Compare the line's OWN hash, never a substring: a line quoting
    # hash:<target> in its title must not match (hash:329864d6).
    if not os.path.exists(filepath):
        return None
    target = target_hash.lower()
    for line in _read_text_lines(filepath):
        own = _hash_of_line(line.strip())
        if own and own.lower() == target:
            return line.strip()
    return None

def cmd_show(args, store=None, out=None, err=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    ensure_environment(store)
    full_hash = resolve_identifier(args, args.identifier, store, out=out, err=err)
    issue_dir = os.path.join(store.issues_dir, full_hash)

    # Locate index line in todo.txt or done.txt
    index_line = find_line_by_hash(store.todo_path, full_hash) or find_line_by_hash(store.done_path, full_hash)

    _print_encoded("==================================================", stream=out)
    _print_encoded("Issue Hash : {}".format(full_hash), stream=out)
    # Explicit Hash Form (ADR-0002): copy/paste target for other commands.
    _print_encoded("Hash Token : hash:{}".format(full_hash), stream=out)
    if index_line:
        _print_encoded("Index Line : {}".format(index_line), stream=out)
    _print_encoded("==================================================", stream=out)

    if os.path.exists(issue_dir):
        issue_md_path = os.path.join(issue_dir, 'issue.md')
        if os.path.exists(issue_md_path):
            _print_encoded("\n--- Description ---", stream=out)
            # Display-only lossless read (see _read_text_display):
            # a legacy non-UTF-8 issue.md must not blank the page.
            _print_encoded(_read_text_display(issue_md_path).strip(), stream=out)

        comments_dir = os.path.join(issue_dir, 'comments')
        comment_files = sorted(glob.glob(os.path.join(comments_dir, '*.md')))
        if comment_files:
            _print_encoded("\n--- Comments ---", stream=out)
            for cf in comment_files:
                c_name = os.path.splitext(os.path.basename(cf))[0]
                _print_encoded("\n[{}]".format(c_name), stream=out)
                # Comments are byte-faithful by design (stdin bodies
                # may be arbitrary bytes): display losslessly only.
                _print_encoded(_read_text_display(cf).strip(), stream=out)

        attachments_dir = os.path.join(issue_dir, 'attachments')
        attachments = os.listdir(attachments_dir) if os.path.isdir(attachments_dir) else []
        if attachments:
            _print_encoded("\n--- Attachments ---", stream=out)
            for att in attachments:
                _print_encoded("  - {}".format(att), stream=out)
    _print_encoded("\n==================================================", stream=out)

DASH_MARKER = '-'

def cmd_comment(args, store=None, out=None, err=None, in_=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    stdin = sys.stdin if in_ is None else in_
    ensure_environment(store)
    # nargs='+' means shell word-splitting (e.g. `cat f` unquoted) shows
    # up here as a list instead of an argparse usage error (hash:d2b6b1cf
    # case 2). Fail loudly with a hint rather than silently joining; see
    # hash:6e4084b4 for the deferred join idea. Programmatic callers may
    # pass a plain string (py2 unicode / py3 str); anything else fails
    # fast with actual vs expected.
    if isinstance(args.text, type(u'')):
        args.text = [args.text]
    if not isinstance(args.text, list):
        raise AssertionError("expected comment text as text or list of text, "
                             "got {} (type {})".format(args.text, type(args.text).__name__))
    if len(args.text) < 1:
        raise AssertionError("expected 1+ comment text argument(s), got 0")
    if len(args.text) > 1:
        raise AssertionError("comment takes one text argument; got {} "
                             "arguments (shell word-splitting?). Quote the text "
                             "or pipe it via '-'; joining extras is deferred "
                             "(hash:6e4084b4)".format(len(args.text)))
    args.text = args.text[0]
    full_hash = resolve_identifier(args, args.identifier, store, out=out, err=err)

    # Dash Marker (docs/plans/comment-stdin.md): '-' as the text arg
    # means read the comment body from Standard Input. Conflict check
    # BEFORE any side effect: no comment file is created on failure.
    # ADR-0022: `stdin` comes from the in_ parameter (default sys.stdin),
    # never the process-global object directly.
    stdin_piped = not stdin.isatty()
    if stdin_piped and args.text not in (None, DASH_MARKER):
        _fail("both a text argument ('{}') and piped stdin given; give "
              "one or the other".format(args.text))
    if args.text == DASH_MARKER:
        # Fail fast rather than block on a TTY stdin (e.g. interactive
        # shell with no pipe).
        if stdin.isatty():
            _fail("Dash Marker '-' given but stdin is a terminal; pipe "
                  "the comment body, e.g. cat file | todo.py comment "
                  "<id> -")
        # Read bytes, write binary: byte fidelity, no text-mode
        # translation, no encoding validation. Empty stdin is an error.
        data = read_stdin_bytes(stdin)
        if not data:
            _fail("no stdin content (Dash Marker '-' expects a piped body)")
        body = data
    else:
        body = args.text.encode('utf-8')

    issue_dir = _ensure_issue_dir(full_hash, store)
    comments_dir = os.path.join(issue_dir, 'comments')
    if not os.path.exists(comments_dir):
        os.makedirs(comments_dir)

    # UTC timestamp, seconds precision, one format, no collision handling.
    timestamp = _utcnow().strftime('%Y%m%d_%H%M%S')
    comment_filename = "{}.md".format(timestamp)
    comment_path = os.path.join(comments_dir, comment_filename)

    with open(comment_path, 'wb') as f:
        f.write(body)

    _print_encoded("Added comment to {} as {}".format(full_hash, comment_filename),
                   stream=out)

def _warn_renumbered(lines_before, n, out=None):
    # Closing removes a line, so every later Index line number shifts up
    # by one. Warn once, only when the shift actually happened (closing
    # the last line renumbers nothing). ADR-0004 amendment.
    if n <= len(lines_before) - 1:
        _print_encoded("Note: {} open line(s) renumbered (later line numbers shifted up by one).".format(len(lines_before) - n),
                       stream=sys.stdout if out is None else out)

def cmd_close(args, store=None, out=None, err=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    ensure_environment(store)
    # Close-only exception for no-hash manual lines (ADR-0002): resolve
    # by line number first; if the line has no hash: token, mint a hash
    # at close time so the archived line is addressable in done.txt.
    raw_line = _in_range_line(args.identifier, store)
    if raw_line and not _hash_of_line(raw_line):
        title = _title_from_line(raw_line)
        full_hash = mint_hash_unique(title, _all_hash_tokens(store))
        minted = format_archive_line("{} hash:{}".format(raw_line, full_hash)) + "\n"
        lines = _read_text_lines(store.todo_path)
        n = int(args.identifier)
        new_todo_lines = lines[:n - 1] + lines[n:]
        _write_lines_bytes(store.todo_path, new_todo_lines)
        append_done_line(minted, store)
        _trace(args, "close: minted hash {} for no-hash line {}".format(full_hash, n),
               err=err)
        _print_encoded("Closed and archived issue [{}] (hash minted at close)".format(full_hash),
                       stream=out)
        _warn_renumbered(lines, n, out=out)
        return
    full_hash = resolve_identifier(args, args.identifier, store, out=out, err=err)

    # Read todo.txt, find line, remove, and append to done.txt with 'x YYYY-MM-DD'
    lines = _read_text_lines(store.todo_path)

    new_todo_lines = []
    matched_line = None
    matched_line_no = None
    today = datetime.date.today().isoformat()

    for line_no, line in enumerate(lines, 1):
        own = _hash_of_line(line.strip())
        if own and own.lower() == full_hash.lower():
            # Format closed line: x YYYY-MM-DD <original_line>
            matched_line = format_archive_line(line.strip(), today) + "\n"
            matched_line_no = line_no
        else:
            new_todo_lines.append(line)

    if not matched_line:
        _fail("Issue hash '{}' not found in active {} (might already be closed).".format(
            full_hash, store.todo_path))

    _write_lines_bytes(store.todo_path, new_todo_lines)

    append_done_line(matched_line, store)

    _print_encoded("Closed and archived issue [{}]".format(full_hash), stream=out)
    _warn_renumbered(lines, matched_line_no, out=out)

# ---------------------------------------------------------------------------
# Mint: bestow a hash on Unhashed Lines (hand-written Index lines)
#
# ADR-0003. 'hash' repairs todo.txt only; done.txt backfill is deferred.
# The minted token is APPENDED at the end of the line so the derived title
# (everything before the hash: token) does not change and existing
# title-substring identifiers keep resolving.
# ---------------------------------------------------------------------------

def _read_raw_lines(filepath):
    # newline='' semantics via _read_text_lines: a rewrite is
    # byte-identical apart from the appended tokens (CRLF worktrees
    # stay CRLF). Invalid UTF-8 fails with actionable context unless
    # tolerant mode (TODO_TOLERANT_UTF8=1) escapes bad bytes as \xNN.
    return _read_text_lines(filepath)

def _write_raw_lines(filepath, lines):
    _write_lines_bytes(filepath, lines)

def _all_hash_tokens(store):
    taken = set()
    for filepath in (store.todo_path, store.done_path):
        if not os.path.exists(filepath):
            continue
        for line in _read_text_lines(filepath):
            h = _hash_of_line(line)
            if h:
                taken.add(h.lower())
    return taken

def _unhashed_line_numbers(lines):
    # Non-blank lines with no hash: token, 1-based like `list` numbering.
    return [n for n, line in enumerate(lines, 1)
            if line.strip() and not _hash_of_line(line)]

def _mint_targets(args, lines, store, err=None):
    """Return the 1-based line numbers to mint (ADR-0003)."""
    if args.identifier is None:
        return _unhashed_line_numbers(lines)
    token = args.identifier
    if DIGITS_RE.match(token):
        n = int(token)
        if 1 <= n <= len(lines):
            raw = lines[n - 1].strip()
            if not raw:
                _fail("line {} in {} is blank".format(token, store.todo_path))
            existing = _hash_of_line(raw)
            if existing:
                _fail("line {} in {} already has hash:{}".format(token, store.todo_path, existing))
            return [n]
        _trace(args, "hash: line {} out of range; trying title".format(token), err=err)
    matches = [(n, line) for n, line in enumerate(lines, 1)
               if line.strip() and not _hash_of_line(line)
               and token.lower() in _title_from_line(line.strip()).lower()]
    if not matches:
        _fail("no Unhashed Line matching '{}' in {}".format(token, store.todo_path))
    if len(matches) > 1:
        _fail_ambiguous(token, [], [{'title': _title_from_line(l.strip()), 'line': l.strip()}
                                    for _n, l in matches])
    return [matches[0][0]]

def cmd_hash(args, store=None, out=None, err=None):
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    ensure_environment(store)
    lines = _read_raw_lines(store.todo_path)
    targets = _mint_targets(args, lines, store, err=err)
    if not targets:
        _print_encoded("nothing to mint ({} has no Unhashed Lines)".format(store.todo_path),
                       stream=out)
        return
    taken = _all_hash_tokens(store)
    minted = []
    for n in targets:
        line = lines[n - 1]
        body = line.rstrip('\r\n')
        eol = line[len(body):]
        title = _title_from_line(body)
        new_hash = mint_hash_unique(title, taken)
        taken.add(new_hash)
        lines[n - 1] = "{} hash:{}{}".format(body, new_hash, eol)
        minted.append((n, new_hash, title))
        _trace(args, "hash: line {} -> {}".format(n, new_hash), err=err)
    if not minted:
        _print_encoded("nothing to mint ({} has no Unhashed Lines)".format(store.todo_path),
                       stream=out)
        return
    _write_raw_lines(store.todo_path, lines)
    for n, new_hash, title in minted:
        _print_encoded("line {}: hash:{} <- {}".format(n, new_hash, title), stream=out)
    _print_encoded("Minted {} hash(es) in {}".format(len(minted), store.todo_path), stream=out)

# ---------------------------------------------------------------------------
# Check: read-only hash/store integrity audit (ADR-0024, hash:cc877501)
#
# Never writes: no ensure_environment(), no mints, no dir creation.
# Exit 0 clean, 1 findings, 2 own errors (missing store dir / todo.txt /
# done.txt, undecodable file). Scope is Index lines only (todo.txt +
# done.txt); issue.md and comments are never scanned.
# ---------------------------------------------------------------------------

# Relationship token (ADR-0023): standalone key:<hex> word, 4-8 hex.
RELATIONSHIP_TOKEN_RE = re.compile(
    r'''^(?:related|dupe|duplicated-by):([0-9a-fA-F]{4,8})$''')

# Finding codes (ADR-0024). Order here is the order codes are printed in
# a row when one line has several findings.
CHECK_CODES = ('unhashed', 'multi-hash', 'duplicate-hash', 'embedded-hash',
               'ghost-ref', 'orphan-dir')

# Only `unhashed` does not gate exit 1 by default (--require-hash makes
# it gate). Every other code is a finding (exit 1).
CHECK_INFO_CODES = ('unhashed',)


def _check_require_existing(path, label):
    """Fail exit 2 when a required store file/dir is missing (ADR-0024)."""
    if not os.path.exists(path):
        _fail_exit2("{} not found: {}".format(label, path))
    if not os.path.isfile(path):
        _fail_exit2("{} is not a file: {}".format(label, path))


def _check_read_index_lines(path, label):
    """Read an Index file strictly (ADR-0019); decode errors exit 2."""
    _check_require_existing(path, label)
    try:
        raw = _read_bytes(path)
    except (IOError, OSError) as e:
        _fail_exit2("cannot read {} {}: {}".format(label, path, e))
    if _tolerant():
        text = _tolerant_decode(raw)
    else:
        try:
            text = raw.decode(ENCODING)
        except UnicodeDecodeError as e:
            _fail_exit2(_decode_error_context(path, raw, e))
    if not text:
        return []
    parts = text.split('\n')
    lines = ["{}\n".format(p) for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def _check_refs(line):
    """All hash:<hex> literals on a line, classified (ADR-0024).

    Returns a list of (raw_ref, kind) in order, where kind is
    'candidate', 'candidate, own' or 'embedded'. The own hash is the
    LAST candidate token (ADR-0002 amendment); the earlier candidate
    refs are 'candidate'. Kind strings starting with 'candidate' count
    as candidate tokens (multi-hash test).
    """
    spans = []
    for m in HASH_IN_LINE_RE.finditer(line):
        start = m.start()
        while start > 0 and not line[start - 1].isspace():
            start -= 1
        end = m.end()
        while end < len(line) and not line[end].isspace():
            end += 1
        spans.append((m.group(0), line[start:end]))
    candidate_indexes = [i for i, (_raw, word) in enumerate(spans)
                         if HASH_TOKEN_WORD_RE.match(word)]
    own_index = candidate_indexes[-1] if candidate_indexes else None
    refs = []
    for i, (raw_ref, word) in enumerate(spans):
        if i == own_index:
            refs.append((raw_ref, 'candidate, own'))
        elif HASH_TOKEN_WORD_RE.match(word):
            refs.append((raw_ref, 'candidate'))
        else:
            refs.append((raw_ref, 'embedded'))
    return refs


def _check_target_resolves(token_hex, all_own_hashes):
    """True when a Relationship Token value names a line (ADR-0002/0023).

    ADR-0023 accepts a 4-8 hex prefix on read, so a target resolves when
    it is a case-insensitive prefix of some line's own hash.
    """
    target = token_hex.lower()
    for own in all_own_hashes:
        if own.startswith(target):
            return True
    return False


def _check_line_codes(line, own_hash, seen_own, all_own_hashes):
    """Return the finding codes for one non-blank Index line (ADR-0024)."""
    refs = _check_refs(line)
    codes = []
    if own_hash is None:
        codes.append('unhashed')
    candidate_refs = [r for r, k in refs if k.startswith('candidate')]
    if len(candidate_refs) > 1:
        codes.append('multi-hash')
    if own_hash is not None and seen_own.get(own_hash.lower(), 0) > 1:
        codes.append('duplicate-hash')
    if any(k == 'embedded' for _r, k in refs):
        codes.append('embedded-hash')
    for w in line.split():
        m = RELATIONSHIP_TOKEN_RE.match(w)
        if m and not _check_target_resolves(m.group(1), all_own_hashes):
            codes.append('ghost-ref')
            break
    return codes


def _check_row_detail(line, own_hash, old_hash, also_on=None):
    """Build the detail text after `file:line: <codes>: ` (ADR-0024).

    `also_on` lists the other `file:line` locations that share this own
    hash (duplicate-hash proof: the row names where else the hash is).
    """
    refs = _check_refs(line)
    parts = ["own hash {}".format(own_hash if own_hash is not None else 'none')]
    if refs:
        parts.append("refs: " + ", ".join(
            "{} ({})".format(raw_ref, kind) for raw_ref, kind in refs))
    if old_hash != own_hash:
        parts.append("old first-match {} -> last-candidate {}".format(
            old_hash if old_hash is not None else 'none',
            own_hash if own_hash is not None else 'none'))
    if also_on:
        parts.append("also on " + ", ".join(also_on))
    return "; ".join(parts)


def cmd_check(args, store=None, out=None, err=None):
    """Read-only integrity audit (ADR-0024). Returns the exit code.

    0 clean (or only non-gating rows: `unhashed`), 1 findings, and its
    own errors raise TodoError(exit_code=2). Never writes: no
    ensure_environment(), no mints, no dir creation.
    """
    store = _get_store(store)
    out, err = _resolve_streams(out, err)
    _check_require_existing(store.todo_path, 'todo.txt')
    _check_require_existing(store.done_path, 'done.txt')

    # Pass 1: read both Index files and count own hashes, so duplicate-hash
    # and ghost-ref can be decided before any row is emitted.
    file_lines = []
    seen_own = {}
    own_locations = {}
    all_own_hashes = set()
    for path, label in ((store.todo_path, 'todo.txt'),
                        (store.done_path, 'done.txt')):
        lines = _check_read_index_lines(path, label)
        file_lines.append((label, lines))
        for n, raw in enumerate(lines, 1):
            h = _hash_of_line(raw.strip())
            if h:
                key = h.lower()
                seen_own[key] = seen_own.get(key, 0) + 1
                own_locations.setdefault(key, []).append(
                    "{}:{}".format(label, n))
                all_own_hashes.add(key)

    # Pass 2: classify each non-blank Index line, in file order.
    rows = []
    for label, lines in file_lines:
        for n, raw in enumerate(lines, 1):
            line = raw.rstrip('\r\n')
            if not line.strip():
                continue
            own_hash = _hash_of_line(line.strip())
            old_m = HASH_IN_LINE_RE.search(line)
            old_hash = old_m.group(1) if old_m else None
            codes = _check_line_codes(line, own_hash, seen_own, all_own_hashes)
            if codes:
                also_on = None
                if own_hash is not None and 'duplicate-hash' in codes:
                    me = "{}:{}".format(label, n)
                    also_on = [loc for loc in own_locations.get(own_hash.lower(), [])
                               if loc != me]
                rows.append((label, n, codes,
                             _check_row_detail(line, own_hash, old_hash,
                                               also_on=also_on)))

    # Orphan dirs: .issues/<name>/ whose name is no line's own hash.
    orphan_dirs = []
    if os.path.isdir(store.issues_dir):
        for name in sorted(os.listdir(store.issues_dir)):
            if not os.path.isdir(os.path.join(store.issues_dir, name)):
                continue
            if name.lower() not in all_own_hashes:
                orphan_dirs.append(name)

    require_hash = bool(getattr(args, 'require_hash', False))
    problem_rows = 0
    finding_count = 0
    problems_by_file = {'todo.txt': 0, 'done.txt': 0, '.issues': 0}
    for label, n, codes, detail in rows:
        if require_hash or any(c not in CHECK_INFO_CODES for c in codes):
            problem_rows += 1
            problems_by_file[label] += 1
        finding_count += len(codes)
        _print_encoded("{}:{}: {}: {}".format(label, n, ', '.join(codes), detail),
                       stream=out)
    for name in orphan_dirs:
        problem_rows += 1
        finding_count += 1
        problems_by_file['.issues'] += 1
        _print_encoded(
            ".issues/{}: orphan-dir: no line in todo.txt or done.txt".format(name),
            stream=out)

    n_todo = len(file_lines[0][1])
    n_done = len(file_lines[1][1])
    counts = ("(todo.txt: {}, done.txt: {}, .issues: {} problem; "
              "scanned {} + {} lines)".format(
                  problems_by_file['todo.txt'], problems_by_file['done.txt'],
                  problems_by_file['.issues'], n_todo, n_done))
    if finding_count == 0:
        _print_encoded("check: clean {}".format(counts), stream=out)
        return 0
    _print_encoded("check: {} problem row(s), {} finding(s) {}".format(
        problem_rows, finding_count, counts), stream=out)
    return 1 if problem_rows > 0 else 0


def _which(program):
    # shutil.which is Python 3 only; minimal stdlib equivalent for py2/3.
    path_env = os.environ.get('PATH', '')
    extensions = ['']
    if os.name == 'nt':
        pathext = os.environ.get('PATHEXT', '.COM;.EXE;.BAT;.CMD')
        extensions = [''] + [e for e in pathext.split(';') if e]
    for dirpath in path_env.split(os.pathsep):
        if not dirpath:
            continue
        for ext in extensions:
            candidate = os.path.join(dirpath, program + ext)
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None

def _find_editor():
    # Chain: $EDITOR -> $VISUAL -> which-scan (vim, nano, vi) -> notepad
    # on Windows -> None (caller fails loudly).
    for var in ('EDITOR', 'VISUAL'):
        value = os.environ.get(var)
        if value:
            return value
    for candidate in ('vim', 'nano', 'vi'):
        path = _which(candidate)
        if path:
            return path
    if os.name == 'nt':
        path = _which('notepad')
        if path:
            return path
    return None

def _editor_launch_disabled():
    # Non-empty TODO_NO_EDITOR suppresses the editor launch (batch/CI).
    # No value parsing: '0' or 'false' also suppress; unset to re-enable.
    return bool(os.environ.get('TODO_NO_EDITOR'))

def cmd_edit(args, store=None, out=None, err=None):
    out, err = _resolve_streams(out, err)
    # Checked BEFORE any side effect: a suppressed launch must not create
    # a Details Directory or a bootstrap issue.md.
    if _editor_launch_disabled():
        _fail("editor launch disabled by $TODO_NO_EDITOR"
              " (unset it to launch an editor)")
    store = _get_store(store)
    ensure_environment(store)
    full_hash = resolve_identifier(args, args.identifier, store, out=out, err=err)
    # Bootstrap: a description-less issue has no Details Directory yet;
    # editing is exactly when the description gets written.
    issue_dir = _ensure_issue_dir(full_hash, store)
    issue_md_path = os.path.join(issue_dir, 'issue.md')
    if not os.path.exists(issue_md_path):
        with _open_write_text(issue_md_path) as f:
            line = find_line_by_hash(store.todo_path, full_hash) or find_line_by_hash(store.done_path, full_hash)
            title = _title_from_line(line) if line else full_hash
            f.write("# {}\n".format(title))

    editor = _find_editor()
    if not editor:
        _fail("no editor found; set $EDITOR or $VISUAL (e.g. export EDITOR=vim)")
    _trace(args, "edit: launching editor '{}' on {}".format(editor, issue_md_path), err=err)
    # TODO: EDITOR values containing arguments (e.g. "code -w") are not
    # supported; the whole value is used as the executable name.
    try:
        subprocess.call([editor, issue_md_path])
    except OSError as e:
        _fail("launching editor '{}': {}".format(editor, e))

def main():
    parser = argparse.ArgumentParser(description="Local Repository Issue & Bug Tracker (todo.txt + flat files)")
    subparsers = parser.add_subparsers(dest='command', help='Sub-command to run')

    # Shared flags (verbose OFF by default)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument('--verbose', action='store_true', default=False,
                        help='Trace-level output for major steps')
    # ADR-0017: store location. Flags override env vars (TODO_TRACKER_DIR /
    # TODO_FILE), which override the defaults. See resolve_store().
    common.add_argument('--dir', default=None, metavar='DIR',
                        help='Store directory (todo.txt, done.txt, .issues/ '
                             'live here); env TODO_TRACKER_DIR overrides')
    common.add_argument('--file', default=None, metavar='FILE',
                        help='Todo index file name or full path; a full path '
                             'implies its parent dir for the whole bundle; '
                             'env TODO_FILE overrides')

    # add
    parser_add = subparsers.add_parser('add', parents=[common], help='Create a new issue')
    parser_add.add_argument('title', help='Issue summary / title')
    parser_add.add_argument('-d', '--description', help='Extended description body', default=None)
    parser_add.add_argument('-p', '--priority', help='Priority letter (A-Z)', default=None)
    parser_add.add_argument('--project', help='Project tag (e.g. +backend)', default=None)
    parser_add.add_argument('--context', help='Context tag (e.g. @bug)', default=None)

    # list / ls
    parser_list = subparsers.add_parser('list', parents=[common], help='List issues')
    parser_list.add_argument('--closed', action='store_true', help='List closed issues from done.txt')
    parser_list.add_argument('-p', '--priority-filter', dest='priority_filter', default=None,
                             metavar='SPEC',
                             help='Filter by priority: A, A-C, C+, C- (exact letter only with --closed)')
    # ADR-0004: view flags only; the Index file is never rewritten.
    parser_list.add_argument('--sort', choices=['date', 'priority'], default=None,
                             help='Sort the displayed rows by date or priority (file order untouched)')
    parser_list.add_argument('-r', '--reverse', action='store_true', default=False,
                             help='Reverse the displayed order (with --sort: the sortable block only)')

    # show
    parser_show = subparsers.add_parser('show', parents=[common], help='Inspect issue details, description, and comments')
    parser_show.add_argument('identifier', help='Issue identifier: hash:<hex>, line number, hash prefix, or title substring')

    # comment
    parser_comment = subparsers.add_parser('comment', parents=[common], help='Add a timestamped comment to an issue')
    parser_comment.add_argument('identifier', help='Issue identifier: hash:<hex>, line number, hash prefix, or title substring')
    parser_comment.add_argument('text', nargs='+', help="Comment text, or '-' to read the comment body from stdin")

    # close
    parser_close = subparsers.add_parser('close', parents=[common], help='Close an issue and archive it to done.txt')
    parser_close.add_argument('identifier', help='Issue identifier: hash:<hex>, line number, hash prefix, or title substring')

    # edit
    parser_edit = subparsers.add_parser('edit', parents=[common], help='Open issue description in $EDITOR')
    parser_edit.add_argument('identifier', help='Issue identifier: hash:<hex>, line number, hash prefix, or title substring')

    # hash (mint hashes for Unhashed Lines)
    parser_hash = subparsers.add_parser('hash', parents=[common],
                                        help='Mint hashes for hand-written todo.txt lines that have none')
    parser_hash.add_argument('identifier', nargs='?', default=None,
                             help='Optional: line number or title substring; omit for every Unhashed Line')

    # check (read-only hash/store integrity audit; ADR-0024)
    parser_check = subparsers.add_parser('check', parents=[common],
                                         help='Read-only audit of hashes and .issues/ dirs (exit 0 clean, 1 findings, 2 errors)')
    parser_check.add_argument('--require-hash', dest='require_hash',
                              action='store_true', default=False,
                              help='Make an unhashed line a finding (exit 1) instead of an info row')

    # 'help' is not a subcommand: behave as if --help had been issued
    # (hash:eb1deb21). Intercepted before parse_args so 'todo.py help'
    # prints the same help as 'todo.py --help', and 'todo.py help <cmd>'
    # prints that subcommand's help. Unknown topics fail loudly.
    if len(sys.argv) > 1 and sys.argv[1] == 'help':
        if len(sys.argv) == 2:
            parser.print_help()
            sys.exit(0)
        if len(sys.argv) > 3:
            _print_encoded("Error: help takes at most one topic: {}".format(
                ', '.join(subparsers.choices)), stream=sys.stderr)
            sys.exit(1)
        topic = sys.argv[2]
        if topic in subparsers.choices:
            subparsers.choices[topic].print_help()
            sys.exit(0)
        _print_encoded("Error: unknown help topic '{}': choose from {}".format(
            topic, ', '.join(subparsers.choices)), stream=sys.stderr)
        sys.exit(1)

    args = parser.parse_args()

    # py2 argv arrives as cp1252/mbcs bytes (see _to_text): coerce the
    # text-carrying fields to unicode once, so every command sees text
    # and generate_hash/format can encode UTF-8 deterministically.
    # py3 argv is already str: _to_text returns it unchanged.
    for _field in ('title', 'description', 'priority', 'project',
                   'context', 'identifier', 'dir', 'file',
                   'priority_filter'):
        _val = getattr(args, _field, None)
        if _val is not None and not isinstance(_val, type(u'')):
            setattr(args, _field, _to_text(_val))
    if isinstance(getattr(args, 'text', None), list):
        args.text = [_to_text(_t) for _t in args.text]

    # ADR-0017: resolve store location (flags > env vars > defaults)
    # before any command touches the store.
    store = resolve_store(dir_value=args.dir, file_value=args.file)

    # ADR-0022: cmd_* raise TodoError instead of sys.exit(1); the CLI
    # boundary prints the error and exits 1 (byte-identical to before).
    try:
        if args.command == 'add':
            cmd_add(args, store)
        elif args.command == 'list':
            cmd_list(args, store)
        elif args.command == 'show':
            cmd_show(args, store)
        elif args.command == 'comment':
            cmd_comment(args, store)
        elif args.command == 'close':
            cmd_close(args, store)
        elif args.command == 'edit':
            cmd_edit(args, store)
        elif args.command == 'hash':
            cmd_hash(args, store)
        elif args.command == 'check':
            code = cmd_check(args, store)
            if code:
                sys.exit(code)
        else:
            parser.print_help()
    except TodoError as e:
        _print_encoded(e.msg, stream=sys.stderr)
        sys.exit(e.exit_code)

if __name__ == '__main__':
    main()
