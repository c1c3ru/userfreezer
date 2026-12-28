#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generalized capability-scoped release gate (#153).

The original `validate_v020_acceptance` hardcodes REQUIRED = (#63, #49,
#54, #56) and only ever applies to the literal version string "0.2.0".
That means any *other* published version silently bypasses the gate
entirely (`main()` prints "not applicable" and returns 0) regardless of
what the release actually claims to support, and it has no way to ever
require #150 (added after the v0.2.0 manifest existed).

These tests cover the new schema-2 path: the required issues are derived
from the capabilities a release manifest actually *announces*, so a
future release only gets blocked on the evidence that matters for what
it claims, and an unknown/undeclared capability can never sneak a
release past the gate.
"""
import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout


def _load_gate():
    path = os.path.join(os.path.dirname(__file__), "packaging",
                        "release_acceptance_gate.py")
    spec = importlib.util.spec_from_file_location("df_release_gate_cap", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


gate = _load_gate()


def _evidence(issue):
    return ["https://github.com/c1c3ru/userfreezer/issues/%s#issuecomment-555" %
            issue]


def fixture(version="0.3.0", capabilities=None, extra_issue_state=None):
    capabilities = capabilities or ["windows7-native-volume-filter"]
    required = gate.required_issues_for(capabilities)
    issues = {
        issue: {"state": "verified", "evidence": _evidence(issue)}
        for issue in required
    }
    if extra_issue_state:
        issues.update(extra_issue_state)
    return {
        "schema": 2,
        "version": version,
        "platform": "windows",
        "capabilities": capabilities,
        "editions": [
            {"windows_version": version_, "edition": edition,
             "evidence": _evidence(issue)}
            for capability, version_, edition, issue in (
                ("windows7-native-volume-filter", "7", "Professional", "150"),
                ("windows-uwf-ewf-vhdx-protection", "10", "Education", "54"))
            if capability in capabilities
        ],
        "issues": issues,
        "review": {
            "approved": True, "reviewer": "authorized-reviewer",
            "approval_url":
                "https://github.com/c1c3ru/userfreezer/issues/%s#issuecomment-999" %
                required[0],
        },
        "artifacts": [
            {"id": "userfreezer_service-0.3.0-win7-x86.exe",
             "sha256": "a" * 64},
        ],
    }


class RequiredIssuesForCapabilityTests(unittest.TestCase):
    def test_known_capability_maps_to_its_issues(self):
        self.assertEqual(
            gate.required_issues_for(["windows7-native-volume-filter"]),
            ("150",))

    def test_union_of_multiple_capabilities_is_sorted_and_deduplicated(self):
        required = gate.required_issues_for(
            ["windows-uwf-ewf-vhdx-protection", "linux-overlayfs-protection"])
        self.assertEqual(required, ("49", "54", "56", "63"))

    def test_unknown_capability_rejected(self):
        with self.assertRaises(ValueError):
            gate.required_issues_for(["made-up-capability"])

    def test_empty_or_duplicate_capability_list_rejected(self):
        with self.assertRaises(ValueError):
            gate.required_issues_for([])
        with self.assertRaises(ValueError):
            gate.required_issues_for(["linux-overlayfs-protection"] * 2)


class ValidateReleaseAcceptanceTests(unittest.TestCase):
    def test_fully_verified_capability_release_passes(self):
        self.assertEqual(gate.validate_release_acceptance(fixture()), [])

    def test_undeclared_capability_issue_cannot_be_smuggled_in(self):
        data = fixture()
        data["issues"]["999"] = {"state": "verified", "evidence": []}
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_missing_required_issue_for_declared_capability_blocks(self):
        data = fixture(capabilities=["windows-uwf-ewf-vhdx-protection"])
        data["issues"]["150"] = {"state": "verified", "evidence": _evidence("150")}
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_pending_or_missing_evidence_blocks(self):
        data = fixture()
        data["issues"]["150"]["state"] = "pending"
        self.assertEqual(gate.validate_release_acceptance(data), ["150"])

    def test_evidence_url_must_match_its_own_issue(self):
        data = fixture(capabilities=["windows-uwf-ewf-vhdx-protection"])
        data["issues"]["49"]["evidence"] = _evidence("54")
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_approval_boolean_cannot_be_coerced(self):
        for bad in (1, "true", None):
            data = fixture()
            data["review"]["approved"] = bad
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    gate.validate_release_acceptance(data)

    def test_missing_artifact_trail_blocks(self):
        data = fixture()
        data["artifacts"] = []
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_malformed_artifact_hash_blocks(self):
        data = fixture()
        data["artifacts"][0]["sha256"] = "not-a-hash"
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_duplicate_artifact_id_blocks(self):
        data = fixture()
        data["artifacts"].append(dict(data["artifacts"][0]))
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)

    def test_unexpected_or_missing_manifest_field_rejected(self):
        data = fixture()
        del data["artifacts"]
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)
        data = fixture()
        data["bogus"] = True
        with self.assertRaises(ValueError):
            gate.validate_release_acceptance(data)


class MainDispatchGeneralizationTests(unittest.TestCase):
    """main() must stop silently waving through every version that is not
    the literal string "0.2.0"; only the one already-shipped historical
    release (0.1.13) and non-certifying ~rcN previews keep that pass-through.
    """

    def test_schema1_manifest_still_gates_v020_exactly_as_before(self):
        actual = os.path.join(
            os.path.dirname(__file__), "docs", "V020_RELEASE_ACCEPTANCE.json")
        with redirect_stderr(io.StringIO()) as output:
            self.assertEqual(
                gate.main(["--version", "0.2.0", "--record", actual]), 2)
        self.assertIn("RELEASE BLOCKED", output.getvalue())

    def test_historical_pre_gate_version_still_unaffected(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main([
                "--version", "0.1.13", "--record", "/does/not/exist"]), 0)

    def test_rc_preview_still_bypasses_without_reading_record(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main([
                "--version", "0.2.0~rc1", "--record", "/does/not/exist"]), 0)

    def test_future_version_with_no_manifest_is_now_fail_closed(self):
        """Before #153 this returned 0 (silently "not applicable").

        That is exactly the latent bypass #153 exists to close: the day
        someone ships v0.3.0, the old hardcoded gate stopped blocking
        anything at all.
        """
        with redirect_stderr(io.StringIO()) as output:
            self.assertEqual(gate.main([
                "--version", "0.3.0", "--record", "/does/not/exist"]), 2)
        self.assertIn("RELEASE BLOCKED", output.getvalue())

    def test_future_version_schema2_manifest_is_validated_by_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "v030.json")
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(fixture(version="0.3.0"), stream)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(gate.main([
                    "--version", "0.3.0", "--record", path]), 0)

    def test_manifest_version_mismatch_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "v030.json")
            with open(path, "w", encoding="utf-8") as stream:
                json.dump(fixture(version="0.3.0"), stream)
            with redirect_stderr(io.StringIO()) as output:
                self.assertEqual(gate.main([
                    "--version", "0.4.0", "--record", path]), 2)
            self.assertIn("RELEASE BLOCKED", output.getvalue())

    def test_schema1_manifest_rejected_for_a_version_other_than_0_2_0(self):
        actual = os.path.join(
            os.path.dirname(__file__), "docs", "V020_RELEASE_ACCEPTANCE.json")
        with redirect_stderr(io.StringIO()) as output:
            self.assertEqual(
                gate.main(["--version", "0.3.0", "--record", actual]), 2)
        self.assertIn("RELEASE BLOCKED", output.getvalue())


if __name__ == "__main__":
    unittest.main()
