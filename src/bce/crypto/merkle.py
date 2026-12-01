"""Merkle tree construction, root computation, and cryptographic inclusion proofs.

Design and Security Note:
This implementation follows the Bitcoin-style binary Merkle tree construction
originally authored by Satoshi Nakamoto (consensus/merkle.cpp). When a tree level
contains an odd number of nodes, the final node is duplicated to form a pair.

Important Caveat on RFC 6962:
This module does NOT implement RFC 6962 (Certificate Transparency). RFC 6962 partitions
trees into powers of two without duplicating odd leaves, and enforces cryptographic
domain separation bytes (0x00 for leaves, 0x01 for internal nodes).

Duplicate-Leaf Ambiguity (CVE-2012-2459):
Because odd-node duplication appends the last leaf, an odd-length list of transactions
such as [txA, txB, txC] produces the exact same Merkle root as the 4-leaf list
[txA, txB, txC, txC].

Mitigation & Limitations:
- Within the BCE consensus engine, ChainValidator.validate_block_transactions()
  detects and rejects duplicate transaction IDs inside a single block, preventing
  malicious block mutation via transaction duplication.
- However, for isolated Merkle proofs evaluated outside full block validation
  (e.g., SPV light client proofs), an inclusion proof cannot distinguish between
  an authentic odd-leaf tree and a duplicate-padded tree.
"""

from typing import List, Tuple

from bce.crypto.hashing import sha256_hex

EMPTY_MERKLE_ROOT: str = "0" * 64


def _hash_pair(left: str, right: str) -> str:
    """Computes the SHA-256 parent hash of two concatenated child hashes."""
    return sha256_hex(left + right)


def compute_merkle_root(leaf_hashes: List[str]) -> str:
    """Computes the deterministic Merkle root from a list of transaction/leaf hashes.

    Rules:
    - Empty list: returns EMPTY_MERKLE_ROOT (64 zeroes).
    - Single leaf: returns the leaf hash itself.
    - Odd number of leaves at any level: duplicates the last leaf (Bitcoin standard).
    - Parent nodes are SHA-256 digests of left + right hexadecimal strings.

    Args:
        leaf_hashes: List of 64-character hexadecimal leaf/transaction hashes.

    Returns:
        A 64-character hexadecimal Merkle root string.
    """
    if not leaf_hashes:
        return EMPTY_MERKLE_ROOT

    current_level = list(leaf_hashes)

    while len(current_level) > 1:
        next_level: List[str] = []
        # If odd number of nodes, duplicate the last node
        if len(current_level) % 2 == 1:
            current_level.append(current_level[-1])

        for i in range(0, len(current_level), 2):
            parent = _hash_pair(current_level[i], current_level[i + 1])
            next_level.append(parent)

        current_level = next_level

    return current_level[0]


def generate_merkle_proof(
    leaf_hashes: List[str], target_index: int
) -> List[Tuple[str, str]]:
    """Generates an inclusion proof for the leaf at target_index.

    Args:
        leaf_hashes: List of all leaf hashes in the tree.
        target_index: 0-based index of the target leaf.

    Returns:
        List of tuples: (sibling_hash, direction) where direction is 'left' or 'right',
        indicating whether the sibling is to the left or right of the path node.

    Raises:
        IndexError: If target_index is out of bounds.
        ValueError: If leaf_hashes is empty.
    """
    if not leaf_hashes:
        raise ValueError("Cannot generate Merkle proof for an empty leaf set.")
    if target_index < 0 or target_index >= len(leaf_hashes):
        raise IndexError(f"Leaf index {target_index} out of range [0, {len(leaf_hashes) - 1}].")

    proof: List[Tuple[str, str]] = []
    current_level = list(leaf_hashes)
    current_idx = target_index

    while len(current_level) > 1:
        # Duplicate last node if odd
        if len(current_level) % 2 == 1:
            current_level.append(current_level[-1])

        # Find sibling
        if current_idx % 2 == 0:
            sibling_idx = current_idx + 1
            direction = "right"
        else:
            sibling_idx = current_idx - 1
            direction = "left"

        sibling_hash = current_level[sibling_idx]
        proof.append((sibling_hash, direction))

        # Advance to parent level
        next_level: List[str] = []
        for i in range(0, len(current_level), 2):
            next_level.append(_hash_pair(current_level[i], current_level[i + 1]))

        current_level = next_level
        current_idx = current_idx // 2

    return proof


def verify_merkle_proof(
    target_leaf_hash: str, proof: List[Tuple[str, str]], expected_root: str
) -> bool:
    """Verifies whether target_leaf_hash belongs to the tree defined by expected_root.

    Args:
        target_leaf_hash: 64-character hexadecimal leaf hash under verification.
        proof: Inclusion proof list of (sibling_hash, direction).
        expected_root: Expected 64-character hexadecimal Merkle root.

    Returns:
        True if the reconstructed root matches expected_root, False otherwise.
    """
    if not expected_root or len(expected_root) != 64:
        return False

    current_hash = target_leaf_hash
    for sibling_hash, direction in proof:
        if direction == "left":
            current_hash = _hash_pair(sibling_hash, current_hash)
        elif direction == "right":
            current_hash = _hash_pair(current_hash, sibling_hash)
        else:
            return False

    return current_hash == expected_root


__all__ = [
    "EMPTY_MERKLE_ROOT",
    "compute_merkle_root",
    "generate_merkle_proof",
    "verify_merkle_proof",
]
