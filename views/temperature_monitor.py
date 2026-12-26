from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analytics
import data_loader
import replay
import simulator
import ui


COLORS = ui.SERIES


@st.cache_data(show_spinner="Loading dataset…")
def load_dataset(source, _key: str):
    return data_loader.load(source)


def render_table(df: pd.DataFrame, max_rows: int | None = None, show_index: bool = False) -> None:
    if df is None or df.empty:
        st.caption("No rows available.")
        return

    view = df.head(max_rows).copy() if max_rows else df.copy()
    cols = list(view.columns)

    headers = []
    if show_index:
        idx_label = view.index.name or "Room"
        headers.append(
            f"<th style='padding:7px 9px;text-align:left;background:#f8fafc;"
            f"border-bottom:1px solid #e2e8f0;color:#334155;font-size:0.8rem;white-space:nowrap;'>"
            f"{ui.esc(str(idx_label))}</th>"
        )
    for col in cols:
        headers.append(
            f"<th style='padding:7px 9px;text-align:left;background:#f8fafc;"
            f"border-bottom:1px solid #e2e8f0;color:#334155;font-size:0.8rem;white-space:nowrap;'>"
            f"{ui.esc(str(col))}</th>"
        )

    rows_html = []
    for idx, row in view.iterrows():
        cells = []
        if show_index:
            cells.append(
                f"<td style='padding:7px 9px;border-bottom:1px solid #e2e8f0;"
                f"text-align:left;font-size:0.82rem;color:#0f172a;white-space:nowrap;'>"
                f"{ui.esc(str(idx))}</td>"
            )
        for col in cols:
            val = row[col]
            if pd.isna(val):
                text = ""
            elif isinstance(val, bool):
                text = "Yes" if val else "No"
            elif isinstance(val, float):
                text = f"{val:.2f}"
            else:
                text = str(val)
            align = "right" if isinstance(val, (int, float)) and not isinstance(val, bool) else "left"
            cells.append(
                f"<td style='padding:7px 9px;border-bottom:1px solid #e2e8f0;"
                f"text-align:{align};font-size:0.82rem;color:#0f172a;white-space:nowrap;'>"
                f"{ui.esc(text)}</td>"
            )
        rows_html.append(f"<tr>{''.join(cells)}</tr>")

    st.markdown(
        f"""
        <div style="width:100%;overflow-x:auto;border:1px solid #e2e8f0;border-radius:10px;background:#ffffff;margin-bottom:12px;">
          <table style="width:100%;border-collapse:collapse;">
            <thead><tr>{''.join(headers)}</tr></thead>
            <tbody>{''.join(rows_html)}</tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )


with st.sidebar:
    st.markdown("#### Data source")

    mode = st.radio(
        "Readings from",
        ["Simulated sensors", "Replay dataset (CSV)"],
        help=(
            "Simulated sensors generate new values all the time (they never repeat). "
            "Replay streams a CSV file row by row."
        ),
    )
    simulated = mode == "Simulated sensors"
    steps = humidity = None
    if simulated:
        source_name = "simulated"
        clock_speed = st.select_slider(
            "Simulated clock speed",
            options=["Real time", "1 min / second", "5 min / second", "15 min / second"],
            value="1 min / second",
            help="Fast-forward to see a whole day of heating, occupancy and faults in a few minutes.",
        )
        sim_speed = {
            "Real time": 1,
            "1 min / second": 60,
            "5 min / second": 300,
            "15 min / second": 900,
        }[clock_speed]
        fault_rate = st.slider(
            "Random faults per room per hour",
            0.0,
            0.5,
            0.05,
            0.01,
            help="How often a window is left open, the AC fails or the heating sticks on.",
        )
        st.caption("Rooms: " + ", ".join(simulator.ROOMS))
    else:
        uploaded = st.file_uploader(
            "Upload your own CSV (optional)",
            type=["csv"],
            help="Needs a numeric temperature column. Optional: a time column and a room/sensor column.",
        )
        try:
            if uploaded is not None:
                steps, humidity, columns = load_dataset(
                    uploaded, f"upload-{uploaded.name}-{uploaded.size}"
                )
                source_name = uploaded.name
            else:
                steps, humidity, columns = load_dataset("data.csv", "sample")
                source_name = "data.csv (sample)"
        except Exception as exc:
            st.error(f"Could not read the file: {exc}")
            st.stop()
        st.caption(
            f"Using **{source_name}** · {len(steps):,} time steps · {steps.shape[1]} sensor(s)"
        )
        with st.expander("Detected columns"):
            st.json(columns)

    st.divider()
    st.markdown("#### Stream")
    refresh = st.select_slider("Refresh every (seconds)", options=[1, 2, 3, 5, 10], value=2)
    if not simulated:
        speed = st.slider(
            "Dataset rows per refresh (speed)",
            1,
            24,
            1,
            help="1 = replay at one row per refresh. Higher = fast-forward through the data.",
        )
        noise = st.slider(
            "Sensor noise (± °C)",
            0.0,
            0.3,
            0.05,
            0.01,
            help="Small random variation so values never look frozen, like a real sensor.",
        )
    paused = st.toggle("Pause stream", value=False)

    st.divider()
    st.markdown("#### Alerts")
    low, high = st.slider("Comfort range (°C)", 10.0, 35.0, (18.0, 24.0), 0.5)
    max_jump = st.slider("Sudden change alert (°C per reading)", 0.5, 5.0, 2.0, 0.5)
    z_limit = st.slider(
        "Anomaly sensitivity (z-score)",
        2.0,
        5.0,
        3.0,
        0.5,
        help="Lower = more sensitive. A reading is unusual if it is this many standard deviations from the recent average.",
    )

    st.divider()
    st.markdown("#### Charts")
    window = st.slider("Points shown per sensor", 20, 300, 100, 10)
    horizon = st.slider("Forecast steps ahead", 5, 30, 10)


def start_row() -> int:
    if steps is not None and isinstance(steps.index, pd.DatetimeIndex):
        morning = (steps.index.hour == 8) & (steps.index.minute == 0)
        if morning.any():
            return int(morning.argmax())
    return 0


def fresh_stream() -> dict:
    return simulator.new_state() if simulated else replay.new_state(start_row())


if st.session_state.get("source") != source_name:
    st.session_state.stream = fresh_stream()
    st.session_state.source = source_name
if st.sidebar.button("Reset stream", use_container_width=True):
    st.session_state.stream = fresh_stream()
if simulated and st.sidebar.button("Simulate a fault", use_container_width=True):
    st.toast(f"Fault started: {simulator.inject_fault(st.session_state.stream)}")


SUBTITLE = (
    "Live temperatures from simulated room sensors - with alerts, unusual-reading detection and a short forecast."
    if simulated
    else "Live replay of a temperature dataset - with alerts, unusual-reading detection and a short forecast."
)


@st.fragment(run_every=None if paused else refresh)
def live_panel():
    state = st.session_state.stream
    if not paused or not state["history"]:
        if simulated:
            simulator.advance(
                state,
                speed=sim_speed if not paused else 0,
                fault_rate=fault_rate,
            )
        else:
            replay.advance(
                state,
                steps,
                rows_per_tick=speed if not paused else 0,
                noise=noise,
                humidity=humidity,
            )

    hist = analytics.flag_anomalies(replay.history_frame(state), z_limit=z_limit)
    latest = hist.groupby("sensor", sort=False).tail(1)
    tail_two = hist.groupby("sensor", sort=False).tail(2)
    previous = tail_two.groupby("sensor", sort=False).head(1)
    sensors = list(latest["sensor"])
    colour = {s: COLORS[i % len(COLORS)] for i, s in enumerate(sorted(sensors))}

    if simulated:
        active = [
            f"{name}: {room['fault']['kind']}"
            for name, room in state["rooms"].items()
            if room["fault"]
        ]
        items = [
            f"Simulated time <b>{state['clock']:%a %H:%M}</b>",
            f"Heating <b>{'on' if simulator.heating_on(state['clock']) else 'setback'}</b>",
            f"Occupancy <b>{simulator.occupancy(state['clock']) * 100:.0f}%</b>",
            f"Outdoor <b>{state['outdoor']:.1f} °C</b>",
        ]
        if active:
            items.append(f'Fault <b>{ui.esc("; ".join(active))}</b>')
    else:
        items = [
            f"Dataset row <b>{latest['source_row'].iloc[0] + 1:,} / {len(steps):,}</b>",
            f"Original time <b>{latest['source_time'].iloc[0]}</b>",
        ]
    items += [
        f"Reading <b>#{state['ticks']:,}</b>",
        f"Updated <b>{datetime.now():%H:%M:%S}</b>",
    ]
    ui.hero(
        "Temperature analytics",
        SUBTITLE,
        items,
        badge="Simulated sensors" if simulated else "Dataset replay",
        live=not paused,
    )

    prev_map = dict(zip(previous["sensor"], previous["temperature"]))
    palette = ["blue", "teal", "amber", "violet", "rose"]
    sorted_sensors = sorted(sensors)
    cards = []
    for _, r in latest.iterrows():
        delta = r["temperature"] - prev_map.get(r["sensor"], r["temperature"])
        hum = (
            f" · {r['humidity']:.0f}% humidity"
            if "humidity" in r and pd.notna(r.get("humidity"))
            else ""
        )
        out_of_range = not (low <= r["temperature"] <= high)
        card_colour = (
            "red"
            if (out_of_range or bool(r["anomaly"]))
            else palette[sorted_sensors.index(r["sensor"]) % len(palette)]
        )
        cards.append(
            {
                "label": r["sensor"],
                "value": f"{r['temperature']:.1f}",
                "unit": "°C",
                "foot": f"{delta:+.2f} °C since last reading{hum}",
                "color": card_colour,
            }
        )
    ui.kpis(cards)

    alerts = analytics.threshold_alerts(latest, low, high) + analytics.jump_alerts(hist, max_jump)
    anomalies_now = latest[latest["anomaly"]]
    for _, r in anomalies_now.iterrows():
        alerts.append(
            {
                "level": "anomaly",
                "message": f"{r['sensor']}: unusual reading {r['temperature']:.1f} °C (z = {r['z']:.1f})",
            }
        )
    if alerts:
        titles = {
            "high": "Above range.",
            "low": "Below range.",
            "jump": "Sudden change.",
            "anomaly": "Anomaly.",
        }
        for a in alerts:
            ui.notice(
                titles[a["level"]],
                a["message"],
                "high" if a["level"] in ("high", "anomaly") else "medium",
            )
    else:
        ui.notice(
            "Normal.",
            f"All rooms are within {low:.1f}–{high:.1f} °C with no unusual readings.",
            "ok",
        )

    recent = hist.groupby("sensor", sort=False).tail(window)
    fig = go.Figure()
    for s in sensors:
        g = recent[recent["sensor"] == s]
        fig.add_scatter(
            x=g["time"],
            y=g["temperature"],
            mode="lines",
            name=s,
            line=dict(color=colour[s], width=2),
        )
        a = g[g["anomaly"]]
        if not a.empty:
            fig.add_scatter(
                x=a["time"],
                y=a["temperature"],
                mode="markers",
                name=f"{s} anomaly",
                marker=dict(color=ui.RED, size=9, symbol="circle-open", line=dict(width=2)),
                showlegend=False,
            )
    fig.add_hrect(y0=low, y1=high, fillcolor=ui.ACCENT, opacity=0.05, line_width=0)
    fig.add_hline(
        y=high,
        line_dash="dot",
        line_color=ui.RED,
        line_width=1,
        annotation_text=f"Upper limit {high:.1f} °C",
        annotation_font_color=ui.SLATE,
    )
    fig.add_hline(
        y=low,
        line_dash="dot",
        line_color=ui.BLUE,
        line_width=1,
        annotation_text=f"Lower limit {low:.1f} °C",
        annotation_font_color=ui.SLATE,
    )
    fig.update_layout(uirevision="live")
    st.plotly_chart(
        ui.chart_layout(fig, 380, "Live temperature", "°C"),
        use_container_width=True,
    )

    left, right = st.columns([1.25, 1.15])
    with left:
        chosen = st.selectbox("Forecast room", sensors, key="forecast_sensor")
        g = recent[recent["sensor"] == chosen]
        fc = analytics.forecast(g["temperature"].tail(60), steps=horizon)
        ffig = go.Figure()
        ffig.add_scatter(
            x=list(range(-len(g) + 1, 1)),
            y=g["temperature"],
            name="Measured",
            line=dict(color=colour[chosen], width=2),
        )
        if len(fc["mean"]):
            x = list(range(1, horizon + 1))
            ffig.add_scatter(
                x=x + x[::-1],
                y=list(fc["upper"]) + list(fc["lower"][::-1]),
                fill="toself",
                fillcolor="rgba(15,118,110,0.12)",
                line=dict(width=0),
                name="95% interval",
            )
            ffig.add_scatter(
                x=x,
                y=fc["mean"],
                name="Forecast",
                line=dict(color=ui.NAVY, width=2, dash="dash"),
            )
        ffig.update_layout(uirevision="forecast")
        ffig.update_xaxes(title=dict(text="Readings from now", font=dict(color=ui.SLATE)))
        st.plotly_chart(
            ui.chart_layout(ffig, 320, f"Forecast: {chosen} (next {horizon} readings)", "°C"),
            use_container_width=True,
        )
        if len(fc["mean"]):
            st.caption(
                f"Expected in {horizon} readings: {fc['mean'][-1]:.1f} °C "
                f"(interval {fc['lower'][-1]:.1f}–{fc['upper'][-1]:.1f} °C). "
                "Holt's trend smoothing; estimate only."
            )

    with right:
        st.markdown('<div class="th">Statistics since start</div>', unsafe_allow_html=True)
        render_table(analytics.summary(hist), show_index=True)
        st.markdown(
            f'<div class="th">Recent readings &nbsp;{ui.pill(str(int(hist["anomaly"].sum())) + " anomalies", "high" if hist["anomaly"].any() else "ok")}</div>',
            unsafe_allow_html=True,
        )
        show = hist.tail(12)[["time", "sensor", "temperature", "anomaly"]].iloc[::-1].copy()
        show["time"] = pd.to_datetime(show["time"]).dt.strftime("%H:%M:%S")
        show = show.rename(
            columns={"time": "Time", "sensor": "Room", "temperature": "°C", "anomaly": "Anomaly"}
        )
        render_table(show, show_index=False)

    st.download_button(
        "Export readings (CSV)",
        hist.to_csv(index=False).encode(),
        file_name="streamed_readings.csv",
        mime="text/csv",
    )


live_panel()