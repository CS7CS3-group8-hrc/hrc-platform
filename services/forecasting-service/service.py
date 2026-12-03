"""Forecasting: expected ED patients = StatsForecast baseline (written by train.py) x scenario multipliers.
Without a trained baseline it falls back to a fixed base rate per hospital."""
import json

import psycopg

import config

# Fallback when there is no trained baseline. All numbers are placeholders for the skeleton.
BASE_PER_HOUR = {"mater": 8, "beaumont": 8, "st-james": 7, "tallaght": 8, "st-vincents": 7, "connolly": 7}

SCENARIOS = {
    "snow": 1.4,          # road accidents, slips and falls
    "heatwave": 1.15,     # heat stroke, dehydration
    "storm": 1.2,         # injuries from debris
    "flu_season": 1.1,    # breathing problems
    "poor_air": 1.08,     # asthma flare-ups
    "bank_holiday": 1.3,  # alcohol-related injuries
    "road_closure": 1.15, # patients diverted to this hospital
    "concert": 1.5,       # crowd crush, intoxication
}


def baseline(hospital, hours):
    """Expected patients over the next `hours` from the last training run, or None if there isn't one."""
    if not config.AI_DB_URL:
        return None
    try:
        with psycopg.connect(config.AI_DB_URL, connect_timeout=2) as db:
            total, count = db.execute("SELECT sum(expected), count(*) FROM forecast_baseline "
                                      "WHERE hospital = %s AND hour_ahead <= %s", (hospital, hours)).fetchone()
    except psycopg.Error:                     # no database or not trained yet
        return None
    return total if count == hours else None  # the baseline covers 24 hours ahead


def predict(hospital, hours, scenarios):
    base = baseline(hospital, hours)
    model = "statsforecast" if base is not None else "base rate"
    if base is None:
        base = BASE_PER_HOUR.get(hospital, 7) * hours
    for s in scenarios:
        base *= SCENARIOS.get(s, 1.0)
    return round(base, 1), model


class Service:
    HELLO_TOPICS = []

    def __init__(self, bus):
        self.bus = bus

    def forecast(self, text):
        """text is JSON like {"hospital": "mater", "hours": 4, "scenarios": ["snow"]}"""
        body = json.loads(text)
        hospital = body.get("hospital", "mater")
        hours = body.get("hours", 4)
        scenarios = body.get("scenarios", [])
        expected, model = predict(hospital, hours, scenarios)
        return {"hospital": hospital, "hours": hours, "scenarios": scenarios,
                "expected_patients": expected, "model": model}

    def answer(self, text):
        if text.strip().startswith("{"):
            return json.dumps(self.forecast(text))
        return f"hit {config.AGENT}"

    def http(self, path, text):
        if path == "/forecast":
            return 200, self.forecast("{}" if text == "hello" else text)
        return 200, {"service": config.AGENT, "received": text, "reply": f"hit {config.AGENT}"}
