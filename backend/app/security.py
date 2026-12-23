"""Security primitives: password hashing, JWT, plate encryption and normalization."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from .config import settings

# ---------------------------------------------------------------- passwords
_PBKDF2_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------- JWT (HS256)
def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(subject: str, role: str) -> str:
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": subject,
        "role": role,
        "iat": now,
        "exp": now + settings.jwt_ttl_minutes * 60,
    }
    segments = [
        _b64url(json.dumps(header, separators=(",", ":")).encode()),
        _b64url(json.dumps(payload, separators=(",", ":")).encode()),
    ]
    signing_input = ".".join(segments).encode("ascii")
    signature = hmac.new(settings.jwt_secret.encode(), signing_input, hashlib.sha256).digest()
    segments.append(_b64url(signature))
    return ".".join(segments)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected = hmac.new(settings.jwt_secret.encode(), signing_input, hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64url_decode(signature_b64)):
            return None
        payload = json.loads(_b64url_decode(payload_b64))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except (ValueError, json.JSONDecodeError, TypeError):
        return None


# ---------------------------------------------------------------- plate crypto
def _fernet() -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(settings.plate_encryption_secret.encode()).digest())
    return Fernet(key)


def encrypt_plate(plate: str) -> str:
    return _fernet().encrypt(plate.encode("utf-8")).decode("ascii")


def decrypt_plate(token: str | None) -> str:
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


# ---------------------------------------------------------------- plate helpers
_DIGIT_CONFUSIONS = str.maketrans({"O": "0", "Q": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "G": "6", "B": "8"})


def raw_plate(text: str | None) -> str:
    """Uppercase alphanumeric form used for display/formatting."""
    return re.sub(r"[^A-Z0-9]", "", (text or "").upper())


def canonical_plate(text: str | None) -> str:
    """Normalize OCR output for matching.

    Indonesian plates follow ``[A-Z]{1,2} [0-9]{1,4} [A-Z]{0,3}``. Only the numeric
    middle segment gets digit-confusion correction, so letters stay letters.
    """
    cleaned = raw_plate(text)
    match = re.fullmatch(r"([A-Z]{1,2})([0-9A-Z]{1,4})([A-Z]{0,3})", cleaned)
    if match:
        prefix, middle, suffix = match.groups()
        # Middle is numeric on real plates; map common OCR confusions.
        if any(ch.isdigit() for ch in middle) or not suffix:
            middle = middle.translate(_DIGIT_CONFUSIONS)
        return f"{prefix}{middle}{suffix}"
    return cleaned


def format_plate(text: str | None) -> str:
    canonical = canonical_plate(text)
    match = re.fullmatch(r"([A-Z]{1,2})([0-9]{1,4})([A-Z]{0,3})", canonical)
    if match:
        return " ".join(part for part in match.groups() if part)
    return raw_plate(text)


def plate_hash(text: str | None) -> str:
    canonical = canonical_plate(text)
    return hmac.new(settings.plate_encryption_secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()


def mask_plate(text: str | None) -> str:
    formatted = format_plate(text)
    if len(formatted) <= 4:
        return "*" * len(formatted)
    return f"{formatted[:2]}****{formatted[-2:]}"


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            insert = current[j - 1] + 1
            delete = previous[j] + 1
            substitute = previous[j - 1] + (ca != cb)
            current.append(min(insert, delete, substitute))
        previous = current
    return previous[-1]
