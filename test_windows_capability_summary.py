"""A apresentação de capacidade não confunde candidatura com proteção."""
import unittest
from ui.protection_setup import capability_info


class WindowsCapabilitySummaryTests(unittest.TestCase):
    def test_unknown_edition_exposes_diagnostic(self):
        result = capability_info(26100, 'unknown-edition')
        self.assertEqual(result['strategy'], 'unsupported')
        self.assertEqual(result['capability_state'], 'unknown')
        self.assertEqual(result['availability_state'], 'unknown')
        self.assertIn('EditionID', result['description'])
        self.assertFalse(result['os_filter_verified'])

    def test_uwf_potential_is_not_available_or_verified(self):
        result = capability_info(26100, 'Enterprise')
        self.assertEqual(result['capability_state'], 'potential')
        self.assertEqual(result['availability_state'], 'unverified')
        self.assertFalse(result['os_filter_verified'])
        self.assertFalse(result['external_write_rollback_available'])


if __name__ == '__main__':
    unittest.main()
