"""Tests for Plotly visualizations."""

from __future__ import annotations

import pandas as pd
import pytest

from app.tools.visualizer import VisualizationError, correlation_heatmap, create_figure


def test_create_figures_from_actual_dataframe_columns() -> None:
    dataframe = pd.DataFrame({"month": ["Jan", "Feb"], "sales": [10, 20]})

    chart = create_figure(dataframe, "bar", x="month", y="sales")
    heatmap = correlation_heatmap(dataframe[["sales"]].assign(cost=[2, 3]).corr())

    assert len(chart.data) == 1
    assert len(heatmap.data) == 1


def test_visualizer_rejects_invalid_column_and_empty_correlation() -> None:
    dataframe = pd.DataFrame({"sales": [10]})
    with pytest.raises(VisualizationError):
        create_figure(dataframe, "histogram", x="missing")
    with pytest.raises(VisualizationError):
        correlation_heatmap(pd.DataFrame())

