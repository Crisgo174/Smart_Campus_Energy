import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import simulator

MONDAY_8AM = datetime(2026, 11, 30, 8, 0)


def run(state, n, speed=60, start=MONDAY_8AM, fault_rate=0.0):
    t = state["last_real"] or start
    out = []
    for _ in range(n):
        t += timedelta(seconds=2)
        out.append(simulator.advance(state, now=t, speed=speed, fault_rate=fault_rate))
    return out


def test_values_keep_changing_and_never_loop():
    state = simulator.new_state(MONDAY_8AM, seed=1)
    ticks = run(state, 300)
    for room in simulator.ROOMS:
        values = [r["temperature"] for tick in ticks for r in tick if r["sensor"] == room]
        changed = sum(a != b for a, b in zip(values, values[1:]))
        assert changed > 0.9 * (len(values) - 1)
        first_50 = values[:50]
        assert all(values[i:i + 50] != first_50 for i in range(1, len(values) - 50))


def test_one_reading_per_room_and_clock_advances():
    state = simulator.new_state(MONDAY_8AM, seed=2)
    readings = simulator.advance(state, now=MONDAY_8AM, speed=60)
    assert [r["sensor"] for r in readings] == list(simulator.ROOMS)
    assert state["clock"] > MONDAY_8AM


def test_heating_warms_rooms_during_the_day():
    state = simulator.new_state(MONDAY_8AM, seed=3)
    ticks = run(state, 60, speed=300)
    lab_noon = [r["temperature"] for r in ticks[25] if r["sensor"] == "Computer Lab"][0]
    assert 20 < lab_noon < 26


def test_night_setback_is_cooler():
    night = simulator.new_state(datetime(2026, 11, 30, 23, 0), seed=4)
    run(night, 30, speed=300, start=datetime(2026, 11, 30, 23, 0))
    assert night["rooms"]["Library"]["temp"] < 19


def test_injected_fault_changes_temperature():
    state = simulator.new_state(MONDAY_8AM, seed=5)
    run(state, 30, speed=300)
    before = state["rooms"]["Library"]["temp"]
    simulator.inject_fault(state, "Library", "window open", minutes=60)
    ticks = run(state, 5, speed=300)
    after = state["rooms"]["Library"]["temp"]
    assert after < before - 2
    assert ticks[-1][0]["fault"] == "window open"


def test_schedule_helpers():
    assert simulator.heating_on(MONDAY_8AM)
    assert not simulator.heating_on(datetime(2026, 12, 5, 10, 0))
    assert simulator.occupancy(datetime(2026, 11, 30, 13, 0)) > 0.9
    assert simulator.occupancy(datetime(2026, 11, 30, 3, 0)) == 0
