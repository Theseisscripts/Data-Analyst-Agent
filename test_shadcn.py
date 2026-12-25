
import streamlit as st
import streamlit_shadcn_ui as ui

st.set_page_config(
    page_title="Shadcn UI Preview",
    layout="wide"
)

st.title("Shadcn UI Preview")

col1, col2, col3 = st.columns(3)

with col1:
    ui.metric_card(
        label="Total Rows",
        value="12,450",
        description="Dataset records",
        key="rows"
    )

with col2:
    ui.metric_card(
        label="Total Columns",
        value="18",
        description="Dataset features",
        key="columns"
    )

with col3:
    ui.metric_card(
        label="Missing Values",
        value="24",
        description="Values requiring attention",
        key="missing"
    )

if ui.button("Test Shadcn", key="test_button"):
    st.success("Shadcn UI is working!")
