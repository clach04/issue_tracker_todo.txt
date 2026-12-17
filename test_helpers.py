# -*- coding: utf-8 -*-
"""Shared test base for test_todo.py / test_webui.py (py2/py3, stdlib only).

ADR-0021: todo.py has no store globals. Every test class that touches a
store gets a fresh tempdir todo.Store; TODO_TRACKER_DIR / TODO_FILE are
saved and cleared in setUp so a shell that exports them (codgent does)
cannot redirect test writes into a real store. Restored in tearDown.

Not named test_*.py on purpose: unittest discovery must not collect it.
"""
from __future__ import print_function, unicode_literals

import os
import shutil
import tempfile
import unittest

import todo

STORE_ENV_VARS = ('TODO_TRACKER_DIR', 'TODO_FILE')


class StoreTestCase(unittest.TestCase):
    """TestCase with a fresh absolute tempdir todo.Store as self.store."""

    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.old_cwd = os.getcwd()
        os.chdir(self.test_dir)
        self._old_store_env = dict(
            (name, os.environ.get(name)) for name in STORE_ENV_VARS)
        for name in STORE_ENV_VARS:
            os.environ.pop(name, None)
        # Absolute paths: tests may chdir; the store must not follow.
        self.store = todo.Store(os.path.join(self.test_dir, 'todo.txt'),
                                os.path.join(self.test_dir, 'done.txt'),
                                os.path.join(self.test_dir, '.issues'))

    def tearDown(self):
        for name, value in self._old_store_env.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        os.chdir(self.old_cwd)
        shutil.rmtree(self.test_dir)


def assert_todo_error(testcase, fn):
    """Run fn; assert it raises todo.TodoError; return its message text.

    ADR-0022: cmd_* raise TodoError (the message already carries the
    'Error: ' prefix) instead of printing to stderr and calling
    sys.exit(1). The CLI boundary (main) prints it and exits 1.
    """
    try:
        fn()
    except todo.TodoError as e:
        return e.msg
    testcase.fail('expected todo.TodoError, nothing was raised')
