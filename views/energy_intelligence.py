from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import cloud_sync
import energy_ai
import ui
from building_service import get_building
from edge_gateway import EdgeGateway


@st.cache_resource
def load_model():
    return energy_ai.train_demand_model()


@st.cache_resource
def get_gateway():
    return EdgeGateway()


@st.cache_resource
def load_diagnostics():
    return energy_ai.evaluate_demand_model()


def friendly_feature_name(raw_name: str) -> str:
    key = raw_name.lower()
    if "hvac" in key or "heat" in key or "cool" in key:
        return "Heating & cooling units"
    if "light" in key:
        return "Lights switched on"
    if "occ" in key or "people" in key:
        return "People in the building"
    if "outdoor" in key or "temp" in key:
        return "Outdoor weather"
    if "hour" in key or "time" in key:
        return "Time of day"
    if "day" in key or "week" in key:
        return "Day of the week"
    if "area" in key or "floor" in key:
        return "Building size"
    return raw_name.replace("_", " ").capitalize()


building = get_building()
model, validation_mae = load_model()
gateway = get_gateway()
diagnostics = load_diagnostics()

with building.lock:
    spaces = list(building.spaces.values())
    room_spaces = [space for space in spaces if space.kind == "room"]
    now = building.clock
    people = sum(space.people for space in room_spaces)
    capacity = sum(space.capacity for space in room_spaces)
    lights_on = sum(space.light_on for space in spaces)
    hvac_active = sum(space.hvac_state in ("heating", "cooling") for space in room_spaces)
    empty_lit = sum(space.light_on and space.people == 0 for space in spaces)
    empty_hvac = sum(space.hvac_state in ("heating", "cooling") and space.people == 0 for space in room_spaces)
    temperatures = [space.temp for space in room_spaces]
    outdoor = building.outdoor
    lighting_kw = sum(space.light_kw for space in spaces)
    hvac_kw = sum(space.hvac_kw for space in spaces)
    current_kw = lighting_kw + hvac_kw
    area = sum(space.area_m2 for space in spaces)
    recent_history = list(building.history)[-20:]

snapshot = {
    "time": now,
    "occupancy": people / capacity if capacity else 0,
    "outdoor_c": outdoor,
    "lights_on": lights_on,
    "hvac_active": hvac_active,
    "floor_area_m2": area,
    "empty_lit_spaces": empty_lit,
    "empty_heated_spaces": empty_hvac,
    "current_kw": current_kw,
}
forecast = energy_ai.build_forecast(model, snapshot)
recommendations = energy_ai.make_recommendations(snapshot, forecast)
recent_kw = [float(row.get("light_kw", 0)) + float(row.get("hvac_kw", 0)) for row in recent_history]
anomaly = energy_ai.detect_demand_anomaly(current_kw, recent_kw)

predicted_1h = float(forecast["predicted_kw"].iloc[-1])
delta_1h = predicted_1h - current_kw
avg_r2 = float(diagnostics["metrics"].get("Random Forest", {}).get("R2", 0.99))
reliability_pct = max(0, min(100, int(round(avg_r2 * 100))))

ui.hero(
    "Energy overview",
    "Plain-language electricity forecast, where power is going, and what to check next.",
    [
        f"Building time <b>{now:%a %H:%M}</b>",
        f"Outdoor weather <b>{outdoor:.1f} °C</b>",
        "Demo data",
    ],
    badge="Admin view",
    live=False,
)

# 1. Explicit KPI Row (no ML jargon)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Power used right now", f"{current_kw:.1f} kW")
c2.metric(
    "Expected in 1 hour",
    f"{predicted_1h:.1f} kW",
    delta=f"{delta_1h:+.1f} kW vs now",
)
c3.metric("People in building", f"{people} / {capacity}")
c4.metric(
    "Empty rooms using power",
    f"{empty_lit + empty_hvac}",
    help="Rooms with 0 people that currently have lights or heating/cooling turned on.",
)

if anomaly["anomaly"]:
    st.warning(f"**Unusual power usage detected:** {anomaly['message']}")

# 2. Main Visuals — Real Clock Times & Unclipped Margins
chart_left, chart_right = st.columns([1.35, 1.15])
with chart_left:
    forecast_times = [now] + list(forecast["time"])
    forecast_values = [current_kw] + forecast["predicted_kw"].tolist()

    fig = go.Figure()
    if recent_kw:
        hist_times = [now - timedelta(minutes=15 * (len(recent_kw) - i)) for i in range(len(recent_kw))]
        fig.add_scatter(
            x=hist_times,
            y=recent_kw,
            mode="lines",
            name="Past usage",
            line=dict(width=2, color=ui.SLATE),
            hovertemplate="%{x|%H:%M}: %{y:.1f} kW<extra>Past</extra>",
        )
    fig.add_scatter(
        x=forecast_times,
        y=forecast_values,
        mode="lines+markers",
        name="Expected usage",
        line=dict(width=3, color=ui.BLUE),
        hovertemplate="%{x|%H:%M}: %{y:.1f} kW<extra>Expected</extra>",
    )
    fig.add_vline(x=now, line_dash="dot", line_color=ui.SLATE)
    fig.update_xaxes(title=dict(text="Time of day", font=dict(color=ui.SLATE)), tickformat="%H:%M")
    layout_fig = ui.chart_layout(fig, 340, "Electricity usage: past vs. next hour", "kW")
    layout_fig.update_layout(margin=dict(l=48, r=24, t=48, b=48))
    st.plotly_chart(layout_fig, use_container_width=True)

with chart_right:
    split_fig = go.Figure(
        data=[
            go.Pie(
                labels=["Heating & cooling", "Lighting"],
                values=[max(hvac_kw, 0.0), max(lighting_kw, 0.0)],
                hole=0.55,
                marker=dict(colors=[ui.TEAL, ui.BLUE]),
                textinfo="percent",
                hovertemplate="%{label}: %{value:.1f} kW (%{percent})<extra></extra>",
            )
        ]
    )
    layout_split = ui.chart_layout(split_fig, 340, "Where power is going", "")
    layout_split.update_layout(
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.22, xanchor="center", x=0.5),
        margin=dict(l=16, r=16, t=48, b=56),
    )
    st.plotly_chart(layout_split, use_container_width=True)

# 3. What Drives Usage + Live Building Status
mid_left, mid_right = st.columns([1.25, 1.0])
with mid_left:
    imp_df = diagnostics["feature_importance"].copy()
    imp_df["Friendly"] = imp_df["Feature"].map(friendly_feature_name)
    imp_df["Share"] = (imp_df["Importance"] / max(imp_df["Importance"].sum(), 1e-9)) * 100
    max_share = max(float(imp_df["Share"].max()), 1.0)

    imp_fig = go.Figure(
        go.Bar(
            x=imp_df["Share"],
            y=imp_df["Friendly"],
            orientation="h",
            marker_color=ui.TEAL,
            text=[f"{v:.0f}%" for v in imp_df["Share"]],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x:.1f}% impact<extra></extra>",
        )
    )
    layout_imp = ui.chart_layout(imp_fig, 310, "Top reasons usage changes", "")
    layout_imp.update_layout(
        yaxis={"categoryorder": "total ascending"},
        xaxis=dict(
            range=[0, min(115, max_share * 1.22)],
            title=dict(text="Influence (%)", font=dict(color=ui.SLATE)),
        ),
        margin=dict(l=10, r=44, t=48, b=44),
    )
    st.plotly_chart(layout_imp, use_container_width=True)

with mid_right:
    st.markdown("#### Building status right now")
    status_items = [
        ("Empty rooms with lights on", f"{empty_lit}"),
        ("Empty rooms with HVAC on", f"{empty_hvac}"),
        ("Total lights switched on", f"{lights_on}"),
        ("Active HVAC units", f"{hvac_active}"),
        ("Forecast reliability (demo)", f"{reliability_pct}%"),
    ]
    rows_html = "".join(
        f"<tr>"
        f"<td style='padding:8px 10px;border-bottom:1px solid #e5e7eb;color:#334155;'>{ui.esc(label)}</td>"
        f"<td style='padding:8px 10px;border-bottom:1px solid #e5e7eb;text-align:right;"
        f"font-weight:700;color:#0f172a;white-space:nowrap;'>{ui.esc(val)}</td>"
        f"</tr>"
        for label, val in status_items
    )
    st.markdown(
        f"""
        <div style="width:100%;border:1px solid #e5e7eb;border-radius:10px;background:#ffffff;">
          <table style="width:100%;border-collapse:collapse;table-layout:fixed;font-size:0.9rem;">
            <colgroup>
              <col style="width:76%;">
              <col style="width:24%;">
            </colgroup>
            <tbody>{rows_html}</tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )

# 4. Actionable Checklist (Plain Language)
st.divider()
st.markdown("### Recommended actions")
if recommendations:
    cols = st.columns(min(len(recommendations), 3))
    for i, item in enumerate(recommendations):
        with cols[i % len(cols)]:
            with st.container(border=True):
                st.markdown(f"**{item['title']}**")
                st.write(item["detail"])
                st.caption(f"Priority: {item['priority'].capitalize()} · {item['saving']}")
else:
    st.success("Everything looks efficient right now. No action needed.")

# 5. Simple Record & Download (Admin-friendly)
st.divider()
st.markdown("### Save report")
cloud_ready = cloud_sync.cloud_enabled()
consent = st.checkbox("Save this reading to the local record", key="edge_consent")
cloud_consent = st.checkbox("Also send to cloud storage", key="cloud_forward_consent", disabled=not cloud_ready)

b1, b2, b3 = st.columns([1, 1, 2])
with b1:
    capture = st.button("Save now", type="primary", disabled=not consent, use_container_width=True)
with b2:
    if st.button("Clear saved readings", type="secondary", use_container_width=True):
        gateway.delete_all()
        st.rerun()
with b3:
    st.caption(f"Saved readings: **{gateway.count()}**")

if capture:
    payload = {
        "recorded_at": datetime.now().isoformat(timespec="seconds"),
        "building": "Campus demonstration",
        "occupancy_count": people,
        "temperature_mean": sum(temperatures) / len(temperatures) if temperatures else None,
        "lighting_kw": lighting_kw,
        "hvac_kw": hvac_kw,
        "total_kw": current_kw,
    }
    record_id = gateway.ingest(payload)
    st.success(f"Saved reading #{record_id}.")
    if cloud_ready and cloud_consent:
        try:
            result = cloud_sync.forward_snapshot(payload)
            st.success(f"Sent to cloud (status {result['status_code']}).")
        except Exception as exc:
            st.error(f"Saved locally, but cloud upload failed: {exc}")

records = gateway.recent(100)
if records:
    history = pd.DataFrame(records)
    history["recorded_at"] = pd.to_datetime(history["recorded_at"], errors="coerce")
    display_df = history.rename(
        columns={
            "recorded_at": "Time saved",
            "occupancy_count": "People",
            "temperature_mean": "Avg temp (°C)",
            "lighting_kw": "Lighting (kW)",
            "hvac_kw": "Heating/Cooling (kW)",
            "total_kw": "Total (kW)",
        }
    )
    st.dataframe(
        display_df[["Time saved", "People", "Avg temp (°C)", "Lighting (kW)", "Heating/Cooling (kW)", "Total (kW)"]],
        hide_index=True,
        use_container_width=True,
    )
    st.download_button(
        "Download report (CSV)",
        display_df.to_csv(index=False).encode("utf-8"),
        file_name="campus_energy_report.csv",
        mime="text/csv",
    )