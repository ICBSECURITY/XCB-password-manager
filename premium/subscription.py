"""Gestión local del estado de suscripciones XCB."""

from dataclasses import dataclass
from datetime import datetime, timezone

from premium.trial import trial_expiration


@dataclass
class Subscription:
    account_id: str
    plan: str
    started_at: datetime
    expires_at: datetime
    status: str = "active"
    auto_renew: bool = False

    def is_active(self, now=None):
        now = now or datetime.now(timezone.utc)

        if self.status != "active":
            return False

        return now < self.expires_at

    def cancel(self):
        self.auto_renew = False
        self.status = "cancelled"


def create_trial(account_id, amount=2, unit="months", start=None):
    if not account_id:
        raise ValueError("Identificador de cuenta obligatorio.")

    start = start or datetime.now(timezone.utc)

    expiration = trial_expiration(amount, unit, start)

    return Subscription(
        account_id=account_id,
        plan="premium_trial",
        started_at=start,
        expires_at=expiration,
        status="active",
        auto_renew=False,
    )


def create_coin_subscription(account_id, period, start=None):
    if not account_id:
        raise ValueError("Identificador de cuenta obligatorio.")

    start = start or datetime.now(timezone.utc)

    if period == "monthly":
        expiration = trial_expiration(1, "months", start)
    elif period == "yearly":
        expiration = trial_expiration(1, "years", start)
    else:
        raise ValueError("Periodo de suscripción no válido.")

    return Subscription(
        account_id=account_id,
        plan=f"premium_{period}",
        started_at=start,
        expires_at=expiration,
        status="active",
        auto_renew=False,
    )
