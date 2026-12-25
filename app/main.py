"""Single-process Streamlit entry point for Data Analyst Agent."""

from __future__ import annotations

from pathlib import Path
import sys

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from app.config import load_settings
from app.frontend.pages import dashboard, data_explorer, ingestion, web_scraper, sql_workspace, ai_analyst, placeholders
from app.logging_config import configure_logging


def main() -> None:
    """Configure and render the single-process application."""
    runtime_settings = load_settings()
    configure_logging(runtime_settings.log_level)

    st.set_page_config(
        page_title="Data Analyst Agent",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(
        """<style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
        :root { --daa-bg:#0b1020; --daa-panel:#111a2e; --daa-border:#25324a; --daa-muted:#9aa9c1; --daa-accent:#75e0c1; }
        html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
        .stApp { background: radial-gradient(ellipse at 15% 0%, #17253b 0%, #0b1020 48%, #090e1a 100%); }
        [data-testid="stSidebar"] { background:#0c1425; border-right:1px solid var(--daa-border); }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#b7c4d8; }
        h1,h2,h3 { font-family:'Manrope',sans-serif !important; letter-spacing:-.035em; }
        h1 { font-weight:800 !important; }
        [data-testid="stMetric"] { background:rgba(17,26,46,.72); border:1px solid var(--daa-border); padding:16px 18px; border-radius:15px; }
        [data-testid="stMetricValue"] { font-family:'Manrope',sans-serif; }
        .daa-hero { padding:34px 38px 38px; border:1px solid #263852; border-radius:22px; background:linear-gradient(120deg,rgba(25,48,70,.94),rgba(15,25,44,.92)); margin-bottom:24px; }
        .daa-hero h1 { font-size:clamp(2.4rem,5vw,4.1rem); line-height:1.04; margin:.4rem 0 1rem; }
        .daa-hero h1 span { color:var(--daa-accent); }
        .daa-hero p { color:#b5c4d7; font-size:1.05rem; max-width:650px; margin:0; }
        .daa-eyebrow { color:var(--daa-accent); font-size:.75rem; letter-spacing:.18em; font-weight:700; }
        .daa-card { min-height:160px; padding:20px; border:1px solid var(--daa-border); border-radius:17px; background:rgba(17,26,46,.76); }
        .daa-card-icon { font-size:1.5rem; margin-bottom:12px; }
        .daa-card h3 { font-size:1.1rem; margin:0 0 7px; }
        .daa-card p { color:var(--daa-muted); font-size:.9rem; margin:0; }
        .daa-note { background:rgba(117,224,193,.07); border:1px solid rgba(117,224,193,.22); padding:13px 16px; border-radius:12px; color:#c5d7df; margin:10px 0 18px; }
        div.stButton > button[kind="primary"], div.stFormSubmitButton > button[kind="primary"] { background:#75e0c1; color:#07131a; border:0; font-weight:700; }
        div.stButton > button { border-radius:10px; }
        [data-testid="stChatMessage"] { border:1px solid rgba(72,94,125,.25); border-radius:14px; }
        </style>""",
        unsafe_allow_html=True,
    )

    navigation = st.navigation(
        {
            "Workspace": [
                st.Page(dashboard.render, title="Overview", icon="🏠", default=True, url_path="home"),
                st.Page(ingestion.upload_dataset, title="Upload data", icon="📥", url_path="upload"),
                st.Page(data_explorer.render, title="Data explorer", icon="🔎", url_path="explorer"),
                st.Page(ai_analyst.render, title="AI analyst", icon="🤖", url_path="analyst"),
                st.Page(sql_workspace.render, title="SQL workspace", icon="🗃️", url_path="sql"),
            ],
            "Web tools": [
                st.Page(web_scraper.render, title="Web scraper", icon="🌐", url_path="web-scraper"),
                st.Page(ingestion.html_extractor, title="HTML extractor", icon="📄", url_path="html-extractor"),
            ],
            "Application": [
                st.Page(placeholders.reports, title="Reports", icon="📝", url_path="reports"),
            ],
        }
    )
    navigation.run()


if __name__ == "__main__":
    main()
