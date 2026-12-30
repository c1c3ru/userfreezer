#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows edition binding of the schema-2 release manifest (#153).

Evidence collected on one Windows edition says nothing about another (UWF
exists on Education, not on Home). A manifest must therefore name every
edition it announces and link the evidence collected on each of them.
"""
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.dirname(os.path.abspath(__file__))
UWF = "windows-uwf-ewf-vhdx-protection"
WIN7 = "windows7-native-volume-filter"
LINUX = "linux-overlayfs-protection"


def _load_gate():
    path = os.path.join(ROOT, "packaging", "release_acceptance_gate.py")
    spec = importlib.util.spec_from_file_location("df_release_gate_edition", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


gate = _load_gate()


def url(issue, comment=555):
    return ("https://github.com/c1c3ru/userfreezer/issues/%s#issuecomment-%s" %
            (issue, comment))


def edition(version, name, *evidence):
    return {"windows_version": version, "edition": name,
            "evidence": list(evidence)}


def fixture(capabilities, editions, platform="windows"):
    required = gate.required_issues_for(capabilities)
    return {
        "schema": 2, "version": "0.3.0", "platform": platform,
        "capabilities": capabilities, "editions": editions,
        "issues": {issue: {"state": "verified", "evidence": [url(issue)]}
                   for issue in required},
        "review": {"approved": True, "reviewer": "authorized-reviewer",
                   "approval_url": url(required[0], 999)},
        "artifacts": [{"id": "deepfreezer.exe", "sha256": "a" * 64}],
    }


class EditionBindingTests(unittest.TestCase):
    def assertRejected(self, data):
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_editions_with_their_own_evidence_pass(self):
        for capability, version, name, issue in (
                (UWF, "10", "Education", "54"),
                (UWF, "11", "Enterprise", "54"),
                (UWF, "10", "Professional", "54"),
                (UWF, "7", "Embedded", "54"),
                (WIN7, "7", "Ultimate", "150")):
            with self.subTest(version=version, name=name):
                data = fixture([capability], [edition(version, name, url(issue))])
                self.assertEqual(gate.validate_release_acceptance(data), [])

    def test_manifest_without_editions_is_rejected(self):
        data = fixture([UWF], [])
        self.assertRejected(data)
        del data["editions"]
        self.assertRejected(data)

    def test_edition_without_evidence_blocks_even_if_another_is_proven(self):
        data = fixture([UWF], [edition("10", "Education", url("54")),
                               edition("11", "Education")])
        self.assertEqual(gate.validate_release_acceptance(data),
                         ["edition 11/Education"])

    def test_edition_evidence_must_be_recorded_in_a_required_issue(self):
        self.assertRejected(
            fixture([UWF], [edition("10", "Education", url("54", 777))]))

    def test_edition_evidence_must_belong_to_the_capability_covering_it(self):
        # A Windows 7 driver proof cannot certify Windows 10 Education.
        self.assertRejected(fixture(
            [UWF, WIN7], [edition("10", "Education", url("150")),
                          edition("7", "Ultimate", url("150"))]))

    def test_edition_outside_the_announced_capability_is_rejected(self):
        for capability, version, name, issue in (
                (UWF, "7", "Ultimate", "54"),
                (WIN7, "10", "Education", "150"),
                (WIN7, "7", "Embedded", "150")):
            with self.subTest(version=version, name=name):
                self.assertRejected(
                    fixture([capability], [edition(version, name, url(issue))]))

    def test_every_windows_capability_needs_an_edition(self):
        self.assertRejected(fixture(
            [UWF, WIN7], [edition("10", "Education", url("54"))]))

    def test_unknown_or_malformed_edition_is_rejected(self):
        good = edition("10", "Education", url("54"))
        for bad in (edition("10", "MadeUp", url("54")),
                    edition("8.1", "Professional", url("54")),
                    edition(10, "Education", url("54")),
                    edition("10", ["Education"], url("54")),
                    dict(good, evidence=url("54")),
                    dict(good, evidence=[url("54")] * 2),
                    dict(good, evidence=[{}]),
                    dict(good, certified=True),
                    "Education"):
            with self.subTest(bad=bad):
                self.assertRejected(fixture([UWF], [bad]))
        self.assertRejected(fixture([UWF], [good, dict(good)]))
        self.assertRejected(fixture([UWF], {"10": "Education"}))

    def test_capability_must_match_the_declared_platform(self):
        self.assertRejected(fixture(
            [UWF], [edition("10", "Education", url("54"))], platform="linux"))
        self.assertRejected(fixture([LINUX], [], platform="windows"))

    def test_linux_release_declares_no_windows_edition(self):
        self.assertEqual(gate.validate_release_acceptance(
            fixture([LINUX], [], platform="linux")), [])
        self.assertRejected(fixture(
            [LINUX], [edition("10", "Education", url("49"))], platform="linux"))

    def test_v020_cannot_drop_its_mandatory_issues(self):
        # Announcing only Linux would otherwise skip #54, #56 and #63.
        data = fixture([LINUX], [], platform="linux")
        data["version"] = "0.2.0"
        self.assertRejected(data)

    def test_old_schema_without_editions_no_longer_publishes_v020(self):
        issues = ("63", "49", "54", "56")
        data = {
            "schema": 1, "version": "0.2.0",
            "issues": {issue: {"state": "verified", "evidence": [url(issue)]}
                       for issue in issues},
            "review": {"approved": True, "reviewer": "authorized-reviewer",
                       "approval_url": url("63", 999)},
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "v020.json")
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(data, stream)
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(gate.main(
                    ["--version", "0.2.0", "--record", path]), 2)

    def test_publishing_is_blocked_and_names_the_unproven_edition(self):
        for evidence, code in (([url("54")], 0), ([], 2)):
            data = fixture([UWF], [edition("10", "Education", *evidence)])
            with self.subTest(code=code), tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "v030.json")
                with open(path, "w", encoding="utf-8") as stream:
                    json.dump(data, stream)
                err = io.StringIO()
                with redirect_stdout(io.StringIO()), redirect_stderr(err):
                    self.assertEqual(gate.main(
                        ["--version", "0.3.0", "--record", path]), code)
                self.assertEqual("edition 10/Education" in err.getvalue(),
                                 code == 2)


if __name__ == "__main__":
    unittest.main()
