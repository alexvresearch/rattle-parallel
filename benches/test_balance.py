"""Check timing attribution and the archived balance output format."""
import unittest
from unittest.mock import patch

import balance


class BalanceChecks(unittest.TestCase):
    @patch("balance.subprocess.run")
    def test_both_directions(self, run):
        # The first full batch and first tiny batch are warmups.
        for first, sequence in enumerate(("123", "231", "312", "132", "213", "321")):
            ops = list(map(int, sequence))
            stream = [8192, 8192, 8895972835664] + [9] * 7 + [0, 8, 7, 6] + ops
            stream += [9] * 3 + [t + 10 for t in ops]
            run.return_value.stdout = " ".join(map(str, stream))
            row = balance.sample("app", "clustered", 4, first, 1024)
            self.assertEqual(row[3:], (0, 8, 7, 6, 1, 2, 3, 11, 12, 13))
            self.assertEqual(run.call_args.args[0][-1], "--costs")

    @patch("balance.subprocess.run")
    def test_no_work_and_bad_results(self, run):
        stream = [16384, 0, 103081443328] + [1] * 20
        for index in (0, 1, 2, 5, 13, 22):
            broken = stream.copy()
            broken[index] = -1
            run.return_value.stdout = " ".join(map(str, broken))
            with self.assertRaises(ValueError):
                balance.sample("app", "clustered", 2, 0, 0)

    @patch("balance.subprocess.run")
    def test_original_profile(self, run):
        run.return_value.stdout = "8192 256 8895972835664 1 1 1 1 1 8 9 2 3 1"
        self.assertEqual(balance.sample("app", "uniform", 4, 1),
                         (8192, 256, 8895972835664, 8, 9, 1, 2, 3))
        self.assertNotIn("--costs", run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
