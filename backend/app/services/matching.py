"""Vehicle → lost-vehicle matching with conservative thresholds."""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..models import LostVehicle
from ..security import canonical_plate, levenshtein, plate_hash


@dataclass
class MatchCandidate:
    vehicle: LostVehicle
    confidence: float
    reason: str


def find_matches(db: Session, plate_text: str, ocr_confidence: float = 0.8) -> list[MatchCandidate]:
    """Return candidate lost vehicles. Never auto-confirms a match."""
    canonical = canonical_plate(plate_text)
    if len(canonical) < 3:
        return []

    active = (
        db.query(LostVehicle)
        .filter(LostVehicle.report_status == "MISSING")
        .filter(or_(LostVehicle.verification_status == "VERIFIED", LostVehicle.verification_status == "PENDING"))
        .all()
    )

    matches: list[MatchCandidate] = []
    target_hash = plate_hash(canonical)
    for vehicle in active:
        if vehicle.plate_hash == target_hash:
            confidence = min(0.97, 0.78 + 0.2 * ocr_confidence)
            matches.append(
                MatchCandidate(
                    vehicle=vehicle,
                    confidence=round(confidence, 4),
                    reason="Nomor polisi cocok persis dengan laporan kehilangan aktif.",
                )
            )
            continue

        from ..security import decrypt_plate, format_plate

        known = canonical_plate(decrypt_plate(vehicle.plate_number_encrypted))
        if len(known) != len(canonical):
            continue
        distance = levenshtein(canonical, known)
        if distance == 1:
            confidence = round(min(0.64, 0.40 + 0.30 * ocr_confidence), 4)
            matches.append(
                MatchCandidate(
                    vehicle=vehicle,
                    confidence=confidence,
                    reason=(
                        f"Kemiripan tinggi: 1 karakter berbeda dari {format_plate(decrypt_plate(vehicle.plate_number_encrypted))}. "
                        "Wajib diverifikasi petugas; bukan bukti otomatis."
                    ),
                )
            )

    matches.sort(key=lambda candidate: candidate.confidence, reverse=True)
    return matches[:5]


def alert_status_for(match: MatchCandidate) -> str:
    # Every match starts as POTENTIAL_MATCH. Human review is mandatory.
    return "POTENTIAL_MATCH"
