"""Unit tests for BlockHeader, Block, and Genesis Block."""

import unittest

from bce.core.block import (
    DEFAULT_GENESIS_TIMESTAMP,
    GENESIS_PREVIOUS_HASH,
    Block,
    BlockHeader,
    create_genesis_block,
)
from bce.core.transaction import Transaction


class TestBlock(unittest.TestCase):
    """Verifies Block structure, header hashing, and deterministic genesis block creation."""

    def test_block_header_hash_does_not_include_stored_hash(self) -> None:
        """Requirement: A block must never include its own stored hash in the hash preimage."""
        header = BlockHeader(
            index=1,
            previous_hash="0" * 64,
            timestamp=1700000000,
            merkle_root="f" * 64,
            difficulty=1,
            nonce=100,
        )
        hashable_dict = header.to_hashable_dict()
        self.assertNotIn("block_hash", hashable_dict)
        self.assertNotIn("hash", hashable_dict)

    def test_identical_headers_produce_identical_hashes(self) -> None:
        """Deterministic block header hashing invariant."""
        h1 = BlockHeader(1, "a" * 64, 1700000000, "b" * 64, 2, 55)
        h2 = BlockHeader(1, "a" * 64, 1700000000, "b" * 64, 2, 55)
        self.assertEqual(h1.compute_hash(), h2.compute_hash())

    def test_different_headers_produce_different_hashes(self) -> None:
        """Altering any header field alters the computed hash."""
        h1 = BlockHeader(1, "a" * 64, 1700000000, "b" * 64, 2, 55)
        h2 = BlockHeader(1, "a" * 64, 1700000000, "b" * 64, 2, 56)  # Nonce changed
        self.assertNotEqual(h1.compute_hash(), h2.compute_hash())

    def test_genesis_block_invariants(self) -> None:
        """Genesis block satisfies standard initial parameters."""
        genesis = create_genesis_block()

        self.assertEqual(genesis.header.index, 0)
        self.assertEqual(genesis.header.previous_hash, GENESIS_PREVIOUS_HASH)
        self.assertEqual(genesis.header.difficulty, 0)
        self.assertEqual(genesis.header.nonce, 0)
        self.assertEqual(genesis.header.timestamp, DEFAULT_GENESIS_TIMESTAMP)
        self.assertEqual(len(genesis.transactions), 1)

        # Genesis transaction properties
        gtx = genesis.transactions[0]
        self.assertEqual(gtx.sender, "GENESIS")
        self.assertEqual(gtx.receiver, "FOUNDATION")
        self.assertEqual(gtx.amount, 0)

        # Hash and Merkle consistency
        self.assertEqual(genesis.block_hash, genesis.header.compute_hash())
        self.assertEqual(genesis.header.merkle_root, genesis.compute_merkle_root())

    def test_block_serialization_round_trip(self) -> None:
        """Block serializes to dict and reconstructs identically."""
        genesis = create_genesis_block()
        b_dict = genesis.to_dict()
        reconstructed = Block.from_dict(b_dict)

        self.assertEqual(genesis.header.index, reconstructed.header.index)
        self.assertEqual(genesis.block_hash, reconstructed.block_hash)
        self.assertEqual(genesis.header.merkle_root, reconstructed.header.merkle_root)
        self.assertEqual(len(genesis.transactions), len(reconstructed.transactions))


if __name__ == "__main__":
    unittest.main()
