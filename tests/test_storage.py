"""Unit tests for SQLite blockchain persistence adapter."""

import os
import tempfile
import unittest

from bce.core.blockchain import Blockchain
from bce.core.transaction import Transaction
from bce.crypto.signatures import generate_key_pair
from bce.storage.database import BlockchainDatabase, StorageError


class TestBlockchainStorage(unittest.TestCase):
    """Verifies SQLite persistence, atomic writes, query functions, and post-load validation."""

    def setUp(self) -> None:
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(self.temp_db_fd)
        self.db = BlockchainDatabase(self.temp_db_path)
        self.priv_alice, self.pub_alice = generate_key_pair()
        self.priv_miner, self.pub_miner = generate_key_pair()

    def tearDown(self) -> None:
        self.db.close()
        if os.path.exists(self.temp_db_path):
            try:
                os.remove(self.temp_db_path)
            except OSError:
                pass

    def test_save_and_reconstruct_blockchain(self) -> None:
        """Blockchain persisted to SQLite can be loaded and independently verified."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(self.pub_alice, self.pub_miner, 100, 1700000000, 1)
        tx.sign(self.priv_alice)
        bc.add_transaction(tx)
        bc.mine_pending_transactions(self.pub_miner, 1700000010)

        self.db.save_chain(bc)
        self.assertEqual(self.db.get_block_count(), 2)

        # Load from disk
        loaded_bc = self.db.load_chain(verify_integrity=True)
        self.assertEqual(len(loaded_bc.chain), 2)
        self.assertEqual(loaded_bc.latest_block.block_hash, bc.latest_block.block_hash)
        self.assertTrue(loaded_bc.is_valid())

    def test_post_load_validation_rejects_tampered_database(self) -> None:
        """If raw JSON in database is maliciously tampered with, load_chain raises StorageError."""
        bc = Blockchain(difficulty=1)
        self.db.save_chain(bc)

        # Directly tamper with block 0 raw JSON in SQLite
        with self.db.conn:
            self.db.conn.execute("UPDATE blocks SET raw_json = REPLACE(raw_json, 'GENESIS', 'PIRATE')")

        with self.assertRaises(StorageError):
            self.db.load_chain(verify_integrity=True)

    def test_get_block_queries(self) -> None:
        """Querying blocks by index and by hash from database."""
        bc = Blockchain(difficulty=1)
        bc.mine_pending_transactions(self.pub_miner, 1700000010)
        self.db.save_chain(bc)

        tip = bc.latest_block
        by_idx = self.db.get_block_by_index(1)
        self.assertIsNotNone(by_idx)
        self.assertEqual(by_idx.block_hash, tip.block_hash)

        by_hash = self.db.get_block_by_hash(tip.block_hash)
        self.assertIsNotNone(by_hash)
        self.assertEqual(by_hash.header.index, 1)

        self.assertIsNone(self.db.get_block_by_index(999))
        self.assertIsNone(self.db.get_block_by_hash("0" * 64))

    def test_get_transaction_query(self) -> None:
        """Querying transaction by ID from database."""
        bc = Blockchain(difficulty=1)
        tx = Transaction(self.pub_alice, self.pub_miner, 45, 1700000000, 1)
        tx.sign(self.priv_alice)
        bc.add_transaction(tx)
        bc.mine_pending_transactions(self.pub_miner, 1700000010)
        self.db.save_chain(bc)

        retrieved_tx = self.db.get_transaction(tx.tx_id)
        self.assertIsNotNone(retrieved_tx)
        self.assertEqual(retrieved_tx.tx_id, tx.tx_id)
        self.assertEqual(retrieved_tx.amount, 45)

        self.assertIsNone(self.db.get_transaction("0" * 64))

    def test_load_empty_database_raises_storage_error(self) -> None:
        """Loading from an empty database raises StorageError."""
        with self.assertRaises(StorageError):
            self.db.load_chain()

    def test_save_chain_atomic_rollback_on_partial_failure(self) -> None:
        """Failure partway through save_chain rolls back completely, leaving zero residual state."""
        bc = Blockchain(difficulty=1)
        # Add 2 blocks
        tx1 = Transaction(self.pub_alice, self.pub_miner, 10, 1700000000, 1)
        tx1.sign(self.priv_alice)
        bc.add_transaction(tx1)
        bc.mine_pending_transactions(self.pub_miner, 1700000010)

        tx2 = Transaction(self.pub_alice, self.pub_miner, 20, 1700000020, 2)
        tx2.sign(self.priv_alice)
        bc.add_transaction(tx2)
        bc.mine_pending_transactions(self.pub_miner, 1700000030)
        self.assertEqual(len(bc.chain), 3)

        # Inject a failure on block 2 by corrupting to_dict method
        block_fail = bc.chain[2]
        def failing_to_dict():
            raise RuntimeError("Simulated failure during block 2 serialization")
        block_fail.to_dict = failing_to_dict

        with self.assertRaises(StorageError):
            self.db.save_chain(bc)

        # Verify atomic rollback: no blocks, transactions, or metadata were committed
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT COUNT(*) as cnt FROM blocks")
        self.assertEqual(cursor.fetchone()["cnt"], 0)

        cursor.execute("SELECT COUNT(*) as cnt FROM transactions")
        self.assertEqual(cursor.fetchone()["cnt"], 0)

        cursor.execute("SELECT COUNT(*) as cnt FROM metadata")
        self.assertEqual(cursor.fetchone()["cnt"], 0)

    def test_save_chain_atomic_rollback_preserves_prior_state(self) -> None:
        """Failed save_chain partway through preserves previously persisted chain, metadata, and pending txs."""
        initial_bc = Blockchain(difficulty=1)
        tx_init = Transaction(self.pub_alice, self.pub_miner, 15, 1700000000, 1)
        tx_init.sign(self.priv_alice)
        initial_bc.add_transaction(tx_init)
        initial_bc.mine_pending_transactions(self.pub_miner, 1700000010)

        pending_tx = Transaction(self.pub_alice, self.pub_miner, 25, 1700000020, 2)
        pending_tx.sign(self.priv_alice)
        initial_bc.add_transaction(pending_tx)
        self.db.save_chain(initial_bc)

        # Build a replacement chain at difficulty 2 that will fail on block 2
        new_bc = Blockchain(difficulty=2)
        new_bc.mine_pending_transactions(self.pub_miner, 1700000030)
        new_bc.mine_pending_transactions(self.pub_miner, 1700000040)

        def failing_to_dict():
            raise RuntimeError("Simulated mid-transaction serialization crash")

        new_bc.chain[2].to_dict = failing_to_dict

        with self.assertRaises(StorageError):
            self.db.save_chain(new_bc)

        # Prior state must remain completely intact
        reloaded = self.db.load_chain(verify_integrity=True)
        self.assertEqual(reloaded.difficulty, 1)
        self.assertEqual(len(reloaded.chain), 2)
        self.assertEqual(reloaded.latest_block.block_hash, initial_bc.latest_block.block_hash)
        self.assertEqual(len(reloaded.pending_transactions), 1)
        self.assertEqual(reloaded.pending_transactions[0].tx_id, pending_tx.tx_id)

    def test_save_chain_with_pending_transactions_and_custom_difficulty_reload(self) -> None:
        """Saving and reloading preserves custom difficulty, confirmed blocks, and pending transactions."""
        bc = Blockchain(difficulty=2)
        tx1 = Transaction(self.pub_alice, self.pub_miner, 30, 1700000000, 1)
        tx1.sign(self.priv_alice)
        bc.add_transaction(tx1)
        bc.mine_pending_transactions(self.pub_miner, 1700000010)

        tx_pending = Transaction(self.pub_alice, self.pub_miner, 50, 1700000020, 2)
        tx_pending.sign(self.priv_alice)
        bc.add_transaction(tx_pending)

        self.db.save_chain(bc)
        loaded = self.db.load_chain(verify_integrity=True)
        self.assertEqual(loaded.difficulty, 2)
        self.assertEqual(len(loaded.chain), 2)
        self.assertEqual(len(loaded.pending_transactions), 1)
        self.assertEqual(loaded.pending_transactions[0].tx_id, tx_pending.tx_id)


if __name__ == "__main__":
    unittest.main()
