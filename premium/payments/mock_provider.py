from uuid import uuid4


class MockPaymentProvider:
    """Proveedor local de pruebas. No realiza cobros reales."""

    def __init__(self):
        self.subscriptions = {}

    def create_subscription(self, account_id, plan_id):
        if not account_id or not plan_id:
            raise ValueError("account_id y plan_id son obligatorios")

        subscription_id = f"mock_{uuid4().hex}"

        self.subscriptions[subscription_id] = {
            "account_id": account_id,
            "plan_id": plan_id,
            "status": "active",
        }

        return {
            "subscription_id": subscription_id,
            "status": "active",
            "provider": "mock",
        }

    def cancel_subscription(self, subscription_id):
        subscription = self.subscriptions.get(subscription_id)

        if subscription is None:
            return False

        subscription["status"] = "cancelled"
        return True

    def verify_notification(self, payload, headers):
        return False
