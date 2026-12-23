"""Security primitive tests: normalization, encryption, hashing, JWT."""
from __future__ import annotations

from app.security import (
    canonical_plate,
    create_access_token,
    decode_access_token,
    decrypt_plate,
    encrypt_plate,
    format_plate,
    hash_password,
    levenshtein,
    mask_plate,
    plate_hash,
    verify_password,
)


def test_canonical_plate_normalizes_case_and_separators():
    assert canonical_plate("l 1234 abc") == "L1234ABC"
    assert canonical_plate("L-1234-ABC") == "L1234ABC"
    assert format_plate("l1234abc") == "L 1234 ABC"


def test_canonical_plate_corrects_digit_confusions_in_numeric_segment():
    # O/0 and I/1 confusions inside the numeric group.
    assert canonical_plate("L 123O ABC") == "L1230ABC"
    # Letters in the prefix/suffix are preserved.
    assert canonical_plate("L 1234 ABO") == "L1234ABO"


def test_plate_encryption_roundtrip_and_hash_is_deterministic():
    plate = "B 7788 KLP"
    token = encrypt_plate(format_plate(plate))
    assert token != plate
    assert decrypt_plate(token) == format_plate(plate)
    assert plate_hash(plate) == plate_hash(format_plate(plate))
    assert plate_hash(plate) != plate_hash("B 7788 KLQ")


def test_mask_plate_hides_most_characters():
    masked = mask_plate("L 1234 ABC")
    assert masked.startswith("L ")
    assert masked.endswith("BC")
    assert "1234" not in masked


def test_password_hashing_verifies_and_rejects():
    stored = hash_password("Secret#123")
    assert verify_password("Secret#123", stored)
    assert not verify_password("Secret#124", stored)
    assert not verify_password("Secret#123", "invalid-format")


def test_jwt_roundtrip_and_tamper_rejection():
    token = create_access_token("user-123", "officer")
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["role"] == "officer"

    header, body, signature = token.split(".")
    tampered = ".".join([header, body, signature[:-2] + "aa"])
    assert decode_access_token(tampered) is None


def test_levenshtein_distance():
    assert levenshtein("L1234ABC", "L1234ABC") == 0
    assert levenshtein("L1234ABC", "L1234ABD") == 1
    assert levenshtein("", "ABC") == 3
