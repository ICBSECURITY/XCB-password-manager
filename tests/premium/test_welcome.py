import tempfile
import unittest
from pathlib import Path

from premium.coin_ledger import CoinLedger
from premium.welcome import grant_welcome_points, WELCOME_POINTS


class WelcomeRewardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = CoinLedger(Path(self.temp.name) / "welcome.db")
        self.account = "isolated-test-account"

    def tearDown(self):
        self.temp.cleanup()

    def test_first_welcome_grants_24000_points(self):
        self.assertTrue(grant_welcome_points(self.ledger, self.account))
        self.assertEqual(self.ledger.balance(self.account), 24000)

    def test_welcome_is_only_granted_once(self):
        self.assertTrue(grant_welcome_points(self.ledger, self.account))
        self.assertFalse(grant_welcome_points(self.ledger, self.account))
        self.assertEqual(self.ledger.balance(self.account), 24000)

    def test_accounts_are_independent(self):
        grant_welcome_points(self.ledger, self.account)
        self.assertEqual(self.ledger.balance("another-account"), 0)

    def test_empty_account_is_rejected(self):
        with self.assertRaises(ValueError):
            grant_welcome_points(self.ledger, "")


if __name__ == "__main__":
    unittest.main()
