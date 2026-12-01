import json

import config

# Very simple model: expected ED patients per hour = base rate x scenario multipliers.
# All numbers are placeholders for the skeleton.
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


def predict(hospital, hours, scenarios):
    rate = BASE_PER_HOUR.get(hospital, 7)
    for s in scenarios:
        rate *= SCENARIOS.get(s, 1.0)
    return round(rate * hours, 1)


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
        return {"hospital": hospital, "hours": hours, "scenarios": scenarios,
                "expected_patients": predict(hospital, hours, scenarios)}

    def answer(self, text):
        if text.strip().startswith("{"):
            return json.dumps(self.forecast(text))
        return f"hit {config.AGENT}"

    def http(self, path, text):
        if path == "/forecast":
            return 200, self.forecast("{}" if text == "hello" else text)
        return 200, {"service": config.AGENT, "received": text, "reply": f"hit {config.AGENT}"}
