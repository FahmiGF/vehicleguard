"""Matching policy tests: conservative thresholds, no auto-confirmation."""
from __future__ import annotations

from app.models import LostVehicle
from app.security import format_plate, plate_hash
from app.services.matching import alert_status_for, find_matches


def test_exact_hash_match_is_high_but_never_certain(db_session):
    matches = find_matches(db_session, "L 1234 ABC", 0.9)
    assert matches
    best = matches[0]
    assert best.vehicle.report_id == "RPT-TEST-0001"
    assert 0.78 <= best.confidence <= 0.97
    assert alert_status_for(best) == "POTENTIAL_MATCH"


def test_one_character_difference_is_capped_at_064(db_session):
    matches = find_matches(db_session, "L 1234 ABD", 0.99)
    best = matches[0]
    assert best.vehicle.report_id == "RPT-TEST-0001"
    assert best.confidence <= 0.64
    assert "1 karakter" in best.reason


def test_unrelated_plate_does_not_match(db_session):
    matches = find_matches(db_session, "Z 9999 ZZZ", 0.99)
    assert matches == []


def test_found_vehicle_is_excluded_from_matching(db_session):
    # RPT-TEST-0003 is FOUND, so it must not raise an alert.
    matches = find_matches(db_session, "S 9012 DEF", 0.99)
    assert all(match.vehicle.report_id != "RPT-TEST-0003" for match in matches)


def test_hash_matching_ignores_separators_and_case(db_session):
    matches = find_matches(db_session, "l-1234-abc", 0.8)
    assert matches and matches[0].vehicle.report_id == "RPT-TEST-0001"
