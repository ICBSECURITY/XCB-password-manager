"""Política de recompensas XCB Coins.

Este módulo calcula recompensas. No almacena saldos ni valida pagos.
El saldo definitivo deberá gestionarse desde el servidor.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RewardPolicy:
    add_credential: int = 0
    copy_password: int = 0


DEFAULT_POLICY = RewardPolicy()

PASSWORD_LENGTH_REWARDS = {
    16: 50,
    20: 100,
    60: 900,
}

PREMIUM_COIN_PRICES = {
    "monthly": 1000,
    "yearly": 24000,
}


def password_generation_reward(length: int) -> int:
    """Devuelve la recompensa configurada según la longitud.

    Las longitudes intermedias no reciben recompensa hasta que
    se configure expresamente su tramo.
    """
    if not isinstance(length, int) or isinstance(length, bool):
        raise TypeError("La longitud debe ser un número entero.")

    if length < 1:
        raise ValueError("La longitud debe ser positiva.")

    return PASSWORD_LENGTH_REWARDS.get(length, 0)


def credential_reward(policy=DEFAULT_POLICY) -> int:
    return policy.add_credential


def copy_reward(policy=DEFAULT_POLICY) -> int:
    return policy.copy_password


def premium_coin_price(period: str) -> int:
    try:
        return PREMIUM_COIN_PRICES[period]
    except KeyError:
        raise ValueError("Periodo Premium no válido.") from None


def can_redeem(balance: int, period: str) -> bool:
    if not isinstance(balance, int) or isinstance(balance, bool):
        raise TypeError("El saldo debe ser un entero.")

    if balance < 0:
        raise ValueError("El saldo no puede ser negativo.")

    return balance >= premium_coin_price(period)
