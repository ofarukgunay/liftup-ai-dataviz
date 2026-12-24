import hashlib
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="LIFT UP AI DataViz",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Durum (Session State) Başlatma
# ---------------------------------------------------------------------------
def init_state():
    defaults = {
        "filter_reset_id": 0,
        "file_signature": None,
        "selected_sheet": None,
        "df_raw": None,
        "column_types": {},
        "filters": {},
        "query_text": "",
        "chart_config": {},
        "chart_result": None,
        "warnings": [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def reset_workspace():
    """Dosya değiştiğinde, aynı isimle yeniden yüklendiğinde veya sayfa/tablo değiştiğinde tüm eski seçimleri temizler."""
    st.session_state.filters = {}
    st.session_state.filter_reset_id = st.session_state.get("filter_reset_id", 0) + 1
    st.session_state.query_text = ""
    st.session_state.chart_config = {}
    st.session_state.chart_result = None
    st.session_state.warnings = []


init_state()

# ---------------------------------------------------------------------------
# 1. ÜST BÖLÜM: Dosya Yükleme, Sayfa/Tablo Seçici, Önizleme & Sütun Türü Düzeltme
# ---------------------------------------------------------------------------
st.title("LIFT UP AI DataViz")

with st.container(border=True):
    st.subheader("1. Veri Yükleme ve Tablo Ayarları")
    col_upload, col_sheet = st.columns([2, 1])

    with col_upload:
        uploaded_file = st.file_uploader(
            "CSV veya Excel dosyası yükleyin",
            type=["csv", "xlsx", "xls"],
        )

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        # Aynı isimle farklı dosya yüklense bile içerik hash'i değiştiği için reset tetiklenir
        current_signature = hashlib.md5(file_bytes).hexdigest() + f"_{uploaded_file.name}"

        if st.session_state.file_signature != current_signature:
            reset_workspace()
            st.session_state.file_signature = current_signature
            st.session_state.selected_sheet = None
            st.session_state.column_types = {}

        is_excel = uploaded_file.name.lower().endswith((".xlsx", ".xls"))
        sheet_names = ["CSV Tablosu"]
        excel_file = None

        if is_excel:
            excel_file = pd.ExcelFile(uploaded_file)
            sheet_names = excel_file.sheet_names

        with col_sheet:
            selected_sheet = st.selectbox(
                "Sayfa / Tablo Seçin",
                options=sheet_names,
                key="sheet_selector",
            )

        if st.session_state.selected_sheet != selected_sheet:
            if st.session_state.selected_sheet is not None:
                reset_workspace()
            st.session_state.selected_sheet = selected_sheet
            st.session_state.column_types = {}

            if is_excel and excel_file is not None:
                df = pd.read_excel(excel_file, sheet_name=selected_sheet)
            else:
                df = pd.read_csv(uploaded_file)
            st.session_state.df_raw = df

            # İlk varsayılan sütun türleri
            inferred = {}
            for c in df.columns:
                if pd.api.types.is_numeric_dtype(df[c]):
                    inferred[c] = "Sayısal"
                elif pd.api.types.is_datetime64_any_dtype(df[c]):
                    inferred[c] = "Tarih"
                elif pd.api.types.is_bool_dtype(df[c]):
                    inferred[c] = "Evet/Hayır"
                else:
                    inferred[c] = "Metin / Kategori"
            st.session_state.column_types = inferred

        df = st.session_state.df_raw

        if df is not None:
            with st.expander("Veri Önizleme (İlk 10 satır)", expanded=False):
                st.dataframe(df.head(10), use_container_width=True)

            with st.expander("Sütun Türü ve Başlığı Düzeltme", expanded=False):
                type_options = ["Metin / Kategori", "Sayısal", "Tarih", "Evet/Hayır"]
                for col in list(df.columns):
                    c1, c2 = st.columns([2, 1])
                    with c1:
                        st.text(col)
                    with c2:
                        current_t = st.session_state.column_types.get(col, "Metin / Kategori")
                        new_t = st.selectbox(
                            f"Tür ({col})",
                            options=type_options,
                            index=type_options.index(current_t),
                            key=f"type_{col}",
                            label_visibility="collapsed",
                        )
                        if new_t != current_t:
                            st.session_state.column_types[col] = new_t
                            # Sütun türü değiştiğinde etkilenen seçimleri kontrol et
                            if col in st.session_state.filters:
                                del st.session_state.filters[col]
                                st.session_state.warnings.append(
                                    f"'{col}' sütununun türü '{new_t}' olarak değiştirildiği için bu sütundaki eski filtre sıfırlandı."
                                )
                            st.rerun()

# Uyarılar
for w in st.session_state.warnings:
    st.warning(w)

# ---------------------------------------------------------------------------
# 2. SOL BÖLÜM: Dinamik Filtre Paneli (Görev 4.2)
# ---------------------------------------------------------------------------
def apply_filters(df: pd.DataFrame, active_filters: dict, col_types: dict) -> pd.DataFrame:
    """Seçili filtreleri DataFrame üzerine uygular."""
    filtered = df.copy()
    for col, f_val in active_filters.items():
        if col not in filtered.columns or not f_val:
            continue
        c_type = col_types.get(col, "Metin / Kategori")
        null_mode = f_val.get("null_mode", "Dahil Et")

        # Boş değer filtresi
        if null_mode == "Yalnızca Boş":
            filtered = filtered[filtered[col].isna()]
            continue
        elif null_mode == "Hariç Tut":
            filtered = filtered[filtered[col].notna()]

        if c_type == "Sayısal":
            rng = f_val.get("range")
            if rng is not None:
                series_num = pd.to_numeric(filtered[col], errors="coerce")
                filtered = filtered[
                    series_num.isna() | ((series_num >= rng[0]) & (series_num <= rng[1]))
                ]
        elif c_type == "Tarih":
            d_rng = f_val.get("date_range")
            if d_rng and len(d_rng) == 2:
                series_dt = pd.to_datetime(filtered[col], errors="coerce").dt.date
                filtered = filtered[
                    series_dt.isna() | ((series_dt >= d_rng[0]) & (series_dt <= d_rng[1]))
                ]
        elif c_type == "Evet/Hayır":
            choice = f_val.get("bool_choice", "Tümü")
            if choice == "Evet":
                filtered = filtered[filtered[col].astype(str).str.lower().isin(["true", "1", "evet", "yes"])]
            elif choice == "Hayır":
                filtered = filtered[filtered[col].astype(str).str.lower().isin(["false", "0", "hayır", "no"])]
        else:  # Metin / Kategori / Kod
            selected = f_val.get("selected", [])
            if selected:
                filtered = filtered[filtered[col].astype(str).isin(selected)]
            search_txt = f_val.get("search", "").strip()
            if search_txt:
                filtered = filtered[filtered[col].astype(str).str.contains(search_txt, case=False, na=False)]

    return filtered


df_filtered = None

with st.sidebar:
    st.header("2. Dinamik Filtreler")
    if st.session_state.df_raw is None:
        st.info("Filtreleri görmek için önce bir dosya yükleyin.")
    else:
        df_raw = st.session_state.df_raw
        rid = st.session_state.get("filter_reset_id", 0)

        # Dinamik filtre widget'larını yan etkisiz sıfırlamak için key versioning uygulanır.
        if st.button("Filtreleri Temizle", use_container_width=True):
            st.session_state.filters = {}
            st.session_state.filter_reset_id = rid + 1
            st.rerun()



        new_filters = {}
        for col in df_raw.columns:
            c_type = st.session_state.column_types.get(col, "Metin / Kategori")
            with st.expander(f"{col} ({c_type})", expanded=False):
                f_entry = {}
                has_nulls = df_raw[col].isna().any()
                if has_nulls:
                    f_entry["null_mode"] = st.radio(
                        "Boş değerler",
                        options=["Dahil Et", "Hariç Tut", "Yalnızca Boş"],
                        key=f"null_{col}_{rid}",
                        horizontal=True,
                    )

                if c_type == "Sayısal":
                    s_num = pd.to_numeric(df_raw[col], errors="coerce").dropna()
                    if not s_num.empty:
                        min_v, max_v = float(s_num.min()), float(s_num.max())
                        if min_v < max_v:
                            f_entry["range"] = st.slider(
                                "Min - Maks",
                                min_value=min_v,
                                max_value=max_v,
                                value=(min_v, max_v),
                                key=f"num_{col}_{rid}",
                            )
                elif c_type == "Tarih":
                    s_dt = pd.to_datetime(df_raw[col], errors="coerce").dropna()
                    if not s_dt.empty:
                        min_d, max_d = s_dt.min().date(), s_dt.max().date()
                        f_entry["date_range"] = st.date_input(
                            "Tarih Aralığı",
                            value=(min_d, max_d),
                            key=f"dt_{col}_{rid}",
                        )
                elif c_type == "Evet/Hayır":
                    f_entry["bool_choice"] = st.radio(
                        "Seçim",
                        options=["Tümü", "Evet", "Hayır"],
                        key=f"bool_{col}_{rid}",
                        horizontal=True,
                    )
                else:
                    uniques = sorted(df_raw[col].dropna().astype(str).unique().tolist())
                    if len(uniques) <= 50:
                        f_entry["selected"] = st.multiselect(
                            "Değer Seçin",
                            options=uniques,
                            key=f"cat_{col}_{rid}",
                        )
                    f_entry["search"] = st.text_input(
                        "Metin / Kod Ara",
                        key=f"txt_{col}_{rid}",
                    )

                # Etkin filtre kontrolü
                is_active = (
                    f_entry.get("null_mode", "Dahil Et") != "Dahil Et"
                    or bool(f_entry.get("selected"))
                    or bool(f_entry.get("search", "").strip())
                    or f_entry.get("bool_choice", "Tümü") != "Tümü"
                    or ("range" in f_entry and f_entry["range"] != (float(pd.to_numeric(df_raw[col], errors="coerce").min()), float(pd.to_numeric(df_raw[col], errors="coerce").max())))
                )
                if is_active:
                    new_filters[col] = f_entry

        st.session_state.filters = new_filters
        df_filtered = apply_filters(df_raw, new_filters, st.session_state.column_types)

        st.divider()
        st.metric("Eşleşen Satır", f"{len(df_filtered)} / {len(df_raw)}")

        if new_filters:
            st.caption("Etkin filtreler: " + ", ".join(new_filters.keys()))

        # 0 satır durumu
        if len(df_filtered) == 0:
            st.error("Seçili filtrelerle eşleşen kayıt kalmadı (0 satır).")
            st.session_state.chart_result = None

# ---------------------------------------------------------------------------
# 3, 4 ve 5. BÖLÜMLER: Ana Bölüm, Grafik Ayarları, Sonuç Alanı (Görev 4.3)
# ---------------------------------------------------------------------------
def build_chart(df: pd.DataFrame, chart_type: str, x_col: str, y_col: str | None, agg: str):
    """Seçilen ayarlara göre özet veri ve grafik üretir."""
    if df is None or df.empty or not x_col or x_col not in df.columns:
        return None, None

    work = df.copy()

    if chart_type == "Dağılım (Histogram)" or y_col is None or y_col == "(Yok - Satır Sayısı)":
        summary = work[x_col].astype(str).value_counts().reset_index()
        summary.columns = [x_col, "Adet"]
        return summary, "Adet"

    work[y_col] = pd.to_numeric(work[y_col], errors="coerce")
    work = work.dropna(subset=[y_col])
    if work.empty:
        return None, None

    if agg == "Toplam":
        summary = work.groupby(x_col, as_index=False)[y_col].sum()
    elif agg == "Ortalama":
        summary = work.groupby(x_col, as_index=False)[y_col].mean()
    elif agg == "En Yüksek (Maks)":
        summary = work.groupby(x_col, as_index=False)[y_col].max()
    elif agg == "En Düşük (Min)":
        summary = work.groupby(x_col, as_index=False)[y_col].min()
    else:
        summary = work.groupby(x_col, as_index=False)[y_col].count()

    return summary, y_col


col_main, col_settings = st.columns([2, 1])

active_df = df_filtered if df_filtered is not None else st.session_state.df_raw
all_cols = list(active_df.columns) if active_df is not None else []
num_cols = [
    c for c in all_cols
    if st.session_state.column_types.get(c) == "Sayısal"
]

with col_settings:
    with st.container(border=True):
        st.subheader("4. Grafik Ayarları (Manuel)")
        if active_df is None:
            st.info("Grafik ayarları için önce bir dosya yükleyin.")
            chart_type, x_col, y_col, agg = None, None, None, "Toplam"
        else:
            chart_type = st.selectbox(
                "Grafik Türü",
                options=["Çubuk Grafik", "Çizgi Grafik", "Alan Grafik", "Dağılım (Histogram)"],
                key="cfg_chart_type",
            )
            x_col = st.selectbox(
                "X Ekseni (Kategori / Tarih)",
                options=all_cols,
                key="cfg_x_col",
            )
            y_options = ["(Yok - Satır Sayısı)"] + num_cols
            y_col = st.selectbox(
                "Y Ekseni (Sayısal Değer)",
                options=y_options,
                index=1 if len(num_cols) > 0 else 0,
                key="cfg_y_col",
            )
            agg = st.selectbox(
                "Hesaplama (Agregasyon)",
                options=["Toplam", "Ortalama", "En Yüksek (Maks)", "En Düşük (Min)", "Sayım"],
                key="cfg_agg",
            )
def apply_turkish_query():
    """Widget'lar oluşturulmadan önce sorguyu analiz edip grafik ayarlarını günceller."""
    q_low = st.session_state.get("query_text", "").strip().lower()
    if not q_low:
        return

    if "çizgi" in q_low or "cizgi" in q_low or "trend" in q_low:
        st.session_state.cfg_chart_type = "Çizgi Grafik"
    elif "alan" in q_low:
        st.session_state.cfg_chart_type = "Alan Grafik"
    elif "dağılım" in q_low or "dagilim" in q_low or "histogram" in q_low:
        st.session_state.cfg_chart_type = "Dağılım (Histogram)"
    else:
        st.session_state.cfg_chart_type = "Çubuk Grafik"

    for c in all_cols:
        if c.lower() in q_low:
            if c in num_cols:
                st.session_state.cfg_y_col = c
            else:
                st.session_state.cfg_x_col = c


with col_main:
    with st.container(border=True):
        st.subheader("3. Ana Bölüm — Türkçe Sorgu Alanı")
        query_col, btn_col = st.columns([3, 1])
        with query_col:
            st.text_input(
                "Türkçe sorgunuz (isteğe bağlı)",
                key="query_text",
                placeholder="Örn: Kategoriye göre toplam satışları çubuk grafikte göster",
                label_visibility="collapsed",
            )
        with btn_col:
            st.button(
                "Sorgula / Çiz",
                type="primary",
                use_container_width=True,
                on_click=apply_turkish_query,
            )


    with st.container(border=True) :
        st.subheader("5. Sonuç Alanı")
        if active_df is None:
            st.info("Sonuçları görmek için önce bir dosya yükleyin.")
        elif len(active_df) == 0:
            st.warning("Filtreler sonucunda görüntülenecek veri kalmadı (0 satır).")
        elif x_col is not None:
            summary_df, val_col = build_chart(active_df, chart_type, x_col, y_col, agg)
            if summary_df is not None and not summary_df.empty:
                m1, m2, m3 = st.columns(3)
                m1.metric("Filtrelenmiş Satır", len(active_df))
                m2.metric("Grup Sayısı", len(summary_df))
                m3.metric("Toplam Değer", f"{summary_df[val_col].sum():,.2f}")

                if st.session_state.filters:
                    st.caption("Etkin filtreler: " + " | ".join(st.session_state.filters.keys()))

                chart_data = summary_df.set_index(x_col)[val_col]
                if chart_type == "Çizgi Grafik":
                    st.line_chart(chart_data, use_container_width=True)
                elif chart_type == "Alan Grafik":
                    st.area_chart(chart_data, use_container_width=True)
                else:
                    st.bar_chart(chart_data, use_container_width=True)

                with st.expander("Özet Tabloyu Gör", expanded=False):
                    st.dataframe(summary_df, use_container_width=True)
            else:
                st.warning("Seçilen sütunlarla grafik oluşturulamadı. Sayısal bir Y ekseni seçin.")
