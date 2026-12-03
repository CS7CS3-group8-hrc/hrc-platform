"""Training job, meant to run on a schedule (a CronJob on Kubernetes, a one-shot container locally).

Reads the hourly ED arrivals from TimescaleDB, fits StatsForecast (AutoETS with a daily season) per hospital
and stores the next 24 hours in forecast_baseline, which the forecasting service reads.

The history is SYNTHETIC for the skeleton: if the table is empty it is filled with 60 days of made-up
arrivals. Replace this with real historical data later."""
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import psycopg
from statsforecast import StatsForecast
from statsforecast.models import AutoETS

import config
from service import BASE_PER_HOUR

SCHEMA = """
CREATE SCHEMA IF NOT EXISTS ai;          -- our own schema inside central-db
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE TABLE IF NOT EXISTS ed_arrivals (
    hospital TEXT        NOT NULL,
    ts       TIMESTAMPTZ NOT NULL,
    arrivals INT         NOT NULL,
    PRIMARY KEY (hospital, ts)
);
SELECT create_hypertable('ed_arrivals', 'ts', if_not_exists => TRUE);
CREATE TABLE IF NOT EXISTS forecast_baseline (
    hospital   TEXT             NOT NULL,
    hour_ahead INT              NOT NULL,
    expected   DOUBLE PRECISION NOT NULL,
    trained_at TIMESTAMPTZ      NOT NULL,
    PRIMARY KEY (hospital, hour_ahead)
);
"""


def wait_for_db(tries=30):
    """central-db may still be starting: it is in another compose file, so compose cannot wait for it."""
    for _ in range(tries):
        try:
            psycopg.connect(config.AI_DB_URL, connect_timeout=3).close()
            return
        except psycopg.OperationalError:
            time.sleep(2)
    raise RuntimeError("central-db not reachable")


def seed(db, days=60):
    """Made-up history: base rate per hospital, busier in the afternoon, with random noise."""
    rng = np.random.default_rng(42)
    hours = pd.date_range(end=pd.Timestamp.now(tz="UTC").floor("h"), periods=days * 24, freq="h")
    daily = 1 + 0.4 * np.sin((hours.hour - 8) / 24 * 2 * np.pi)
    with db.cursor() as cur:
        for hospital, rate in BASE_PER_HOUR.items():
            counts = rng.poisson(rate * daily)
            cur.executemany("INSERT INTO ed_arrivals VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                            [(hospital, t.to_pydatetime(), int(c)) for t, c in zip(hours, counts)])
    print(f"seeded {days} days of synthetic arrivals for {len(BASE_PER_HOUR)} hospitals", flush=True)


def main():
    wait_for_db()
    with psycopg.connect(config.AI_DB_URL, autocommit=True) as db:
        db.execute(SCHEMA)
        if db.execute("SELECT count(*) FROM ed_arrivals").fetchone()[0] == 0:
            seed(db)
        rows = db.execute("SELECT hospital, ts, arrivals FROM ed_arrivals "
                          "WHERE ts > now() - interval '60 days' ORDER BY hospital, ts").fetchall()
        df = pd.DataFrame(rows, columns=["unique_id", "ds", "y"])
        df["ds"] = pd.to_datetime(df["ds"], utc=True).dt.tz_localize(None)

        forecast = StatsForecast(models=[AutoETS(season_length=24)], freq="h").forecast(df=df, h=24)
        forecast = forecast.reset_index(drop="unique_id" in forecast.columns)
        forecast["hour_ahead"] = forecast.groupby("unique_id").cumcount() + 1

        now = datetime.now(timezone.utc)
        with db.transaction(), db.cursor() as cur:
            cur.execute("DELETE FROM forecast_baseline")
            cur.executemany("INSERT INTO forecast_baseline VALUES (%s, %s, %s, %s)",
                            [(r.unique_id, int(r.hour_ahead), max(0.0, float(r.AutoETS)), now)
                             for r in forecast.itertuples()])
        print(f"trained AutoETS on {len(df)} rows, stored 24h baselines for {df.unique_id.nunique()} hospitals", flush=True)


if __name__ == "__main__":
    main()
