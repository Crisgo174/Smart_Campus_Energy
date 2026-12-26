# Smart Sustainable Campus Energy Management System

A Streamlit prototype for sustainable campus operations. It combines simulated building IoT telemetry, machine-learning energy-demand analysis, local edge storage and an optional HTTPS cloud-forwarding adapter.

> **Honest prototype boundary:** the default installation uses simulated sensors and generated training data. The MQTT adapter and cloud forwarder are optional integration points; they do not connect until separately configured. No energy saving, carbon reduction or real meter accuracy is claimed from simulation results.

## Run locally

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
# Set a unique admin password in your shell or Streamlit secrets
# Windows PowerShell: $env:ADMIN_PASSWORD = "use-a-long-random-secret"
# macOS/Linux: export ADMIN_PASSWORD="use-a-long-random-secret"
python -m streamlit run app.py
```

Open http://localhost:8501. Administrator controls remain disabled if no password is configured. The same `ADMIN_PASSWORD` is used for dashboard and building controls. In Streamlit Community Cloud, add `ADMIN_PASSWORD = "your-long-unique-password"` under App settings → Secrets. Do not commit a real password to GitHub.

## Application pages

- **Campus dashboard:** live campus demand, occupancy, environmental indicators, room/device status, operational alerts and simulation-derived sustainability counters. The dashboard refreshes automatically every 2 seconds and provides administrator-only lighting and HVAC overrides.
- **Building controls:** room-level simulation, administrator-controlled lighting/HVAC actions (including a manual heating override), event history and CSV export.
- **Temperature analytics:** simulated/replayed temperature and humidity, anomaly flags, short-horizon trends and CSV upload.
- **Energy intelligence:** Random Forest demand forecast, baseline model comparison, feature importance, demand anomaly checks, advisory recommendations, local edge storage and optional cloud forwarding.

## Emerging technology implementation

### IoT

`building.py` simulates occupancy, motion, temperature, lighting, HVAC and faults. `iot_ingest.py` validates JSON telemetry and provides an optional Paho MQTT subscriber factory. MQTT is not active by default. For real deployments use unique device credentials, broker ACLs, TLS certificates, topic-level authorisation, schema validation and device revocation.

Expected MQTT JSON fields include `device_id`, `temperature_c` and `power_kw`; optional fields include `building`, `room`, `timestamp`, `humidity_pct`, `occupancy_count`, `lighting_lux` and `equipment_status`. The adapter discards malformed messages.

### AI

`energy_ai.py` trains a Random Forest regressor on generated demonstration samples. The energy-intelligence page compares it with linear regression and a mean baseline using MAE, RMSE and R², and displays feature importance. A robust median/MAD rule flags unusual current demand relative to recent simulated readings. These are demonstration experiments only: synthetic train/test data do not establish generalisation to a real campus.

For credible deployment evaluation, use timestamped meter readings, chronological train/validation/test splits, seasonal-naive and persistence baselines, multiple buildings/seasons, uncertainty intervals, drift checks and documented model retraining. Confirm all predictions against actual kW meter data.

### Edge and cloud

`edge_gateway.py` stores minimised aggregate telemetry in local SQLite. `cloud_sync.py` can POST an approved aggregate to an HTTPS endpoint when both `CLOUD_INGEST_URL` and `CLOUD_API_TOKEN` are configured. The request uses bearer authentication and a strict field allowlist. The receiving cloud API, database, authorisation, retention, monitoring, backup and recovery must be supplied by the deployment owner. The cloud adapter is not a managed cloud database.

### User experience and responsible automation

The campus dashboard provides a high-level view while detailed pages support facility operations and analytics. Recommendations remain advisory; human review and manual override are retained for actions affecting comfort, safety or building operation.

## Configuration

Copy `.env.example` as a reference; do not commit real credentials. Use environment variables or Streamlit secrets. Never commit tokens, passwords, private certificates or populated local databases.

Optional cloud settings:

- `CLOUD_INGEST_URL`: valid HTTPS endpoint.
- `CLOUD_API_TOKEN`: scoped bearer token accepted by that endpoint.

Optional MQTT settings:

- `MQTT_HOST`, `MQTT_PORT` (normally 8883), `MQTT_TOPIC`, `MQTT_USERNAME`, `MQTT_PASSWORD`.
- Install the optional dependency with `python -m pip install 'paho-mqtt>=2.0'`.
- The MQTT adapter enables TLS certificate validation. The caller must manage subscriber lifecycle and route validated readings to its storage/monitoring service.

## Testing

```bash
python -m pytest -q
```

Tests cover the existing simulator/building/temperature logic, demand model, baseline evaluation, anomaly checks, edge persistence, IoT payload validation and cloud configuration validation.

## Security, privacy and GDPR considerations

- Occupancy is sensitive in context even when represented as counts. Prefer aggregated counts and avoid student/staff identifiers, device MAC addresses and person-level movement histories.
- Define a documented purpose, lawful basis, transparency notice, retention period, controller/processor roles, access rights and deletion process before real deployment. A UI checkbox is not automatically valid GDPR consent or a lawful basis.
- Apply least privilege, named accounts, strong authentication, secret management, TLS, network segmentation, patching, backups and audit logs.
- Restrict MQTT topics and cloud tokens to the minimum required operations; rotate and revoke credentials.
- Conduct a DPIA where processing is likely to result in high risk, and consult the institution's data-protection officer.
- AI recommendations must be explainable enough for operational review and must not be used to infer attendance, discipline students or assess staff performance.

## Deployment strategy

1. Local demonstration: run Streamlit and the simulator on a development machine.
2. Pilot: deploy an edge gateway on a managed local device; onboard a small number of non-personal energy/environment sensors; use MQTT over TLS and test failure recovery.
3. Cloud: deploy an authenticated ingestion API and managed database in an institution-approved region; add role-based access, encryption, backups, observability and cost controls.
4. Scale: move device/building configuration to managed storage, separate ingestion from dashboard workloads, add message queues and partitioned time-series storage, and test capacity and resilience.
5. Operational acceptance: validate AI against meter ground truth, conduct privacy/security reviews, test manual override and verify measured energy changes against a baseline.

See `TECHNICAL_DESIGN.md` and `ASSESSMENT_GUIDE.md` for design rationale and assessment mapping.


## Supabase cloud integration

The application can optionally forward a consented, campus-level aggregate snapshot to Supabase using its HTTPS REST API. SQLite remains the local edge store and continues to work when Supabase is not configured or unavailable. Cloud forwarding happens only when the cloud configuration is present and the administrator checks the explicit forwarding approval box for that snapshot.

### Configure Supabase

1. Create a Supabase project at https://supabase.com/.
2. Open the project's SQL Editor and run `supabase_schema.sql`.
3. In Project Settings -> API, copy the Project URL and the public anon/publishable key.
4. Set these values as environment variables, or add them to `.streamlit/secrets.toml`:

```toml
SUPABASE_URL = "https://YOUR-PROJECT-REF.supabase.co"
SUPABASE_ANON_KEY = "YOUR_PUBLIC_ANON_OR_PUBLISHABLE_KEY"
```

PowerShell environment-variable alternative (for the current terminal session):

```powershell
$env:SUPABASE_URL = "https://YOUR-PROJECT-REF.supabase.co"
$env:SUPABASE_ANON_KEY = "YOUR_PUBLIC_ANON_OR_PUBLISHABLE_KEY"
```

5. Restart Streamlit. Open Energy Intelligence, approve local storage, and separately check the cloud-forwarding approval before capturing a snapshot.

### Security notes

- Use only the public anon/publishable key in this Streamlit prototype. Never place a Supabase `service_role` or secret key in client-facing code, environment files shared with others, or source control.
- The SQL enables Row Level Security and grants the `anon` role INSERT-only access. It intentionally does not grant public read, update or delete access.
- The UI sends only aggregate occupancy count, mean temperature, lighting/HVAC/total kW, building label, timestamp and schema version. It does not send names, room IDs, device IDs or raw sensor payloads.
- This prototype's anon insert policy is suitable only for controlled demonstration data. For production, put writes behind an authenticated server/Edge Function, validate campus identity, rate-limit, add retention/deletion workflows and institutional access controls.
- Supabase connectivity has not been tested against your own project until you provide its project URL/key and execute a consented test write.

## Administrator login setup

The app includes a persistent administrator sign-in panel in the left sidebar. Configure both values before using administrator controls:

```toml
ADMIN_USERNAME = "campus-admin"
ADMIN_PASSWORD = "replace-with-a-long-unique-password"
ADMIN_RECOVERY_EMAIL = "it-support@example.edu"
```

For local development, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and replace the example values. For Streamlit Community Cloud, add the same keys under **App settings → Secrets**. Do not commit `.streamlit/secrets.toml` or share the real password.

After a successful sign-in, the app opens the **Admin dashboard**. The dashboard links to building controls, campus dashboard, temperature analytics and energy intelligence. Equipment controls remain restricted to signed-in administrators.

The **Forgot password?** option displays the configured recovery contact (`ADMIN_RECOVERY_EMAIL`) or instructions to contact the app owner. It does not send an email or change secrets automatically; the app owner must update `ADMIN_PASSWORD` in the deployment's Secrets and restart/redeploy the app.
