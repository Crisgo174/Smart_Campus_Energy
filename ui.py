from __future__ import annotations

import html

import streamlit as st

NAVY = "#1e293b"
SLATE = "#64748b"
MUTED = "#94a3b8"
BORDER = "#e2e8f0"
BG = "#f4f7fb"

TEAL = "#0d9488"
BLUE = "#2563eb"
GREEN = "#16a34a"
AMBER = "#f59e0b"
ORANGE = "#f97316"
RED = "#ef4444"
VIOLET = "#7c3aed"
ROSE = "#e11d48"
GREY = "#94a3b8"

SOFT = {
    "teal": "#ccfbf1", "blue": "#dbeafe", "green": "#dcfce7", "amber": "#fef3c7", "orange": "#ffedd5",
    "red": "#fee2e2", "violet": "#ede9fe", "rose": "#ffe4e6", "grey": "#f1f5f9",
}
STRONG = {
    "teal": TEAL, "blue": BLUE, "green": GREEN, "amber": "#b45309", "orange": "#c2410c",
    "red": "#dc2626", "violet": VIOLET, "rose": ROSE, "grey": "#475569",
}
ACCENT, RED_SOFT, AMBER_SOFT = TEAL, SOFT["red"], SOFT["amber"]

SERIES = ["#2563eb", "#0d9488", "#d97706", "#7c3aed", "#db2777"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700;800&display=swap');
html, body, .stApp, .stMarkdown, button, input, textarea, select {{
  font-family: 'Nunito Sans', system-ui, -apple-system, 'Segoe UI', sans-serif !important;
}}
.stApp {{ background: {BG}; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stStatusWidget"], [data-testid="stToolbar"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], #MainMenu {{ display: none !important; visibility: hidden !important; }}
[data-testid="stSidebarCollapseButton"], [data-testid="stSidebar"] button[kind="header"],
[data-testid="collapsedControl"] {{ display:none !important; visibility:hidden !important; }}
[data-testid="stSidebar"] {{ min-width: 18rem !important; width: 18rem !important; transform: none !important; }}
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #0f766e 0%, #134e4a 100%); }}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] label,
[data-testid="stSidebar"] h4, [data-testid="stSidebar"] div[data-testid="stCaptionContainer"] {{ color: #ecfeff !important; }}
[data-testid="stSidebar"] input {{ color: {NAVY} !important; }}
[data-testid="stSidebar"] .stButton button {{ background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.35); }}
[data-testid="stSidebar"] .stButton button:hover {{ background: rgba(255,255,255,0.22); }}
[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button {{ background: #fbbf24; border: none; }}
[data-testid="stSidebar"] [data-testid="stFormSubmitButton"] button p {{ color: {NAVY} !important; font-weight: 800; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,0.2); }}
[data-testid="stSidebar"] [role="slider"] {{ background: #fbbf24 !important; box-shadow: 0 0 0 3px rgba(251,191,36,.3) !important; }}
[data-testid="stSidebar"] [data-testid="stSliderThumbValue"] {{ color: #fde68a !important; font-weight: 700; }}
[data-testid="stSidebar"] .admin-signed-in-box {{
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.28);
  color: #f0fdfa;
  border-radius: 10px;
  padding: 10px 12px;
  font-size: 0.92rem;
  font-weight: 700;
  margin-bottom: 6px;
}}
h1, h2, h3, h4 {{ color: {NAVY}; }}

.hero {{ background: linear-gradient(120deg, #0d9488 0%, #2563eb 100%); color: #fff; border-radius: 18px;
  padding: 1.3rem 1.5rem 1.1rem; margin-bottom: 1.1rem; box-shadow: 0 8px 24px -12px rgba(37,99,235,.55); }}
.hero-top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:1rem; flex-wrap:wrap; }}
.hero-title {{ color:#fff; font-size:1.7rem; font-weight:800; margin:0; line-height:1.2; }}
.hero-sub {{ color:rgba(255,255,255,.9); margin:.25rem 0 0; font-size:.95rem; }}
.hero-badge {{ background:rgba(255,255,255,.2); border:1px solid rgba(255,255,255,.4); padding:4px 12px;
  border-radius:999px; font-weight:800; font-size:.8rem; white-space:nowrap; }}
.chips {{ display:flex; flex-wrap:wrap; gap:.5rem; margin-top:.9rem; }}
.chip {{ background:rgba(255,255,255,.16); border-radius:10px; padding:.35rem .75rem; font-size:.86rem; color:#fff; }}
.chip b {{ font-weight:800; }}
.live {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:6px; background:#4ade80;
  box-shadow:0 0 0 3px rgba(74,222,128,.35); vertical-align:middle; }}
.live.off {{ background:#cbd5e1; box-shadow:none; }}

.kpis {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(118px, 1fr)); gap:.8rem; margin-bottom:1.1rem; }}
.kpi {{ border-radius:16px; padding:1rem 1.1rem; }}
.kpi-label {{ font-size:.84rem; font-weight:800; }}
.kpi-value {{ font-size:1.9rem; font-weight:800; line-height:1.15; margin-top:.2rem; font-variant-numeric:tabular-nums; }}
.kpi-value small {{ font-size:.9rem; font-weight:700; margin-left:3px; }}
.kpi-foot {{ font-size:.8rem; margin-top:.25rem; color:{SLATE}; }}

.attn-title {{ font-weight:800; color:{NAVY}; font-size:1.05rem; margin:.2rem 0 .5rem; }}

.plan {{ background:#fff; border-radius:18px; padding:1rem 1.1rem .6rem; box-shadow:0 2px 6px rgba(15,23,42,.06); margin:.4rem 0 .7rem; }}
.plan-floor {{ display:flex; gap:.8rem; align-items:stretch; margin-bottom:.8rem; }}
.plan-label {{ flex:0 0 64px; display:flex; align-items:center; justify-content:center; border-radius:12px;
  background:{SOFT['grey']}; color:{SLATE}; font-weight:800; font-size:.85rem; text-align:center; padding:.4rem; }}
.plan-row {{ display:flex; flex-wrap:wrap; gap:.7rem; flex:1; min-width:0; }}
.tile {{ flex-basis:150px; min-width:140px; min-height:104px; border-radius:14px; padding:.7rem .85rem;
  display:flex; flex-direction:column; justify-content:space-between; gap:.35rem; border:2px solid;
  overflow:hidden; transition:transform .15s; }}
.tile:hover {{ transform:translateY(-2px); }}
.tile-name {{ font-weight:800; color:{NAVY}; font-size:.95rem; line-height:1.2; overflow-wrap:anywhere; }}
.tile-meta {{ color:{SLATE}; font-size:.82rem; line-height:1.35; overflow-wrap:anywhere; }}
.tile-meta b {{ color:{NAVY}; }}
.tile-foot {{ display:flex; flex-wrap:wrap; gap:.3rem; align-items:center; }}
.tile-status {{ font-size:.72rem; font-weight:800; padding:2px 9px; border-radius:999px; color:#fff; white-space:nowrap; }}
.tile-light {{ font-size:.72rem; font-weight:800; padding:2px 9px; border-radius:999px; background:#fff; white-space:nowrap; }}
@media (max-width: 640px) {{
  .plan-floor {{ flex-direction:column; }}
  .plan-label {{ flex-basis:auto; }}
}}

.legend {{ display:flex; flex-wrap:wrap; gap:.4rem 1.1rem; font-size:.86rem; color:{SLATE}; margin:.1rem 0 .7rem; }}
.legend i {{ display:inline-block; width:13px; height:13px; border-radius:4px; margin-right:6px; vertical-align:-2px; }}

.floor {{ font-weight:800; color:{NAVY}; font-size:1.05rem; margin:.6rem 0 .5rem; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(240px, 1fr)); gap:.9rem; margin-bottom:1rem; }}
.card {{ background:#fff; border-radius:16px; overflow:hidden; box-shadow:0 2px 6px rgba(15,23,42,.07); }}
.card-head {{ padding:.7rem 1rem; display:flex; justify-content:space-between; align-items:center; gap:.5rem; }}
.card-name {{ font-weight:800; font-size:1.02rem; color:#fff; }}
.card-state {{ font-size:.74rem; font-weight:800; padding:3px 10px; border-radius:999px; background:#fff; white-space:nowrap; }}
.card-body {{ padding:.8rem 1rem 1rem; }}
.temp-line {{ display:flex; align-items:baseline; gap:.5rem; flex-wrap:wrap; margin-bottom:.35rem; }}
.temp {{ font-size:2rem; font-weight:800; color:{NAVY}; font-variant-numeric:tabular-nums; }}
.temp small {{ font-size:.95rem; color:{SLATE}; }}
.tag {{ display:inline-block; font-size:.76rem; font-weight:800; padding:3px 10px; border-radius:999px; margin:0 .3rem .3rem 0; }}
.bar {{ height:8px; background:#eef2f7; border-radius:999px; overflow:hidden; margin:.25rem 0 .55rem; }}
.bar div {{ height:100%; border-radius:999px; }}
.small {{ color:{SLATE}; font-size:.84rem; }}
.problem {{ margin-top:.45rem; background:{SOFT['red']}; color:#b91c1c; border-radius:10px; padding:.4rem .65rem; font-size:.82rem; font-weight:800; }}

.notice {{ border-radius:12px; padding:.75rem 1rem; margin-bottom:.5rem; font-size:.93rem; }}
.notice b {{ font-weight:800; }}

.th {{ color:{SLATE}; font-size:.82rem; font-weight:800; padding-bottom:.3rem; border-bottom:2px solid {BORDER}; }}
.cell-name {{ font-weight:800; color:{NAVY}; }}
.cell-sub {{ color:{SLATE}; font-size:.8rem; }}

.stButton button {{ border-radius:10px; font-weight:700; }}
.stButton button[kind="primary"] {{ background:{TEAL}; border-color:{TEAL}; }}
div[data-testid="stButtonGroup"] button {{ font-weight:700; }}
.note {{ color:{SLATE}; font-size:.85rem; margin-top:.5rem; }}

/* Readable status messages in the dark sidebar */
[data-testid="stSidebar"] [data-testid="stAlert"] {{
    border-radius: 10px !important;
    border: 1px solid rgba(255,255,255,.22) !important;
    box-shadow: none !important;
}}
[data-testid="stSidebar"] [data-testid="stAlert"] p,
[data-testid="stSidebar"] [data-testid="stAlert"] span,
[data-testid="stSidebar"] [data-testid="stAlert"] div {{
    color: #ffffff !important;
}}
[data-testid="stSidebar"] [data-testid="stAlert"][kind="error"],
[data-testid="stSidebar"] [data-testid="stAlert"]:has(svg[data-testid="stIconError"]) {{
    background: #7f1d1d !important;
}}
[data-testid="stSidebar"] [data-testid="stAlert"][kind="warning"],
[data-testid="stSidebar"] [data-testid="stAlert"]:has(svg[data-testid="stIconWarning"]) {{
    background: #78350f !important;
}}
[data-testid="stSidebar"] [data-testid="stAlert"][kind="info"],
[data-testid="stSidebar"] [data-testid="stAlert"]:has(svg[data-testid="stIconInfo"]) {{
    background: #164e63 !important;
}}
[data-testid="stSidebar"] [data-testid="stAlert"][kind="success"],
[data-testid="stSidebar"] [data-testid="stAlert"]:has(svg[data-testid="stIconSuccess"]) {{
    background: #14532d !important;
}}
</style>
"""


def apply_style() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(text) -> str:
    return html.escape(str(text))


def tag(text: str, color: str = "grey") -> str:
    return f'<span class="tag" style="color:{STRONG[color]};background:{SOFT[color]}">{esc(text)}</span>'


def pill(text: str, kind: str = "grey") -> str:
    mapping = {
        "ok": "green", "on": "amber", "off": "grey", "high": "red", "medium": "orange", "low": "blue",
        "info": "blue", "accent": "teal",
    }
    return tag(text, mapping.get(kind, kind))


def hero(title: str, subtitle: str | None, chips: list[str], badge: str = "", live: bool = True) -> None:
    chips_html = "".join(f'<div class="chip">{c}</div>' for c in chips)
    dot = f'<span class="live{"" if live else " off"}"></span>'
    badge_html = f'<div class="hero-badge">{esc(badge)}</div>' if badge else ""
    subtitle_html = f'<div class="hero-sub">{esc(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f'<div class="hero"><div class="hero-top"><div><div class="hero-title">{esc(title)}</div>'
        f'{subtitle_html}</div>{badge_html}</div>'
        f'<div class="chips"><div class="chip">{dot}<b>{"Live" if live else "Paused"}</b></div>{chips_html}</div></div>',
        unsafe_allow_html=True,
    )


def kpis(items: list[dict]) -> None:
    cards = []
    for k in items:
        c = k.get("color", "blue")
        unit = f"<small>{esc(k['unit'])}</small>" if k.get("unit") else ""
        foot = f'<div class="kpi-foot">{esc(k["foot"])}</div>' if k.get("foot") else ""
        cards.append(
            f'<div class="kpi" style="background:{SOFT[c]};color:{STRONG[c]}">'
            f'<div class="kpi-label">{esc(k["label"])}</div><div class="kpi-value">{esc(k["value"])}{unit}</div>'
            f'{foot}</div>'
        )
    st.markdown(f'<div class="kpis">{"".join(cards)}</div>', unsafe_allow_html=True)


def legend(items: list[tuple[str, str]]) -> None:
    st.markdown(
        '<div class="legend">' + "".join(f'<span><i style="background:{col}"></i>{esc(t)}</span>' for t, col in items) + "</div>",
        unsafe_allow_html=True,
    )


def notice(title: str, text: str, kind: str = "blue") -> None:
    c = {"ok": "green", "high": "red", "medium": "orange", "info": "blue"}.get(kind, kind)
    st.markdown(
        f'<div class="notice" style="background:{SOFT[c]};color:{STRONG[c]}"><b>{esc(title)}</b> {esc(text)}</div>',
        unsafe_allow_html=True,
    )


def bar(fraction: float, color: str) -> str:
    pct = max(0.0, min(1.0, fraction)) * 100
    return f'<div class="bar"><div style="width:{pct:.0f}%;background:{color}"></div></div>'


def chart_layout(fig, height: int = 340, title: str | None = None, y_title: str | None = None):
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=62 if title else 30, b=16),
        title=dict(
            text=f"<b>{title}</b>",
            font=dict(size=15, color=NAVY),
            x=0,
            xanchor="left",
            xref="paper",
            y=0.985,
            yref="container",
            yanchor="top",
        )
        if title
        else None,
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family="Nunito Sans, system-ui, sans-serif", size=12, color=SLATE),
        legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, font=dict(size=12)),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=BORDER, font=dict(color=NAVY)),
    )
    fig.update_xaxes(showgrid=False, linecolor=BORDER, tickfont=dict(color=SLATE))
    fig.update_yaxes(
        gridcolor="#eef2f7",
        zeroline=False,
        linecolor=BORDER,
        tickfont=dict(color=SLATE),
        title=dict(text=y_title, font=dict(color=SLATE)) if y_title else None,
    )
    return fig