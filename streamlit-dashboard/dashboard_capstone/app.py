"""
Dashboard Kepuasan Pelanggan Bakso Lintang  |  A26-CS065
Jalankan:  streamlit run app.py
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import streamlit as st

from lib import charts as C
from lib import data as D
from lib import ui

st.set_page_config(page_title="Dashboard Kepuasan Pelanggan Bakso Lintang", layout="wide",
                   initial_sidebar_state="expanded")
ui.inject_css()

PKG_DIR = Path(__file__).parent / "package"
LOGO_PATH = Path(__file__).parent / "assets" / "lintang-bakso.jpg"
TITLE = "Pemetaan Kepuasan Pelanggan dan Daya Saing Bakso Lintang"
MAIN = D.MAIN_BUSINESS


@st.cache_data(show_spinner="Memuat data...")
def get_data() -> dict:
    return D.load_package(PKG_DIR)


T = get_data()


def fmt_year(v):
    return "Semua tahun" if v is None else str(v)


def fmt_month(v):
    return "Semua bulan" if v is None else D.MONTH_LONG[int(v[5:7]) - 1]


def fmt_day(v):
    return "Semua hari" if v is None else str(int(v[8:10]))


def aspect_name(v):
    return "Semua aspek" if v == "all" else D.ASPECT_LABEL[v]


# =========================================================================== komponen drill-down bersama
def drill_controls(t: dict, P: str) -> dict:
    """Dropdown Tahun/Bulan/Hari + penunjuk posisi + tombol navigasi. Mengembalikan status terkini."""
    b = t["bounds"]
    years = list(range(b["first_year"], b["last_year"] + 1))
    c1, c2, c3 = st.columns(3)
    ui.level_select(P, "year", years, "Tahun", fmt_year, col=c1)
    cur = ui.ds_get(P)
    ui.level_select(P, "month", D.month_keys(t, cur["year"]) if cur["year"] else [], "Bulan", fmt_month,
                    disabled=cur["year"] is None, col=c2)
    cur = ui.ds_get(P)
    ui.level_select(P, "day", D.day_keys(t, cur["month"]) if cur["month"] else [], "Hari", fmt_day,
                    disabled=cur["month"] is None, col=c3)
    cur = ui.ds_get(P)

    parts = ["<b>Semua tahun</b>"]
    if cur["year"]:
        parts.append(f"<b>{cur['year']}</b>")
    if cur["month"]:
        parts.append(f"<b>{D.MONTH_LONG[int(cur['month'][5:7]) - 1]}</b>")
    if cur["day"]:
        parts.append(f"<b>{D.scope_label(day=cur['day'])}</b>")
    st.markdown("<div class='crumb'>Posisi saat ini: " + " &rsaquo; ".join(parts) + "</div>", unsafe_allow_html=True)

    b1, b2, _ = st.columns([1.1, 1.1, 4])
    if b1.button("Naik satu tingkat", key=f"{P}_up", disabled=cur["year"] is None):
        ui.ds_up(P)
        st.rerun()
    if b2.button("Mulai dari awal", key=f"{P}_reset", disabled=cur["year"] is None):
        ui.ds_set(P, "year", None)
        st.rerun()
    return cur


def drill_charts(t: dict, P: str, cur: dict, year_fn, month_fn, day_fn, make_fig, day_detail=None,
                 names=("tahun", "bulan", "hari")) -> None:
    """Grafik tiga tingkat yang bisa diklik: tahun -> bulan -> hari -> detail."""
    n = ui.ds_nonce(P)

    ui.section("Per tahun", "Klik salah satu batang untuk melihat rincian bulan pada tahun tersebut.")
    tbl = year_fn()
    ev = ui.plot(make_fig(tbl, cur["year"], None, "year"), key=f"{P}_cy_{n}", selectable=True)
    ui.handle_click(P, "year", ev, dict(zip(tbl["label"].astype(str), tbl["key"])))

    if cur["year"]:
        ui.section(f"Per bulan di {cur['year']}", "Klik salah satu bulan untuk melihat rincian harian.")
        tbl = month_fn(cur["year"])
        ev = ui.plot(make_fig(tbl, cur["month"], None, "month"), key=f"{P}_cm_{n}", selectable=True)
        ui.handle_click(P, "month", ev, dict(zip(tbl["label"].astype(str), tbl["key"])))

    if cur["month"]:
        ui.section(f"Per hari di {D.scope_label(ym=cur['month'])}", "Klik salah satu tanggal untuk membaca ulasannya.")
        tbl = day_fn(cur["month"])
        ev = ui.plot(make_fig(tbl, cur["day"], None, "day"), key=f"{P}_cd_{n}", selectable=True)
        ui.handle_click(P, "day", ev, dict(zip(tbl["label"].astype(str), tbl["key"])))

    if cur["day"] and day_detail is not None:
        day_detail(cur["day"])


def review_card(row, show_aspects: bool = True) -> None:
    with st.container(border=True):
        stars = "&#9733;" * int(row["stars"]) + "&#9734;" * (5 - int(row["stars"]))
        pills = ""
        if show_aspects:
            for a in D.ASPECTS:
                res = row.get(a)
                if res and res != "Tidak dibahas":
                    pills += ui.aspect_pill(D.ASPECT_LABEL[a], res)
        st.markdown(f"<div class='review-meta'>{stars} &nbsp; {pills}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='card-text'>{html.escape(str(row['review_text_clean']))}</div>", unsafe_allow_html=True)


# =========================================================================== HALAMAN 1: RINGKASAN
def page_overview(t: dict) -> None:
    k = D.main_kpis(t)
    ui.header(TITLE, f"Ringkasan ulasan Google Maps {MAIN} periode {k['first']} sampai {k['last']}. "
                     "Dashboard ini membantu memahami apa yang dirasakan pelanggan tanpa perlu keahlian data.")

    cols = st.columns(5)
    with cols[0]:
        ui.kpi("Total ulasan", D.fmt_int(k["total"]), "seluruh ulasan Google Maps")
    with cols[1]:
        ui.kpi("Ulasan bertulis", D.fmt_int(k["with_text"]), f"{D.fmt_pct(k['text_cov'])} dari seluruh ulasan")
    with cols[2]:
        ui.kpi("Rating rata-rata", f"{D.fmt_dec(k['stars'])} / 5", "rata-rata bintang dari pelanggan")
    with cols[3]:
        ui.kpi("Ulasan dianalisis", D.fmt_int(k["absa"]), "ulasan bertulis yang dinilai per aspek")
    with cols[4]:
        ui.kpi("Rentang data", f"{k['first']} - {k['last']}", f"{k['years']} tahun memiliki ulasan")

    ui.section("Temuan utama", "Dirangkum otomatis dari data. Angka berubah mengikuti data pada paket.")
    items = D.build_insights(t)
    for row in (items[:3], items[3:]):
        cs = st.columns(3)
        for c, it in zip(cs, row):
            with c:
                ui.card(it["title"], it["text"])
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    ui.section(f"Perkembangan ulasan {MAIN}", "Jumlah ulasan dan rata-rata rating setiap tahun.")
    yt = D.biz_year_table(t, MAIN)
    c1, c2 = st.columns(2)
    with c1:
        ui.plot(C.yearly_volume(yt, "Jumlah ulasan per tahun"))
    with c2:
        ui.plot(C.yearly_rating(yt, "Rata-rata rating per tahun"))
    ui.callout("Sumbu rating dipotong mulai angka 3 agar perubahan kecil terlihat. "
               "Rating bintang menggambarkan penilaian umum, sedangkan sentimen aspek dihitung dari isi tulisan ulasan.")

    ui.section("Apa yang dibicarakan pelanggan",
               "Setiap batang menunjukkan nada komentar pelanggan untuk satu aspek.")
    ov = D.aspect_overview(t)
    ui.plot(C.aspect_share_bar(ov, height=290))

    with st.expander("Cara membaca dashboard ini"):
        st.markdown(
            """
- **Aspek** adalah hal yang dinilai pelanggan: *rasa*, *harga*, *pelayanan*, dan *tempat*.
- **Positif** berarti komentar bernada puas, **Negatif** berarti bernada kecewa. **Belum terklasifikasi** berarti
  komentar netral, bernada campuran, atau model belum cukup yakin sehingga tidak dipaksakan menjadi positif atau negatif.
- **Rating bintang** dan **sentimen** adalah dua hal berbeda. Rating adalah angka 1 sampai 5 dari pelanggan,
  sentimen dibaca dari kalimat ulasan.
- Satu ulasan bisa membicarakan beberapa aspek sekaligus, sehingga jumlah "sebutan aspek" bisa lebih besar
  daripada jumlah ulasan.
- Halaman **Sentimen menurut Waktu** menampilkan data bertingkat: klik tahun untuk melihat bulan,
  klik bulan untuk melihat hari.
""")


# =========================================================================== HALAMAN 2: ASPEK
def page_aspects(t: dict) -> None:
    ui.header("Ringkasan Aspek Pelanggan",
              "Apa yang paling sering dibahas pelanggan dan bagaimana nada komentarnya, "
              f"khusus ulasan bertulis {MAIN}.")
    ov = D.aspect_overview(t)
    cs = st.columns(4)
    for c, (_, r) in zip(cs, ov.iterrows()):
        with c:
            ui.kpi(r["label"], D.fmt_pct(r["pos_rate"]),
                   f"komentar positif dari yang dapat dinilai<br>{D.fmt_int(r['mentioned_reviews'])} ulasan membahas "
                   f"{D.ASPECT_HELP[r['aspect']]}")

    c1, c2 = st.columns(2)
    with c1:
        ui.section("Seberapa sering aspek dibahas")
        ui.plot(C.mention_bar(ov))
    with c2:
        ui.section("Nada komentar per aspek")
        ui.plot(C.aspect_share_bar(ov))

    ui.section("Rincian angka")
    show = ov[["label", "mentioned_reviews", "positive_reviews", "negative_reviews", "unclassified_reviews",
               "mention_rate", "pos_rate", "neg_rate", "average_teacher_confidence"]].copy()
    show.columns = ["Aspek", "Dibahas", "Positif", "Negatif", "Belum terklasifikasi", "% ulasan yang membahas",
                    "% positif", "% negatif", "Keyakinan model"]
    ui.table(show, column_config={
        "% ulasan yang membahas": st.column_config.NumberColumn(format="%.1f"),
        "% positif": st.column_config.NumberColumn(format="%.1f"),
        "% negatif": st.column_config.NumberColumn(format="%.1f"),
        "Keyakinan model": st.column_config.NumberColumn(format="%.2f"),
    })
    st.caption("% positif dan % negatif dihitung dari komentar yang berhasil diklasifikasi (positif + negatif). "
               "Keyakinan model adalah tingkat keyakinan model, bukan akurasi terhadap penilaian manusia.")

    ui.section("Contoh komentar pelanggan", "Baca langsung isi ulasan untuk memahami angka di atas.")
    f1, f2 = st.columns(2)
    asp = f1.selectbox("Aspek", D.ASPECTS, format_func=aspect_name, key="ex_aspect")
    res = f2.selectbox("Nada komentar", D.RESULT_ORDER, key="ex_result")
    L = t["absa_long"]
    L = L[(L["aspect"] == asp) & (L["result"] == res)].sort_values("confidence", ascending=False)
    st.caption(f"{D.fmt_int(len(L))} komentar. Menampilkan hingga 6 contoh dengan keyakinan model tertinggi.")
    for _, r in L.head(6).iterrows():
        review_card({"stars": r["stars"], "review_text_clean": r["review_text_clean"]}, show_aspects=False)

    ui.section("Kualitas klasifikasi", "Tidak semua komentar dipaksa menjadi positif atau negatif.")
    ui.plot(C.status_bar(t["classification_status"]))
    ui.callout("Komentar netral, campuran, atau dengan keyakinan model rendah dibiarkan sebagai "
               "<b>belum terklasifikasi</b> agar hasil tidak menyesatkan.")


# =========================================================================== HALAMAN 3: DRILL-DOWN SENTIMEN
def page_drill(t: dict) -> None:
    P = "sd"
    ui.header("Sentimen dan Aspek menurut Waktu",
              "Telusuri perubahan sentimen dari tahun ke bulan hingga hari, lalu baca ulasan pada hari tersebut.")
    ui.callout("<b>Cara memakai.</b> Klik batang pada grafik tahun untuk membuka rincian bulan, klik batang bulan untuk "
               "membuka rincian hari, lalu klik tanggal untuk membaca ulasannya. Pilihan juga bisa diatur lewat menu "
               "Tahun, Bulan, dan Hari.")

    c1, c2 = st.columns([1.3, 1])
    asp = c1.selectbox("Aspek yang ditampilkan", ["all"] + D.ASPECTS, format_func=aspect_name, key="sd_aspect")
    mode = c2.radio("Bentuk grafik", ["Jumlah", "Persentase"], horizontal=True, key="sd_mode")
    asp_arg = None if asp == "all" else asp
    unit = "sebutan aspek" if asp == "all" else "komentar"

    cur = drill_controls(t, P)

    # ringkasan cakupan terpilih
    sc = D.scope_by_aspect(t, year=cur["year"], ym=cur["month"], day=cur["day"])
    sel = sc if asp == "all" else sc[sc["aspect"] == asp]
    tot, pos, neg, unc = (int(sel[c].sum()) for c in ["mention", "pos", "neg", "unc"])
    rate = pos / (pos + neg) * 100 if (pos + neg) else float("nan")
    ui.section(f"Ringkasan {D.scope_label(cur['year'], cur['month'], cur['day'])}")
    cols = st.columns(5)
    with cols[0]:
        ui.kpi(f"Total {unit}", D.fmt_int(tot))
    with cols[1]:
        ui.kpi("Positif", D.fmt_int(pos))
    with cols[2]:
        ui.kpi("Negatif", D.fmt_int(neg))
    with cols[3]:
        ui.kpi("Belum terklasifikasi", D.fmt_int(unc))
    with cols[4]:
        ui.kpi("Porsi positif", D.fmt_pct(rate), "dari yang dapat dinilai")
    if tot and (pos + neg) < 10:
        ui.callout("Jumlah komentar pada periode ini masih sedikit, sehingga persentase kurang stabil. "
                   "Perhatikan jumlahnya, bukan hanya persentasenya.", warn=True)
    if asp == "all":
        ui.plot(C.aspect_breakdown(sc, f"Rincian per aspek, {D.scope_label(cur['year'], cur['month'], cur['day'])}"))

    def make_fig(tbl, selected, _title, level):
        ttl = {"year": "Sentimen per tahun", "month": "Sentimen per bulan", "day": "Sentimen per hari"}[level]
        ttl += "" if asp == "all" else f" - aspek {D.ASPECT_LABEL[asp]}"
        return C.stacked_sentiment(tbl, selected, mode, ttl, unit=unit)

    def day_detail(day: str) -> None:
        ui.section(f"Ulasan pada {D.scope_label(day=day)}")
        rv = D.day_reviews(t, day, asp_arg)
        if rv.empty:
            st.info("Tidak ada ulasan bertulis yang dianalisis pada hari ini untuk pilihan aspek tersebut.")
            return
        st.caption(f"{len(rv)} ulasan. Label di atas teks menunjukkan nada komentar per aspek.")
        for _, r in rv.head(30).iterrows():
            review_card(r)

    drill_charts(t, P, cur,
                 year_fn=lambda: D.year_table(t, asp_arg),
                 month_fn=lambda y: D.month_table(t, y, asp_arg),
                 day_fn=lambda ym: D.day_table(t, ym, asp_arg),
                 make_fig=make_fig, day_detail=day_detail)

    ui.callout("Sentimen dibaca dari isi ulasan, bukan dari jumlah bintang. Lonjakan atau penurunan pada satu periode "
               "perlu dibaca bersama jumlah komentarnya.")


# =========================================================================== HALAMAN 4: PERBANDINGAN
def page_compare(t: dict) -> None:
    ui.header("Perbandingan dengan Bisnis Bakso Lain",
              f"Membandingkan {MAIN} dengan lima bisnis sejenis di Surabaya berdasarkan data ulasan Google Maps.")
    ui.callout("Perbandingan ini bersifat <b>deskriptif</b>. Analisis aspek hanya dilakukan untuk "
               f"{MAIN}, dan jumlah ulasan, periode pengamatan, serta ketersediaan teks berbeda antarbisnis. "
               "Rating tinggi atau jumlah ulasan besar tidak otomatis berarti pelanggan lebih puas.", warn=True)

    bc = t["business_comparison"].copy()
    bc["business_short"] = bc["business_title"].map(D.short_name)

    c1, c2, c3 = st.columns(3)
    with c1:
        ui.plot(C.business_bar(bc, "average_stars", MAIN, "Rating rata-rata", lambda v: D.fmt_dec(v),
                               rng=[0, 5.4], axis_title="Skala 1 sampai 5"))
    with c2:
        ui.plot(C.business_bar(bc, "total_reviews", MAIN, "Jumlah ulasan", D.fmt_int, axis_title="Ulasan"))
    with c3:
        ui.plot(C.business_bar(bc, "text_coverage_percent", MAIN, "Ulasan yang disertai tulisan",
                               lambda v: D.fmt_pct(v, 0), rng=[0, 100], axis_title="% dari seluruh ulasan"))

    ui.plot(C.star_distribution_chart(D.star_distribution(t), MAIN))

    ui.section("Perkembangan per tahun")
    yc = t["yearly_comparison"].copy()
    yc["business_short"] = yc["business_title"].map(D.short_name)
    d1, d2 = st.columns(2)
    with d1:
        ui.plot(C.trend_lines(yc, "average_stars", MAIN, "Rata-rata rating per tahun", "Rating rata-rata",
                              y_range=[1, 5.2]))
    with d2:
        ui.plot(C.trend_lines(yc, "total_reviews", MAIN, "Jumlah ulasan per tahun", "Jumlah ulasan"))

    ui.section("Telusuri satu bisnis menurut waktu",
               "Pilih bisnis, lalu klik tahun untuk melihat bulan dan klik bulan untuk melihat hari.")
    biz = st.selectbox("Bisnis", list(bc["business_title"]), index=list(bc["business_title"]).index(MAIN),
                       format_func=D.short_name, key="cp_biz")
    P = "cp"
    if st.session_state.get("cp_last_biz") != biz:  # ganti bisnis -> mulai dari awal
        st.session_state["cp_last_biz"] = biz
        ui.ds_set(P, "year", None)  # juga menaikkan nonce agar dropdown & grafik dibuat ulang
    cur = drill_controls(t, P)

    def make_fig(tbl, selected, _title, level):
        ttl = {"year": "Ulasan per tahun", "month": "Ulasan per bulan", "day": "Ulasan per hari"}[level]
        return C.volume_bars(tbl, selected, f"{ttl} - {D.short_name(biz)}")

    drill_charts(t, P, cur,
                 year_fn=lambda: D.biz_year_table(t, biz),
                 month_fn=lambda y: D.biz_month_table(t, biz, y),
                 day_fn=lambda ym: D.biz_day_table(t, biz, ym),
                 make_fig=make_fig)

    ui.section("Tabel perbandingan")
    show = bc[["business_short", "business_role", "total_reviews", "reviews_with_text", "text_coverage_percent",
               "average_stars", "earliest_review", "latest_review"]].copy()
    # Kolom tanggal bisa berupa string (CSV) atau date/datetime (DB) -> normalkan dulu.
    for _col in ("earliest_review", "latest_review"):
        show[_col] = pd.to_datetime(show[_col], errors="coerce", utc=True).dt.strftime("%Y-%m-%d")
    show["business_role"] = show["business_role"].map({"Main Business": "Bisnis utama", "Competitor": "Pesaing"})
    show.columns = ["Bisnis", "Peran", "Total ulasan", "Ulasan bertulis", "% bertulis", "Rating rata-rata",
                    "Ulasan pertama", "Ulasan terakhir"]
    ui.table(show, column_config={"% bertulis": st.column_config.NumberColumn(format="%.1f"),
                                  "Rating rata-rata": st.column_config.NumberColumn(format="%.2f")})
    st.download_button("Unduh tabel perbandingan (CSV)", show.to_csv(index=False).encode("utf-8"),
                       "perbandingan_bisnis.csv", "text/csv")


# =========================================================================== HALAMAN 5: JELAJAH ULASAN
def page_explore(t: dict) -> None:
    ui.header("Jelajah Ulasan", "Cari dan baca ulasan asli, lalu saring berdasarkan bisnis, tahun, bintang, atau kata kunci.")
    ex = D.explorer_frame(t)
    b = t["bounds"]

    f1, f2 = st.columns([2, 1])
    bizs = f1.multiselect("Bisnis", list(t["business_comparison"]["business_title"]),
                          default=[MAIN], format_func=D.short_name)
    yr = f2.slider("Rentang tahun", b["first_year"], b["last_year"], (b["first_year"], b["last_year"]))
    g1, g2, g3 = st.columns([1.2, 1.2, 1.6])
    stars = g1.multiselect("Bintang", [1, 2, 3, 4, 5], default=[1, 2, 3, 4, 5])
    kw = g2.text_input("Kata kunci", placeholder="misalnya: antri, mahal, parkir")
    only_text = g3.checkbox("Hanya ulasan yang ada tulisannya", value=True)

    h1, h2 = st.columns(2)
    asp = h1.selectbox("Aspek (khusus Bakso Lintang)", ["all"] + D.ASPECTS, format_func=aspect_name, key="xp_aspect")
    res = h2.multiselect("Nada komentar pada aspek tersebut", D.RESULT_ORDER, default=D.RESULT_ORDER,
                         disabled=(asp == "all"))

    v = ex[ex["business_title"].isin(bizs) & ex["review_year"].between(*yr) & ex["stars"].isin(stars)]
    if only_text:
        v = v[v["has_text"]]
    if kw.strip():
        v = v[v["review_text_clean"].str.contains(kw.strip(), case=False, regex=False, na=False)]
    if asp != "all":
        v = v[v[f"hasil_{asp}"].isin(res)]
    v = v.sort_values("date", ascending=False)

    st.caption(f"{D.fmt_int(len(v))} ulasan ditemukan. Tabel menampilkan hingga 1.000 ulasan terbaru.")
    out = v[["date_key", "business_short", "stars", "review_text_clean",
             "hasil_rasa", "hasil_harga", "hasil_pelayanan", "hasil_tempat"]].copy()
    out.columns = ["Tanggal", "Bisnis", "Bintang", "Ulasan", "Rasa", "Harga", "Pelayanan", "Tempat"]
    ui.table(out.head(1000), height=520, column_config={
        "Ulasan": st.column_config.TextColumn(width="large"),
        "Bintang": st.column_config.NumberColumn(format="%d"),
    })
    st.download_button("Unduh hasil penyaringan (CSV)", out.to_csv(index=False).encode("utf-8"),
                       "ulasan_terfilter.csv", "text/csv")
    st.caption("Kolom aspek hanya terisi untuk Bakso Lintang. Bisnis lain berlabel Tidak dianalisis.")


# =========================================================================== HALAMAN 6: METODOLOGI
def page_method(t: dict) -> None:
    m, qs = t["manifest"], t["quality_summary"]
    sc = m["package_scope"]
    ui.header("Metodologi dan Kualitas Data", "Sumber data, cara angka dihitung, serta batasan yang perlu diketahui pembaca.")

    ui.section("Sumber dan cakupan data")
    cols = st.columns(4)
    with cols[0]:
        ui.kpi("Bisnis", str(sc["businesses"]), "1 bisnis utama, 5 pesaing")
    with cols[1]:
        ui.kpi("Ulasan historis", D.fmt_int(sc["historical_reviews"]), "ulasan Google Maps")
    with cols[2]:
        ui.kpi("Ulasan dianalisis aspek", D.fmt_int(sc["absa_reviews"]), "hanya Bakso Lintang")
    with cols[3]:
        ui.kpi("Pemeriksaan kualitas", f"{qs['passed']} dari {qs['audit_checks']}", "pemeriksaan lolos")
    st.markdown(f"<div class='section-sub' style='margin-top:.6rem'>Proyek <b>{m['project_id']}</b>: {m['project_title']}.</div>",
                unsafe_allow_html=True)

    ui.section("Alur singkat")
    st.markdown(
        """
1. **Pengumpulan.** Ulasan Google Maps enam bisnis bakso di Surabaya dikumpulkan lalu dibersihkan.
2. **Analisis aspek (ABSA).** Untuk Bakso Lintang, setiap ulasan bertulis diperiksa untuk empat aspek:
   rasa, harga, pelayanan, dan tempat. Tiap aspek ditandai *dibahas* atau *tidak dibahas*, lalu nada komentarnya dinilai.
3. **Pelabelan otomatis (pseudo-label).** Nada komentar diberi label positif atau negatif oleh model. Komentar netral,
   campuran, atau berkeyakinan rendah dibiarkan *belum terklasifikasi*.
4. **Agregasi waktu.** Hasil dirangkum per tahun, bulan, dan hari sehingga dapat ditelusuri bertingkat.
5. **Dashboard.** Halaman ini membaca paket data final tanpa mengubah angka sumbernya.
""")

    ui.section("Batasan yang perlu diketahui")
    for txt in [
        "Analisis aspek hanya diterapkan pada <b>Bakso Lintang</b>. Pesaing hanya dibandingkan secara deskriptif.",
        "Label sentimen berasal dari model (pseudo-label) dan <b>tidak</b> memakai penilaian manusia sebagai pembanding, "
        "sehingga tidak ada klaim akurasi terhadap penilaian manusia.",
        "Skor keyakinan model menunjukkan seberapa yakin model, bukan seberapa benar hasilnya.",
        "Sentimen dihitung dari teks ulasan. Rating bintang tidak dipakai sebagai pengganti sentimen.",
        "Ulasan tanpa tulisan tidak dapat dianalisis aspeknya. Cakupan tulisan berbeda antarbisnis.",
        "Jumlah ulasan sangat tidak merata antartahun, sehingga persentase pada periode dengan komentar sedikit kurang stabil.",
    ]:
        ui.callout(txt)

    ui.section("Definisi metrik")
    md = t["metric_definitions"].copy()
    md.columns = ["Metrik", "Definisi", "Rumus", "Pembagi", "Cara membaca"]
    ui.table(md)

    ui.section("Pemeriksaan kualitas data")
    qa = t["quality_audit"].copy()
    qa["check_name"] = qa["check_name"].str.replace("_", " ").str.capitalize()
    qa["status"] = qa["status"].map({"PASSED": "Lolos"}).fillna(qa["status"])
    qa.columns = ["Pemeriksaan", "Hasil"]
    ui.table(qa, height=360)

    with st.expander("Daftar dataset dalam paket"):
        inv = t["dataset_inventory"].copy()
        inv.columns = ["Dataset", "Deskripsi", "Baris", "Kolom"]
        ui.table(inv)
    with st.expander("Kamus data (definisi tiap kolom)"):
        dd = t["data_dictionary"].copy()
        pick = st.selectbox("Dataset", sorted(dd["dataset"].unique()), key="dd_pick")
        dd = dd[dd["dataset"] == pick][["column_name", "data_type", "description"]]
        dd.columns = ["Kolom", "Tipe", "Deskripsi"]
        ui.table(dd)


# =========================================================================== NAVIGASI
PAGES = {
    "Ringkasan": page_overview,
    "Ringkasan Aspek": page_aspects,
    "Sentimen menurut Waktu": page_drill,
    "Perbandingan Bisnis": page_compare,
    "Jelajah Ulasan": page_explore,
    "Metodologi dan Kualitas Data": page_method,
}

with st.sidebar:
    st.markdown("<div class='brand-name'>Bakso Lintang</div>"
                "<div class='brand-sub'>Dashboard kepuasan pelanggan<br>berdasarkan ulasan Google Maps</div>",
                unsafe_allow_html=True)
    page = st.radio("Menu", list(PAGES), label_visibility="collapsed", key="nav")
    st.divider()
    gen = pd.to_datetime(T["manifest"]["generated_at_utc"]).tz_localize(None)
    st.caption(f"Proyek {T['manifest']['project_id']}  \nData diperbarui {gen.day} {D.MONTH_LONG[gen.month - 1]} {gen.year}")

PAGES[page](T)
