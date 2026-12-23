-- VehicleGuard AI — PostgreSQL 16 schema
-- Mirrors the SQLAlchemy models in backend/app/models.py.
-- All plate identities are stored encrypted (Fernet) plus an HMAC hash used
-- for exact matching. Plaintext plates are never persisted.

BEGIN;

CREATE TABLE IF NOT EXISTS users (
    id              VARCHAR(36) PRIMARY KEY,
    name            VARCHAR(120) NOT NULL,
    email           VARCHAR(190) NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    role            VARCHAR(24) NOT NULL DEFAULT 'viewer'
                    CHECK (role IN ('admin', 'officer', 'viewer')),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);

CREATE TABLE IF NOT EXISTS lost_vehicles (
    id                      VARCHAR(36) PRIMARY KEY,
    report_id               VARCHAR(32) NOT NULL UNIQUE,
    plate_number_encrypted  TEXT NOT NULL,
    plate_hash              VARCHAR(64) NOT NULL,
    vehicle_type            VARCHAR(32) NOT NULL,
    brand                   VARCHAR(64) DEFAULT '',
    model                   VARCHAR(64) DEFAULT '',
    color                   VARCHAR(48) DEFAULT '',
    year                    INTEGER,
    missing_date            TIMESTAMPTZ NOT NULL DEFAULT now(),
    missing_area            VARCHAR(160) DEFAULT '',
    image_path              VARCHAR(255),
    report_status           VARCHAR(24) NOT NULL DEFAULT 'MISSING'
                            CHECK (report_status IN ('MISSING', 'FOUND', 'CLOSED')),
    verification_status     VARCHAR(24) NOT NULL DEFAULT 'PENDING'
                            CHECK (verification_status IN ('PENDING', 'VERIFIED', 'REJECTED')),
    created_by              VARCHAR(36) REFERENCES users (id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_lost_vehicles_report_id ON lost_vehicles (report_id);
CREATE INDEX IF NOT EXISTS ix_lost_vehicles_plate_hash ON lost_vehicles (plate_hash);
CREATE INDEX IF NOT EXISTS ix_lost_vehicles_report_status ON lost_vehicles (report_status);

CREATE TABLE IF NOT EXISTS authorized_cameras (
    id                  VARCHAR(36) PRIMARY KEY,
    camera_code         VARCHAR(24) NOT NULL UNIQUE,
    camera_name         VARCHAR(120) NOT NULL,
    location_label      VARCHAR(160) DEFAULT '',
    owner_id            VARCHAR(36) REFERENCES users (id) ON DELETE SET NULL,
    permission_status   VARCHAR(24) NOT NULL DEFAULT 'APPROVED'
                        CHECK (permission_status IN ('APPROVED', 'PENDING', 'REVOKED')),
    active_status       BOOLEAN NOT NULL DEFAULT TRUE,
    lat                 DOUBLE PRECISION,
    lon                 DOUBLE PRECISION,
    retention_days      INTEGER NOT NULL DEFAULT 30,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_authorized_cameras_code ON authorized_cameras (camera_code);

CREATE TABLE IF NOT EXISTS detection_events (
    id                      VARCHAR(36) PRIMARY KEY,
    camera_id               VARCHAR(36) REFERENCES authorized_cameras (id) ON DELETE SET NULL,
    event_timestamp         TIMESTAMPTZ NOT NULL DEFAULT now(),
    vehicle_type            VARCHAR(32) NOT NULL DEFAULT 'unknown',
    plate_number_encrypted  TEXT,
    plate_hash              VARCHAR(64),
    ocr_confidence          DOUBLE PRECISION NOT NULL DEFAULT 0,
    plate_confidence        DOUBLE PRECISION NOT NULL DEFAULT 0,
    ocr_engine              VARCHAR(32) NOT NULL DEFAULT 'none',
    evidence_path           VARCHAR(255),
    plate_crop_path         VARCHAR(255),
    processing_status       VARCHAR(24) NOT NULL DEFAULT 'PROCESSED',
    is_simulated            BOOLEAN NOT NULL DEFAULT FALSE,
    notes                   TEXT DEFAULT '',
    created_by              VARCHAR(36) REFERENCES users (id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_detection_events_plate_hash ON detection_events (plate_hash);
CREATE INDEX IF NOT EXISTS ix_detection_events_status ON detection_events (processing_status);
CREATE INDEX IF NOT EXISTS ix_detection_events_camera ON detection_events (camera_id);

CREATE TABLE IF NOT EXISTS alerts (
    id                  VARCHAR(36) PRIMARY KEY,
    event_id            VARCHAR(36) NOT NULL REFERENCES detection_events (id) ON DELETE CASCADE,
    vehicle_id          VARCHAR(36) NOT NULL REFERENCES lost_vehicles (id) ON DELETE CASCADE,
    alert_status        VARCHAR(24) NOT NULL DEFAULT 'POTENTIAL_MATCH'
                        CHECK (alert_status IN ('POTENTIAL_MATCH', 'UNDER_REVIEW', 'CONFIRMED', 'REJECTED', 'ESCALATED')),
    match_confidence    DOUBLE PRECISION NOT NULL DEFAULT 0,
    match_reason        TEXT DEFAULT '',
    reviewed_by         VARCHAR(36) REFERENCES users (id) ON DELETE SET NULL,
    reviewed_at         TIMESTAMPTZ,
    notes               TEXT DEFAULT '',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_alerts_status ON alerts (alert_status);
CREATE INDEX IF NOT EXISTS ix_alerts_vehicle ON alerts (vehicle_id);
CREATE INDEX IF NOT EXISTS ix_alerts_event ON alerts (event_id);

CREATE TABLE IF NOT EXISTS audit_logs (
    id          VARCHAR(36) PRIMARY KEY,
    user_id     VARCHAR(36) REFERENCES users (id) ON DELETE SET NULL,
    action      VARCHAR(64) NOT NULL,
    entity      VARCHAR(48) DEFAULT '',
    entity_id   VARCHAR(36),
    detail      TEXT DEFAULT '',
    ip_address  VARCHAR(64),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs (action);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs (created_at DESC);

COMMIT;
