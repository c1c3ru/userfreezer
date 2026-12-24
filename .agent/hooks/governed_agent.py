#!/usr/bin/env python3
"""UserFreezer's portable, advisory local governance and CI checks."""
import argparse
from datetime import datetime, timezone
from fnmatch import fnmatchcase
import json
import os
from pathlib import Path
import re
import subprocess
import sys


PROJECT = Path(__file__).resolve().parents[2]
PATTERNS = PROJECT / '.agent' / 'test-patterns.conf'


class GateError(Exception):
    pass


def git(root, *args, input_text=None):
    result = subprocess.run(['git', '-C', str(root), *args], input=input_text,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding='utf-8', errors='replace')
    if result.returncode:
        raise GateError('Git: ' + result.stderr.strip())
    return result.stdout


def git_path(root, name):
    path = Path(git(root, 'rev-parse', '--git-path', 'governed-agent/' + name).strip())
    return path if path.is_absolute() else root / path


def audit(root, event, **fields):
    destination = git_path(root, 'events.jsonl')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('a', encoding='utf-8') as log:
        log.write(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(),
                                  event=event, **fields), ensure_ascii=False) + '\n')


def normalize(value):
    return os.path.normcase(value).replace('\\', '/')


def protected(path):
    path = normalize(path)
    for line in PATTERNS.read_text(encoding='utf-8').splitlines():
        pattern = line.strip()
        if not pattern or pattern.startswith('#'):
            continue
        pattern = normalize(pattern)
        candidate = path if '/' in pattern else path.rsplit('/', 1)[-1]
        if fnmatchcase(candidate, pattern):
            return True
    return False


def relative_paths(root, value):
    if not value or '\x00' in value:
        raise GateError('path invalido')
    candidate = Path(value)
    path = candidate if candidate.is_absolute() else root / candidate
    # Check the lexical path and its resolved target, without allowing escapes.
    lexical = Path(os.path.abspath(path))
    resolved = path.resolve()
    try:
        return {normalize(p.relative_to(root).as_posix()) for p in (lexical, resolved)}
    except ValueError as exc:
        raise GateError('path fora do repositorio') from exc


def valid_reason(value):
    return isinstance(value, str) and len(value.strip()) >= 10


def pre_edit(root, args):
    paths = args.paths
    if args.hook:
        if paths:
            raise GateError('use caminhos ou --hook, nao ambos')
        try:
            payload = json.load(sys.stdin)
            paths = [payload['tool_input']['file_path']]
            if not isinstance(paths[0], str):
                raise ValueError('path invalido')
        except (ValueError, TypeError, KeyError) as exc:
            raise GateError('payload de hook invalido') from exc
    if not paths:
        raise GateError('indique pelo menos um caminho')
    tracked = {normalize(p) for p in git(root, 'ls-tree', '-r', '--name-only', '-z', 'HEAD').split('\x00') if p}
    guarded = sorted({p for path in paths for p in relative_paths(root, path)
                      if p in tracked and protected(p)})
    if not guarded:
        return 0
    reason = os.environ.get('GOVERNED_AGENT_OVERRIDE_REASON', '').strip()
    if not valid_reason(reason):
        audit(root, 'blocked-existing-test', paths=guarded)
        raise GateError('teste existente protegido: ' + ', '.join(guarded) +
                        '; registre motivo explicito (minimo 10 caracteres)')
    audit(root, 'justified-test-edit', paths=guarded, reason=reason)
    print('Edicao justificada registrada: ' + ', '.join(guarded))
    return 0


def commit_id(root, ref):
    return git(root, 'rev-parse', '--verify', '--end-of-options', ref + '^{commit}').strip()


def integrity(root, base, head):
    base = commit_id(root, base)
    head = commit_id(root, head)
    ancestor = git(root, 'merge-base', base, head).strip()
    changed = git(root, 'diff', '--name-only', '--no-renames', '--diff-filter=MDT',
                  '-z', ancestor, head, '--').split('\x00')
    guarded = sorted(p for p in changed if p and protected(p))
    if not guarded:
        print('Integridade: nenhum teste existente mudou.')
        return 0
    message = git(root, 'log', '-1', '--format=%B', head)
    trailers = git(root, 'interpret-trailers', '--parse', input_text=message)
    short_reason = False
    for line in trailers.splitlines():
        key, _, reason = line.partition(':')
        if key.lower() not in ('test-change', 'test-only'):
            continue
        if valid_reason(reason):
            print('Integridade: justificativa registrada; revisao humana obrigatoria.')
            return 0
        short_reason = True
    # Raw text is for diagnostics only. Only Git's parsed trailers can pass.
    if short_reason:
        detail = 'justificativa curta demais (minimo 10 caracteres)'
    elif re.search(r'^\s*Test-(?:Change|Only)\b', message, re.I | re.M):
        detail = ('trailer mal formatado: use Test-Change: ou Test-Only: com a '
                  'justificativa em uma linha no bloco final do ultimo commit, '
                  'sem linha vazia entre trailers (inclusive Co-Authored-By:)')
    else:
        detail = 'inclua trailer Test-Change: ou Test-Only: no ultimo commit'
    raise GateError('testes existentes modificados/removidos: ' + ', '.join(guarded) +
                    '; ' + detail)


def pre_push(root, remote):
    for line in sys.stdin:
        fields = line.split()
        if len(fields) != 4:
            raise GateError('registro pre-push invalido')
        _, head, target, previous = fields
        if (len(head) not in (40, 64) or len(previous) != len(head)
                or not re.fullmatch('[0-9a-f]+', head + previous)):
            raise GateError('registro pre-push invalido: SHA incorreto')
        if not target.startswith('refs/heads/') or not head.strip('0'):
            continue  # Tags and deletions have no proposed branch tip.
        # Check the full PR diff, even on subsequent pushes to a topic branch.
        if target == 'refs/heads/main' and previous.strip('0'):
            base = previous
        else:
            try:
                base = commit_id(root, 'refs/remotes/' + remote + '/main')
            except GateError as exc:
                raise GateError('base main indisponivel; execute git fetch '
                                '<remoto> main antes do push') from exc
        integrity(root, base, head)
    return 0


def detect(root):
    if not (root / 'run_tests.py').is_file():
        raise GateError('runner run_tests.py ausente; verificacao bloqueada')
    print('Python/unittest: python run_tests.py -v')
    return 0


def verify(root, timeout_seconds):
    detect(root)
    destination = git_path(root, 'verification.log')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('a', encoding='utf-8') as log:
        log.write('\n=== ' + datetime.now(timezone.utc).isoformat() + ' ===\n')
        for args in (['-m', 'compileall', '-q', '.'], ['run_tests.py', '-v']):
            log.write('python ' + ' '.join(args) + '\n')
            log.flush()
            try:
                result = subprocess.run([sys.executable, *args], cwd=str(root),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        encoding='utf-8', errors='replace',
                                        env=dict(os.environ, PYTHONIOENCODING='utf-8'),
                                        timeout=timeout_seconds)
            except subprocess.TimeoutExpired as exc:
                log.write('timeout=' + str(timeout_seconds) + '\n')
                log.flush()
                raise GateError('tempo limite da verificacao; consulte ' + str(destination)) from exc
            print(result.stdout, end='')
            log.write(result.stdout)
            log.write('exit=' + str(result.returncode) + '\n')
            log.flush()
            if result.returncode:
                raise GateError('verificacao falhou; consulte ' + str(destination))
    print('Verificacao concluida; log: ' + str(destination))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(PROJECT))
    sub = parser.add_subparsers(dest='command', required=True)
    edit = sub.add_parser('pre-edit')
    edit.add_argument('--hook', action='store_true')
    edit.add_argument('paths', nargs='*')
    check = sub.add_parser('integrity')
    check.add_argument('base')
    check.add_argument('head')
    push = sub.add_parser('pre-push')
    push.add_argument('remote')
    sub.add_parser('detect')
    verify_parser = sub.add_parser('verify')
    verify_parser.add_argument('--timeout-seconds', type=int, default=280,
                               help='limite por comando (1 a 280 segundos)')
    args = parser.parse_args(argv)
    try:
        root = Path(args.root).resolve()
        if Path(git(root, 'rev-parse', '--show-toplevel').strip()).resolve() != root:
            raise GateError('raiz Git divergente')
        if args.command == 'pre-edit':
            return pre_edit(root, args)
        if args.command == 'integrity':
            return integrity(root, args.base, args.head)
        if args.command == 'pre-push':
            return pre_push(root, args.remote)
        if args.command == 'detect':
            return detect(root)
        if not 1 <= args.timeout_seconds <= 280:
            raise GateError('timeout deve estar entre 1 e 280 segundos')
        return verify(root, args.timeout_seconds)
    except (GateError, OSError, RuntimeError) as exc:
        print('GOVERNED AGENT: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    # A console/redirected stream on legacy Windows may not encode all logs.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(errors='backslashreplace')
    sys.exit(main())
