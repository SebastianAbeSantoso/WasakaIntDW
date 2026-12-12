from __future__ import annotations

import html
import math
from typing import Any

import pandas as pd
import plotly.io as pio
import streamlit as st

PALETTE: dict[str, str] = {
    "paper": "#F3EEEA",
    "stone": "#E8E0DC",
    "ink": "#1E1315",
    "night": "#170C0E",
    "night_surface": "#241618",
    "night_border": "#3B282B",
    "crimson": "#B3122B",
    "crimson_soft": "#E0384F",
    "graphite": "#5A4C4E",
    "taupe": "#8C7B7D",
    "taupe_mid": "#6D5E60",
    "taupe_deep": "#4D3F42",
    "taupe_light": "#B8A3A5",
    "taupe_pale": "#CDB8BA",
    "rule": "#D9CFCB",
    "paper_muted": "#C7B8BA",
}

FONT_SERIF = "'Instrument Serif', Georgia, serif"
FONT_SANS = "'Inter', 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'JetBrains Mono', monospace"

CHART_SEQUENCE: list[str] = [
    PALETTE["ink"],
    PALETTE["crimson"],
    PALETTE["taupe"],
    PALETTE["taupe_deep"],
    PALETTE["taupe_light"],
    PALETTE["graphite"],
    PALETTE["taupe_pale"],
]

PLOTLY_CONFIG: dict[str, Any] = {
    "displayModeBar": False,
}


def fmt_id_number(value: float | int, decimals: int = 0) -> str:
    """Format a number using Indonesian separators (dot thousands, comma decimal)."""
    num = float(value)
    if math.isnan(num):
        return "—"
    sign = "−" if num < 0 else ""
    formatted = f"{abs(num):,.{decimals}f}"
    swapped = formatted.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{sign}{swapped}"


def fmt_idr(value: float | int, decimals: int = 0) -> str:
    """Format an IDR value using Indonesian separators."""
    num = float(value)
    sign = "−" if num < 0 else ""
    return f"{sign}Rp {fmt_id_number(abs(num), decimals=decimals)}"


def fmt_idr_juta(value: float | int, decimals: int = 1, with_unit: bool = True) -> str:
    """Format an IDR value in millions (juta rupiah)."""
    juta = float(value) / 1_000_000.0
    num_str = fmt_id_number(juta, decimals=decimals)
    return f"Rp {num_str} jt" if with_unit else num_str


def fmt_idr_miliar(value: float | int, decimals: int = 2) -> str:
    """Format an IDR value in billions (miliar rupiah)."""
    miliar = float(value) / 1_000_000_000.0
    return f"Rp {fmt_id_number(miliar, decimals=decimals)} miliar"


def fmt_pct(value: float | int, decimals: int = 2) -> str:
    """Format a percentage value with Indonesian comma decimals."""
    return f"{fmt_id_number(value, decimals=decimals)}%"


def register_plotly_template() -> None:
    """Register and activate the editorial 'wasaka' Plotly template."""
    template = {
        "layout": {
            "paper_bgcolor": "rgba(0,0,0,0)",
            "plot_bgcolor": "rgba(0,0,0,0)",
            "font": {
                "family": FONT_SANS,
                "size": 12.5,
                "color": PALETTE["ink"],
            },
            "title": {
                "font": {
                    "family": FONT_SERIF,
                    "size": 24,
                    "color": PALETTE["ink"],
                },
                "x": 0.0,
                "xanchor": "left",
                "pad": {"l": 0, "b": 8},
            },
            "colorway": CHART_SEQUENCE,
            "separators": ",.",
            "hovermode": "closest",
            "hoverlabel": {
                "bgcolor": PALETTE["stone"],
                "bordercolor": PALETTE["rule"],
                "font": {
                    "family": FONT_SANS,
                    "size": 12,
                    "color": PALETTE["ink"],
                },
            },
            "xaxis": {
                "showgrid": False,
                "showline": True,
                "linecolor": PALETTE["rule"],
                "linewidth": 1,
                "zeroline": False,
                "ticks": "",
                "tickfont": {"size": 11.5, "color": PALETTE["graphite"]},
                "title": {"font": {"size": 11.5, "color": PALETTE["graphite"]}},
            },
            "yaxis": {
                "showgrid": True,
                "gridcolor": PALETTE["rule"],
                "gridwidth": 1,
                "showline": False,
                "zeroline": True,
                "zerolinecolor": PALETTE["rule"],
                "zerolinewidth": 1,
                "ticks": "",
                "tickfont": {"size": 11.5, "color": PALETTE["graphite"]},
                "title": {"font": {"size": 11.5, "color": PALETTE["graphite"]}},
            },
            "showlegend": False,
            "legend": {
                "orientation": "h",
                "yanchor": "bottom",
                "y": 1.02,
                "xanchor": "left",
                "x": 0.0,
                "bgcolor": "rgba(0,0,0,0)",
                "font": {"size": 12, "color": PALETTE["graphite"]},
            },
            "margin": {"l": 8, "r": 24, "t": 24, "b": 32},
        }
    }
    pio.templates["wasaka"] = template
    pio.templates.default = "wasaka"


def inject_editorial_styles() -> None:
    """Load minimal scoped CSS for editorial typography, rules, and custom blocks."""
    st.html(
        f"""
        <style>
        .wk-masthead {{
            background: {PALETTE['night']};
            color: {PALETTE['paper']};
            padding: 1.5rem 2rem 1.75rem 2rem;
            border-bottom: 2px solid {PALETTE['crimson']};
            margin-bottom: 1.5rem;
        }}
        .wk-masthead-meta {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            gap: 1rem;
            flex-wrap: wrap;
            padding-bottom: 0.75rem;
            border-bottom: 1px solid {PALETTE['night_border']};
            margin-bottom: 1.15rem;
            font-family: {FONT_SANS};
            font-size: 0.72rem;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: {PALETTE['paper_muted']};
        }}
        .wk-masthead-title {{
            font-family: {FONT_SERIF};
            font-weight: 400;
            font-size: clamp(2.1rem, 3.4vw, 3.05rem);
            line-height: 1.04;
            color: {PALETTE['paper']};
            margin: 0 0 0.55rem 0;
            letter-spacing: -0.01em;
        }}
        .wk-masthead-sub {{
            font-family: {FONT_SANS};
            font-size: 0.9rem;
            line-height: 1.45;
            color: {PALETTE['paper_muted']};
            margin: 0;
            max-width: 72ch;
        }}
        .wk-kicker {{
            font-family: {FONT_SANS};
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: {PALETTE['crimson']};
            margin: 0 0 0.35rem 0;
        }}
        .wk-kicker--dark {{
            color: {PALETTE['crimson_soft']};
        }}
        .wk-headline {{
            font-family: {FONT_SERIF};
            font-weight: 400;
            font-size: clamp(1.65rem, 2.5vw, 2.15rem);
            line-height: 1.1;
            color: {PALETTE['ink']};
            margin: 0 0 0.3rem 0;
            letter-spacing: -0.005em;
        }}
        .wk-headline--sub {{
            font-size: clamp(1.35rem, 1.9vw, 1.65rem);
        }}
        .wk-subtitle {{
            font-family: {FONT_SANS};
            font-size: 0.88rem;
            line-height: 1.45;
            color: {PALETTE['graphite']};
            margin: 0 0 0.75rem 0;
        }}
        .wk-stat {{
            border-left: 2px solid {PALETTE['crimson']};
            padding-left: 0.9rem;
            margin: 0.25rem 0 0.95rem 0;
        }}
        .wk-stat--plain {{
            border-left-color: {PALETTE['rule']};
        }}
        .wk-stat--dark {{
            border-left-color: {PALETTE['crimson_soft']};
        }}
        .wk-stat-num {{
            font-family: {FONT_SERIF};
            font-weight: 400;
            font-size: clamp(1.9rem, 2.65vw, 2.65rem);
            line-height: 0.98;
            color: {PALETTE['ink']};
            margin: 0 0 0.35rem 0;
            overflow-wrap: break-word;
        }}
        .wk-stat-num--accent {{
            color: {PALETTE['crimson']};
        }}
        .wk-stat-num--dark {{
            color: {PALETTE['paper']};
            font-size: clamp(1.65rem, 2.1vw, 2.15rem);
        }}
        .wk-stat-label {{
            font-family: {FONT_SANS};
            font-size: 0.86rem;
            font-weight: 600;
            line-height: 1.3;
            color: {PALETTE['ink']};
            margin: 0;
        }}
        .wk-stat-label--dark {{
            color: {PALETTE['paper']};
            font-weight: 500;
            font-size: 0.8rem;
        }}
        .wk-stat-note {{
            font-family: {FONT_SANS};
            font-size: 0.79rem;
            line-height: 1.4;
            color: {PALETTE['graphite']};
            margin: 0.3rem 0 0 0;
        }}
        .wk-stat-note--dark {{
            color: {PALETTE['paper_muted']};
        }}
        .wk-stat-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
            gap: 1.1rem;
            margin: 0.5rem 0 1.25rem 0;
        }}
        @media (min-width: 820px) {{
            .wk-stat-grid {{
                grid-template-columns: repeat(5, minmax(0, 1fr));
                gap: 1rem;
            }}
        }}
        .wk-rule {{
            border: 0;
            border-top: 1px solid {PALETTE['rule']};
        }}
        .wk-rule--dark {{
            border-top-color: {PALETTE['night_border']};
        }}
        .wk-footnote {{
            font-family: {FONT_SANS};
            font-size: 0.82rem;
            line-height: 1.45;
            color: {PALETTE['graphite']};
            margin: 0.25rem 0 0.5rem 0;
        }}
        .wk-formula-box {{
            background: {PALETTE['stone']};
            padding: 0.9rem 1.05rem;
            border-left: 2px solid {PALETTE['rule']};
            margin-top: 0.75rem;
        }}
        .wk-formula-main {{
            font-family: {FONT_SANS};
            font-size: 0.82rem;
            line-height: 1.4;
            color: {PALETTE['ink']};
            margin: 0 0 0.35rem 0;
        }}
        .wk-formula-sub {{
            font-family: {FONT_SANS};
            font-size: 0.78rem;
            color: {PALETTE['graphite']};
            margin: 0;
        }}
        .wk-notes-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 1.75rem;
            margin: 0.75rem 0 1rem 0;
        }}
        .wk-notes-col {{
            border-top: 1px solid {PALETTE['ink']};
            padding-top: 0.7rem;
        }}
        .wk-notes-title {{
            font-family: {FONT_SANS};
            font-size: 0.88rem;
            font-weight: 600;
            color: {PALETTE['ink']};
            margin: 0 0 0.25rem 0;
        }}
        .wk-notes-body {{
            font-family: {FONT_SANS};
            font-size: 0.84rem;
            line-height: 1.45;
            color: {PALETTE['graphite']};
            margin: 0;
        }}
        .wk-legend-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.75rem 1.25rem;
            margin: 0.2rem 0 0.9rem 0;
            font-family: {FONT_SANS};
            font-size: 0.82rem;
            color: {PALETTE['ink']};
        }}
        .wk-legend-item {{
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
        }}
        .wk-legend-swatch {{
            display: inline-block;
            width: 10px;
            height: 10px;
            flex-shrink: 0;
        }}
        .wk-flow {{
            display: grid;
            grid-template-columns: 1fr;
            gap: 0.5rem;
            margin: 0.5rem 0 1.25rem 0;
        }}
        @media (min-width: 860px) {{
            .wk-flow {{
                grid-template-columns: minmax(0, 1.05fr) auto minmax(0, 1.15fr) auto minmax(0, 3.1fr) auto minmax(0, 1.15fr);
                align-items: stretch;
                gap: 0.4rem;
            }}
        }}
        .wk-flow-node {{
            background: {PALETTE['stone']};
            color: {PALETTE['ink']};
            padding: 0.7rem 0.85rem;
        }}
        .wk-flow-group {{
            border: 1.5px solid {PALETTE['crimson']};
            padding: 0.5rem 0.65rem 0.65rem 0.65rem;
        }}
        .wk-flow-group-title {{
            font-family: {FONT_SANS};
            font-size: 0.72rem;
            font-weight: 600;
            color: {PALETTE['crimson']};
            margin: 0 0 0.45rem 0;
            letter-spacing: 0.03em;
        }}
        .wk-flow-subrow {{
            display: grid;
            grid-template-columns: 1fr;
            gap: 0.4rem;
        }}
        @media (min-width: 600px) {{
            .wk-flow-subrow {{
                grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto minmax(0, 1fr);
                align-items: stretch;
            }}
        }}
        .wk-flow-dark {{
            background: {PALETTE['night']};
            color: {PALETTE['paper']};
            padding: 0.6rem 0.7rem;
        }}
        .wk-flow-arrow {{
            display: flex;
            align-items: center;
            justify-content: center;
            color: {PALETTE['taupe']};
            font-size: 0.9rem;
            padding: 0;
        }}
        .wk-flow-title {{
            font-family: {FONT_SANS};
            font-weight: 600;
            font-size: 0.85rem;
            margin: 0 0 0.2rem 0;
        }}
        .wk-flow-sub {{
            font-family: {FONT_SANS};
            font-size: 0.74rem;
            line-height: 1.32;
            color: {PALETTE['graphite']};
            margin: 0;
        }}
        .wk-flow-dark .wk-flow-sub {{
            color: {PALETTE['paper_muted']};
        }}
        @media (max-width: 859px) {{
            .wk-flow-arrow {{
                display: none;
            }}
        }}
        /* Tab list polish: crisp hairline bottom and Instrument/Inter hierarchy */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 1rem;
            border-bottom: 1px solid {PALETTE['rule']};
        }}
        .stTabs [data-baseweb="tab"] {{
            padding-left: 0;
            padding-right: 0;
            font-size: 0.87rem;
            font-weight: 500;
        }}
        </style>
        """
    )


def render_masthead(
    kicker_left: str,
    kicker_right: str,
    title: str,
    subtitle: str,
) -> None:
    """Render the dark editorial masthead inspired by the deck cover."""
    st.html(
        f"""
        <header class="wk-masthead">
            <div class="wk-masthead-meta">
                <span>{html.escape(kicker_left)}</span>
                <span>{html.escape(kicker_right)}</span>
            </div>
            <h1 class="wk-masthead-title">{html.escape(title)}</h1>
            <p class="wk-masthead-sub">{html.escape(subtitle)}</p>
        </header>
        """
    )


def kicker(text: str, *, dark: bool = False, container: Any = None) -> None:
    """Render a tracked uppercase section kicker."""
    target = container if container is not None else st
    cls = "wk-kicker wk-kicker--dark" if dark else "wk-kicker"
    target.html(f'<div class="{cls}">{html.escape(text)}</div>')


def headline(title: str, subtitle: str | None = None, *, sub: bool = False) -> None:
    """Render a condensed serif finding headline and optional graphite subtitle."""
    cls = "wk-headline wk-headline--sub" if sub else "wk-headline"
    sub_html = f'<p class="wk-subtitle">{html.escape(subtitle)}</p>' if subtitle else ""
    st.html(f'<div class="{cls}">{html.escape(title)}</div>{sub_html}')


def stat_html(
    number: str,
    label: str,
    note: str | None = None,
    *,
    accent_num: bool = False,
    crimson_rule: bool = True,
    dark: bool = False,
) -> str:
    """Build HTML for a single editorial numeral block with vertical rule."""
    box_classes = ["wk-stat"]
    if dark:
        box_classes.append("wk-stat--dark")
    elif not crimson_rule:
        box_classes.append("wk-stat--plain")

    num_classes = ["wk-stat-num"]
    if dark:
        num_classes.append("wk-stat-num--dark")
    elif accent_num:
        num_classes.append("wk-stat-num--accent")

    lbl_cls = "wk-stat-label wk-stat-label--dark" if dark else "wk-stat-label"
    note_cls = "wk-stat-note wk-stat-note--dark" if dark else "wk-stat-note"
    note_html = f'<p class="{note_cls}">{html.escape(note)}</p>' if note else ""

    return (
        f'<div class="{" ".join(box_classes)}">'
        f'<div class="{" ".join(num_classes)}">{html.escape(number)}</div>'
        f'<p class="{lbl_cls}">{html.escape(label)}</p>'
        f"{note_html}"
        f"</div>"
    )


def stat(
    number: str,
    label: str,
    note: str | None = None,
    *,
    accent_num: bool = False,
    crimson_rule: bool = True,
    dark: bool = False,
    container: Any = None,
) -> None:
    """Render a single editorial numeral block."""
    target = container if container is not None else st
    target.html(
        stat_html(
            number,
            label,
            note,
            accent_num=accent_num,
            crimson_rule=crimson_rule,
            dark=dark,
        )
    )


def stat_row(items: list[dict[str, Any]]) -> None:
    """Render a responsive horizontal row of editorial numeral blocks."""
    cards = "".join(
        stat_html(
            item["number"],
            item["label"],
            item.get("note"),
            accent_num=item.get("accent_num", False),
            crimson_rule=item.get("crimson_rule", True),
        )
        for item in items
    )
    st.html(f'<div class="wk-stat-grid">{cards}</div>')


def rule(
    *,
    margin_top: str = "1.1rem",
    margin_bottom: str = "1.1rem",
    dark: bool = False,
    container: Any = None,
) -> None:
    """Render a 1px editorial hairline rule."""
    target = container if container is not None else st
    cls = "wk-rule wk-rule--dark" if dark else "wk-rule"
    target.html(
        f'<hr class="{cls}" style="margin: {margin_top} 0 {margin_bottom} 0;" />'
    )


def footnote(text: str, *, container: Any = None) -> None:
    """Render a quiet graphite explanatory note."""
    target = container if container is not None else st
    target.html(f'<p class="wk-footnote">{html.escape(text)}</p>')


def formula_box(formula_text: str, detail_text: str | None = None) -> None:
    """Render a flat stone-tinted formula box like deck slide 7."""
    sub_html = (
        f'<p class="wk-formula-sub">{html.escape(detail_text)}</p>'
        if detail_text
        else ""
    )
    st.html(
        f"""
        <div class="wk-formula-box">
            <p class="wk-formula-main">{html.escape(formula_text)}</p>
            {sub_html}
        </div>
        """
    )


def two_col_notes(
    left_title: str,
    left_body: str,
    right_title: str,
    right_body: str,
) -> None:
    """Render two editorial notes with top rules like deck slide 11."""
    st.html(
        f"""
        <div class="wk-notes-grid">
            <div class="wk-notes-col">
                <p class="wk-notes-title">{html.escape(left_title)}</p>
                <p class="wk-notes-body">{html.escape(left_body)}</p>
            </div>
            <div class="wk-notes-col">
                <p class="wk-notes-title">{html.escape(right_title)}</p>
                <p class="wk-notes-body">{html.escape(right_body)}</p>
            </div>
        </div>
        """
    )


def currency_legend(items: list[tuple[str, str]]) -> None:
    """Render an inline square-swatch legend for the currency stacked bar."""
    spans = "".join(
        f'<span class="wk-legend-item">'
        f'<span class="wk-legend-swatch" style="background:{html.escape(color)};"></span>'
        f"<span>{html.escape(label)}</span>"
        f"</span>"
        for label, color in items
    )
    st.html(f'<div class="wk-legend-row">{spans}</div>')


def architecture_flow(
    file_count: int,
    mart_view_count: int = 4,
) -> None:
    """Render the Kimball data flow diagram matching deck slide 14."""
    st.html(
        f"""
        <div class="wk-flow">
            <div class="wk-flow-node">
                <div class="wk-flow-title">Sumber</div>
                <p class="wk-flow-sub">{file_count} berkas lokal (CSV &amp; JSON)</p>
            </div>
            <div class="wk-flow-arrow">&rarr;</div>
            <div class="wk-flow-node">
                <div class="wk-flow-title">ETL Python</div>
                <p class="wk-flow-sub">src/etl.py memuat stg, lalu menulis edw</p>
            </div>
            <div class="wk-flow-arrow">&rarr;</div>
            <div class="wk-flow-group">
                <div class="wk-flow-group-title">DuckDB: data/warehouse.duckdb</div>
                <div class="wk-flow-subrow">
                    <div class="wk-flow-dark">
                        <div class="wk-flow-title">stg</div>
                        <p class="wk-flow-sub">Data mentah &amp; karantina</p>
                    </div>
                    <div class="wk-flow-arrow">&rarr;</div>
                    <div class="wk-flow-dark">
                        <div class="wk-flow-title">edw</div>
                        <p class="wk-flow-sub">Star schema (1 fakta, 5 dimensi)</p>
                    </div>
                    <div class="wk-flow-arrow">&rarr;</div>
                    <div class="wk-flow-dark">
                        <div class="wk-flow-title">mart</div>
                        <p class="wk-flow-sub">{mart_view_count} view analitis Q1–Q4</p>
                    </div>
                </div>
            </div>
            <div class="wk-flow-arrow">&rarr;</div>
            <div class="wk-flow-node">
                <div class="wk-flow-title">Streamlit</div>
                <p class="wk-flow-sub">Membaca edw &amp; mart (baca saja)</p>
            </div>
        </div>
        """
    )


def apply_editorial_chart(
    fig: Any,
    *,
    height: int = 330,
    show_legend: bool = False,
    margin: dict[str, int] | None = None,
    hide_x_title: bool = True,
    hide_y_title: bool = False,
) -> Any:
    """Apply consistent editorial layout defaults to a Plotly figure."""
    layout_kwargs: dict[str, Any] = {
        "template": "wasaka",
        "height": height,
        "showlegend": show_legend,
    }
    if margin is not None:
        layout_kwargs["margin"] = margin
    fig.update_layout(**layout_kwargs)
    if hide_x_title:
        fig.update_xaxes(title_text=None)
    if hide_y_title:
        fig.update_yaxes(title_text=None)
    return fig


def label_lines_at_end(
    fig: Any,
    label_map: dict[str, str] | None = None,
    min_gap_ratio: float = 0.08,
    right_margin: int = 92,
) -> Any:
    """Place direct series labels at the right end of line traces without overlap."""
    endpoints: list[dict[str, Any]] = []
    all_y: list[float] = []

    for trace in fig.data:
        xs = list(trace.x) if trace.x is not None else []
        ys = list(trace.y) if trace.y is not None else []
        valid = [
            (x, float(y))
            for x, y in zip(xs, ys)
            if y is not None and not (isinstance(y, float) and math.isnan(y))
        ]
        if not valid:
            continue
        all_y.extend(y for _, y in valid)
        last_x, last_y = valid[-1]
        color = (
            getattr(trace.line, "color", None)
            or getattr(trace.marker, "color", None)
            or PALETTE["ink"]
        )
        raw_name = trace.name or ""
        display_name = label_map.get(raw_name, raw_name) if label_map else raw_name
        endpoints.append(
            {
                "x": last_x,
                "y": last_y,
                "label": display_name,
                "color": color,
            }
        )

    if not endpoints:
        return fig

    y_min = min(all_y)
    y_max = max(all_y)
    y_span = max(y_max - y_min, 1.0)
    min_gap = y_span * min_gap_ratio

    endpoints.sort(key=lambda p: p["y"])
    adj_y = [p["y"] for p in endpoints]
    for i in range(1, len(adj_y)):
        if adj_y[i] - adj_y[i - 1] < min_gap:
            deficit = min_gap - (adj_y[i] - adj_y[i - 1])
            half = deficit / 2.0
            if y_min >= 0 and adj_y[i - 1] - half < 0:
                adj_y[i] = adj_y[i - 1] + min_gap
            else:
                adj_y[i - 1] -= half
                adj_y[i] += half

    for item, y_pos in zip(endpoints, adj_y):
        fig.add_annotation(
            x=item["x"],
            y=y_pos,
            xref="x",
            yref="y",
            text=f"<b>{html.escape(str(item['label']))}</b>",
            showarrow=False,
            xanchor="left",
            yanchor="middle",
            xshift=10,
            font={"family": FONT_SANS, "size": 12, "color": item["color"]},
        )

    cur_margin = fig.layout.margin.to_plotly_json() if fig.layout.margin else {}
    cur_r = cur_margin.get("r") or 24
    fig.update_layout(
        showlegend=False,
        margin={**cur_margin, "r": max(int(cur_r), right_margin)},
    )
    return fig


def style_signed_dataframe(
    df: pd.DataFrame,
    signed_cols: list[str] | None = None,
    status_col: str | None = None,
) -> pd.io.formats.style.Styler:
    """Color negative monetary values crimson and validation status as plain text."""
    styler = df.style

    if signed_cols:
        valid_signed = [c for c in signed_cols if c in df.columns]
        if valid_signed:
            def _color_neg(val: Any) -> str:
                try:
                    if float(val) < 0:
                        return f"color: {PALETTE['crimson']}; font-weight: 500"
                except (TypeError, ValueError):
                    pass
                return ""

            styler = styler.map(_color_neg, subset=valid_signed)

    if status_col and status_col in df.columns:
        def _color_status(val: Any) -> str:
            text = str(val).strip().lower()
            if text in {"gagal", "fail"}:
                return f"color: {PALETTE['crimson']}; font-weight: 600"
            if text in {"lulus", "pass"}:
                return f"color: {PALETTE['ink']}; font-weight: 600"
            return f"color: {PALETTE['graphite']}"

        styler = styler.map(_color_status, subset=[status_col])

    return styler
