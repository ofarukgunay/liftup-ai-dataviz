"""Render prepared values only. Each trace uses the result's validated plan."""

from collections.abc import Sequence

import pandas as pd
import plotly.graph_objects as go

from src.analytics.models import ComputedResult
from .themes import DEFAULT_PALETTE, update_style


def _points(figure, result):
    data = result.data
    plan, labels = result.plan, result.labels
    if plan.color is not None:
        series = data.groupby("color", sort=False, dropna=False, observed=True)
    else:
        series = [(labels["y"], data)]
    for name, rows in series:
        args = dict(
            x=rows["x"].tolist(), y=rows["y"].tolist(),
            name="(Boş)" if pd.isna(name) else str(name),
            hovertemplate="%{x} · %{y}<extra>%{fullData.name}</extra>",
        )
        if plan.chart_type == "bar":
            figure.add_bar(**args)
        else:
            mode = "lines+markers" if plan.chart_type == "line" else "markers"
            figure.add_scatter(**args, mode=mode, connectgaps=False)
    figure.update_layout(
        xaxis_title=labels["x"], yaxis_title=labels["y"], barmode="group",
        showlegend=plan.color is not None, legend_title_text=labels.get("color"),
    )


def build_chart(
    result: ComputedResult, *, title: str | None = None, palette: Sequence[str] = DEFAULT_PALETTE,
) -> go.Figure:
    """Create an interactive Plotly figure without re-filtering or re-aggregating."""
    figure = go.Figure(layout={"template": "plotly_white", "separators": ",."})
    data = result.data
    if data.empty:
        figure.add_annotation(text="Gösterilecek kayıt yok.", showarrow=False)
    elif result.plan.chart_type == "pie":
        figure.add_pie(
            labels=data["x"].fillna("(Boş)").tolist(), values=data["y"].tolist(),
            customdata=data["share"].tolist(), sort=False,
            texttemplate="%{label} · %{customdata:.1%}",
            hovertemplate="%{label} · %{value} (%{customdata:.1%})<extra></extra>",
        )
    else:
        _points(figure, result)
    if title is None:
        title = f"{result.labels['x']} — {result.labels['y']}"
    return update_style(figure, title=title, palette=palette)
