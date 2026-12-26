import streamlit as st

from building import Building


@st.cache_resource
def get_building() -> Building:
    """Return the shared building simulation used by all dashboard pages."""
    return Building()
