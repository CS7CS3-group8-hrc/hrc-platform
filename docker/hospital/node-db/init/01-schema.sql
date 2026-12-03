CREATE EXTENSION IF NOT EXISTS timescaledb;

-- Thin slice: one row per ping, written by whichever agent handled it
CREATE TABLE IF NOT EXISTS ping_log (
                                        id             BIGSERIAL PRIMARY KEY,
                                        message        TEXT        NOT NULL,
                                        agent          TEXT        NOT NULL,
                                        hospital_id    TEXT        NOT NULL,
                                        correlation_id TEXT        NOT NULL UNIQUE,
                                        created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
    );

-- Proves TimescaleDB works: a small hypertable for capacity history (used properly later)
CREATE TABLE IF NOT EXISTS capacity_report (
                                               ts          TIMESTAMPTZ NOT NULL,
                                               hospital_id TEXT        NOT NULL,
                                               icu_free    INT,
                                               ed_free     INT
);
SELECT create_hypertable('capacity_report', 'ts', if_not_exists => TRUE);