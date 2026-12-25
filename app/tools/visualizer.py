
"""Plotly figure builders for actual dataframe columns."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# Professional multi-colour palette
CHART_COLORS = [
    "#3B82F6",  # Blue
    "#8B5CF6",  # Purple
    "#14B8A6",  # Teal
    "#F59E0B",  # Orange
    "#EC4899",  # Pink
    "#22C55E",  # Green
    "#EF4444",  # Red
    "#06B6D4",  # Cyan
    "#A855F7",  # Violet
    "#F97316",  # Deep orange
]


class VisualizationError(ValueError):
    """A user-safe error raised for invalid chart requests."""


def create_figure(
    dataframe: pd.DataFrame,
    chart_type: str,
    *,
    x: str | None = None,
    y: str | None = None,
) -> go.Figure:
    """Create a Plotly figure from validated columns."""

    if dataframe.empty:
        raise VisualizationError("Charts require at least one row of data.")

    _require_column(dataframe, x)

    if y:
        _require_column(dataframe, y)

    if chart_type == "histogram":
        fig = px.histogram(
            dataframe,
            x=x,
            title=f"Distribution of {x}",
            color_discrete_sequence=CHART_COLORS,
        )

    elif chart_type == "bar":
        if y:
            fig = px.bar(
                dataframe,
                x=x,
                y=y,
                title=f"{y} by {x}",
                color=x,
                color_discrete_sequence=CHART_COLORS,
            )
        else:
            counts = (
                dataframe[x]
                .fillna("<missing>")
                .astype(str)
                .value_counts()
                .reset_index()
            )
            counts.columns = [str(x), "count"]

            fig = px.bar(
                counts,
                x=x,
                y="count",
                title=f"Count by {x}",
                color=x,
                color_discrete_sequence=CHART_COLORS,
            )

    elif chart_type == "scatter":
        _require_column(dataframe, y)

        fig = px.scatter(
            dataframe,
            x=x,
            y=y,
            title=f"{y} versus {x}",
            color_discrete_sequence=CHART_COLORS,
        )

    elif chart_type == "box":
        fig = px.box(
            dataframe,
            x=x,
            y=y,
            title=f"Box plot of {y or x}",
            color=x if x else None,
            color_discrete_sequence=CHART_COLORS,
        )

    elif chart_type == "line":
        _require_column(dataframe, y)

        fig = px.line(
            dataframe,
            x=x,
            y=y,
            title=f"{y} over {x}",
            color_discrete_sequence=CHART_COLORS,
        )

    elif chart_type == "pie":
        if y:
            fig = px.pie(
                dataframe,
                names=x,
                values=y,
                title=f"{y} share by {x}",
                color_discrete_sequence=CHART_COLORS,
            )
        else:
            counts = (
                dataframe[x]
                .fillna("<missing>")
                .astype(str)
                .value_counts()
                .reset_index()
            )
            counts.columns = [str(x), "count"]

            fig = px.pie(
                counts,
                names=x,
                values="count",
                title=f"Share by {x}",
                color_discrete_sequence=CHART_COLORS,
            )

    else:
        raise VisualizationError(
            "Choose histogram, bar, scatter, box, line, or pie."
        )

    # Consistent professional chart appearance
    fig.update_layout(
        template="plotly_dark",
        colorway=CHART_COLORS,
        font=dict(family="Arial", size=12),
        title=dict(x=0.02, xanchor="left"),
        margin=dict(l=20, r=20, t=60, b=20),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
    )

    return fig


def correlation_heatmap(correlation: pd.DataFrame) -> go.Figure:
    """Create a heatmap from an already computed correlation matrix."""

    if correlation.empty:
        raise VisualizationError(
            "Correlation requires at least two numerical columns."
        )

    fig = px.imshow(
        correlation,
        text_auto=".2f",
        color_continuous_scale="RdBu_r",
        zmin=-1,
        zmax=1,
        title="Correlation matrix",
    )

    fig.update_layout(template="plotly_dark")

    return fig


def _require_column(
    dataframe: pd.DataFrame,
    column: str | None,
) -> None:
    if not column or column not in dataframe.columns:
        raise VisualizationError("Select a valid x-axis column.")
