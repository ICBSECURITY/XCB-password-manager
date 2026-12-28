"""Registro local de movimientos XCB Coins.

Prototipo de desarrollo. El servidor será la autoridad del saldo
en la futura versión conectada.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone

from premium.coins import premium_coin_price


DEFAULT_DB = (
    Path.home()
    / ".local"
    / "share"
    / "xcb-password-manager"
    / "coins.db"
)


class CoinLedgerError(Exception):
    pass


class InsufficientCoins(CoinLedgerError):
    pass


class DuplicateTransaction(CoinLedgerError):
    pass


class CoinLedger:

    def __init__(self, database=DEFAULT_DB):
        self.database = Path(database)
        self.database.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )
        self._initialize()
        try:
            self.database.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(
            self.database,
            timeout=10,
        )
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS coin_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    account_id TEXT NOT NULL,
                    amount INTEGER NOT NULL,
                    transaction_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    CHECK(amount != 0),
                    CHECK(transaction_type IN ('reward', 'redemption'))
                )
            """)

    def balance(self, account_id):
        if not account_id:
            raise ValueError("Identificador de cuenta obligatorio.")

        with self._connect() as db:
            row = db.execute("""
                SELECT COALESCE(SUM(amount), 0)
                FROM coin_transactions
                WHERE account_id = ?
            """, (account_id,)).fetchone()

        return row[0]

    def _record(
        self,
        event_id,
        account_id,
        amount,
        transaction_type,
        description,
    ):
        if not event_id or not account_id:
            raise ValueError("Falta el identificador de operación o cuenta.")

        if not isinstance(amount, int) or isinstance(amount, bool):
            raise TypeError("La cantidad debe ser un entero.")

        if amount <= 0:
            raise ValueError("La cantidad debe ser positiva.")

        if transaction_type not in ("reward", "redemption"):
            raise ValueError("Tipo de movimiento no válido.")

        signed_amount = (
            amount if transaction_type == "reward" else -amount
        )

        timestamp = datetime.now(timezone.utc).isoformat()

        try:
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")

                existing = db.execute("""
                    SELECT 1 FROM coin_transactions
                    WHERE event_id = ?
                """, (event_id,)).fetchone()

                if existing:
                    raise DuplicateTransaction(
                        "Esta operación ya ha sido registrada."
                    )

                current = db.execute("""
                    SELECT COALESCE(SUM(amount), 0)
                    FROM coin_transactions
                    WHERE account_id = ?
                """, (account_id,)).fetchone()[0]

                if transaction_type == "redemption" and current < amount:
                    raise InsufficientCoins(
                        "No hay suficientes XCB Coins."
                    )

                db.execute("""
                    INSERT INTO coin_transactions (
                        event_id,
                        account_id,
                        amount,
                        transaction_type,
                        description,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    event_id,
                    account_id,
                    signed_amount,
                    transaction_type,
                    description,
                    timestamp,
                ))

        except sqlite3.IntegrityError as error:
            raise DuplicateTransaction(
                "No se pudo registrar la operación duplicada."
            ) from error

        return self.balance(account_id)

    def reward(
        self,
        event_id,
        account_id,
        amount,
        description="Recompensa XCB Coins",
    ):
        return self._record(
            event_id,
            account_id,
            amount,
            "reward",
            description,
        )

    def redeem_premium(
        self,
        event_id,
        account_id,
        period,
    ):
        amount = premium_coin_price(period)

        return self._record(
            event_id,
            account_id,
            amount,
            "redemption",
            f"Canje Premium {period}",
        )

    def history(self, account_id, limit=100):
        if not account_id:
            raise ValueError("Identificador de cuenta obligatorio.")

        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("Límite de historial no válido.")

        with self._connect() as db:
            rows = db.execute("""
                SELECT event_id, amount, transaction_type,
                       description, created_at
                FROM coin_transactions
                WHERE account_id = ?
                ORDER BY id DESC
                LIMIT ?
            """, (account_id, limit)).fetchall()

        return [
            {
                "event_id": row[0],
                "amount": row[1],
                "type": row[2],
                "description": row[3],
                "created_at": row[4],
            }
            for row in rows
        ]
