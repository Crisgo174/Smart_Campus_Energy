import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from building import Building

MONDAY = datetime(2026, 11, 30, 7, 30)
REAL = datetime(2026, 1, 1)


def run(b: Building, sim_minutes: int) -> None:
    t = b.last_real or REAL
    for _ in range(sim_minutes):
        t += timedelta(seconds=1)
        b.update(t)


def fresh(seed=1) -> Building:
    b = Building(start=MONDAY, speed=60, seed=seed, fault_rate=0.0)
    b.update(REAL)
    return b


def test_auto_light_follows_motion_and_switches_off_after_timeout():
    b = fresh()
    cor = b.spaces["COR0"]
    cor.light_mode = "auto"
    cor.motion, cor.last_motion = True, b.clock
    b._lights(cor, b.clock)
    assert cor.light_on
    cor.motion = False
    b._lights(cor, b.clock + timedelta(minutes=4))
    assert not cor.light_on


def test_light_on_in_empty_room_is_detected_and_fixed_by_admin():
    b = fresh()
    lib = b.spaces["LIB"]
    lib.light_mode, lib.light_on, lib.people, lib.motion = "manual", True, 0, False
    lib.last_motion = b.clock - timedelta(minutes=15)
    lib.booked_until = None
    found = [a for a in b.anomalies() if a["key"] == "light:LIB"]
    assert found and found[0]["action"] == "switch_off_light"
    assert b.fix(found[0]) == "Light switched off"
    assert not lib.light_on
    assert not [a for a in b.anomalies() if a["key"] == "light:LIB"]
    assert b.log[0]["kind"] == "admin" and "OFF" in b.log[0]["message"]


def test_switch_off_all_empty_lights():
    b = fresh()
    for s in b.spaces.values():
        s.light_on, s.motion = True, False
        s.last_motion = b.clock - timedelta(minutes=20)
    assert b.switch_off_empty_lights() == len(b.spaces)
    assert not any(s.light_on for s in b.spaces.values())


def test_admin_switching_off_auto_light_with_motion_moves_to_manual():
    b = fresh()
    lh = b.spaces["LH"]
    lh.light_mode, lh.motion, lh.light_on = "auto", True, True
    b.set_light("LH", False)
    assert lh.light_mode == "manual" and not lh.light_on


def test_thermostat_heats_room_to_setpoint():
    b = fresh(seed=2)
    run(b, 180)
    lab = b.spaces["LAB"]
    assert abs(lab.temp - lab.setpoint) < 1.5


def test_eco_mode_lowers_setpoint_when_empty_and_never_cools():
    b = fresh()
    mr = b.spaces["MR"]
    mr.hvac_mode, mr.motion = "eco", False
    mr.last_motion = b.clock - timedelta(minutes=30)
    assert b.effective_setpoint(mr) == mr.setpoint - 3
    mr.temp = 22.0
    b._thermostat(mr, b.clock, 1.0, outdoor=7.0)
    assert mr.hvac_state != "cooling"


def test_setpoint_is_clamped_and_logged():
    b = fresh()
    b.set_setpoint("OFF", 40)
    assert b.spaces["OFF"].setpoint == 26.0
    assert "setpoint" in b.log[0]["message"]


def test_open_window_is_detected_from_temperature_drop():
    b = fresh(seed=3)
    run(b, 120)
    b.inject_fault("LIB", "window open", minutes=120)
    b.spaces["LIB"].setpoint = 24.0
    run(b, 20)
    keys = {a["key"] for a in b.anomalies()}
    assert "window:LIB" in keys or "cold:LIB" in keys


def test_people_arrive_and_leave_during_a_day():
    b = fresh(seed=4)
    seen = []
    for _ in range(12):
        run(b, 60)
        seen.append(b.summary()["people"])
    assert max(seen) > 20 and min(seen) < max(seen)


def test_energy_accumulates():
    b = fresh()
    run(b, 120)
    e = b.summary()
    assert e["hvac_kwh"] > 0 and e["light_kwh"] >= 0


def test_admin_light_commands_set_manual_override():
    b = Building(seed=11)
    room = b.spaces["LH"]
    room.light_mode = "auto"
    b.set_light("LH", True)
    assert room.light_on and room.light_mode == "manual"
    b.set_light("LH", False)
    assert not room.light_on and room.light_mode == "manual"


def test_admin_can_force_heating_and_switch_it_off():
    b = Building(seed=12)
    room = b.spaces["LAB"]
    b.set_hvac_mode("LAB", "heating")
    b._thermostat(room, b.clock, 1.0, b.outdoor)
    assert room.hvac_mode == "heating"
    assert room.hvac_state == "heating"
    b.set_hvac_mode("LAB", "off")
    b._thermostat(room, b.clock, 1.0, b.outdoor)
    assert room.hvac_state == "off"
