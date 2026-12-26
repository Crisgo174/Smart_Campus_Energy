from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import energy_ai
from edge_gateway import EdgeGateway


def test_training_data_has_expected_features_and_target():
    data = energy_ai.make_training_data(samples=200)
    assert set(energy_ai.FEATURES).issubset(data.columns)
    assert "demand_kw" in data.columns
    assert (data["demand_kw"] > 0).all()


def test_demand_model_returns_finite_error_and_forecast():
    model, error = energy_ai.train_demand_model()
    assert error >= 0
    current = {"time": pd.Timestamp("2026-12-07 12:00"), "occupancy": 0.5,
               "outdoor_c": 8.0, "lights_on": 3, "hvac_active": 2,
               "floor_area_m2": 915.0}
    forecast = energy_ai.build_forecast(model, current)
    assert len(forecast) == 4
    assert forecast["predicted_kw"].notna().all()
    assert (forecast["predicted_kw"] >= 0).all()


def test_edge_gateway_stores_aggregate_and_deletes_it(tmp_path):
    gateway = EdgeGateway(tmp_path / "edge.db")
    gateway.ingest({"recorded_at": "2026-12-07T12:00:00", "occupancy_count": 12,
                    "temperature_mean": 21.5, "lighting_kw": 2.0, "hvac_kw": 4.0,
                    "total_kw": 6.0})
    records = gateway.recent()
    assert gateway.count() == 1
    assert records[0]["occupancy_count"] == 12
    assert "student_name" not in records[0]
    gateway.delete_all()
    assert gateway.count() == 0


def test_recommendations_are_advisory_and_prioritise_empty_lighting():
    snapshot = {"empty_lit_spaces": 2, "empty_heated_spaces": 1, "current_kw": 5.0}
    forecast = pd.DataFrame({"predicted_kw": [5.1, 5.2, 5.3, 5.4]})
    items = energy_ai.make_recommendations(snapshot, forecast)
    assert items[0]["priority"] == "High"
    assert "empty" in items[0]["detail"].lower()


def test_model_diagnostics_compare_baselines_and_rank_features():
    result = energy_ai.evaluate_demand_model()
    assert {"Random Forest", "Linear regression", "Mean baseline"} == set(result["metrics"])
    assert result["metrics"]["Random Forest"]["MAE"] >= 0
    assert result["feature_importance"]["Feature"].iloc[0] in energy_ai.FEATURES


def test_demand_anomaly_requires_history_and_flags_spike():
    assert not energy_ai.detect_demand_anomaly(20, [20, 20, 20])["anomaly"]
    result = energy_ai.detect_demand_anomaly(40, [10, 10.1, 9.9, 10.2, 9.8, 10.0])
    assert result["anomaly"]
