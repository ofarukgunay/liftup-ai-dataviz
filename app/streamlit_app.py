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
col_main, col_settings = st.columns([2, 1])

with col_main:
    with st.container(border=True):
        st.subheader("3. Ana Bölüm — Türkçe Sorgu Alanı")
        st.text_input(
            "Türkçe sorgunuz (isteğe bağlı)",
            key="query_text",
            placeholder="Örn: Aylara göre toplam satışları çubuk grafikte göster",
        )

    with st.container(border=True):
        st.subheader("5. Sonuç Alanı")
        st.caption("Etkileşimli grafik, özet değerler ve etkin filtre etiketleri burada görünecek.")

with col_settings:
    with st.container(border=True):
        st.subheader("4. Grafik Ayarları (Manuel)")
        st.caption("Grafik türü seçici ve manuel ayar formları burada yer alacak.")
