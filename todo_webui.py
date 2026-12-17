#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Read-only web UI for the local issue tracker (todo.py).

Stdlib-only, Python 2.7 + Python 3 compatible. Server backend: anywsgi
first (if installed), stdlib wsgiref fallback (ADR-0007).

Routes (read-only v1, docs/plans/webui.md):
  /                                 - list open issues from todo.txt
  /show/<hash>                      - show page (prefix allowed)
  /show?line=<n>                    - show by todo.txt Index line (open only)
  /show/<hash>/attachments/<name>   - serve attachment bytes
  /static/<name>                    - static assets (vendored markdown-it,
                                      first-party bootstrap; ADR-0008)

Embedding (hash:272dcbb2): make_app(store=..., todo_module=..., lock=...)
returns a WSGI callable. It pins the store per request (todo.apply_store),
builds page links from SCRIPT_NAME (so mounting under a prefix works),
serializes through the caller's lock (todo.py store paths are module
globals), and can emit a bootstrap-only script set (webui.js without
markdown-it/highlight.js). The module-level `application` and main()
keep the standalone behavior: full page, links at /.
"""
from __future__ import print_function, unicode_literals

import argparse
import glob
import hashlib
import io
import os
import re
import sys
import threading
import traceback

import todo

try:
    from urllib.parse import unquote
except ImportError:
    from urllib import unquote

try:
    import anywsgi
    from anywsgi import DEFAULT_LISTEN_ADDRESS, DEFAULT_SERVER_PORT
except ImportError:
    anywsgi = None
    DEFAULT_LISTEN_ADDRESS = '127.0.0.1'
    DEFAULT_SERVER_PORT = 8000

try:
    from urllib.parse import parse_qs
except ImportError:
    from urlparse import parse_qs

try:
    from html import escape as _html_escape
except ImportError:
    from cgi import escape as _cgi_escape
    def _html_escape(s):
        return _cgi_escape(s, quote=True)

TEXT_HTML = 'text/html; charset=utf-8'
OCTET_STREAM = 'application/octet-stream'

STRING_TYPES = (str, type(u''))

# Asset sets a page may emit (make_app(assets=...)).
#   'full'      - standalone: markdown-it + highlight.js + bootstrap on
#                 show pages, highlight.js + bootstrap on list pages.
#   'bootstrap' - embedded without the vendored libs: webui.js only; its
#                 markdown/highlight steps no-op, sorting/copy still run.
ASSETS_FULL = 'full'
ASSETS_BOOTSTRAP = 'bootstrap'

PAGE_STYLE = (
    '<style>'
    'body { font-family: monospace; margin: 1.5em; }'
    'table { border-collapse: collapse; }'
    'td, th { border: 1px solid #999; padding: 2px 8px; text-align: left; }'
    'pre { background: #f4f4f4; border: 1px solid #ccc; padding: 0.5em; '
    'white-space: pre-wrap; }'
    '.badge { color: #fff; background: #a00; padding: 0 6px; }'
    '.footer { font-size: 0.75em; margin-top: 2em; }'
    # Minimal highlight.js token colors (subset of github-dark theme).
    '.hljs-keyword, .hljs-selector-tag, .hljs-literal, .hljs-section, '
    '.hljs-doctag { color: #d73a49; }'
    '.hljs-string, .hljs-regexp, .hljs-addition, .hljs-attribute, '
    '.hljs-meta .hljs-string { color: #032f62; }'
    '.hljs-comment, .hljs-quote, .hljs-deletion, .hljs-meta { color: #6a737d; }'
    '.hljs-number, .hljs-variable, .hljs-template-variable, .hljs-type, '
    '.hljs-selector-class, .hljs-selector-attr, .hljs-selector-pseudo, '
    '.hljs-title { color: #005cc5; }'
    # todo.txt/done.txt grammar tokens (ADR-0010): traffic-light priorities,
    # hash: special color, key:value, project, context, date, URL.
    '.hljs-todo-pri-a { color: #d73a49; font-weight: bold; }'
    '.hljs-todo-pri-b { color: #e36209; font-weight: bold; }'
    '.hljs-todo-pri-c { color: #b08800; font-weight: bold; }'
    '.hljs-todo-hash { color: #6f42c1; font-weight: bold; }'
    '.hljs-todo-keyval { color: #22863a; }'
    '.hljs-todo-project { color: #005cc5; }'
    '.hljs-todo-context { color: #d73a49; }'
    '.hljs-todo-date { color: #57606a; font-style: italic; }'
    '.hljs-todo-url { color: #032f62; text-decoration: underline; }'
    '.hljs-todo-x { color: #6a737d; font-weight: bold; }'
    'details { margin-top: 1em; }'
    'summary { cursor: pointer; }'
    # ADR-0011 (amended by ADR-0020): copy button always visible on all
    # devices, including table rows (touch has no hover). No-JS users
    # still see the icon (it is a plain span).
    '.copy-btn { display: inline; color: #57606a; cursor: pointer; '
    'margin-left: 0.5em; font-size: 1em; }'
    '.copy-btn.copied { color: #1a7f37; font-weight: bold; }'
    # ADR-0020: client-side sortable headers (Priority, Date; Line resets
    # to Index order). The arrow span is filled by webui.js.
    'th.sortable { cursor: pointer; user-select: none; }'
    '.sort-arrow { font-size: 0.8em; }'
    '</style>'
)

SHOW_RE = re.compile(r'^/show/([^/]+)(?:/attachments/(.+))?$')
STATIC_RE = re.compile(r'^/static/([^/]+)$')

# Module dir captured at import time: __file__ is relative under py2, so
# abspath() at request time followed a chdir'ed cwd (the asset reads
# 404'ed when the process cwd was not the source dir).
HERE = os.path.dirname(os.path.abspath(__file__))

# Vendored markdown-it, pinned version (ADR-0008). Versioned filename so
# updates require replacing this file and bumping the constant.
VENDOR_DIR = os.path.join(HERE, 'tools', 'vendor')
MARKDOWN_IT_VERSION = '14.1.0'
MARKDOWN_IT_FILE = 'markdown-it-{}.min.js'.format(MARKDOWN_IT_VERSION)
HIGHLIGHT_VERSION = '11.9.0'
HIGHLIGHT_FILE = 'highlight-{}.min.js'.format(HIGHLIGHT_VERSION)
BOOTSTRAP_FILE = 'webui.js'

# Standalone default lock: no caller lock was supplied, but the store
# globals still must not be pinned by two requests at once.
DEFAULT_LOCK = threading.RLock()


def _bootstrap_version():
    # Content hash of the first-party bootstrap, appended to its script
    # URL (?v=...). Without it the browser kept a previously cached
    # webui.js after edits (new HTML, old JS: blank sort cells, no click
    # handlers). Computed per page render so edits need no server restart.
    path = os.path.join(HERE, BOOTSTRAP_FILE)
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except EnvironmentError:
        return ''
    return hashlib.sha256(data).hexdigest()[:8]

# Markdown rendering is client-side: markdown-it with html:false (all raw
# HTML in the corpus is data placeholders, escaped), linkify:false, and
# link sanitization (http/https/mailto only) in the bootstrap. Server
# sends the escaped <pre> fallback (ADR-0008).


def _md_pre(content):
    # class="md" marks the block for the bootstrap; error pages etc. use
    # plain <pre> and stay untouched.
    return '<pre class="md">{}</pre>'.format(_html_escape(content))


FOOTER_BANNER = (
    '<div class="footer"><a href="https://github.com/clach04/issue_tracker_todo.txt"'
    '>issue_tracker_todo.txt</a></div>'
)


def _page(title, body, scripts=None, prefix='', assets=ASSETS_FULL):
    # scripts=None: plain page (index, errors). Lists of asset names:
    # 'md' (show pages: markdown-it + highlight.js + bootstrap, ADR-0008/0009)
    # or 'todotxt' (list page: highlight.js + bootstrap only, ADR-0010).
    # assets='bootstrap': bootstrap-only script set (webui.js alone) for
    # hosts that do not serve the vendored libraries (hash:272dcbb2).
    # prefix: SCRIPT_NAME mount point prepended to every asset URL.
    if scripts is None:
        script = ''
    elif scripts in ('md', 'todotxt'):
        ver = _bootstrap_version()
        bootstrap = ('<script src="{}/static/{}?v={}" defer></script>'
                     .format(prefix, BOOTSTRAP_FILE, ver))
        if assets == ASSETS_BOOTSTRAP:
            script = bootstrap
        elif scripts == 'md':
            script = ('<script src="{}/static/markdown-it-{}.min.js"></script>'
                      '<script src="{}/static/highlight-{}.min.js"></script>'
                      .format(prefix, MARKDOWN_IT_VERSION,
                              prefix, HIGHLIGHT_VERSION)
                      + bootstrap)
        else:
            script = ('<script src="{}/static/highlight-{}.min.js"></script>'
                      .format(prefix, HIGHLIGHT_VERSION) + bootstrap)
    else:
        raise AssertionError('unknown script set {!r}'.format(scripts))
    return ('<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
            '<title>{}</title>'.format(_html_escape(title))
            + PAGE_STYLE
            + script
            + '</head><body>\n{}\n{}\n</body></html>'.format(
                body, FOOTER_BANNER))


def _respond(status, body, content_type=TEXT_HTML, extra_headers=None):
    if isinstance(body, type(u'')):
        body = body.encode('utf-8')
    headers = [('Content-Type', content_type),
               ('Content-Length', str(len(body)))]
    if extra_headers:
        headers.extend(extra_headers)
    return status, headers, body


def _error_page(status, detail, prefix='', assets=ASSETS_FULL):
    body = _page(status, '<h1>{}</h1><pre>{}</pre>'.format(
        _html_escape(status), _html_escape(detail)), prefix=prefix,
        assets=assets)
    return _respond(status, body)


def _read_text(path):
    # Display-only tolerance: utf-8 with errors='replace' so a stray
    # non-utf8 byte cannot blank the whole UI. The UI is read-only, so
    # this never corrupts data.
    with io.open(path, 'r', encoding='utf-8', errors='replace', newline='') as f:
        return f.read()


def _read_text_lines(path):
    if not os.path.exists(path):
        return []
    with io.open(path, 'r', encoding='utf-8', errors='replace', newline='') as f:
        return [l.rstrip('\r\n') for l in f]


def _issue_table_head():
    # ADR-0020: Priority and Date are clickable sort headers; Line resets
    # to Index order; Issue is plain text. webui.js fills the Priority and
    # Date cells and sorts the rows client-side. Explicit <thead>/<tbody>
    # (not bare <tr>): the browser's implicit tbody fixup made table
    # child scans find zero rows (blank cells, no click handlers).
    return ('<thead><tr>'
            '<th class="sortable" data-sort="index">Line</th>'
            '<th class="sortable" data-sort="priority">Priority '
            '<span class="sort-arrow"></span></th>'
            '<th class="sortable" data-sort="date">Date '
            '<span class="sort-arrow"></span></th>'
            '<th>Issue</th></tr></thead><tbody>')


def _todotxt_span(line, h=None):
    # Marks the line for the client-side todo.txt grammar (ADR-0010);
    # no-JS fallback is the escaped plain text. The copy button is a
    # sibling span (ADR-0011), NOT inside the row link - clicking it
    # must not navigate to the show page. data-copy holds the hash:
    # token the button copies.
    html = '<span class="todotxt">{}</span>'.format(_html_escape(line))
    if h:
        html += '<span class="copy-btn" data-copy="hash:{}">&#x29C9;</span>'.format(
            _html_escape(h))
    return html


class _ResolverArgs(object):
    # resolve_identifier() only reads args.verbose.
    verbose = False


class _Py2TextCapture(object):
    """Text capture buffer for py2 where io.StringIO is unicode-only.

    todo.py's _print_encoded writes UTF-8 BYTES on py2 (codecs.getwriter
    around the stream), so io.StringIO raises "TypeError: unicode argument
    expected, got 'str'" the moment a resolver error is printed - which
    turned every unknown/ambiguous hash into a 500 on py2 (hash:272dcbb2
    follow-up). Accept both bytes and unicode; getvalue() returns text.
    """

    def __init__(self):
        self._buf = io.BytesIO()

    def write(self, data):
        if isinstance(data, type(u'')):
            data = data.encode('utf-8')
        return self._buf.write(data)

    def flush(self):
        self._buf.flush()

    def getvalue(self):
        return self._buf.getvalue().decode('utf-8')


def _new_capture():
    """A text capture stream valid for the current Python version."""
    if sys.version_info[0] >= 3:
        return io.StringIO()
    return _Py2TextCapture()


class _ResolutionError(Exception):
    def __init__(self, detail):
        Exception.__init__(self, detail)
        self.detail = detail


def _script_name(environ):
    # WSGI: SCRIPT_NAME is the mount point, '' at the server root, never
    # with a trailing slash. Normalize defensively and fail loud on a
    # malformed value.
    sn = environ.get('SCRIPT_NAME', '') or ''
    if sn.endswith('/'):
        sn = sn.rstrip('/')
    assert not sn or sn.startswith('/'), (
        'SCRIPT_NAME must be empty or start with /: {!r}'.format(sn))
    return sn


def _path_info(environ, script_name):
    # Some mounts hand the app the full path with SCRIPT_NAME set; strip a
    # leading mount point so both dispatch styles work.
    path = environ.get('PATH_INFO', '/') or '/'
    if script_name and (path == script_name or
                        path.startswith(script_name + '/')):
        path = path[len(script_name):] or '/'
    return path


class _App(object):
    """WSGI app bound to one store, todo module, lock and asset set."""

    def __init__(self, store=None, todo_module=None, lock=None,
                 assets=ASSETS_FULL):
        if todo_module is None:
            todo_module = todo
        if lock is None:
            lock = DEFAULT_LOCK
        assert hasattr(todo_module, 'apply_store'), (
            'todo_module must expose apply_store(): {!r}'.format(todo_module))
        assert hasattr(lock, 'acquire') and hasattr(lock, 'release'), (
            'lock must be a lock-like object: {!r}'.format(lock))
        assert assets in (ASSETS_FULL, ASSETS_BOOTSTRAP), (
            'assets must be {!r} or {!r}: {!r}'.format(
                ASSETS_FULL, ASSETS_BOOTSTRAP, assets))
        assert (store is None or isinstance(store, STRING_TYPES) or
                isinstance(store, dict)), (
            'store must be None, a path or a {dir, file} dict: {!r} '
            '(type {})'.format(store, type(store)))
        if isinstance(store, dict):
            for key in store:
                assert key in ('dir', 'file'), (
                    'unknown store key {!r} (expected dir|file)'.format(key))
        self.todo = todo_module
        self.store = store
        self.lock = lock
        self.assets = assets

    def _store_kwargs(self):
        store = self.store
        if store is None:
            return None
        if isinstance(store, dict):
            return {'dir_value': store.get('dir'),
                    'file_value': store.get('file')}
        return {'dir_value': store}

    def __call__(self, environ, start_response):
        # Serialize on the caller's lock: the store paths are module
        # globals shared with other users of the same todo module.
        # acquire/release (not `with`): a lock-like only needs those two.
        self.lock.acquire()
        try:
            status, headers, body = self._run(environ)
        finally:
            self.lock.release()
        # py2 wsgiref requires str (bytes) status/headers; unicode_literals
        # makes them unicode here. py3 str is unaffected.
        if sys.version_info[0] == 2:
            status = str(status)
            headers = [(str(k), str(v)) for k, v in headers]
        start_response(status, headers)
        return [body]

    def _run(self, environ):
        try:
            return self._dispatch_pinned(environ)
        except Exception:
            traceback.print_exc()
            try:
                prefix = _script_name(environ)
            except AssertionError:
                prefix = ''
            return _error_page(
                '500 Internal Server Error',
                'Internal server error; see server stderr for the '
                'traceback.', prefix, self.assets)

    def _dispatch_pinned(self, environ):
        # Pin the store for this request and restore the previous globals
        # afterwards (another holder of the shared todo module may have
        # pinned a different store before we took the lock).
        kwargs = self._store_kwargs()
        if kwargs is None:
            return self._dispatch(environ)
        tm = self.todo
        saved = (tm.TODO_FILE, tm.DONE_FILE, tm.ISSUES_DIR)
        try:
            tm.apply_store(**kwargs)
            return self._dispatch(environ)
        finally:
            tm.TODO_FILE, tm.DONE_FILE, tm.ISSUES_DIR = saved

    def _dispatch(self, environ):
        prefix = _script_name(environ)
        path = _path_info(environ, prefix)
        method = environ.get('REQUEST_METHOD', 'GET')
        if method not in ('GET', 'HEAD'):
            return _error_page('405 Method Not Allowed',
                               'method {} not supported; read-only UI, use GET'
                               .format(method), prefix, self.assets)
        query = parse_qs(environ.get('QUERY_STRING', ''))
        if path == '/':
            return self._index_page(prefix)
        if path == '/show':
            return self._show_page(None, query, prefix)
        m = SHOW_RE.match(path)
        if m:
            token, att = m.group(1), m.group(2)
            if att:
                return self._serve_attachment(token, att, prefix)
            return self._show_page(token, query, prefix)
        m = STATIC_RE.match(path)
        if m:
            return self._serve_static(m.group(1), prefix)
        return _error_page('404 Not Found',
                           'Unknown path: {!r}'.format(path),
                           prefix, self.assets)

    def _index_page(self, prefix):
        todo = self.todo
        todo_path = todo.TODO_FILE
        lines = _read_text_lines(todo_path)
        rows = []
        # Blank lines count toward the Index number (matches cmd_list).
        for idx, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                continue
            h = todo._hash_of_line(line)
            if h:
                text = '<a href="{}/show/{}">{}</a><span class="copy-btn" data-copy="hash:{}">&#x29C9;</span>'.format(
                    prefix, _html_escape(h), _todotxt_span(line),
                    _html_escape(h))
            else:
                # Unhashed Line: plain text, no link (read-only UI cannot mint).
                text = _todotxt_span(line)
            rows.append('<tr><td>{}</td><td class="prio"></td>'
                        '<td class="date"></td><td class="issue">{}</td></tr>'
                        .format(idx, text))
        body = ('<h1>Open Issues</h1>'
                '<table class="issues">' + _issue_table_head()
                + ''.join(rows) + '</tbody></table>')
        body += self._done_section()
        return _respond('200 OK', _page('Open Issues', body,
                                        scripts='todotxt', prefix=prefix,
                                        assets=self.assets))

    def _done_section(self):
        # done.txt listing under a collapsed <details> (ADR-0010). Same
        # grammar as todo.txt; no links (closed issues are reachable by
        # hash from the show page).
        todo = self.todo
        done_path = todo.DONE_FILE
        if not os.path.exists(done_path):
            return ''
        rows = []
        for idx, line in enumerate(_read_text_lines(done_path), 1):
            line = line.strip()
            if not line:
                continue
            h = todo._hash_of_line(line)
            cell = _todotxt_span(line)
            if h:
                # Closed issues are reachable by hash; copy button sits
                # outside the row cell (no link here, but keep siblings
                # consistent with the todo.txt table).
                cell += '<span class="copy-btn" data-copy="hash:{}">&#x29C9;</span>'.format(
                    _html_escape(h))
            rows.append('<tr><td>{}</td><td class="prio"></td>'
                        '<td class="date"></td><td class="issue">{}</td></tr>'
                        .format(idx, cell))
        if not rows:
            return ''
        return ('<details><summary>Closed Issues ({})</summary>'.format(
                todo.DONE_FILE)
                + '<table class="issues">' + _issue_table_head()
                + ''.join(rows) + '</tbody></table></details>')

    def _resolve(self, token):
        # resolve_identifier() reports failures via sys.exit(1) and prints
        # resolution notes to stdout; capture both streams and convert into
        # an HTTP 404.
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = _new_capture(), _new_capture()
        try:
            return self.todo.resolve_identifier(_ResolverArgs(), token)
        except SystemExit:
            detail = sys.stderr.getvalue().strip()
            raise _ResolutionError(detail or
                                   'No issue found matching token {!r}'.format(token))
        except EnvironmentError:
            # Missing todo.txt etc. (e.g. empty repo dir): no issues exist,
            # so 'no issue found' -> 404, not a 500. EnvironmentError covers
            # both py2 IOError and py3 OSError.
            raise _ResolutionError('No issue found matching token {!r}'.format(token))
        finally:
            sys.stdout, sys.stderr = old_out, old_err

    def _show_page(self, token, query, prefix):
        if 'line' in query:
            return self._show_by_line(query['line'][0], prefix)
        if token is None:
            return _error_page('404 Not Found',
                               'No identifier given. Use /show/<hash> or '
                               '/show?line=<n>', prefix, self.assets)
        return self._show_by_identifier(token, prefix)

    def _show_by_identifier(self, token, prefix):
        try:
            h = self._resolve(token)
        except _ResolutionError as e:
            return _error_page('404 Not Found', e.detail, prefix, self.assets)
        return self._show_by_hash(h, prefix)

    def _show_by_line(self, n, prefix):
        # Line-number show resolves against todo.txt only (open issues).
        todo = self.todo
        if not todo.DIGITS_RE.match(n):
            return _error_page('404 Not Found',
                               'line number must be all digits: {!r}'.format(n),
                               prefix, self.assets)
        if not os.path.exists(os.path.join(os.getcwd(), todo.TODO_FILE)):
            return _error_page('404 Not Found',
                               'No {} in this directory'.format(todo.TODO_FILE),
                               prefix, self.assets)
        line = todo._in_range_line(n)
        if line is None:
            return _error_page('404 Not Found',
                               'line {} out of range in {}'.format(n, todo.TODO_FILE),
                               prefix, self.assets)
        h = todo._hash_of_line(line)
        if h:
            return self._show_by_hash(h, prefix)
        # Unhashed Line: plain text, no hash to resolve.
        label = '{} line {}'.format(os.path.basename(todo.TODO_FILE), n)
        body = ('<h1>{}</h1><pre>{}</pre>'
                '<p><a href="{}/">back</a></p>'.format(
                    label, _html_escape(line), prefix))
        return _respond('200 OK', _page(label, body, prefix=prefix,
                                        assets=self.assets))

    def _show_by_hash(self, h, prefix):
        todo = self.todo
        index_line = todo.find_line_by_hash(todo.TODO_FILE, h)
        closed = False
        if index_line is None:
            index_line = todo.find_line_by_hash(todo.DONE_FILE, h)
            closed = index_line is not None
        if index_line is None:
            return _error_page('404 Not Found',
                               'No issue found for hash:{}'.format(h),
                               prefix, self.assets)
        title = todo._title_from_line(index_line)
        issue_dir = os.path.join(todo.ISSUES_DIR, h)
        parts = []
        badge = 'closed' if closed else 'open'
        parts.append('<h1>{} <span class="badge">{}</span></h1>'.format(
            _html_escape(title), badge))
        parts.append('<pre>Issue Hash : {}\nHash Token : hash:{}\n'
                     'Index Line : {}\n</pre>'.format(
                         _html_escape(h), _html_escape(h),
                         _html_escape(index_line)))
        # ADR-0011 (amended by ADR-0020): copy button next to the metadata
        # block; always visible on all devices, same as list rows.
        parts.append('<span class="copy-btn" data-copy="hash:{}">&#x29C9;</span>'
                     .format(_html_escape(h)))
        # ADR-0010: highlighted todo.txt line (client-side grammar); the
        # metadata block above already shows the raw line.
        parts.append('<h2>{} line</h2>'.format(os.path.basename(todo.TODO_FILE)))
        parts.append('<pre class="todotxt-line">{}</pre>'.format(
            _todotxt_span(index_line)))
        issue_md_path = os.path.join(issue_dir, 'issue.md')
        if os.path.exists(issue_md_path):
            parts.append('<h2>Description</h2>')
            parts.append(_md_pre(_read_text(issue_md_path).strip()))
        comments_dir = os.path.join(issue_dir, 'comments')
        if os.path.isdir(comments_dir):
            comment_files = sorted(glob.glob(os.path.join(comments_dir, '*.md')))
            if comment_files:
                parts.append('<h2>Comments</h2>')
                for cf in comment_files:
                    c_name = os.path.splitext(os.path.basename(cf))[0]
                    parts.append('<h3>[{}]</h3>'.format(_html_escape(c_name)))
                    parts.append(_md_pre(_read_text(cf).strip()))
        attachments_dir = os.path.join(issue_dir, 'attachments')
        if os.path.isdir(attachments_dir):
            attachments = sorted(os.listdir(attachments_dir))
            if attachments:
                parts.append('<h2>Attachments</h2><ul>')
                for att in attachments:
                    parts.append('<li><a href="{}/show/{}/attachments/{}">{}</a>'
                                 '</li>'.format(prefix, _html_escape(h),
                                                _html_escape(att),
                                                _html_escape(att)))
                parts.append('</ul>')
        parts.append('<p><a href="{}/">back</a></p>'.format(prefix))
        return _respond('200 OK', _page(title, '\n'.join(parts),
                                        scripts='md', prefix=prefix,
                                        assets=self.assets))

    def _serve_static(self, name, prefix):
        # Static assets: first-party bootstrap + vendored libraries. White-list
        # (no user-controlled filenames): only files we know about are served.
        if name == BOOTSTRAP_FILE:
            path = os.path.join(HERE, BOOTSTRAP_FILE)
        elif name == MARKDOWN_IT_FILE:
            path = os.path.join(VENDOR_DIR, MARKDOWN_IT_FILE)
        elif name == HIGHLIGHT_FILE:
            path = os.path.join(VENDOR_DIR, HIGHLIGHT_FILE)
        else:
            return _error_page('404 Not Found',
                               'Unknown static asset: {!r}'.format(name),
                               prefix, self.assets)
        if not os.path.isfile(path):
            return _error_page('404 Not Found',
                               'Static asset missing from disk: {!r}'.format(name),
                               prefix, self.assets)
        with open(path, 'rb') as f:
            data = f.read()
        if name.endswith('.js'):
            content_type = 'text/javascript; charset=utf-8'
        else:
            content_type = 'application/octet-stream'
        # Vendored assets carry a pinned version in the filename, so a long
        # cache is safe. The first-party bootstrap has no version in its URL:
        # a 1h cache served stale JS after edits (blank sort cells, no click
        # handlers). Always revalidate it instead.
        if name == BOOTSTRAP_FILE:
            cache = 'no-cache'
        else:
            cache = 'max-age=3600'
        return _respond('200 OK', data, content_type,
                        extra_headers=[('Cache-Control', cache)])

    def _serve_attachment(self, token, name, prefix):
        # WSGI servers percent-decode PATH_INFO (and some WSGI tooling does
        # not), so decode the name here too: encoded '../' must behave the
        # same as a literal slash.
        name = unquote(name)
        try:
            h = self._resolve(token)
        except _ResolutionError as e:
            return _error_page('404 Not Found', e.detail, prefix, self.assets)
        base = os.path.realpath(os.path.join(self.todo.ISSUES_DIR, h,
                                             'attachments'))
        target = os.path.realpath(os.path.join(base, name))
        # Containment check BEFORE any existence check: a traversal path
        # must fail loudly as 'outside', not as 'not found'.
        if not os.path.isdir(base):
            return _error_page('404 Not Found',
                               'No attachments for hash:{}'.format(h),
                               prefix, self.assets)
        if not target.startswith(base + os.sep):
            return _error_page('404 Not Found',
                               'Attachment path outside attachments dir: {!r}'
                               .format(name), prefix, self.assets)
        if not os.path.isfile(target):
            return _error_page('404 Not Found',
                               'Attachment not found: {!r}'.format(name),
                               prefix, self.assets)
        with open(target, 'rb') as f:
            data = f.read()
        return _respond('200 OK', data, OCTET_STREAM)


def make_app(store=None, todo_module=None, lock=None, assets=ASSETS_FULL):
    """Build a WSGI callable bound to a store, todo module, lock, assets.

    store: None (leave the todo module store globals as-is), a directory
      path (todo.apply_store(dir_value=...)), or a {'dir': ..., 'file': ...}
      dict (passed as dir_value / file_value). Pinned per request and
      restored afterwards.
    todo_module: the todo.py module object to read through (default: the
      imported `todo` module). Shared with other callers in the process.
    lock: lock-like object (threading.Lock/RLock) serializing requests
      against the caller's own uses of the same todo module (default: a
      module-level RLock).
    assets: 'full' (default: markdown-it + highlight.js + webui.js, the
      standalone page) or 'bootstrap' (webui.js only).
    """
    return _App(store=store, todo_module=todo_module, lock=lock,
                assets=assets)


# Standalone WSGI callable: links at /, full asset set, store as main()
# pinned it. Kept for existing callers/tests and for main().
application = make_app()


def main():
    parser = argparse.ArgumentParser(
        description='Read-only web UI for the local issue tracker (todo.py)')
    parser.add_argument('--listen-address', default=DEFAULT_LISTEN_ADDRESS,
                        help='Listen address (default {}); env LISTEN_ADDRESS '
                             'overrides'.format(DEFAULT_LISTEN_ADDRESS))
    parser.add_argument('--port', type=int, default=DEFAULT_SERVER_PORT,
                        help='Listen port (default {}); env LISTEN_PORT '
                             'overrides'.format(DEFAULT_SERVER_PORT))
    # ADR-0017: store location. Flags override env vars (TODO_TRACKER_DIR /
    # TODO_FILE), which override the defaults. See todo.apply_store().
    parser.add_argument('--dir', default=None, metavar='DIR',
                        help='Store directory (todo.txt, done.txt, .issues/ '
                             'live here); env TODO_TRACKER_DIR overrides')
    parser.add_argument('--file', default=None, metavar='FILE',
                        help='Todo index file name or full path; a full path '
                             'implies its parent dir for the whole bundle; '
                             'env TODO_FILE overrides')
    args = parser.parse_args()

    todo.apply_store(dir_value=args.dir, file_value=args.file)

    listen_address = os.environ.get('LISTEN_ADDRESS', args.listen_address)
    listen_port = os.environ.get('LISTEN_PORT', str(args.port))
    try:
        listen_port = int(listen_port)
    except ValueError:
        todo._print_encoded('Error: LISTEN_PORT {!r} is not an integer'.format(listen_port),
                            stream=sys.stderr)
        sys.exit(1)

    todo._print_encoded('Python %s on %s' % (sys.version, sys.platform))
    if anywsgi:
        anywsgi.my_start_server(application, listen_address=listen_address,
                                listen_port=listen_port)
    else:
        from wsgiref.simple_server import make_server
        todo._print_encoded("Starting wsgiref HTTP server on http://%s:%d ..." % (listen_address, listen_port))
        httpd = make_server(listen_address, listen_port, application)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            todo._print_encoded('\nServer stopped by user.')


if __name__ == '__main__':
    main()
