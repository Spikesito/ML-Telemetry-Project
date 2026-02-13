-- ============================================
-- Neon PostgreSQL – Motorcycle Telemetry
-- ============================================

-- 1. Table principale : données de télémétrie
CREATE TABLE IF NOT EXISTS telemetry (
    id            SERIAL PRIMARY KEY,
    batch_id      UUID            NOT NULL,
    avg_speed     DOUBLE PRECISION,
    max_speed     DOUBLE PRECISION,
    avg_throttle  DOUBLE PRECISION,
    brake_events  INTEGER,
    lean_angle_avg DOUBLE PRECISION,
    lean_angle_max DOUBLE PRECISION,
    gear_changes  INTEGER,
    track_temperature DOUBLE PRECISION,
    rider_level   VARCHAR(20),
    lap_time_seconds DOUBLE PRECISION NOT NULL,
    created_at    TIMESTAMPTZ     NOT NULL DEFAULT now()
);

-- 2. Index sur batch_id pour filtrer rapidement par génération
CREATE INDEX IF NOT EXISTS idx_telemetry_batch ON telemetry (batch_id);

-- 3. Index sur created_at pour récupérer les données les plus récentes
CREATE INDEX IF NOT EXISTS idx_telemetry_created ON telemetry (created_at DESC);