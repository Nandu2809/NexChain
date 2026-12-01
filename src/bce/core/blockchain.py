"""Blockchain container, ledger state management, and transaction pool."""

import time
from typing import Any, Dict, List, Optional, Tuple

from bce.core.block import Block, BlockHeader, create_genesis_block
from bce.core.pow import mine_block
from bce.core.transaction import Transaction
from bce.crypto.exceptions import BCEError
from bce.crypto.merkle import compute_merkle_root
from bce.validation.chain_validator import ChainValidator, ValidationResult

BLOCK_REWARD: int = 50


class BlockchainError(BCEError):
    """Raised when an operation violates blockchain container invariants."""

    pass


class Blockchain:
    """Manages the linear block chain, pending transaction pool, and consensus parameters."""

    def __init__(self, difficulty: int = 1) -> None:
        """Initializes a new blockchain with a deterministic genesis block."""
        if type(difficulty) is not int or difficulty < 0:
            raise BlockchainError(
                f"Consensus difficulty must be a non-negative integer, got {difficulty!r}."
            )
        self.difficulty: int = difficulty
        self.pending_transactions: List[Transaction] = []
        self.chain: List[Block] = [create_genesis_block()]

    @property
    def latest_block(self) -> Block:
        """Returns the most recent block in the chain."""
        return self.chain[-1]

    def get_latest_block(self) -> Block:
        """Returns the tip block of the chain."""
        return self.chain[-1]

    def get_block_by_index(self, index: int) -> Optional[Block]:
        """Retrieves a block by its sequence index, or None if not found."""
        if 0 <= index < len(self.chain):
            return self.chain[index]
        return None

    def get_block_by_hash(self, block_hash: str) -> Optional[Block]:
        """Retrieves a block by its 64-character hexadecimal hash."""
        for block in self.chain:
            if block.block_hash == block_hash:
                return block
        return None

    def get_transaction(self, tx_id: str) -> Optional[Tuple[Transaction, int]]:
        """Finds a confirmed transaction by tx_id. Returns (transaction, block_index) or None."""
        for block in self.chain:
            for tx in block.transactions:
                if tx.tx_id == tx_id:
                    return tx, block.header.index
        return None

    def is_transaction_known(self, tx_id: str) -> bool:
        """Checks if a transaction is already confirmed in the chain or waiting in pending pool."""
        if any(tx.tx_id == tx_id for tx in self.pending_transactions):
            return True
        return self.get_transaction(tx_id) is not None

    def add_transaction(self, tx: Transaction) -> bool:
        """Validates and appends a transaction to the memory pool.

        Raises:
            BlockchainError: If transaction validation fails or transaction is a duplicate.
        """
        tx.validate()

        if self.is_transaction_known(tx.tx_id):
            raise BlockchainError(f"Transaction '{tx.tx_id}' is already known or confirmed.")

        self.pending_transactions.append(tx)
        return True

    def create_block(
        self,
        miner_address: str,
        timestamp: Optional[int] = None,
    ) -> Block:
        """Constructs an unmined candidate block including pending transactions and coinbase reward."""
        ts = int(time.time()) if timestamp is None else timestamp
        prev_block = self.latest_block

        # Ensure timestamp monotonicity
        if ts < prev_block.header.timestamp:
            ts = prev_block.header.timestamp

        # Add coinbase reward transaction
        coinbase_tx = Transaction(
            sender="COINBASE",
            receiver=miner_address,
            amount=BLOCK_REWARD,
            timestamp=ts,
            nonce=prev_block.header.index + 1,
            signature=None,
        )

        transactions = [coinbase_tx] + list(self.pending_transactions)
        merkle_root = compute_merkle_root([t.tx_id for t in transactions])

        header = BlockHeader(
            index=prev_block.header.index + 1,
            previous_hash=prev_block.block_hash,
            timestamp=ts,
            merkle_root=merkle_root,
            difficulty=self.difficulty,
            nonce=0,
        )

        return Block(header=header, transactions=transactions)

    def mine_pending_transactions(
        self,
        miner_address: str,
        timestamp: Optional[int] = None,
        max_iterations: int = 20_000_000,
    ) -> Tuple[Block, int, float]:
        """Mines a new block containing pending transactions and appends it to the chain.

        Returns:
            Tuple of (mined_block, hashes_computed, duration_seconds).
        """
        candidate = self.create_block(miner_address=miner_address, timestamp=timestamp)
        mined_block, hashes, elapsed = mine_block(candidate, max_iterations=max_iterations)

        self.add_block(mined_block)
        return mined_block, hashes, elapsed

    def add_block(self, block: Block) -> bool:
        """Appends a mined block to the chain after verifying linkage and invariants.

        Raises:
            BlockchainError: If the block violates linkage or consensus rules.
        """
        tip = self.latest_block

        if block.header.index != tip.header.index + 1:
            raise BlockchainError(
                f"Block index mismatch: expected {tip.header.index + 1}, got {block.header.index}."
            )
        if block.header.previous_hash != tip.block_hash:
            raise BlockchainError(
                f"Linkage failure: previous_hash '{block.header.previous_hash}' does not match tip '{tip.block_hash}'."
            )

        # Temporary chain check under configured consensus difficulty
        temp_chain = self.chain + [block]
        validation = ChainValidator.validate(temp_chain, expected_difficulty=self.difficulty)
        if not validation.is_valid:
            raise BlockchainError(f"Block rejection: {validation.error}")

        self.chain.append(block)

        # Remove confirmed transactions from pending pool
        confirmed_ids = set(tx.tx_id for tx in block.transactions)
        self.pending_transactions = [
            tx for tx in self.pending_transactions if tx.tx_id not in confirmed_ids
        ]
        return True

    def validate(self) -> ValidationResult:
        """Runs the complete chain validation suite under configured difficulty."""
        return ChainValidator.validate(self.chain, expected_difficulty=self.difficulty)

    def is_valid(self) -> bool:
        """Returns True if the entire chain satisfies all validation invariants."""
        return bool(self.validate())

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the entire blockchain state into a dictionary."""
        return {
            "difficulty": self.difficulty,
            "chain": [block.to_dict() for block in self.chain],
            "pending_transactions": [tx.to_dict() for tx in self.pending_transactions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Blockchain":
        """Reconstructs a blockchain from a serialized dictionary representation."""
        difficulty = data.get("difficulty", 1)
        instance = cls(difficulty=difficulty)
        chain_data = data.get("chain", [])
        if not chain_data:
            raise BlockchainError("Cannot reconstruct blockchain from empty chain data.")

        reconstructed_chain = [Block.from_dict(b) for b in chain_data]
        validation = ChainValidator.validate(reconstructed_chain, expected_difficulty=difficulty)
        if not validation.is_valid:
            raise BlockchainError(f"Reconstructed chain fails validation: {validation.error}")

        instance.chain = reconstructed_chain
        instance.pending_transactions = [
            Transaction.from_dict(t) for t in data.get("pending_transactions", [])
        ]
        return instance


__all__ = ["BLOCK_REWARD", "Blockchain", "BlockchainError"]
