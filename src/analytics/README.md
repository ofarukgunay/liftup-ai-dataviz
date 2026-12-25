# Analiz ve görselleştirme

Modüller seçili tabloyu, doğrulanmış analiz planını ve hesaplanmış sonucu paylaşır. Streamlit veya bir model bağlantısı olmadan kullanılabilir.

## Kurulum ve test

Proje kökünde aşağıdaki komutlar veri, görselleştirme ve test bağımlılıklarını yükler ve bu iki katmanın testlerini çalıştırır.

```powershell
python -m pip install -r src/viz/requirements.txt -r tests/requirements.txt
python -m pytest -q src/analytics src/viz
```

## Kullanım

```python
from src.data.loader import load_file
from src.data.profiler import profile_table
from src.analytics import AnalysisPlan, compute, cross_filter
from src.viz import build_chart, update_style

table = profile_table(load_file("data/sample/satislar.csv"))
filters = {"tarih": {"kind": "date", "start": "2025-01-01", "end": "2025-01-31"}}
preview = cross_filter(table, filters)
plan = AnalysisPlan("pie", group_by="urun", measure="adet", aggregation="sum", filters=filters)
result = compute(table, plan)
figure = build_chart(result, title="Ocak ayı satış adetleri")
update_style(figure, title="Ürün payları", palette=["#285780", "#158078"])
```

Ocak ayındaki üç kayıttan Kalem için 30 (%60), Defter için 20 (%40) elde edilir. Arayüz, Plotly figürünü doğrudan gösterebilir. Başlık ve palet için yalnızca `update_style` çağrılır. İşlev aynı figürü düzenler. Veriye bağlı seçimler değiştiğinde yeni bir sonuç hesaplanır.

## Ortak sözleşme

- `TableProfile` veri ekibinin [profil modelidir](../data/profiler.py). Her zaman seçili tablonun tam profili kullanılır. Alanlar, görünen ad değişse de sabit kalan `column_id` ile seçilir.
- `AnalysisPlan` manuel seçimleri taşır. `compute(table, plan)` bu modeli veya aynı alanları taşıyan bir sözlüğü alır. `validate_plan` alanları ve işlemleri denetler, planı tablo kimliğine ve veri sürümüne bağlar. `compute` filtreleme ve gruplamadan sonra sayısal uygunluğu da sınar. Uygun olmayan seçimlerde `PlanError` oluşur.
- `ComputedResult.plan` hesaplanan veriye ait plandır. `build_chart(result)` bu planı kullanır. `data` alanında x, y, varsa color ve pasta grafiği için 0–1 aralığında share bulunur. `labels` görünen alan adlarını, `row_count` filtre sonrası gruplama öncesi satır sayısını verir.
- `cross_filter(table, filters)` grafik ayarları tamamlanmadan da çalışır. Hem bu çağrının hem de `compute` çağrısının sonucunda `controls`, güncel seçenekleri ve sınırları içeren [FilterDefinition](../data/filters.py) kayıtlarını verir. Eşleşmeyen seçimler `unmatched` içinde sütun kimliğiyle tutulur. Kategori için yalnızca eşleşmeyen değerler, diğer türler için eşleşmeyen koşul saklanır. Boş sonuçta eski grafik kaldırılmalı ve `warnings` gösterilmelidir.

| chart_type | group_by | measure | aggregation | color |
|---|---|---|---|---|
| pie | Dilim | Sayısal alan | Zorunlu | Kullanılmaz |
| bar | Kategori | Sayısal alan | Zorunlu | İsteğe bağlı kategori |
| line | Tarih veya sıralı sayısal alan | Sayısal alan | Aynı seri ve x tekrarlanıyorsa zorunlu | İsteğe bağlı seri |
| scatter | Sayısal x | Farklı sayısal y | Kullanılmaz | İsteğe bağlı kategori |

İşlemler `sum`, `mean`, `min`, `max` ve `count` ile sınırlıdır. `count` satırları sayar ve ölçü sütunu gerektirmez. Pasta dilimlerinde negatif veya eksik değer ya da sıfır toplam varsa yüzdeler oluşturulmaz.

## Filtre biçimleri

Her sütun kimliği bir etkin koşula karşılık gelir. Temizlenen koşul sözlükten çıkarılır. Kategori seçenekleri kendi aralarında VEYA, ayrı alanlar VE ile birleşir. Bir kontrolün seçenekleri hesaplanırken kendi koşulu dışarıda kalır.

| Arayüz kontrolü | Analiz planındaki koşul |
|---|---|
| Çoklu seçim | `{"kind":"category","values":["Ankara","İzmir"]}` |
| Tarih aralığı | `{"kind":"date","start":"2025-01-01","end":"2025-01-31"}` |
| Sayısal aralık | `{"kind":"number","min":10,"max":50}` |
| Mantıksal seçim | `{"kind":"boolean","value":true}` |
| Metin arama | `{"kind":"search","value":"ABC"}` |
| Boşluk kontrolü | `{"kind":"missing","value":"only_missing"}` veya `exclude_missing` |

Başlangıç ve bitiş dahildir. Aralıkta tek sınır verilebilir. Arayüzdeki seçili değerler bu biçime dönüştürülerek tam tablo profiliyle gönderilmelidir. Önceden filtrelenmiş veride diğer seçenekler geri getirilemez.

## Türkçe sorgu bağlantısı

[LLM servisinin](../llm/README.md) sütun listesi için `llm_columns(table)` kullanılır. Ortak alanlar `chart_type`, `group_by`, `measure`, `aggregation` ve `filters` olarak adlandırılır. Kullanıcıya ait tablo ve sürüm bilgileri uygulamada korunmalıdır. Yalnızca kullanıcı onayından sonra `confirm_plan` tarafından `updated` durumuyla dönen `plan` sözlüğü `compute` çağrısına verilir. Sorgu sırasında kaynak değiştiyse öneri geçersizdir.

Mevcut sorgu servisi pasta, çubuk ve çizgi önerir. Dağılım, renk kırılımı, metin arama ve boşluk koşulları manuel kullanılabilir. [Çalışma alanı](../../app/workspace.py) kısmi seçimlerde filtre seçeneklerini, plan tamamlandığında hesaplanmış sonucu ve grafiği günceller. Modelin desteklemediği filtreler uygulamada tutulur.
