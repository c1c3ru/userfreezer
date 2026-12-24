#!/usr/bin/env python3
"""Assemble CI-only Windows offline bundles without installing anything.

Input artifacts and scripts must come from the same trusted CI checkout/run.
The manifest is an inventory/checksum, not evidence of signing or execution
on Windows, and expressly does not certify OS-level protection.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZIP_STORED, LargeZipFile, ZipFile, ZipInfo

# Reuse the existing Debian/SemVer validation before forming filenames.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_channel import get_channel


VARIANTS = (
    ('windows-10-11-x64', 'deepfreezer-exe',
     'deepfreezer_service_windows-10-11.exe', 'deepfreezer_service_windows-10-11.exe', 0x8664, 0x20B),
    ('windows-7-8-x64', 'deepfreezer-exe-win7',
     'deepfreezer_service_windows-7-8.exe', 'deepfreezer_service_windows-7-8.exe', 0x8664, 0x20B),
    ('windows-7-8-x86', 'deepfreezer-exe-win7-x86',
     'deepfreezer_service_windows-7-8-x86.exe', 'deepfreezer_service_windows-7-8.exe', 0x14C, 0x10B),
)
SCRIPTS = ('install.bat', 'uninstall.bat', 'install_service_exe.ps1',
           'show_health.ps1', 'diagnose_protection.ps1', 'README-OFFLINE.md')
CHUNK = 1024 * 1024


def require_file(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('missing or invalid input file: %s' % path)


def check_pe(path, machine, magic):
    """Check only PE header identity; never run the input executable."""
    require_file(path)
    with path.open('rb') as src:
        dos = src.read(64)
        if len(dos) != 64 or dos[:2] != b'MZ':
            raise ValueError('invalid DOS header: %s' % path.name)
        pe = struct.unpack_from('<I', dos, 0x3C)[0]
        size = path.stat().st_size
        if pe < 64 or pe > size - 26:
            raise ValueError('invalid PE offset: %s' % path.name)
        src.seek(pe)
        coff = src.read(24)
        if len(coff) != 24 or coff[:4] != b'PE\0\0':
            raise ValueError('invalid PE signature: %s' % path.name)
        optional_size = struct.unpack_from('<H', coff, 20)[0]
        if optional_size < 2 or pe + 24 + optional_size > size:
            raise ValueError('invalid PE optional header: %s' % path.name)
        if (struct.unpack_from('<H', coff, 4)[0] != machine or
                struct.unpack('<H', src.read(2))[0] != magic):
            raise ValueError('unexpected PE machine/format: %s' % path.name)


def zip_info(name, compression):
    entry = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    entry.compress_type = compression
    entry.create_system = 0
    return entry


def add_file(archive, name, path):
    digest = hashlib.sha256()
    size = 0
    compression = ZIP_STORED if name.endswith('.exe') else ZIP_DEFLATED
    entry = zip_info(name, compression)
    entry.file_size = path.stat().st_size
    with path.open('rb') as src, archive.open(entry, 'w') as dst:
        for block in iter(lambda: src.read(CHUNK), b''):
            digest.update(block)
            size += len(block)
            dst.write(block)
    return {'sha256': digest.hexdigest(), 'size_bytes': size}


def file_digest(path):
    digest = hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda: src.read(CHUNK), b''):
            digest.update(block)
    return digest.hexdigest()


def build_bundles(artifacts_dir, scripts_dir, output_dir, version, commit):
    """Build three separate bundles; refuses missing/mismatched inputs."""
    channel = get_channel(version)
    if not isinstance(commit, str) or re.fullmatch(r'[0-9a-f]{40}', commit) is None:
        raise ValueError('invalid source commit')
    artifacts_dir, scripts_dir, output_dir = map(Path, (artifacts_dir, scripts_dir, output_dir))
    for name in SCRIPTS:
        require_file(scripts_dir / name)
    names = []
    for variant, artifact, source, payload, machine, magic in VARIANTS:
        check_pe(artifacts_dir / artifact / source, machine, magic)
        names.append('userfreezer-%s-%s-offline.zip' % (channel['tag'], variant))
    if output_dir.is_symlink():
        raise ValueError('output directory may not be a symbolic link')
    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        raise FileExistsError('output already exists; use an empty output directory')
    output_dir.mkdir(parents=True, exist_ok=True)
    # Stage all archives and checksums before exposing any output to consumers.
    with tempfile.TemporaryDirectory(prefix='.offline-', dir=output_dir) as temp:
        stage = Path(temp)
        for name, spec in zip(names, VARIANTS):
            variant, artifact, source, payload, _, _ = spec
            manifest = {'schema': 1, 'version': version, 'tag': channel['tag'],
                        'commit': commit, 'variant': variant,
                        'channel': 'ci-experimental', 'os_level_certified': False,
                        'source_artifact': artifact, 'source_executable': source,
                        'files': {}}
            with ZipFile(stage / name, 'x', allowZip64=False) as archive:
                manifest['files'][payload] = add_file(archive, payload, artifacts_dir / artifact / source)
                for script in SCRIPTS:
                    manifest['files'][script] = add_file(archive, script, scripts_dir / script)
                archive.writestr(zip_info('MANIFEST.json', ZIP_DEFLATED),
                                 json.dumps(manifest, indent=2, sort_keys=True) + '\n')
        (stage / 'SHA256SUMS').write_text(
            ''.join('%s  %s\n' % (file_digest(stage / name), name) for name in sorted(names)),
            encoding='ascii')
        if any(item.name != stage.name for item in output_dir.iterdir()):
            raise FileExistsError('unexpected output appeared during build')
        for name in names + ['SHA256SUMS']:
            # The destination is dedicated to this build and not overwritten.
            if (output_dir / name).exists() or (output_dir / name).is_symlink():
                raise FileExistsError('output appeared during build: %s' % name)
            (stage / name).rename(output_dir / name)
    return [output_dir / name for name in names]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts-dir', required=True, type=Path)
    parser.add_argument('--scripts-dir', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args(argv)
    try:
        for archive in build_bundles(args.artifacts_dir, args.scripts_dir,
                                     args.output_dir, args.version, args.commit):
            print(archive)
    except (OSError, ValueError, LargeZipFile) as exc:
        print('OFFLINE BUNDLE BLOCKED: %s' % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
