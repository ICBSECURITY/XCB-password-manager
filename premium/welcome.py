"""Recompensa de bienvenida de XCB Points."""

from premium.coin_ledger import DuplicateTransaction

WELCOME_POINTS = 24000


def grant_welcome_points(ledger, account_id):
    if not account_id:
        raise ValueError("Identificador de cuenta obligatorio.")

    event_id = f"welcome:{account_id}:initial"

    try:
        ledger.reward(
            event_id,
            account_id,
            WELCOME_POINTS,
            "Recompensa de bienvenida: 24.000 XCB Points",
        )
        return True
    except DuplicateTransaction:
        return False
