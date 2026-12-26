from __future__ import annotations

import pandas as pd

TIME_HINTS = ("time", "date")
SENSOR_HINTS = ("room", "sensor", "location", "zone", "device", "building", "name", "id")


def _find_column(columns, hints):
    for col in columns:
        if any(h in col.lower() for h in hints):
            return col
    return None


def detect_columns(df: pd.DataFrame) -> dict:
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    text = [c for c in df.columns if c not in numeric]
    time_col = _find_column(df.columns, TIME_HINTS)
    temp_col = _find_column(numeric, ("temp",)) or (numeric[0] if numeric else None)
    sensor_col = _find_column([c for c in text if c != time_col], SENSOR_HINTS)
    humidity_col = _find_column([c for c in numeric if c != temp_col], ("hum",))
    if temp_col is None:
        raise ValueError("No numeric temperature column found in the file.")
    return {"time": time_col, "sensor": sensor_col, "temperature": temp_col, "humidity": humidity_col}


def normalise(df: pd.DataFrame, columns: dict | None = None) -> pd.DataFrame:
    cols = columns or detect_columns(df)
    out = pd.DataFrame()
    if cols["time"]:
        out["timestamp"] = pd.to_datetime(df[cols["time"]], errors="coerce")
    else:
        out["timestamp"] = pd.RangeIndex(len(df))
    out["sensor"] = df[cols["sensor"]].astype(str) if cols["sensor"] else "Sensor 1"
    out["temperature"] = pd.to_numeric(df[cols["temperature"]], errors="coerce")
    if cols.get("humidity"):
        out["humidity"] = pd.to_numeric(df[cols["humidity"]], errors="coerce")
    out = out.dropna(subset=["timestamp", "temperature"])
    if out.empty:
        raise ValueError("The file has no usable temperature values.")
    return out


def to_steps(tidy: pd.DataFrame, value: str = "temperature") -> pd.DataFrame:
    table = tidy.pivot_table(index="timestamp", columns="sensor", values=value, aggfunc="mean")
    return table.sort_index().ffill().bfill()


def load(source) -> tuple[pd.DataFrame, pd.DataFrame | None, dict]:
    raw = pd.read_csv(source)
    cols = detect_columns(raw)
    tidy = normalise(raw, cols)
    humidity = to_steps(tidy, "humidity") if "humidity" in tidy else None
    return to_steps(tidy), humidity, cols
