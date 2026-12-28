from abc import ABC, abstractmethod


class PaymentProvider(ABC):
    """Interfaz común para proveedores de suscripciones."""

    @abstractmethod
    def create_subscription(self, account_id, plan_id):
        raise NotImplementedError

    @abstractmethod
    def cancel_subscription(self, subscription_id):
        raise NotImplementedError

    @abstractmethod
    def verify_notification(self, payload, headers):
        raise NotImplementedError
