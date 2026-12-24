"""Presentation-only changes. These functions never invoke analytics."""

from collections.abc import Sequence

import plotly.graph_objects as go


DEFAULT_PALETTE = ("#204D79", "#008276", "#C56B18", "#74539B", "#B14158", "#55834B")


def update_style(
    figure: go.Figure, *, title: str | None = None, palette: Sequence[str] | None = None,
) -> go.Figure:
    """Update an existing figure in place, retaining its data and series."""
    if title is not None:
        figure.update_layout(title_text=title)
    if palette is not None:
        if isinstance(palette, str) or not palette:
            raise ValueError("Renk paleti en az bir renk içermelidir.")
        for i, trace in enumerate(figure.data):
            color = palette[i % len(palette)]
            if trace.type == "pie":
                trace.marker.colors = [palette[j % len(palette)] for j in range(len(trace.labels))]
            else:
                trace.marker.color = color
                if trace.type == "scatter":
                    trace.line.color = color
    return figure
