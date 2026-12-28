import unittest

from premium.coins import (
    PASSWORD_LENGTH_REWARDS,
    RewardPolicy,
    password_generation_reward,
    premium_coin_price,
    can_redeem,
)


class XcbCoinsTests(unittest.TestCase):

    def test_reward_for_16_characters(self):
        self.assertEqual(password_generation_reward(16), 50)

    def test_reward_for_20_characters(self):
        self.assertEqual(password_generation_reward(20), 100)

    def test_reward_for_60_characters(self):
        self.assertEqual(password_generation_reward(60), 900)

    def test_unconfigured_length_has_no_reward(self):
        self.assertEqual(password_generation_reward(30), 0)

    def test_invalid_length(self):
        with self.assertRaises(ValueError):
            password_generation_reward(0)

    def test_monthly_premium_price(self):
        self.assertEqual(premium_coin_price("monthly"), 1000)

    def test_yearly_premium_price(self):
        self.assertEqual(premium_coin_price("yearly"), 24000)

    def test_monthly_redemption(self):
        self.assertTrue(can_redeem(1000, "monthly"))
        self.assertFalse(can_redeem(999, "monthly"))

    def test_yearly_redemption(self):
        self.assertTrue(can_redeem(24000, "yearly"))
        self.assertFalse(can_redeem(23999, "yearly"))

    def test_reward_policy_is_configurable(self):
        policy = RewardPolicy(
            add_credential=20,
            copy_password=5,
        )
        self.assertEqual(policy.add_credential, 20)
        self.assertEqual(policy.copy_password, 5)


if __name__ == "__main__":
    unittest.main()
