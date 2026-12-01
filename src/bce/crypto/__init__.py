"""Cryptographic hashing, deterministic serialization, Merkle tree, and signature primitives."""

from bce.crypto.exceptions import BCEError, SerializationError
from bce.crypto.hashing import hash_json, sha256_digest, sha256_hex
from bce.crypto.merkle import (
    EMPTY_MERKLE_ROOT,
    compute_merkle_root,
    generate_merkle_proof,
    verify_merkle_proof,
)
from bce.crypto.serialization import (
    MAX_SAFE_INTEGER,
    MIN_SAFE_INTEGER,
    canonical_json_bytes,
)
from bce.crypto.signatures import (
    SignatureError,
    generate_key_pair,
    sign_data,
    verify_signature,
)

__all__ = [
    "BCEError",
    "SerializationError",
    "SignatureError",
    "MAX_SAFE_INTEGER",
    "MIN_SAFE_INTEGER",
    "EMPTY_MERKLE_ROOT",
    "canonical_json_bytes",
    "sha256_digest",
    "sha256_hex",
    "hash_json",
    "compute_merkle_root",
    "generate_merkle_proof",
    "verify_merkle_proof",
    "generate_key_pair",
    "sign_data",
    "verify_signature",
]
