"""Check search results and the separate predicate-count protocol."""
import unittest

import compare


class SearchChecks(unittest.TestCase):
    def test_answers(self):
        values = list(range(11))
        for case, answer in [
            ("first_early", 0), ("first_middle", 5), ("first_late", 10),
            ("first_miss", 11), ("last_early", 10), ("last_miss", 11),
            ("any_early", 1), ("any_miss", 0),
        ]:
            self.assertEqual(compare.expected(case, values), (1, answer))

    def test_counts_and_failures(self):
        parse = compare.checked_visits
        self.assertEqual(parse("1 5 6\n1 5 11", 2, "first_middle", 11), [6, 11])
        self.assertEqual(parse("1 0 11", 1, "any_miss", 11), [11])
        for line, case in [
            ("1 5 5", "first_middle"), ("1 4 6", "first_middle"),
            ("1 0 0", "first_early"), ("1 10 12", "last_early"),
            ("1 11 10", "first_miss"), ("1 1 1", "any_miss"),
            ("0 11 11", "last_miss"), ("", "first_miss"),
        ]:
            with self.assertRaises(ValueError):
                parse(line, 1, case, 11)

    def test_batch_validation(self):
        self.assertEqual(compare.checked("0 1 0\n96 1 0", 1, (1, 0)), [96])
        for line in ["0 1 0", "12 1 1", "100 2 0"]:
            with self.assertRaises(ValueError):
                compare.checked("0 1 0\n" + line, 1, (1, 0))


if __name__ == "__main__":
    unittest.main()
