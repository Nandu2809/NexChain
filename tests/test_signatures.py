"""Unit tests for ECDSA SECP256k1 digital signatures and key management."""

import unittest

from bce.crypto.signatures import (
    SignatureError,
    generate_key_pair,
    sign_data,
    verify_signature,
)


class TestDigitalSignatures(unittest.TestCase):
    """Verifies keypair generation, signature signing, and verification."""

    def test_key_pair_generation(self) -> None:
        """Keypair generation produces valid PKCS8 PEM private key and 130-char public key hex."""
        priv_pem, pub_hex = generate_key_pair()

        self.assertIn("BEGIN PRIVATE KEY", priv_pem)
        self.assertIn("END PRIVATE KEY", priv_pem)
        self.assertEqual(len(pub_hex), 130)  # 65 bytes uncompressed SECP256k1 (0x04 + 32-byte X + 32-byte Y)
        self.assertTrue(pub_hex.startswith("04"))

    def test_sign_and_verify_valid(self) -> None:
        """Data signed with private key verifies successfully with public key."""
        priv_pem, pub_hex = generate_key_pair()
        message = "BCE transaction payload: transfer 50 units"

        signature = sign_data(priv_pem, message)
        self.assertIsInstance(signature, str)
        self.assertGreater(len(signature), 0)

        is_valid = verify_signature(pub_hex, message, signature)
        self.assertTrue(is_valid)

    def test_tampered_message_rejection(self) -> None:
        """Tampered message fails signature verification."""
        priv_pem, pub_hex = generate_key_pair()
        message = "Transfer 10 tokens"
        signature = sign_data(priv_pem, message)

        tampered = "Transfer 1000000 tokens"
        self.assertFalse(verify_signature(pub_hex, tampered, signature))

    def test_wrong_public_key_rejection(self) -> None:
        """Valid signature verified against another keypair's public key returns False."""
        priv_a, pub_a = generate_key_pair()
        priv_b, pub_b = generate_key_pair()
        message = "Authenticated state transition"

        sig_a = sign_data(priv_a, message)
        self.assertFalse(verify_signature(pub_b, message, sig_a))

    def test_invalid_signature_hex_returns_false(self) -> None:
        """Corrupted or invalid hex signature returns False without crashing."""
        _, pub_hex = generate_key_pair()
        self.assertFalse(verify_signature(pub_hex, "msg", "invalid_hex"))
        self.assertFalse(verify_signature(pub_hex, "msg", "0011223344"))
        self.assertFalse(verify_signature(pub_hex, "msg", ""))

    def test_invalid_private_key_raises_signature_error(self) -> None:
        """Malformed private key PEM raises SignatureError."""
        with self.assertRaises(SignatureError):
            sign_data("not_a_pem_key", "msg")


if __name__ == "__main__":
    unittest.main()
