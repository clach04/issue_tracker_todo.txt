# -*- coding: utf-8 -*-
"""
Test suite for todo_webui.py (read-only web UI).

Direct WSGI application calls with a fake environ (no sockets, py2+py3
deterministic), plus one smoke test of the wsgiref fallback handler.
"""
from __future__ import print_function, unicode_literals

import argparse
import os
import shutil
import sys
import tempfile
import unittest

import todo
import todo_webui


def _ns(**kw):
    # Construct command args with verbose OFF by default (quiet tests).
    kw.setdefault('verbose', False)
    return argparse.Namespace(**kw)


def _environ(path='/', method='GET', query=''):
    return {
        'REQUEST_METHOD': method,
        'PATH_INFO': path,
        'QUERY_STRING': query,
        'wsgi.url_scheme': 'http',
        'SERVER_NAME': '127.0.0.1',
        'SERVER_PORT': '8000',
    }


def _call(environ, app=None):
    """Run the WSGI app; return (status, headers, body_bytes)."""
    captured = {}

    def start_response(status, headers):
        captured['status'] = status
        captured['headers'] = dict(headers)

    if app is None:
        app = todo_webui.application
    body = app(environ, start_response)
    return captured['status'], captured['headers'], b''.join(body)


class TestWebUI(unittest.TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.old_cwd = os.getcwd()
        os.chdir(self.test_dir)

    def tearDown(self):
        os.chdir(self.old_cwd)
        shutil.rmtree(self.test_dir)

    def _add(self, title, description=None):
        args = _ns(title=title, description=description,
                   priority=None, project=None, context=None)
        todo.cmd_add(args)
        with open(todo.TODO_FILE, 'r') as f:
            lines = [l.strip() for l in f if l.strip()]
        return todo._hash_of_line(lines[-1])

    def test_list_page_links_hashed_lines(self):
        self._add('first issue', description='hello')
        self._add('second issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'text/html; charset=utf-8')
        text = body.decode('utf-8')
        self.assertIn('<a href="/show/', text)
        self.assertIn('first issue', text)
        self.assertIn('second issue', text)

    def test_footer_banner_on_every_page(self):
        # GitHub project link banner at the bottom of each page.
        self._add('an issue')
        for path in ('/', '/show/abc', '/show/abc/attachments/x',
                     '/nope', '/show?line=999'):
            status, headers, body = _call(_environ(path))
            text = body.decode('utf-8')
            self.assertIn(
                'href="https://github.com/clach04/issue_tracker_todo.txt"',
                text, 'footer missing on {}'.format(path))
            self.assertIn('class="footer"', text, 'footer missing on {}'.format(path))
            self.assertGreater(text.rindex('class="footer"'),
                               text.rindex('<h1>'),
                               'footer should be near bottom of page')

    def test_list_page_unhashed_line_plain_text(self):
        with open(todo.TODO_FILE, 'a') as f:
            f.write('hand written line without hash <a b>\n')
        status, headers, body = _call(_environ('/'))
        text = body.decode('utf-8')
        self.assertIn('hand written line without hash', text)
        # No link for the unhashed line; the HTML is escaped.
        self.assertNotIn('<a href="/show/', text)

    def test_show_page_renders_description_comments_attachments(self):
        h = self._add('shown issue', description='body text')
        todo.cmd_comment(_ns(identifier=h, text='a comment', verbose=False))
        att_dir = os.path.join(todo.ISSUES_DIR, h, 'attachments')
        os.makedirs(att_dir)
        with open(os.path.join(att_dir, 'log.txt'), 'wb') as f:
            f.write(b'\x00\x01binary')
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('shown issue', text)
        self.assertIn('body text', text)
        self.assertIn('a comment', text)
        self.assertIn('log.txt', text)
        self.assertIn('hash:{}'.format(h), text)
        # Open issue: no closed badge.
        self.assertNotIn('class="badge">closed', text)

    def test_show_page_md_pre_tags_and_scripts(self):
        # Show pages tag markdown blocks for the bootstrap and reference the
        # vendored markdown-it + bootstrap (ADR-0008).
        h = self._add('md issue', description='**bold** text')
        todo.cmd_comment(_ns(identifier=h, text='plain comment', verbose=False))
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('<pre class="md">**bold** text</pre>', text)
        self.assertIn('<pre class="md">plain comment</pre>', text)
        self.assertIn('src="/static/markdown-it-14.1.0.min.js"', text)
        self.assertIn('src="/static/highlight-11.9.0.min.js"', text)
        self.assertIn('src="/static/webui.js?v=', text)
        # Metadata block (hash/index line) is NOT markdown-rendered.
        self.assertIn('<pre>Issue Hash :', text)
        self.assertNotIn('<pre class="md">Issue Hash', text)

    def test_show_page_raw_and_highlighted_todo_line(self):
        # ADR-0010: the show page shows the highlighted todo.txt line
        # (the metadata block above carries the raw line, so the
        # duplicate raw block was removed).
        h = self._add('todo.txt line with (A) priority +proj @ctx',
                      description='desc')
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('<h2>todo.txt line</h2>', text)
        self.assertIn('(A)', text)
        # Highlighted form: span.todotxt wrapper.
        self.assertIn('<span class="todotxt">', text)
        self.assertIn('<pre class="todotxt-line">', text)
        # Only ONE todo.txt line block: the metadata <pre> plus the
        # highlighted one (the duplicate raw block was removed).
        self.assertEqual(text.count('<pre class="todotxt-line">'), 1)
        self.assertNotIn('<pre>2026-11-10 todo.txt line with (A)', text)

    def test_non_md_pages_have_no_scripts(self):
        # Error pages carry no assets; the index carries the todotxt set
        # (highlight.js + bootstrap, no markdown-it) per ADR-0010.
        self._add('an issue')
        status, headers, body = _call(_environ('/'))
        text = body.decode('utf-8')
        self.assertIn('src="/static/highlight-11.9.0.min.js"', text)
        self.assertIn('src="/static/webui.js?v=', text)
        self.assertNotIn('markdown-it', text)
        self.assertNotIn('<pre class="md"', text)
        for path in ('/show/abc', '/nope'):
            status, headers, body = _call(_environ(path))
            text = body.decode('utf-8')
            self.assertNotIn('<script', text, 'script on {}'.format(path))
            self.assertNotIn('<pre class="md"', text,
                             'md block on {}'.format(path))

    def test_index_highlights_todotxt_tokens(self):
        # List lines are wrapped in span.todotxt for the client-side
        # grammar (ADR-0010); hashed lines link to the show page.
        self._add('todo.txt line with (A) priority +proj @ctx')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('<span class="todotxt">', text)
        self.assertIn('(A)', text)
        self.assertIn('+proj', text)
        self.assertIn('@ctx', text)
        self.assertIn('.hljs-todo-pri-a', text)
        self.assertIn('.hljs-todo-hash', text)

    def test_index_done_section_collapsed(self):
        # done.txt is listed under a collapsed <details> with the same
        # grammar (ADR-0010).
        h = self._add('doomed issue')
        todo.cmd_close(_ns(identifier=h, verbose=False))
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('<details><summary>Closed Issues (done.txt)</summary>', text)
        self.assertIn('<span class="todotxt">x 2026-', text)
        self.assertIn('doomed issue', text)
        done_part = text[text.rindex('Closed Issues'):]
        self.assertNotIn('href="/show/', done_part,
                         'done.txt lines should not be links')

    def test_index_done_section_absent_when_empty(self):
        # Fresh dir: no done.txt -> no details section.
        self._add('only issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertNotIn('<details>', text)
        self.assertNotIn('Closed Issues', text)

    def test_index_copy_button_on_hashed_rows(self):
        # ADR-0011 (amended by ADR-0020): copy button per hashed row,
        # always visible; copied text is the hash: token from data-copy.
        h = self._add('copy issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('data-copy="hash:{}"'.format(h), text)
        self.assertIn('class="copy-btn"', text)
        # The copy button is a SIBLING of the row link, not a child
        # (clicking it must not navigate to the show page).
        self.assertIn('</a><span class="copy-btn"', text)
        # Unhashed lines have no copy button.
        with open(todo.TODO_FILE, 'a') as f:
            f.write('\nhand-written line without a hash token\n')
        status, headers, body = _call(_environ('/'))
        text = body.decode('utf-8')
        # The unhashed line has no button; the hashed one does.
        # Count only the button spans (the CSS rule in PAGE_STYLE also
        # contains the string 'copy-btn').
        self.assertEqual(text.count('<span class="copy-btn"'), 1)

    def test_index_copy_button_on_done_rows(self):
        # done.txt rows get a copy button too (closed issues reachable
        # by hash).
        h = self._add('doomed issue')
        todo.cmd_close(_ns(identifier=h, verbose=False))
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        done_part = text[text.rindex('Closed Issues'):]
        self.assertIn('data-copy="hash:{}"'.format(h), done_part)

    def test_show_page_copy_button(self):
        # ADR-0011: copy button next to the metadata block.
        h = self._add('show copy issue')
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('data-copy="hash:{}"'.format(h), text)

    def test_copy_button_nojs_fallback(self):
        # No-JS users: the button is a plain span (always visible; JS
        # only adds the click handler); copied text is still in markup.
        h = self._add('nojs issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        # The span is present in the markup (no-JS styling hides it via
        # CSS display:none, and the JS only adds the click handler).
        self.assertIn('copy-btn', text)
        self.assertIn('data-copy', text)
        # The button label is the copy icon (&#x29C9;), not text.
        self.assertIn('&#x29C9;</span>', text)

    def test_show_page_copy_button_always_visible(self):
        # ADR-0011 as amended by ADR-0020: copy buttons are always
        # visible on all devices, including table rows (no hover-reveal).
        h = self._add('show copy issue')
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('data-copy="hash:{}"'.format(h), text)
        self.assertIn('.copy-btn { display: inline;', text)
        self.assertNotIn('tr .copy-btn { display: none; }', text)
        self.assertNotIn('tr:hover .copy-btn', text)
        self.assertNotIn('copy-btn-always', text)

    def test_index_copy_button_visible_on_list_rows(self):
        # hash:0649b64e: touch devices have no hover, so list-row copy
        # buttons are always visible (ADR-0020 amends ADR-0011).
        self._add('touch copy issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertNotIn('tr:hover .copy-btn', text)
        self.assertNotIn('tr .copy-btn { display: none; }', text)

    def test_index_sortable_headers_and_cells(self):
        # ADR-0020: four columns (Line, Priority, Date, Issue); Priority,
        # Date and Line headers are sortable; Priority/Date cells are
        # emitted empty and filled by webui.js.
        self._add('sortable issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('<th class="sortable" data-sort="index">Line</th>', text)
        self.assertIn('<th class="sortable" data-sort="priority">Priority ', text)
        self.assertIn('<th class="sortable" data-sort="date">Date ', text)
        self.assertIn('<th>Issue</th>', text)
        self.assertIn('<td class="prio"></td><td class="date"></td>'
                      '<td class="issue">', text)
        # Explicit thead/tbody: bare <tr> under <table> is wrapped by the
        # browser, and the old JS table.children scan found zero rows
        # (blank cells, no click handlers, no console errors).
        self.assertIn('</tr></thead><tbody><tr><td>', text)
        self.assertIn('</tbody></table>', text)

    def test_index_done_table_has_sortable_headers(self):
        # ADR-0020: the closed table has its own sortable headers.
        h = self._add('doomed sort issue')
        todo.cmd_close(_ns(identifier=h, verbose=False))
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        done_part = text[text.rindex('Closed Issues'):]
        self.assertIn('<th class="sortable" data-sort="priority">', done_part)
        self.assertIn('<th class="sortable" data-sort="date">', done_part)

    def test_webui_js_has_sorting_code(self):
        # ADR-0020: sorting lives in webui.js (client-side only).
        # webui.js lives next to todo_webui.py, not in the test cwd
        # (py2 __file__ is relative, so use the module's HERE constant).
        js_path = os.path.join(todo_webui.HERE, 'webui.js')
        with open(js_path) as f:
            js = f.read()
        self.assertIn('initSorting', js)
        self.assertIn('data-sort', js)
        self.assertIn('aria-sort', js)
        # Regression: never scan table.children for rows (browsers insert
        # an implicit <tbody>, so children is [tbody] -> zero rows found,
        # blank Priority/Date cells and no click handlers).
        self.assertNotIn('table.children', js)
        self.assertIn('table.rows', js)
        self.assertIn('function dataRows', js)

    def test_bootstrap_script_url_is_content_versioned(self):
        # Regression: a browser kept the old cached webui.js (max-age=3600
        # from before the sort feature) against the new HTML: blank
        # Priority/Date cells, no click handlers, no console error. The
        # script URL now carries a content hash so any edit forces a fetch.
        self._add('versioned script issue')
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        import re
        m = re.search(r'src="/static/webui\.js\?v=([0-9a-f]{8})"', text)
        self.assertIsNotNone(m, 'script URL must carry ?v=<8 hex>')
        expected = todo_webui._bootstrap_version()
        self.assertEqual(m.group(1), expected)
        status, headers, body = _call(_environ('/static/webui.js'))
        self.assertEqual(headers['Cache-Control'], 'no-cache')

    def test_static_serves_markdown_it_and_bootstrap(self):
        status, headers, body = _call(_environ('/static/webui.js'))
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'text/javascript; charset=utf-8')
        self.assertIn('Cache-Control', headers)
        # Unversioned first-party bootstrap must revalidate, or an edit
        # serves stale JS for an hour (blank sort cells, no handlers).
        self.assertEqual(headers['Cache-Control'], 'no-cache')
        self.assertIn('markdown-it', body.decode('utf-8'))
        status, headers, body = _call(
            _environ('/static/markdown-it-14.1.0.min.js'))
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'text/javascript; charset=utf-8')
        self.assertIn('Cache-Control', headers)
        self.assertGreater(len(body), 100000)  # vendored minified library

    def test_static_unknown_asset_404(self):
        # Only the known files are served; no user-controlled filenames.
        status, headers, body = _call(_environ('/static/nope.js'))
        self.assertEqual(status, '404 Not Found')
        status, headers, body = _call(
            _environ('/static/markdown-it-99.9.9.min.js'))
        self.assertEqual(status, '404 Not Found')
        status, headers, body = _call(
            _environ('/static/highlight-99.9.9.min.js'))
        self.assertEqual(status, '404 Not Found')
        # Traversal: regex only matches a single segment, so no '..' path.
        status, headers, body = _call(_environ('/static/..%2Ftodo.py'))
        self.assertEqual(status, '404 Not Found')

    def test_static_serves_highlight_js(self):
        status, headers, body = _call(
            _environ('/static/highlight-11.9.0.min.js'))
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'text/javascript; charset=utf-8')
        self.assertIn('Cache-Control', headers)
        text = body.decode('utf-8')
        self.assertIn('Highlight.js', text)
        self.assertGreater(len(body), 100000)  # vendored minified library

    def test_show_page_has_token_styles(self):
        # Minimal highlight.js token colors are in the page style.
        h = self._add('style issue')
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        self.assertIn('.hljs-keyword', body.decode('utf-8'))

    def test_grammar_class_names_no_double_prefix(self):
        # highlight.js prepends its own classPrefix ("hljs-") to grammar
        # classNames, so grammar modes must use bare names (e.g. "todo-hash"
        # -> emitted as "hljs-todo-hash"). A grammar-level "hljs-" prefix
        # produced "hljs-hljs-todo-..." and styled nothing. Regression test.
        # webui.js lives next to todo_webui.py, not the test cwd.
        js_path = os.path.join(todo_webui.HERE, 'webui.js')
        with open(js_path) as f:
            js = f.read()
        self.assertNotIn("className: 'hljs-", js,
                         'grammar class names must not carry the hljs- '
                         'prefix (highlight.js adds it)')
        self.assertIn("className: 'todo-hash'", js)
        # CSS must match the emitted names (hljs- + grammar name).
        self.assertIn('.hljs-todo-hash', todo_webui.PAGE_STYLE)

    def test_show_page_closed_badge(self):
        h = self._add('closing issue', description='will close')
        todo.cmd_close(_ns(identifier=h, verbose=False))
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('closed', text)
        self.assertIn('will close', text)

    def test_show_page_prefix_resolution(self):
        h = self._add('prefix issue', description='x')
        status, headers, body = _call(_environ('/show/' + h[:4]))
        self.assertEqual(status, '200 OK')
        self.assertIn('prefix issue', body.decode('utf-8'))

    def test_show_page_ambiguous_prefix_404(self):
        h1 = self._add('alpha issue', description='x')
        h2 = self._add('bravo issue', description='x')
        # Find a shared prefix that is ambiguous between the two hashes.
        i = 0
        while i < min(len(h1), len(h2)) and h1[i] == h2[i]:
            i += 1
        if i == 0:
            self.skipTest('hashes share no common prefix (no ambiguity possible)')
        prefix = h1[:i]
        status, headers, body = _call(_environ('/show/' + prefix))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('Ambiguous', body.decode('utf-8'))

    def test_show_page_unknown_hash_404(self):
        status, headers, body = _call(_environ('/show/zzzzzzzz'))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('No issue found', body.decode('utf-8'))

    def test_show_page_unknown_hash_404_with_populated_store(self):
        # Regression (py2): the unknown-hash path only PRINTS once the store
        # has an issue (title matching runs); todo.py's _print_encoded writes
        # UTF-8 bytes on py2, which io.StringIO rejected -> 500 instead of
        # 404. An empty store never reaches the print, which is why the test
        # above missed it.
        self._add('present issue', description='x')
        status, headers, body = _call(_environ('/show/hash:11111111'))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('No issue found', body.decode('utf-8'))

    def test_show_page_ambiguous_prefix_404_with_populated_store(self):
        # Same py2 capture bug on the ambiguity path (two printed lines).
        h1 = self._add('alpha issue', description='x')
        h2 = self._add('bravo issue', description='x')
        i = 0
        while i < min(len(h1), len(h2)) and h1[i] == h2[i]:
            i += 1
        if i == 0:
            self.skipTest('hashes share no common prefix (no ambiguity possible)')
        status, headers, body = _call(_environ('/show/' + h1[:i]))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('Ambiguous', body.decode('utf-8'))

    def test_show_by_line_number(self):
        h = self._add('line issue', description='x')
        status, headers, body = _call(_environ('/show', query='line=1'))
        self.assertEqual(status, '200 OK')
        self.assertIn('line issue', body.decode('utf-8'))

    def test_show_by_line_out_of_range_404(self):
        self._add('only issue', description='x')
        status, headers, body = _call(_environ('/show', query='line=99'))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('out of range', body.decode('utf-8'))

    def test_show_by_line_rejects_non_digits(self):
        status, headers, body = _call(_environ('/show', query='line=abc'))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('all digits', body.decode('utf-8'))

    def test_show_by_line_closed_issue_not_resolvable(self):
        h = self._add('closed line issue', description='x')
        todo.cmd_close(_ns(identifier=h, verbose=False))
        status, headers, body = _call(_environ('/show', query='line=1'))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('out of range', body.decode('utf-8'))

    def test_attachment_serving_bytes(self):
        h = self._add('att issue', description='x')
        att_dir = os.path.join(todo.ISSUES_DIR, h, 'attachments')
        os.makedirs(att_dir)
        with open(os.path.join(att_dir, 'data.bin'), 'wb') as f:
            f.write(b'\x00\x01\x02')
        status, headers, body = _call(
            _environ('/show/{}/attachments/data.bin'.format(h)))
        self.assertEqual(status, '200 OK')
        self.assertEqual(headers['Content-Type'], 'application/octet-stream')
        self.assertEqual(body, b'\x00\x01\x02')

    def test_attachment_traversal_rejected(self):
        h = self._add('trav issue', description='x')
        att_dir = os.path.join(todo.ISSUES_DIR, h, 'attachments')
        os.makedirs(att_dir)
        with open(os.path.join(att_dir, 'ok.txt'), 'wb') as f:
            f.write(b'ok')
        for path in ('/show/{}/attachments/..%2F..%2Ftodo.txt'.format(h),
                     '/show/{}/attachments/../../todo.txt'.format(h)):
            status, headers, body = _call(_environ(path))
            self.assertEqual(status, '404 Not Found')
            self.assertIn('outside', body.decode('utf-8'))

    def test_attachment_missing_404(self):
        h = self._add('noatt issue', description='x')
        att_dir = os.path.join(todo.ISSUES_DIR, h, 'attachments')
        os.makedirs(att_dir)
        status, headers, body = _call(
            _environ('/show/{}/attachments/nope.txt'.format(h)))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('nope.txt', body.decode('utf-8'))

    def test_attachment_no_attachments_dir_404(self):
        h = self._add('nodir issue', description='x')
        status, headers, body = _call(
            _environ('/show/{}/attachments/anything.txt'.format(h)))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('No attachments for hash:{}'.format(h),
                      body.decode('utf-8'))

    def test_unknown_path_404(self):
        status, headers, body = _call(_environ('/nope'))
        self.assertEqual(status, '404 Not Found')
        self.assertIn('Unknown path', body.decode('utf-8'))

    def test_post_method_405(self):
        status, headers, body = _call(_environ('/', method='POST'))
        self.assertEqual(status, '405 Method Not Allowed')

    def test_show_escaped_html_no_injection(self):
        h = self._add('escape issue', description='<script>alert(1)</script>')
        status, headers, body = _call(_environ('/show/' + h))
        text = body.decode('utf-8')
        self.assertIn('&lt;script&gt;', text)
        self.assertNotIn('<script>', text)

    def test_wsgiref_fallback_smoke(self):
        # wsgiref fallback handler (ADR-0007): real server on a thread,
        # one socket request, then shut down. Skipped if binding is
        # unavailable (e.g. sandboxed network).
        from wsgiref.simple_server import make_server
        try:
            httpd = make_server('127.0.0.1', 0, todo_webui.application)
        except OSError:
            self.skipTest('cannot bind a socket in this environment')
        import threading
        t = threading.Thread(target=httpd.serve_forever)
        t.daemon = True
        t.start()
        try:
            port = httpd.server_address[1]
            try:
                from urllib.request import urlopen
            except ImportError:
                from urllib2 import urlopen
            response = urlopen('http://127.0.0.1:{}/'.format(port))
            page = response.read().decode('utf-8')
            # py2 addinfourl has no .status; getcode() works on both.
            self.assertEqual(response.getcode(), 200)
            self.assertIn('<h1>Open Issues</h1>', page)
        finally:
            httpd.shutdown()
            httpd.server_close()
            t.join()


# ----------------------------------------------------------------------
# hash:272dcbb2: make_app() factory for embedding in another WSGI app
# ----------------------------------------------------------------------

class _RecordingLock(object):
    # Lock-like stand-in: records acquire/release, delegates to an RLock.
    def __init__(self):
        self.events = []
        self._inner = todo_webui.DEFAULT_LOCK

    def acquire(self, *a, **kw):
        self.events.append('acquire')
        return self._inner.acquire(*a, **kw)

    def release(self):
        self.events.append('release')
        return self._inner.release()

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()
        return False


class TestMakeApp(unittest.TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.old_cwd = os.getcwd()
        os.chdir(self.test_dir)
        self._old = (todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR)
        self._old_env = (os.environ.get('TODO_TRACKER_DIR'),
                         os.environ.get('TODO_FILE'))
        os.environ.pop('TODO_TRACKER_DIR', None)
        os.environ.pop('TODO_FILE', None)
        self.store = os.path.join(self.test_dir, 'store')
        os.makedirs(self.store)

    def tearDown(self):
        todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR = self._old
        for name, value in (('TODO_TRACKER_DIR', self._old_env[0]),
                            ('TODO_FILE', self._old_env[1])):
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        os.chdir(self.old_cwd)
        shutil.rmtree(self.test_dir)

    def _add_in_store(self, title):
        # Add an issue into self.store without relying on cwd: pin the
        # store through todo.apply_store, then restore.
        saved = (todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR)
        try:
            todo.apply_store(dir_value=self.store)
            todo.cmd_add(_ns(title=title, description='body text',
                             priority=None, project=None, context=None))
            with open(todo.TODO_FILE, 'r') as f:
                lines = [l.strip() for l in f if l.strip()]
            return todo._hash_of_line(lines[-1])
        finally:
            todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR = saved

    def _environ_with_prefix(self, prefix, path='/', method='GET', query=''):
        env = _environ(path, method=method, query=query)
        env['SCRIPT_NAME'] = prefix
        return env

    def test_store_pinned_per_request_and_restored(self):
        # The factory pins its own store; cwd (and the todo globals) must
        # not decide which store is read.
        h = self._add_in_store('pinned store issue')
        before = (todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR)
        app = todo_webui.make_app(store=self.store)
        status, headers, body = _call(_environ('/'), app=app)
        self.assertEqual(status, '200 OK')
        self.assertIn('pinned store issue', body.decode('utf-8'))
        status, headers, body = _call(_environ('/show/' + h), app=app)
        self.assertEqual(status, '200 OK')
        self.assertIn('body text', body.decode('utf-8'))
        # Globals restored after each request (shared todo module).
        self.assertEqual((todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR),
                         before)

    def test_store_dict_form(self):
        # store={'dir': ..., 'file': ...} maps to apply_store kwargs.
        self._add_in_store('dict store issue')
        app = todo_webui.make_app(
            store={'dir': self.store, 'file': 'todo.txt'})
        status, headers, body = _call(_environ('/'), app=app)
        self.assertEqual(status, '200 OK')
        self.assertIn('dict store issue', body.decode('utf-8'))

    def test_links_prefixed_from_script_name(self):
        # Mounted at /tracker/: every generated link and asset URL carries
        # the prefix, so the browser stays inside the mount point.
        h = self._add_in_store('prefixed issue')
        att_dir = os.path.join(self.store, '.issues', h, 'attachments')
        os.makedirs(att_dir)
        with open(os.path.join(att_dir, 'log.txt'), 'wb') as f:
            f.write(b'x')
        app = todo_webui.make_app(store=self.store)
        status, headers, body = _call(
            self._environ_with_prefix('/tracker', '/'), app=app)
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('href="/tracker/show/{}"'.format(h), text)
        self.assertNotIn('href="/show/', text)
        self.assertIn('src="/tracker/static/webui.js?v=', text)
        self.assertIn('src="/tracker/static/highlight-', text)
        status, headers, body = _call(
            self._environ_with_prefix('/tracker', '/show/' + h), app=app)
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('href="/tracker/show/{}/attachments/log.txt"'.format(h),
                      text)
        self.assertIn('href="/tracker/"', text)
        self.assertIn('src="/tracker/static/markdown-it-', text)
        self.assertNotIn('href="/"', text)
        self.assertNotIn('href="/show/', text)

    def test_path_info_with_mount_point_stripped(self):
        # A mount that leaves SCRIPT_NAME in PATH_INFO still routes.
        self._add_in_store('full path issue')
        app = todo_webui.make_app(store=self.store)
        status, headers, body = _call(
            self._environ_with_prefix('/tracker', '/tracker/'), app=app)
        self.assertEqual(status, '200 OK')
        self.assertIn('full path issue', body.decode('utf-8'))
        status, headers, body = _call(
            self._environ_with_prefix('/tracker',
                                      '/tracker/static/webui.js'), app=app)
        self.assertEqual(status, '200 OK')

    def test_script_name_trailing_slash_tolerated(self):
        self._add_in_store('trailing slash issue')
        app = todo_webui.make_app(store=self.store)
        status, headers, body = _call(
            self._environ_with_prefix('/tracker/', '/'), app=app)
        self.assertEqual(status, '200 OK')
        text = body.decode('utf-8')
        self.assertIn('href="/tracker/show/', text)
        self.assertNotIn('href="/tracker//show/', text)

    def test_requests_serialized_through_caller_lock(self):
        self._add_in_store('locked issue')
        lock = _RecordingLock()
        app = todo_webui.make_app(store=self.store, lock=lock)
        status, headers, body = _call(_environ('/'), app=app)
        self.assertEqual(status, '200 OK')
        self.assertEqual(lock.events, ['acquire', 'release'])
        # The lock is released even when dispatch raises.
        def boom(*a):
            raise RuntimeError('boom')
        app_bad = todo_webui.make_app(store=self.store, lock=lock,
                                      todo_module=todo)
        app_bad.todo = boom
        status, headers, body = _call(_environ('/'), app=app_bad)
        self.assertEqual(status, '500 Internal Server Error')
        self.assertEqual(lock.events, ['acquire', 'release',
                                       'acquire', 'release'])

    def test_assets_bootstrap_only_script_set(self):
        # assets='bootstrap': webui.js alone on every page; no markdown-it
        # or highlight.js script tags (the host does not serve them).
        h = self._add_in_store('bootstrap issue')
        app = todo_webui.make_app(store=self.store,
                                  assets=todo_webui.ASSETS_BOOTSTRAP)
        for path in ('/', '/show/' + h):
            status, headers, body = _call(_environ(path), app=app)
            self.assertEqual(status, '200 OK', path)
            text = body.decode('utf-8')
            self.assertIn('src="/static/webui.js?v=', text)
            self.assertNotIn('markdown-it', text)
            self.assertNotIn('highlight-', text)
            self.assertEqual(text.count('<script'), 1,
                             'bootstrap set must emit one script on ' + path)
        # Error pages stay script-free.
        status, headers, body = _call(_environ('/nope'), app=app)
        self.assertNotIn('<script', body.decode('utf-8'))

    def test_assets_full_is_standalone_default(self):
        h = self._add_in_store('full asset issue')
        app = todo_webui.make_app(store=self.store)
        status, headers, body = _call(_environ('/show/' + h), app=app)
        text = body.decode('utf-8')
        self.assertIn('src="/static/markdown-it-14.1.0.min.js"', text)
        self.assertIn('src="/static/highlight-11.9.0.min.js"', text)
        self.assertIn('src="/static/webui.js?v=', text)
        # Module-level application keeps the standalone behavior.
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')

    def test_todo_module_argument_used(self):
        # The factory reads through the supplied module object.
        self._add_in_store('module issue')
        calls = []

        class _Proxy(object):
            def __getattr__(self, name):
                calls.append(name)
                return getattr(todo, name)

        app = todo_webui.make_app(store=self.store, todo_module=_Proxy())
        status, headers, body = _call(_environ('/'), app=app)
        self.assertEqual(status, '200 OK')
        self.assertIn('module issue', body.decode('utf-8'))
        self.assertIn('apply_store', calls)
        self.assertIn('TODO_FILE', calls)

    def test_bad_arguments_fail_fast(self):
        with self.assertRaises(AssertionError):
            todo_webui.make_app(todo_module=object())
        with self.assertRaises(AssertionError):
            todo_webui.make_app(lock=object())
        with self.assertRaises(AssertionError):
            todo_webui.make_app(assets='nope')
        with self.assertRaises(AssertionError):
            todo_webui.make_app(store={'dir': '.', 'bogus': 1})

    def test_unknown_path_prefixed_404(self):
        app = todo_webui.make_app(store=self.store)
        status, headers, body = _call(
            self._environ_with_prefix('/tracker', '/nope'), app=app)
        self.assertEqual(status, '404 Not Found')
        self.assertIn('Unknown path', body.decode('utf-8'))


# ----------------------------------------------------------------------
# ADR-0017: configurable store location (--dir / --file, env vars)
# ----------------------------------------------------------------------

class TestStoreLocation(unittest.TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.old_cwd = os.getcwd()
        os.chdir(self.test_dir)
        self._old = (todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR)
        self._old_env = (os.environ.get('TODO_TRACKER_DIR'),
                         os.environ.get('TODO_FILE'))
        os.environ.pop('TODO_TRACKER_DIR', None)
        os.environ.pop('TODO_FILE', None)

    def tearDown(self):
        todo.TODO_FILE, todo.DONE_FILE, todo.ISSUES_DIR = self._old
        for name, value in (('TODO_TRACKER_DIR', self._old_env[0]),
                            ('TODO_FILE', self._old_env[1])):
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        os.chdir(self.old_cwd)
        shutil.rmtree(self.test_dir)

    def test_main_applies_store_flags(self):
        # main() would block on serve_forever; instead call the same
        # precedence helper the CLI path uses, then hit the WSGI app.
        store = os.path.join(self.test_dir, 'store')
        todo.apply_store(dir_value=store)
        args = _ns(title='relocated issue', description=None,
                   priority=None, project=None, context=None)
        todo.cmd_add(args)
        with open(todo.TODO_FILE, 'r') as f:
            lines = [l.strip() for l in f if l.strip()]
        h = todo._hash_of_line(lines[-1])
        self.assertTrue(os.path.exists(os.path.join(store, 'todo.txt')))
        # The web UI resolves through the constants, so it sees the store
        # the same way main() would have set it up.
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        self.assertIn('relocated issue', body.decode('utf-8'))
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')
        self.assertIn('relocated issue', body.decode('utf-8'))

    def test_file_full_path_bundle(self):
        store = os.path.join(self.test_dir, 'store')
        todo.apply_store(file_value=os.path.join(store, 'issues.txt'))
        args = _ns(title='named index issue', description=None,
                   priority=None, project=None, context=None)
        todo.cmd_add(args)
        with open(todo.TODO_FILE, 'r') as f:
            lines = [l.strip() for l in f if l.strip()]
        h = todo._hash_of_line(lines[-1])
        self.assertTrue(os.path.exists(os.path.join(store, 'issues.txt')))
        self.assertTrue(os.path.isdir(os.path.join(store, '.issues')))
        status, headers, body = _call(_environ('/'))
        self.assertEqual(status, '200 OK')
        self.assertIn('named index issue', body.decode('utf-8'))
        status, headers, body = _call(_environ('/show/' + h))
        self.assertEqual(status, '200 OK')


if __name__ == '__main__':
    unittest.main()
