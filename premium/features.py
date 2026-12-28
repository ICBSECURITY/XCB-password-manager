"""Funciones y permisos de las ediciones XCB."""

FREE_FEATURES = {
    "password_manager",
    "basic_password_generator",
    "clipboard_guard",
    "auto_lock",
}

PREMIUM_FEATURES = {
    "xcb_panic_lock",
    "security_audit",
    "weak_password_detection",
    "duplicate_password_detection",
    "password_history",
    "configurable_auto_lock",
    "encrypted_automated_backups",
    "security_reports",
    "advanced_customization",
    "vault_protection",
    "multi_vault",
    "advanced_password_generator",
    "activity_history",
}

PLANS = {
    "free": {
        "name": "XCB Password Manager Free",
        "price": 0,
        "currency": "EUR",
        "interval": None,
    },
    "premium_monthly": {
        "name": "XCB Password Manager Premium Monthly",
        "price": 10,
        "currency": "EUR",
        "interval": "month",
    },
    "premium_yearly": {
        "name": "XCB Password Manager Premium Yearly",
        "price": 15,
        "currency": "EUR",
        "interval": "year",
    },
}


def get_features(plan):
    if plan in ("premium_monthly", "premium_yearly", "premium_trial"):
        return FREE_FEATURES | PREMIUM_FEATURES

    return FREE_FEATURES.copy()


def has_feature(plan, feature):
    return feature in get_features(plan)
