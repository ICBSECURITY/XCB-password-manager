import unittest

from premium.features import (
    FREE_FEATURES,
    PREMIUM_FEATURES,
    get_features,
    has_feature,
)


class PremiumFeatureTests(unittest.TestCase):

    def test_free_has_basic_features(self):
        self.assertIn("password_manager", get_features("free"))

    def test_free_does_not_have_audit(self):
        self.assertFalse(has_feature("free", "security_audit"))

    def test_premium_has_audit(self):
        self.assertTrue(has_feature("premium_trial", "security_audit"))

    def test_premium_includes_free_features(self):
        self.assertTrue(FREE_FEATURES.issubset(
            get_features("premium_monthly")
        ))

    def test_premium_features_are_defined(self):
        self.assertTrue(PREMIUM_FEATURES)


if __name__ == "__main__":
    unittest.main()
