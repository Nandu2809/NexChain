"""Unit tests for Merkle tree construction and inclusion proofs."""

import unittest

from bce.crypto.hashing import sha256_hex
from bce.crypto.merkle import (
    EMPTY_MERKLE_ROOT,
    compute_merkle_root,
    generate_merkle_proof,
    verify_merkle_proof,
)


class TestMerkleTree(unittest.TestCase):
    """Verifies Merkle tree calculation, odd-node duplication, and inclusion proofs."""

    def test_empty_leaves_returns_zero_hash(self) -> None:
        """Empty list of leaves produces the standard 64-zero Merkle root."""
        root = compute_merkle_root([])
        self.assertEqual(root, EMPTY_MERKLE_ROOT)
        self.assertEqual(len(root), 64)

    def test_single_leaf_root(self) -> None:
        """Single leaf returns that leaf hash as root."""
        leaf = sha256_hex("tx1")
        root = compute_merkle_root([leaf])
        self.assertEqual(root, leaf)

    def test_two_leaves_root(self) -> None:
        """Two leaves produce parent hash of left + right."""
        leaf_a = sha256_hex("tx_a")
        leaf_b = sha256_hex("tx_b")
        expected_root = sha256_hex(leaf_a + leaf_b)
        root = compute_merkle_root([leaf_a, leaf_b])
        self.assertEqual(root, expected_root)

    def test_odd_leaves_duplication(self) -> None:
        """Odd number of leaves duplicates the last leaf at that tree level."""
        leaf_a = sha256_hex("tx_a")
        leaf_b = sha256_hex("tx_b")
        leaf_c = sha256_hex("tx_c")

        # Level 1: [leaf_a, leaf_b], [leaf_c, leaf_c (duplicated)]
        p1 = sha256_hex(leaf_a + leaf_b)
        p2 = sha256_hex(leaf_c + leaf_c)
        expected_root = sha256_hex(p1 + p2)

        root = compute_merkle_root([leaf_a, leaf_b, leaf_c])
        self.assertEqual(root, expected_root)

    def test_merkle_inclusion_proof_validity(self) -> None:
        """Valid inclusion proofs verify successfully against the calculated root."""
        leaves = [sha256_hex(f"tx_{i}") for i in range(7)]
        root = compute_merkle_root(leaves)

        for idx, leaf in enumerate(leaves):
            proof = generate_merkle_proof(leaves, idx)
            is_valid = verify_merkle_proof(leaf, proof, root)
            self.assertTrue(is_valid, f"Proof failed for leaf index {idx}")

    def test_merkle_proof_tampered_leaf_rejection(self) -> None:
        """Tampered leaf hash causes verification failure."""
        leaves = [sha256_hex(f"tx_{i}") for i in range(4)]
        root = compute_merkle_root(leaves)

        proof = generate_merkle_proof(leaves, 1)
        tampered_leaf = sha256_hex("tampered_content")

        self.assertFalse(verify_merkle_proof(tampered_leaf, proof, root))

    def test_merkle_proof_tampered_root_rejection(self) -> None:
        """Valid leaf verified against wrong root returns False."""
        leaves = [sha256_hex(f"tx_{i}") for i in range(4)]
        root = compute_merkle_root(leaves)
        tampered_root = "f" * 64

        proof = generate_merkle_proof(leaves, 2)
        self.assertFalse(verify_merkle_proof(leaves[2], proof, tampered_root))

    def test_proof_out_of_bounds_index(self) -> None:
        """Out of bounds index raises IndexError."""
        leaves = [sha256_hex("tx1")]
        with self.assertRaises(IndexError):
            generate_merkle_proof(leaves, 5)
        with self.assertRaises(IndexError):
            generate_merkle_proof(leaves, -1)

    def test_proof_empty_tree_raises_value_error(self) -> None:
        """Attempting to generate a proof for an empty leaf set raises ValueError."""
        with self.assertRaises(ValueError):
            generate_merkle_proof([], 0)

    def test_merkle_duplicate_leaf_ambiguity(self) -> None:
        """Under Bitcoin-style odd-node duplication, [A, B, C] and [A, B, C, C] produce identical roots (CVE-2012-2459)."""
        leaf_a = sha256_hex("tx_a")
        leaf_b = sha256_hex("tx_b")
        leaf_c = sha256_hex("tx_c")

        root_3 = compute_merkle_root([leaf_a, leaf_b, leaf_c])
        root_4 = compute_merkle_root([leaf_a, leaf_b, leaf_c, leaf_c])

        self.assertEqual(root_3, root_4)

        # Inclusion proof for leaf C at index 2 in 3-leaf tree verifies against root_4 as well
        proof_3 = generate_merkle_proof([leaf_a, leaf_b, leaf_c], 2)
        self.assertTrue(verify_merkle_proof(leaf_c, proof_3, root_4))


if __name__ == "__main__":
    unittest.main()
