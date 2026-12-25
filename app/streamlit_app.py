"""Streamlit bindings for the data, planner, analytics and chart modules."""

from datetime import date
import csv
from zipfile import BadZipFile

import streamlit as st

from app.workspace import Workspace
from src.data.loader import load_file
from src.data.profiler import DataType, profile_table
from src.viz import update_style
from src.viz.themes import DEFAULT_PALETTE


CHARTS = {"pie": "Pasta Grafik", "bar": "Çubuk Grafik", "line": "Çizgi Grafik",
          "scatter": "Dağılım Grafiği"}
OPERATIONS = {"sum": "Toplam", "mean": "Ortalama", "min": "En düşük",
              "max": "En yüksek", "count": "Kayıt sayısı"}
TYPES = {"text": "Metin / Kategori", "integer": "Tam sayı", "float": "Ondalık sayı",
         "date": "Tarih", "boolean": "Evet/Hayır", "unknown": "Belirsiz"}
PALETTES = {"Varsayılan": DEFAULT_PALETTE, "Mavi": ("#16365C", "#3177AB", "#6CBADE", "#407791")}


def load_source():
    state = st.session_state
    state.source = state.workspace = state.load_error = None
    if state.upload is not None:
        try:
            state.source = load_file(state.upload)
        except (ValueError, OSError, BadZipFile, csv.Error, KeyError) as exc:
            state.load_error = f"Dosya okunamadı. {exc}"


def set_field(ws, field, key):
    ws.edit(field, st.session_state[key])


def set_type(ws, column, key):
    ws.change_type(column, DataType(st.session_state[key]))


def set_filter(ws, ctrl, key):
    value = st.session_state[key]
    spec = None
    if ctrl.kind == "multi_select" and value:
        spec = {"kind": "category", "values": value}
    elif ctrl.kind == "date" and value:
        if len(value) != 2:
            return
        spec = {"kind": "date", "start": value[0].isoformat(), "end": value[1].isoformat()}
    elif ctrl.kind == "range":
        low, high = value
        spec = {"kind": "number", "min": low, "max": high}
    elif ctrl.kind == "search" and value.strip():
        spec = {"kind": "search", "value": value.strip()}
    elif ctrl.kind in ("boolean", "missing") and value is not None:
        spec = {"kind": ctrl.kind, "value": value}
    ws.set_filter(ctrl.column_id, spec)


def filter_widget(ws, ctrl, prefix):
    field = ctrl.column_id
    kind = ctrl.kind
    spec = ctrl.value or {}
    key = f"{prefix}_{kind}_{field}"
    args = dict(key=key, on_change=set_filter, args=(ws, ctrl, key))
    if kind == "multi_select":
        selected = spec.get("values", [])
        options = list(dict.fromkeys([*ctrl.options, *selected]))
        st.multiselect(ctrl.name, options, default=selected, **args)
    elif kind == "date":
        bounds = tuple(date.fromisoformat(spec[k]) if spec.get(k) else None for k in ("start", "end"))
        low = bounds[0] or (ctrl.minimum.date() if ctrl.minimum else None)
        high = bounds[1] or (ctrl.maximum.date() if ctrl.maximum else None)
        if low and high and low <= high:
            st.date_input(ctrl.name, value=(low, high), format="DD.MM.YYYY", **args)
        else:
            st.caption("Uygun tarih aralığı bulunamadı.")
    elif kind == "range":
        low, high = spec.get("min"), spec.get("max")
        bounds = [float(v) for v in (ctrl.minimum, ctrl.maximum, low, high) if v is not None]
        if bounds and min(bounds) < max(bounds):
            values = (float(low) if low is not None else min(bounds),
                      float(high) if high is not None else max(bounds))
            st.slider(ctrl.name, min(bounds), max(bounds), values, **args)
        elif bounds:
            st.caption(f"{ctrl.name} · {bounds[0]:g}")
        else:
            st.caption("Uygun değer aralığı bulunamadı.")
    elif kind == "search":
        st.text_input(f"{ctrl.name} içinde ara", value=spec.get("value", ""), **args)
    else:
        labels = {None: "Tümü", True: "Evet", False: "Hayır",
                  "only_missing": "Yalnızca boş", "exclude_missing": "Boşları hariç tut"}
        values = list(dict.fromkeys([None, *ctrl.options, spec.get("value")]))
        st.selectbox("Boş değerler" if kind == "missing" else ctrl.name, values,
                     index=values.index(spec.get("value")), format_func=labels.get, **args)
    if ctrl.active:
        st.button("Filtreyi kaldır", key=f"remove_{key}", on_click=ws.set_filter, args=(field, None))


def filters_panel(ws, prefix):
    st.header("2. Dinamik Filtreler")
    if not ws:
        st.info("Filtreleri görmek için önce bir tablo seçin.")
        return
    st.button("Filtreleri Temizle", key="clear_filters", on_click=ws.edit, args=("filters", {}))
    for ctrl in ws.view.controls:
        with st.expander(ctrl.name if ctrl.kind != "missing" else f"{ctrl.name} · Boş değerler",
                         expanded=ctrl.active):
            filter_widget(ws, ctrl, prefix)
    st.metric("Eşleşen Satır", f"{ws.row_count} / {len(ws.table.data)}")
    for column, values in ws.view.unmatched.items():
        st.warning(f"Eşleşmeyen seçim · {column} · {values}")


def chart_settings(ws, prefix):
    st.subheader("4. Grafik Ayarları (Manuel)")
    if not ws:
        st.info("Grafik ayarları için önce bir tablo seçin.")
        return
    names = {c.column_id: c.name for c in ws.table.columns}

    def choose(field, label, choices, labels):
        key = f"{prefix}_cfg_{field}"
        current = ws.plan.get(field)
        options = [None, *choices]
        if current not in options:
            options.append(current)
        st.selectbox(label, options, index=options.index(current),
                     format_func=lambda item: "Seçiniz" if item is None else labels.get(item, item),
                     key=key, on_change=set_field, args=(ws, field, key))

    choose("chart_type", "Grafik Türü", CHARTS, CHARTS)
    chart = ws.plan.get("chart_type")
    if not chart:
        return
    x_name = {"pie": "Dilimler", "bar": "Kategori", "line": "Tarih / Sıra", "scatter": "X Ekseni"}
    choose("group_by", x_name[chart], ws.choices("group_by"), names)
    if chart != "scatter":
        choose("aggregation", "Hesaplama", OPERATIONS, OPERATIONS)
    if ws.plan.get("aggregation") != "count":
        choose("measure", "Y Ekseni" if chart == "scatter" else "Değer", ws.choices("measure"), names)
    if chart != "pie":
        choose("color", "Seri" if chart == "line" else "Renk kırılımı", ws.choices("color"), names)


def query_panel(ws, key):
    st.subheader("3. Türkçe Sorgu")
    if not ws:
        st.info("Sorgu için önce bir tablo seçin.")
        return
    text = st.text_input("Türkçe sorgunuz (isteğe bağlı)", key=f"query_{key}", on_change=ws.cancel,
                         placeholder="Örn. Ocak 2025’te satılan adetleri ürünlere göre göster")
    st.caption("Sorgu gönderildiğinde alan bilgileri ve etkin seçimler yapılandırılmış modele iletilir.")
    if st.button("Sorgula", key="ask", type="primary", disabled=not text.strip()):
        ws.propose(text)

    pending = ws.pending
    if pending and pending.status == "confirmation":
        st.write("Önerilen değişiklikler")
        proposed = ws.preview()
        for field in sorted(ws.plan.keys() | proposed.keys()):
            if ws.plan.get(field) != proposed.get(field):
                st.json({field: {"önce": ws.plan.get(field), "sonra": proposed.get(field)}})
        yes, no = st.columns(2)
        yes.button("Onayla", key="approve", on_click=ws.confirm, args=(True,))
        no.button("Vazgeç", key="reject", on_click=ws.confirm, args=(False,))
    elif pending and pending.status == "clarification":
        st.write(pending.question)
        answer = st.selectbox("Yanıt", pending.options, index=None, key=f"answer_{key}")
        send, cancel = st.columns(2)
        send.button("Yanıtı gönder", on_click=ws.clarify, args=(answer,), disabled=answer is None)
        cancel.button("Vazgeç", key="dismiss", on_click=ws.cancel)
    if ws.error:
        st.error(ws.error)


def result_panel(ws, key):
    st.subheader("5. Sonuç Alanı")
    if not ws:
        st.info("Sonuçları görmek için önce bir tablo seçin.")
        return
    if not ws.row_count:
        st.warning("Filtrelerle eşleşen kayıt yok.")
        return
    if hasattr(ws.view, "warnings"):
        for warning in ws.view.warnings:
            st.warning(warning)
    if ws.figure is None:
        if not ws.error:
            st.info("Grafik ayarlarını tamamlayın veya Türkçe sorgu girin.")
        return
    result = ws.view
    one, two = st.columns(2)
    one.metric("Filtrelenmiş Satır", result.row_count)
    two.metric("Gösterilen değer", len(result.data))
    with st.expander("Görünüm"):
        title = st.text_input("Başlık", key=f"title_{key}")
        palette = st.selectbox("Renk paleti", list(PALETTES), key=f"palette_{key}")
    default = f"{result.labels['x']} — {result.labels['y']}"
    update_style(ws.figure, title=title or default, palette=PALETTES[palette])
    st.plotly_chart(ws.figure, theme=None)
    with st.expander("Özet Tabloyu Gör"):
        st.dataframe(result.data.rename(columns={**result.labels, "share": "Pay (0–1)"}))


def main():
    st.set_page_config(page_title="LIFT UP AI DataViz", layout="wide", initial_sidebar_state="expanded")
    st.title("LIFT UP AI DataViz")
    state = st.session_state
    with st.container(border=True):
        st.subheader("1. Veri Yükleme ve Tablo Ayarları")
        upload, tables = st.columns(2)
        upload.file_uploader("CSV veya Excel dosyası yükleyin", type=["csv", "xlsx"],
                             key="upload", on_change=load_source)
        if state.get("load_error"):
            st.error(state.load_error)
        source = state.get("source")
        if source:
            labels = {t.table_id: t.name for t in source.candidates}
            selected = tables.selectbox("Sayfa / Tablo Seçin", list(labels),
                                        format_func=labels.get, key=f"table_{source.data_version}",
                                        index=0 if len(labels) == 1 else None)
            if not selected:
                state.workspace = None
            elif not state.get("workspace") or state.workspace.table.table_id != selected:
                source.select_table(selected)
                state.workspace = Workspace(profile_table(source))
        ws = state.get("workspace")
        # The source and revision scope widget state to the current plan, including LLM updates.
        key = ws.table.table_id if ws else ""
        prefix = f"{key}_{ws.revision}" if ws else ""
        if ws:
            with st.expander("Veri Önizleme (İlk 10 satır)"):
                st.dataframe(ws.table.raw_data.head(10))
            with st.expander("Sütun Türü Düzeltme"):
                for col in ws.table.columns:
                    widget = f"{prefix}_type_{col.column_id}"
                    st.selectbox(f"Tür ({col.name})", list(TYPES), format_func=TYPES.get,
                                 index=list(TYPES).index(col.data_type.value), key=widget,
                                 on_change=set_type, args=(ws, col.column_id, widget))

    with st.sidebar:
        filters_panel(ws, prefix)
    content, settings = st.columns([3, 1])
    with settings, st.container(border=True):
        chart_settings(ws, prefix)
    with content:
        with st.container(border=True):
            query_panel(ws, key)
        with st.container(border=True):
            result_panel(ws, key)


if __name__ == "__main__":
    main()
