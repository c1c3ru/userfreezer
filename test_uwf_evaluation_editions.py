"""Windows de avaliacao (Evaluation Center) e a VM recomendada para a #157.

O EditionID dele tem sufixo Eval. As tres listas de edicoes candidatas a UWF
(detector, broker e script de laboratorio) precisam concordar entre si.
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.path.join(ROOT, "packaging", "windows")
if WINDOWS not in sys.path:
    sys.path.insert(0, WINDOWS)

import os_detect  # noqa: E402
import uwf_ipc_lab  # noqa: E402


def script_editions():
    path = os.path.join(WINDOWS, "os_level", "uwf_lab_stage.ps1")
    with open(path, encoding="utf-8") as stream:
        block = re.search(r"\$allowed = @\((.*?)\)", stream.read(), re.S)
    return set(re.findall(r'"([^"]+)"', block.group(1)))


class EvaluationEditionTests(unittest.TestCase):
    def test_evaluation_is_uwf_candidate_but_never_verified(self):
        for edition in ("EnterpriseEval", "EnterpriseSEval"):
            with self.subTest(edition=edition):
                result = os_detect.classify(26100, edition)
                self.assertEqual(result["strategy"], "uwf")
                self.assertEqual(result["capability_state"], "potential")
                self.assertFalse(result["protection_verified"])

    def test_server_evaluation_stays_unsupported(self):
        for edition in ("ServerStandardEval", "ServerDatacenterEval"):
            with self.subTest(edition=edition):
                self.assertEqual(
                    os_detect.classify(26100, edition)["strategy"], "unsupported")

    def test_all_uwf_edition_lists_agree(self):
        detector = set(os_detect._WIN10_11_NATIVE_EDITIONS)
        self.assertEqual(detector, set(uwf_ipc_lab.SUPPORTED_EDITION))
        self.assertEqual(detector, script_editions())
        self.assertIn("EnterpriseEval", detector)


if __name__ == "__main__":
    unittest.main()
