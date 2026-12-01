"""Unit tests for chain validation and tamper detection."""

import unittest

from bce.core.block import Block, BlockHeader, create_genesis_block
from bce.core.blockchain import Blockchain
from bce.core.transaction import Transaction
from bce.crypto.signatures import generate_key_pair
from bce.validation.chain_validator import ChainValidator, ValidationError


class TestChainValidator(unittest.TestCase):
    """Verifies invariant verification and tamper detection across blocks."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.priv_miner, cls.pub_miner = generate_key_pair()
        cls.priv_alice, cls.pub_alice = generate_key_pair()
        cls.priv_bob, cls.pub_bob = generate_key_pair()

    def _create_sample_chain(self, block_count: int = 3) -> Blockchain:
        """Helper to create a valid blockchain with mined blocks."""
        bc = Blockchain(difficulty=1)
        for i in range(1, block_count + 1):
            tx = Transaction(
                sender=self.pub_alice,
                receiver=self.pub_bob,
                amount=10 + i,
                timestamp=1700000000 + i * 10,
                nonce=i,
            )
            tx.sign(self.priv_alice)
            bc.add_transaction(tx)
            bc.mine_pending_transactions(miner_address=self.pub_miner, timestamp=1700000000 + i * 10)
        return bc

    def test_valid_chain_passes_validation(self) -> None:
        """A properly mined chain passes full validation."""
        bc = self._create_sample_chain(3)
        res = ChainValidator.validate(bc.chain)
        self.assertTrue(res.is_valid)
        self.assertIsNone(res.error)
        self.assertIsNone(res.fault_index)

    def test_empty_chain_fails_validation(self) -> None:
        """Empty block list fails validation."""
        res = ChainValidator.validate([])
        self.assertFalse(res.is_valid)
        self.assertIn("cannot be empty", res.error.lower())

    def test_tampered_block_hash_detection(self) -> None:
        """Altering a stored block_hash is detected at the corrupted block index."""
        bc = self._create_sample_chain(3)
        # Corrupt block 2 stored hash
        bc.chain[2].block_hash = "0" * 64
        res = ChainValidator.validate(bc.chain)

        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("hash mismatch", res.error.lower())

    def test_broken_previous_hash_linkage_detection(self) -> None:
        """Altering a block's previous_hash breaks linkage and is caught at that index."""
        bc = self._create_sample_chain(3)
        bc.chain[2].header.previous_hash = "f" * 64
        # Recompute hash so header hash itself matches stored hash
        bc.chain[2].block_hash = bc.chain[2].header.compute_hash()

        res = ChainValidator.validate(bc.chain)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("linkage", res.error.lower())

    def test_tampered_transaction_data_breaks_merkle_root(self) -> None:
        """Altering transaction payload inside a block invalidates the Merkle root."""
        bc = self._create_sample_chain(2)
        # Block 1 has 2 txs: coinbase + Alice's tx
        # Alter Alice's transaction amount
        bc.chain[1].transactions[1].amount = 999999

        res = ChainValidator.validate(bc.chain)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 1)

    def test_timestamp_non_monotonicity_detection(self) -> None:
        """A block with a timestamp earlier than its parent is rejected."""
        bc = self._create_sample_chain(2)
        # Set block 2 timestamp before block 1
        bc.chain[2].header.timestamp = bc.chain[1].header.timestamp - 100
        bc.chain[2].block_hash = bc.chain[2].header.compute_hash()

        res = ChainValidator.validate(bc.chain)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("timestamp", res.error.lower())

    def test_duplicate_transaction_across_blocks_detection(self) -> None:
        """Replaying the exact same transaction in a later block is rejected."""
        bc = self._create_sample_chain(2)
        # Duplicate block 1 transaction into block 2
        duplicated_tx = bc.chain[1].transactions[1]
        bc.chain[2].transactions.append(duplicated_tx)
        bc.chain[2].header.merkle_root = bc.chain[2].compute_merkle_root()
        bc.chain[2].block_hash = bc.chain[2].header.compute_hash()

        res = ChainValidator.validate(bc.chain)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("duplicate", res.error.lower())

    def test_validate_or_raise_raises_validation_error(self) -> None:
        """validate_or_raise method raises ValidationError on invalid chain."""
        bc = self._create_sample_chain(2)
        bc.chain[1].block_hash = "deadbeef" * 8
        with self.assertRaises(ValidationError):
            ChainValidator.validate_or_raise(bc.chain)

    def test_zero_difficulty_on_ordinary_block_rejected(self) -> None:
        """An ordinary block with difficulty 0 on a positive difficulty chain must be rejected."""
        bc = self._create_sample_chain(2)
        # Block 2 drops difficulty to 0
        bc.chain[2].header.difficulty = 0
        bc.chain[2].block_hash = bc.chain[2].header.compute_hash()

        res = ChainValidator.validate(bc.chain, expected_difficulty=1)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("difficulty", res.error.lower())

    def test_unexpected_difficulty_change_rejected(self) -> None:
        """Ordinary blocks with inconsistent difficulties must violate the fixed-difficulty consensus rule."""
        bc = self._create_sample_chain(2)
        # Block 2 changes difficulty to 2 (while block 1 is 1)
        bc.chain[2].header.difficulty = 2
        bc.chain[2].block_hash = bc.chain[2].header.compute_hash()

        res = ChainValidator.validate(bc.chain)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("difficulty mismatch", res.error.lower())

    def test_negative_difficulty_rejected(self) -> None:
        """Negative difficulty in ordinary blocks or consensus parameters must fail validation."""
        bc = self._create_sample_chain(2)
        bc.chain[2].header.difficulty = -1
        bc.chain[2].block_hash = bc.chain[2].header.compute_hash()

        res = ChainValidator.validate(bc.chain)
        self.assertFalse(res.is_valid)
        self.assertEqual(res.fault_index, 2)
        self.assertIn("negative difficulty", res.error.lower())

        # Also verify negative expected difficulty parameter
        res_neg_param = ChainValidator.validate(bc.chain, expected_difficulty=-1)
        self.assertFalse(res_neg_param.is_valid)
        self.assertIn("negative", res_neg_param.error.lower())

    def test_valid_genesis_accepted_and_invalid_genesis_difficulty_rejected(self) -> None:
        """Genesis block must have difficulty 0; non-zero genesis difficulty is rejected."""
        genesis = create_genesis_block()
        res_valid = ChainValidator.validate([genesis])
        self.assertTrue(res_valid.is_valid)

        # Mutate genesis difficulty
        genesis.header.difficulty = 1
        genesis.block_hash = genesis.header.compute_hash()
        res_invalid = ChainValidator.validate([genesis])
        self.assertFalse(res_invalid.is_valid)
        self.assertEqual(res_invalid.fault_index, 0)
        self.assertIn("genesis block difficulty must be 0", res_invalid.error.lower())


if __name__ == "__main__":
    unittest.main()
