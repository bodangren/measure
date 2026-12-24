"""A broken result at HEAD must stop acceptance before project gates run."""

import unittest

import test_close_on_green as close
import test_prereq as base


class UnreadHeadTest(unittest.TestCase):
    def setUp(self):
        self.repo = base.PrereqTest()
        self.addCleanup(self.repo.doCleanups)
        self.repo.setUp()
        self.repo.all_reviews(self.repo.head1)
        self.folder = self.repo.tmp / 'measure' / 'runs' / base.TRACK

    def gate(self, final=False, closing=False, runner=None):
        args = ['--close-on-green'] if closing else []
        return self.repo.run_prereq(
            *args, target='final-acceptance' if final else 'phase-acceptance',
            phase='' if final else 'Phase 1', env=self.repo.passing_gates(), runner=runner)

    def broken(self, role):
        short = self.repo.git('rev-parse', 'HEAD')[:7]
        path = self.folder / f'{role}-retry-{short}.json'
        path.write_text('{"status":"fail",', encoding='utf-8')
        return path

    def refuse(self, role, **options):
        path = self.broken(role)
        runner, log = self.repo.gate_runner()
        try:
            code, line, report = self.gate(runner=runner, **options)
            self.assertEqual(code, 1, line)
            self.assertTrue(line.startswith('PREREQ FAIL: '), line)
            item, fix = line.split('. Fix: ', 1)
            self.assertIn(path.name, item)
            self.assertRegex(fix, r'ask .*role.*correct')
            self.assertEqual(report['machine_checks']['status'], 'not run')
            self.assertFalse(log.exists())
        finally:
            path.unlink()

    def test_phase_required_and_optional_reviews(self):
        code, line, report = self.gate()
        self.assertEqual((code, line), (0, 'PREREQ PASS'))
        self.assertNotIn('ux-browser-review', [c['role'] for c in report['checks']])
        for role in ('review-b', 'ux-browser-review'):
            with self.subTest(role=role):
                self.refuse(role)

    def repair(self, role):
        self.repo.result(role, self.repo.head1, status='fail', **close.FAILED)
        head = close.CloseOnGreenTest.repair(self.repo)
        self.repo.all_reviews(head)

    def test_phase_close_on_green(self):
        self.repair('phase-acceptance')
        self.refuse('review-b', closing=True)

    def test_optional_review_at_phase_close(self):
        self.repair("phase-acceptance")
        self.refuse("ux-browser-review", closing=True)

    def test_final_close_on_green(self):
        self.repair("final-acceptance")
        self.refuse("phase-acceptance", final=True, closing=True)

    def test_standing_review(self):
        self.repo.result('review-b', self.repo.head1, status='fail')
        self.repo.result('review-b', self.repo.fix())
        code, line, report = self.gate()
        self.assertEqual((code, line), (0, 'PREREQ PASS'))
        checks = {c['role']: c for c in report['checks']}
        self.assertEqual(checks['review-a']['bound']['kind'], 'standing')
        self.refuse('review-a')

    def final_cases(self):
        self.assertEqual(self.gate(final=True)[:2], (0, 'PREREQ PASS'))
        for role in ('review-a', 'phase-acceptance'):
            with self.subTest(role=role):
                self.refuse(role, final=True)

    def test_final_with_phase_acceptance(self):
        self.repo.result('phase-acceptance', self.repo.head1)
        self.final_cases()

    def test_final_with_reviews(self):
        head = base.LanePrereqTest.work(self.repo, 'src/words.py')
        self.repo.result('review-a', head)
        self.final_cases()

    def test_final_with_close_record(self):
        self.repair('final-acceptance')
        code, line, report = self.gate(final=True, closing=True)
        self.assertEqual(code, 0, line)
        self.assertTrue((self.repo.tmp / report['closed_on_green']).is_file())
        self.refuse('review-b', final=True)

    def test_side_files_and_phase_dispatch(self):
        head = self.repo.head1[:7]
        for name, body in (
            ('review-b-cut.json', '{'),
            (f'review-b-{self.repo.base[:7]}.json', '{'),
            (f'review-b-notes-{head}.json', '[]'),
            (f'review-b-duel-{head}.json', '{'),
            (f'notes-{head}.json', '{'),
            (f'phase-acceptance-{head}.json', '{'),
        ):
            with self.subTest(name=name):
                path = self.folder / name
                path.write_text(body, encoding='utf-8')
                try:
                    self.assertEqual(self.gate()[:2], (0, 'PREREQ PASS'))
                finally:
                    path.unlink()

    def test_unreadable_acceptance_still_blocks_close(self):
        self.repair('phase-acceptance')
        path = self.broken('phase-acceptance')
        code, line, _ = self.gate(closing=True)
        self.assertEqual(code, 1, line)
        self.assertTrue(line.startswith('PREREQ FAIL: close-on-green: cannot read '), line)
        self.assertIn(path.name, line)

    def test_invalid_encoding_keeps_its_verdict(self):
        self.broken('review-b').write_bytes(b'\xff')
        code, line, _ = self.gate()
        self.assertEqual(code, 2, line)
        self.assertTrue(line.startswith('PREREQ FAIL: not UTF-8'), line)

    def test_dead_link_still_stops_the_run(self):
        self.repo.dangling(f'review-b-cut-{self.repo.head1[:7]}.json')
        self.assertNotEqual(self.gate()[0], 0)
        self.assertIn('FileNotFoundError', self.repo.last_stderr)
