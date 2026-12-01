"""Cryptographic and serialization exceptions for the Blockchain Core Engine."""


class BCEError(Exception):
    """Base exception for all Blockchain Core Engine errors."""

    pass


class SerializationError(BCEError):
    """Raised when data cannot be deterministically serialized into canonical JSON."""

    pass


__all__ = ["BCEError", "SerializationError"]
