"""Block and BlockHeader data structures, header hashing, and genesis block creation."""

from dataclasses import dataclass
from typing import Any, Dict, List

from bce.core.transaction import Transaction
from bce.crypto.exceptions import BCEError
from bce.crypto.hashing import hash_json
from bce.crypto.merkle import compute_merkle_root

GENESIS_PREVIOUS_HASH: str = "0" * 64
DEFAULT_GENESIS_TIMESTAMP: int = 1700000000


class BlockError(BCEError):
    """Raised when block structure, linkage, or validation invariants fail."""

    pass


@dataclass
class BlockHeader:
    """Encapsulates the consensus and integrity fields constituting the block hash preimage."""

    index: int
    previous_hash: str
    timestamp: int
    merkle_root: str
    difficulty: int
    nonce: int

    def to_hashable_dict(self) -> Dict[str, Any]:
        """Returns the dictionary representation of the header for canonical hashing.

        Notice: block_hash is strictly excluded to prevent circular hashing bugs (ADR-002).
        """
        return {
            "difficulty": self.difficulty,
            "index": self.index,
            "merkle_root": self.merkle_root,
            "nonce": self.nonce,
            "previous_hash": self.previous_hash,
            "timestamp": self.timestamp,
        }

    def compute_hash(self) -> str:
        """Derives the 64-character SHA-256 hexadecimal hash from the canonical header."""
        return hash_json(self.to_hashable_dict())


@dataclass
class Block:
    """Represents a discrete block containing a header, transaction payload, and derived hash."""

    header: BlockHeader
    transactions: List[Transaction]
    block_hash: str = ""

    def __post_init__(self) -> None:
        """Computes and assigns block_hash if not explicitly provided."""
        if not self.block_hash:
            self.block_hash = self.header.compute_hash()

    def compute_merkle_root(self) -> str:
        """Computes the Merkle root of all transactions in this block."""
        tx_ids = [tx.tx_id for tx in self.transactions]
        return compute_merkle_root(tx_ids)

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the block into a JSON-compatible dictionary."""
        return {
            "block_hash": self.block_hash,
            "header": self.header.to_hashable_dict(),
            "transactions": [tx.to_dict() for tx in self.transactions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Block":
        """Reconstructs a Block from a serialized dictionary representation."""
        if "header" not in data or "transactions" not in data:
            raise BlockError("Block serialization missing 'header' or 'transactions' key.")

        h_data = data["header"]
        header = BlockHeader(
            index=h_data["index"],
            previous_hash=h_data["previous_hash"],
            timestamp=h_data["timestamp"],
            merkle_root=h_data["merkle_root"],
            difficulty=h_data["difficulty"],
            nonce=h_data["nonce"],
        )

        transactions = [Transaction.from_dict(t) for t in data["transactions"]]
        block_hash = data.get("block_hash", header.compute_hash())

        return cls(header=header, transactions=transactions, block_hash=block_hash)


def create_genesis_block(timestamp: int = DEFAULT_GENESIS_TIMESTAMP) -> Block:
    """Deterministically constructs the genesis block for a BCE blockchain.

    Invariants:
    - Index: 0
    - Previous Hash: 64 zeroes ("0" * 64)
    - Transactions: Contains a single protocol Genesis transaction
    - Difficulty: 0
    - Nonce: 0
    """
    genesis_tx = Transaction(
        sender="GENESIS",
        receiver="FOUNDATION",
        amount=0,
        timestamp=timestamp,
        nonce=0,
        signature=None,
    )

    merkle_root = compute_merkle_root([genesis_tx.tx_id])

    header = BlockHeader(
        index=0,
        previous_hash=GENESIS_PREVIOUS_HASH,
        timestamp=timestamp,
        merkle_root=merkle_root,
        difficulty=0,
        nonce=0,
    )

    block = Block(
        header=header,
        transactions=[genesis_tx],
        block_hash=header.compute_hash(),
    )
    return block


__all__ = [
    "Block",
    "BlockError",
    "BlockHeader",
    "DEFAULT_GENESIS_TIMESTAMP",
    "GENESIS_PREVIOUS_HASH",
    "create_genesis_block",
]
