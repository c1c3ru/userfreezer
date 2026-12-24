"""Regressions for PR #162 and the local Git pre-push protocol."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
HOOKS = ROOT / '.agent' / 'hooks'
AUTHOR = 'Co-Authored-By: Fixture <fixture@example.invalid>'
REASON = 'O build x86 inclui o painel e altera a contagem esperada.'
WRAPPED = REASON.replace(' e altera', '\ne altera')


class TrailerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        test = self.repo / 'test_existing.py'
        test.write_text('# original\n', encoding='utf-8')
        self.git('add', '.')
        self.git('commit', '-qm', 'baseline')
        self.base = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('update-ref', 'refs/remotes/origin/main', self.base)
        test.write_text('# changed\n', encoding='utf-8')
        self.git('add', 'test_existing.py')

    def git(self, *args, check=True):
        return subprocess.run(['git', *args], cwd=self.repo, check=check,
                              capture_output=True, encoding='utf-8')

    def gate(self, *args, payload=''):
        return subprocess.run([sys.executable, str(HOOKS / 'governed_agent.py'),
                               '--root', str(self.repo), *args], input=payload,
                              capture_output=True, encoding='utf-8')

    def check_format(self, reason, separator, valid=False):
        message = 'build x86\n\nTest-Change: ' + reason + separator + AUTHOR
        self.git('commit', '-qm', message)
        result = self.gate('integrity', self.base, 'HEAD')
        self.assertEqual(result.returncode, 0 if valid else 2, result.stderr)
        if not valid:
            self.assertIn('trailer mal formatado', result.stderr)
            self.assertIn('bloco final', result.stderr)
            self.assertIn('test_existing.py', result.stderr)

    def test_original_wrapped_reason_separate_author(self):
        self.check_format(WRAPPED, '\n\n')

    def test_removing_blank_line_alone_is_insufficient(self):
        self.check_format(WRAPPED, '\n')

    def test_joining_reason_alone_is_insufficient(self):
        self.check_format(REASON, '\n\n')

    def test_single_line_reason_and_adjacent_author(self):
        self.check_format(REASON, '\n', valid=True)

    def test_too_short_is_distinct_from_missing(self):
        self.git('commit', '-qm', 'edit\n\nTest-Only: curto')
        result = self.gate('integrity', self.base, 'HEAD')
        self.assertEqual(result.returncode, 2)
        self.assertIn('10 caracteres', result.stderr)
        self.git('commit', '--allow-empty', '-qm', 'follow-up')
        result = self.gate('integrity', self.base, 'HEAD')
        self.assertEqual(result.returncode, 2)
        self.assertIn('inclua trailer', result.stderr)

    def test_pre_push_checks_all_branch_tips_against_main_even_on_update(self):
        self.git('commit', '-qm', 'edit without reason')
        bad = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('commit', '--allow-empty', '-qm', 'edit\n\nTest-Only: ' + REASON)
        good = self.git('rev-parse', 'HEAD').stdout.strip()
        zeros = '0' * len(good)
        payload = ('(delete) {0} refs/heads/old {1}\n'
                   'refs/tags/v1 {1} refs/tags/v1 {0}\n'
                   'HEAD {2} refs/heads/good {0}\n').format(zeros, bad, good)
        result = self.gate('pre-push', 'origin', payload=payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        payload += 'refs/heads/topic {} refs/heads/topic {}\n'.format(bad, good)
        result = self.gate('pre-push', 'origin', payload=payload)
        self.assertEqual(result.returncode, 2)
        self.assertIn('test_existing.py', result.stderr)

    def test_unknown_base_and_invalid_input_block(self):
        payload = 'HEAD {} refs/heads/topic {}\n'.format(self.base, '0' * len(self.base))
        result = self.gate('pre-push', 'unknown', payload=payload)
        self.assertEqual(result.returncode, 2)
        self.assertIn('git fetch', result.stderr)
        result = self.gate('pre-push', 'origin', payload='bad input\n')
        self.assertEqual(result.returncode, 2)
        self.assertIn('pre-push invalido', result.stderr)

    @unittest.skipIf(os.name == 'nt', 'Bash/Git integration')
    def test_installed_hook_blocks_real_push_then_accepts_justification(self):
        shutil.copytree(ROOT / '.agent', self.repo / '.agent')
        self.git('init', '--bare', '-q', 'remote.git')
        self.git('remote', 'add', 'origin', 'remote.git')
        self.git('push', '-q', 'origin', 'HEAD:refs/heads/main')
        install = ['bash', '.agent/hooks/install-pre-push.sh']
        subprocess.run(install, cwd=self.repo, check=True, capture_output=True)
        hook = self.repo / '.git/hooks/pre-push'
        original = hook.read_bytes()
        self.assertNotEqual(subprocess.run(install, cwd=self.repo, capture_output=True).returncode, 0)
        self.assertEqual(hook.read_bytes(), original)
        self.git('commit', '-qm', 'edit without reason')
        push = ('push', '-q', 'origin', 'HEAD:refs/heads/topic')
        result = self.git(*push, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('inclua trailer', result.stderr)
        self.assertFalse(self.git('ls-remote', 'origin', 'refs/heads/topic').stdout)
        self.git('commit', '--allow-empty', '-qm', 'explain\n\nTest-Only: ' + REASON)
        self.git(*push)
        self.assertTrue(self.git('ls-remote', 'origin', 'refs/heads/topic').stdout)

    def test_invalid_object_id_cannot_act_as_deletion(self):
        payload = 'HEAD 0 refs/heads/topic {}\n'.format(self.base)
        result = self.gate('pre-push', 'origin', payload=payload)
        self.assertEqual(result.returncode, 2)
        self.assertIn('pre-push invalido', result.stderr)

    def test_main_update_uses_advertised_base(self):
        self.git('commit', '-qm', 'edit without reason')
        head = self.git('rev-parse', 'HEAD').stdout.strip()
        payload = 'HEAD {} refs/heads/main {}\n'.format(head, self.base)
        result = self.gate('pre-push', 'other', payload=payload)
        self.assertEqual(result.returncode, 2)
        self.assertIn('test_existing.py', result.stderr)
