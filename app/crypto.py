import base64
import hashlib
import json
import os
import zlib
from typing import Any, Dict, Tuple

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

KDF_ITERATIONS = 600_000
SALT_BYTES = 16
NONCE_BYTES = 12
AAD_TAG = b"account-magic-box:v1"


class CryptoError(Exception):
    """Raised when backup encryption or decryption fails."""


def _derive_key(passphrase: str, salt: bytes, iterations: int = KDF_ITERATIONS) -> bytes:
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=iterations,
    )
    return kdf.derive(passphrase.encode("utf-8"))


def encrypt_backup(payload: Dict[str, Any], passphrase: str) -> Tuple[str, str]:
    """
    Compress and encrypt a backup payload dict using PBKDF2-HMAC-SHA256 + AES-256-GCM.

    Returns:
        (envelope_json_str, sha256_checksum_of_envelope)
    """
    if not passphrase or len(passphrase) < 6:
        raise CryptoError("加密口令长度至少需要 6 位")

    plaintext = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(plaintext, level=6)

    salt = os.urandom(SALT_BYTES)
    nonce = os.urandom(NONCE_BYTES)
    key = _derive_key(passphrase, salt, KDF_ITERATIONS)

    ciphertext = AESGCM(key).encrypt(nonce, compressed, AAD_TAG)

    envelope = {
        "v": 1,
        "kdf": "pbkdf2-sha256",
        "iter": KDF_ITERATIONS,
        "alg": "AES-256-GCM",
        "cmp": "zlib",
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ct": base64.b64encode(ciphertext).decode("ascii"),
    }
    envelope_str = json.dumps(envelope, separators=(",", ":"))
    checksum = hashlib.sha256(envelope_str.encode("utf-8")).hexdigest()
    return envelope_str, checksum


def decrypt_backup(envelope_str: str, passphrase: str, expected_checksum: str = "") -> Dict[str, Any]:
    """
    Verify integrity and decrypt a backup envelope JSON string back into a payload dict.
    """
    if not passphrase:
        raise CryptoError("请输入解密口令")

    if expected_checksum:
        actual_checksum = hashlib.sha256(envelope_str.encode("utf-8")).hexdigest()
        if actual_checksum != expected_checksum:
            raise CryptoError("云端备份校验和不一致，数据可能已损坏或被篡改")

    try:
        envelope = json.loads(envelope_str)
        if envelope.get("v") != 1 or envelope.get("alg") != "AES-256-GCM":
            raise CryptoError("不支持的加密备份版本或算法")
        iterations = int(envelope.get("iter", KDF_ITERATIONS))
        if iterations < 100_000 or iterations > 5_000_000:
            raise CryptoError("加密参数异常")
        salt = base64.b64decode(envelope["salt"])
        nonce = base64.b64decode(envelope["nonce"])
        ciphertext = base64.b64decode(envelope["ct"])
    except CryptoError:
        raise
    except Exception as exc:
        raise CryptoError(f"备份密文格式损坏：{exc}") from exc

    key = _derive_key(passphrase, salt, iterations)
    try:
        decrypted = AESGCM(key).decrypt(nonce, ciphertext, AAD_TAG)
    except InvalidTag as exc:
        raise CryptoError("解密失败：加密口令错误，或密文已被篡改") from exc

    try:
        raw_bytes = zlib.decompress(decrypted) if envelope.get("cmp") == "zlib" else decrypted
        payload = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(payload, dict):
            raise CryptoError("解密后的数据格式无效")
        return payload
    except CryptoError:
        raise
    except Exception as exc:
        raise CryptoError(f"解密后解析数据失败：{exc}") from exc
