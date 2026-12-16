#!/usr/bin/env python3
"""Decrypt an AyuGram device IPA artifact encrypted for this workstation."""

import argparse
import hashlib
import os
import sys
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives import hashes, padding, serialization
from cryptography.hazmat.primitives.asymmetric import padding as asymmetric_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


def normalize_openssl_passphrase(passphrase: bytes) -> bytes:
    """Match `openssl enc -pass file:...`, which discards the line ending."""
    return passphrase.rstrip(b"\r\n")


def decrypt_artifact(artifact_dir: Path, private_key_path: Path, output_path: Path) -> None:
    encrypted_ipa_path = artifact_dir / "Telegram.ipa.enc"
    encrypted_key_path = artifact_dir / "ipa.key.enc"
    expected_hash_path = artifact_dir / "IPA_SHA256.txt"

    encrypted = encrypted_ipa_path.read_bytes()
    if not encrypted.startswith(b"Salted__") or len(encrypted) < 32 or len(encrypted) % 16 != 0:
        raise ValueError("Encrypted IPA is not a valid OpenSSL AES-CBC file")
    expected_ciphertext_hash = (artifact_dir / "CIPHERTEXT_SHA256.txt").read_text(encoding="ascii").strip().lower()
    if hashlib.sha256(encrypted).hexdigest() != expected_ciphertext_hash:
        raise ValueError("Encrypted artifact SHA-256 does not match its manifest")

    private_key = serialization.load_pem_private_key(private_key_path.read_bytes(), password=None)
    passphrase = private_key.decrypt(
        encrypted_key_path.read_bytes(),
        asymmetric_padding.OAEP(
            mgf=asymmetric_padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    # The RSA envelope wraps raw file bytes, including a final newline.
    passphrase = normalize_openssl_passphrase(passphrase)

    salt = encrypted[8:16]
    ciphertext = encrypted[16:]
    derivation = PBKDF2HMAC(algorithm=hashes.SHA256(), length=48, salt=salt, iterations=200000)
    material = derivation.derive(passphrase)
    decryptor = Cipher(algorithms.AES(material[:32]), modes.CBC(material[32:])).decryptor()
    padded_plaintext = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = padding.PKCS7(algorithms.AES.block_size).unpadder()
    plaintext = unpadder.update(padded_plaintext) + unpadder.finalize()

    expected_hash = expected_hash_path.read_text(encoding="ascii").strip().lower()
    actual_hash = hashlib.sha256(plaintext).hexdigest()
    if actual_hash != expected_hash:
        raise ValueError("Decrypted IPA SHA-256 does not match the encrypted artifact manifest")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {output_path}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".ayugram-ipa-", dir=output_path.parent)
    try:
        with os.fdopen(fd, "wb") as destination:
            destination.write(plaintext)
        os.replace(temporary_name, output_path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact_dir", type=Path, help="directory containing the downloaded encrypted artifact")
    parser.add_argument("private_key", type=Path, help="local RSA private key created for this workstation")
    parser.add_argument("output", type=Path, help="destination .ipa path")
    args = parser.parse_args()
    try:
        decrypt_artifact(args.artifact_dir, args.private_key, args.output)
    except Exception as error:
        print(f"Decryption failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified IPA written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
