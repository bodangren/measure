"""A broken result at HEAD must stop acceptance before project gates run."""

import os
import subprocess
import sys
import unittest

import test_close_on_green as close
import test_prereq as base

sys.path.insert(0, str(base.SCRIPT.parent))
import measure_prereq as prereq  # noqa: E402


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

    def broken(self, role, head=None):
        short = (head or self.repo.git('rev-parse', 'HEAD'))[:7]
        path = self.folder / f'{role}-retry-{short}.json'
        path.write_text('{"status":"fail",', encoding='utf-8')
        return path

    def refuse(self, role, head=None, **options):
        path = self.broken(role, head=head)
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

    def checker(self, *args):
        env = {**os.environ,
               'MEASURE_LANE_STATE': str(self.repo.tools / 'lanes.json'),
               'MEASURE_TRACK_SCOPE': str(self.repo.scope_tool)}
        return subprocess.run([sys.executable, str(close.CHECKER), *args,
                               '--repo', str(self.repo.tmp), '--track', base.TRACK],
                              capture_output=True, text=True, env=env)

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
        path = self.broken('review-b')
        path.write_bytes(b'\xff')
        runner, log = self.repo.gate_runner()
        try:
            code, line, report = self.gate(runner=runner)
            self.assertEqual(code, 1, line)
            self.assertTrue(line.startswith('PREREQ FAIL: '), line)
            item, fix = line.split('. Fix: ', 1)
            self.assertIn(path.name, item)
            self.assertRegex(fix, r'ask .*role.*correct')
            self.assertEqual(report['machine_checks']['status'], 'not run')
            self.assertFalse(log.exists())
        finally:
            path.unlink()

    def test_broken_review_at_counted_head_after_records_commit(self):
        self.repo.write('src/words.py', 'x = 1\n')
        product = self.repo.commit('product work')
        self.repo.all_reviews(product)
        self.repo.write(f'measure/tracks/{base.TRACK}/notes.md', 'records only\n')
        self.repo.commit('records only')
        self.assertEqual(self.gate()[:2], (0, 'PREREQ PASS'))
        self.refuse('review-b', head=product)

    def test_broken_review_at_counted_head_with_other_card_commits(self):
        self.repo.write('src/words.py', 'x = 1\n')
        counted = self.repo.commit('this card adds words')
        self.repo.all_reviews(counted)
        self.repo.write('src/theirs.py', 'print(9)\n')
        self.repo.write('tests/test_theirs.py', 'x = 1\n')
        self.repo.commit('other work (other) (track_id: other_20261220)')
        self.assertEqual(self.gate()[:2], (0, 'PREREQ PASS'))
        self.refuse('review-b', head=counted)

    def test_broken_file_at_uncounted_head_does_not_refuse(self):
        self.repo.write('src/words.py', 'x = 1\n')
        self.repo.commit('product change')
        head = self.repo.git('rev-parse', 'HEAD')
        self.repo.all_reviews(head)
        self.assertEqual(self.gate()[:2], (0, 'PREREQ PASS'))
        path = self.broken('review-b', head=self.repo.head1)
        try:
            self.assertEqual(self.gate()[:2], (0, 'PREREQ PASS'))
        finally:
            path.unlink()

    def test_final_broken_files_at_counted_head_beside_close_record(self):
        self.repair('final-acceptance')
        code, line, report = self.gate(final=True, closing=True)
        self.assertEqual(code, 0, line)
        self.assertTrue((self.repo.tmp / report['closed_on_green']).is_file())
        counted = self.repo.git('rev-parse', 'HEAD')
        self.repo.commit('records')
        code, line, _ = self.gate(final=True)
        self.assertEqual(code, 0, line)
        self.assertTrue(line.startswith('PREREQ PASS'), line)
        for role in ('review-b', 'phase-acceptance'):
            with self.subTest(role=role):
                self.refuse(role, head=counted, final=True)

    def two_phases(self):
        """Phase 1 is in lane full by a sign-in path, phase 2 is standard. The card lane is full."""
        self.repo.write(f'measure/tracks/{base.TRACK}/metadata.json', '{}')
        self.repo.write('src/auth/token.py', 'x = 1\n')
        one = self.repo.commit('phase 1 work')
        plan = self.repo.tmp / 'measure' / 'tracks' / base.TRACK / 'plan.md'
        plan.write_text(plan.read_text() + f'\n## Phase 2: More [phase_base_sha: {one}]\n- [x] Task 2.1: x\n')
        self.repo.all_reviews(one)
        self.repo.result('phase-acceptance', one)
        self.repo.write('src/words.py', 'x = 1\n')
        two = self.repo.commit('phase 2 work')
        self.repo.result('review-a', two, phase='Phase 2: More', name='review-a-p2')
        return one, two

    def test_final_broken_file_before_another_card_commit_refuses(self):
        self.repo.write('src/words.py', 'x = 1\n')
        counted = self.repo.commit('this card adds words')
        self.repo.all_reviews(counted)
        self.repo.result('phase-acceptance', counted)
        self.repo.write('src/theirs.py', 'print(9)\n')
        self.repo.commit('other work (other) (track_id: other_20261220)')
        self.assertEqual(self.gate(final=True)[:2], (0, 'PREREQ PASS'))
        self.refuse('review-b', head=counted, final=True)

    def test_final_counted_head_uses_the_lane_of_its_phase(self):
        _one, two = self.two_phases()
        self.repo.write('tests/test_words.py', 'x = 1\n')
        head = self.repo.commit('phase 2 test')
        self.repo.result('review-a', head, phase='Phase 2: More', name='review-a-p2')
        code, line, report = self.gate(final=True)
        self.assertEqual((code, line), (0, 'PREREQ PASS'))
        self.assertEqual([item['lane'] for item in report['lane']['phases']], ['full', 'standard'])
        path = self.broken('review-a', head=two)
        try:
            self.assertEqual(self.gate(final=True)[:2], (0, 'PREREQ PASS'))
        finally:
            path.unlink()

    def test_final_end_of_an_earlier_phase_stays_accepted(self):
        one, _two = self.two_phases()
        self.assertEqual(self.gate(final=True)[:2], (0, 'PREREQ PASS'))
        path = self.broken('review-b', head=one)
        try:
            self.assertEqual(self.gate(final=True)[:2], (0, 'PREREQ PASS'))
        finally:
            path.unlink()

    def test_non_utf8_side_file_keeps_readable_pass(self):
        path = self.folder / 'review-b-cut.json'
        path.write_bytes(b'\xff')
        try:
            code, line, report = self.gate()
            self.assertEqual((code, line), (0, 'PREREQ PASS'))
        finally:
            path.unlink()

    def test_acceptance_list_still_blocks_close_on_green(self):
        self.repair('phase-acceptance')
        path = self.folder / 'phase-acceptance-findings.json'
        path.write_text('[]', encoding='utf-8')
        try:
            code, line, _ = self.gate(closing=True)
            self.assertEqual(code, 1, line)
            self.assertIn(path.name, line)
        finally:
            path.unlink()

    def test_non_utf8_side_file_gives_no_traceback_in_lane_and_closeout(self):
        path = self.folder / 'notes-cut.json'
        path.write_bytes(b'\xff')
        try:
            lane = self.checker('lane')
            self.assertEqual(lane.returncode, 0, lane.stderr)
            self.assertIn('LANE:', lane.stdout)
            self.assertNotIn('Traceback', lane.stderr)
            self.assertNotIn('UnicodeDecodeError', lane.stderr)
            done = self.checker('closeout')
            self.assertEqual(done.returncode, 1, done.stderr)
            self.assertNotIn('Traceback', done.stderr)
            self.assertNotIn('UnicodeDecodeError', done.stderr)
        finally:
            path.unlink()

    def test_non_utf8_final_acceptance_file_keeps_closeout_traceback(self):
        path = self.folder / f'final-acceptance-{self.repo.head1[:8]}.json'
        path.write_bytes(b'\xff')
        try:
            done = self.checker('closeout')
            self.assertNotEqual(done.returncode, 0)
            self.assertIn('UnicodeDecodeError', done.stderr)
            self.assertIn('Traceback', done.stderr)
        finally:
            path.unlink()

    def test_unread_results_docstring_states_no_json_object(self):
        doc = ' '.join((prereq.unread_results.__doc__ or '').split())
        self.assertRegex(doc, r'\b(?:hold|holds|has|have) no JSON object\b')
        results = [
            {'file': 'measure/runs/t/review-b-cut.json', 'role': 'review-b', 'payload': None},
            {'file': 'measure/runs/t/review-b-1.json', 'role': 'review-b', 'payload': {'status': 'pass'}},
            {'file': 'measure/runs/t/review-a-list.json', 'role': 'review-a', 'payload': None},
        ]
        self.assertEqual(prereq.unread_results(results, 'review-b'), ['measure/runs/t/review-b-cut.json'])

    def test_dead_link_still_stops_the_run(self):
        self.repo.dangling(f'review-b-cut-{self.repo.head1[:7]}.json')
        self.assertNotEqual(self.gate()[0], 0)
        self.assertIn('FileNotFoundError', self.repo.last_stderr)
