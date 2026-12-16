"""Lapisan data dashboard A26-CS065.

Sumber data: jika `DASHBOARD_DATA_SOURCE=database` (default di compose),
mengambil langsung dari PostgreSQL. Jika tidak, tetap pakai paket CSV `package/`.
"""
from __future__ import annotations

import os

import calendar
import json
from pathlib import Path

import numpy as np
import pandas as pd

MAIN_BUSINESS = "Bakso Lintang"
ASPECTS = ["rasa", "harga", "pelayanan", "tempat"]
ASPECT_LABEL = {"rasa": "Rasa", "harga": "Harga", "pelayanan": "Pelayanan", "tempat": "Tempat"}
ASPECT_HELP = {
    "rasa": "rasa bakso, kuah, mie, dan menu lainnya",
    "harga": "harga dan kesesuaiannya dengan porsi",
    "pelayanan": "keramahan dan kecepatan pelayanan",
    "tempat": "kebersihan, kenyamanan, parkir, dan suasana",
}
MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
MONTH_LONG = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus",
              "September", "Oktober", "November", "Desember"]
BUSINESS_SHORT = {
    "Bakso Lintang": "Bakso Lintang",
    "Bakso Mas Roy": "Mas Roy",
    "Bakso Omen Again": "Omen Again",
    "Bakso Pratama": "Pratama",
    "Bakso So'un & Mie Ayam \"Mojopahit\"": "So'un Mojopahit",
    "Bakso Solo & Mie Ayam Bakso Goyang Lidah Pak Tris": "Goyang Lidah Pak Tris",
}
RESULT_ORDER = ["Positif", "Negatif", "Belum terklasifikasi"]
CSV_TABLES = [
    "aspect_summary", "business_comparison", "business_summary", "classification_status",
    "daily_aggregation", "daily_sentiment", "monthly_aggregation", "monthly_sentiment",
    "yearly_aggregation", "yearly_comparison", "yearly_sentiment",
]
COUNT_COLS = ["mentioned_reviews", "positive_reviews", "negative_reviews", "unclassified_reviews"]


# --------------------------------------------------------------------------- format angka (gaya Indonesia)
def fmt_int(n) -> str:
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "-"
    return f"{int(round(n)):,}".replace(",", ".")


def fmt_dec(x, d: int = 2) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f"{x:,.{d}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def fmt_pct(x, d: int = 1) -> str:
    s = fmt_dec(x, d)
    return s if s == "-" else s + "%"


def short_name(name: str) -> str:
    return BUSINESS_SHORT.get(name, name)


# --------------------------------------------------------------------------- pemuatan paket
def load_package(pkg_dir=None) -> dict:
    """Muat data dashboard. Jika env `DASHBOARD_DATA_SOURCE=database`, ambil dari DB."""
    if os.getenv("DASHBOARD_DATA_SOURCE", "csv") == "database":
        from .db import load_package_from_db
        return load_package_from_db()

    # fallback CSV lokal (default) — dipakai untuk dev/test
    if pkg_dir is None:
        pkg_dir = Path(__file__).resolve().parent.parent / "package"
    root = Path(pkg_dir)
    data, doc, audit = root / "data", root / "documentation", root / "audit"
    out = {n: pd.read_csv(data / f"{n}.csv") for n in CSV_TABLES}
    reviews = _prep_reviews(pd.read_csv(data / "historical_reviews.csv", low_memory=False))
    out["reviews"] = reviews
    out["absa_long"] = build_absa_long(reviews)
    out["metric_definitions"] = pd.read_csv(doc / "dashboard_metric_definitions.csv", encoding="utf-8-sig")
    out["data_dictionary"] = pd.read_csv(doc / "data_dictionary.csv", encoding="utf-8-sig")
    out["dataset_inventory"] = pd.read_csv(doc / "dataset_inventory.csv", encoding="utf-8-sig")
    out["quality_audit"] = pd.read_csv(audit / "dashboard_quality_audit.csv", encoding="utf-8-sig")
    with open(audit / "dashboard_quality_summary.json", encoding="utf-8") as fh:
        out["quality_summary"] = json.load(fh)
    with open(root / "manifest.json", encoding="utf-8") as fh:
        out["manifest"] = json.load(fh)

    main = reviews[reviews["business_title"] == MAIN_BUSINESS]
    out["bounds"] = {
        "first_year": int(main["review_year"].min()),
        "last_year": int(main["review_year"].max()),
        "last_date": main["date"].max().normalize(),
    }
    return out


def _prep_reviews(df: pd.DataFrame) -> pd.DataFrame:
    r = df.copy()
    r["date"] = pd.to_datetime(dict(year=r["review_year"], month=r["review_month"], day=r["review_day"]))
    r["year_month"] = r["date"].dt.strftime("%Y-%m")
    r["date_key"] = r["date"].dt.strftime("%Y-%m-%d")
    r["review_text_clean"] = (
        r["review_text"].fillna("").astype(str)
        .str.replace(r"<br\s*/?>", " ", regex=True)
        .str.replace(r"\s+", " ", regex=True).str.strip()
    )
    r["business_short"] = r["business_title"].map(short_name)
    return r


def build_absa_long(reviews: pd.DataFrame) -> pd.DataFrame:
    """Satu baris per (ulasan, aspek) untuk ulasan Bakso Lintang yang dianalisis ABSA."""
    base = reviews[(reviews["business_title"] == MAIN_BUSINESS) & (reviews["has_absa"])]
    frames = []
    for a in ASPECTS:
        f = base[["reviewId", "date", "date_key", "year_month", "review_year", "stars", "review_text_clean"]].copy()
        f["aspect"] = a
        mentioned = base[f"absa_mentioned_{a}"].astype(str).eq("True")
        sent = base[f"absa_sentiment_{a}"]
        f["result"] = np.select(
            [~mentioned, mentioned & sent.eq("POSITIVE"), mentioned & sent.eq("NEGATIVE")],
            ["Tidak dibahas", "Positif", "Negatif"],
            default="Belum terklasifikasi",
        )
        f["confidence"] = base[f"absa_teacher_confidence_{a}"]
        f["status"] = base[f"absa_pseudo_label_status_{a}"]
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------- tabel drill-down sentimen
def _norm_counts(g: pd.DataFrame) -> pd.DataFrame:
    g = g.rename(columns={
        "mentioned_reviews": "mention", "positive_reviews": "pos",
        "negative_reviews": "neg", "unclassified_reviews": "unc",
    })
    g["classified"] = g["pos"] + g["neg"]
    g["pos_rate"] = np.where(g["classified"] > 0, g["pos"] / g["classified"].replace(0, np.nan) * 100, np.nan)
    return g


def _filter_aspect(df: pd.DataFrame, aspect: str | None) -> pd.DataFrame:
    return df if aspect in (None, "all") else df[df["aspect"] == aspect]


def year_table(t: dict, aspect: str | None = None) -> pd.DataFrame:
    b = t["bounds"]
    years = list(range(b["first_year"], b["last_year"] + 1))
    g = _filter_aspect(t["yearly_sentiment"], aspect).groupby("review_year")[COUNT_COLS].sum()
    g = g.reindex(years, fill_value=0)
    g = _norm_counts(g)
    g["key"] = g.index.astype(int)
    g["label"] = g.index.astype(str)
    g["title"] = g.index.astype(str)
    return g.reset_index(drop=True)


def _month_numbers(t: dict, year: int) -> list[int]:
    b = t["bounds"]
    last = b["last_date"].month if year == b["last_year"] else 12
    return list(range(1, last + 1))


def month_keys(t: dict, year: int) -> list[str]:
    return [f"{year}-{m:02d}" for m in _month_numbers(t, year)]


def day_keys(t: dict, ym: str) -> list[str]:
    return [f"{ym}-{d:02d}" for d in _day_numbers(t, ym)]


def month_table(t: dict, year: int, aspect: str | None = None) -> pd.DataFrame:
    keys = [f"{year}-{m:02d}" for m in _month_numbers(t, year)]
    df = _filter_aspect(t["monthly_sentiment"], aspect)
    g = df[df["year_month"].isin(keys)].groupby("year_month")[COUNT_COLS].sum().reindex(keys, fill_value=0)
    g = _norm_counts(g)
    g["key"] = g.index
    g["label"] = [MONTH_SHORT[int(k[5:7]) - 1] for k in g.index]
    g["title"] = [f"{MONTH_LONG[int(k[5:7]) - 1]} {year}" for k in g.index]
    return g.reset_index(drop=True)


def _day_numbers(t: dict, ym: str) -> list[int]:
    y, m = int(ym[:4]), int(ym[5:7])
    n = calendar.monthrange(y, m)[1]
    b = t["bounds"]
    if y == b["last_date"].year and m == b["last_date"].month:
        n = b["last_date"].day
    return list(range(1, n + 1))


def day_table(t: dict, ym: str, aspect: str | None = None) -> pd.DataFrame:
    keys = [f"{ym}-{d:02d}" for d in _day_numbers(t, ym)]
    df = _filter_aspect(t["daily_sentiment"], aspect)
    g = df[df["period"].isin(keys)].groupby("period")[COUNT_COLS].sum().reindex(keys, fill_value=0)
    g = _norm_counts(g)
    y, m = int(ym[:4]), int(ym[5:7])
    g["key"] = g.index
    g["label"] = [str(int(k[8:10])) for k in g.index]
    g["title"] = [f"{int(k[8:10])} {MONTH_LONG[m - 1]} {y}" for k in g.index]
    return g.reset_index(drop=True)


def scope_by_aspect(t: dict, year=None, ym=None, day=None) -> pd.DataFrame:
    """Jumlah per aspek untuk cakupan terpilih (semua waktu / tahun / bulan / hari)."""
    if day:
        src, mask = t["daily_sentiment"], t["daily_sentiment"]["period"] == day
    elif ym:
        src, mask = t["monthly_sentiment"], t["monthly_sentiment"]["year_month"] == ym
    elif year:
        src, mask = t["yearly_sentiment"], t["yearly_sentiment"]["review_year"] == year
    else:
        src, mask = t["yearly_sentiment"], pd.Series(True, index=t["yearly_sentiment"].index)
    g = src[mask].groupby("aspect")[COUNT_COLS].sum().reindex(ASPECTS, fill_value=0)
    g = _norm_counts(g)
    g["aspect"] = g.index
    g["label"] = g["aspect"].map(ASPECT_LABEL)
    return g.reset_index(drop=True)


def scope_label(year=None, ym=None, day=None) -> str:
    if day:
        y, m, d = int(day[:4]), int(day[5:7]), int(day[8:10])
        return f"{d} {MONTH_LONG[m - 1]} {y}"
    if ym:
        return f"{MONTH_LONG[int(ym[5:7]) - 1]} {ym[:4]}"
    if year:
        return f"tahun {year}"
    return "seluruh periode"


def day_reviews(t: dict, day: str, aspect: str | None = None) -> pd.DataFrame:
    """Ulasan Bakso Lintang pada satu hari, lengkap dengan hasil per aspek."""
    L = t["absa_long"]
    L = L[L["date_key"] == day]
    if L.empty:
        return pd.DataFrame()
    wide = L.pivot_table(index="reviewId", columns="aspect", values="result", aggfunc="first")
    base = L.drop_duplicates("reviewId").set_index("reviewId")[["stars", "review_text_clean", "date"]]
    out = base.join(wide).reset_index()
    for a in ASPECTS:
        if a not in out:
            out[a] = "Tidak dibahas"
    if aspect not in (None, "all"):
        out = out[out[aspect] != "Tidak dibahas"]
    return out.sort_values("stars").reset_index(drop=True)


# --------------------------------------------------------------------------- ringkasan aspek
def aspect_overview(t: dict) -> pd.DataFrame:
    a = t["aspect_summary"].copy()
    a["label"] = a["aspect"].map(ASPECT_LABEL)
    a["classified"] = a["positive_reviews"] + a["negative_reviews"]
    a["mention_rate"] = a["mentioned_reviews"] / (a["mentioned_reviews"] + a["not_mentioned_reviews"]) * 100
    a["pos_rate"] = a["positive_reviews"] / a["classified"] * 100
    a["neg_rate"] = a["negative_reviews"] / a["classified"] * 100
    return a


def main_kpis(t: dict) -> dict:
    s = t["business_summary"].set_index("business_title").loc[MAIN_BUSINESS]
    c = t["business_comparison"].set_index("business_title").loc[MAIN_BUSINESS]
    return {
        "total": int(s["total_reviews"]), "with_text": int(s["reviews_with_text"]),
        "text_cov": float(c["text_coverage_percent"]), "stars": float(s["average_stars"]),
        "absa": int(s["reviews_with_absa"]), "years": int(c["active_review_years"]),
        "first": t["bounds"]["first_year"], "last": t["bounds"]["last_year"],
    }


def build_insights(t: dict) -> list[dict]:
    ov = aspect_overview(t).set_index("aspect")
    k = main_kpis(t)
    most = ov["mentioned_reviews"].idxmax()
    best = ov["pos_rate"].idxmax()
    worst = ov["pos_rate"].idxmin()
    most_neg = ov["negative_reviews"].idxmax()
    yt = year_table(t)
    absa_year = (t["yearly_aggregation"].query("business_title == @MAIN_BUSINESS")
                 .set_index("review_year")["reviews_with_absa"])
    peak_year = int(absa_year.idxmax())
    peak_share = absa_year.max() / absa_year.sum() * 100
    comp = t["business_comparison"].set_index("business_title")["average_stars"]
    rank = int((comp > comp[MAIN_BUSINESS]).sum() + 1)
    items = [
        {"title": "Yang paling sering dibahas",
         "text": f"{ASPECT_LABEL[most]} adalah aspek yang paling banyak dibicarakan pelanggan: "
                 f"{fmt_int(ov.loc[most, 'mentioned_reviews'])} dari {fmt_int(k['absa'])} ulasan bertulis "
                 f"({fmt_pct(ov.loc[most, 'mention_rate'])}) menyinggungnya."},
        {"title": "Penilaian pelanggan",
         "text": f"Dari komentar yang dapat dinilai, sebagian besar bernada positif. Porsi positif tertinggi ada pada "
                 f"{ASPECT_LABEL[best]} ({fmt_pct(ov.loc[best, 'pos_rate'])}) dan terendah pada "
                 f"{ASPECT_LABEL[worst]} ({fmt_pct(ov.loc[worst, 'pos_rate'])})."},
        {"title": "Area yang perlu diperhatikan",
         "text": f"Keluhan paling banyak terkait {ASPECT_LABEL[most_neg]}: "
                 f"{fmt_int(ov.loc[most_neg, 'negative_reviews'])} komentar negatif "
                 f"({fmt_pct(ov.loc[most_neg, 'neg_rate'])} dari yang dapat dinilai). "
                 f"Jumlah komentar negatif secara keseluruhan relatif kecil."},
        {"title": "Perlu dibaca dengan konteks",
         "text": f"Sebagian besar ulasan bertulis yang dianalisis berasal dari {peak_year} "
                 f"({fmt_int(absa_year.max())} dari {fmt_int(absa_year.sum())}, {fmt_pct(peak_share)}). "
                 f"Karena itu gambaran keseluruhan lebih mencerminkan tahun tersebut."},
        {"title": "Posisi di antara pesaing",
         "text": f"Rata-rata rating {MAIN_BUSINESS} ({fmt_dec(comp[MAIN_BUSINESS])}) berada di peringkat {rank} dari "
                 f"{len(comp)} bisnis yang dibandingkan. Perbandingan ini bersifat deskriptif; "
                 f"analisis aspek hanya dilakukan untuk {MAIN_BUSINESS}."},
    ]
    return items


# --------------------------------------------------------------------------- tabel perbandingan bisnis
def biz_year_table(t: dict, business: str) -> pd.DataFrame:
    b = t["bounds"]
    years = list(range(b["first_year"], b["last_year"] + 1))
    g = (t["yearly_aggregation"].query("business_title == @business").set_index("review_year")
         [["total_reviews", "reviews_with_text", "average_stars"]].reindex(years))
    g["total_reviews"] = g["total_reviews"].fillna(0)
    g["reviews_with_text"] = g["reviews_with_text"].fillna(0)
    g["key"] = g.index.astype(int)
    g["label"] = g.index.astype(str)
    g["title"] = g.index.astype(str)
    return g.reset_index(drop=True)


def biz_month_table(t: dict, business: str, year: int) -> pd.DataFrame:
    keys = [f"{year}-{m:02d}" for m in _month_numbers(t, year)]
    g = (t["monthly_aggregation"].query("business_title == @business").set_index("year_month")
         [["total_reviews", "reviews_with_text", "average_stars"]].reindex(keys))
    g[["total_reviews", "reviews_with_text"]] = g[["total_reviews", "reviews_with_text"]].fillna(0)
    g["key"] = g.index
    g["label"] = [MONTH_SHORT[int(k[5:7]) - 1] for k in g.index]
    g["title"] = [f"{MONTH_LONG[int(k[5:7]) - 1]} {year}" for k in g.index]
    return g.reset_index(drop=True)


def biz_day_table(t: dict, business: str, ym: str) -> pd.DataFrame:
    keys = [f"{ym}-{d:02d}" for d in _day_numbers(t, ym)]
    g = (t["daily_aggregation"].query("business_title == @business").set_index("review_date_key")
         [["total_reviews", "reviews_with_text", "average_stars"]].reindex(keys))
    g[["total_reviews", "reviews_with_text"]] = g[["total_reviews", "reviews_with_text"]].fillna(0)
    m = int(ym[5:7])
    g["key"] = g.index
    g["label"] = [str(int(k[8:10])) for k in g.index]
    g["title"] = [f"{int(k[8:10])} {MONTH_LONG[m - 1]} {ym[:4]}" for k in g.index]
    return g.reset_index(drop=True)


def star_distribution(t: dict) -> pd.DataFrame:
    r = t["reviews"]
    d = r.groupby(["business_title", "stars"]).size().reset_index(name="n")
    d["pct"] = d["n"] / d.groupby("business_title")["n"].transform("sum") * 100
    d["business_short"] = d["business_title"].map(short_name)
    return d


def explorer_frame(t: dict) -> pd.DataFrame:
    """Tabel ulasan untuk halaman penelusuran, lengkap dengan hasil aspek (khusus Bakso Lintang)."""
    r = t["reviews"].copy()
    L = t["absa_long"]
    wide = L.pivot_table(index="reviewId", columns="aspect", values="result", aggfunc="first")
    wide.columns = [f"hasil_{c}" for c in wide.columns]
    r = r.merge(wide, how="left", left_on="reviewId", right_index=True)
    for a in ASPECTS:
        col = f"hasil_{a}"
        r[col] = r[col].fillna("Tidak dianalisis")
    return r
