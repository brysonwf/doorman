#!/usr/bin/env python3
"""The SIM card's icon and facts, with a made-up modem. Run: python3 test/test_sim.py"""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from doormanlib import sim

WITH = {"/m": {sim.MODEM: {"Sim": "/sim/1", "State": 8, "SignalQuality": (71, True), "AccessTechnologies": 1 << 14,
                           "UnlockRequired": 3, "OwnNumbers": ["5550100"], "PrimarySimSlot": 2, "SimSlots": ["/", "/sim/1"]},
               sim.CELL: {"OperatorName": "Test Mobile", "RegistrationState": 1}}}
WITHOUT = {"/m": {sim.MODEM: {"Sim": "/", "State": -1}}}


class SimTest(unittest.TestCase):
    def test_facts(self):
        self.assertIsNone(sim.card(WITHOUT))
        _path, faces = sim.card(WITH)
        out = dict(sum((rows for _n, rows in sim.facts(faces[sim.MODEM], faces[sim.CELL], {"SimIdentifier": "89"}, 2)), []))
        self.assertEqual((out["Carrier"], out["Slot"], out["Type"], out["Lock"], out["Signal"], out["ICCID (the card)"]),
                         ("Test Mobile", "2 of 2", "LTE", "None", "71 %", "89"))
        self.assertNotIn("EID (for eSIMs)", out)

    def test_icon_follows_the_card(self):
        with tempfile.TemporaryDirectory() as desk, mock.patch.object(sim, "read") as read, \
                mock.patch.object(sim.GLib, "timeout_add_seconds", return_value=1) as later:
            read.return_value = WITH
            icon = sim.Desktop(mock.Mock(), desk)
            self.assertTrue(os.path.exists(icon.file))
            read.return_value = WITHOUT
            icon.look(1)                                          # not at once: the modem may be starting again
            self.assertTrue(os.path.exists(icon.file))
            later.assert_called_with(sim.GONE_AFTER, icon.look, sim.GONE_AFTER)
            icon.look(sim.GONE_AFTER)
            self.assertFalse(os.path.exists(icon.file))
            read.return_value = WITH
            icon.look(1)
            self.assertTrue(os.path.exists(icon.file))


if __name__ == "__main__":
    unittest.main()
