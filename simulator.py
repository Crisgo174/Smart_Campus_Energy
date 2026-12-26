from __future__ import annotations

import math
from datetime import datetime, timedelta

import numpy as np

ROOMS = {
    "Library": (21.0, 17.5, 1.0, 45),
    "Computer Lab": (22.0, 18.0, 1.6, 40),
    "Lecture Hall": (20.5, 16.5, 2.0, 48),
    "Seminar Room": (21.0, 17.0, 1.2, 44),
    "Study Lounge": (21.5, 17.5, 0.8, 46),
}

FAULTS = {
    "window open": -6.0,
    "AC failure": +5.0,
    "heating stuck on": +4.0,
}

MAX_HISTORY = 3000


def new_state(start: datetime | None = None, seed: int | None = None) -> dict:
    rng = np.random.default_rng(seed)
    start = start or datetime.now().replace(hour=8, minute=0, second=0, microsecond=0)
    rooms = {}
    for name, (comfort, setback, _, hum) in ROOMS.items():
        rooms[name] = {
            "temp": setback + rng.uniform(1.5, 3.0),
            "humidity": hum + rng.normal(0, 1),
            "fault": None,
        }
    return {
        "mode": "sim",
        "clock": start,
        "rooms": rooms,
        "outdoor": 8.0 + rng.normal(0, 1),
        "history": [],
        "ticks": 0,
        "last_real": None,
        "rng": rng,
        "events": [],
    }


def heating_on(t: datetime) -> bool:
    return t.weekday() < 5 and 7 <= t.hour < 19


def occupancy(t: datetime) -> float:
    if t.weekday() >= 5 or not 8 <= t.hour < 20:
        return 0.0
    h = t.hour + t.minute / 60
    return math.exp(-((h - 13) / 3) ** 2)


def inject_fault(
    state: dict,
    room: str | None = None,
    kind: str | None = None,
    minutes: float = 30,
) -> str:
    rng = state["rng"]
    room = room or str(rng.choice(list(state["rooms"])))
    kind = kind or str(rng.choice(list(FAULTS)))
    state["rooms"][room]["fault"] = {
        "kind": kind,
        "until": state["clock"] + timedelta(minutes=minutes),
    }
    msg = f"{state['clock']:%a %H:%M} - {kind} in {room}"
    state["events"].append(msg)
    return msg


def advance(
    state: dict,
    now: datetime | None = None,
    speed: float = 60.0,
    fault_rate: float = 0.04,
) -> list[dict]:
    rng = state["rng"]
    now = now or datetime.now()
    real_dt = (
        2.0
        if state["last_real"] is None
        else min(max((now - state["last_real"]).total_seconds(), 0.5), 30.0)
    )
    state["last_real"] = now
    sim_minutes = real_dt * speed / 60
    state["clock"] += timedelta(minutes=sim_minutes)
    t = state["clock"]

    h = t.hour + t.minute / 60
    daily = 3.0 * math.sin(2 * math.pi * (h - 9) / 24)
    state["outdoor"] += rng.normal(0, 0.05 * math.sqrt(sim_minutes))
    state["outdoor"] = min(max(state["outdoor"], 0.0), 16.0)
    outdoor = state["outdoor"] + daily

    occ = occupancy(t)
    readings = []
    for name, room in state["rooms"].items():
        comfort, setback, people_gain, base_hum = ROOMS[name]
        target = comfort if heating_on(t) else setback
        target += people_gain * occ
        target += 0.08 * (outdoor - 10)

        fault = room["fault"]
        if fault and t >= fault["until"]:
            room["fault"] = fault = None
        if fault is None and rng.random() < fault_rate * sim_minutes / 60:
            inject_fault(state, name, minutes=float(rng.uniform(15, 45)))
            fault = room["fault"]
        if fault:
            target += FAULTS[fault["kind"]]

        k = 1 - math.exp(-sim_minutes / 30)
        room["temp"] += (target - room["temp"]) * k + rng.normal(0, 0.03 * math.sqrt(sim_minutes))
        room["humidity"] += (base_hum + 8 * occ - room["humidity"]) * k + rng.normal(0, 0.3)
        room["humidity"] = min(max(room["humidity"], 20), 80)

        readings.append({
            "time": now,
            "sensor": name,
            "temperature": round(room["temp"] + rng.normal(0, 0.05), 2),
            "humidity": round(room["humidity"], 1),
            "source_time": t,
            "fault": fault["kind"] if fault else "",
        })

    state["history"].extend(readings)
    if len(state["history"]) > MAX_HISTORY:
        del state["history"][: len(state["history"]) - MAX_HISTORY]
    state["ticks"] += 1
    return readings