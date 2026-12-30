"""Regression tests for issue scope and reuse of edition evidence (#153)."""
import unittest

from test_release_acceptance_gate_edition import UWF, WIN7, edition, fixture, gate, url


class EditionEvidenceTests(unittest.TestCase):
    def test_global_requirements_cannot_certify_an_edition(self):
        for issue in ("49", "56", "63"):
            with self.subTest(issue=issue):
                data = fixture([UWF], [edition("10", "Education", url(issue))])
                data["version"] = "0.2.0"
                with self.assertRaisesRegex(ValueError, "10/Education.*#54"):
                    gate.validate_release_acceptance(data)

    def test_unrelated_link_cannot_be_mixed_with_valid_evidence(self):
        data = fixture([UWF], [edition("7", "Embedded", url("54"), url("49"))])
        with self.assertRaisesRegex(ValueError, "7/Embedded.*#54"):
            gate.validate_release_acceptance(data)

    def test_one_comment_cannot_cover_two_editions_or_versions(self):
        for capability, issue, version, name, other_version, other_name in (
                (UWF, "54", "10", "Education", "10", "Core"),
                (UWF, "54", "10", "Education", "11", "Education"),
                (WIN7, "150", "7", "Professional", "7", "Ultimate")):
            with self.subTest(version=other_version, edition=other_name):
                data = fixture([capability], [
                    edition(version, name, url(issue)),
                    edition(other_version, other_name, url(issue))])
                with self.assertRaisesRegex(ValueError, "reutilizada"):
                    gate.validate_release_acceptance(data)

    def test_partially_shared_evidence_blocks_in_both_orders(self):
        entries = [edition("10", "Education", url("54"), url("54", 556)),
                   edition("10", "Core", url("54", 557), url("54", 556))]
        for ordered in (entries, entries[::-1]):
            with self.subTest(first=ordered[0]["edition"]):
                data = fixture([UWF], ordered)
                data["issues"]["54"]["evidence"].extend([url("54", 556), url("54", 557)])
                with self.assertRaisesRegex(ValueError, "reutilizada"):
                    gate.validate_release_acceptance(data)

    def test_separate_comments_in_one_issue_pass(self):
        data = fixture([UWF], [edition("10", "Education", url("54")),
                               edition("10", "Core", url("54", 556))])
        data["issues"]["54"]["evidence"].append(url("54", 556))
        self.assertEqual(gate.validate_release_acceptance(data), [])

    def test_wrong_issue_url_rejected_even_with_edition_link_intact(self):
        data = fixture([UWF], [edition("10", "Education", url("54"))])
        data["issues"]["54"]["evidence"].append(url("63"))
        with self.assertRaisesRegex(ValueError, "URLs .*issue #54"):
            gate.validate_release_acceptance(data)


if __name__ == "__main__":
    unittest.main()
