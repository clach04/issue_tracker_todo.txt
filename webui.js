/* webui.js - client-side markdown rendering for the issue tracker web UI.
 *
 * Progressive enhancement (ADR-0008): the server sends HTML-escaped <pre>
 * blocks as the no-JS fallback; this script upgrades each one to rendered
 * markdown. Vendored markdown-it 14.1.0 served from /static/.
 *
 * Policy (ADR-0008):
 *   - html: false  - all raw HTML (e.g. <hash>, <date> placeholders) is
 *     escaped, never rendered as markup.
 *   - linkify: false - no autolink detection.
 *   - links: http/https/mailto schemes only; anything else renders as
 *     plain text.
 */
(function () {
  'use strict';

  /* ADR-0010: custom todo.txt/done.txt grammar (part 2 of hash:0a7d7e68).
   * Token set: priority (A)/(B)/(C) traffic-light, completion date, x
   * completion mark (done.txt), hash: token (special color), generic
   * key:value, +project, @context, bare URLs. Order matters: URL before
   * key:value (https: would match), hash: before key:value.
   */
  function registerTodotxt(hljs) {
    var URL = {className: 'todo-url', begin: /https?:\/\/[^\s)]+/};
    var HASH = {className: 'todo-hash', begin: /\bhash:[0-9a-f]{8}\b/};
    var DATE = {className: 'todo-date', begin: /\b\d{4}-\d{2}-\d{2}\b/};
    var PROJECT = {className: 'todo-project', begin: /\B\+[a-z0-9_-]+/};
    var CONTEXT = {className: 'todo-context', begin: /\B@[a-z0-9_-]+/};
    var KEYVAL = {className: 'todo-keyval',
                  begin: /\b[a-z][a-z0-9_-]*:[a-z0-9][^\s]*/i};
    return {
      name: 'todo.txt',
      contains: [
        {className: 'todo-x', begin: /^x\s/, relevance: 0},
        {className: 'todo-pri-a', begin: /\(A\)/, relevance: 0},
        {className: 'todo-pri-b', begin: /\(B\)/, relevance: 0},
        {className: 'todo-pri-c', begin: /\(C\)/, relevance: 0},
        URL,
        HASH,
        DATE,
        PROJECT,
        CONTEXT,
        KEYVAL
      ]
    };
  }

  function renderTodotxt() {
    if (!window.hljs) {
      return; // fallback: server-sent escaped text stays
    }
    if (window.hljs.getLanguage('todotxt') === undefined) {
      window.hljs.registerLanguage('todotxt', registerTodotxt);
    }
    var spans = document.querySelectorAll('span.todotxt');
    for (var i = 0; i < spans.length; i++) {
      var el = spans[i];
      el.innerHTML = window.hljs.highlight(el.textContent,
                                           {language: 'todotxt'}).value;
    }
  }

  function renderMarkdown() {
    var MarkdownIt = window.markdownit;
    if (!MarkdownIt) {
      return; // fallback: server-sent escaped <pre> blocks remain
    }
    var md = MarkdownIt({
      html: false,
      linkify: false,
      breaks: false,
      // ADR-0009: highlight tagged code fences via vendored highlight.js.
      // Known language -> highlighted HTML (markdown-it wraps it verbatim).
      // Unknown or missing language -> empty string, markdown-it escapes
      // the code as plain text. No autodetection.
      highlight: function (code, lang) {
        if (window.hljs && lang && window.hljs.getLanguage(lang)) {
          return window.hljs.highlight(code, {language: lang}).value;
        }
        return '';
      }
    });
    // ADR-0008: override the default validateLink (which also allows ftp:,
    // data:, and file:). Only http/https/mailto are allowed; anything else
    // is not a link token and renders as escaped plain text.
    md.validateLink = function (url) {
      var str = url.trim().toLowerCase();
      return str.indexOf('http:') === 0 ||
             str.indexOf('https:') === 0 ||
             str.indexOf('mailto:') === 0;
    };
    var blocks = document.querySelectorAll('pre.md');
    for (var i = 0; i < blocks.length; i++) {
      var el = blocks[i];
      var div = document.createElement('div');
      div.className = 'md';
      div.innerHTML = md.render(el.textContent);
      el.parentNode.replaceChild(div, el);
    }
  }

  /* ADR-0011: copy-to-clipboard. Copied text is the hash: token from
   * the button's data-copy attribute. Chain: navigator.clipboard
   * (secure contexts only), then hidden textarea + execCommand('copy')
   * (plain http:// LAN origins), then window.prompt as last resort.
   * Feedback: button text changes to 'copied' for ~1s.
   */
  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        done(true);
      }, function () {
        copyViaExecCommand(text, done);
      });
      return;
    }
    copyViaExecCommand(text, done);
  }

  function copyViaExecCommand(text, done) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try {
      ok = document.execCommand('copy');
    } catch (e) {
      ok = false;
    }
    document.body.removeChild(ta);
    if (!ok) {
      window.prompt('Copy the hash token:', text);
    }
    done(ok);
  }

  function addCopyButtons() {
    var buttons = document.querySelectorAll('.copy-btn');
    var ICON = '\u29C9'; // copy icon (&#x29C9;)
    for (var i = 0; i < buttons.length; i++) {
      var btn = buttons[i];
      btn.addEventListener('click', function (event) {
        // ADR-0011: the button is a sibling of the row link, not a child,
        // but stop propagation anyway so a click never navigates.
        event.stopPropagation();
        event.preventDefault();
        var self = event.currentTarget;
        var text = self.getAttribute('data-copy');
        if (!text) {
          return;
        }
        copyText(text, function (ok) {
          self.textContent = ok ? '\u2705' : '\u274C'; // check / cross
          self.className = 'copy-btn' + (ok ? ' copied' : '');
          setTimeout(function () {
            self.textContent = ICON;
            self.className = 'copy-btn';
          }, 1000);
        });
      });
    }
  }

  /* ADR-0020: client-side list sorting. The server emits empty Priority
   * and Date cells; this script parses each row's todo.txt text (naive
   * first-token scan, including the archived x <date> prefix), fills the
   * cells, and reorders rows in place. No HTTP after load; the Index
   * file is never touched. Keys match the CLI (ADR-0004): missing-key
   * rows stay last even when reversed, ties keep Index order.
   */
  var DATE_TOKEN_RE = /^\d{4}-\d{2}-\d{2}$/;
  var PRIO_TOKEN_RE = /^\([A-Z]\)$/;

  function rowTokens(row) {
    // Read the todo.txt text only: the cell also holds the copy-button
    // glyph, which must not leak into the token scan.
    var span = row.querySelector('span.todotxt');
    var text = span ? span.textContent : '';
    return text.split(/\s+/);
  }

  function firstToken(tokens, re) {
    for (var i = 0; i < tokens.length; i++) {
      if (re.test(tokens[i])) {
        return tokens[i];
      }
    }
    return null;
  }

  function fillSortCells(row) {
    var tokens = rowTokens(row);
    var prio = firstToken(tokens, PRIO_TOKEN_RE);
    var date = firstToken(tokens, DATE_TOKEN_RE);
    var prioCell = row.querySelector('.prio');
    var dateCell = row.querySelector('.date');
    if (prioCell) {
      prioCell.textContent = prio || '';
    }
    if (dateCell) {
      dateCell.textContent = date || '';
    }
    row._sortPrio = prio;
    row._sortDate = date;
  }

  function clearSortHeaders(table) {
    var ths = table.querySelectorAll('th.sortable');
    for (var i = 0; i < ths.length; i++) {
      ths[i].removeAttribute('aria-sort');
      var arrow = ths[i].querySelector('.sort-arrow');
      if (arrow) {
        arrow.textContent = '';
      }
    }
  }

  function dataRows(table) {
    // The browser inserts a <tbody> around bare <tr> rows, so scanning
    // direct children yields the tbody, not the rows. Use table.rows and
    // skip header rows (those containing <th>).
    var rows = [];
    var all = table.rows;
    for (var i = 0; i < all.length; i++) {
      var row = all[i];
      if (row.querySelector('th')) {
        continue;
      }
      rows.push(row);
    }
    return rows;
  }

  function sortTable(table, key, dir) {
    var rows = dataRows(table);
    var body = rows.length ? rows[0].parentNode : table;
    if (key === 'index') {
      rows.sort(function (a, b) {
        return a._sortIndex - b._sortIndex;
      });
    } else {
      var prop = key === 'priority' ? '_sortPrio' : '_sortDate';
      var sortable = [];
      var bucket = [];
      for (var j = 0; j < rows.length; j++) {
        var row = rows[j];
        if (row[prop] === null || row[prop] === undefined) {
          bucket.push(row);
        } else {
          sortable.push(row);
        }
      }
      sortable.sort(function (a, b) {
        var av = a[prop];
        var bv = b[prop];
        if (av < bv) {
          return dir === 'descending' ? 1 : -1;
        }
        if (av > bv) {
          return dir === 'descending' ? -1 : 1;
        }
        return a._sortIndex - b._sortIndex;
      });
      rows = sortable.concat(bucket);
    }
    for (var k = 0; k < rows.length; k++) {
      body.appendChild(rows[k]);
    }
    clearSortHeaders(table);
    if (key !== 'index') {
      var ths = table.querySelectorAll('th.sortable');
      for (var m = 0; m < ths.length; m++) {
        if (ths[m].getAttribute('data-sort') === key) {
          ths[m].setAttribute('aria-sort', dir);
          var arrow = ths[m].querySelector('.sort-arrow');
          if (arrow) {
            arrow.textContent = dir === 'ascending' ? ' ^' : ' v';
          }
        }
      }
    }
  }

  function initSortTable(table) {
    var rows = dataRows(table);
    for (var j = 0; j < rows.length; j++) {
      rows[j]._sortIndex = j;
      fillSortCells(rows[j]);
    }
    var ths = table.querySelectorAll('th.sortable');
    for (var k = 0; k < ths.length; k++) {
      (function (th) {
        th.addEventListener('click', function () {
          var key = th.getAttribute('data-sort');
          if (key === 'index') {
            sortTable(table, 'index', null);
            return;
          }
          var current = th.getAttribute('aria-sort');
          if (!current) {
            sortTable(table, key, 'ascending');
          } else if (current === 'ascending') {
            sortTable(table, key, 'descending');
          } else {
            sortTable(table, 'index', null);
          }
        });
      }(ths[k]));
    }
  }

  function initSorting() {
    var tables = document.querySelectorAll('table.issues');
    for (var i = 0; i < tables.length; i++) {
      initSortTable(tables[i]);
    }
  }

  function renderAll() {
    renderTodotxt();
    renderMarkdown();
    addCopyButtons();
    initSorting();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', renderAll);
  } else {
    renderAll();
  }
}());
