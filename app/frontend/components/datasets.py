"""Dataset registry helpers for Streamlit session state."""

from __future__ import annotations

import streamlit as st

from app.services.dataset_registry import DatasetRegistry


def get_registry() -> DatasetRegistry:
    """Return the per-browser-session dataset registry."""
    if "dataset_registry" not in st.session_state:
        st.session_state.dataset_registry = DatasetRegistry()
    return st.session_state.dataset_registry

