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
# 2. SOL BÖLÜM: Dinamik Filtre Paneli (Görev 4.2 buraya gelecek)
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("2. Dinamik Filtreler")
    if st.session_state.df_raw is None:
        st.info("Filtreleri görmek için önce bir dosya yükleyin.")
    else:
        st.caption(f"Toplam satır: {len(st.session_state.df_raw)}")
        st.info("Görev 4.2 kapsamında dinamik filtre kontrolleri bu alana eklenecek.")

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
