import json
import pathlib
import sys
from datetime import date

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import config
from query_builder import CURRENCY_GROUP_KEY, DIMENSIONS, MEASURES, build_query
import theme

st.set_page_config(
    page_title="Wasaka Interactive · Data Warehouse Pendapatan",
    layout="wide",
)

theme.register_plotly_template()


@st.cache_resource
def get_connection():
    if not config.DB_PATH.exists():
        src_dir = str(ROOT_DIR / "src")
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)
        import etl

        etl.run_etl()
    return duckdb.connect(str(config.DB_PATH), read_only=True)


def load_options(con):
    min_d, max_d = con.execute(
        """
        SELECT MIN(d.full_date), MAX(d.full_date)
        FROM edw.fact_revenue_event f
        INNER JOIN edw.dim_date d ON f.date_key = d.date_key
        """
    ).fetchone()
    return {
        "min_date": min_d,
        "max_date": max_d,
        "streams": [
            r[0]
            for r in con.execute(
                "SELECT revenue_stream_name FROM edw.dim_revenue_stream ORDER BY revenue_stream_key"
            ).fetchall()
        ],
        "platforms": [
            r[0]
            for r in con.execute(
                "SELECT platform_name FROM edw.dim_platform ORDER BY platform_key"
            ).fetchall()
        ],
        "projects": [
            r[0]
            for r in con.execute(
                "SELECT project_name FROM edw.dim_project ORDER BY project_key"
            ).fetchall()
        ],
        "production_fields": [
            r[0]
            for r in con.execute(
                "SELECT DISTINCT production_field FROM edw.dim_project ORDER BY production_field"
            ).fetchall()
        ],
        "currencies": [
            r[0]
            for r in con.execute(
                "SELECT currency_code FROM edw.dim_currency ORDER BY currency_key"
            ).fetchall()
        ],
        "event_types": [
            "SALE",
            "TIP",
            "FEE_REVERSAL",
            "PLATFORM_FEE",
            "PROCESSING_FEE",
            "REFUND",
        ],
    }


MONTHS_ID = {
    1: "Jan",
    2: "Feb",
    3: "Mar",
    4: "Apr",
    5: "Mei",
    6: "Jun",
    7: "Jul",
    8: "Agu",
    9: "Sep",
    10: "Okt",
    11: "Nov",
    12: "Des",
}


def _format_month_range(min_d: date, max_d: date) -> str:
    return f"{MONTHS_ID[min_d.month]} {min_d.year} – {MONTHS_ID[max_d.month]} {max_d.year}"


def _month_ticks(month_series: pd.Series) -> tuple[list[pd.Timestamp], list[str]]:
    unique_months = sorted(pd.to_datetime(month_series.unique()))
    if not unique_months:
        return [], []
    selected = [dt for dt in unique_months if dt.month in (1, 7)]
    if unique_months[0] not in selected:
        selected.insert(0, unique_months[0])
    if unique_months[-1] not in selected:
        selected.append(unique_months[-1])
    labels = [f"{MONTHS_ID[dt.month]} {str(dt.year)[2:]}" for dt in selected]
    return selected, labels


def _column_fmt(raw_fmt: str) -> str:
    if raw_fmt == "Rp %.0f":
        return "Rp %,.0f"
    if raw_fmt == "%d":
        return "%,d"
    return raw_fmt


def render_sidebar(con, period_label: str) -> None:
    with st.sidebar:
        theme.kicker("Ringkasan gudang data", dark=True, container=st.sidebar)
        kpi_row = con.execute(
            """
            SELECT
                COUNT(*),
                COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'SALE'), 0),
                COALESCE(SUM(amount_idr), 0)
            FROM edw.fact_revenue_event
            """
        ).fetchone()

        theme.stat(
            theme.fmt_id_number(kpi_row[0]),
            "Peristiwa fakta tervalidasi",
            f"Periode {period_label}",
            dark=True,
            container=st.sidebar,
        )
        theme.stat(
            theme.fmt_idr_miliar(kpi_row[1]),
            "Penjualan kotor (IDR)",
            theme.fmt_idr(kpi_row[1]),
            dark=True,
            container=st.sidebar,
        )
        theme.stat(
            theme.fmt_idr_miliar(kpi_row[2]),
            "Pendapatan bersih (IDR)",
            theme.fmt_idr(kpi_row[2]),
            dark=True,
            container=st.sidebar,
        )

        theme.rule(margin_top="0.6rem", margin_bottom="0.9rem", dark=True, container=st.sidebar)
        st.caption(
            "Skema bintang: 1 tabel fakta (`fact_revenue_event`) dan 5 dimensi "
            "(`date`, `revenue_stream`, `platform`, `project`, `currency`). Mode baca saja."
        )
        if st.button("Muat ulang koneksi", width="stretch"):
            st.cache_resource.clear()
            st.rerun()


def render_overview(con, period_label: str) -> None:
    row = con.execute(
        """
        SELECT
            COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'SALE'), 0) AS gross_sales,
            COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'TIP'), 0) AS tips,
            COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'PLATFORM_FEE'), 0) AS platform_fees,
            COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'PROCESSING_FEE'), 0) AS processing_fees,
            COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'REFUND'), 0) AS refunds,
            COALESCE(SUM(amount_idr) FILTER (WHERE event_type = 'FEE_REVERSAL'), 0) AS fee_reversals,
            COALESCE(SUM(amount_idr), 0) AS net_revenue
        FROM edw.fact_revenue_event
        """
    ).fetchone()

    gross, tips, pfee, prcfee, refund, feerev, net = [float(v) for v in row]
    leakage_idr = -(pfee + prcfee + refund + feerev)
    leakage_pct = (leakage_idr * 100.0 / gross) if gross > 0 else 0.0

    theme.kicker("Ikhtisar aliran nilai")
    theme.headline(
        f"Penjualan kotor {theme.fmt_idr_miliar(gross)} menghasilkan pendapatan bersih {theme.fmt_idr_miliar(net)}",
        f"Juta rupiah, {period_label}",
    )

    col_chart, col_stat = st.columns([2.25, 1], gap="large")
    with col_chart:
        steps_x = [
            "Penjualan<br>kotor",
            "Tip",
            "Potongan<br>platform",
            "Biaya<br>proses",
            "Refund",
            "Pembalikan<br>potongan",
            "Bersih",
        ]
        vals_m = [
            gross / 1e6,
            tips / 1e6,
            pfee / 1e6,
            prcfee / 1e6,
            refund / 1e6,
            feerev / 1e6,
            net / 1e6,
        ]
        labels = [
            theme.fmt_id_number(vals_m[0], 1),
            f"+{theme.fmt_id_number(vals_m[1], 1)}",
            theme.fmt_id_number(vals_m[2], 1),
            theme.fmt_id_number(vals_m[3], 1),
            theme.fmt_id_number(vals_m[4], 1),
            f"+{theme.fmt_id_number(vals_m[5], 1)}",
            theme.fmt_id_number(vals_m[6], 1),
        ]

        fig = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=[
                    "absolute",
                    "relative",
                    "relative",
                    "relative",
                    "relative",
                    "relative",
                    "total",
                ],
                x=steps_x,
                y=[vals_m[0], vals_m[1], vals_m[2], vals_m[3], vals_m[4], vals_m[5], 0],
                text=labels,
                textposition="outside",
                textfont={"family": theme.FONT_SANS, "size": 12, "color": theme.PALETTE["ink"]},
                cliponaxis=False,
                connector={"line": {"color": theme.PALETTE["rule"], "width": 1}},
                totals={"marker": {"color": theme.PALETTE["ink"]}},
                increasing={"marker": {"color": theme.PALETTE["taupe"]}},
                decreasing={"marker": {"color": theme.PALETTE["crimson"]}},
                hovertemplate="%{x}<br>%{text} jt IDR<extra></extra>",
            )
        )
        theme.apply_editorial_chart(
            fig,
            height=300,
            margin={"l": 8, "r": 12, "t": 28, "b": 42},
        )
        y_top = max(vals_m[0] + vals_m[1], vals_m[0]) * 1.16
        fig.update_yaxes(
            visible=False,
            range=[0, y_top],
        )
        fig.update_xaxes(showline=False, tickfont={"size": 11.5, "color": theme.PALETTE["ink"]})
        st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG)

    with col_stat:
        st.space("small")
        theme.stat(
            theme.fmt_pct(leakage_pct),
            "leakage total dari penjualan kotor",
            accent_num=True,
        )
        theme.formula_box(
            "(potongan + biaya proses + refund − pembalikan) ÷ penjualan kotor",
            f"{theme.fmt_idr_juta(leakage_idr)} ÷ {theme.fmt_idr_juta(gross)}",
        )


def render_query_builder_tab(con, opts) -> None:
    theme.kicker("Eksplorasi mandiri")
    theme.headline(
        "Pembuat kueri tanpa SQL",
        "Pilih pengelompokan, metrik, dan filter. SQL disusun dari daftar kolom tetap dengan parameter terikat.",
    )

    theme.kicker("Kelompokkan & metrik")
    col_g1, col_g2 = st.columns([3, 2], gap="large")
    with col_g1:
        selected_dims = st.multiselect(
            "Kelompokkan berdasarkan (0 sampai 3 atribut):",
            options=list(DIMENSIONS.keys()),
            default=["Aliran Pendapatan", "Platform"],
            max_selections=3,
        )
    has_currency = CURRENCY_GROUP_KEY in selected_dims
    available_measures = [
        key
        for key, spec in MEASURES.items()
        if (not spec["needs_currency"]) or has_currency
    ]
    default_measures = [
        "Penjualan Kotor (IDR)",
        "Pendapatan Bersih (IDR)",
        "Kebocoran Biaya & Refund (%)",
    ]
    with col_g2:
        selected_measures = st.multiselect(
            "Metrik yang dihitung:",
            options=available_measures,
            default=[m for m in default_measures if m in available_measures],
        )

    if has_currency:
        theme.footnote(
            "Pengelompokan Mata Uang aktif — metrik nilai mata uang asal dan rata-rata kurs kini tersedia."
        )
    else:
        theme.footnote(
            "Tambahkan Mata Uang ke pengelompokan untuk menampilkan nilai mata uang asal atau rata-rata kurs (mencegah penjumlahan lintas mata uang)."
        )

    with st.expander("Filter data (opsional)", expanded=False):
        f1, f2, f3 = st.columns(3)
        with f1:
            date_range = st.date_input(
                "Rentang tanggal:",
                value=(opts["min_date"], opts["max_date"]),
                min_value=date(2025, 1, 1),
                max_value=date(2026, 12, 31),
            )
            f_streams = st.multiselect("Aliran Pendapatan:", opts["streams"])
        with f2:
            f_platforms = st.multiselect("Platform:", opts["platforms"])
            f_fields = st.multiselect("Bidang Produksi:", opts["production_fields"])
        with f3:
            f_projects = st.multiselect("Proyek:", opts["projects"])
            f_currencies = st.multiselect("Mata Uang:", opts["currencies"])
            f_events = st.multiselect("Jenis Peristiwa:", opts["event_types"])

    s1, s2, s3 = st.columns([2, 1.3, 1], gap="medium")
    with s1:
        sort_measure = st.selectbox(
            "Urutkan menurut:",
            options=selected_measures if selected_measures else available_measures[:1],
        )
    with s2:
        sort_dir = st.radio(
            "Urutan:",
            ["Menurun (DESC)", "Menaik (ASC)"],
            horizontal=True,
        )
    with s3:
        limit_n = st.number_input(
            "Batas baris:",
            min_value=5,
            max_value=500,
            value=50,
            step=5,
        )

    theme.rule(margin_top="1rem", margin_bottom="1.25rem")

    if not selected_measures:
        st.warning("Pilih minimal satu metrik untuk menjalankan kueri.")
        return

    start_d = (
        date_range[0]
        if isinstance(date_range, (list, tuple)) and len(date_range) >= 1
        else opts["min_date"]
    )
    end_d = (
        date_range[1]
        if isinstance(date_range, (list, tuple)) and len(date_range) >= 2
        else start_d
    )

    sql_query, sql_params = build_query(
        selected_measures=selected_measures,
        selected_dimensions=selected_dims,
        start_date=start_d,
        end_date=end_d,
        filters={
            "streams": f_streams,
            "platforms": f_platforms,
            "projects": f_projects,
            "production_fields": f_fields,
            "currencies": f_currencies,
            "event_types": f_events,
        },
        sort_by_measure=sort_measure,
        sort_desc=sort_dir.startswith("Menurun"),
        limit_n=int(limit_n),
    )

    res_df = con.execute(sql_query, sql_params).df()

    if res_df.empty:
        theme.footnote("Tidak ada baris yang cocok dengan filter tersebut.")
    else:
        col_cfg = {}
        signed_cols = []
        for m_key in selected_measures:
            spec = MEASURES[m_key]
            col_cfg[spec["alias"]] = st.column_config.NumberColumn(
                m_key,
                format=_column_fmt(spec["fmt"]),
            )
            if "IDR" in m_key or "Asal" in m_key:
                signed_cols.append(spec["alias"])

        for d_key in selected_dims:
            d_spec = DIMENSIONS[d_key]
            col_cfg[d_spec["alias"]] = st.column_config.TextColumn(d_key)

        styled_res = theme.style_signed_dataframe(res_df, signed_cols=signed_cols)
        st.dataframe(styled_res, width="stretch", hide_index=True, column_config=col_cfg)

        if selected_dims:
            first_dim = DIMENSIONS[selected_dims[0]]
            primary_measure = MEASURES[selected_measures[0]]
            color_col = (
                DIMENSIONS[selected_dims[1]]["alias"]
                if len(selected_dims) >= 2
                else None
            )
            chart_df = (
                res_df.sort_values(first_dim["alias"])
                if first_dim["is_time"]
                else res_df
            )

            theme.headline(
                f"{selected_measures[0]} menurut {selected_dims[0].lower()}",
                f"Menampilkan {len(chart_df)} kelompok teratas",
                sub=True,
            )

            chart_labels = {
                first_dim["alias"]: selected_dims[0],
                primary_measure["alias"]: selected_measures[0],
            }
            if color_col is not None:
                chart_labels[color_col] = selected_dims[1]

            if first_dim["is_time"]:
                fig = px.line(
                    chart_df,
                    x=first_dim["alias"],
                    y=primary_measure["alias"],
                    color=color_col,
                    markers=True,
                    labels=chart_labels,
                    color_discrete_sequence=theme.CHART_SEQUENCE,
                )
                if color_col is None:
                    fig.update_traces(line={"color": theme.PALETTE["ink"], "width": 2.2})
                n_series = len(fig.data)
                theme.apply_editorial_chart(
                    fig,
                    height=340,
                    show_legend=(n_series > 5),
                )
                fig.update_layout(legend_title_text="")
                if 1 < n_series <= 5:
                    theme.label_lines_at_end(fig)
            else:
                fig = px.bar(
                    chart_df,
                    x=first_dim["alias"],
                    y=primary_measure["alias"],
                    color=color_col,
                    barmode="group",
                    labels=chart_labels,
                    color_discrete_sequence=theme.CHART_SEQUENCE,
                )
                if color_col is None:
                    vals = chart_df[primary_measure["alias"]].tolist()
                    bar_colors = [
                        theme.PALETTE["crimson"] if float(v) < 0 else theme.PALETTE["ink"]
                        for v in vals
                    ]
                    fig.update_traces(marker_color=bar_colors)
                theme.apply_editorial_chart(
                    fig,
                    height=340,
                    show_legend=(color_col is not None),
                )
                fig.update_layout(legend_title_text="")
            st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG)

        st.download_button(
            label="Unduh CSV",
            data=res_df.to_csv(index=False).encode("utf-8"),
            file_name="wasaka_dw_query_result.csv",
            mime="text/csv",
        )

    with st.expander("Lihat SQL yang dijalankan"):
        st.code(sql_query, language="sql")
        if sql_params:
            st.write(f"Parameter: `{sql_params}`")
        st.caption(
            "`edw.v_fact_enriched` menggabungkan `edw.fact_revenue_event` dengan `dim_date`, `dim_revenue_stream`, `dim_platform`, `dim_project`, dan `dim_currency`."
        )


def _render_q1(con) -> None:
    sql_q1 = """
        SELECT
            year_month,
            revenue_stream_name,
            SUM(gross_sales_idr) AS gross_sales_idr,
            SUM(tips_idr) AS tips_idr,
            SUM(net_revenue_idr) AS net_revenue_idr,
            SUM(event_count) AS event_count
        FROM mart.v_revenue_monthly
        GROUP BY year_month, revenue_stream_name
        ORDER BY year_month ASC, revenue_stream_name ASC;
    """
    df_q1 = con.execute(sql_q1).df()

    stream_totals = (
        df_q1.groupby("revenue_stream_name", as_index=False)["net_revenue_idr"]
        .sum()
        .sort_values("net_revenue_idr", ascending=False)
    )
    total_net = float(stream_totals["net_revenue_idr"].sum()) or 1.0
    top_row = stream_totals.iloc[0]
    top_name = str(top_row["revenue_stream_name"])
    top_share = float(top_row["net_revenue_idr"]) * 100.0 / total_net

    other_parts = [
        f"{r['revenue_stream_name'].replace('Penjualan ', '')} {theme.fmt_pct(float(r['net_revenue_idr']) * 100.0 / total_net)}"
        for _, r in stream_totals.iloc[1:].iterrows()
    ]
    top_monthly = df_q1[df_q1["revenue_stream_name"] == top_name]["net_revenue_idr"] / 1e6

    headline_text = (
        "Q1: komisi menopang pendapatan bersih setiap bulan"
        if top_name == "Komisi Klien"
        else f"Q1: {top_name.lower()} menopang pendapatan bersih setiap bulan"
    )
    theme.headline(headline_text, "Pendapatan bersih per aliran, juta rupiah")

    col_chart, col_stat = st.columns([2.15, 1], gap="large")
    with col_chart:
        plot_df = df_q1.copy()
        plot_df["month_dt"] = pd.to_datetime(plot_df["year_month"] + "-01")
        plot_df["net_juta"] = plot_df["net_revenue_idr"] / 1e6

        style_map = {
            "Komisi Klien": ("Komisi", theme.PALETTE["crimson"], 2.6),
            "Penjualan Gim Video": ("Gim", theme.PALETTE["ink"], 2.0),
            "Penjualan Aset Digital": ("Aset", theme.PALETTE["taupe"], 1.8),
        }

        fig = go.Figure()
        for stream_name, (short_lbl, color, width) in style_map.items():
            sub = plot_df[plot_df["revenue_stream_name"] == stream_name].sort_values("month_dt")
            if sub.empty:
                continue
            fig.add_trace(
                go.Scatter(
                    x=sub["month_dt"],
                    y=sub["net_juta"],
                    mode="lines",
                    name=short_lbl,
                    line={"color": color, "width": width},
                    hovertemplate=f"{short_lbl} · %{{x|%b %Y}}<br>Rp %{{y:,.1f}} jt<extra></extra>",
                )
            )

        theme.apply_editorial_chart(
            fig,
            height=330,
            show_legend=False,
            margin={"l": 12, "r": 84, "t": 16, "b": 34},
        )
        tick_vals, tick_texts = _month_ticks(plot_df["month_dt"])
        fig.update_xaxes(tickvals=tick_vals, ticktext=tick_texts, tickangle=0)
        fig.update_yaxes(rangemode="tozero", tickformat=",.0f")
        theme.label_lines_at_end(fig, min_gap_ratio=0.085, right_margin=84)
        st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG)

    with col_stat:
        st.space("small")
        theme.stat(
            theme.fmt_pct(top_share),
            f"pendapatan bersih dari {top_name.lower()}",
            f"{', '.join(other_parts)}. "
            f"{top_name.split()[0]} bergerak antara Rp {theme.fmt_id_number(top_monthly.min(), 0)} "
            f"dan {theme.fmt_id_number(top_monthly.max(), 0)} juta per bulan.",
            accent_num=True,
        )
        theme.footnote(
            "Penjualan gim melonjak saat periode diskon Juni–Juli dan November–Desember, sementara komisi lebih merata tiap bulan."
        )

    with st.expander("Rincian bulanan per aliran"):
        st.dataframe(
            df_q1,
            width="stretch",
            hide_index=True,
            column_config={
                "year_month": st.column_config.TextColumn("Bulan"),
                "revenue_stream_name": st.column_config.TextColumn("Aliran Pendapatan"),
                "gross_sales_idr": st.column_config.NumberColumn("Penjualan Kotor", format="Rp %,.0f"),
                "tips_idr": st.column_config.NumberColumn("Tip", format="Rp %,.0f"),
                "net_revenue_idr": st.column_config.NumberColumn("Pendapatan Bersih", format="Rp %,.0f"),
                "event_count": st.column_config.NumberColumn("Peristiwa", format="%,d"),
            },
        )
    with st.expander("Lihat SQL Q1"):
        st.code(sql_q1.strip(), language="sql")


def _render_q2(con, period_label: str) -> None:
    sql_q2 = """
        SELECT
            project_code,
            project_name,
            production_field,
            revenue_stream_name,
            gross_sales_idr,
            tips_idr,
            net_leakage_idr,
            net_revenue_idr,
            leakage_pct,
            sale_count
        FROM mart.v_project_performance
        ORDER BY net_revenue_idr DESC;
    """
    df_q2 = con.execute(sql_q2).df()

    df_field = (
        df_q2.groupby("production_field", as_index=False)[
            ["gross_sales_idr", "net_revenue_idr", "net_leakage_idr"]
        ]
        .sum()
    )
    df_field["leakage_pct"] = (
        df_field["net_leakage_idr"] * 100.0 / df_field["gross_sales_idr"].where(df_field["gross_sales_idr"] > 0)
    ).fillna(0.0).round(2)

    top_field_row = df_field.sort_values("net_revenue_idr", ascending=False).iloc[0]
    max_leak_row = df_field.sort_values("leakage_pct", ascending=False).iloc[0]
    top_proj_row = df_q2.iloc[0]

    theme.headline(
        f"Q2: bidang {top_field_row['production_field']} menghasilkan paling banyak",
        f"Pendapatan bersih per bidang produksi, {period_label}",
    )

    col_chart, col_stat = st.columns([2.35, 1], gap="large")
    with col_chart:
        plot_field = df_field.sort_values("net_revenue_idr", ascending=True).copy()
        plot_field["net_m"] = plot_field["net_revenue_idr"] / 1e6

        max_leak_field = str(max_leak_row["production_field"])
        colors = [
            theme.PALETTE["crimson"] if f == max_leak_field else theme.PALETTE["ink"]
            for f in plot_field["production_field"]
        ]
        bar_texts = []
        for _, r in plot_field.iterrows():
            net_str = theme.fmt_idr_juta(r["net_revenue_idr"])
            leak_str = f"leakage {theme.fmt_pct(r['leakage_pct'])}"
            if r["production_field"] == max_leak_field:
                bar_texts.append(
                    f"<span style='color:{theme.PALETTE['crimson']}'><b>{net_str}</b>  {leak_str}</span>"
                )
            else:
                bar_texts.append(
                    f"<b>{net_str}</b>  <span style='color:{theme.PALETTE['graphite']}'>{leak_str}</span>"
                )

        fig = go.Figure(
            go.Bar(
                x=plot_field["net_m"],
                y=plot_field["production_field"],
                orientation="h",
                marker={"color": colors},
                width=0.58,
                text=bar_texts,
                textposition="outside",
                textfont={"family": theme.FONT_SANS, "size": 11.5, "color": theme.PALETTE["ink"]},
                cliponaxis=False,
                hovertemplate="%{y}<br>Pendapatan bersih: Rp %{x:,.1f} jt<extra></extra>",
            )
        )
        theme.apply_editorial_chart(
            fig,
            height=330,
            margin={"l": 8, "r": 16, "t": 12, "b": 16},
        )
        fig.update_xaxes(
            visible=False,
            range=[0, float(plot_field["net_m"].max()) * 2.25],
        )
        fig.update_yaxes(
            automargin=True,
            showgrid=False,
            zeroline=False,
            tickfont={"size": 12.5, "color": theme.PALETTE["ink"]},
        )
        st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG)

    with col_stat:
        st.space("small")
        theme.stat(
            theme.fmt_idr_juta(top_proj_row["net_revenue_idr"]),
            f"proyek tertinggi: {top_proj_row['project_name']} ({top_proj_row['project_code']})",
            accent_num=False,
        )
        theme.stat(
            theme.fmt_pct(max_leak_row["leakage_pct"]),
            f"leakage tertinggi pada {max_leak_field}",
            "Dipicu potongan standar platform distribusi gim (30% di Steam).",
            accent_num=True,
        )

    with st.expander(f"Rincian per proyek ({len(df_q2)} proyek)"):
        plot_proj = df_q2.sort_values("net_revenue_idr", ascending=True).copy()
        plot_proj["net_m"] = plot_proj["net_revenue_idr"] / 1e6
        proj_colors = [
            theme.PALETTE["crimson"]
            if str(f) == max_leak_field
            else theme.PALETTE["ink"]
            for f in plot_proj["production_field"]
        ]
        proj_labels = [
            f"<b>{theme.fmt_idr_juta(r['net_revenue_idr'])}</b>  "
            f"<span style='color:{theme.PALETTE['graphite']}'>{theme.fmt_pct(r['leakage_pct'])}</span>"
            for _, r in plot_proj.iterrows()
        ]
        fig_proj = go.Figure(
            go.Bar(
                x=plot_proj["net_m"],
                y=plot_proj["project_name"],
                orientation="h",
                marker={"color": proj_colors},
                width=0.62,
                text=proj_labels,
                textposition="outside",
                textfont={"family": theme.FONT_SANS, "size": 11.5, "color": theme.PALETTE["ink"]},
                cliponaxis=False,
                hovertemplate="%{y}<br>Bersih: Rp %{x:,.1f} jt<extra></extra>",
            )
        )
        theme.apply_editorial_chart(
            fig_proj,
            height=410,
            margin={"l": 12, "r": 24, "t": 12, "b": 16},
        )
        fig_proj.update_xaxes(visible=False, range=[0, float(plot_proj["net_m"].max()) * 1.62])
        fig_proj.update_yaxes(
            automargin=True,
            showgrid=False,
            zeroline=False,
            tickfont={"size": 12, "color": theme.PALETTE["ink"]},
        )
        st.plotly_chart(fig_proj, width="stretch", config=theme.PLOTLY_CONFIG)

        st.dataframe(
            df_q2,
            width="stretch",
            hide_index=True,
            column_config={
                "project_code": st.column_config.TextColumn("Kode"),
                "project_name": st.column_config.TextColumn("Proyek"),
                "production_field": st.column_config.TextColumn("Bidang Produksi"),
                "revenue_stream_name": st.column_config.TextColumn("Aliran"),
                "gross_sales_idr": st.column_config.NumberColumn("Penjualan Kotor", format="Rp %,.0f"),
                "tips_idr": st.column_config.NumberColumn("Tip", format="Rp %,.0f"),
                "net_leakage_idr": st.column_config.NumberColumn("Leakage (IDR)", format="Rp %,.0f"),
                "net_revenue_idr": st.column_config.NumberColumn("Pendapatan Bersih", format="Rp %,.0f"),
                "leakage_pct": st.column_config.NumberColumn("Leakage (%)", format="%.2f%%"),
                "sale_count": st.column_config.NumberColumn("Transaksi", format="%,d"),
            },
        )

    with st.expander("Lihat SQL Q2"):
        st.code(sql_q2.strip(), language="sql")


def _render_q3(con) -> None:
    sql_q3 = """
        SELECT
            platform_name,
            SUM(gross_sales_idr) AS gross_sales_idr,
            SUM(tips_idr) AS tips_idr,
            SUM(platform_fees_idr) AS platform_fees_idr,
            SUM(processing_fees_idr) AS processing_fees_idr,
            SUM(refunds_idr) AS refunds_idr,
            SUM(fee_reversals_idr) AS fee_reversals_idr,
            SUM(net_leakage_idr) AS net_leakage_idr,
            SUM(net_revenue_idr) AS net_revenue_idr,
            ROUND(
                SUM(net_leakage_idr) * 100.0 / NULLIF(SUM(gross_sales_idr), 0),
                2
            ) AS leakage_pct
        FROM mart.v_fee_refund_leakage
        GROUP BY platform_name
        ORDER BY leakage_pct DESC;
    """
    df_q3 = con.execute(sql_q3).df()

    non_steam = df_q3[df_q3["platform_name"] != "Steam"].sort_values("leakage_pct", ascending=False)
    hi_comm = non_steam.iloc[0]
    lo_comm = non_steam.iloc[-1]
    mid_comm = non_steam[non_steam["platform_name"] == "VGen"]
    vgen_pct = float(mid_comm.iloc[0]["leakage_pct"]) if not mid_comm.empty else float(non_steam.iloc[-2]["leakage_pct"])

    hi_name = str(hi_comm["platform_name"])
    hi_pct = float(hi_comm["leakage_pct"])
    lo_pct = float(lo_comm["leakage_pct"])
    diff_vgen = hi_pct - vgen_pct
    diff_lo = hi_pct - lo_pct

    theme.headline(
        f"Q3: leakage {hi_name} lebih tinggi daripada {lo_comm['platform_name']}",
        "Leakage total per platform, bukan tarif komisi platform: potongan, biaya proses, dan refund dikurangi pembalikan, dibagi penjualan kotor.",
    )

    col_chart, col_stat = st.columns([2.35, 1], gap="large")
    with col_chart:
        plot_q3 = df_q3.sort_values("leakage_pct", ascending=True).copy()
        colors = []
        labels = []
        for _, r in plot_q3.iterrows():
            pname = str(r["platform_name"])
            pct_str = theme.fmt_pct(r["leakage_pct"])
            if pname == "Steam":
                colors.append(theme.PALETTE["taupe_light"])
                labels.append(
                    f"<b>{pct_str}</b>  <span style='color:{theme.PALETTE['graphite']}'>potongan gim 30%</span>"
                )
            elif pname == hi_name:
                colors.append(theme.PALETTE["crimson"])
                labels.append(f"<span style='color:{theme.PALETTE['crimson']}'><b>{pct_str}</b></span>")
            else:
                colors.append(theme.PALETTE["ink"])
                labels.append(f"<b>{pct_str}</b>")

        fig = go.Figure(
            go.Bar(
                x=plot_q3["leakage_pct"],
                y=plot_q3["platform_name"],
                orientation="h",
                marker={"color": colors},
                width=0.52,
                text=labels,
                textposition="outside",
                textfont={"family": theme.FONT_SANS, "size": 11.5, "color": theme.PALETTE["ink"]},
                cliponaxis=False,
                hovertemplate="%{y}<br>Leakage: %{x:.2f}%<extra></extra>",
            )
        )
        theme.apply_editorial_chart(
            fig,
            height=305,
            margin={"l": 8, "r": 16, "t": 12, "b": 16},
        )
        fig.update_xaxes(visible=False, range=[0, float(plot_q3["leakage_pct"].max()) * 2.6])
        fig.update_yaxes(
            automargin=True,
            showgrid=False,
            zeroline=False,
            tickfont={"size": 12.5, "color": theme.PALETTE["ink"]},
        )
        st.plotly_chart(fig, width="stretch", config=theme.PLOTLY_CONFIG)

    with col_stat:
        st.space("small")
        theme.stat(
            theme.fmt_pct(hi_pct),
            f"leakage {hi_name} (tertinggi di kanal komisi)",
            accent_num=True,
        )
        theme.stat(
            f"{theme.fmt_id_number(diff_vgen, 2)}–{theme.fmt_id_number(diff_lo, 2)}",
            f"poin selisih terhadap VGen ({theme.fmt_pct(vgen_pct)}) dan {lo_comm['platform_name']} ({theme.fmt_pct(lo_pct)})",
            "Evaluasi pengalihan klien berulang perlu mempertimbangkan jenis transaksi dan biaya di luar platform.",
            crimson_rule=False,
        )

    styled_q3 = theme.style_signed_dataframe(
        df_q3,
        signed_cols=["platform_fees_idr", "processing_fees_idr", "refunds_idr"],
    )
    st.dataframe(
        styled_q3,
        width="stretch",
        hide_index=True,
        column_config={
            "platform_name": st.column_config.TextColumn("Platform"),
            "gross_sales_idr": st.column_config.NumberColumn("Penjualan Kotor", format="Rp %,.0f"),
            "tips_idr": st.column_config.NumberColumn("Tip", format="Rp %,.0f"),
            "platform_fees_idr": st.column_config.NumberColumn("Potongan Platform", format="Rp %,.0f"),
            "processing_fees_idr": st.column_config.NumberColumn("Biaya Proses", format="Rp %,.0f"),
            "refunds_idr": st.column_config.NumberColumn("Refund", format="Rp %,.0f"),
            "fee_reversals_idr": st.column_config.NumberColumn("Pembalikan Biaya", format="Rp %,.0f"),
            "net_leakage_idr": st.column_config.NumberColumn("Leakage Bersih", format="Rp %,.0f"),
            "net_revenue_idr": st.column_config.NumberColumn("Pendapatan Bersih", format="Rp %,.0f"),
            "leakage_pct": st.column_config.NumberColumn("Leakage (%)", format="%.2f%%"),
        },
    )
    with st.expander("Lihat SQL Q3"):
        st.code(sql_q3.strip(), language="sql")


def _render_q4(con) -> None:
    sql_q4_share = """
        SELECT
            currency_code,
            currency_name,
            SUM(net_amount_orig) AS total_net_orig,
            SUM(net_revenue_idr) AS total_net_idr,
            ROUND(AVG(avg_exchange_rate_to_idr), 2) AS mean_rate_to_idr,
            ROUND(
                SUM(net_revenue_idr) * 100.0 / NULLIF(SUM(SUM(net_revenue_idr)) OVER (), 0),
                2
            ) AS share_of_net_pct
        FROM mart.v_fx_exposure
        GROUP BY currency_code, currency_name
        ORDER BY total_net_idr DESC;
    """
    sql_q4_trend = """
        SELECT
            year_month,
            currency_code,
            avg_exchange_rate_to_idr,
            net_revenue_idr
        FROM mart.v_fx_exposure
        WHERE currency_code <> 'IDR'
        ORDER BY year_month ASC, currency_code ASC;
    """
    df_q4_share = con.execute(sql_q4_share).df()
    df_q4_trend = con.execute(sql_q4_trend).df()

    idr_row = df_q4_share[df_q4_share["currency_code"] == "IDR"]
    idr_pct = float(idr_row.iloc[0]["share_of_net_pct"]) if not idr_row.empty else 0.0
    fx_pct = 100.0 - idr_pct

    usd_trend = df_q4_trend[df_q4_trend["currency_code"] == "USD"]
    usd_swing = (
        float(usd_trend["avg_exchange_rate_to_idr"].max() - usd_trend["avg_exchange_rate_to_idr"].min())
        if not usd_trend.empty
        else 0.0
    )

    theme.headline(
        f"Q4: {theme.fmt_pct(fx_pct)} pendapatan bersih berasal dari transaksi valas",
        "Pendapatan bersih per mata uang asal transaksi",
    )

    foreign_shades = [
        theme.PALETTE["ink"],
        theme.PALETTE["taupe_deep"],
        theme.PALETTE["taupe_mid"],
        theme.PALETTE["taupe"],
        theme.PALETTE["taupe_light"],
        theme.PALETTE["taupe_pale"],
    ]
    color_map: dict[str, str] = {}
    shade_idx = 0
    for code in df_q4_share["currency_code"]:
        if code == "IDR":
            color_map[code] = theme.PALETTE["crimson"]
        else:
            color_map[code] = foreign_shades[min(shade_idx, len(foreign_shades) - 1)]
            shade_idx += 1

    fig_bar = go.Figure()
    legend_items: list[tuple[str, str]] = []
    for _, r in df_q4_share.iterrows():
        code = str(r["currency_code"])
        share = float(r["share_of_net_pct"])
        color = color_map[code]
        legend_items.append((f"{code} {theme.fmt_pct(share)}", color))
        inside_label = f"<b>{code} {theme.fmt_pct(share)}</b>" if share >= 20 else ""
        fig_bar.add_trace(
            go.Bar(
                x=[share],
                y=["Mata Uang"],
                orientation="h",
                name=code,
                marker={"color": color},
                text=[inside_label],
                textposition="inside",
                insidetextanchor="start",
                textfont={"family": theme.FONT_SANS, "size": 13, "color": theme.PALETTE["paper"]},
                hovertemplate=f"<b>{code}</b><br>{theme.fmt_pct(share)} ({theme.fmt_idr(r['total_net_idr'])})<extra></extra>",
            )
        )

    theme.apply_editorial_chart(
        fig_bar,
        height=76,
        show_legend=False,
        margin={"l": 0, "r": 0, "t": 4, "b": 4},
    )
    fig_bar.update_layout(barmode="stack")
    fig_bar.update_xaxes(visible=False, range=[0, 100])
    fig_bar.update_yaxes(visible=False)
    st.plotly_chart(fig_bar, width="stretch", config=theme.PLOTLY_CONFIG)

    theme.currency_legend(legend_items)

    theme.two_col_notes(
        "Yang diukur",
        f"Porsi pendapatan menurut mata uang asal. Hanya {theme.fmt_pct(idr_pct)} dalam rupiah. "
        f"Rata-rata bulanan kurs USD/IDR bergerak sekitar {theme.fmt_idr(usd_swing)} selama periode.",
        "Yang belum diukur",
        "Posisi saldo valas dan waktu pencairan. Risiko kurs penuh membutuhkan data payout dan saldo per mata uang.",
    )

    theme.rule(margin_top="1rem", margin_bottom="1rem")

    ctrl_col, chart_col = st.columns([1, 2.3], gap="large")
    with ctrl_col:
        theme.kicker("Pergerakan kurs spot")
        sel_cur = st.selectbox(
            "Pilih mata uang asing:",
            options=[c for c in df_q4_share["currency_code"].tolist() if c != "IDR"],
        )
        sub_fx = df_q4_trend[df_q4_trend["currency_code"] == sel_cur].copy()
        sub_fx["month_dt"] = pd.to_datetime(sub_fx["year_month"] + "-01")
        sub_fx = sub_fx.sort_values("month_dt")

        if not sub_fx.empty:
            latest_rate = float(sub_fx.iloc[-1]["avg_exchange_rate_to_idr"])
            min_rate = float(sub_fx["avg_exchange_rate_to_idr"].min())
            max_rate = float(sub_fx["avg_exchange_rate_to_idr"].max())
            theme.stat(
                theme.fmt_idr(latest_rate, decimals=2 if latest_rate < 1000 else 0),
                f"rata-rata kurs terakhir ({sel_cur}/IDR)",
                f"Rentang periode: {theme.fmt_id_number(min_rate, 0)} – {theme.fmt_id_number(max_rate, 0)}",
                accent_num=False,
            )

    with chart_col:
        if not sub_fx.empty:
            fig_fx = go.Figure()
            fig_fx.add_trace(
                go.Scatter(
                    x=sub_fx["month_dt"],
                    y=sub_fx["avg_exchange_rate_to_idr"],
                    mode="lines",
                    name=sel_cur,
                    line={"color": theme.PALETTE["ink"], "width": 2.2},
                    hovertemplate=f"{sel_cur} · %{{x|%b %Y}}<br>Rp %{{y:,.2f}}<extra></extra>",
                )
            )
            last_pt = sub_fx.iloc[-1]
            fig_fx.add_trace(
                go.Scatter(
                    x=[last_pt["month_dt"]],
                    y=[last_pt["avg_exchange_rate_to_idr"]],
                    mode="markers",
                    marker={"color": theme.PALETTE["crimson"], "size": 9},
                    hoverinfo="skip",
                )
            )
            theme.apply_editorial_chart(
                fig_fx,
                height=265,
                show_legend=False,
                margin={"l": 12, "r": 24, "t": 12, "b": 32},
            )
            fx_ticks, fx_labels = _month_ticks(sub_fx["month_dt"])
            fig_fx.update_xaxes(tickvals=fx_ticks, ticktext=fx_labels, tickangle=0)
            fig_fx.update_yaxes(tickformat=",.0f")
            st.plotly_chart(fig_fx, width="stretch", config=theme.PLOTLY_CONFIG)

    st.dataframe(
        df_q4_share,
        width="stretch",
        hide_index=True,
        column_config={
            "currency_code": st.column_config.TextColumn("Kode"),
            "currency_name": st.column_config.TextColumn("Mata Uang"),
            "total_net_orig": st.column_config.NumberColumn("Nilai Asal Bersih", format="%,.2f"),
            "total_net_idr": st.column_config.NumberColumn("Nilai Bersih (IDR)", format="Rp %,.0f"),
            "mean_rate_to_idr": st.column_config.NumberColumn("Rata-rata Kurs", format="Rp %,.2f"),
            "share_of_net_pct": st.column_config.NumberColumn("Porsi (%)", format="%.2f%%"),
        },
    )
    with st.expander("Lihat SQL Q4"):
        st.code(sql_q4_share.strip() + "\n\n" + sql_q4_trend.strip(), language="sql")


def render_business_questions_tab(con, period_label: str) -> None:
    q1, q2, q3, q4 = st.tabs(
        [
            "Q1 · Bauran & tren",
            "Q2 · Proyek & bidang",
            "Q3 · Biaya & refund",
            "Q4 · Eksposur kurs",
        ]
    )
    with q1:
        _render_q1(con)
    with q2:
        _render_q2(con, period_label)
    with q3:
        _render_q3(con)
    with q4:
        _render_q4(con)


def render_architecture_tab(con) -> None:
    theme.kicker("Arsitektur Kimball")
    theme.headline(
        "Delapan sumber data ke satu star schema tervalidasi",
        "Lima ekspor transaksi, dua master internal, dan kurs historis ECB masuk ke DuckDB melalui ETL penuh yang idempoten.",
    )

    etl_log_path = config.REPORT_DIR / "etl_last_run.json"
    etl_meta = (
        json.loads(etl_log_path.read_text(encoding="utf-8"))
        if etl_log_path.exists()
        else None
    )

    file_count = len(etl_meta["stg_counts"]) if etl_meta and "stg_counts" in etl_meta else 8
    theme.architecture_flow(file_count=file_count, mart_view_count=4)

    if etl_meta:
        theme.kicker("Yang dibersihkan sebelum masuk gudang")
        dup_fiverr = etl_meta.get("duplicates_removed", {}).get("fiverr_earnings.csv", 0)
        reject_cnt = etl_meta.get("rejects_count", 0)
        fx_fallback = etl_meta.get("fx_fallback_lookups", 0)
        pii_cnt = len(etl_meta.get("pii_columns_dropped", []))

        theme.stat_row(
            [
                {
                    "number": "4",
                    "label": "format tanggal disatukan",
                    "note": "MM/DD, DD/MM, ISO, dan ISO UTC diurai per sumber ke DATE",
                    "accent_num": True,
                },
                {
                    "number": theme.fmt_id_number(dup_fiverr),
                    "label": "baris double Fiverr dibuang",
                    "note": "Identik di seluruh kolom setelah pembersihan",
                    "accent_num": True,
                },
                {
                    "number": theme.fmt_id_number(reject_cnt),
                    "label": "judul tak dikenal dikarantina",
                    "note": "Masuk ke stg.etl_rejects untuk ditinjau",
                    "accent_num": True,
                },
                {
                    "number": theme.fmt_id_number(fx_fallback),
                    "label": "peristiwa pakai kurs fallback",
                    "note": "Akhir pekan/libur memakai kurs ECB hari kerja sebelumnya",
                    "accent_num": True,
                },
                {
                    "number": theme.fmt_id_number(pii_cnt),
                    "label": "kolom data pribadi dihapus",
                    "note": "Email, username, dan nama pembeli tidak masuk edw",
                    "accent_num": True,
                },
            ]
        )

    theme.rule(margin_top="0.75rem", margin_bottom="1.25rem")

    val_sql = (config.SQL_DIR / "03_validate.sql").read_text(encoding="utf-8")
    df_val = con.execute(val_sql).df()
    status_map = {"PASS": "lulus", "FAIL": "gagal", "INFO": "info"}
    df_val["status"] = df_val["status"].map(lambda s: status_map.get(str(s).upper(), str(s).lower()))

    n_pass = int((df_val["status"] == "lulus").sum())
    n_fail = int((df_val["status"] == "gagal").sum())
    n_info = int((df_val["status"] == "info").sum())

    theme.kicker("Pemeriksaan kualitas data")
    theme.headline(
        f"Validasi V1–V14: {n_pass} lulus, {n_fail} gagal, {n_info} informasional",
        "Dijalankan langsung terhadap DuckDB melalui sql/03_validate.sql.",
        sub=True,
    )

    styled_val = theme.style_signed_dataframe(df_val, status_col="status")
    st.dataframe(
        styled_val,
        width="stretch",
        hide_index=True,
        column_config={
            "check_id": st.column_config.TextColumn("ID", width="small"),
            "check_name": st.column_config.TextColumn("Pemeriksaan"),
            "category": st.column_config.TextColumn("Kategori"),
            "metric_value": st.column_config.TextColumn("Nilai", width="medium"),
            "expected_rule": st.column_config.TextColumn("Aturan"),
            "status": st.column_config.TextColumn("Status", width="small"),
            "details": st.column_config.TextColumn("Rincian"),
        },
    )

    theme.rule(margin_top="1.25rem", margin_bottom="1rem")
    theme.headline(
        "Baris dikarantina (stg.etl_rejects)",
        "Transaksi yang gagal dicocokkan ke kamus judul disimpan di staging agar pendapatan studio tidak bercampur dengan baris tak dikenal.",
        sub=True,
    )
    df_rej = con.execute(
        "SELECT * FROM stg.etl_rejects ORDER BY source, source_id"
    ).df()
    st.dataframe(df_rej, width="stretch", hide_index=True)


def main():
    theme.inject_editorial_styles()

    try:
        con = get_connection()
    except Exception as exc:
        st.error(str(exc))
        st.stop()

    opts = load_options(con)
    period_label = _format_month_range(opts["min_date"], opts["max_date"])

    render_sidebar(con, period_label)
    theme.render_masthead(
        kicker_left="Wasaka Interactive · Kecerdasan Bisnis",
        kicker_right=f"Data warehouse pendapatan · {period_label}",
        title="Data Warehouse Pendapatan Studio",
        subtitle=(
            "DuckDB (stg, edw, mart). Data transaksi disimulasikan dari tarif resmi lima platform; "
            "kurs historis diambil dari ECB melalui Frankfurter API."
        ),
    )

    render_overview(con, period_label)
    theme.rule(margin_top="0.5rem", margin_bottom="1.25rem")

    tab_qb, tab_bq, tab_val = st.tabs(
        [
            "Pembuat kueri",
            "Empat pertanyaan bisnis",
            "Arsitektur & validasi",
        ]
    )

    with tab_qb:
        render_query_builder_tab(con, opts)

    with tab_bq:
        render_business_questions_tab(con, period_label)

    with tab_val:
        render_architecture_tab(con)


if __name__ == "__main__":
    main()
