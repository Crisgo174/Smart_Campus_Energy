from pathlib import Path
import os

os.environ["ADMIN_USERNAME"] = "campus-admin"
os.environ["ADMIN_PASSWORD"] = "test-admin-password"

from streamlit.testing.v1 import AppTest

import replay

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
TEMP_PAGE = "views/temperature_monitor.py"
BUILDING_PAGE = "views/smart_building.py"


def html_text(at) -> str:
    return " ".join(m.value for m in at.markdown)


def temperature_page():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.switch_page(TEMP_PAGE).run()
    return at


def sign_in(at, password="test-admin-password"):
    at.switch_page(BUILDING_PAGE).run()
    at.text_input[0].input("campus-admin")
    at.text_input[1].input(password)
    [b for b in at.button if b.label == "Sign in"][0].click().run()
    return at


def test_campus_dashboard_is_default():
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    text = html_text(at)
    assert "Campus energy overview" in text and "Current demand" in text and "Building and room status" in text
    assert "Remote equipment controls" in text
    assert "Refresh dashboard" not in text
    assert "Simulation timestamp" not in text
    assert "A live operational view of simulated buildings" not in text


def test_no_emoji_in_interface():
    import re
    at = AppTest.from_file(APP, default_timeout=30).run()
    emoji = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿]")
    assert not emoji.search(html_text(at))


def test_admin_sign_in_and_switch_off_unoccupied_lights():
    at = sign_in(AppTest.from_file(APP, default_timeout=30).run())
    assert at.session_state.is_admin
    at.segmented_control(key="section").set_value("Control panel").run()
    assert not at.exception
    [b for b in at.button if b.label == "Turn off lights in empty rooms"][0].click().run()
    assert not at.exception


def test_admin_can_toggle_a_light_in_control_panel():
    at = sign_in(AppTest.from_file(APP, default_timeout=30).run())
    at.segmented_control(key="section").set_value("Control panel").run()
    toggle = [t for t in at.toggle if t.label == "Light on"][0]
    toggle.set_value(not toggle.value).run()
    assert not at.exception


def test_wrong_password_is_rejected():
    at = sign_in(AppTest.from_file(APP, default_timeout=30).run(), "wrong")
    assert not at.session_state["is_admin"] if "is_admin" in at.session_state else True
    assert any("Incorrect password" in e.value for e in at.error)


def test_all_sections_render():
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.switch_page(BUILDING_PAGE).run()
    for section in ["Problems", "Control panel", "Charts", "History", "Rooms"]:
        at.segmented_control(key="section").set_value(section).run()
        assert not at.exception, section


def test_temperature_page_starts_in_simulated_mode():
    at = temperature_page()
    assert not at.exception
    assert at.radio[0].value == "Simulated sensors"
    assert "Simulated time" in html_text(at)


def test_simulated_values_change_on_every_refresh():
    at = temperature_page()
    seen = []
    for _ in range(5):
        at.run()
        latest = at.session_state.stream["history"][-3:]
        seen.append(tuple(r["temperature"] for r in latest))
    assert len(set(seen)) == 5


def test_simulate_fault_button():
    at = temperature_page()
    [b for b in at.button if b.label == "Simulate a fault"][0].click().run()
    assert not at.exception
    assert any(r["fault"] for r in at.session_state.stream["rooms"].values())


def test_replay_mode_works():
    at = temperature_page()
    at.radio[0].set_value("Replay dataset (CSV)").run()
    assert not at.exception
    assert "Dataset row" in html_text(at)


def test_fault_in_data_raises_alerts_and_anomaly():
    at = temperature_page()
    at.radio[0].set_value("Replay dataset (CSV)").run()
    at.session_state.stream = replay.new_state(430)
    for _ in range(30):
        at.run()
    assert not at.exception
    text = html_text(at)
    assert "Computer Lab" in text and ("Above range" in text or "Anomaly" in text or "Sudden change" in text)


def test_energy_intelligence_page_renders():
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.switch_page("views/energy_intelligence.py").run()
    assert not at.exception
    text = html_text(at)
    assert "Energy intelligence" in text
    assert "Predicted demand in 1 hour" in text
    assert "Edge gateway" in text
    assert "Privacy, consent and responsible automation" in text
