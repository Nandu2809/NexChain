"""Unit tests for Proof of Work consensus mechanism."""

import unittest

from bce.core.block import Block, BlockHeader
from bce.core.pow import ConsensusError, mine_block, verify_proof_of_work
from bce.core.transaction import Transaction


class TestProofOfWork(unittest.TestCase):
    """Verifies leading-zero hash target fulfillment, nonce iteration, and verification."""

    def test_verify_difficulty_zero(self) -> None:
        """Difficulty 0 is always satisfied."""
        header = BlockHeader(1, "0" * 64, 1700000000, "0" * 64, 0, 0)
        self.assertTrue(verify_proof_of_work(header))

    def test_mine_difficulty_one(self) -> None:
        """Mining at difficulty 1 produces a block hash starting with one zero."""
        tx = Transaction("GENESIS", "RECEIVER", 0, 1700000000, 0)
        header = BlockHeader(1, "0" * 64, 1700000000, tx.tx_id, 1, 0)
        block = Block(header=header, transactions=[tx])

        mined_block, hashes, elapsed = mine_block(block, max_iterations=100_000)

        self.assertTrue(mined_block.block_hash.startswith("0"))
        self.assertEqual(mined_block.block_hash, mined_block.header.compute_hash())
        self.assertTrue(verify_proof_of_work(mined_block.header))
        self.assertGreater(hashes, 0)
        self.assertGreaterEqual(elapsed, 0.0)

    def test_mine_difficulty_two(self) -> None:
        """Mining at difficulty 2 produces a block hash starting with two zeros."""
        tx = Transaction("GENESIS", "RECEIVER", 0, 1700000000, 0)
        header = BlockHeader(1, "0" * 64, 1700000000, tx.tx_id, 2, 0)
        block = Block(header=header, transactions=[tx])

        mined_block, hashes, _ = mine_block(block, max_iterations=200_000)
        self.assertTrue(mined_block.block_hash.startswith("00"))
        self.assertTrue(verify_proof_of_work(mined_block.header))

    def test_exceeded_max_iterations_raises_consensus_error(self) -> None:
        """Setting impossible difficulty relative to max_iterations raises ConsensusError."""
        header = BlockHeader(1, "0" * 64, 1700000000, "0" * 64, 10, 0)
        block = Block(header=header, transactions=[])
        # Difficulty 10 with max_iterations 5 will certainly exhaust
        with self.assertRaises(ConsensusError):
            mine_block(block, max_iterations=5)

    def test_negative_difficulty_mining_raises_consensus_error(self) -> None:
        """Attempting to mine a block with negative difficulty raises ConsensusError."""
        header = BlockHeader(1, "0" * 64, 1700000000, "0" * 64, -1, 0)
        block = Block(header=header, transactions=[])
        with self.assertRaises(ConsensusError):
            mine_block(block)

    def test_negative_difficulty_verification_returns_false(self) -> None:
        """verify_proof_of_work strictly returns False for negative difficulty."""
        header = BlockHeader(1, "0" * 64, 1700000000, "0" * 64, -1, 0)
        self.assertFalse(verify_proof_of_work(header))


if __name__ == "__main__":
    unittest.main()
