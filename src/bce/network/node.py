"""Controlled multi-node network synchronization and Nakamoto consensus resolution."""

from typing import Dict, List, Optional, Set

from bce.core.block import Block
from bce.core.blockchain import Blockchain
from bce.core.transaction import Transaction
from bce.crypto.exceptions import BCEError
from bce.validation.chain_validator import ChainValidator


class NetworkError(BCEError):
    """Raised when peer communication or chain synchronization encounters faults."""

    pass


def calculate_cumulative_work(chain: List[Block]) -> int:
    """Calculates the cumulative Proof of Work of a verified chain.

    For BCE's leading-zero hexadecimal Proof of Work model, the expected work
    contribution of a valid ordinary mined block at difficulty D is 16**D.
    The genesis block (index 0) is excluded from ordinary mined-work accounting.

    Args:
        chain: List of verified Block objects.

    Returns:
        Integer representing total cumulative Proof of Work.
    """
    total_work = 0
    for block in chain:
        if block.header.index == 0:
            continue
        total_work += 16 ** block.header.difficulty
    return total_work


class Node:
    """Represents an independent blockchain node capable of peer sync and consensus comparison."""

    def __init__(self, node_id: str, difficulty: int = 1) -> None:
        self.node_id = node_id
        self.blockchain = Blockchain(difficulty=difficulty)
        self.peers: Dict[str, "Node"] = {}

    def register_peer(self, peer: "Node") -> None:
        """Establishes bidirectional peer connection with another node."""
        if peer.node_id == self.node_id:
            return
        self.peers[peer.node_id] = peer
        peer.peers[self.node_id] = self

    def broadcast_transaction(self, tx: Transaction) -> int:
        """Propagates a new transaction to all registered peers.

        Returns:
            Count of peers that successfully accepted the transaction.
        """
        accepted_count = 0
        for peer in self.peers.values():
            if peer.receive_transaction(tx):
                accepted_count += 1
        return accepted_count

    def receive_transaction(self, tx: Transaction) -> bool:
        """Validates and accepts an incoming transaction from a peer."""
        try:
            return self.blockchain.add_transaction(tx)
        except Exception:
            return False

    def broadcast_block(self, block: Block) -> int:
        """Broadcasts a newly mined block to all peers.

        Returns:
            Count of peers that successfully accepted the block.
        """
        accepted_count = 0
        for peer in self.peers.values():
            if peer.receive_block(block):
                accepted_count += 1
            else:
                # If peer rejected, attempt full chain sync
                peer.sync_with_peer(self)
        return accepted_count

    def receive_block(self, block: Block) -> bool:
        """Processes an incoming block from a peer.

        Returns:
            True if block was directly accepted and extended the local chain, False otherwise.
        """
        try:
            return self.blockchain.add_block(block)
        except Exception:
            return False

    def sync_with_peer(self, peer: "Node") -> bool:
        """Evaluates peer's chain using the Greatest Cumulative Work (Nakamoto consensus) rule.

        Invariants:
        1. Peer chain must pass full independent ChainValidator audit under receiving
           node's consensus rules (including minimum difficulty constraint).
        2. Unvalidated block data is never used for work accounting.
        3. Cumulative work is calculated as sum(16**D) for valid ordinary blocks.
        4. Special genesis block is excluded from ordinary mined work.
        5. Peer chain must have strictly greater cumulative work than local chain.
        6. On equal or lower work, local chain is preserved.
        7. Invalid peer chains are rejected.

        Returns:
            True if local chain was updated, False otherwise.
        """
        peer_chain_copy = [Block.from_dict(b.to_dict()) for b in peer.blockchain.chain]

        # 1. Validate peer chain under receiving node's consensus rules BEFORE considering adoption
        validation = ChainValidator.validate(
            peer_chain_copy,
            min_difficulty=self.blockchain.difficulty,
        )
        if not validation.is_valid:
            return False

        # 2. Compute cumulative work of validated chains
        local_work = calculate_cumulative_work(self.blockchain.chain)
        peer_work = calculate_cumulative_work(peer_chain_copy)

        # 3. Adopt ONLY if peer's cumulative work is strictly greater than local chain's work
        if peer_work <= local_work:
            return False

        # 4. Adopt peer chain
        self.blockchain.chain = peer_chain_copy
        if len(peer_chain_copy) > 1:
            self.blockchain.difficulty = peer_chain_copy[1].header.difficulty

        # 5. Re-filter pending transactions
        confirmed_ids = set(tx.tx_id for b in self.blockchain.chain for tx in b.transactions)
        self.blockchain.pending_transactions = [
            tx for tx in self.blockchain.pending_transactions if tx.tx_id not in confirmed_ids
        ]
        return True


__all__ = ["NetworkError", "Node", "calculate_cumulative_work"]
