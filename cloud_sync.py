"""Optional Supabase forwarding for privacy-minimised campus telemetry.

Configure SUPABASE_URL and SUPABASE_ANON_KEY in the environment or
Streamlit secrets. The client uses Supabase REST (PostgREST) over HTTPS.
A table-level INSERT policy must be created using the SQL in supabase_schema.sql.
No cloud request is made unless the user explicitly approves forwarding.
"""
from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlparse

import requests


def _setting(name: str) -> str:
    value = ""
    try:
        import streamlit as st
        value = str(st.secrets.get(name, "") or "")
    except Exception:
        pass
    return value or os.getenv(name, "")


def supabase_config() -> tuple[str, str] | None:
    """Return validated Supabase project URL and public anon/publishable key."""
    url = _setting("SUPABASE_URL").strip().rstrip("/")
    key = (_setting("SUPABASE_ANON_KEY") or _setting("SUPABASE_PUBLISHABLE_KEY")).strip()
    if not url or not key:
        return None
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("SUPABASE_URL must be a valid HTTPS project URL.")
    if parsed.path not in ("", "/"):
        raise ValueError("SUPABASE_URL must be the project root URL, not a REST endpoint.")
    return url, key


def cloud_config() -> tuple[str, str] | None:
    """Backward-compatible legacy custom HTTPS ingestion configuration."""
    url = _setting("CLOUD_INGEST_URL").strip()
    token = _setting("CLOUD_API_TOKEN").strip()
    if not url or not token:
        return None
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("Cloud ingestion endpoint must be a valid HTTPS URL.")
    return url, token


def cloud_enabled() -> bool:
    """True when either the Supabase adapter or legacy HTTPS adapter is configured."""
    return supabase_config() is not None or cloud_config() is not None


def _approved_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Strict allowlist: never forward room identifiers, names or raw sensor payloads."""
    occupancy = int(snapshot.get("occupancy_count", 0))
    lighting = float(snapshot.get("lighting_kw", 0))
    hvac = float(snapshot.get("hvac_kw", 0))
    total = float(snapshot.get("total_kw", 0))
    if occupancy < 0 or min(lighting, hvac, total) < 0:
        raise ValueError("Telemetry counts and energy values cannot be negative.")
    temperature = snapshot.get("temperature_mean")
    if temperature is not None:
        temperature = float(temperature)
        if not -50 <= temperature <= 80:
            raise ValueError("temperature_mean is outside the accepted range.")
    recorded_at = str(snapshot.get("recorded_at", "")).strip()
    if not recorded_at:
        raise ValueError("recorded_at is required.")
    return {
        "recorded_at": recorded_at,
        "building": str(snapshot.get("building", "Campus demonstration"))[:120],
        "occupancy_count": occupancy,
        "temperature_mean": temperature,
        "lighting_kw": lighting,
        "hvac_kw": hvac,
        "total_kw": total,
        "schema_version": 1,
    }


def forward_snapshot(snapshot: dict[str, Any], timeout: float = 8.0) -> dict[str, Any]:
    """Forward an explicitly approved aggregate to Supabase, or legacy HTTPS endpoint."""
    approved = _approved_snapshot(snapshot)
    config = supabase_config()
    if config is not None:
        project_url, key = config
        response = requests.post(
            f"{project_url}/rest/v1/campus_telemetry",
            json=approved,
            headers={
                "apikey": key,
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Prefer": "return=minimal",
            },
            timeout=timeout,
        )
        response.raise_for_status()
        return {"sent": True, "status_code": response.status_code, "provider": "supabase"}
    legacy = cloud_config()
    if legacy is None:
        return {"sent": False, "reason": "Cloud forwarding is not configured."}
    url, token = legacy
    response = requests.post(
        url, json=approved,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        timeout=timeout,
    )
    response.raise_for_status()
    return {"sent": True, "status_code": response.status_code, "provider": "https_endpoint"}
