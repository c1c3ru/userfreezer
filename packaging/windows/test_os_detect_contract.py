"""Contratos de classificação conservadora, sem operações sobre volumes."""
import os
import sys
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import os_detect


class ConservativeClassificationTests(unittest.TestCase):
    def test_supported_os_editions_are_candidates_only(self):
        cases = [(7601, 'Embedded', 'ewf_fbwf'), (19045, 'Education', 'uwf'),
                 (22631, 'Enterprise', 'uwf'), (26300, 'IoTEnterprise', 'uwf'),
                 (28000, 'Enterprise', 'uwf'), (26100, 'CoreSingleLanguage', 'vhdx_diff'),
                 (19045, 'ProfessionalN', 'vhdx_diff')]
        for build, edition, expected in cases:
            with self.subTest(build=build, edition=edition):
                result = os_detect.classify(build, edition)
                self.assertEqual(result['strategy'], expected)
                self.assertEqual(result['capability_state'], 'potential')
                self.assertEqual(result['availability_state'], 'unverified')
                self.assertFalse(result['protection_verified'])

    def test_unknown_build_never_assumes_client_edition(self):
        for build in (1, 7599, 10241, 20348, 99999, 999999):
            with self.subTest(build=build):
                result = os_detect.classify(build, 'Enterprise')
                self.assertEqual(result['windows_version'], 'desconhecida')
                self.assertEqual(result['strategy'], 'unsupported')
                self.assertEqual(result['capability_state'], 'unknown')
                self.assertFalse(result['protection_verified'])

    def test_unknown_edition_invalid_and_missing_fail_closed(self):
        for edition in ('ServerStandard', 'NewEdition', '', None, [], 123):
            with self.subTest(edition=edition):
                result = os_detect.classify(26100, edition)
                self.assertEqual(result['strategy'], 'unsupported')
                self.assertEqual(result['capability_state'], 'unknown')
                self.assertEqual(result['availability_state'], 'unknown')
                self.assertTrue(result['reason'])
                self.assertFalse(result['protection_verified'])

    def test_build_invalid_types_fail_closed(self):
        for build in (None, '19045', -1, True, 22631.0, [], {}):
            with self.subTest(build=build):
                result = os_detect.classify(build, 'Enterprise')
                self.assertEqual(result['strategy'], 'unsupported')
                self.assertEqual(result['capability_state'], 'unknown')
                self.assertFalse(result['protection_verified'])

    def test_win7_rtm_and_unsupported_known_os_stay_unsupported(self):
        for build, edition in ((7600, 'Embedded'), (7601, 'Professional'), (9200, 'Professional')):
            with self.subTest(build=build, edition=edition):
                result = os_detect.classify(build, edition)
                self.assertEqual(result['strategy'], 'unsupported')
                self.assertEqual(result['capability_state'], 'unsupported')
                self.assertEqual(result['availability_state'], 'unsupported')

    def test_detect_fails_closed_when_registry_unavailable(self):
        with patch.object(os_detect, 'get_os_info', side_effect=OSError('registry denied')):
            result = os_detect.detect_strategy()
        self.assertEqual(result['strategy'], 'unsupported')
        self.assertEqual(result['capability_state'], 'unknown')
        self.assertFalse(result['protection_verified'])
        self.assertTrue(result['reason'])
        self.assertEqual(result['build'], 0)
        self.assertEqual(result['product_name'], '')
        self.assertEqual(set(result), {'windows_version', 'edition', 'strategy', 'reason',
                                      'capability_state', 'availability_state',
                                      'protection_verified', 'build', 'product_name'})

    def test_invalid_registry_build_treated_as_unknown(self):
        fake = Mock()
        fake.QueryValueEx.side_effect = lambda key, name: ({'EditionID': 'Enterprise',
                                                            'CurrentBuildNumber': 'not-a-build',
                                                            'ProductName': 'Windows'}[name], 1)
        with patch.object(os_detect, 'winreg', fake):
            result = os_detect.detect_strategy()
        self.assertEqual(result['strategy'], 'unsupported')
        self.assertEqual(result['capability_state'], 'unknown')
        fake.CloseKey.assert_called_once()


if __name__ == '__main__':
    unittest.main()
