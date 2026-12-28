import unittest

from premium.payments.mock_provider import MockPaymentProvider


class TestMockPaymentProvider(unittest.TestCase):

    def setUp(self):
        self.provider = MockPaymentProvider()

    def test_create_subscription(self):
        result = self.provider.create_subscription("account-1", "premium_monthly")
        self.assertEqual(result["status"], "active")
        self.assertEqual(result["provider"], "mock")

    def test_cancel_subscription(self):
        result = self.provider.create_subscription("account-1", "premium_monthly")
        self.assertTrue(
            self.provider.cancel_subscription(result["subscription_id"])
        )

    def test_cancel_unknown_subscription(self):
        self.assertFalse(self.provider.cancel_subscription("unknown"))

    def test_missing_account(self):
        with self.assertRaises(ValueError):
            self.provider.create_subscription("", "premium_monthly")

    def test_missing_plan(self):
        with self.assertRaises(ValueError):
            self.provider.create_subscription("account-1", "")


if __name__ == "__main__":
    unittest.main()
