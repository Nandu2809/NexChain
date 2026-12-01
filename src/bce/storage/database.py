"""SQLite persistence adapter for blockchain, blocks, and transactions."""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from bce.core.block import Block
from bce.core.blockchain import Blockchain, BlockchainError
from bce.core.transaction import Transaction
from bce.crypto.exceptions import BCEError
from bce.validation.chain_validator import ChainValidator, ValidationError


class StorageError(BCEError):
    """Raised when database operations, persistence, or data reconstruction fails."""

    pass


class BlockchainDatabase:
    """Manages transactional SQLite storage for blocks, transactions, and metadata."""

    def __init__(self, db_path: Union[str, Path] = ":memory:") -> None:
        """Initializes database connection and ensures tables exist."""
        self.db_path = str(db_path)
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row
            # Enable foreign keys
            self.conn.execute("PRAGMA foreign_keys = ON;")
            self._create_schema()
        except sqlite3.Error as err:
            raise StorageError(f"Database initialization failed: {err}") from err

    def _create_schema(self) -> None:
        """Creates the relational schema and required lookup indices."""
        schema = """
        CREATE TABLE IF NOT EXISTS metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS blocks (
            block_index INTEGER PRIMARY KEY,
            block_hash TEXT UNIQUE NOT NULL,
            previous_hash TEXT NOT NULL,
            timestamp INTEGER NOT NULL,
            merkle_root TEXT NOT NULL,
            difficulty INTEGER NOT NULL,
            nonce INTEGER NOT NULL,
            raw_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS transactions (
            tx_id TEXT PRIMARY KEY,
            block_index INTEGER NOT NULL,
            sender TEXT NOT NULL,
            receiver TEXT NOT NULL,
            amount INTEGER NOT NULL,
            timestamp INTEGER NOT NULL,
            nonce INTEGER NOT NULL,
            signature TEXT,
            raw_json TEXT NOT NULL,
            FOREIGN KEY (block_index) REFERENCES blocks(block_index) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS pending_transactions (
            tx_id TEXT PRIMARY KEY,
            sender TEXT NOT NULL,
            receiver TEXT NOT NULL,
            amount INTEGER NOT NULL,
            timestamp INTEGER NOT NULL,
            nonce INTEGER NOT NULL,
            signature TEXT,
            raw_json TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_blocks_hash ON blocks(block_hash);
        CREATE INDEX IF NOT EXISTS idx_tx_block ON transactions(block_index);
        """
        with self.conn:
            self.conn.executescript(schema)

    def _write_pending_transaction(self, cursor: sqlite3.Cursor, tx: Transaction) -> None:
        """Internal helper to write a pending transaction using an active transaction cursor."""
        cursor.execute(
            """
            INSERT OR REPLACE INTO pending_transactions (
                tx_id, sender, receiver, amount, timestamp, nonce, signature, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tx.tx_id,
                tx.sender,
                tx.receiver,
                tx.amount,
                tx.timestamp,
                tx.nonce,
                tx.signature,
                json.dumps(tx.to_dict()),
            ),
        )

    def _write_block(self, cursor: sqlite3.Cursor, block: Block) -> None:
        """Internal helper to write a block and its transactions using an active transaction cursor."""
        raw_json = json.dumps(block.to_dict())
        cursor.execute(
            """
            INSERT OR REPLACE INTO blocks (
                block_index, block_hash, previous_hash, timestamp,
                merkle_root, difficulty, nonce, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                block.header.index,
                block.block_hash,
                block.header.previous_hash,
                block.header.timestamp,
                block.header.merkle_root,
                block.header.difficulty,
                block.header.nonce,
                raw_json,
            ),
        )

        confirmed_tx_ids: List[str] = []
        for tx in block.transactions:
            tx_raw = json.dumps(tx.to_dict())
            cursor.execute(
                """
                INSERT OR REPLACE INTO transactions (
                    tx_id, block_index, sender, receiver,
                    amount, timestamp, nonce, signature, raw_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx.tx_id,
                    block.header.index,
                    tx.sender,
                    tx.receiver,
                    tx.amount,
                    tx.timestamp,
                    tx.nonce,
                    tx.signature,
                    tx_raw,
                ),
            )
            confirmed_tx_ids.append(tx.tx_id)

        # Delete confirmed transactions from pending table
        if confirmed_tx_ids:
            placeholders = ",".join("?" for _ in confirmed_tx_ids)
            cursor.execute(
                f"DELETE FROM pending_transactions WHERE tx_id IN ({placeholders})",
                confirmed_tx_ids,
            )

    def save_pending_transaction(self, tx: Transaction) -> None:
        """Saves a transaction to the persistent pending pool."""
        try:
            with self.conn:
                cursor = self.conn.cursor()
                self._write_pending_transaction(cursor, tx)
        except (sqlite3.Error, Exception) as err:
            if isinstance(err, StorageError):
                raise
            raise StorageError(f"Failed to persist pending transaction '{tx.tx_id}': {err}") from err

    def remove_pending_transactions(self, tx_ids: List[str]) -> None:
        """Removes confirmed transactions from the pending pool."""
        if not tx_ids:
            return
        try:
            with self.conn:
                placeholders = ",".join("?" for _ in tx_ids)
                self.conn.execute(
                    f"DELETE FROM pending_transactions WHERE tx_id IN ({placeholders})",
                    tx_ids,
                )
        except sqlite3.Error as err:
            raise StorageError(f"Failed to remove pending transactions: {err}") from err

    def get_pending_transactions(self) -> List[Transaction]:
        """Loads all transactions currently waiting in the persistent pending pool."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT raw_json FROM pending_transactions ORDER BY timestamp ASC")
            rows = cursor.fetchall()
            return [Transaction.from_dict(json.loads(row["raw_json"])) for row in rows]
        except sqlite3.Error as err:
            raise StorageError(f"Failed to load pending transactions: {err}") from err

    def save_block(self, block: Block) -> None:
        """Atomically saves a block and its transactions, and removes confirmed transactions from pending pool."""
        try:
            with self.conn:
                cursor = self.conn.cursor()
                self._write_block(cursor, block)
        except (sqlite3.Error, Exception) as err:
            if isinstance(err, StorageError):
                raise
            raise StorageError(f"Failed to persist block {block.header.index}: {err}") from err

    def save_chain(self, blockchain: Blockchain) -> None:
        """Atomically persists the complete blockchain state, blocks, transactions, and pending pool in a single transaction."""
        try:
            with self.conn:
                cursor = self.conn.cursor()
                cursor.execute("DELETE FROM pending_transactions")
                cursor.execute("DELETE FROM transactions")
                cursor.execute("DELETE FROM blocks")
                cursor.execute(
                    "INSERT OR REPLACE INTO metadata (key, value) VALUES ('difficulty', ?)",
                    (str(blockchain.difficulty),),
                )
                for block in blockchain.chain:
                    self._write_block(cursor, block)
                for tx in blockchain.pending_transactions:
                    self._write_pending_transaction(cursor, tx)
        except (sqlite3.Error, Exception) as err:
            if isinstance(err, StorageError):
                raise
            raise StorageError(f"Failed to persist blockchain: {err}") from err

    def load_chain(self, verify_integrity: bool = True) -> Blockchain:
        """Reconstructs the blockchain from persistent storage and verifies chain integrity.

        Args:
            verify_integrity: If True, executes independent ChainValidator audit under configured difficulty.

        Returns:
            Reconstructed Blockchain instance with loaded pending transactions.
        """
        try:
            cursor = self.conn.cursor()

            # Retrieve difficulty metadata
            cursor.execute("SELECT value FROM metadata WHERE key = 'difficulty'")
            row = cursor.fetchone()
            difficulty = int(row["value"]) if row else 1

            # Retrieve blocks sorted by sequence index
            cursor.execute("SELECT raw_json FROM blocks ORDER BY block_index ASC")
            block_rows = cursor.fetchall()
            if not block_rows:
                raise StorageError("Cannot load blockchain: storage is empty.")

            blocks: List[Block] = []
            for b_row in block_rows:
                block_dict = json.loads(b_row["raw_json"])
                blocks.append(Block.from_dict(block_dict))

            # Independent post-load validation under persisted difficulty
            if verify_integrity:
                validation = ChainValidator.validate(blocks, expected_difficulty=difficulty)
                if not validation.is_valid:
                    raise StorageError(
                        f"Loaded blockchain failed integrity verification at block {validation.fault_index}: {validation.error}"
                    )

            blockchain = Blockchain(difficulty=difficulty)
            blockchain.chain = blocks
            blockchain.pending_transactions = self.get_pending_transactions()
            return blockchain
        except (sqlite3.Error, json.JSONDecodeError, ValueError, BlockchainError) as err:
            raise StorageError(f"Failed to load blockchain: {err}") from err

    def get_block_by_index(self, index: int) -> Optional[Block]:
        """Retrieves a single block by its sequential index."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT raw_json FROM blocks WHERE block_index = ?", (index,))
            row = cursor.fetchone()
            if row:
                return Block.from_dict(json.loads(row["raw_json"]))
            return None
        except sqlite3.Error as err:
            raise StorageError(f"Error querying block by index {index}: {err}") from err

    def get_block_by_hash(self, block_hash: str) -> Optional[Block]:
        """Retrieves a single block by its 64-character hexadecimal hash."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT raw_json FROM blocks WHERE block_hash = ?", (block_hash,))
            row = cursor.fetchone()
            if row:
                return Block.from_dict(json.loads(row["raw_json"]))
            return None
        except sqlite3.Error as err:
            raise StorageError(f"Error querying block by hash '{block_hash}': {err}") from err

    def get_transaction(self, tx_id: str) -> Optional[Transaction]:
        """Retrieves a transaction by its transaction ID."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT raw_json FROM transactions WHERE tx_id = ?", (tx_id,))
            row = cursor.fetchone()
            if row:
                return Transaction.from_dict(json.loads(row["raw_json"]))
            return None
        except sqlite3.Error as err:
            raise StorageError(f"Error querying transaction '{tx_id}': {err}") from err

    def get_block_count(self) -> int:
        """Returns the total number of blocks currently stored."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT COUNT(*) as count FROM blocks")
            return int(cursor.fetchone()["count"])
        except sqlite3.Error as err:
            raise StorageError(f"Error querying block count: {err}") from err

    def close(self) -> None:
        """Closes the underlying SQLite connection."""
        try:
            self.conn.close()
        except sqlite3.Error:
            pass

    def __enter__(self) -> "BlockchainDatabase":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()


__all__ = ["BlockchainDatabase", "StorageError"]
