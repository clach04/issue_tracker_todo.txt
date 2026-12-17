# -*- coding: utf-8 -*-
"""Regression guard: test runs must not write into a real store.

hash:0f6a64dc: with TODO_TRACKER_DIR set (codgent exports it), the old
todo.py applied it at import time into module globals and the test
suites wrote into the real store. ADR-0021 removed the globals; this
test spawns each previously leaking class in a child process with
TODO_TRACKER_DIR pointing at a fresh sentinel dir and asserts the
sentinel stays empty.

Each child runs ONE test class, never this module, so there is no
recursion. py2/py3 stdlib only.
"""
from __future__ import print_function, unicode_literals

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))

# Classes measured leaking before the fix (one test class per child).
LEAKING_CLASSES = (
    'test_webui.TestWebUI',
    'test_todo.TestLocalIssueTracker',
    'test_todo.TestGfmImport',
    'test_todo.TestEncoding',
)


def _sentinel_entries(path):
    """Every path under the sentinel dir (relative), sorted."""
    found = []
    for root, dirs, files in os.walk(path):
        for name in dirs + files:
            found.append(os.path.relpath(os.path.join(root, name), path))
    return sorted(found)


class TestEnvIsolation(unittest.TestCase):

    def _run_class_under_sentinel(self, class_name):
        sentinel = tempfile.mkdtemp()
        try:
            env = dict(os.environ)
            env['TODO_TRACKER_DIR'] = sentinel
            env.pop('TODO_FILE', None)
            env['PYTHONPATH'] = HERE + os.pathsep + env.get('PYTHONPATH', '')
            child = subprocess.Popen(
                [sys.executable, '-m', 'unittest', class_name],
                cwd=HERE, env=env,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, err = child.communicate()
            if sys.version_info[0] >= 3:
                out = out.decode('utf-8', 'replace')
                err = err.decode('utf-8', 'replace')
            self.assertEqual(child.returncode, 0,
                             '{} failed under sentinel env:\n{}\n{}'.format(
                                 class_name, out, err))
            leaked = _sentinel_entries(sentinel)
            self.assertEqual(
                leaked, [],
                '{} wrote into TODO_TRACKER_DIR={} : {}'.format(
                    class_name, sentinel, leaked))
        finally:
            shutil.rmtree(sentinel, ignore_errors=True)

    def test_webui_class_writes_nothing_to_env_store(self):
        self._run_class_under_sentinel('test_webui.TestWebUI')

    def test_local_issue_tracker_class_writes_nothing_to_env_store(self):
        self._run_class_under_sentinel('test_todo.TestLocalIssueTracker')

    def test_gfm_import_class_writes_nothing_to_env_store(self):
        self._run_class_under_sentinel('test_todo.TestGfmImport')

    def test_encoding_class_writes_nothing_to_env_store(self):
        self._run_class_under_sentinel('test_todo.TestEncoding')


if __name__ == '__main__':
    unittest.main()
