"""python3 test_clients.py — offline, no keys or SDK needed."""
import csv
import io
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from clients import attach, export, period


class TestClients(unittest.TestCase):
    def test_utc_boundaries(self):
        self.assertEqual(period("2026-12"), {"since": "2026-12-01T00:00:00Z", "until": "2027-01-01T00:00:00Z"})
        self.assertEqual(period("2028-02")["until"], "2028-03-01T00:00:00Z")
        with self.assertRaises(ValueError):
            period("2026-13")

    def test_key_has_one_owner(self):
        owners = {"old": "b"}
        attach(owners, "old", "b")
        attach(owners, "new", "b")
        with self.assertRaises(ValueError):
            attach(owners, "old", "a")
        self.assertEqual(owners, {"old": "b", "new": "b"})

    def test_separate_statements(self):
        owners = {"one": "a", "old": "b", "new": "b", "unused": "c"}
        rows = [
            dict(key_id="one", capability="alpha", calls=2, settled=1, charged="0.002"),
            dict(key_id="old", capability="beta", calls=2, settled=1, charged="0.0004"),
            dict(key_id="new", capability="beta", calls=1, settled=1, charged="0.002"),
            dict(key_id="new", capability="gamma", calls=1, settled=1, charged="0.000005"),
            dict(key_id=None, capability="private", calls=3, settled=3, charged="4"),
        ]
        with TemporaryDirectory() as folder, redirect_stdout(io.StringIO()) as message:
            for _ in range(2):
                export(rows, owners, "2026-12", Decimal("10"), Path(folder))
            self.assertIn("未分配的 3 次", message.getvalue())

            def read(name):
                with (Path(folder) / (name + ".csv")).open(encoding="utf-8-sig") as f:
                    return list(csv.reader(f))[1:]

            a, b, c = map(read, "abc")
            self.assertEqual([row[2] for row in a], ["alpha", "合计"])
            self.assertEqual([row[2] for row in b], ["beta", "gamma", "合计"])
            self.assertEqual(b[0][3:6], ["3", "2", "0.0024"])
            self.assertEqual(b[-1][3:], ["4", "3", "0.002405", "0.000241", "0.002646"])
            self.assertEqual(c, [["c", "2026-12", "合计", "0", "0", "0", "0", "0"]])


if __name__ == "__main__":
    unittest.main()
