"""Unit tests for Transaction entity, hashing, and validation."""

import unittest

from bce.core.transaction import Transaction, TransactionError
from bce.crypto.serialization import MAX_SAFE_INTEGER
from bce.crypto.signatures import generate_key_pair


class TestTransaction(unittest.TestCase):
    """Verifies Transaction instantiation, ID derivation, signing, and invariant validation."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.priv_sender, cls.pub_sender = generate_key_pair()
        cls.priv_receiver, cls.pub_receiver = generate_key_pair()

    def test_transaction_id_derivation_deterministic(self) -> None:
        """Transaction ID is derived deterministically from hashable preimage fields."""
        tx1 = Transaction(
            sender=self.pub_sender,
            receiver=self.pub_receiver,
            amount=100,
            timestamp=1700000000,
            nonce=1,
        )
        tx2 = Transaction(
            sender=self.pub_sender,
            receiver=self.pub_receiver,
            amount=100,
            timestamp=1700000000,
            nonce=1,
        )
        self.assertEqual(tx1.tx_id, tx2.tx_id)
        self.assertEqual(len(tx1.tx_id), 64)

    def test_signed_transaction_validation(self) -> None:
        """Properly signed standard transaction validates successfully."""
        tx = Transaction(
            sender=self.pub_sender,
            receiver=self.pub_receiver,
            amount=250,
            timestamp=1700000000,
            nonce=1,
        )
        tx.sign(self.priv_sender)
        self.assertIsNotNone(tx.signature)
        # Validate should not raise
        tx.validate()

    def test_unsigned_standard_transaction_rejection(self) -> None:
        """Non-system transaction missing signature raises TransactionError."""
        tx = Transaction(
            sender=self.pub_sender,
            receiver=self.pub_receiver,
            amount=250,
            timestamp=1700000000,
            nonce=1,
        )
        with self.assertRaises(TransactionError):
            tx.validate()

    def test_tampered_transaction_amount_rejection(self) -> None:
        """Modifying transaction amount after signing invalidates tx_id and signature."""
        tx = Transaction(
            sender=self.pub_sender,
            receiver=self.pub_receiver,
            amount=50,
            timestamp=1700000000,
            nonce=1,
        )
        tx.sign(self.priv_sender)

        # Alter amount
        tx.amount = 999999
        with self.assertRaises(TransactionError):
            tx.validate()

    def test_negative_or_zero_amount_rejection(self) -> None:
        """Standard transactions with 0 or negative amount are rejected."""
        with self.assertRaises(TransactionError):
            tx = Transaction(self.pub_sender, self.pub_receiver, 0, 1700000000, 1)
            tx.sign(self.priv_sender)
            tx.validate()

        with self.assertRaises(TransactionError):
            tx = Transaction(self.pub_sender, self.pub_receiver, -50, 1700000000, 1)
            tx.sign(self.priv_sender)
            tx.validate()

    def test_amount_exceeding_max_safe_integer_rejection(self) -> None:
        """Amounts exceeding MAX_SAFE_INTEGER are rejected."""
        with self.assertRaises(TransactionError):
            tx = Transaction(self.pub_sender, self.pub_receiver, MAX_SAFE_INTEGER + 1, 1700000000, 1)
            tx.sign(self.priv_sender)
            tx.validate()

    def test_system_transactions_allow_zero_amount_and_no_signature(self) -> None:
        """Coinbase and Genesis transactions do not require signatures and allow zero amount."""
        genesis_tx = Transaction(
            sender="GENESIS",
            receiver="FOUNDATION",
            amount=0,
            timestamp=1700000000,
            nonce=0,
        )
        genesis_tx.validate()

        coinbase_tx = Transaction(
            sender="COINBASE",
            receiver=self.pub_receiver,
            amount=50,
            timestamp=1700000000,
            nonce=1,
        )
        coinbase_tx.validate()

    def test_serialization_round_trip(self) -> None:
        """Serialization to dict and reconstruction from dict preserves all fields."""
        tx = Transaction(
            sender=self.pub_sender,
            receiver=self.pub_receiver,
            amount=150,
            timestamp=1700000000,
            nonce=3,
        )
        tx.sign(self.priv_sender)

        d = tx.to_dict()
        reconstructed = Transaction.from_dict(d)
        self.assertEqual(tx.tx_id, reconstructed.tx_id)
        self.assertEqual(tx.signature, reconstructed.signature)
        self.assertEqual(tx.amount, reconstructed.amount)
        reconstructed.validate()


if __name__ == "__main__":
    unittest.main()
