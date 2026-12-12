"""Komponen antarmuka: gaya visual, pembungkus kompatibilitas, dan status drill-down."""
from __future__ import annotations

import streamlit as st

CSS = """
<style>
  .block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1240px;}
  #MainMenu {visibility: hidden;} footer {visibility: hidden;}
  header[data-testid="stHeader"] {background: transparent;}
  h1 {font-weight: 650; letter-spacing: -0.02em; color: var(--text-color); font-size: 2rem; margin-bottom: .2rem;}
  h2, h3 {font-weight: 620; letter-spacing: -0.01em; color: var(--text-color);}
  .subtitle, .section-sub, .kpi-label, .kpi-note, .brand-sub, .review-meta {
    color: var(--text-color); opacity: .75;
  }
  .subtitle {font-size: 1.02rem; margin-bottom: 1.4rem; line-height: 1.5;}
  .section {margin: 1.8rem 0 .2rem 0; font-size: 1.15rem; font-weight: 640; color: var(--text-color);}
  .section-sub {font-size: .92rem; margin-bottom: .6rem; line-height: 1.5;}
  .kpi {background: var(--secondary-background-color); border: 1px solid rgba(127,127,127,.3);
        border-radius: 10px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(0,0,0,.12); height: 100%;}
  .kpi-label {font-size: .72rem; text-transform: uppercase; letter-spacing: .07em; font-weight: 600;}
  .kpi-value {font-size: 1.85rem; font-weight: 650; color: var(--text-color); line-height: 1.25; margin-top: 2px;}
  .kpi-note {font-size: .8rem; margin-top: 2px; line-height: 1.35;}
  .card {background: var(--secondary-background-color); border: 1px solid rgba(127,127,127,.3);
         border-radius: 10px; padding: 14px 18px; box-shadow: 0 1px 2px rgba(0,0,0,.12); height: 100%;}
  .card-title {font-weight: 640; color: var(--primary-color); font-size: .9rem; margin-bottom: 4px;}
  .card-text {color: var(--text-color); font-size: .93rem; line-height: 1.55;}
  .callout {border-left: 3px solid var(--primary-color); background: var(--secondary-background-color);
            padding: 11px 16px; border-radius: 4px; color: var(--text-color); font-size: .92rem;
            line-height: 1.55; margin: .5rem 0 1rem 0;}
  .callout.warn {border-left-color: var(--primary-color);}
  .crumb {font-size: .95rem; color: var(--text-color); margin: .2rem 0 .8rem 0;}
  .crumb b {color: var(--text-color);}
  .brand-name {font-size: 1.25rem; font-weight: 680; color: var(--text-color); letter-spacing: -0.01em;}
  .brand-sub {font-size: .82rem; margin-bottom: .8rem; line-height: 1.4;}
  .review-meta {font-size: .8rem; margin-bottom: 4px;}
  .pill {display: inline-block; padding: 1px 9px; border-radius: 999px; font-size: .75rem; margin: 0 4px 2px 0;
         border: 1px solid rgba(127,127,127,.35); color: var(--text-color); background: rgba(127,127,127,.12);}
  .pill.pos {background: #E8F3EF; border-color: #BBD9CE; color: #1F5E4D;}
  .pill.neg {background: #F9ECEB; border-color: #E6BFBC; color: #8E3430;}
  .pill.unc {background: rgba(127,127,127,.16); border-color: rgba(127,127,127,.35); color: var(--text-color);}
  div[data-testid="stSidebar"] {border-right: 1px solid rgba(127,127,127,.3);}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------- pembungkus lintas versi Streamlit
def plot(fig, key: str | None = None, selectable: bool = False):
    """Tampilkan grafik Plotly; opsional mengembalikan event klik titik."""
    kwargs = {"theme": "streamlit", "key": key}
    if selectable:
        kwargs.update(on_select="rerun", selection_mode="points")
    try:
        return st.plotly_chart(fig, use_container_width=True, **kwargs)
    except TypeError:  # versi Streamlit baru: use_container_width diganti width="stretch"
        return st.plotly_chart(fig, width="stretch", **kwargs)


def table(df, **kwargs):
    try:
        return st.dataframe(df, use_container_width=True, hide_index=True, **kwargs)
    except TypeError:
        return st.dataframe(df, width="stretch", hide_index=True, **kwargs)


def clicked_label(event):
    """Ambil label sumbu-x dari titik yang diklik (None jika tidak ada klik)."""
    try:
        pts = event["selection"]["points"]
    except Exception:  # noqa: BLE001
        return None
    if not pts:
        return None
    return pts[-1].get("x")


# --------------------------------------------------------------------------- komponen tampilan
def header(title: str, subtitle: str = "") -> None:
    st.markdown(f"<h1>{title}</h1>", unsafe_allow_html=True)
    if subtitle:
        st.markdown(f"<div class='subtitle'>{subtitle}</div>", unsafe_allow_html=True)


def section(title: str, sub: str = "") -> None:
    st.markdown(f"<div class='section'>{title}</div>", unsafe_allow_html=True)
    if sub:
        st.markdown(f"<div class='section-sub'>{sub}</div>", unsafe_allow_html=True)


def kpi(label: str, value: str, note: str = "") -> None:
    st.markdown(
        f"<div class='kpi'><div class='kpi-label'>{label}</div><div class='kpi-value'>{value}</div>"
        f"<div class='kpi-note'>{note}</div></div>", unsafe_allow_html=True)


def card(title: str, text: str) -> None:
    st.markdown(f"<div class='card'><div class='card-title'>{title}</div><div class='card-text'>{text}</div></div>",
                unsafe_allow_html=True)


def callout(text: str, warn: bool = False) -> None:
    st.markdown(f"<div class='callout{' warn' if warn else ''}'>{text}</div>", unsafe_allow_html=True)


def pill(result: str) -> str:
    cls = {"Positif": "pos", "Negatif": "neg", "Belum terklasifikasi": "unc"}.get(result, "")
    return f"<span class='pill {cls}'>{result}</span>"


def aspect_pill(aspect_label: str, result: str) -> str:
    cls = {"Positif": "pos", "Negatif": "neg", "Belum terklasifikasi": "unc"}.get(result, "")
    return f"<span class='pill {cls}'>{aspect_label}: {result}</span>"


# --------------------------------------------------------------------------- status drill-down
LEVELS = ["year", "month", "day"]


def ds_get(prefix: str) -> dict:
    s = st.session_state
    return {lv: s.get(f"{prefix}_{lv}") for lv in LEVELS}


def ds_nonce(prefix: str) -> int:
    return st.session_state.get(f"{prefix}_nonce", 0)


def ds_set(prefix: str, level: str, value) -> None:
    """Set satu tingkat drill-down; tingkat di bawahnya dikosongkan.
    Nonce dinaikkan agar semua widget/grafik dibuat ulang dan selalu sinkron dengan status."""
    s = st.session_state
    s[f"{prefix}_{level}"] = value
    for lv in LEVELS[LEVELS.index(level) + 1:]:
        s[f"{prefix}_{lv}"] = None
    s[f"{prefix}_nonce"] = ds_nonce(prefix) + 1


def ds_up(prefix: str) -> None:
    cur = ds_get(prefix)
    for lv in reversed(LEVELS):
        if cur[lv] is not None:
            ds_set(prefix, lv, None)
            return


def level_select(prefix: str, level: str, options: list, label: str, fmt, disabled: bool = False, col=None) -> None:
    """Dropdown sinkron dengan status drill-down."""
    cur = st.session_state.get(f"{prefix}_{level}")
    opts = [None] + list(options)
    idx = opts.index(cur) if cur in opts else 0
    host = col if col is not None else st
    choice = host.selectbox(label, opts, index=idx, format_func=fmt, disabled=disabled,
                            key=f"{prefix}_sel_{level}_{ds_nonce(prefix)}")
    if not disabled and choice != cur:
        ds_set(prefix, level, choice)
        st.rerun()


def handle_click(prefix: str, level: str, event, label_to_key: dict) -> None:
    """Jika batang diklik, simpan pilihan lalu muat ulang halaman."""
    lab = clicked_label(event)
    if lab is None:
        return
    key = label_to_key.get(str(lab))
    cur = st.session_state.get(f"{prefix}_{level}")
    if key is not None and key != cur:
        ds_set(prefix, level, key)
        st.rerun()
