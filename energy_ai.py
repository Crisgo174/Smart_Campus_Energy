"""Machine-learning utilities for campus electricity-demand estimation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split

FEATURES = ["hour", "weekday", "occupancy", "outdoor_c", "lights_on", "hvac_active", "floor_area_m2"]


def make_training_data(seed: int = 41, samples: int = 3500) -> pd.DataFrame:
    """Create labelled demonstration data with realistic daily demand patterns."""
    rng = np.random.default_rng(seed)
    hour = rng.uniform(0, 24, samples)
    weekday = rng.integers(0, 7, samples)
    open_factor = ((weekday < 5) & (hour >= 7) & (hour < 22)).astype(float)
    daily_peak = np.exp(-((hour - 13) / 4.2) ** 2)
    occupancy = np.clip(open_factor * (0.08 + 0.82 * daily_peak) + rng.normal(0, 0.09, samples), 0, 1)
    outdoor = np.clip(8 + 6 * np.sin(2 * np.pi * (hour - 8) / 24) + rng.normal(0, 3, samples), -2, 25)
    rooms = 7
    lights_on = np.clip(np.rint(rooms * (0.15 + 0.78 * occupancy + rng.normal(0, 0.12, samples))), 0, rooms)
    hvac_active = np.clip(np.rint(5 * (0.25 + 0.55 * occupancy + 0.025 * np.maximum(18 - outdoor, 0)
                                    + rng.normal(0, 0.12, samples))), 0, 5)
    area = np.full(samples, 915.0) + rng.normal(0, 15, samples)
    lighting_kw = lights_on * (area / rooms) * 0.008
    hvac_kw = hvac_active * (area / rooms) * 0.055
    base_kw = 1.8 + occupancy * 2.2
    demand = np.maximum(0.2, base_kw + lighting_kw + hvac_kw + rng.normal(0, 0.45, samples))
    return pd.DataFrame({"hour": hour, "weekday": weekday, "occupancy": occupancy,
                         "outdoor_c": outdoor, "lights_on": lights_on,
                         "hvac_active": hvac_active, "floor_area_m2": area,
                         "demand_kw": demand})


def train_demand_model(seed: int = 41) -> tuple[RandomForestRegressor, float]:
    """Train and evaluate a model on generated demonstration data."""
    data = make_training_data(seed=seed)
    x_train, x_test, y_train, y_test = train_test_split(
        data[FEATURES], data["demand_kw"], test_size=0.2, random_state=seed
    )
    model = RandomForestRegressor(n_estimators=180, max_depth=12, min_samples_leaf=3,
                                  random_state=seed, n_jobs=-1)
    model.fit(x_train, y_train)
    error = float(mean_absolute_error(y_test, model.predict(x_test)))
    return model, error


def build_forecast(model: RandomForestRegressor, current: dict, periods: int = 4) -> pd.DataFrame:
    """Estimate the next hour in 15-minute intervals using the current campus state."""
    now = pd.Timestamp(current["time"])
    hour = now.hour + now.minute / 60
    weekday = now.weekday()
    occupancy_now = float(current["occupancy"])
    outdoor = float(current["outdoor_c"])
    lights = float(current["lights_on"])
    hvac = float(current["hvac_active"])
    area = float(current["floor_area_m2"])
    rows = []
    for step in range(1, periods + 1):
        future_hour = (hour + step * 0.25) % 24
        is_open = weekday < 5 and 7 <= future_hour < 22
        expected_occupancy = occupancy_now if is_open else min(occupancy_now, 0.08)
        expected_lights = lights if is_open else min(lights, 1)
        expected_hvac = hvac if is_open else min(hvac, 1)
        rows.append({"hour": future_hour, "weekday": weekday, "occupancy": expected_occupancy,
                     "outdoor_c": outdoor, "lights_on": expected_lights,
                     "hvac_active": expected_hvac, "floor_area_m2": area})
    features = pd.DataFrame(rows, columns=FEATURES)
    predictions = model.predict(features)
    return pd.DataFrame({"time": [now + pd.Timedelta(minutes=15 * i) for i in range(1, periods + 1)],
                         "predicted_kw": np.maximum(predictions, 0)})


def make_recommendations(snapshot: dict, forecast: pd.DataFrame) -> list[dict]:
    recommendations = []
    if snapshot["empty_lit_spaces"]:
        recommendations.append({"priority": "High", "title": "Review lighting in empty spaces",
                                 "detail": f"{snapshot['empty_lit_spaces']} empty space(s) have lights on. Switch them off where safe.",
                                 "saving": "Avoids unnecessary lighting demand"})
    if snapshot["empty_heated_spaces"]:
        recommendations.append({"priority": "Medium", "title": "Review heating in unoccupied rooms",
                                 "detail": f"{snapshot['empty_heated_spaces']} empty room(s) are actively heating or cooling.",
                                 "saving": "Consider ECO mode after checking room bookings"})
    if not forecast.empty and forecast["predicted_kw"].max() > snapshot["current_kw"] * 1.15:
        recommendations.append({"priority": "Medium", "title": "Prepare for a demand increase",
                                 "detail": "The model forecasts a rise in campus electricity demand over the next hour.",
                                 "saving": "Review schedules and defer flexible loads if operationally appropriate"})
    if not recommendations:
        recommendations.append({"priority": "Low", "title": "No immediate action suggested",
                                 "detail": "Current simulated conditions do not indicate an obvious avoidable load.",
                                 "saving": "Continue monitoring; recommendations are advisory"})
    return recommendations


def evaluate_demand_model(seed: int = 41) -> dict:
    """Compare Random Forest with simple baselines on the same held-out data.

    This is a synthetic-data experiment, not evidence of operational accuracy.
    """
    from sklearn.dummy import DummyRegressor
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import mean_squared_error, r2_score

    data = make_training_data(seed=seed)
    x_train, x_test, y_train, y_test = train_test_split(
        data[FEATURES], data["demand_kw"], test_size=0.2, random_state=seed
    )
    models = {
        "Random Forest": RandomForestRegressor(n_estimators=180, max_depth=12,
            min_samples_leaf=3, random_state=seed, n_jobs=-1),
        "Linear regression": LinearRegression(),
        "Mean baseline": DummyRegressor(strategy="mean"),
    }
    metrics = {}
    fitted = {}
    for name, candidate in models.items():
        candidate.fit(x_train, y_train)
        pred = candidate.predict(x_test)
        metrics[name] = {"MAE": float(mean_absolute_error(y_test, pred)),
                         "RMSE": float(np.sqrt(mean_squared_error(y_test, pred))),
                         "R2": float(r2_score(y_test, pred))}
        fitted[name] = candidate
    forest = fitted["Random Forest"]
    importance = pd.DataFrame({"Feature": FEATURES,
                               "Importance": forest.feature_importances_}).sort_values(
                                   "Importance", ascending=False).reset_index(drop=True)
    return {"metrics": metrics, "feature_importance": importance,
            "model": forest, "test_rows": len(y_test),
            "evaluation_note": "Random hold-out from generated data; validate chronologically on real meter data before deployment."}


def detect_demand_anomaly(current_kw: float, recent_kw: list[float], z_limit: float = 2.8) -> dict:
    """Transparent robust anomaly check against a recent rolling baseline."""
    values = np.asarray([float(v) for v in recent_kw if np.isfinite(float(v))], dtype=float)
    if len(values) < 5:
        return {"anomaly": False, "baseline_kw": None, "deviation": None,
                "message": "Collect at least five recent readings before anomaly assessment."}
    median = float(np.median(values))
    mad = float(np.median(np.abs(values - median)))
    scale = max(1.4826 * mad, float(np.std(values)) * 0.25, 0.05)
    score = (float(current_kw) - median) / scale
    flagged = abs(score) >= z_limit
    return {"anomaly": flagged, "baseline_kw": median, "deviation": score,
            "message": (f"Demand is {score:+.1f} robust deviations from the recent median."
                        if flagged else "Demand is within the recent baseline range.")}
