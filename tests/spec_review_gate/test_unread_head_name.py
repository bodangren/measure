"""A result file name that is not UTF-8 must give a PREREQ FAIL line, not a traceback."""

import os
import unittest

import test_prereq as base


class UnreadHeadNameTest(unittest.TestCase):
    def setUp(self):
        self.repo = base.PrereqTest()
        self.addCleanup(self.repo.doCleanups)
        self.repo.setUp()
        self.repo.all_reviews(self.repo.head1)
        self.folder = self.repo.tmp / 'measure' / 'runs' / base.TRACK

    def test_non_utf8_name_of_broken_head_file_gives_a_verdict_line(self):
        name = os.fsdecode(b'review-b-' + self.repo.head1[:7].encode() + b'\xff.json')
        (self.folder / name).write_text('{', encoding='utf-8')
        code, line, _report = self.repo.run_prereq(env=self.repo.passing_gates())
        self.assertEqual(code, 2, line)
        self.assertTrue(line.startswith('PREREQ FAIL: '), line)
        self.assertIn('not UTF-8', line)
        self.assertIn('review-b', line)
        self.assertNotIn('Traceback', self.repo.last_stdout)
        self.assertNotIn('Traceback', self.repo.last_stderr)
        self.assertIn('name', line.lower())
        self.assertIn('content', line.lower())
