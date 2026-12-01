"""Unit tests for Blockchain container operations, transaction pool, and block insertion."""

import unittest

from bce.core.block import Block, BlockHeader
from bce.core.blockchain import Blockchain, BlockchainError
from bce.core.transaction import Transaction
from bce.crypto.merkle import compute_merkle_root
from bce.crypto.signatures import generate_key_pair


class TestBlockchain(unittest.TestCase):
    """Verifies Blockchain initialization, pending transactions, mining, and queries."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.priv_alice, cls.pub_alice = generate_key_pair()
        cls.priv_bob, cls.pub_bob = generate_key_pair()
        cls.priv_miner, cls.pub_miner = generate_key_pair()

    def test_blockchain_initialization_contains_genesis(self) -> None:
        """New Blockchain initializes with length 1 containing genesis block."""
        bc = Blockchain(difficulty=1)
        self.assertEqual(len(bc.chain), 1)
        self.assertEqual(bc.latest_block.header.index, 0)
        self.assertTrue(bc.is_valid())

    def test_add_transaction_to_pending_pool(self) -> None:
        """Valid transaction is accepted into pending transaction pool."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(
            sender=self.pub_alice,
            receiver=self.pub_bob,
            amount=50,
            timestamp=1700000000,
            nonce=1,
        )
        tx.sign(self.priv_alice)

        added = bc.add_transaction(tx)
        self.assertTrue(added)
        self.assertEqual(len(bc.pending_transactions), 1)
        self.assertTrue(bc.is_transaction_known(tx.tx_id))

    def test_duplicate_transaction_rejected_from_pending_pool(self) -> None:
        """Adding duplicate transaction to pending pool raises BlockchainError."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(
            sender=self.pub_alice,
            receiver=self.pub_bob,
            amount=50,
            timestamp=1700000000,
            nonce=1,
        )
        tx.sign(self.priv_alice)
        bc.add_transaction(tx)

        with self.assertRaises(BlockchainError):
            bc.add_transaction(tx)

    def test_mine_pending_transactions_clears_pool_and_extends_chain(self) -> None:
        """Mining packages pending txs, adds coinbase reward, and appends new block."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(
            sender=self.pub_alice,
            receiver=self.pub_bob,
            amount=75,
            timestamp=1700000010,
            nonce=1,
        )
        tx.sign(self.priv_alice)
        bc.add_transaction(tx)

        mined_block, hashes, elapsed = bc.mine_pending_transactions(
            miner_address=self.pub_miner,
            timestamp=1700000020,
        )

        self.assertEqual(len(bc.chain), 2)
        self.assertEqual(bc.latest_block.header.index, 1)
        self.assertEqual(len(bc.pending_transactions), 0)
        self.assertTrue(bc.is_valid())

        # Check block content: coinbase + user tx
        self.assertEqual(len(mined_block.transactions), 2)
        coinbase = mined_block.transactions[0]
        self.assertEqual(coinbase.sender, "COINBASE")
        self.assertEqual(coinbase.receiver, self.pub_miner)
        self.assertEqual(coinbase.amount, 50)

    def test_query_block_and_transaction(self) -> None:
        """Querying blocks and transactions by index, hash, and tx_id."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(self.pub_alice, self.pub_bob, 30, 1700000010, 1)
        tx.sign(self.priv_alice)
        bc.add_transaction(tx)
        mined_block, _, _ = bc.mine_pending_transactions(self.pub_miner, 1700000020)

        # Query block by index
        b_idx = bc.get_block_by_index(1)
        self.assertIsNotNone(b_idx)
        self.assertEqual(b_idx.block_hash, mined_block.block_hash)

        # Query block by hash
        b_hash = bc.get_block_by_hash(mined_block.block_hash)
        self.assertIsNotNone(b_hash)
        self.assertEqual(b_hash.header.index, 1)

        # Query non-existent block
        self.assertIsNone(bc.get_block_by_index(999))
        self.assertIsNone(bc.get_block_by_hash("0" * 64))

        # Query transaction
        found_tx, block_idx = bc.get_transaction(tx.tx_id)
        self.assertEqual(found_tx.tx_id, tx.tx_id)
        self.assertEqual(block_idx, 1)

    def test_blockchain_dict_round_trip(self) -> None:
        """Serializing and reconstructing entire blockchain preserves chain validity."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(self.pub_alice, self.pub_bob, 15, 1700000010, 1)
        tx.sign(self.priv_alice)
        bc.add_transaction(tx)
        bc.mine_pending_transactions(self.pub_miner, 1700000020)

        d = bc.to_dict()
        reconstructed = Blockchain.from_dict(d)

        self.assertEqual(len(bc.chain), len(reconstructed.chain))
        self.assertEqual(bc.latest_block.block_hash, reconstructed.latest_block.block_hash)
        self.assertTrue(reconstructed.is_valid())

    def test_negative_difficulty_blockchain_init_raises_error(self) -> None:
        """Initializing a Blockchain with negative difficulty raises BlockchainError."""
        with self.assertRaises(BlockchainError):
            Blockchain(difficulty=-1)

    def test_zero_difficulty_block_cannot_be_appended_to_positive_difficulty_chain(self) -> None:
        """A block with difficulty 0 cannot be appended to a chain configured for positive difficulty."""
        bc = Blockchain(difficulty=1)
        tip = bc.latest_block
        coinbase = Transaction("COINBASE", self.pub_miner, 50, tip.header.timestamp + 10, 1, None)
        merkle = compute_merkle_root([coinbase.tx_id])
        zero_diff_header = BlockHeader(
            index=1,
            previous_hash=tip.block_hash,
            timestamp=tip.header.timestamp + 10,
            merkle_root=merkle,
            difficulty=0,
            nonce=0,
        )
        zero_diff_block = Block(header=zero_diff_header, transactions=[coinbase])
        with self.assertRaises(BlockchainError):
            bc.add_block(zero_diff_block)


if __name__ == "__main__":
    unittest.main()
