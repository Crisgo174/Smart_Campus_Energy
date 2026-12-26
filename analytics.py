import numpy as np
import pandas as pd


def threshold_alerts(latest: pd.DataFrame, low: float, high: float) -> list[dict]:
    alerts = []
    for _, r in latest.iterrows():
        if r["temperature"] > high:
            alerts.append({"sensor": r["sensor"], "level": "high", "message": f"{r['sensor']}: {r['temperature']:.1f} °C is above {high:.1f} °C"})
        elif r["temperature"] < low:
            alerts.append({"sensor": r["sensor"], "level": "low", "message": f"{r['sensor']}: {r['temperature']:.1f} °C is below {low:.1f} °C"})
    return alerts


def flag_anomalies(history: pd.DataFrame, window: int = 50, z_limit: float = 3.0) -> pd.DataFrame:
    if history.empty:
        return history.assign(z=pd.Series(dtype=float), anomaly=pd.Series(dtype=bool))
    out = []
    for _, g in history.groupby("sensor", sort=False):
        g = g.copy()
        past = g["temperature"].shift(1)
        mean = past.rolling(window, min_periods=10).mean()
        std = past.rolling(window, min_periods=10).std().clip(lower=0.1)
        g["z"] = (g["temperature"] - mean) / std
        g["anomaly"] = g["z"].abs() > z_limit
        out.append(g)
    return pd.concat(out).sort_index()


def jump_alerts(history: pd.DataFrame, max_change: float) -> list[dict]:
    alerts = []
    for sensor, g in history.groupby("sensor", sort=False):
        if len(g) >= 2:
            change = g["temperature"].iloc[-1] - g["temperature"].iloc[-2]
            if abs(change) > max_change:
                alerts.append({"sensor": sensor, "level": "jump",
                               "message": f"{sensor}: changed {change:+.1f} °C in one reading"})
    return alerts


def forecast(values, steps: int = 10, alpha: float = 0.5, beta: float = 0.2) -> dict:
    y = np.asarray(values, dtype=float)
    if len(y) < 5:
        return {"mean": np.array([]), "lower": np.array([]), "upper": np.array([])}
    level, trend = y[0], y[1] - y[0]
    errors = []
    for value in y[1:]:
        predicted = level + trend
        errors.append(value - predicted)
        new_level = alpha * value + (1 - alpha) * predicted
        trend = beta * (new_level - level) + (1 - beta) * trend
        level = new_level
    sigma = float(np.std(errors[-50:])) if errors else 0.0
    h = np.arange(1, steps + 1)
    mean = level + h * trend
    band = 1.96 * sigma * np.sqrt(h)
    return {"mean": mean, "lower": mean - band, "upper": mean + band}


def summary(history: pd.DataFrame) -> pd.DataFrame:
    if history.empty:
        return pd.DataFrame()
    s = history.groupby("sensor")["temperature"].agg(["count", "min", "mean", "max", "std"]).round(2)
    s.index.name = "Room"
    return s.rename(columns={"count": "Readings", "min": "Min °C", "mean": "Avg °C", "max": "Max °C", "std": "Std dev"})
