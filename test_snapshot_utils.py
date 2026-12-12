# test_snapshot_utils.py

import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO

from filament_calculations import spool_initial_weight, spool_price
from snapshot_utils import compare_snapshots


def _spool(spool_id, remaining, price=20.0, initial=1000.0):
    return {"id": spool_id, "price": price, "initial_weight": initial,
            "remaining_weight": remaining, "filament": {"name": f"Spool {spool_id}"}}


class TestCompareSnapshots(unittest.TestCase):
    def test_usage_refill_and_nulls(self):
        before = [
            _spool(1, 800.0),                          # used 300g -> $6.00
            _spool(2, 100.0),                          # refilled to 1000g -> not usage
            _spool(3, 500.0, price=None, initial=None),  # old snapshot with nulls -> 0 cost, no crash
        ]
        after = [_spool(1, 500.0), _spool(2, 1000.0), _spool(3, 400.0, price=None, initial=None)]

        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, data in (("a.json", before), ("b.json", after)):
                path = os.path.join(tmp, name)
                with open(path, "w") as f:
                    json.dump(data, f)
                paths.append(path)
            with redirect_stdout(StringIO()):
                weight, cost = compare_snapshots(*paths)

        self.assertAlmostEqual(weight, 400.0)  # 300 + 100, refill ignored
        self.assertAlmostEqual(cost, 6.0)


class TestSpoolFallbacks(unittest.TestCase):
    def test_falls_back_to_filament(self):
        spool = {"price": None, "initial_weight": None, "filament": {"price": 25.0, "weight": 750.0}}
        self.assertEqual(spool_price(spool), 25.0)
        self.assertEqual(spool_initial_weight(spool), 750.0)

    def test_spool_values_win_and_missing_is_zero(self):
        self.assertEqual(spool_price({"price": 18.0, "filament": {"price": 25.0}}), 18.0)
        self.assertEqual(spool_initial_weight({"filament": {}}), 0.0)


if __name__ == "__main__":
    unittest.main()
