import unittest
from datetime import datetime, timezone

from premium.subscription import (
    create_trial,
    create_coin_subscription,
)


class SubscriptionTests(unittest.TestCase):

    def setUp(self):
        self.start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def test_two_month_trial(self):
        sub = create_trial("user-1", start=self.start)
        self.assertEqual(sub.plan, "premium_trial")
        self.assertEqual(sub.expires_at.month, 3)
        self.assertTrue(sub.is_active(self.start))

    def test_custom_trial(self):
        sub = create_trial(
            "user-2", 14, "days", self.start
        )
        self.assertEqual(sub.expires_at.day, 15)

    def test_monthly_coin_subscription(self):
        sub = create_coin_subscription(
            "user-3", "monthly", self.start
        )
        self.assertEqual(sub.plan, "premium_monthly")
        self.assertEqual(sub.expires_at.month, 2)

    def test_yearly_coin_subscription(self):
        sub = create_coin_subscription(
            "user-4", "yearly", self.start
        )
        self.assertEqual(sub.expires_at.year, 2027)

    def test_expired_subscription(self):
        sub = create_trial("user-5", start=self.start)
        self.assertFalse(
            sub.is_active(datetime(2026, 4, 1, tzinfo=timezone.utc))
        )

    def test_cancel_subscription(self):
        sub = create_trial("user-6", start=self.start)
        sub.cancel()
        self.assertFalse(sub.is_active(self.start))
        self.assertFalse(sub.auto_renew)

    def test_invalid_period(self):
        with self.assertRaises(ValueError):
            create_coin_subscription(
                "user-7", "weekly", self.start
            )


if __name__ == "__main__":
    unittest.main()
