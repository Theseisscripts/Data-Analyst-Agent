"""Small shared UI helpers."""

from __future__ import annotations

import streamlit as st


def phase_notice(feature: str, phase: int) -> None:
    """Clearly communicate that a later phase owns a feature."""
    st.info(f"{feature} is planned for Phase {phase}. This page is available now as a navigation preview.")

