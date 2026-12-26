from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd

MAX_HISTORY = 3000


def new_state(start: int = 0) -> dict:
    return {"pos": start, "history": [], "ticks": 0}


def advance(state: dict, steps: pd.DataFrame, rows_per_tick: int = 1, noise: float = 0.05,
            now: datetime | None = None, humidity: pd.DataFrame | None = None,
            rng: np.random.Generator | None = None) -> list[dict]:
    rng = rng or np.random.default_rng()
    now = now or datetime.now()
    row_idx = state["pos"] % len(steps)
    row = steps.iloc[row_idx]
    hum_row = humidity.iloc[row_idx] if humidity is not None else None
    readings = []
    for sensor, value in row.items():
        reading = {
            "time": now,
            "sensor": str(sensor),
            "temperature": round(float(value) + float(rng.normal(0, noise)), 2) if noise > 0 else round(float(value), 2),
            "source_time": steps.index[row_idx],
            "source_row": int(row_idx),
        }
        if hum_row is not None and sensor in hum_row.index:
            reading["humidity"] = round(float(hum_row[sensor]), 1)
        readings.append(reading)
    state["history"].extend(readings)
    if len(state["history"]) > MAX_HISTORY:
        del state["history"][: len(state["history"]) - MAX_HISTORY]
    state["pos"] = (state["pos"] + rows_per_tick) % len(steps)
    state["ticks"] += 1
    return readings


def history_frame(state: dict) -> pd.DataFrame:
    return pd.DataFrame(state["history"])
