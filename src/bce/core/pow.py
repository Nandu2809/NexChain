"""Proof of Work (PoW) consensus engine from first principles."""

import time
from typing import Tuple

from bce.core.block import Block, BlockHeader
from bce.crypto.exceptions import BCEError


class ConsensusError(BCEError):
    """Raised when Proof of Work mining fails or proof verification fails."""

    pass


def verify_proof_of_work(header: BlockHeader) -> bool:
    """Verifies that the block header hash meets the target difficulty constraint.

    Args:
        header: The BlockHeader under verification.

    Returns:
        True if the derived hash has at least header.difficulty leading zeros.
    """
    if type(header.difficulty) is not int or header.difficulty < 0:
        return False
    if header.difficulty == 0:
        return True

    target_prefix = "0" * header.difficulty
    block_hash = header.compute_hash()
    return block_hash.startswith(target_prefix)


def mine_block(
    block: Block,
    max_iterations: int = 20_000_000,
) -> Tuple[Block, int, float]:
    """Executes the Proof of Work nonce search until the target difficulty is met.

    Args:
        block: The candidate Block with transactions and initial header.
        max_iterations: Maximum nonce iterations before raising ConsensusError.

    Returns:
        Tuple of (mined_block, hashes_computed, duration_seconds).

    Raises:
        ConsensusError: If mining exceeds max_iterations without finding a valid nonce,
            or if block difficulty is negative or non-integer.
    """
    if type(block.header.difficulty) is not int or block.header.difficulty < 0:
        raise ConsensusError(f"Cannot mine block with invalid/negative difficulty: {block.header.difficulty!r}")

    target_prefix = "0" * block.header.difficulty
    nonce = block.header.nonce
    start_time = time.perf_counter()
    iterations = 0

    while iterations < max_iterations:
        block.header.nonce = nonce
        candidate_hash = block.header.compute_hash()
        iterations += 1

        if candidate_hash.startswith(target_prefix):
            elapsed = time.perf_counter() - start_time
            block.block_hash = candidate_hash
            return block, iterations, elapsed

        nonce += 1

    raise ConsensusError(
        f"Exceeded maximum iterations ({max_iterations}) without finding valid Proof of Work."
    )


__all__ = ["ConsensusError", "mine_block", "verify_proof_of_work"]
