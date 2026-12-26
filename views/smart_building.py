from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ui
from building_service import get_building

SECTIONS = ["Rooms", "Problems", "Control panel", "Charts", "History"]
ACTION_LABEL = {"switch_off_light": "Turn light off", "set_eco": "Switch heating to Eco", "hvac_off": "Turn heating off"}
SEVERITY = {"high": ("Urgent", "red"), "medium": ("Important", "rose"), "low": ("Saving tip", "orange")}

STATUS = {
    "problem": ("Needs attention", ui.RED, ui.SOFT["red"]),
    "advice": ("Saving tip", ui.ORANGE, ui.SOFT["orange"]),
    "lit_empty": ("Light on, empty", ui.AMBER, ui.SOFT["amber"]),
    "in_use": ("In use", ui.GREEN, ui.SOFT["green"]),
    "empty": ("Empty", "#64748b", ui.SOFT["grey"]),
}


b = get_building()
is_admin = st.session_state.get("is_admin", False)
# Keep live building data refreshing every two seconds.
refresh = 2
hold = False


def status_of(s, problems_for) -> str:
    if problems_for:
        return "problem" if any(p["severity"] != "low" for p in problems_for) else "advice"
    if s.people > 0 or s.motion:
        return "in_use"
    if s.light_on:
        return "lit_empty"
    return "empty"


def comfort(s) -> tuple[str, str]:
    diff = s.temp - b.effective_setpoint(s)
    if diff < -1.5:
        return "Too cold", "blue"
    if diff > 1.5:
        return "Too warm", "orange"
    return "Comfortable", "green"


def motion_text(s, now) -> str:
    if s.motion:
        return "Movement detected now"
    idle = s.minutes_without_motion(now)
    return "No movement yet" if idle >= 9999 else f"No movement for {idle:.0f} min"


def building_map(spaces, by_space) -> str:
    floors = []
    for floor in sorted({s.floor for s in spaces}, reverse=True):
        tiles = []
        for s in [s for s in spaces if s.floor == floor]:
            label, strong, soft = STATUS[status_of(s, by_space.get(s.id))]
            if s.kind == "room":
                meta = f"<b>{s.temp:.1f} °C</b> · {s.people} people"
            else:
                meta = "Movement now" if s.motion else "Quiet"
            light = (f'<span class="tile-light" style="color:{ui.STRONG["amber"]}">Light on</span>' if s.light_on
                     else f'<span class="tile-light" style="color:{ui.SLATE}">Light off</span>')
            grow = max(s.area_m2, 60) / 60
            tiles.append(f'<div class="tile" style="flex-grow:{grow:.2f};background:{soft};border-color:{strong}">'
                         f'<div><div class="tile-name">{ui.esc(s.name)}</div><div class="tile-meta">{meta}</div></div>'
                         f'<div class="tile-foot"><span class="tile-status" style="background:{strong}">{label}</span>'
                         f'{light}</div></div>')
        floors.append(f'<div class="plan-floor"><div class="plan-label">Floor {floor}</div>'
                      f'<div class="plan-row">{"".join(tiles)}</div></div>')
    return f'<div class="plan">{"".join(floors)}</div>'


def room_card(s, now, problems_for) -> str:
    label, strong, _ = STATUS[status_of(s, problems_for)]
    head = (f'<div class="card-head" style="background:{strong}"><div class="card-name">{ui.esc(s.name)}</div>'
            f'<div class="card-state" style="color:{strong}">{label}</div></div>')
    body = []
    if s.kind == "room":
        word, colour = comfort(s)
        body.append(f'<div class="temp-line"><div class="temp">{s.temp:.1f}<small> °C</small></div>'
                    f'{ui.tag(word, colour)}</div>')
        body.append(f'<div class="small">Target {b.effective_setpoint(s):.1f} °C</div>')
        body.append(f'<div class="small" style="margin-top:.5rem">{s.people} of {s.capacity} people</div>'
                    + ui.bar(s.people / max(s.capacity, 1), ui.BLUE))
    else:
        body.append(f'<div class="temp" style="font-size:1.3rem;margin-bottom:.4rem">'
                    f'{"Movement" if s.motion else "Quiet"}</div>')
    tags = [ui.tag("Light on", "amber") if s.light_on else ui.tag("Light off", "grey"),
            ui.tag("Automatic lights" if s.light_mode == "auto" else "Manual lights",
                   "teal" if s.light_mode == "auto" else "violet")]
    if s.kind == "room":
        heat = {"heating": ("Heating", "orange"), "cooling": ("Cooling", "blue"),
                "idle": ("Heating idle", "grey"), "off": ("Heating off", "grey")}[s.hvac_state]
        tags.append(ui.tag(heat[0], heat[1]))
        if s.hvac_mode == "eco":
            tags.append(ui.tag("Eco mode", "green"))
    body.append("<div>" + "".join(tags) + "</div>")
    body.append(f'<div class="small">{ui.esc(motion_text(s, now))}</div>')
    tip_style = f'background:{ui.SOFT["orange"]};color:#c2410c'
    for p in problems_for:
        style = tip_style if p["severity"] == "low" else ""
        body.append(f'<div class="problem" style="{style}">{ui.esc(p["type"])}</div>')
    return f'<div class="card">{head}<div class="card-body">{"".join(body)}</div></div>'


def problem_row(p, now, key_prefix: str):
    level, colour = SEVERITY[p["severity"]]
    with st.container(border=True):
        c1, c2 = st.columns([5, 1.5], vertical_alignment="center")
        c1.markdown(f'{ui.tag(level, colour)} <b style="color:{ui.NAVY}">{ui.esc(p["type"])}</b> '
                    f'<span style="color:{ui.SLATE}">in {ui.esc(p["name"])}</span><br>'
                    f'<span class="small">{ui.esc(p["message"])}. Noticed at {p["since"]:%H:%M}.</span>', unsafe_allow_html=True)
        if p["action"] and is_admin:
            c2.button(ACTION_LABEL[p["action"]], key=f"{key_prefix}_{p['key']}", type="primary", width="stretch",
                      on_click=lambda p=p: notify(b.fix(p)))
        elif p["action"]:
            c2.caption("Sign in to fix")
        else:
            c2.caption("Check on site")


def notify(message: str):
    st.session_state["notice"] = message


def on_value(fn, sid: str, key: str):
    value = st.session_state.get(key)
    if value is not None:
        fn(sid, value)


@st.fragment(run_every=None if hold else refresh)
def live():
    if "notice" in st.session_state:
        st.toast(st.session_state.pop("notice"))
    b.update()
    summ = b.summary()
    problems = b.anomalies()
    with b.lock:
        spaces = list(b.spaces.values())
    by_space: dict[str, list] = {}
    for p in problems:
        by_space.setdefault(p["space"], []).append(p)
    now = summ["clock"]

    ui.hero("Building overview",
            "See who is in each room, which lights are on and how warm it is - and fix problems with one click.",
            [f"Time <b>{now:%a %H:%M}</b>", f"Building <b>{'open' if summ['open'] else 'closed'}</b>",
             f"Outside <b>{summ['outdoor']:.1f} °C</b>", "Simulated sensors"],
            badge="Administrator" if is_admin else "Viewer", live=not b.paused and not hold)

    ui.kpis([
        {"label": "People inside", "value": summ["people"], "foot": "in all rooms", "color": "blue"},
        {"label": "Lights on", "value": f"{summ['lights_on']} of {summ['spaces']}", "foot": "rooms and corridors",
         "color": "amber"},
        {"label": "Problems", "value": len(problems) if problems else "None",
         "foot": "need attention" if problems else "all clear",
         "color": ("red" if any(p["severity"] != "low" for p in problems) else "orange") if problems else "green"},
        {"label": "Lighting power", "value": f"{summ['light_kw']:.1f}", "unit": "kW", "foot": "right now",
         "color": "orange"},
        {"label": "Heating power", "value": f"{summ['hvac_kw']:.1f}", "unit": "kW", "foot": "right now",
         "color": "rose"},
        {"label": "Energy used", "value": f"{summ['light_kwh'] + summ['hvac_kwh']:.0f}", "unit": "kWh",
         "foot": f"{summ['wasted_light_kwh']:.1f} kWh wasted on lights in empty rooms", "color": "violet"},
    ])

    section = st.segmented_control("Section", SECTIONS, default="Rooms", key="section", label_visibility="collapsed")
    section = section or "Rooms"

    if section == "Rooms":
        if problems:
            st.markdown(f'<div class="attn-title">Things to look at ({len(problems)})</div>', unsafe_allow_html=True)
            for p in problems[:3]:
                problem_row(p, now, "top")
            if len(problems) > 3:
                st.caption(f"{len(problems) - 3} more in the Problems tab.")
        else:
            ui.notice("Everything is running normally.", "No problems detected in any room.", "ok")
        st.markdown(building_map(spaces, by_space), unsafe_allow_html=True)
        ui.legend([(label, strong) for label, strong, _ in STATUS.values()])
        for floor in sorted({s.floor for s in spaces}):
            cards = "".join(room_card(s, now, by_space.get(s.id, [])) for s in spaces if s.floor == floor)
            st.markdown(f'<div class="floor">Floor {floor}</div><div class="grid">{cards}</div>', unsafe_allow_html=True)

    elif section == "Problems":
        if is_admin and any(p["action"] == "switch_off_light" for p in problems):
            st.button("Turn off all lights in empty rooms", type="primary",
                      on_click=lambda: notify(f"{b.switch_off_empty_lights()} light(s) turned off"))
        if not problems:
            ui.notice("No problems.", "Every room and corridor is working as expected.", "ok")
        for p in problems:
            problem_row(p, now, "fix")
        st.markdown('<div class="note">What the system checks: lights left on with no movement for 10 minutes · '
                    'heating an empty room for 30 minutes · rooms more than 2.5 °C away from their target · '
                    'temperature dropping while heating (open window) · movement in corridors when the building '
                    'is closed.</div>', unsafe_allow_html=True)

    elif section == "Control panel":
        if not is_admin:
            ui.notice("View only.", "Sign in as administrator in the sidebar to use the controls.", "info")
        else:
            c = st.columns(3)
            c[0].button("Turn off lights in empty rooms", width="stretch", type="primary",
                        on_click=lambda: notify(f"{b.switch_off_empty_lights()} light(s) turned off"))
            c[1].button("All lights automatic", width="stretch", on_click=b.all_lights_auto)
            c[2].button("All heating to Eco", width="stretch",
                        on_click=lambda: [b.set_hvac_mode(s.id, "eco") for s in spaces if s.kind == "room"])
        cols = st.columns(3)
        for i, s in enumerate(spaces):
            label, strong, _ = STATUS[status_of(s, by_space.get(s.id))]
            with cols[i % 3].container(border=True):
                st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:center">'
                            f'<span class="cell-name">{ui.esc(s.name)}</span>'
                            f'<span class="tag" style="color:#fff;background:{strong}">{label}</span></div>'
                            f'<div class="cell-sub">'
                            + (f"{s.temp:.1f} °C · {s.people} people · " if s.kind == "room" else "")
                            + f"{ui.esc(motion_text(s, now))}</div>", unsafe_allow_html=True)
                key = f"tg_{s.id}_{s.light_on}"
                st.toggle("Light on", value=s.light_on, key=key, disabled=not is_admin,
                          on_change=on_value, args=(b.set_light, s.id, key))
                key = f"lm_{s.id}_{s.light_mode}"
                st.segmented_control("Lights", ["auto", "manual"], default=s.light_mode, key=key,
                                     format_func=lambda v: "Automatic" if v == "auto" else "Manual",
                                     disabled=not is_admin, on_change=on_value, args=(b.set_light_mode, s.id, key))
                if s.kind == "room":
                    key = f"hv_{s.id}_{s.hvac_mode}"
                    st.segmented_control("Heating", ["auto", "eco", "heating", "off"], default=s.hvac_mode, key=key,
                                         format_func=str.capitalize, disabled=not is_admin,
                                         on_change=on_value, args=(b.set_hvac_mode, s.id, key))
                    key = f"sp_{s.id}_{s.setpoint}"
                    st.number_input("Target temperature (°C)", 16.0, 26.0, float(s.setpoint), 0.5, key=key,
                                    disabled=not is_admin, on_change=on_value, args=(b.set_setpoint, s.id, key))
                else:
                    st.caption("Corridor - no heating")
        st.markdown('<div class="note"><b>Automatic lights</b> switch on with movement and off after 10 minutes '
                    'without movement (3 minutes in corridors). <b>Eco</b> heating lowers the target by 3 °C while '
                    'a room is empty. Turn on "Freeze screen" in the sidebar while changing settings.</div>',
                    unsafe_allow_html=True)

    elif section == "Charts":
        with b.lock:
            hist = pd.DataFrame(list(b.history))
        if hist.empty:
            st.caption("Collecting data…")
        else:
            hist = hist.tail(600)
            rooms = [s for s in spaces if s.kind == "room"]
            fig = go.Figure()
            for i, s in enumerate(rooms):
                fig.add_scatter(x=hist["time"], y=hist[f"temp:{s.name}"], name=s.name, mode="lines",
                                line=dict(color=ui.SERIES[i % len(ui.SERIES)], width=2.5))
            st.plotly_chart(ui.chart_layout(fig, 340, "Room temperatures", "°C"), width="stretch")
            c1, c2 = st.columns(2)
            pfig = go.Figure()
            pfig.add_scatter(x=hist["time"], y=hist["hvac_kw"], name="Heating", mode="lines", fill="tozeroy",
                             line=dict(color=ui.ROSE, width=2), fillcolor="rgba(225,29,72,0.12)")
            pfig.add_scatter(x=hist["time"], y=hist["light_kw"], name="Lighting", mode="lines", fill="tozeroy",
                             line=dict(color=ui.AMBER, width=2), fillcolor="rgba(245,158,11,0.18)")
            c1.plotly_chart(ui.chart_layout(pfig, 300, "Power used", "kW"), width="stretch")
            ofig = go.Figure()
            for i, s in enumerate(rooms):
                ofig.add_scatter(x=hist["time"], y=hist[f"people:{s.name}"], name=s.name, mode="lines",
                                 line=dict(color=ui.SERIES[i % len(ui.SERIES)], width=2, shape="hv"))
            c2.plotly_chart(ui.chart_layout(ofig, 300, "People in each room", "people"), width="stretch")

    else:
        with b.lock:
            log = pd.DataFrame(list(b.log))
        if log.empty:
            st.caption("Nothing has happened yet.")
        else:
            labels = {"admin": "Administrator", "auto": "Automatic", "sensor": "Sensor", "fault": "Fault"}
            kinds = st.multiselect("Show", list(labels), default=list(labels), format_func=labels.get)
            log = log[log["kind"].isin(kinds)].copy()
            log["kind"] = log["kind"].map(labels)
            log["sim_time"] = pd.to_datetime(log["sim_time"]).dt.strftime("%a %H:%M")
            log["real_time"] = pd.to_datetime(log["real_time"]).dt.strftime("%H:%M:%S")
            log = log.rename(columns={"sim_time": "Building time", "real_time": "Your time", "kind": "Type",
                                      "user": "By", "message": "What happened"})
            st.dataframe(log, hide_index=True, width="stretch", height=420)
            st.download_button("Download history (CSV)", log.to_csv(index=False).encode(), "history.csv", "text/csv")


live()
