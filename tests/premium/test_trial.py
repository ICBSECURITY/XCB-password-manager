import unittest
from datetime import datetime, timezone

from premium.trial import trial_expiration


class TrialTests(unittest.TestCase):

    def test_two_month_trial(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        result = trial_expiration(2, "months", start)
        self.assertEqual(result.month, 3)
        self.assertEqual(result.day, 1)

    def test_custom_days(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        result = trial_expiration(10, "days", start)
        self.assertEqual(result.day, 11)

    def test_invalid_duration(self):
        with self.assertRaises(ValueError):
            trial_expiration(0, "days")

    def test_invalid_unit(self):
        with self.assertRaises(ValueError):
            trial_expiration(2, "centuries")


if __name__ == "__main__":
    unittest.main()
