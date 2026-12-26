from __future__ import annotations

import math
import random
import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta

LIGHT_TIMEOUT_MIN = {"room": 10, "corridor": 3}
EMPTY_LIGHT_ALERT_MIN = 10
EMPTY_HVAC_ALERT_MIN = 30
ECO_SETBACK_C = 3.0
OPEN_HOURS = (7, 22)


@dataclass
class Space:
    id: str
    name: str
    kind: str
    floor: int
    capacity: int
    area_m2: float
    light_mode: str = "auto"
    hvac_mode: str = "auto"
    setpoint: float = 21.0
    people: int = 0
    motion: bool = False
    last_motion: datetime | None = None
    light_on: bool = False
    temp: float = 19.0
    hvac_state: str = "idle"
    fault: str | None = None
    fault_until: datetime | None = None
    booked_until: datetime | None = None
    temps: deque = field(default_factory=lambda: deque(maxlen=20))

    @property
    def light_kw(self) -> float:
        return self.area_m2 * 8 / 1000 if self.light_on else 0.0

    @property
    def hvac_kw(self) -> float:
        return {"heating": 0.06, "cooling": 0.07}.get(self.hvac_state, 0.0) * self.area_m2

    def minutes_without_motion(self, now: datetime) -> float:
        if self.motion or self.last_motion is None:
            return 0.0 if self.motion else 9999.0
        return (now - self.last_motion).total_seconds() / 60


def default_spaces() -> list[Space]:
    return [
        Space("LH", "Lecture Hall", "room", 0, 120, 250, light_mode="auto", hvac_mode="eco"),
        Space("LIB", "Library", "room", 0, 60, 300, light_mode="manual", hvac_mode="auto"),
        Space("COR0", "Ground floor corridor", "corridor", 0, 0, 90, light_mode="auto", hvac_mode="off"),
        Space("LAB", "Computer Lab", "room", 1, 30, 120, light_mode="manual", hvac_mode="auto", setpoint=20.5),
        Space("OFF", "Office 101", "room", 1, 4, 25, light_mode="manual", hvac_mode="auto"),
        Space("MR", "Meeting Room", "room", 1, 10, 40, light_mode="auto", hvac_mode="eco"),
        Space("COR1", "First floor corridor", "corridor", 1, 0, 90, light_mode="auto", hvac_mode="off"),
    ]


class Building:
    def __init__(self, start: datetime | None = None, speed: float = 60.0, seed: int | None = None,
                 fault_rate: float = 0.02):
        self.rng = random.Random(seed)
        self.lock = threading.RLock()
        self.clock = start or datetime.now().replace(hour=7, minute=30, second=0, microsecond=0)
        self.speed = speed
        self.fault_rate = fault_rate
        self.spaces = {s.id: s for s in default_spaces()}
        for s in self.spaces.values():
            s.temp = 18.0 + self.rng.uniform(-0.5, 0.5)
            s.last_motion = self.clock
            s.temps.append((self.clock, s.temp))
        self.outdoor = 7.0
        self.last_real: datetime | None = None
        self.energy = {"light_kwh": 0.0, "hvac_kwh": 0.0, "wasted_light_kwh": 0.0}
        self.history: deque = deque(maxlen=4000)
        self.log: deque = deque(maxlen=300)
        self.paused = False
        self.anomaly_since: dict[str, datetime] = {}

    def update(self, now: datetime | None = None) -> None:
        with self.lock:
            now = now or datetime.now()
            if self.last_real is None:
                self.last_real = now
                self._step(1.0)
                return
            real_dt = max(0.0, min((now - self.last_real).total_seconds(), 60.0))
            self.last_real = now
            if self.paused or real_dt == 0:
                return
            sim_minutes = real_dt * self.speed / 60
            while sim_minutes > 1e-9:
                dt = min(1.0, sim_minutes)
                self._step(dt)
                sim_minutes -= dt

    def is_open(self, t: datetime | None = None) -> bool:
        t = t or self.clock
        return t.weekday() < 5 and OPEN_HOURS[0] <= t.hour < OPEN_HOURS[1]

    def _step(self, dt: float) -> None:
        rng = self.rng
        self.clock += timedelta(minutes=dt)
        t = self.clock
        h = t.hour + t.minute / 60
        self.outdoor += rng.gauss(0, 0.03 * math.sqrt(dt))
        self.outdoor = min(max(self.outdoor, -2.0), 14.0)
        outdoor = self.outdoor + 3 * math.sin(2 * math.pi * (h - 9) / 24)
        open_now = self.is_open(t)
        busy = math.exp(-((h - 12.5) / 3.5) ** 2) if open_now else 0.0

        for s in self.spaces.values():
            if s.kind == "room":
                self._people_in_room(s, t, dt, open_now, busy)
                s.motion = s.people > 0 and rng.random() > 0.03
            else:
                floor_people = sum(r.people for r in self.spaces.values() if r.floor == s.floor and r.kind == "room")
                p_pass = 1 - math.exp(-dt * (0.05 + floor_people / 40)) if open_now else 0.01 * dt
                s.people = rng.randint(1, 3) if rng.random() < p_pass else 0
                s.motion = s.people > 0
            if s.motion:
                s.last_motion = t
            self._lights(s, t)
            self._thermostat(s, t, dt, outdoor)
            self._faults(s, t, dt)

        hours = dt / 60
        for s in self.spaces.values():
            self.energy["light_kwh"] += s.light_kw * hours
            self.energy["hvac_kwh"] += s.hvac_kw * hours
            if s.light_on and s.people == 0 and s.minutes_without_motion(t) >= 5:
                self.energy["wasted_light_kwh"] += s.light_kw * hours
        row = {"time": t, "outdoor": round(outdoor, 1),
               "light_kw": round(sum(s.light_kw for s in self.spaces.values()), 2),
               "hvac_kw": round(sum(s.hvac_kw for s in self.spaces.values()), 2)}
        for s in self.spaces.values():
            row[f"temp:{s.name}"] = round(s.temp, 2)
            row[f"people:{s.name}"] = s.people
        self.history.append(row)

    def _people_in_room(self, s: Space, t: datetime, dt: float, open_now: bool, busy: float) -> None:
        rng = self.rng
        if s.booked_until and t >= s.booked_until:
            s.booked_until = None
            s.people = 0
            if s.light_mode == "manual" and s.light_on and rng.random() < 0.45:
                self.event(f"{s.name}: everyone left - the light was left ON", kind="sensor")
            elif s.light_mode == "manual" and s.light_on:
                s.light_on = False
        if s.booked_until is None and open_now and rng.random() < 1 - math.exp(-dt * busy / 45):
            length = rng.choice([30, 45, 60, 90])
            s.booked_until = t + timedelta(minutes=length)
            s.people = max(1, int(s.capacity * rng.uniform(0.3, 0.9)))
            self.event(f"{s.name}: {s.people} people arrived (session of {length} min)", kind="sensor")
        elif s.booked_until:
            s.people = max(1, min(s.capacity, s.people + rng.choice([-1, 0, 0, 0, 1])))
        elif not open_now and rng.random() < 0.0005 * dt:
            s.people, s.booked_until = 1, t + timedelta(minutes=10)

    def _lights(self, s: Space, t: datetime) -> None:
        if s.light_mode == "auto":
            if s.motion:
                if not s.light_on:
                    s.light_on = True
            elif s.light_on and s.minutes_without_motion(t) >= LIGHT_TIMEOUT_MIN[s.kind]:
                s.light_on = False
                if s.kind == "room":
                    self.event(f"{s.name}: no motion for {LIGHT_TIMEOUT_MIN[s.kind]} min - light switched OFF automatically", kind="auto")
        else:
            if s.people > 0 and not s.light_on and self.rng.random() < 0.9:
                s.light_on = True

    def effective_setpoint(self, s: Space, t: datetime | None = None) -> float:
        t = t or self.clock
        if s.hvac_mode == "eco" and s.minutes_without_motion(t) >= 15:
            return s.setpoint - ECO_SETBACK_C
        return s.setpoint

    def _thermostat(self, s: Space, t: datetime, dt: float, outdoor: float) -> None:
        if s.kind == "corridor":
            s.hvac_state = "off"
            s.temp += (17.0 + 0.2 * (outdoor - 7) - s.temp) * (1 - math.exp(-dt / 60))
            return
        target = self.effective_setpoint(s, t)
        eco_setback = target < s.setpoint
        if s.hvac_mode == "off":
            s.hvac_state = "off"
        elif s.hvac_mode == "heating":
            s.hvac_state = "heating"
        elif s.temp < target - 0.4:
            s.hvac_state = "heating"
        elif s.temp > s.setpoint + 1.5 and not eco_setback:
            s.hvac_state = "cooling"
        elif s.hvac_state == "heating" and s.temp >= target + 0.2:
            s.hvac_state = "idle"
        elif s.hvac_state == "cooling" and (s.temp <= s.setpoint + 0.3 or eco_setback):
            s.hvac_state = "idle"
        elif s.hvac_state == "off":
            s.hvac_state = "idle"
        if s.fault == "heater stuck on":
            s.hvac_state = "heating"
        heat = {"heating": 0.09, "cooling": -0.09}.get(s.hvac_state, 0.0)
        people_gain = 0.03 * s.people / max(s.capacity, 1)
        loss_tau = 40 if s.fault == "window open" else 240
        s.temp += dt * (heat + people_gain) + (outdoor - s.temp) * (1 - math.exp(-dt / loss_tau))
        s.temp += self.rng.gauss(0, 0.02 * math.sqrt(dt))
        s.temps.append((t, s.temp))

    def _faults(self, s: Space, t: datetime, dt: float) -> None:
        if s.fault and s.fault_until and t >= s.fault_until:
            self.event(f"{s.name}: {s.fault} - fixed", kind="fault")
            s.fault = s.fault_until = None
        if s.kind == "room" and s.fault is None and self.rng.random() < self.fault_rate * dt / 60:
            self.inject_fault(s.id)

    def anomalies(self) -> list[dict]:
        with self.lock:
            t = self.clock
            found = []
            for s in self.spaces.values():
                idle = s.minutes_without_motion(t)
                if s.light_on and idle >= EMPTY_LIGHT_ALERT_MIN:
                    found.append(dict(key=f"light:{s.id}", space=s.id, name=s.name, severity="medium",
                                      type="Light left on in an empty room",
                                      message=f"Nobody has moved here for {idle:.0f} min, the light is using {s.light_kw:.2f} kW",
                                      action="switch_off_light"))
                if s.hvac_state in ("heating", "cooling") and idle >= EMPTY_HVAC_ALERT_MIN and s.hvac_mode == "auto":
                    found.append(dict(key=f"hvac:{s.id}", space=s.id, name=s.name, severity="low",
                                      type="Heating an empty room",
                                      message=f"The room has been empty for {idle:.0f} min but the {s.hvac_state} is still on",
                                      action="set_eco"))
                if s.kind == "room" and s.hvac_mode != "off":
                    target = self.effective_setpoint(s, t)
                    if s.temp > target + 2.5:
                        found.append(dict(key=f"hot:{s.id}", space=s.id, name=s.name, severity="high",
                                          type="Room is too warm",
                                          message=f"It is {s.temp:.1f} °C, the target is {target:.1f} °C"
                                                  + (" - the heater may be stuck on" if s.hvac_state == "heating" else ""),
                                          action="hvac_off"))
                    elif s.temp < target - 2.5 and s.minutes_without_motion(t) < 60:
                        found.append(dict(key=f"cold:{s.id}", space=s.id, name=s.name, severity="medium",
                                          type="Room is too cold",
                                          message=f"It is {s.temp:.1f} °C, the target is {target:.1f} °C", action=None))
                    if s.hvac_state == "heating" and len(s.temps) >= 10:
                        drop = s.temps[-10][1] - s.temp
                        if drop > 0.4:
                            found.append(dict(key=f"window:{s.id}", space=s.id, name=s.name, severity="high",
                                              type="A window may be open",
                                              message=f"The temperature dropped {drop:.1f} °C in 10 min even though the heating is on",
                                              action=None))
                if s.kind == "corridor" and s.motion and not self.is_open(t):
                    found.append(dict(key=f"night:{s.id}", space=s.id, name=s.name, severity="medium",
                                      type="Movement after closing time",
                                      message="Someone is moving in the corridor while the building is closed", action=None))
            keys = {a["key"] for a in found}
            for a in found:
                a["since"] = self.anomaly_since.setdefault(a["key"], t)
            for k in list(self.anomaly_since):
                if k not in keys:
                    del self.anomaly_since[k]
            order = {"high": 0, "medium": 1, "low": 2}
            return sorted(found, key=lambda a: order[a["severity"]])

    def event(self, message: str, kind: str = "info", user: str | None = None) -> None:
        self.log.appendleft({"sim_time": self.clock, "real_time": datetime.now(), "kind": kind,
                             "user": user or "", "message": message})

    def set_light(self, space_id: str, on: bool, user: str = "admin") -> None:
        with self.lock:
            s = self.spaces[space_id]
            s.light_on = on
            # An administrator command is an explicit override until AUTO is selected again.
            s.light_mode = "manual"
            self.event(f"{s.name}: light switched {'ON' if on else 'OFF'}", kind="admin", user=user)

    def set_light_mode(self, space_id: str, mode: str, user: str = "admin") -> None:
        assert mode in ("auto", "manual")
        with self.lock:
            s = self.spaces[space_id]
            s.light_mode = mode
            self.event(f"{s.name}: lighting set to {mode.upper()}", kind="admin", user=user)

    def set_setpoint(self, space_id: str, value: float, user: str = "admin") -> None:
        with self.lock:
            s = self.spaces[space_id]
            s.setpoint = round(min(max(float(value), 16.0), 26.0), 1)
            self.event(f"{s.name}: temperature setpoint {s.setpoint:.1f} °C", kind="admin", user=user)

    def set_hvac_mode(self, space_id: str, mode: str, user: str = "admin") -> None:
        assert mode in ("auto", "eco", "off", "heating")
        with self.lock:
            s = self.spaces[space_id]
            s.hvac_mode = mode
            self.event(f"{s.name}: thermostat set to {mode.upper()}", kind="admin", user=user)

    def switch_off_empty_lights(self, user: str = "admin") -> int:
        with self.lock:
            n = 0
            for s in self.spaces.values():
                if s.light_on and s.minutes_without_motion(self.clock) >= 1:
                    s.light_on = False
                    n += 1
            self.event(f"Switched off lights in {n} empty space(s)", kind="admin", user=user)
            return n

    def all_lights_auto(self, user: str = "admin") -> None:
        with self.lock:
            for s in self.spaces.values():
                s.light_mode = "auto"
            self.event("All lighting set to AUTO (motion sensors)", kind="admin", user=user)

    def fix(self, anomaly: dict, user: str = "admin") -> str:
        action, sid = anomaly.get("action"), anomaly["space"]
        if action == "switch_off_light":
            self.set_light(sid, False, user)
            return "Light switched off"
        if action == "set_eco":
            self.set_hvac_mode(sid, "eco", user)
            return "Thermostat set to ECO"
        if action == "hvac_off":
            self.set_hvac_mode(sid, "off", user)
            return "Heating/cooling switched off"
        return "No automatic fix - inspect on site"

    def inject_fault(self, space_id: str | None = None, kind: str | None = None, minutes: float | None = None) -> str:
        with self.lock:
            rooms = [s for s in self.spaces.values() if s.kind == "room"]
            s = self.spaces[space_id] if space_id else self.rng.choice(rooms)
            s.fault = kind or self.rng.choice(["window open", "heater stuck on"])
            s.fault_until = self.clock + timedelta(minutes=minutes or self.rng.uniform(30, 60))
            self.event(f"{s.name}: {s.fault} (simulated fault)", kind="fault")
            return f"{s.name}: {s.fault}"

    def summary(self) -> dict:
        with self.lock:
            sp = list(self.spaces.values())
            return {
                "clock": self.clock, "open": self.is_open(), "outdoor": self.outdoor,
                "people": sum(s.people for s in sp if s.kind == "room"),
                "lights_on": sum(s.light_on for s in sp), "spaces": len(sp),
                "light_kw": sum(s.light_kw for s in sp), "hvac_kw": sum(s.hvac_kw for s in sp),
                **self.energy,
            }
