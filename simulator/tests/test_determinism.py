"""Same scenario + seed => identical event sequence (CLAUDE.md 4.1, 10)."""

from typing import Any

from simulator.config import SCENARIO_DIR, Settings
from simulator.engine import Engine
from simulator.scenario import load_scenario
from simulator.sinks import InMemorySink


def _run(seed: int | None = None, minutes: int = 60) -> tuple[list[Any], list[Any]]:
    ambulance_sink, adt_sink = InMemorySink(), InMemorySink()
    engine = Engine(Settings(), ambulance_sink, adt_sink)
    scenario = load_scenario("baseline", SCENARIO_DIR)
    if seed is not None:
        scenario = scenario.model_copy(update={"seed": seed})
    engine.load_scenario(scenario)
    engine.run_for(minutes * 60)

    def dump(sink: InMemorySink) -> list[Any]:
        return [(e.key, e.headers, e.event.model_dump(mode="json")) for e in sink.envelopes]

    return dump(ambulance_sink), dump(adt_sink)


def test_same_seed_same_events() -> None:
    """Build two engines with fresh InMemorySinks, load baseline, step 60 sim minutes each.
    Compare the full event sequences (UUIDs too, since they come from the seeded RNG)."""
    first, second = _run(), _run()
    assert first[1]  # some ADT happened, so the comparison means something
    assert first == second


def test_different_seed_different_events() -> None:
    """Sanity check: seed 43 produces a different ADT sequence."""
    assert _run()[1] != _run(seed=43)[1]
