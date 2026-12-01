"""Cryptographic SHA-256 hashing module for raw bytes, strings, and canonical JSON."""

import hashlib
from typing import Any

from bce.crypto.serialization import canonical_json_bytes


def sha256_digest(data: bytes | str) -> bytes:
    """Computes the raw 32-byte SHA-256 binary digest of the input.

    Args:
        data: Raw bytes or string to hash. Strings are encoded to UTF-8
            directly without Unicode normalization.

    Returns:
        The 32-byte binary digest.

    Raises:
        TypeError: If data is neither bytes nor str. Dictionaries and lists
            are explicitly not serialized automatically by this function.
    """
    if isinstance(data, bytes):
        raw_bytes = data
    elif isinstance(data, str):
        raw_bytes = data.encode("utf-8")
    else:
        raise TypeError(
            f"sha256_digest expects bytes or str, got {type(data).__name__}"
        )

    return hashlib.sha256(raw_bytes).digest()


def sha256_hex(data: bytes | str) -> str:
    """Computes the 64-character lowercase hexadecimal SHA-256 digest of the input.

    Args:
        data: Raw bytes or string to hash. Strings are encoded to UTF-8
            directly without Unicode normalization.

    Returns:
        A 64-character lowercase hexadecimal string.

    Raises:
        TypeError: If data is neither bytes nor str. Dictionaries and lists
            are explicitly not serialized automatically by this function.
    """
    if isinstance(data, bytes):
        raw_bytes = data
    elif isinstance(data, str):
        raw_bytes = data.encode("utf-8")
    else:
        raise TypeError(
            f"sha256_hex expects bytes or str, got {type(data).__name__}"
        )

    return hashlib.sha256(raw_bytes).hexdigest()


def hash_json(data: Any) -> str:
    """Serializes data using canonical JSON rules and computes its SHA-256 hex digest.

    Args:
        data: A JSON-compatible data structure conforming to canonical rules.

    Returns:
        A 64-character lowercase hexadecimal SHA-256 digest of the canonical bytes.

    Raises:
        SerializationError: If data fails canonical JSON validation or serialization.
    """
    canonical_bytes = canonical_json_bytes(data)
    return sha256_hex(canonical_bytes)


__all__ = ["hash_json", "sha256_digest", "sha256_hex"]
