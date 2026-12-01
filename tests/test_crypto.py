"""Comprehensive unit tests for deterministic canonical JSON serialization and SHA-256 hashing.

Note:
These unit tests verify algorithm correctness against standard test vectors,
type safety, boundary handling, and serialization determinism.
They do NOT claim to prove cryptographic collision resistance or security hardness.
"""

import math
import unittest

from bce.crypto import (
    MAX_SAFE_INTEGER,
    MIN_SAFE_INTEGER,
    SerializationError,
    canonical_json_bytes,
    hash_json,
    sha256_digest,
    sha256_hex,
)


class CustomInt(int):
    """Custom subclass of built-in int for strict type testing."""

    pass


class CustomStr(str):
    """Custom subclass of built-in str for strict type testing."""

    pass


class CustomList(list):
    """Custom subclass of built-in list for strict type testing."""

    pass


class CustomDict(dict):
    """Custom subclass of built-in dict for strict type testing."""

    pass


class TestStandardSHA256Vectors(unittest.TestCase):
    """Verifies raw SHA-256 hashing against standard NIST CAVP and RFC 6234 vectors."""

    def test_empty_input_vector(self) -> None:
        """Requirement 1: Verify empty input produces standard SHA-256 digest."""
        expected = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        self.assertEqual(sha256_hex(""), expected)
        self.assertEqual(sha256_hex(b""), expected)
        self.assertEqual(sha256_digest("").hex(), expected)
        self.assertEqual(sha256_digest(b"").hex(), expected)

    def test_abc_input_vector(self) -> None:
        """Requirement 2: Verify 'abc' produces standard SHA-256 digest."""
        expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        self.assertEqual(sha256_hex("abc"), expected)
        self.assertEqual(sha256_hex(b"abc"), expected)
        self.assertEqual(sha256_digest("abc").hex(), expected)
        self.assertEqual(sha256_digest(b"abc").hex(), expected)

    def test_56_byte_boundary_vector(self) -> None:
        """Requirement 3: Verify 56-byte (448-bit) standard test vector."""
        message = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq"
        expected = "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"
        self.assertEqual(sha256_hex(message), expected)
        self.assertEqual(sha256_hex(message.encode("utf-8")), expected)
        self.assertEqual(sha256_digest(message).hex(), expected)


class TestCanonicalSerialization(unittest.TestCase):
    """Verifies deterministic canonical JSON serialization rules."""

    def test_dictionary_key_order_invariance(self) -> None:
        """Requirement 4: Verify dictionary key order does not alter canonical serialization or hash."""
        dict_a = {"z": 100, "a": 200, "m": 300}
        dict_b = {"a": 200, "m": 300, "z": 100}
        dict_c = {"m": 300, "z": 100, "a": 200}

        expected_bytes = b'{"a":200,"m":300,"z":100}'
        self.assertEqual(canonical_json_bytes(dict_a), expected_bytes)
        self.assertEqual(canonical_json_bytes(dict_b), expected_bytes)
        self.assertEqual(canonical_json_bytes(dict_c), expected_bytes)

        self.assertEqual(hash_json(dict_a), hash_json(dict_b))
        self.assertEqual(hash_json(dict_b), hash_json(dict_c))

    def test_nested_dictionary_ordering(self) -> None:
        """Requirement 5: Verify keys at all nesting depths are sorted lexicographically."""
        nested_a = {
            "b": {"delta": 4, "alpha": 1},
            "a": [{"z": 9, "a": 8}, {"y": 7, "b": 6}],
        }
        nested_b = {
            "a": [{"a": 8, "z": 9}, {"b": 6, "y": 7}],
            "b": {"alpha": 1, "delta": 4},
        }

        expected_bytes = b'{"a":[{"a":8,"z":9},{"b":6,"y":7}],"b":{"alpha":1,"delta":4}}'
        self.assertEqual(canonical_json_bytes(nested_a), expected_bytes)
        self.assertEqual(canonical_json_bytes(nested_b), expected_bytes)
        self.assertEqual(hash_json(nested_a), hash_json(nested_b))

    def test_list_order_preservation(self) -> None:
        """Requirement 6: Verify list ordering is preserved and affects the hash."""
        list_a = [1, 2, 3]
        list_b = [3, 2, 1]

        self.assertEqual(canonical_json_bytes(list_a), b"[1,2,3]")
        self.assertEqual(canonical_json_bytes(list_b), b"[3,2,1]")
        self.assertNotEqual(hash_json(list_a), hash_json(list_b))

    def test_unicode_preservation_without_normalization(self) -> None:
        """Requirement 7: Verify Unicode code points are preserved without NFC normalization."""
        # Precomposed "é" (U+00E9) vs decomposed "e" + combining acute (U+0065 U+0301)
        precomposed = "\u00e9"
        decomposed = "\u0065\u0301"

        self.assertNotEqual(precomposed, decomposed)

        bytes_precomposed = canonical_json_bytes(precomposed)
        bytes_decomposed = canonical_json_bytes(decomposed)

        # Output bytes must differ because original code points are preserved verbatim
        self.assertEqual(bytes_precomposed, b'"\xc3\xa9"')
        self.assertEqual(bytes_decomposed, b'"e\xcc\x81"')
        self.assertNotEqual(bytes_precomposed, bytes_decomposed)
        self.assertNotEqual(hash_json(precomposed), hash_json(decomposed))

    def test_utf8_encoding_without_ascii_escapes(self) -> None:
        """Requirement 8: Verify UTF-8 characters are encoded directly without \\uXXXX escaping."""
        sample = {"greeting": "Hello, 世界! 🌍", "currency": "100€"}
        raw_bytes = canonical_json_bytes(sample)

        self.assertNotIn(b"\\u", raw_bytes)
        # Directly decode as UTF-8
        decoded = raw_bytes.decode("utf-8")
        self.assertIn("Hello, 世界! 🌍", decoded)
        self.assertIn("100€", decoded)

    def test_float_rejection(self) -> None:
        """Requirement 9: Verify floats (including NaN and Infinity) raise SerializationError."""
        invalid_floats = [
            1.0,
            0.0,
            -0.0,
            0.5,
            math.nan,
            math.inf,
            -math.inf,
            float("nan"),
            float("inf"),
            float("-inf"),
        ]
        for val in invalid_floats:
            with self.subTest(val=val):
                with self.assertRaises(SerializationError):
                    canonical_json_bytes(val)
                with self.assertRaises(SerializationError):
                    canonical_json_bytes({"amount": val})
                with self.assertRaises(SerializationError):
                    canonical_json_bytes([1, 2, val])

    def test_non_string_dictionary_key_rejection(self) -> None:
        """Requirement 10: Verify non-string dictionary keys raise SerializationError."""
        invalid_keys = [
            {1: "val"},
            {True: "val"},
            {None: "val"},
            {(1, 2): "val"},
        ]
        for invalid_dict in invalid_keys:
            with self.subTest(invalid_dict=invalid_dict):
                with self.assertRaises(SerializationError):
                    canonical_json_bytes(invalid_dict)

    def test_integer_boundary_acceptance_and_rejection(self) -> None:
        """Requirement 11: Verify integer boundaries [-(2**53 - 1), 2**53 - 1]."""
        # Accepted boundaries
        accepted = [
            0,
            1,
            -1,
            MAX_SAFE_INTEGER,
            MIN_SAFE_INTEGER,
            MAX_SAFE_INTEGER - 1,
            MIN_SAFE_INTEGER + 1,
        ]
        for val in accepted:
            with self.subTest(val=val):
                res = canonical_json_bytes(val)
                self.assertEqual(res, str(val).encode("utf-8"))

        # Rejected boundaries
        rejected = [
            MAX_SAFE_INTEGER + 1,
            MIN_SAFE_INTEGER - 1,
            2**53,
            -(2**53),
            2**64,
            -(2**64),
            10**30,
            -(10**30),
        ]
        for val in rejected:
            with self.subTest(val=val):
                with self.assertRaises(SerializationError):
                    canonical_json_bytes(val)
                with self.assertRaises(SerializationError):
                    canonical_json_bytes({"big_int": val})

    def test_boolean_handling(self) -> None:
        """Requirement 12: Verify bool is treated as JSON boolean, distinct from int."""
        self.assertEqual(canonical_json_bytes(True), b"true")
        self.assertEqual(canonical_json_bytes(False), b"false")
        self.assertEqual(canonical_json_bytes({"active": True, "flag": False}), b'{"active":true,"flag":false}')

        # Verify boolean inside container is not checked against integer limits
        self.assertEqual(canonical_json_bytes([True, False, 1, 0]), b"[true,false,1,0]")

    def test_circular_reference_rejection(self) -> None:
        """Requirement 13: Verify circular references raise SerializationError."""
        # Self-referencing list
        recursive_list: list = [1, 2]
        recursive_list.append(recursive_list)
        with self.assertRaises(SerializationError):
            canonical_json_bytes(recursive_list)

        # Self-referencing dict
        recursive_dict: dict = {"key": "val"}
        recursive_dict["self"] = recursive_dict
        with self.assertRaises(SerializationError):
            canonical_json_bytes(recursive_dict)

    def test_unsupported_object_rejection(self) -> None:
        """Requirement 14: Verify tuples, sets, custom objects raise SerializationError."""
        unsupported = [
            (1, 2),
            {1, 2},
            b"raw_bytes",
            object(),
            lambda x: x,
            TestCanonicalSerialization,
        ]
        for val in unsupported:
            with self.subTest(val=type(val).__name__):
                with self.assertRaises(SerializationError):
                    canonical_json_bytes(val)
                with self.assertRaises(SerializationError):
                    canonical_json_bytes({"item": val})

    def test_shared_non_circular_references(self) -> None:
        """Correction 2: Verify shared nested dictionary referenced from two keys serializes correctly."""
        shared = {"alpha": 1, "beta": 2}
        payload = {"branch_a": shared, "branch_b": shared}

        expected = b'{"branch_a":{"alpha":1,"beta":2},"branch_b":{"alpha":1,"beta":2}}'
        result = canonical_json_bytes(payload)
        self.assertEqual(result, expected)

        # Also verify shared structure inside mixed list and dict
        nested_payload = {"list": [shared, shared], "ref": shared}
        expected_nested = b'{"list":[{"alpha":1,"beta":2},{"alpha":1,"beta":2}],"ref":{"alpha":1,"beta":2}}'
        self.assertEqual(canonical_json_bytes(nested_payload), expected_nested)

    def test_lone_surrogate_rejection(self) -> None:
        """Correction 1: Verify lone Unicode surrogates raise SerializationError wrapping UnicodeEncodeError."""
        surrogates = [
            "\ud800",
            "\udfff",
            "prefix\ud800suffix",
        ]
        for val in surrogates:
            with self.subTest(val=repr(val)):
                # Root string
                with self.assertRaises(SerializationError) as ctx_root:
                    canonical_json_bytes(val)
                self.assertIsInstance(ctx_root.exception.__cause__, UnicodeEncodeError)

                # Nested in dictionary value
                with self.assertRaises(SerializationError) as ctx_dict_val:
                    canonical_json_bytes({"key": val})
                self.assertIsInstance(ctx_dict_val.exception.__cause__, UnicodeEncodeError)

                # Nested as dictionary key
                with self.assertRaises(SerializationError) as ctx_dict_key:
                    canonical_json_bytes({val: "value"})
                self.assertIsInstance(ctx_dict_key.exception.__cause__, UnicodeEncodeError)

                # Nested in list
                with self.assertRaises(SerializationError) as ctx_list:
                    canonical_json_bytes(["valid", val])
                self.assertIsInstance(ctx_list.exception.__cause__, UnicodeEncodeError)

                # Deeply nested
                with self.assertRaises(SerializationError) as ctx_deep:
                    canonical_json_bytes({"level1": [{"level2": val}]})
                self.assertIsInstance(ctx_deep.exception.__cause__, UnicodeEncodeError)

    def test_custom_subclasses_rejection(self) -> None:
        """Correction 3: Verify custom subclasses of int, str, list, and dict are strictly rejected."""
        # Standalone custom instances
        subclass_instances = [
            CustomInt(42),
            CustomStr("bce_string"),
            CustomList([1, 2, 3]),
            CustomDict({"key": "value"}),
        ]
        for inst in subclass_instances:
            with self.subTest(inst=type(inst).__name__):
                with self.assertRaises(SerializationError):
                    canonical_json_bytes(inst)

        # Nested in dictionary value
        with self.assertRaises(SerializationError):
            canonical_json_bytes({"num": CustomInt(10)})
        with self.assertRaises(SerializationError):
            canonical_json_bytes({"text": CustomStr("sub")})
        with self.assertRaises(SerializationError):
            canonical_json_bytes({"items": CustomList([1, 2])})
        with self.assertRaises(SerializationError):
            canonical_json_bytes({"map": CustomDict({"a": 1})})

        # Nested in list
        with self.assertRaises(SerializationError):
            canonical_json_bytes([1, CustomInt(10)])
        with self.assertRaises(SerializationError):
            canonical_json_bytes(["a", CustomStr("sub")])
        with self.assertRaises(SerializationError):
            canonical_json_bytes([CustomList([1, 2])])
        with self.assertRaises(SerializationError):
            canonical_json_bytes([CustomDict({"a": 1})])

        # CustomStr as dictionary key
        with self.assertRaises(SerializationError):
            canonical_json_bytes({CustomStr("custom_key"): "value"})


class TestRawHashingAndComposition(unittest.TestCase):
    """Verifies raw hashing behavior, input restrictions, and composition with serialization."""

    def test_raw_hashing_bytes_and_str(self) -> None:
        """Requirement 15: Verify sha256_digest and sha256_hex on bytes and str."""
        msg_str = "Blockchain Core Engine"
        msg_bytes = msg_str.encode("utf-8")

        digest_from_str = sha256_digest(msg_str)
        digest_from_bytes = sha256_digest(msg_bytes)
        self.assertEqual(digest_from_str, digest_from_bytes)
        self.assertEqual(len(digest_from_str), 32)

        hex_from_str = sha256_hex(msg_str)
        hex_from_bytes = sha256_hex(msg_bytes)
        self.assertEqual(hex_from_str, hex_from_bytes)
        self.assertEqual(len(hex_from_str), 64)
        self.assertEqual(hex_from_str, digest_from_str.hex())

    def test_raw_hashing_rejects_dictionaries_and_lists(self) -> None:
        """Requirement 16: Verify raw hashing functions reject dictionaries and lists."""
        invalid_inputs = [
            {"a": 1},
            [1, 2, 3],
            123,
            True,
            None,
            1.23,
        ]
        for val in invalid_inputs:
            with self.subTest(val=type(val).__name__):
                with self.assertRaises(TypeError):
                    sha256_hex(val)  # type: ignore[arg-type]
                with self.assertRaises(TypeError):
                    sha256_digest(val)  # type: ignore[arg-type]

    def test_hash_json_composition(self) -> None:
        """Requirement 17: Verify hash_json correctly combines canonical serialization and SHA-256."""
        payload = {
            "index": 1,
            "previous_hash": "0000000000000000000000000000000000000000000000000000000000000000",
            "timestamp": 1700000000,
            "data": "genesis transaction payload",
        }

        canonical_bytes = canonical_json_bytes(payload)
        expected_hash = sha256_hex(canonical_bytes)

        self.assertEqual(hash_json(payload), expected_hash)
        self.assertEqual(len(hash_json(payload)), 64)

        # Invalid JSON payload must raise SerializationError
        with self.assertRaises(SerializationError):
            hash_json({"invalid": 1.5})


if __name__ == "__main__":
    unittest.main()
