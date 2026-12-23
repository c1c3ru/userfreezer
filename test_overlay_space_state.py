#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only disk-space diagnostic for #154: clear degraded/critical alerts.

Service "Running" and the application-level API being healthy say nothing
about whether the volume the overlay lives on is about to fill up. This
covers the new `overlay_space_state()` (never invents a number on lookup
failure), its wiring into the Broker status row, and its allowlisted,
anonymized export field.
"""
import json
import os
import tempfile
import unittest
import uuid

from admin_ipc import Broker, overlay_space_state
from ui.diagnostic_export import sanitize_diagnostic


def msg(action, target=None):
    obj = {"v": 1, "id": str(uuid.uuid4()), "action": action}
    if target is not None:
        obj["target"] = target
    return json.dumps(obj).encode("utf-8")


class OverlaySpaceStateTests(unittest.TestCase):
    def test_plenty_of_free_space_is_ok(self):
        result = overlay_space_state(
            "/any/path", usage=lambda p: (1000, 200, 800))
        self.assertEqual(result, {
            "state": "ok", "total_bytes": 1000, "free_bytes": 800,
            "free_percent": 80})

    def test_low_free_space_is_degraded(self):
        result = overlay_space_state(
            "/any/path", usage=lambda p: (1000, 900, 100))
        self.assertEqual(result["state"], "degraded")
        self.assertEqual(result["free_percent"], 10)

    def test_very_low_free_space_is_critical(self):
        result = overlay_space_state(
            "/any/path", usage=lambda p: (1000, 970, 30))
        self.assertEqual(result["state"], "critical")
        self.assertEqual(result["free_percent"], 3)

    def test_boundaries_are_exclusive_of_the_safe_side(self):
        degraded_boundary = overlay_space_state(
            "/any/path", usage=lambda p: (100, 85, 15))
        self.assertEqual(degraded_boundary["state"], "degraded")
        ok_boundary = overlay_space_state(
            "/any/path", usage=lambda p: (100, 84, 16))
        self.assertEqual(ok_boundary["state"], "ok")
        critical_boundary = overlay_space_state(
            "/any/path", usage=lambda p: (100, 95, 5))
        self.assertEqual(critical_boundary["state"], "critical")

    def test_lookup_failure_never_invents_a_value(self):
        def boom(_path):
            raise OSError("volume indisponivel")
        self.assertEqual(overlay_space_state("/any/path", usage=boom), {
            "state": "unavailable", "total_bytes": None, "free_bytes": None,
            "free_percent": None})

    def test_nonsensical_usage_result_is_unavailable_not_guessed(self):
        for bad in [(0, 0, 0), (-1, 0, 5), (10, 5, -1), ("x", "y", "z")]:
            with self.subTest(bad=bad):
                result = overlay_space_state("/any/path", usage=lambda p: bad)
                self.assertEqual(result["state"], "unavailable")
                self.assertIsNone(result["free_bytes"])

    def test_default_uses_real_shutil_disk_usage(self):
        result = overlay_space_state(tempfile.gettempdir())
        self.assertIn(result["state"], ("ok", "degraded", "critical"))
        self.assertIsInstance(result["free_percent"], int)


class BrokerOverlaySpaceWiringTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target = os.path.join(self.temp.name, "alvo")
        os.makedirs(self.target)
        self.config = os.path.join(self.temp.name, "config.json")
        self.status = os.path.join(self.temp.name, "status.json")
        with open(self.config, "w", encoding="utf-8") as f:
            json.dump({"targets": [{"target": self.target}]}, f)
        with open(self.status, "w", encoding="utf-8") as f:
            json.dump({"state": "healthy", "protection_scope": "application-level",
                       "last_enforcement_utc": "2026-10-28T00:00:00Z",
                       "targets": [{"target": self.target, "state": "healthy"}]}, f)
        self.broker = Broker(self.config, self.status, audit=lambda *a: None)

    def test_status_row_carries_overlay_space_for_real_target_volume(self):
        reply = self.broker.process(msg("status"), is_admin=False)
        self.assertTrue(reply["ok"], reply)
        row = reply["result"]["targets"][0]
        self.assertIn("overlay_space", row)
        self.assertIn(row["overlay_space"]["state"],
                      ("ok", "degraded", "critical", "unavailable"))

    def test_sanitized_export_keeps_only_state_and_percent(self):
        reply = self.broker.process(msg("status"), is_admin=False)
        safe = sanitize_diagnostic(reply["result"])
        space = safe["targets"][0]["overlay_space"]
        self.assertEqual(set(space), {"state", "free_percent"})
        self.assertIn(space["state"], ("ok", "degraded", "critical", "unavailable"))

    def test_sanitized_export_rejects_unknown_space_state(self):
        reply = self.broker.process(msg("status"), is_admin=False)
        reply["result"]["targets"][0]["overlay_space"] = {
            "state": "definitely-fine", "total_bytes": 999999999999}
        safe = sanitize_diagnostic(reply["result"])
        self.assertEqual(safe["targets"][0]["overlay_space"]["state"], "unavailable")

    def test_sanitized_export_never_leaks_raw_byte_totals(self):
        reply = self.broker.process(msg("status"), is_admin=False)
        safe = sanitize_diagnostic(reply["result"])
        dumped = json.dumps(safe)
        self.assertNotIn("total_bytes", dumped)
        self.assertNotIn("free_bytes", dumped)


if __name__ == "__main__":
    unittest.main()
