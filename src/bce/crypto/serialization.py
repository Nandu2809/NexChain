"""Deterministic canonical JSON serialization module.

Serialization rules:
1. Lexicographical key sorting across all dictionary levels (sort_keys=True).
2. Compact separators without whitespace (separators=(',', ':')).
3. Native UTF-8 encoding preserving original Unicode code points (ensure_ascii=False, no NFC normalization).
4. Strict rejection of floating-point numbers (including NaN, Infinity, -Infinity).
5. Strict rejection of integers outside the safe range [-(2**53 - 1), 2**53 - 1].
6. Preserved sequence order for lists.
7. Rejection of non-string dictionary keys, sets, tuples, and custom objects.
8. Strict type checking: exact built-in types only (subclasses of int, str, list, dict rejected).
9. Detection of circular references, raising SerializationError.
10. Conversion of invalid Unicode (surrogates) into SerializationError during UTF-8 encoding.
"""

import json
from typing import Any

from bce.crypto.exceptions import SerializationError

# JavaScript/JSON standard safe integer boundaries (IEEE 754 precision limit: 2^53 - 1)
MAX_SAFE_INTEGER: int = (2**53) - 1
MIN_SAFE_INTEGER: int = -((2**53) - 1)


def _validate_canonical_data(data: Any, seen: set[int] | None = None) -> None:
    """Recursively validates data structure against canonical serialization rules."""
    if seen is None:
        seen = set()

    t = type(data)

    # In Python, bool is a subclass of int (isinstance(True, int) is True).
    # Exact type check ensures bool is handled as a boolean and not confused with int.
    if t is bool:
        return

    # Reject custom subclasses of int; accept only exact built-in int within safe boundaries.
    if t is int:
        if data < MIN_SAFE_INTEGER or data > MAX_SAFE_INTEGER:
            raise SerializationError(
                f"Integer {data} is outside approved range [{MIN_SAFE_INTEGER}, {MAX_SAFE_INTEGER}]."
            )
        return

    # Reject floats (and any float subclasses) explicitly.
    if t is float or isinstance(data, float):
        raise SerializationError(
            f"Floating-point numbers are strictly forbidden in canonical JSON: {data}"
        )

    # Reject custom subclasses of str; accept only exact built-in str.
    if t is str:
        # Unicode normalization (e.g. NFC) is deliberately omitted per specification.
        # Original Unicode code points must be preserved verbatim.
        return

    # Exact None check.
    if data is None:
        return

    # Container types: reject custom subclasses of list and dict.
    if t is list:
        obj_id = id(data)
        if obj_id in seen:
            raise SerializationError("Circular reference detected in data structure.")
        seen.add(obj_id)
        try:
            for item in data:
                _validate_canonical_data(item, seen)
        finally:
            seen.remove(obj_id)
        return

    if t is dict:
        obj_id = id(data)
        if obj_id in seen:
            raise SerializationError("Circular reference detected in data structure.")
        seen.add(obj_id)
        try:
            for key, value in data.items():
                if type(key) is not str:
                    raise SerializationError(
                        f"Dictionary keys must be exact strings, got {type(key).__name__}: {key!r}"
                    )
                _validate_canonical_data(value, seen)
        finally:
            seen.remove(obj_id)
        return

    raise SerializationError(
        f"Unsupported data type for canonical JSON serialization: {type(data).__name__}"
    )


def canonical_json_bytes(data: Any) -> bytes:
    """Serializes a data structure into deterministic canonical UTF-8 JSON bytes.

    Design decisions:
    - Unicode: Preserves exact original Unicode code points without automatic
      normalization (e.g., NFC). Encodes to UTF-8 directly.
    - Numbers: Only exact integers within [-(2**53 - 1), (2**53 - 1)] are accepted.
      Floating-point numbers are rejected to prevent IEEE 754 precision drift.
    - Types: Only exact built-in types (int, bool, str, list, dict, None) are permitted;
      custom subclasses are strictly rejected.
    - Dictionaries: Keys are lexicographically sorted at every depth. All keys must be exact strings.
    - Formatting: Whitespace around delimiters is completely stripped.

    Args:
        data: A JSON-compatible data structure conforming to canonical rules.

    Returns:
        The deterministic UTF-8 encoded bytes of the canonical JSON string.

    Raises:
        SerializationError: If data contains floats, integers out of range,
            custom type subclasses, non-string dictionary keys, circular references,
            unencodable Unicode surrogates, or unsupported types.
    """
    _validate_canonical_data(data)

    try:
        serialized = json.dumps(
            data,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
        return serialized.encode("utf-8")
    except (TypeError, ValueError) as err:
        raise SerializationError(f"Failed to serialize canonical JSON: {err}") from err


__all__ = ["MAX_SAFE_INTEGER", "MIN_SAFE_INTEGER", "canonical_json_bytes"]
