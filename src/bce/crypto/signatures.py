"""Digital signatures using ECDSA on SECP256k1 curve with SHA-256."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import (
    decode_dss_signature,
    encode_dss_signature,
)

from bce.crypto.exceptions import BCEError


class SignatureError(BCEError):
    """Raised when key generation, signing, or public key serialization fails."""

    pass


def generate_key_pair() -> tuple[str, str]:
    """Generates a new ECDSA private/public keypair on the SECP256k1 curve.

    Returns:
        tuple (private_key_pem, public_key_hex):
            - private_key_pem: PKCS8 PEM formatted string containing the private key.
            - public_key_hex: 130-character uncompressed hexadecimal public key.
    """
    private_key = ec.generate_private_key(ec.SECP256K1())

    pem_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    private_key_pem = pem_bytes.decode("utf-8")

    public_key = private_key.public_key()
    pub_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    public_key_hex = pub_bytes.hex()

    return private_key_pem, public_key_hex


def sign_data(private_key_pem: str, data: bytes | str) -> str:
    """Signs data using a private key and returns the DER signature in hexadecimal.

    Args:
        private_key_pem: PKCS8 PEM encoded private key string.
        data: Payload bytes or string to sign. Strings are encoded to UTF-8.

    Returns:
        Hexadecimal DER-encoded signature string.

    Raises:
        SignatureError: If key loading or signature computation fails.
    """
    try:
        raw_bytes = data if isinstance(data, bytes) else data.encode("utf-8")
        private_key = serialization.load_pem_private_key(
            private_key_pem.encode("utf-8"),
            password=None,
        )
        if not isinstance(private_key, ec.EllipticCurvePrivateKey):
            raise SignatureError("Private key must be an elliptic curve key.")

        signature_bytes = private_key.sign(
            raw_bytes,
            ec.ECDSA(hashes.SHA256()),
        )
        return signature_bytes.hex()
    except Exception as err:
        if isinstance(err, SignatureError):
            raise
        raise SignatureError(f"Failed to sign data: {err}") from err


def verify_signature(
    public_key_hex: str, data: bytes | str, signature_hex: str
) -> bool:
    """Verifies an ECDSA SECP256k1 signature against public key and data.

    Args:
        public_key_hex: 130-character uncompressed public key hex string.
        data: Payload bytes or string that was signed.
        signature_hex: Hexadecimal DER-encoded signature string.

    Returns:
        True if signature is valid, False otherwise.
    """
    if not public_key_hex or not signature_hex:
        return False

    try:
        raw_bytes = data if isinstance(data, bytes) else data.encode("utf-8")
        pub_bytes = bytes.fromhex(public_key_hex)
        sig_bytes = bytes.fromhex(signature_hex)

        public_key = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256K1(), pub_bytes
        )

        public_key.verify(sig_bytes, raw_bytes, ec.ECDSA(hashes.SHA256()))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False
    except Exception:
        return False


__all__ = [
    "SignatureError",
    "generate_key_pair",
    "sign_data",
    "verify_signature",
]
