"""Behavioral checks for the governance gate, using disposable Git trees."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
GATE = ROOT / '.agent' / 'hooks' / 'governed_agent.py'


class GovernedAgentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-q')
        self.write('test_existing.py', '# original test\n')
        self.write('src.py', '# production\n')
        self.write('native/test_example.c', '/* original test */\n')
        self.write('ui/smoke_panel.py', '# original smoke\n')
        self.git('add', '.')
        self.commit('baseline')
        self.base = self.git('rev-parse', 'HEAD').stdout.strip()

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.repo), *args],
                              check=True, text=True, capture_output=True)

    def commit(self, message):
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                 'commit', '-qm', message)

    def write(self, name, content):
        p = self.repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')

    def run_gate(self, *args, reason=None, payload=None, console_encoding=None):
        self.assertTrue(GATE.is_file(), 'governance gate not implemented')
        env = dict(os.environ)
        env.pop('GOVERNED_AGENT_OVERRIDE_REASON', None)
        if reason is not None:
            env['GOVERNED_AGENT_OVERRIDE_REASON'] = reason
        if console_encoding:
            env['PYTHONIOENCODING'] = console_encoding
        return subprocess.run([sys.executable, str(GATE), '--root', str(self.repo), *args],
                              input=payload, env=env, encoding=console_encoding or 'utf-8',
                              capture_output=True)

    def test_existing_python_and_native_tests_blocked(self):
        for name in ('test_existing.py', 'native/test_example.c', 'ui/smoke_panel.py'):
            with self.subTest(name=name):
                self.assertEqual(self.run_gate('pre-edit', name).returncode, 2)

    def test_new_tests_and_production_files_allowed(self):
        self.assertEqual(self.run_gate('pre-edit', 'test_new.py', 'src.py').returncode, 0)

    def test_invalid_reason_is_not_an_override(self):
        self.assertEqual(self.run_gate('pre-edit', 'test_existing.py', reason='   no ').returncode, 2)

    def test_justified_override_is_logged(self):
        reason = 'Corrigir expectativa conforme contrato aprovado'
        result = self.run_gate('pre-edit', 'test_existing.py', reason=reason)
        self.assertEqual(result.returncode, 0, result.stderr)
        records = (self.repo / '.git' / 'governed-agent' / 'events.jsonl').read_text(encoding='utf-8')
        self.assertEqual(json.loads(records.splitlines()[-1])['reason'], reason)

    def test_hook_payload_and_outside_paths_fail_closed(self):
        payload = json.dumps({'tool_input': {'file_path': str(self.repo / 'test_existing.py')}})
        self.assertEqual(self.run_gate('pre-edit', '--hook', payload=payload).returncode, 2)
        self.assertEqual(self.run_gate('pre-edit', '--hook', payload='invalid').returncode, 2)
        self.assertEqual(self.run_gate('pre-edit', '../outside.py').returncode, 2)

    def test_integrity_allows_only_new_tests_without_trailer(self):
        self.write('test_new.py', '# new test\n')
        self.git('add', '.')
        self.commit('add regression test')
        self.assertEqual(self.run_gate('integrity', self.base, 'HEAD').returncode, 0)

    def test_integrity_requires_reason_for_existing_test_even_with_production(self):
        self.write('test_existing.py', '# changed test\n')
        self.write('src.py', '# changed production\n')
        self.git('add', '.')
        self.commit('mixed changes')
        self.assertEqual(self.run_gate('integrity', self.base, 'HEAD').returncode, 2)
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                 'commit', '--amend', '-qm', 'mixed changes\n\nTest-Change: Corrigir contrato documentado')
        self.assertEqual(self.run_gate('integrity', self.base, 'HEAD').returncode, 0)

    def test_integrity_detects_deleted_existing_test(self):
        self.git('rm', 'test_existing.py')
        self.commit('delete test')
        self.assertEqual(self.run_gate('integrity', self.base, 'HEAD').returncode, 2)

    def test_verify_missing_runner_and_failed_runner_never_pass(self):
        self.assertEqual(self.run_gate('verify').returncode, 2)
        self.write('run_tests.py', 'raise SystemExit(1)\n')
        self.assertNotEqual(self.run_gate('verify').returncode, 0)

    @unittest.skipIf(os.name == 'nt', 'Bash launcher fixture')
    def test_wrapper_invalid_python_blocks(self):
        env = dict(os.environ, GOVERNED_AGENT_PYTHON=str(self.repo / 'missing-python'))
        result = subprocess.run(['bash', str(GATE.parent / 'block-test-edit.sh'), 'test_existing.py'],
                                env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)

    def test_verify_empty_actual_suite_never_pass(self):
        self.write('run_tests.py', (ROOT / 'run_tests.py').read_text(encoding='utf-8'))
        self.assertEqual(self.run_gate('verify').returncode, 2)

    def test_verify_times_out_and_records_failure(self):
        self.write('run_tests.py', 'import time\ntime.sleep(5)\n')
        result = self.run_gate('verify', '--timeout-seconds', '1')
        self.assertEqual(result.returncode, 2)
        log = self.repo / '.git' / 'governed-agent' / 'verification.log'
        self.assertTrue(log.is_file(), 'timeout must be recorded')
        self.assertIn('timeout=1', log.read_text(encoding='utf-8'))

    def test_verify_preserves_unicode_log_with_legacy_console(self):
        self.write('run_tests.py', "print('resultado: \U0001f600')\n")
        result = self.run_gate('verify', console_encoding='cp1252')
        self.assertEqual(result.returncode, 0, result.stderr)
        log = self.repo / '.git' / 'governed-agent' / 'verification.log'
        self.assertIn('resultado: \U0001f600', log.read_text(encoding='utf-8'))

    def test_verify_runs_runner_and_records_success(self):
        self.write('run_tests.py', "import sys\nassert '-v' in sys.argv\nprint('fixture ran')\n")
        result = self.run_gate('verify')
        self.assertEqual(result.returncode, 0, result.stderr)
        log = (self.repo / '.git' / 'governed-agent' / 'verification.log').read_text(encoding='utf-8')
        self.assertIn('fixture ran', log)
        self.assertIn('exit=0', log)


if __name__ == '__main__':
    unittest.main()
