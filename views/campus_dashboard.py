from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

import ui
from building_service import get_building

b = get_building()


# Authentication is provided globally by app.py in the persistent left sidebar.

@st.fragment(run_every="2s")
def _dashboard():
    b.update()
    with b.lock:
        spaces = list(b.spaces.values())
        rooms = [s for s in spaces if s.kind == "room"]
        now = b.clock
        people = sum(s.people for s in rooms)
        capacity = sum(s.capacity for s in rooms)
        power = sum(s.light_kw + s.hvac_kw for s in spaces)
        lights = sum(s.light_on for s in spaces)
        hvac = sum(s.hvac_state in ("heating", "cooling") for s in rooms)
        empty_lit = sum(s.light_on and s.people == 0 for s in spaces)
        temp_mean = sum(s.temp for s in rooms) / max(1, len(rooms))
        energy = dict(b.energy)
        history = list(b.history)

    ui.hero("Campus energy overview", None,
            ["IoT telemetry · simulated", "Edge processing · local", "Energy analysis"],
            badge="Campus operations", live=not b.paused)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Current demand", f"{power:.2f} kW")
    c1.caption("Current demand")
    c2.metric("Occupancy", f"{people}/{capacity}", f"{people / max(1, capacity):.0%} utilisation")
    c3.metric("Mean room temperature", f"{temp_mean:.1f} °C")
    c4.metric("Lights active", str(lights), f"{empty_lit} in empty spaces" if empty_lit else "No empty lit spaces")
    c5.metric("Active HVAC", str(hvac))

    st.markdown("### Remote equipment controls")
    if not st.session_state.get("is_admin", False):
        st.info("Sign in as administrator in the left sidebar to control lighting and heating.")
    else:
        room_options = {space.id: space for space in spaces}
        selected_id = st.selectbox("Select room or area", list(room_options),
                                   format_func=lambda sid: room_options[sid].name,
                                   key="dashboard_control_space")
        selected = room_options[selected_id]
        light_col, heat_col, auto_col = st.columns(3)
        with light_col:
            st.caption(f"Lighting: {'ON' if selected.light_on else 'OFF'}")
            if st.button("Light ON", key="dashboard_light_on", width="stretch", disabled=selected.light_on):
                b.set_light(selected_id, True, user="admin")
                st.rerun()
            if st.button("Light OFF", key="dashboard_light_off", width="stretch", disabled=not selected.light_on):
                b.set_light(selected_id, False, user="admin")
                st.rerun()
        with heat_col:
            st.caption(f"HVAC: {selected.hvac_state.upper()} · mode {selected.hvac_mode.upper()}")
            if st.button("Heating ON", key="dashboard_heat_on", width="stretch", disabled=selected.kind != "room" or selected.hvac_mode == "heating"):
                b.set_hvac_mode(selected_id, "heating", user="admin")
                st.rerun()
            if st.button("Heating OFF", key="dashboard_heat_off", width="stretch", disabled=selected.hvac_mode == "off"):
                b.set_hvac_mode(selected_id, "off", user="admin")
                st.rerun()
        with auto_col:
            st.caption("Restore automatic thermostat")
            if st.button("HVAC AUTO", key="dashboard_heat_auto", width="stretch", disabled=selected.kind != "room" or selected.hvac_mode == "auto"):
                b.set_hvac_mode(selected_id, "auto", user="admin")
                st.rerun()

    left, right = st.columns([1.6, 1])
    with left:
        st.markdown("### Campus demand trend")
        if history:
            trend = pd.DataFrame(history)
            trend = trend.tail(240)
            trend["total_kw"] = trend["light_kw"] + trend["hvac_kw"]
            fig = px.area(trend, x="time", y="total_kw", labels={"time": "Time", "total_kw": "Demand (kW)"})
            fig.update_traces(line_color=ui.TEAL, fillcolor="rgba(13,148,136,0.15)")
            st.plotly_chart(ui.chart_layout(fig, 320), width="stretch")
        else:
            st.info("Trend data will appear as the simulation runs.")
    with right:
        st.markdown("### Energy by system")
        system = pd.DataFrame({"System": ["Lighting", "HVAC"],
                               "Demand (kW)": [sum(s.light_kw for s in spaces), sum(s.hvac_kw for s in spaces)]})
        fig = px.pie(system, names="System", values="Demand (kW)", hole=.62)
        fig.update_traces(textposition="inside", textinfo="label+percent")
        st.plotly_chart(ui.chart_layout(fig, 320), width="stretch")

    st.markdown("### Building and room status")
    cols = st.columns(3)
    for i, space in enumerate(spaces):
        with cols[i % 3]:
            status = "Occupied" if space.people else ("Lighting waste candidate" if space.light_on else "Available")
            with st.container(border=True):
                st.markdown(f"**{space.name}**  · Floor {space.floor}")
                st.markdown(f"`{status}`")
                if space.kind == "room":
                    st.write(f"Temperature: **{space.temp:.1f} °C**")
                    st.progress(min(1.0, space.people / max(1, space.capacity)), text=f"Occupancy {space.people}/{space.capacity}")
                st.caption(f"Light {'ON' if space.light_on else 'OFF'} · HVAC {space.hvac_state}")

    st.markdown("### Sustainability indicators")
    energy_total = energy.get("light_kwh", 0) + energy.get("hvac_kwh", 0)
    wasted = energy.get("wasted_light_kwh", 0)
    s1, s2, s3 = st.columns(3)
    s1.metric("Simulated energy consumed", f"{energy_total:.2f} kWh")
    s2.metric("Estimated avoidable lighting", f"{wasted:.2f} kWh")
    s3.metric("Potential review actions", str(empty_lit + sum(s.hvac_state in ("heating", "cooling") and s.people == 0 for s in rooms)))
    st.caption("Carbon emissions and monetary savings are intentionally not estimated without a declared electricity emissions factor and tariff. Avoidable energy is a simulation counter, not a measured intervention saving.")

    st.markdown("### Operational attention")
    alerts = []
    for s in spaces:
        if s.light_on and s.people == 0:
            alerts.append(("Review lighting", s.name, "Light is on while the space is empty."))
        if s.kind == "room" and s.hvac_state in ("heating", "cooling") and s.people == 0:
            alerts.append(("Review HVAC", s.name, "Heating or cooling is active while the room is empty."))
        if s.fault:
            alerts.append(("Device fault", s.name, f"Reported fault: {s.fault}."))
    if alerts:
        for title, room, detail in alerts[:8]:
            st.warning(f"**{title} · {room}** — {detail}")
    else:
        st.success("No immediate simulated operational alerts.")

    with st.expander("IoT device health and data quality"):
        device_rows = []
        for s in spaces:
            device_rows.append({"Device": f"{s.id}-sensor", "Space": s.name,
                                "Connection": "Simulated / online", "Temperature": f"{s.temp:.1f} °C",
                                "Equipment": s.hvac_state, "Fault": s.fault or "None"})
        st.dataframe(pd.DataFrame(device_rows), hide_index=True, width="stretch")
        st.caption("The current project simulates device connectivity. Real MQTT connectivity is an optional adapter and must be configured separately.")


_dashboard()
