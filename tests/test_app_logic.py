import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import analytics
import data_loader
import replay

DATA = Path(__file__).resolve().parents[1] / "data.csv"


def test_sample_dataset_loads():
    steps, humidity, cols = data_loader.load(DATA)
    assert cols == {"time": "timestamp", "sensor": "room", "temperature": "temperature_c", "humidity": "humidity_pct"}
    assert steps.shape == (2016, 3) and humidity is not None


def test_simple_csv_without_time_or_sensor():
    df = pd.DataFrame({"Temp": [20.0, 21.0, 22.0]})
    steps = data_loader.to_steps(data_loader.normalise(df))
    assert list(steps.columns) == ["Sensor 1"] and len(steps) == 3


def test_replay_streams_new_values_and_loops():
    steps = pd.DataFrame({"A": [1.0, 2.0, 3.0]}, index=pd.RangeIndex(3))
    state = replay.new_state()
    values = [replay.advance(state, steps, noise=0)[0]["temperature"] for _ in range(5)]
    assert values == [1.0, 2.0, 3.0, 1.0, 2.0]
    assert len(state["history"]) == 5


def test_noise_makes_values_change():
    steps = pd.DataFrame({"A": [20.0]})
    state = replay.new_state()
    vals = {replay.advance(state, steps, noise=0.05, rng=np.random.default_rng(i))[0]["temperature"] for i in range(10)}
    assert len(vals) > 1


def test_threshold_and_jump_alerts():
    latest = pd.DataFrame({"sensor": ["A", "B", "C"], "temperature": [26.0, 15.0, 21.0]})
    levels = [a["level"] for a in analytics.threshold_alerts(latest, 18, 24)]
    assert levels == ["high", "low"]
    hist = pd.DataFrame({"sensor": ["A", "A"], "temperature": [20.0, 23.5]})
    assert analytics.jump_alerts(hist, 2.0)[0]["level"] == "jump"


def test_anomaly_detection_flags_spike():
    temps = [21.0 + 0.1 * np.sin(i) for i in range(60)] + [28.0]
    hist = pd.DataFrame({"sensor": "A", "temperature": temps})
    flagged = analytics.flag_anomalies(hist, z_limit=3)
    assert flagged["anomaly"].iloc[-1] and not flagged["anomaly"].iloc[:-1].any()


def test_forecast_follows_trend():
    fc = analytics.forecast([20 + 0.1 * i for i in range(40)], steps=5)
    assert len(fc["mean"]) == 5 and fc["mean"][-1] > 23.9
    assert (fc["lower"] <= fc["mean"]).all() and (fc["mean"] <= fc["upper"]).all()
