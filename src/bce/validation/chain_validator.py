"""Blockchain validation rules engine and tamper detection."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set

from bce.core.block import Block, GENESIS_PREVIOUS_HASH
from bce.core.pow import verify_proof_of_work
from bce.crypto.exceptions import BCEError


class ValidationError(BCEError):
    """Raised when blockchain integrity, linkage, or invariants fail validation."""

    pass


@dataclass
class ValidationResult:
    """Structured result of blockchain validation."""

    is_valid: bool
    error: Optional[str] = None
    fault_index: Optional[int] = None
    details: Optional[Dict[str, Any]] = None

    def __bool__(self) -> bool:
        return self.is_valid


class ChainValidator:
    """Audits blockchain integrity, cryptographic linkage, and transaction invariants."""

    @staticmethod
    def validate_block_transactions(block: Block) -> None:
        """Validates all transactions within a block for semantic correctness and signatures."""
        seen_tx_ids: Set[str] = set()
        for idx, tx in enumerate(block.transactions):
            tx.validate()
            if tx.tx_id in seen_tx_ids:
                raise ValidationError(
                    f"Duplicate transaction ID '{tx.tx_id}' within block index {block.header.index}."
                )
            seen_tx_ids.add(tx.tx_id)

    @classmethod
    def validate(
        cls,
        chain: List[Block],
        expected_difficulty: Optional[int] = None,
        min_difficulty: Optional[int] = None,
    ) -> ValidationResult:
        """Performs a comprehensive cryptographic and invariant audit across the blockchain.

        Consensus rules enforced:
        - Fixed difficulty: Every ordinary block (index >= 1) must adhere to the configured difficulty.
        - Genesis exception: Genesis block (index 0) has difficulty 0.
        - Negative difficulty: Strictly rejected.
        - Unexpected difficulty change: Ordinary blocks changing difficulty mid-chain are rejected.
        - Minimum difficulty: If min_difficulty is specified, ordinary blocks must meet or exceed it.

        Args:
            chain: List of Block objects in sequential order.
            expected_difficulty: Trusted consensus difficulty constraint. If set, every ordinary
                block must match this exact difficulty.
            min_difficulty: Minimum allowed difficulty for ordinary blocks (used by peer sync).

        Returns:
            ValidationResult specifying boolean status, failure reason, and fault index.
        """
        if expected_difficulty is not None and expected_difficulty < 0:
            return ValidationResult(
                is_valid=False,
                error=f"Expected consensus difficulty cannot be negative: {expected_difficulty}.",
                fault_index=None,
            )

        if min_difficulty is not None and min_difficulty < 0:
            return ValidationResult(
                is_valid=False,
                error=f"Minimum consensus difficulty cannot be negative: {min_difficulty}.",
                fault_index=None,
            )

        if not chain:
            return ValidationResult(
                is_valid=False,
                error="Blockchain cannot be empty.",
                fault_index=None,
            )

        # 1. Genesis block verification
        genesis = chain[0]
        if genesis.header.index != 0:
            return ValidationResult(
                is_valid=False,
                error=f"Genesis block must have index 0, got {genesis.header.index}.",
                fault_index=0,
            )
        if genesis.header.previous_hash != GENESIS_PREVIOUS_HASH:
            return ValidationResult(
                is_valid=False,
                error=f"Genesis block previous_hash must be {GENESIS_PREVIOUS_HASH}, got {genesis.header.previous_hash}.",
                fault_index=0,
            )
        if genesis.header.difficulty != 0:
            return ValidationResult(
                is_valid=False,
                error=f"Genesis block difficulty must be 0, got {genesis.header.difficulty}.",
                fault_index=0,
            )

        expected_genesis_hash = genesis.header.compute_hash()
        if genesis.block_hash != expected_genesis_hash:
            return ValidationResult(
                is_valid=False,
                error=f"Genesis block hash mismatch: expected {expected_genesis_hash}, stored {genesis.block_hash}.",
                fault_index=0,
            )

        recomputed_merkle = genesis.compute_merkle_root()
        if genesis.header.merkle_root != recomputed_merkle:
            return ValidationResult(
                is_valid=False,
                error=f"Genesis Merkle root mismatch: expected {recomputed_merkle}, stored {genesis.header.merkle_root}.",
                fault_index=0,
            )

        try:
            cls.validate_block_transactions(genesis)
        except Exception as err:
            return ValidationResult(
                is_valid=False,
                error=f"Genesis transaction invalid: {err}",
                fault_index=0,
            )

        # Track global transactions for cross-block replay / duplication detection
        global_tx_ids: Set[str] = set(tx.tx_id for tx in genesis.transactions)

        # 2. Sequential block linkage verification and difficulty consensus enforcement
        target_difficulty = expected_difficulty
        if target_difficulty is None and len(chain) > 1:
            target_difficulty = chain[1].header.difficulty

        for i in range(1, len(chain)):
            prev_block = chain[i - 1]
            curr_block = chain[i]
            idx = curr_block.header.index

            # Negative difficulty check
            if curr_block.header.difficulty < 0:
                return ValidationResult(
                    is_valid=False,
                    error=f"Block {i} has negative difficulty: {curr_block.header.difficulty}.",
                    fault_index=i,
                )

            # Minimum difficulty threshold (if configured)
            if min_difficulty is not None and curr_block.header.difficulty < min_difficulty:
                return ValidationResult(
                    is_valid=False,
                    error=(
                        f"Difficulty below consensus threshold at block {i}: "
                        f"required at least {min_difficulty}, got {curr_block.header.difficulty}."
                    ),
                    fault_index=i,
                )

            # Fixed difficulty consensus rule
            if target_difficulty is not None and curr_block.header.difficulty != target_difficulty:
                return ValidationResult(
                    is_valid=False,
                    error=(
                        f"Difficulty mismatch at block {i}: "
                        f"expected fixed difficulty {target_difficulty}, got {curr_block.header.difficulty}."
                    ),
                    fault_index=i,
                )

            # Index continuity
            if idx != prev_block.header.index + 1:
                return ValidationResult(
                    is_valid=False,
                    error=f"Index discontinuity at block {i}: expected {prev_block.header.index + 1}, got {idx}.",
                    fault_index=i,
                )

            # Previous hash linkage
            if curr_block.header.previous_hash != prev_block.block_hash:
                return ValidationResult(
                    is_valid=False,
                    error=(
                        f"Cryptographic linkage broken at block {i}: "
                        f"previous_hash '{curr_block.header.previous_hash}' does not match "
                        f"parent hash '{prev_block.block_hash}'."
                    ),
                    fault_index=i,
                )

            # Header hash integrity
            expected_hash = curr_block.header.compute_hash()
            if curr_block.block_hash != expected_hash:
                return ValidationResult(
                    is_valid=False,
                    error=f"Stored block hash mismatch at block {i}: expected {expected_hash}, stored {curr_block.block_hash}.",
                    fault_index=i,
                )

            # Merkle root integrity
            calculated_merkle = curr_block.compute_merkle_root()
            if curr_block.header.merkle_root != calculated_merkle:
                return ValidationResult(
                    is_valid=False,
                    error=(
                        f"Merkle root mismatch at block {i}: "
                        f"header has '{curr_block.header.merkle_root}', computed '{calculated_merkle}'."
                    ),
                    fault_index=i,
                )

            # Monotonic timestamp
            if curr_block.header.timestamp < prev_block.header.timestamp:
                return ValidationResult(
                    is_valid=False,
                    error=(
                        f"Timestamp non-monotonicity at block {i}: "
                        f"timestamp {curr_block.header.timestamp} is before parent {prev_block.header.timestamp}."
                    ),
                    fault_index=i,
                )

            # Validate transaction semantic invariants and signatures
            try:
                cls.validate_block_transactions(curr_block)
            except Exception as err:
                return ValidationResult(
                    is_valid=False,
                    error=f"Invalid transaction in block {i}: {err}",
                    fault_index=i,
                )

            # Check for cross-block replay / duplicate transaction
            for tx in curr_block.transactions:
                if tx.tx_id in global_tx_ids:
                    return ValidationResult(
                        is_valid=False,
                        error=f"Duplicate transaction '{tx.tx_id}' detected at block {i} (already present in earlier block).",
                        fault_index=i,
                    )
                global_tx_ids.add(tx.tx_id)

            # Proof of work verification
            if not verify_proof_of_work(curr_block.header):
                return ValidationResult(
                    is_valid=False,
                    error=f"Proof of Work target failed at block {i} for difficulty {curr_block.header.difficulty}.",
                    fault_index=i,
                )

        return ValidationResult(is_valid=True)

    @classmethod
    def validate_or_raise(
        cls,
        chain: List[Block],
        expected_difficulty: Optional[int] = None,
        min_difficulty: Optional[int] = None,
    ) -> None:
        """Validates chain and raises ValidationError if invalid."""
        result = cls.validate(
            chain,
            expected_difficulty=expected_difficulty,
            min_difficulty=min_difficulty,
        )
        if not result.is_valid:
            raise ValidationError(f"Validation failure at block {result.fault_index}: {result.error}")


__all__ = ["ChainValidator", "ValidationError", "ValidationResult"]
