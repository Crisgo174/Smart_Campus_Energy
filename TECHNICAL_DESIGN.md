# Technical design and development record

## Problem definition

Universities operate buildings with different occupancy schedules and heating, cooling and lighting requirements. Limited visibility can lead to equipment running in empty spaces, avoidable consumption and delayed fault detection. This prototype demonstrates how IoT-style telemetry, AI analytics and edge/cloud patterns can support facilities teams.

## Design objectives

- Simulate room-level environmental, occupancy and equipment telemetry.
- Present campus-wide and room-level status in an accessible operational dashboard.
- Identify temperature and energy-demand anomalies.
- Forecast short-term demand and compare an ML model with simple baselines.
- Explain model inputs and feature importance.
- Store minimised aggregates locally and optionally forward approved data to a cloud HTTPS endpoint.
- Provide an optional MQTT adapter for future real-device integration.
- Keep consequential equipment actions under human control.

## Architecture and data flow

```text
Simulated building sensors OR external MQTT devices
                     |
             schema validation
                     |
        +------------+-------------+
        |                          |
        v                          v
   Local edge layer            AI analytics
   SQLite aggregate store      demand forecast
   local buffering             anomaly checks
        |                          |
        +------------+-------------+
                     |
             Streamlit UI
   campus dashboard / building controls
   temperature analytics / energy intelligence
                     |
       consented aggregate forwarding
                     |
             HTTPS cloud API
         (optional external service)
```

### Main modules

- `building.py`: simulated occupancy, motion, temperature, lighting, HVAC, faults and energy counters.
- `building_service.py`: shared simulation instance for multipage Streamlit.
- `views/campus_dashboard.py`: campus KPIs, demand trends, room status, operational alerts and simulated sustainability counters.
- `views/smart_building.py`: building controls, alerts and event history.
- `simulator.py`, `replay.py`, `data_loader.py`: simulated/replayed environmental readings and CSV ingestion.
- `analytics.py`: comfort alerts, rolling Z-score anomaly flags, jump alerts, statistics and Holt trend smoothing.
- `energy_ai.py`: synthetic demand dataset, Random Forest regression, baseline comparison, feature importance, short-horizon forecast and robust median/MAD demand anomaly check.
- `iot_ingest.py`: payload validation and optional TLS MQTT subscriber factory. It is not started automatically.
- `edge_gateway.py`: local SQLite aggregate storage, retention and deletion.
- `cloud_sync.py`: optional HTTPS bearer-token forwarding with a strict aggregate-field allowlist.

## AI design and critical evaluation

The Random Forest estimates demand using hour, weekday, occupancy ratio, outdoor temperature, lights switched on, active HVAC units and floor area. The demonstration dataset encodes assumed relationships between these features and demand, with added random noise.

The application compares Random Forest, linear regression and a mean predictor on the same random held-out split, reporting MAE, RMSE and R². Feature importance provides a model-level indication of which inputs influenced the fitted forest. A separate robust median/MAD check flags current demand that deviates from a recent rolling baseline.

**Limitations:** training and test records are generated from the same assumptions. This does not prove accuracy, fairness or transferability to real campus buildings. Random splitting does not model future-time generalisation. Feature importance is not causal explanation. The median/MAD detector may miss gradual drift or seasonal anomalies. For a production evaluation, use chronological splits, meter-calibrated labels, persistence and seasonal-naive baselines, multiple buildings and seasons, uncertainty estimates, drift monitoring and independent validation.

## IoT and device lifecycle

The default building is simulated. `iot_ingest.validate_reading` validates device identity presence, numeric bounds and timestamps. The optional MQTT factory uses TLS certificate validation, QoS 1 subscription and discards malformed messages. It requires an externally configured broker and optional Paho dependency. Production onboarding needs unique device certificates/credentials, topic ACLs, key rotation, revocation, firmware update policy, network segmentation and monitored heartbeats. A device being simulated/online in the UI is not evidence of a real network connection.

## Edge and cloud decision

Local SQLite provides a simple edge persistence demonstration and permits the prototype to operate without network connectivity or cloud credentials. The optional cloud adapter forwards only approved aggregate fields to an HTTPS URL using a bearer token. The project does not include a cloud account, cloud database, ingestion API, identity provider or durable multi-user backend. Those components must be provisioned and secured by the deployment owner. Cloud endpoint validation and successful HTTP response do not replace server-side authentication, authorisation, schema validation, rate limiting or audit controls.

## Security, ethics and privacy

- Occupancy can reveal patterns about individuals even when aggregated; collect the minimum resolution needed and avoid person-level trails.
- A checkbox in this prototype is only a demonstration acknowledgement. It does not establish GDPR consent or another lawful basis.
- Before deployment define purpose, lawful basis, transparency, retention, data-subject rights, controller/processor roles and data ownership contractually.
- Use named accounts, least privilege, MFA where available, secret management, TLS, encryption at rest, backups and audit logging.
- Limit cloud tokens and MQTT credentials to narrow scopes; rotate and revoke them.
- Undertake a DPIA when processing is likely to create high risks and consult the institutional DPO.
- Recommendations remain advisory. Facilities staff retain approval and manual override for comfort, safety and operational decisions.
- Do not repurpose occupancy telemetry for attendance, discipline or employee performance monitoring.

## Reliability, scalability and usability

The current simulator is a single-process demonstration with seven spaces. A production architecture should externalise building/device configuration, separate ingestion from UI workloads, use a message broker/queue, store time-series data in a managed service, and provide health checks, monitoring, backup/restore and offline buffering. Test duplicate/out-of-order messages, missing readings, sensor drift, clock skew, network outages, broker restarts and database recovery. Conduct keyboard, screen-reader, contrast and user-acceptance testing with facilities staff and students.

## Testing

Run `python -m pytest -q`. Tests cover building/simulator logic, CSV replay, temperature analytics, demand model output, baseline diagnostics, anomaly checks, SQLite persistence, IoT payload validation and cloud configuration validation. Automated tests do not replace integration, security, accessibility, real-device or user-acceptance testing.

## Deployment plan

1. Run locally with simulated sensors and SQLite.
2. Pilot an edge gateway and a limited number of non-personal energy/environment sensors.
3. Provision an institution-approved cloud API/database with TLS, access controls, encryption, backup and monitoring.
4. Add role-based users, multi-building configuration and message-queue-based ingestion.
5. Validate models against actual meter data and measure savings against a documented baseline before making impact claims.
