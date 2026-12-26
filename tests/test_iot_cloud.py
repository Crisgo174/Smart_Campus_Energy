import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cloud_sync
import iot_ingest


def test_iot_payload_validation_normalises_and_rejects_bad_values():
    row = iot_ingest.validate_reading({"device_id": "meter-01", "temperature_c": 21.5, "power_kw": 2.3})
    assert row["device_id"] == "meter-01" and row["power_kw"] == 2.3
    with pytest.raises(ValueError):
        iot_ingest.validate_reading({"device_id": "meter-01", "temperature_c": 500, "power_kw": 2})


def test_cloud_forward_requires_https_and_configuration(monkeypatch):
    monkeypatch.setenv("CLOUD_INGEST_URL", "http://example.com/ingest")
    monkeypatch.setenv("CLOUD_API_TOKEN", "token")
    with pytest.raises(ValueError):
        cloud_sync.cloud_config()
    monkeypatch.delenv("CLOUD_INGEST_URL")
    monkeypatch.delenv("CLOUD_API_TOKEN")
    assert cloud_sync.cloud_config() is None


def test_supabase_config_requires_https_and_credentials(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://campus-demo.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    assert cloud_sync.supabase_config() == ("https://campus-demo.supabase.co", "public-test-key")
    monkeypatch.setenv("SUPABASE_URL", "http://campus-demo.supabase.co")
    with pytest.raises(ValueError):
        cloud_sync.supabase_config()


def test_supabase_forward_sends_only_allowlisted_aggregate(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://campus-demo.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    monkeypatch.delenv("CLOUD_INGEST_URL", raising=False)
    monkeypatch.delenv("CLOUD_API_TOKEN", raising=False)

    class Response:
        status_code = 201
        def raise_for_status(self):
            return None

    captured = {}
    def fake_post(url, **kwargs):
        captured.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(cloud_sync.requests, "post", fake_post)
    result = cloud_sync.forward_snapshot({
        "recorded_at": "2026-12-23T20:00:00",
        "building": "Campus demonstration",
        "occupancy_count": 12,
        "temperature_mean": 21.5,
        "lighting_kw": 1.2,
        "hvac_kw": 2.3,
        "total_kw": 3.5,
        "student_names": ["must not be sent"],
        "room_ids": ["R101"],
    })
    assert result["provider"] == "supabase"
    assert captured["url"] == "https://campus-demo.supabase.co/rest/v1/campus_telemetry"
    assert captured["headers"]["apikey"] == "public-test-key"
    assert "student_names" not in captured["json"]
    assert "room_ids" not in captured["json"]
    assert captured["json"]["occupancy_count"] == 12


def test_supabase_rejects_invalid_aggregate(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://campus-demo.supabase.co")
    monkeypatch.setenv("SUPABASE_ANON_KEY", "public-test-key")
    with pytest.raises(ValueError):
        cloud_sync.forward_snapshot({
            "recorded_at": "2026-12-23T20:00:00",
            "occupancy_count": -1,
            "lighting_kw": 1,
            "hvac_kw": 1,
            "total_kw": 2,
        })
