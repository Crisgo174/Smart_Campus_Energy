from __future__ import annotations

import streamlit as st

from building_service import get_building

st.title("Administrator dashboard")
st.caption("Campus operations overview and administrator tools")

if not st.session_state.get("is_admin", False):
    st.warning("This page is restricted. Sign in with an administrator username and password in the left sidebar.")
    st.stop()

building = get_building()
building.update()

with building.lock:
    spaces = list(building.spaces.values())
    rooms = [space for space in spaces if space.kind == "room"]
    occupancy = sum(space.people for space in rooms)
    capacity = sum(space.capacity for space in rooms)
    demand = sum(space.light_kw + space.hvac_kw for space in spaces)
    active_lights = sum(space.light_on for space in spaces)
    active_hvac = sum(space.hvac_state in ("heating", "cooling") for space in rooms)
    alerts = [
        space for space in spaces
        if space.fault or (space.light_on and space.people == 0)
        or (space.kind == "room" and space.hvac_state in ("heating", "cooling") and space.people == 0)
    ]
    energy = dict(building.energy)

st.success(f"Administrator access active — {st.session_state.get('admin_username', 'admin')}")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Current demand", f"{demand:.2f} kW")
m2.metric("Occupancy", f"{occupancy}/{capacity}")
m3.metric("Lights active", str(active_lights))
m4.metric("Active HVAC", str(active_hvac))

st.subheader("Administration")
left, right = st.columns(2)
with left:
    st.markdown("#### Building controls")
    st.write("Manage lighting, HVAC modes and temperature setpoints.")
    st.page_link("views/smart_building.py", label="Open building controls", icon="🏢")
    st.markdown("#### Campus dashboard")
    st.write("Review live occupancy, energy demand and room status.")
    st.page_link("views/campus_dashboard.py", label="Open campus dashboard", icon="📊")
with right:
    st.markdown("#### Temperature analytics")
    st.write("Review room temperature trends and environmental conditions.")
    st.page_link("views/temperature_monitor.py", label="Open temperature analytics", icon="🌡️")
    st.markdown("#### Energy management")
    st.write("Review energy insights and operational recommendations.")
    st.page_link("views/energy_intelligence.py", label="Open energy intelligence", icon="⚡")

st.subheader("Operational attention")
if alerts:
    for space in alerts:
        reasons = []
        if space.fault:
            reasons.append(f"Device fault: {space.fault}")
        if space.light_on and space.people == 0:
            reasons.append("Lighting is on while the space is empty")
        if space.kind == "room" and space.hvac_state in ("heating", "cooling") and space.people == 0:
            reasons.append("HVAC is active while the room is empty")
        st.warning(f"**{space.name}** — " + "; ".join(reasons))
else:
    st.success("No current simulated operational alerts.")

st.subheader("Energy counters")
e1, e2, e3 = st.columns(3)
e1.metric("Lighting energy", f"{energy.get('light_kwh', 0):.2f} kWh")
e2.metric("HVAC energy", f"{energy.get('hvac_kwh', 0):.2f} kWh")
e3.metric("Avoidable lighting", f"{energy.get('wasted_light_kwh', 0):.2f} kWh")

st.caption("This project currently uses simulated campus/device data unless a real data source has been separately configured.")
