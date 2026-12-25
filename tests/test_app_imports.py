"""Import-level smoke tests for the Streamlit app shell."""

from pathlib import Path
import re

from app.frontend.pages import dashboard, data_explorer, web_scraper, sql_workspace, ai_analyst
from app.main import main


def test_app_modules_import() -> None:
    assert callable(main)
    assert callable(dashboard.render)
    assert callable(web_scraper.render)
    assert callable(data_explorer.render)
    assert callable(sql_workspace.render)
    assert callable(ai_analyst.render)


def test_navigation_declares_unique_explicit_paths() -> None:
    source = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text(encoding="utf-8")
    paths = re.findall(r'url_path="([^"]+)"', source)

    assert len(paths) == 8
    assert len(paths) == len(set(paths))
    assert "machine_learning_lab" not in source
