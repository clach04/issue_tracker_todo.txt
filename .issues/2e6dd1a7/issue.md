Web UI should have clickable links for done.txt hashes like todo.txt

todo.txt rows on / link the whole line to /show/<hash>; done.txt rows
(the collapsed Closed Issues table) render text + copy button only.
/show/<hash> already resolves closed issues (done.txt fallback, closed
badge), so the target exists.

Behavior change (approved in grill-ask session 2026-12-29):
  old rule: _done_section() emits no links; test_webui.py:206 asserts
            'done.txt lines should not be links'.
  new rule: a hashed done.txt row links the whole line to
            {prefix}/show/<hash>, copy button sibling outside the link,
            identical markup to todo.txt rows. Unhashed done.txt lines
            stay plain text.
  breaks: no repo data line changes hash resolution; only the UI markup
          and the one test asserting no links. Repo scan: done.txt 42
          lines, 42 hashed, 0 unhashed; todo.txt 34 lines, 34 hashed.

Reproducer (old-vs-new scan; run from repo root):
  python3 - <<'EOF'
  import re, todo, todo_webui
  def call(path):
      env={'REQUEST_METHOD':'GET','PATH_INFO':path,'QUERY_STRING':'',
           'wsgi.url_scheme':'http','SERVER_NAME':'127.0.0.1',
           'SERVER_PORT':'8000'}
      c={}
      body=b''.join(todo_webui.application(
          env, lambda s,h: c.update(status=s)))
      return c['status'], body.decode('utf-8')
  st,html=call('/')
  done_part=html[html.rindex('Closed Issues'):]
  rows=re.findall(r'<td class="issue">(.*?)</td>', done_part, re.S)
  lines=[l.strip() for l in open('done.txt') if l.strip()]
  print('done.txt lines:', len(lines), 'done rows:', len(rows))
  print('linked rows:', sum(1 for r in rows
                            if r.startswith('<a href="/show/')))
  bad=[]
  for h in [todo._hash_of_line(l) for l in lines]:
      s,_=call('/show/'+h)
      if s!='200 OK': bad.append((h,s))
  print('show 200 for all done hashes:', not bad, bad[:5])
  EOF

  Result before: linked rows 0. Result after: done.txt lines 42, done
  rows 42, linked rows 42, show 200 for all done hashes True.

Progress (2026-12-29 06:40 UTC):
- todo_webui.py: _done_section(prefix) now wraps hashed rows in
  <a href="{prefix}/show/{hash}">...</a> with the copy button as a
  sibling; unhashed rows plain text; comment updated (no ADR: reversible,
  no trade-off).
- test_webui.py: flipped test_index_done_section_collapsed to assert
  links; added test_index_done_section_unhashed_line_not_linked; extended
  the mount-prefix test to cover done.txt links.
- Tests: python3 -m unittest test_webui -> Ran 61, OK (skipped=1).
  python3 -m unittest test_todo test_webui test_helpers
  test_env_isolation -> Ran 251, OK (skipped=2).

Closed 2026-12-29: fixed. Hashed done.txt rows on / are whole-line links
to /show/<hash> (closed badge shown by the existing show page); copy
button stays outside the link; unhashed lines unlinked. Verified by the
reproducer above (0 -> 42 linked rows, all 42 targets 200) and the full
suite (251 OK). Spawned: none.
