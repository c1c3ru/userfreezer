"""Offline distributable layout tests: fixtures are headers, never executable code."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BUILDER = ROOT / 'packaging' / 'windows' / 'build_offline_bundle.py'
SOURCES = {
    'deepfreezer-exe/deepfreezer_service_windows-10-11.exe': (0x8664, 0x20B),
    'deepfreezer-exe-win7/deepfreezer_service_windows-7-8.exe': (0x8664, 0x20B),
    'deepfreezer-exe-win7-x86/deepfreezer_service_windows-7-8-x86.exe': (0x14C, 0x10B),
}
SCRIPTS = {'install.bat', 'uninstall.bat', 'install_service_exe.ps1',
           'show_health.ps1', 'diagnose_protection.ps1', 'README-OFFLINE.md'}


def header(machine, magic):
    value = bytearray(512)
    value[:2] = b'MZ'
    struct.pack_into('<I', value, 0x3C, 0x80)
    value[0x80:0x84] = b'PE\0\0'
    struct.pack_into('<H', value, 0x84, machine)
    struct.pack_into('<H', value, 0x94, 240 if magic == 0x20B else 224)
    struct.pack_into('<H', value, 0x98, magic)
    return bytes(value)


class OfflineBundleTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(BUILDER.is_file(), 'missing offline package builder')
        spec = importlib.util.spec_from_file_location('offline_bundle', BUILDER)
        self.builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.builder)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.input = self.root / 'input'
        self.scripts = self.root / 'scripts'
        self.scripts.mkdir()
        self.output = self.root / 'output'
        for path, (machine, magic) in SOURCES.items():
            p = self.input / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(header(machine, magic))
        for name in SCRIPTS:
            (self.scripts / name).write_text(name, encoding='utf-8')
        # A file not on the allowlist must never be included.
        (self.scripts / 'uwf_setup.ps1').write_text('excluded', encoding='utf-8')

    def build(self, version='0.2.0~rc1', commit='a' * 40):
        return self.builder.build_bundles(self.input, self.scripts, self.output,
                                          version, commit)

    def test_three_architecture_specific_packages_contain_only_one_exe(self):
        result = self.build()
        self.assertEqual(len(result), 3)
        expected = {'windows-10-11-x64': 'deepfreezer_service_windows-10-11.exe',
                    'windows-7-8-x64': 'deepfreezer_service_windows-7-8.exe',
                    'windows-7-8-x86': 'deepfreezer_service_windows-7-8.exe'}
        for package in result:
            with ZipFile(package) as archive:
                self.assertIsNone(archive.testzip())
                manifest = json.loads(archive.read('MANIFEST.json'))
                variant = manifest['variant']
                self.assertEqual(set(archive.namelist()),
                                 SCRIPTS | {expected.pop(variant), 'MANIFEST.json'})
                self.assertFalse(manifest['os_level_certified'])
                self.assertEqual(manifest['version'], '0.2.0~rc1')
                self.assertEqual(manifest['commit'], 'a' * 40)
                self.assertEqual(manifest['channel'], 'ci-experimental')
        self.assertFalse(expected)

    def test_archive_uses_legacy_compatible_zip_entries(self):
        for package in self.build():
            with ZipFile(package) as archive:
                for entry in archive.infolist():
                    self.assertLessEqual(entry.extract_version, 20)

    def test_x86_bundle_uses_real_x86_source_with_legacy_install_name(self):
        self.build()
        archive_path = next(self.output.glob('*windows-7-8-x86-offline.zip'))
        with ZipFile(archive_path) as archive:
            manifest = json.loads(archive.read('MANIFEST.json'))
            self.assertEqual(manifest['source_artifact'], 'deepfreezer-exe-win7-x86')
            self.assertEqual(manifest['source_executable'], 'deepfreezer_service_windows-7-8-x86.exe')
            self.assertEqual(archive.read('deepfreezer_service_windows-7-8.exe'), header(0x14C, 0x10B))

    def test_manifest_and_external_checksums_match_actual_bytes(self):
        for archive_path in self.build():
            with ZipFile(archive_path) as archive:
                manifest = json.loads(archive.read('MANIFEST.json'))
                self.assertEqual(set(manifest['files']), set(archive.namelist()) - {'MANIFEST.json'})
                for name, entry in manifest['files'].items():
                    data = archive.read(name)
                    self.assertEqual(entry['sha256'], hashlib.sha256(data).hexdigest())
                    self.assertEqual(entry['size_bytes'], len(data))
        checksums = (self.output / 'SHA256SUMS').read_text(encoding='ascii').splitlines()
        self.assertEqual(len(checksums), 3)
        for line in checksums:
            digest, name = line.split('  ', 1)
            self.assertEqual(digest, hashlib.sha256((self.output / name).read_bytes()).hexdigest())

    def test_wrong_machine_or_optional_header_rejected_before_writing(self):
        x86 = self.input / 'deepfreezer-exe-win7-x86/deepfreezer_service_windows-7-8-x86.exe'
        for data in (header(0x8664, 0x20B), header(0x14C, 0x20B), b'not PE'):
            with self.subTest(data=data[:2]):
                x86.write_bytes(data)
                with self.assertRaises(ValueError):
                    self.build()
                self.assertFalse(self.output.exists())

    def test_missing_input_or_script_fails_before_creating_bundle(self):
        (self.scripts / 'install.bat').unlink()
        with self.assertRaises((OSError, ValueError)):
            self.build()
        self.assertFalse(self.output.exists())

    def test_missing_executable_fails_before_creating_bundle(self):
        (self.input / 'deepfreezer-exe/deepfreezer_service_windows-10-11.exe').unlink()
        with self.assertRaises((OSError, ValueError)):
            self.build()
        self.assertFalse(self.output.exists())

    def test_unrelated_output_file_blocks_bundle_creation(self):
        self.output.mkdir()
        existing = self.output / 'unrelated.zip'
        existing.write_bytes(b'unchanged')
        with self.assertRaises((ValueError, FileExistsError)):
            self.build()
        self.assertEqual(list(self.output.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b'unchanged')

    def test_invalid_version_and_commit_are_rejected(self):
        for version, commit in (('../escape', 'a' * 40), ('0.2.0~rc1', 'short')):
            with self.subTest(version=version, commit=commit):
                with self.assertRaises(ValueError):
                    self.build(version, commit)
                self.assertFalse(self.output.exists())

    def test_cli_accepts_relative_paths_used_by_ci(self):
        result = subprocess.run([sys.executable, str(BUILDER), '--artifacts-dir', 'input',
                                 '--scripts-dir', 'scripts', '--output-dir', 'output',
                                 '--version', '0.2.0~rc1', '--commit', 'a' * 40],
                                cwd=str(self.root), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(list(self.output.glob('*.zip'))), 3)

    def test_existing_output_not_overwritten(self):
        self.build()
        before = (self.output / 'SHA256SUMS').read_bytes()
        with self.assertRaises((ValueError, FileExistsError)):
            self.build()
        self.assertEqual((self.output / 'SHA256SUMS').read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
