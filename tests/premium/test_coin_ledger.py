import tempfile
import unittest
from pathlib import Path

from premium.coin_ledger import (
    CoinLedger,
    InsufficientCoins,
    DuplicateTransaction,
)


class CoinLedgerTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "coins.db"
        self.ledger = CoinLedger(self.database)
        self.account = "test-account"

    def tearDown(self):
        self.temp.cleanup()

    def test_initial_balance_is_zero(self):
        self.assertEqual(self.ledger.balance(self.account), 0)

    def test_register_reward(self):
        balance = self.ledger.reward(
            "event-001", self.account, 100
        )
        self.assertEqual(balance, 100)

    def test_prevent_duplicate_event(self):
        self.ledger.reward("event-002", self.account, 100)

        with self.assertRaises(DuplicateTransaction):
            self.ledger.reward("event-002", self.account, 100)

        self.assertEqual(self.ledger.balance(self.account), 100)

    def test_redeem_monthly_premium(self):
        self.ledger.reward("event-003", self.account, 1500)
        balance = self.ledger.redeem_premium(
            "event-004", self.account, "monthly"
        )
        self.assertEqual(balance, 500)

    def test_redeem_yearly_premium(self):
        self.ledger.reward("event-005", self.account, 24500)
        balance = self.ledger.redeem_premium(
            "event-006", self.account, "yearly"
        )
        self.assertEqual(balance, 500)

    def test_prevent_negative_balance(self):
        with self.assertRaises(InsufficientCoins):
            self.ledger.redeem_premium(
                "event-007", self.account, "monthly"
            )

        self.assertEqual(self.ledger.balance(self.account), 0)

    def test_history(self):
        self.ledger.reward("event-008", self.account, 100)
        history = self.ledger.history(self.account)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["amount"], 100)
        self.assertEqual(history[0]["type"], "reward")

    def test_accounts_are_separated(self):
        self.ledger.reward("event-009", self.account, 100)
        self.assertEqual(self.ledger.balance("another-account"), 0)


if __name__ == "__main__":
    unittest.main()
