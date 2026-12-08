"""Pembuat grafik Plotly dengan tema yang konsisten."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from .data import ASPECT_LABEL, fmt_dec, fmt_int, fmt_pct

NAVY = "#14213D"
INK = "#1F2937"
MUTED = "#6B7280"
GRID = "#EAEEF3"
AXIS = "#CBD2DC"
ACCENT = "#1F4E79"
POS = "#2E7D6B"
NEG = "#C0504D"
UNC = "#B8C0CC"
OTHER = "#9AA8BA"
FONT = "Inter, 'Segoe UI', Helvetica, Arial, sans-serif"
RESULT_COLOR = {"Positif": POS, "Negatif": NEG, "Belum terklasifikasi": UNC}
ASPECT_COLOR = {"rasa": "#1F4E79", "harga": "#B7791F", "pelayanan": "#2E7D6B", "tempat": "#6B5B95"}


def _layout(fig: go.Figure, height: int = 360, title: str | None = None, legend: bool = True,
            interactive: bool = False) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=52 if title else 16, b=8),
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=NAVY)) if title else None,
        font=dict(family=FONT, size=13, color=INK),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, title=None,
                    font=dict(size=12)),
        hoverlabel=dict(bgcolor="white", bordercolor=AXIS, font=dict(family=FONT, size=13, color=INK)),
        hovermode="closest",
        bargap=0.3,
        modebar=dict(remove=["zoom2d", "pan2d", "select2d", "lasso2d", "zoomIn2d", "zoomOut2d",
                             "autoScale2d", "resetScale2d", "toImage"]),
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, tickcolor=AXIS, fixedrange=True, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor="rgba(0,0,0,0)", fixedrange=True, automargin=True)
    return fig


def empty_note(fig: go.Figure, text: str) -> go.Figure:
    fig.add_annotation(text=text, xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
                       font=dict(size=14, color=MUTED))
    return fig


# --------------------------------------------------------------------------- sentimen (drill-down)
def stacked_sentiment(df: pd.DataFrame, selected_key=None, mode: str = "Jumlah", title: str | None = None,
                      height: int = 360, unit: str = "sebutan aspek") -> go.Figure:
    """Batang bertumpuk Positif / Negatif / Belum terklasifikasi per periode (tahun, bulan atau hari)."""
    fig = go.Figure()
    labels = df["label"].tolist()
    opac = [1.0 if (selected_key is None or k == selected_key) else 0.38 for k in df["key"]]
    hover = []
    for _, r in df.iterrows():
        if r["mention"] == 0:
            hover.append(f"<b>{r['title']}</b><br>Belum ada komentar tentang aspek ini")
        else:
            rate = f"{fmt_pct(r['pos_rate'])} positif dari yang dapat dinilai" if r["classified"] > 0 else "belum ada yang dapat dinilai"
            hover.append(
                f"<b>{r['title']}</b><br>Total {fmt_int(r['mention'])} {unit}"
                f"<br>Positif: {fmt_int(r['pos'])}<br>Negatif: {fmt_int(r['neg'])}"
                f"<br>Belum terklasifikasi: {fmt_int(r['unc'])}<br>{rate}"
            )
    for name, col in [("Positif", "pos"), ("Negatif", "neg"), ("Belum terklasifikasi", "unc")]:
        fig.add_trace(go.Bar(
            x=labels, y=df[col], name=name, marker=dict(color=RESULT_COLOR[name], opacity=opac),
            hovertext=hover, hoverinfo="text",
        ))
    fig.update_layout(barmode="stack")
    if mode == "Persentase":
        fig.update_layout(barnorm="percent")
        fig.update_yaxes(title_text="Persentase", ticksuffix="%", range=[0, 100])
    else:
        fig.update_yaxes(title_text=f"Jumlah {unit}")
        fig.add_trace(go.Scatter(
            x=labels, y=df["mention"], mode="text", text=[fmt_int(v) if v else "" for v in df["mention"]],
            textposition="top center", showlegend=False, hoverinfo="skip", textfont=dict(size=12, color=MUTED),
        ))
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=labels)
    _layout(fig, height, title)
    if df["mention"].sum() == 0:
        empty_note(fig, "Belum ada data pada periode ini")
    return fig


def aspect_breakdown(df: pd.DataFrame, title: str | None = None, height: int = 280) -> go.Figure:
    """Batang horizontal bertumpuk per aspek untuk cakupan waktu terpilih."""
    fig = go.Figure()
    labels = df["label"].tolist()
    for name, col in [("Positif", "pos"), ("Negatif", "neg"), ("Belum terklasifikasi", "unc")]:
        fig.add_trace(go.Bar(
            y=labels, x=df[col], orientation="h", name=name, marker=dict(color=RESULT_COLOR[name]),
            hovertemplate="<b>%{y}</b><br>" + name + ": %{x}<extra></extra>",
        ))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(title_text="Jumlah komentar", showgrid=True, gridcolor=GRID)
    _layout(fig, height, title)
    if df["mention"].sum() == 0:
        empty_note(fig, "Belum ada data pada periode ini")
    return fig


# --------------------------------------------------------------------------- ringkasan
def yearly_volume(df: pd.DataFrame, title: str | None = None, height: int = 320) -> go.Figure:
    fig = go.Figure(go.Bar(
        x=df["label"], y=df["total_reviews"], marker=dict(color=ACCENT),
        text=[fmt_int(v) for v in df["total_reviews"]], textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>%{y} ulasan<extra></extra>",
    ))
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text="Jumlah ulasan")
    return _layout(fig, height, title, legend=False)


def yearly_rating(df: pd.DataFrame, title: str | None = None, height: int = 320) -> go.Figure:
    fig = go.Figure(go.Scatter(
        x=df["label"], y=df["average_stars"], mode="lines+markers+text",
        line=dict(color=ACCENT, width=3), marker=dict(size=9, color=ACCENT),
        text=[fmt_dec(v) if pd.notna(v) else "" for v in df["average_stars"]], textposition="top center",
        hovertemplate="<b>%{x}</b><br>Rating rata-rata %{y:.2f}<extra></extra>", cliponaxis=False,
    ))
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text="Rating rata-rata (skala 1 sampai 5)", range=[3, 5.2])
    return _layout(fig, height, title, legend=False)


def aspect_share_bar(ov: pd.DataFrame, title: str | None = None, height: int = 300) -> go.Figure:
    """Porsi positif/negatif/belum terklasifikasi per aspek (persen dari seluruh sebutan)."""
    fig = go.Figure()
    for name, col in [("Positif", "positive_reviews"), ("Negatif", "negative_reviews"),
                      ("Belum terklasifikasi", "unclassified_reviews")]:
        pct = ov[col] / ov["mentioned_reviews"] * 100
        fig.add_trace(go.Bar(
            y=ov["label"], x=pct, orientation="h", name=name, marker=dict(color=RESULT_COLOR[name]),
            text=[f"{fmt_dec(v, 0)}%" if v >= 6 else "" for v in pct], textposition="inside",
            textfont=dict(color="white", size=12), insidetextanchor="middle",
            customdata=ov[col], hovertemplate="<b>%{y}</b><br>" + name + ": %{customdata} komentar (%{x:.1f}%)<extra></extra>",
        ))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=True, gridcolor=GRID)
    return _layout(fig, height, title)


def mention_bar(ov: pd.DataFrame, title: str | None = None, height: int = 300) -> go.Figure:
    colors = [ASPECT_COLOR[a] for a in ov["aspect"]]
    fig = go.Figure(go.Bar(
        x=ov["label"], y=ov["mention_rate"], marker=dict(color=colors),
        text=[fmt_pct(v) for v in ov["mention_rate"]], textposition="outside", cliponaxis=False,
        customdata=ov["mentioned_reviews"],
        hovertemplate="<b>%{x}</b><br>Dibahas di %{customdata} ulasan (%{y:.1f}%)<extra></extra>",
    ))
    fig.update_yaxes(title_text="% dari ulasan yang dianalisis", range=[0, 100], ticksuffix="%")
    fig.update_xaxes(type="category")
    return _layout(fig, height, title, legend=False)


def status_bar(cs: pd.DataFrame, title: str | None = None, height: int = 320) -> go.Figure:
    names = {
        "PSEUDO_LABELED": "Berhasil diklasifikasi",
        "UNCLASSIFIED_NEUTRAL": "Netral",
        "UNCLASSIFIED_MIXED": "Campuran positif dan negatif",
        "UNCLASSIFIED_LOW_CONFIDENCE": "Keyakinan model rendah",
        "UNCLASSIFIED_LOW_CONFIDENCE_AND_MARGIN": "Keyakinan dan selisih rendah",
    }
    d = cs[cs["classification_status"] != "NOT_MENTIONED"].copy()
    d["status_id"] = d["classification_status"].map(names).fillna(d["classification_status"])
    d["aspek"] = d["aspect"].map(ASPECT_LABEL)
    order = list(names.values())
    pal = [POS, "#D9B44A", "#8E7CC3", "#9AA8BA", "#6C7A89"]
    fig = go.Figure()
    for st_name, color in zip(order, pal):
        sub = d[d["status_id"] == st_name].set_index("aspek").reindex(list(ASPECT_LABEL.values()))
        fig.add_trace(go.Bar(
            y=list(ASPECT_LABEL.values()), x=sub["review_count"].fillna(0), orientation="h", name=st_name,
            marker=dict(color=color),
            hovertemplate="<b>%{y}</b><br>" + st_name + ": %{x}<extra></extra>",
        ))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(autorange="reversed", type="category")
    fig.update_xaxes(title_text="Jumlah komentar", showgrid=True, gridcolor=GRID)
    _layout(fig, height, title)
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="left", x=0))
    return fig


# --------------------------------------------------------------------------- perbandingan bisnis
def business_bar(df: pd.DataFrame, col: str, main: str, title: str, fmt, height: int = 320,
                 axis_title: str = "", rng=None, suffix: str = "") -> go.Figure:
    d = df.sort_values(col, ascending=True)
    colors = [ACCENT if b == main else OTHER for b in d["business_title"]]
    fig = go.Figure(go.Bar(
        y=d["business_short"], x=d[col], orientation="h", marker=dict(color=colors),
        text=[fmt(v) for v in d[col]], textposition="outside", cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x}" + suffix + "<extra></extra>",
    ))
    fig.update_yaxes(type="category")
    fig.update_xaxes(title_text=axis_title, showgrid=True, gridcolor=GRID, **({"range": rng} if rng else {}))
    return _layout(fig, height, title, legend=False)


def star_distribution_chart(d: pd.DataFrame, main: str, height: int = 340) -> go.Figure:
    pal = {1: "#B5473F", 2: "#D98C6A", 3: "#E2C16B", 4: "#8DB89B", 5: "#2E7D6B"}
    order = (d[d["stars"] == 5].sort_values("pct")["business_short"].tolist())
    fig = go.Figure()
    for s in [1, 2, 3, 4, 5]:
        sub = d[d["stars"] == s].set_index("business_short").reindex(order)
        fig.add_trace(go.Bar(
            y=order, x=sub["pct"], orientation="h", name=f"{s} bintang", marker=dict(color=pal[s]),
            text=[f"{v:.0f}%" if v >= 7 else "" for v in sub["pct"]], textposition="inside",
            textfont=dict(color="white", size=11), insidetextanchor="middle",
            customdata=sub["n"], hovertemplate="<b>%{y}</b><br>" + f"{s} bintang" + ": %{customdata} ulasan (%{x:.1f}%)<extra></extra>",
        ))
    fig.update_layout(barmode="stack")
    fig.update_yaxes(type="category")
    fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=True, gridcolor=GRID)
    return _layout(fig, height, "Sebaran rating bintang tiap bisnis")


def trend_lines(df: pd.DataFrame, value: str, main: str, title: str, y_title: str, height: int = 340,
                y_range=None) -> go.Figure:
    fig = go.Figure()
    palette = ["#6B8CAE", "#B7791F", "#2E7D6B", "#8E7CC3", "#9AA8BA"]
    others = [b for b in df["business_title"].unique() if b != main]
    for i, b in enumerate(others):
        d = df[df["business_title"] == b]
        fig.add_trace(go.Scatter(x=d["review_year"].astype(str), y=d[value], mode="lines+markers", name=d["business_short"].iloc[0],
                                 line=dict(color=palette[i % len(palette)], width=2), marker=dict(size=6),
                                 hovertemplate="<b>" + d["business_short"].iloc[0] + "</b><br>%{x}: %{y:.2f}<extra></extra>"))
    d = df[df["business_title"] == main]
    if len(d):
        fig.add_trace(go.Scatter(x=d["review_year"].astype(str), y=d[value], mode="lines+markers", name=d["business_short"].iloc[0],
                                 line=dict(color=ACCENT, width=4), marker=dict(size=9),
                                 hovertemplate="<b>" + d["business_short"].iloc[0] + "</b><br>%{x}: %{y:.2f}<extra></extra>"))
    fig.update_xaxes(type="category")
    fig.update_yaxes(title_text=y_title, **({"range": y_range} if y_range else {}))
    return _layout(fig, height, title)


def volume_bars(df: pd.DataFrame, selected_key=None, title: str | None = None, height: int = 340,
                color: str = ACCENT) -> go.Figure:
    """Jumlah ulasan per periode; rating rata-rata tampil pada keterangan saat disorot."""
    opac = [1.0 if (selected_key is None or k == selected_key) else 0.38 for k in df["key"]]
    hover = []
    for _, r in df.iterrows():
        rate = f"Rating rata-rata {fmt_dec(r['average_stars'])}" if pd.notna(r["average_stars"]) else "Belum ada ulasan"
        hover.append(f"<b>{r['title']}</b><br>{fmt_int(r['total_reviews'])} ulasan"
                     f"<br>{fmt_int(r['reviews_with_text'])} di antaranya bertulis<br>{rate}")
    fig = go.Figure(go.Bar(
        x=df["label"], y=df["total_reviews"], marker=dict(color=color, opacity=opac),
        text=[fmt_int(v) if v else "" for v in df["total_reviews"]], textposition="outside", cliponaxis=False,
        hovertext=hover, hoverinfo="text",
    ))
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=df["label"].tolist())
    fig.update_yaxes(title_text="Jumlah ulasan")
    _layout(fig, height, title, legend=False)
    if df["total_reviews"].sum() == 0:
        empty_note(fig, "Belum ada ulasan pada periode ini")
    return fig
