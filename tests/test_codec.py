"""Round trips, counterexamples and independent decisions for short grants."""

import itertools
import json
import subprocess
import sys
import unittest

import numpy as np

from onebyte import native, replay
from onebyte.core import mask, prefix, size, solve_pair
from onebyte.native import ROOT
from onebyte.network import schedules


class CodecTests(unittest.TestCase):
    def test_figure_one(self):
        result = subprocess.check_output(
            [sys.executable, "-B", str(ROOT / "examples/verify_example.py")]
        )
        example = json.loads(result)
        self.assertEqual(example["restored_samples"], 192)
        self.assertEqual(example["candidate_counts"][0], [64, 32, 16, 8, 4, 3, 2, 1])
        self.assertEqual(example["prepared_hex"][2][:3], ["B3", "B2", "A9"])

    def test_protected_two_survivors(self):
        for h, a in [(4, 1), (6, 2), (7, 1)]:
            for sh, (i, j) in itertools.product(
                range(4), itertools.combinations(range(3), 2)
            ):
                for d in ({i: 7, j: -3}, {i: -35, j: 0}):
                    for x in range(1 << h):
                        seen = {
                            t: prefix((x + d[t]) & mask(h), h, a, t)
                            & mask(size(h, a, t, t == sh))
                            for t in d
                        }
                        self.assertEqual(solve_pair(seen, d, h, a, sh), x)

    def test_counterexample_to_uniform_improvement(self):
        # Short B and absent A. Origin zero in B and B-to-C shift -3.
        def word(x, omit_parity):
            full = prefix((x - 3) % 1024, 10, 4, 2)
            if omit_parity:
                full = (full & 15) | ((full >> 5) << 4)
            return full & 63

        def possible(cut):
            return [x for x in range(64) if word(x, cut) == word(0, cut)]

        self.assertEqual(possible(False), [0])
        self.assertEqual(possible(True), [0, 53])

    def test_budget_and_certification(self):
        y = replay.prepare(np.zeros((432, 8), dtype="i4"), 16, 8)
        self.assertEqual(y.m, 1)
        self.assertTrue(y.r.all())
        self.assertFalse(y.s.any())
        self.assertTrue(y.cert.all())
        for mode in native.POLICIES:
            for g in schedules(y).values():
                b, e, cap = replay.lens(y, mode, g)
                self.assertTrue((b + e <= cap).all())

    def test_quantization(self):
        raw = np.array([-1.0, 1.0, 3.0, 1e5])
        q, d = replay.quant(raw, 16)
        self.assertEqual(d, 2)
        self.assertEqual(q.tolist(), [0, 0, 2, 32767])
        wide, _ = replay.quant(raw, 24, True)
        self.assertEqual(wide.tolist(), [-1, 1, 3, 100000])

    def test_reject_implicit_float_input(self):
        with self.assertRaises(ValueError):
            replay.prepare(np.zeros((480, 8)), 16, 8)
        with self.assertRaises(ValueError):
            replay.prepare(np.full((480, 8), 32768), 16, 8)
        with self.assertRaises(ValueError):
            replay.prepare(np.zeros((479, 8), dtype=int), 16, 8)


@unittest.skipUnless(native.LIB.is_file(), "optional native library has not been built")
class NativeTests(unittest.TestCase):
    def setUp(self):
        self.lib = native.library()

    def test_serialized_example(self):
        z = json.loads((ROOT / "examples/example.json").read_text(encoding="utf8"))
        frames = np.ascontiguousarray(
            np.asarray(z["frames"], dtype="i4").transpose(1, 2, 0)
        )
        p, _ = native.pack(self.lib, frames, 16, 10, 128, "R", 2)
        for i, n in enumerate([4, 4, 3]):
            self.assertEqual(
                bytes(p[i]["e"][6 : 6 + n]),
                bytes.fromhex("".join(z["prepared_hex"][i][:n])),
            )
        p[0]["ne"] = 0
        p[0]["e"][:] = 0
        recovered = np.empty_like(frames)
        result = self.lib.receive(native.ptr(p), 16, 128, 0, native.ptr(recovered))
        self.assertEqual(result, 1)
        np.testing.assert_array_equal(recovered, frames)

    def test_saturation_and_wide_control(self):
        from onebyte.studies import mcd_array

        fake = np.random.default_rng(37).normal(0, 4, (150000, 8))
        fake[:, 4] += 85000.0
        rows = mcd_array(fake, 0)
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows["Q24/own"]["po3_clipped"], 120000)
        self.assertEqual(rows["Wide/own"]["clipped"], 0)

    def test_all_controls(self):
        rng = np.random.default_rng(31)
        for b in [16, 24]:
            x = rng.integers(-(1 << (b - 1)), 1 << (b - 1), (480, 8), dtype="i4")
            y = replay.prepare(x, b, 8)
            cases = replay.bank(y, self.lib, native.POLICIES)
            for k in ("R", "L", "P"):
                self.assertTrue((cases[k] == y.r[:, None, None]).all())
            for short in range(4):
                packets = [
                    native.pack(self.lib, y.f, b, y.m, y.B, mode, short)[0]
                    for mode in "SUV"
                ]
                np.testing.assert_array_equal(packets[0], packets[1])
                for k in ("nb", "ne"):
                    np.testing.assert_array_equal(packets[1][k], packets[2][k])
                if short == 2:
                    np.testing.assert_array_equal(packets[1], packets[2])

    def test_network(self):
        from onebyte.studies import synthetic

        row = synthetic()
        self.assertEqual(row["network_rows"], 72)
        self.assertEqual([row["received" + k] for k in "RSUV"], [6586, 998, 6157, 6586])
